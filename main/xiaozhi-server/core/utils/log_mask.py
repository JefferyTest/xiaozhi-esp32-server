"""日志/控制台输出敏感信息脱敏工具。

统一对 appid、token、api_key、secret、Authorization 等凭证类字段做掩码，
避免敏感信息以明文形式写入日志或打印到控制台。
"""

import json
from typing import Any

# 归一化后（小写、去掉 _ 和 -）精确匹配的敏感字段
_SENSITIVE_EXACT = {
    "appid",
    "authorization",
    "cookie",
    "password",
    "passwd",
    "pwd",
    "credential",
    "credentials",
}

# 归一化后的敏感字段后缀
_SENSITIVE_SUFFIXES = (
    "token",
    "secret",
    "secretkey",
    "apikey",
    "appkey",
    "accesskey",
    "accesskeyid",
    "privatekey",
    "password",
    "passwd",
)

# 默认保留首尾各 4 位，便于排查问题时确认用的是哪一组凭证
_DEFAULT_KEEP = 4


def is_sensitive_key(key: Any) -> bool:
    """判断字段名是否属于敏感凭证字段"""
    normalized = str(key).strip().lower().replace("_", "").replace("-", "")
    if normalized in _SENSITIVE_EXACT:
        return True
    return normalized.endswith(_SENSITIVE_SUFFIXES)


def mask_secret(value: Any, keep: int = _DEFAULT_KEEP) -> str:
    """对凭证类值做掩码：长度不超过 2*keep 全部打码，否则保留首尾各 keep 位"""
    if value is None:
        return ""
    text = str(value)
    if not text:
        return ""
    if len(text) <= keep * 2:
        return "*" * len(text)
    return f"{text[:keep]}{'*' * (len(text) - keep * 2)}{text[-keep:]}"


def mask_sensitive(data: Any, keep: int = _DEFAULT_KEEP) -> Any:
    """递归脱敏 dict / list / JSON 字符串中的敏感字段，用于日志输出"""
    if isinstance(data, dict):
        return {
            k: (mask_secret(v, keep) if is_sensitive_key(k) else mask_sensitive(v, keep))
            for k, v in data.items()
        }
    if isinstance(data, (list, tuple)):
        return [mask_sensitive(item, keep) for item in data]
    if isinstance(data, str):
        # 兼容 JSON 字符串（如 OTA 请求体、接口响应体），解析脱敏后再序列化
        stripped = data.strip()
        if stripped[:1] in ("{", "["):
            try:
                parsed = json.loads(stripped)
            except (ValueError, TypeError):
                return data
            if isinstance(parsed, (dict, list)):
                return json.dumps(
                    mask_sensitive(parsed, keep), ensure_ascii=False
                )
        return data
    return data
