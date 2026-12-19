"""LLM 多模型故障转移（同一 api_key / base_url 下的多个模型名按顺序切换）。

配置写法：调用信息里「模型名称」填多行，落库是逗号分隔的字符串：

    qwen-plus,qwen-turbo,qwen-flash

行为：
  - 正常只用第一个模型；
  - 当前模型抛错、且本回合还没有吐出任何内容时，按顺序换下一个模型重试；
  - 已经开始输出后再出错不切换（流式内容无法续接），错误照常抛出；
  - 401 / AuthenticationError 不切换：整张 key 失效时换模型一样失败，避免无谓重试；
  - 404（模型下线/不存在）、明确欠费 → 本次进程内不再尝试该模型；
  - 429（限流/单模型额度）冷却 5 分钟，5xx 冷却 60 秒后自动恢复尝试。

重建实例走调用方注入的 make_provider，它内部已经挂了 usage_stats，切换模型后用量统计不断。
"""

import time

from config.logger import setup_logging

TAG = __name__
logger = setup_logging()

# 各 provider 里保存模型名的配置键（openai 系用 model_name，阿里百炼等用 model）
MODEL_KEYS = ("model_name", "model")

_COOLDOWN_RATE_LIMIT = 300
_COOLDOWN_DEFAULT = 60
_NEVER = float("inf")

# 命中即视为「该模型本身不可用」，本进程内不再尝试
_PERMANENT_HINTS = (
    "arrearage",
    "insufficient_quota",
    "quota exceeded",
    "not found",
    "does not exist",
    "not activated",
    "invalid model",
    "model_not_found",
    "欠费",
    "余额不足",
    "未开通",
    "无权限",
)


def split_model_names(value):
    """'a,b；c\\nd' → ['a', 'b', 'c', 'd']，去空去重保序。"""
    if isinstance(value, (list, tuple)):
        raw = [str(item) for item in value]
    else:
        text = str(value or "")
        for sep in ("，", ";", "；", "\n", "\r", "\t"):
            text = text.replace(sep, ",")
        raw = text.split(",")
    names = []
    for item in raw:
        name = item.strip()
        if name and name not in names:
            names.append(name)
    return names


def inspect_models(config):
    """返回 (模型名配置键, 模型名列表)。不适用多模型时返回 (None, [])。"""
    if not isinstance(config, dict):
        return None, []
    for key in MODEL_KEYS:
        if key in config:
            return key, split_model_names(config.get(key))
    return None, []


def _status_code(exc):
    code = getattr(exc, "status_code", None)
    if isinstance(code, int):
        return code
    response = getattr(exc, "response", None)
    code = getattr(response, "status_code", None)
    return code if isinstance(code, int) else None


def classify_error(exc):
    """判断一次异常是否值得换模型：返回 (可切换, 是否永久失效)。"""
    name = type(exc).__name__
    status = _status_code(exc)
    message = str(exc or "").lower()
    permanent = any(hint in message for hint in _PERMANENT_HINTS)

    # key 级问题：换模型没用
    if status == 401 or name == "AuthenticationError":
        return False, True
    if status == 404 or name == "NotFoundError":
        return True, True
    if status == 403 or name == "PermissionDeniedError":
        return True, permanent
    if status == 429 or name == "RateLimitError":
        return True, permanent
    if status is not None:
        if status >= 500:
            return True, False
        if status in (400, 422):
            # 模型名写错 / 未开通 / 不支持该参数，才会带 model 字样
            if permanent or "model" in message:
                return True, True
            return False, False
        if status in (408, 409):
            return True, False
    return False, False


class FailoverLLM:
    """按顺序在多模型间故障转移的 LLM 包装器（属性透传给真实 provider）。"""

    def __init__(self, provider, make_provider, config, model_key, names):
        self._provider = provider
        self._make_provider = make_provider
        self._config = dict(config)
        self._model_key = model_key
        self._names = list(names)
        self._current = self._config.get(model_key)
        self._disabled_until = {}

    # ---- 属性透传：supports_cancel_check / last_usage / model_name 等 ----
    def __getattr__(self, item):
        if item.startswith("_"):
            raise AttributeError(item)
        return getattr(object.__getattribute__(self, "_provider"), item)

    def __setattr__(self, key, value):
        if key.startswith("_"):
            object.__setattr__(self, key, value)
            return
        setattr(self.__dict__["_provider"], key, value)

    # ---- 内部 ----
    def _usable_names(self):
        now = time.time()
        usable = [name for name in self._names
                  if self._disabled_until.get(name, 0) <= now]
        # 全部冷却中时仍按原顺序试，避免整条链路停止工作
        return usable or list(self._names)

    def _activate(self, name):
        if name == self._current and self._provider is not None:
            return
        config = dict(self._config)
        config[self._model_key] = name
        provider = self._make_provider(config)
        conn = getattr(self._provider, "conn", None)
        if conn is not None:
            provider.conn = conn
        self._provider = provider
        self._current = name
        logger.bind(tag=TAG).info(f"LLM 切换模型: {name}")

    def _disable(self, name, permanent, exc):
        now = time.time()
        status = _status_code(exc)
        if permanent:
            self._disabled_until[name] = _NEVER
            tip = "本次进程内不再尝试"
        else:
            cooldown = (_COOLDOWN_RATE_LIMIT
                        if status == 429 or type(exc).__name__ == "RateLimitError"
                        else _COOLDOWN_DEFAULT)
            self._disabled_until[name] = now + cooldown
            tip = f"冷却 {cooldown}s"
        logger.bind(tag=TAG).warning(
            f"模型 {name} 调用失败({type(exc).__name__}: {exc})，{tip}，尝试下一个模型"
        )

    def _iterate(self, call, args, kwargs):
        names = self._usable_names()
        last_error = None
        for index, name in enumerate(names):
            self._activate(name)
            produced = False
            try:
                for item in call(self._provider, args, kwargs):
                    produced = True
                    yield item
                return
            except Exception as exc:  # noqa: BLE001 - 需要按异常类型决定是否换模型
                if produced:
                    # 已经吐字：流式无法续接，原样抛出
                    raise
                switchable, permanent = classify_error(exc)
                if not switchable:
                    raise
                self._disable(name, permanent, exc)
                last_error = exc
                if index == len(names) - 1:
                    raise
        if last_error is not None:
            raise last_error

    # ---- 对外接口 ----
    def response(self, session_id, dialogue, *args, **kwargs):
        def call(provider, fargs, fkwargs):
            return provider.response(*fargs, **fkwargs)

        return self._iterate(call, (session_id, dialogue, *args), kwargs)

    def response_with_functions(self, session_id, dialogue, functions=None, *args, **kwargs):
        from core.providers.llm.base import LLMProviderBase

        if (getattr(type(self._provider), "response_with_functions", None)
                is LLMProviderBase.response_with_functions):
            # 该 provider 不支持函数调用：退回普通响应，仍享受故障转移
            for token in self.response(session_id, dialogue, *args, **kwargs):
                yield token, None
            return

        def call(provider, fargs, fkwargs):
            return provider.response_with_functions(*fargs, **fkwargs)

        payload = dict(kwargs)
        payload["functions"] = functions
        # 本方法是生成器，必须用 yield from，直接 return 会把迭代器当成返回值丢掉
        yield from self._iterate(call, (session_id, dialogue), payload)

    def response_no_stream(self, system_prompt, user_prompt, **kwargs):
        dialogue = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
        return "".join(self.response("", dialogue, **kwargs))
