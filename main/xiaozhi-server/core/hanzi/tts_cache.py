"""TTS 音频磁盘缓存。

同一段文本、同一音色/语速/采样率，第二次播放直接读盘，不再请求 TTS 服务。
缓存的是**编码后的音频帧**（与设备采样率、opus/pcm 格式绑定），命中后零转码。

开关与环境变量：
    TTS_CACHE_DISABLE=1     关闭缓存
    TTS_CACHE_MAX_MB=512    磁盘上限（默认 512MB，超出按 LRU 淘汰）
    TTS_CACHE_DIR=...       缓存目录（默认 data/tts_cache）

许可证提醒：缓存的是本机 TTS 服务生成的音频，仅本地复用，不对外分发。
"""

import hashlib
import os
import sqlite3
import struct
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(HERE)), "data")

# 参与缓存键的 provider 属性：不同 TTS 服务的音色/语速参数名不一样，全量取
SIGNATURE_ATTRS = (
    "voice", "private_voice", "voice_type", "model_name",
    "speech_rate", "pitch_rate", "speed_ratio", "speed",
    "volume", "audio_file_type",
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS tts_cache (
  key         TEXT PRIMARY KEY,
  provider    TEXT,
  voice       TEXT,
  speed       REAL,
  sample_rate INTEGER,
  fmt         TEXT,
  text        TEXT,
  path        TEXT,
  bytes       INTEGER,
  created_at  INTEGER,
  last_hit    INTEGER,
  hits        INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_tts_lru ON tts_cache(last_hit);
"""


def provider_signature(provider):
    """把影响音色的参数拍成稳定字符串；参数变了缓存键就变。"""
    cls = type(provider)
    parts = [cls.__module__, cls.__name__]
    for attr in SIGNATURE_ATTRS:
        value = getattr(provider, attr, None)
        if isinstance(value, (str, int, float, bool)):
            parts.append("%s=%s" % (attr, value))
    return "|".join(parts)


class TTSCache:
    def __init__(self, root_dir=None, max_bytes=None):
        self.root_dir = root_dir or os.environ.get("TTS_CACHE_DIR") or os.path.join(
            DATA_DIR, "tts_cache"
        )
        self.db_path = self.root_dir + ".db"
        self.max_bytes = int(
            max_bytes or os.environ.get("TTS_CACHE_MAX_MB", 512)
        ) * 1024 * 1024
        self.enabled = os.environ.get("TTS_CACHE_DISABLE", "") not in ("1", "true", "yes")
        self._lock = threading.Lock()
        self._conn = None
        if self.enabled:
            os.makedirs(self.root_dir, exist_ok=True)
            self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.executescript(SCHEMA)
            self._conn.commit()

    # ---------------------------------------------------------------- 键
    def key_for(self, provider, text, sample_rate=24000, is_opus=True):
        if not self.enabled or not text:
            return None
        payload = "%s|rate=%s|fmt=%s|%s" % (
            provider_signature(provider),
            sample_rate,
            "opus" if is_opus else "pcm",
            text,
        )
        return hashlib.sha1(payload.encode("utf-8")).hexdigest()

    def _path(self, key):
        return os.path.join(self.root_dir, key[:2], key + ".frm")

    # ---------------------------------------------------------------- 读
    def get(self, key):
        """返回帧列表；未命中返回 None。"""
        if not self.enabled or not key:
            return None
        row = self._conn.execute(
            "SELECT path FROM tts_cache WHERE key = ?", (key,)
        ).fetchone()
        if not row:
            return None
        path = row[0]
        try:
            with open(path, "rb") as f:
                blob = f.read()
        except OSError:
            self._delete(key)
            return None
        frames = []
        off = 0
        n = len(blob)
        while off + 2 <= n:
            (size,) = struct.unpack_from("<H", blob, off)
            off += 2
            if size == 0 or off + size > n:
                break
            frames.append(blob[off:off + size])
            off += size
        if not frames:
            self._delete(key)
            return None
        # 命中统计降频写，避免每次朗读都落盘
        self._conn.execute(
            "UPDATE tts_cache SET last_hit = ?, hits = hits + 1 WHERE key = ?",
            (int(time.time()), key),
        )
        self._conn.commit()
        return frames

    # ---------------------------------------------------------------- 写
    def put(self, key, frames, provider=None, text="", sample_rate=24000, is_opus=True):
        if not self.enabled or not key or not frames:
            return
        path = self._path(key)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        try:
            with open(tmp, "wb") as f:
                for frame in frames:
                    if not frame or len(frame) > 0xFFFF:
                        continue
                    f.write(struct.pack("<H", len(frame)))
                    f.write(frame)
            os.replace(tmp, path)
        except OSError:
            return
        total = sum(len(x) for x in frames)
        now = int(time.time())
        cls = type(provider) if provider else None
        self._conn.execute(
            "INSERT OR REPLACE INTO tts_cache "
            "(key, provider, voice, speed, sample_rate, fmt, text, path, bytes, created_at, last_hit, hits) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,0)",
            (
                key,
                cls.__name__ if cls else "",
                str(getattr(provider, "voice", "") or ""),
                float(getattr(provider, "speed_ratio", 0) or 0),
                int(sample_rate),
                "opus" if is_opus else "pcm",
                text[:200],
                path,
                total,
                now,
                now,
            ),
        )
        self._conn.commit()
        self._evict()

    # ---------------------------------------------------------------- 淘汰
    def _delete(self, key):
        row = self._conn.execute(
            "SELECT path FROM tts_cache WHERE key = ?", (key,)
        ).fetchone()
        if row:
            try:
                os.remove(row[0])
            except OSError:
                pass
        self._conn.execute("DELETE FROM tts_cache WHERE key = ?", (key,))
        self._conn.commit()

    def _evict(self):
        total = self._conn.execute("SELECT COALESCE(SUM(bytes),0) FROM tts_cache").fetchone()[0]
        if total <= self.max_bytes:
            return
        target = int(self.max_bytes * 0.9)
        with self._lock:
            rows = self._conn.execute(
                "SELECT key, bytes FROM tts_cache ORDER BY last_hit ASC"
            ).fetchall()
            for key, size in rows:
                if total <= target:
                    break
                self._delete(key)
                total -= size or 0

    def stats(self):
        row = self._conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(bytes),0), COALESCE(SUM(hits),0) FROM tts_cache"
        ).fetchone()
        return {
            "entries": row[0],
            "size_mb": round((row[1] or 0) / 1048576.0, 2),
            "hits": row[2],
            "max_mb": self.max_bytes // 1048576,
            "dir": self.root_dir,
            "enabled": self.enabled,
        }

    def clear(self):
        rows = self._conn.execute("SELECT path FROM tts_cache").fetchall()
        for (path,) in rows:
            try:
                os.remove(path)
            except OSError:
                pass
        self._conn.execute("DELETE FROM tts_cache")
        self._conn.commit()


_cache = None
_cache_lock = threading.Lock()


def get_tts_cache():
    global _cache
    if _cache is None:
        with _cache_lock:
            if _cache is None:
                _cache = TTSCache()
    return _cache
