"""模型用量统计：LLM/VLLM/ASR/TTS 调用指标批量上报 manager-api。

采集口径：
  - LLM/VLLM：调用次数、输入/输出字符数；OpenAI 兼容协议额外采集 token 用量
    （流式需 stream_options.include_usage，见各 openai provider）；
  - ASR：识别音频时长（16k/16bit 单声道 PCM 字节数 / 32）与识别文本字符数；
  - TTS：送合成文本字符数（按句入口计，含流式 provider）。

上报为守护线程批量异步（5s 或满 100 条），失败仅记日志，绝不影响业务链路；
manager-api 未初始化（本地配置模式）时上报静默跳过。
"""

import asyncio
import queue
import threading
import time

from config.logger import setup_logging

TAG = __name__
logger = setup_logging()

_FLUSH_INTERVAL = 5.0
_BATCH_MAX = 100
_QUEUE_MAX = 2000

_queue = queue.Queue(maxsize=_QUEUE_MAX)
_sessions = {}  # session_id -> mac_address（仅 manager-api 模式注册）
_sessions_lock = threading.Lock()
_worker_lock = threading.Lock()
_worker_started = False


def register_session(session_id, mac_address):
    """连接建立时登记会话归属设备，供无 conn 上下文的 LLM 调用回填 MAC。"""
    if not session_id:
        return
    with _sessions_lock:
        _sessions[session_id] = mac_address


def unregister_session(session_id):
    if not session_id:
        return
    with _sessions_lock:
        _sessions.pop(session_id, None)


def record(
    model_type,
    model_id,
    model_name="",
    session_id=None,
    conn=None,
    prompt_tokens=None,
    completion_tokens=None,
    total_tokens=None,
    characters=0,
    audio_ms=0,
):
    """记一条用量事件（非阻塞，队列满时丢弃最旧以外的新事件）。"""
    try:
        if conn is not None:
            if not getattr(conn, "read_config_from_api", False):
                return
            if getattr(conn, "need_bind", False):
                return
            mac = getattr(conn, "device_id", None)
            session_id = session_id or getattr(conn, "session_id", None)
        else:
            mac = None
            if session_id:
                with _sessions_lock:
                    mac = _sessions.get(session_id)
        event = {
            "macAddress": mac,
            "sessionId": session_id,
            "modelType": model_type,
            "modelId": model_id or "",
            "modelName": model_name or "",
            "promptTokens": prompt_tokens,
            "completionTokens": completion_tokens,
            "totalTokens": total_tokens,
            "characters": int(characters or 0),
            "audioMs": int(audio_ms or 0),
            "reportTime": int(time.time() * 1000),
        }
        try:
            _queue.put_nowait(event)
        except queue.Full:
            logger.bind(tag=TAG).warning("用量统计队列已满，丢弃本条事件")
            return
        _ensure_worker()
    except Exception as e:
        logger.bind(tag=TAG).debug(f"用量统计记录失败: {e}")


def _ensure_worker():
    global _worker_started
    with _worker_lock:
        if _worker_started:
            return
        _worker_started = True
    threading.Thread(target=_flush_worker, daemon=True, name="usage-stats").start()


def _flush_worker():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    while True:
        time.sleep(_FLUSH_INTERVAL)
        batch = []
        while len(batch) < _BATCH_MAX:
            try:
                batch.append(_queue.get_nowait())
            except queue.Empty:
                break
        if not batch:
            continue
        try:
            from config import manage_api_client

            loop.run_until_complete(manage_api_client.report_usage(batch))
        except Exception as e:
            logger.bind(tag=TAG).debug(f"用量上报失败({len(batch)}条): {e}")


def _dialogue_chars(dialogue):
    """prompt 字符数：content 为字符串直接计长，多模态列表仅计 text 部分。"""
    total = 0
    try:
        for msg in dialogue or []:
            content = msg.get("content") if isinstance(msg, dict) else None
            if isinstance(content, str):
                total += len(content)
            elif isinstance(content, list):
                for part in content:
                    if isinstance(part, dict) and isinstance(part.get("text"), str):
                        total += len(part["text"])
    except Exception:
        pass
    return total


def _take_usage(provider):
    usage = getattr(provider, "last_usage", None)
    provider.last_usage = None
    if not isinstance(usage, dict):
        return None, None, None
    return (
        usage.get("prompt_tokens"),
        usage.get("completion_tokens"),
        usage.get("total_tokens"),
    )


def _provider_model_name(provider):
    for attr in ("model_name", "model", "voice"):
        value = getattr(provider, attr, None)
        if isinstance(value, str) and value:
            return value
    return ""


def instrument_llm(provider, model_id):
    """包装 LLM provider 的 response / 重写的 response_with_functions。

    基类默认 response_with_functions 内部走 self.response，只包 response 避免重复计数；
    子类重写版（如 openai 函数调用流）单独包装。
    """
    from core.providers.llm.base import LLMProviderBase

    model_name = _provider_model_name(provider)
    orig_response = provider.response

    def wrap(orig, is_funcs):
        def wrapper(session_id, dialogue, *args, **kwargs):
            prompt_chars = _dialogue_chars(dialogue)
            resp_chars = 0
            try:
                for item in orig(session_id, dialogue, *args, **kwargs):
                    if is_funcs:
                        token = item[0] if isinstance(item, tuple) else item
                        resp_chars += len(token or "")
                    else:
                        resp_chars += len(item or "")
                    yield item
            finally:
                pt, ct, tt = _take_usage(provider)
                record(
                    "LLM",
                    model_id,
                    model_name,
                    session_id=session_id,
                    conn=getattr(provider, "conn", None),
                    prompt_tokens=pt,
                    completion_tokens=ct,
                    total_tokens=tt,
                    characters=prompt_chars + resp_chars,
                )

        return wrapper

    provider.response = wrap(orig_response, False)
    if (
        getattr(type(provider), "response_with_functions", None)
        is not LLMProviderBase.response_with_functions
    ):
        provider.response_with_functions = wrap(provider.response_with_functions, True)
    return provider


def instrument_vllm(provider, model_id):
    """包装 VLLM provider.response（兼容返回字符串或生成器两种实现）。"""
    model_name = _provider_model_name(provider)
    orig = provider.response

    def wrapper(question, base64_image, *args, **kwargs):
        result = orig(question, base64_image, *args, **kwargs)
        if isinstance(result, str):
            pt, ct, tt = _take_usage(provider)
            record(
                "VLLM",
                model_id,
                model_name,
                conn=getattr(provider, "conn", None),
                prompt_tokens=pt,
                completion_tokens=ct,
                total_tokens=tt,
                characters=len(question or "") + len(result or ""),
            )
            return result

        def gen():
            resp_chars = 0
            try:
                for item in result:
                    resp_chars += len(item or "")
                    yield item
            finally:
                pt, ct, tt = _take_usage(provider)
                record(
                    "VLLM",
                    model_id,
                    model_name,
                    conn=getattr(provider, "conn", None),
                    prompt_tokens=pt,
                    completion_tokens=ct,
                    total_tokens=tt,
                    characters=len(question or "") + resp_chars,
                )

        return gen()

    provider.response = wrapper
    return provider