"""汉字数据存储：本地 SQLite 查询，不依赖外网。

数据由 eighthday-ai-companion/tools/hanzi/build_server_hanzi_db.py 生成，
默认放在 xiaozhi-server/data/hanzi.db（可用环境变量 HANZI_DB 覆盖）。

用法：
    from core.hanzi.store import get_store
    entry = get_store().get("行")
"""

import json
import os
import sqlite3
import threading
import time
from collections import OrderedDict

DEFAULT_DB = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "data",
    "hanzi.db",
)

CACHE_MAX = 1024
FIELDS = (
    "char", "codepoint", "tier", "tgh_serial", "pinyin", "pinyin_list",
    "radical", "radical_no", "stroke_count", "structure", "definitions",
    "definitions_en", "words", "sentences", "tips", "strokes_json", "source",
)


class HanziStore:
    """线程安全的只读查询。命中内存 LRU，未命中回落 SQLite。"""

    def __init__(self, db_path=None):
        self.db_path = db_path or os.environ.get("HANZI_DB") or DEFAULT_DB
        self._local = threading.local()
        self._cache = OrderedDict()
        self._lock = threading.Lock()
        self._stats = {"hit": 0, "miss": 0}

    # ---------------------------------------------------------------- 连接
    def _conn(self):
        conn = getattr(self._local, "conn", None)
        if conn is None:
            if not os.path.exists(self.db_path):
                raise FileNotFoundError(
                    "汉字库不存在：%s（请先运行 build_server_hanzi_db.py）" % self.db_path
                )
            conn = sqlite3.connect(self.db_path, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA query_only = ON")
            self._local.conn = conn
        return conn

    def _write_conn(self):
        """写连接（讲解稿缓存），与只读连接分离。"""
        conn = getattr(self._local, "wconn", None)
        if conn is None:
            conn = sqlite3.connect(self.db_path, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            self._local.wconn = conn
        return conn

    # ---------------------------------------------------------------- 查询
    def get(self, char):
        """返回一个字的结构化数据；库中不存在返回 None。"""
        if not char:
            return None
        char = char[0]
        with self._lock:
            cached = self._cache.get(char)
            if cached is not None:
                self._cache.move_to_end(char)
                self._stats["hit"] += 1
                return cached

        row = self._conn().execute(
            "SELECT %s FROM hanzi WHERE char = ?" % ",".join(FIELDS), (char,)
        ).fetchone()
        entry = self._row_to_entry(row) if row else None

        with self._lock:
            self._stats["miss"] += 1
            if entry is not None:
                self._cache[char] = entry
                if len(self._cache) > CACHE_MAX:
                    self._cache.popitem(last=False)
        return entry

    def __contains__(self, char):
        return self.get(char) is not None

    def _row_to_entry(self, row):
        entry = dict(row)
        for key in ("pinyin_list", "definitions", "definitions_en", "words", "sentences", "tips"):
            raw = entry.get(key)
            try:
                entry[key] = json.loads(raw) if raw else []
            except (TypeError, ValueError):
                entry[key] = []
        return entry

    # ---------------------------------------------------------------- 讲解稿缓存
    def get_script(self, char, tpl_version):
        row = self._conn().execute(
            "SELECT text FROM script WHERE char = ? AND tpl_version = ?", (char, tpl_version)
        ).fetchone()
        return row["text"] if row else ""

    def save_script(self, char, tpl_version, text):
        try:
            conn = self._write_conn()
            conn.execute(
                "INSERT OR REPLACE INTO script VALUES (?,?,?,?)",
                (char, tpl_version, text, int(time.time())),
            )
            conn.commit()
        except sqlite3.Error:
            pass  # 缓存写失败不影响讲解

    # ---------------------------------------------------------------- 运维
    def stats(self):
        try:
            row = self._conn().execute("SELECT COUNT(*) FROM hanzi").fetchone()
            total = row[0] if row else 0
        except sqlite3.Error:
            total = 0
        with self._lock:
            return {
                "total": total,
                "cache": len(self._cache),
                "hit": self._stats["hit"],
                "miss": self._stats["miss"],
                "db": self.db_path,
                "size_mb": round(os.path.getsize(self.db_path) / 1048576.0, 2)
                if os.path.exists(self.db_path) else 0,
            }

    def warm(self, chars):
        """批量预热热点字，返回成功条数。"""
        count = 0
        for ch in chars:
            if self.get(ch) is not None:
                count += 1
        return count


_store = None
_store_lock = threading.Lock()


def get_store(db_path=None):
    global _store
    if _store is None:
        with _store_lock:
            if _store is None:
                _store = HanziStore(db_path)
    return _store


if __name__ == "__main__":
    import sys

    store = get_store()
    targets = sys.argv[1:] or ["行", "永", "学"]
    started = time.perf_counter()
    for ch in targets:
        print(store.get(ch))
    print("stats", store.stats(), "%.3f ms" % ((time.perf_counter() - started) * 1000))
