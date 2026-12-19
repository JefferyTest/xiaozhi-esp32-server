#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 edge-tts.com 的 Voice 清单（含试听 mp3）同步进 ai_tts_voice（TTS_EdgeTTS）。

用法:
    python sync_edge_voices.py [--out edge_voice_sync.sql]

行为:
    1. 抓取 edge-tts.com 首页 -> 定位 EdgeTTS 主逻辑 JS -> 解析内嵌音色对象(322 条);
    2. 试听地址规则(站内 JS 实证): https://staticok.oss-cn-hangzhou.aliyuncs.com/audio/samples/{voice}.mp3
    3. 生成 SQL: 库中已有音色只更新 voice_demo; 库中没有的音色整行新增(id=md5, 不碰旧行其它字段);
       生成前对全部试听地址做 HEAD 校验, 失效地址不写入(旧值保留/新行置 NULL);
       通过临时表 + LEFT JOIN 实现, 可重复执行(幂等)。

执行(在容器内导入, 避开宿主机终端编码丢字):
    docker cp edge_voice_sync.sql xiaozhi-esp32-server-db:/tmp/edge_voice_sync.sql
    docker exec xiaozhi-esp32-server-db sh -c \
        'mysql --default-character-set=utf8mb4 -uroot -p123456 xiaozhi_esp32_server < /tmp/edge_voice_sync.sql'
"""
import argparse
import hashlib
import json
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor

HOME = "https://edge-tts.com/"
FALLBACK_JS = "/_astro/EdgeTTS.astro_astro_type_script_index_0_lang.DBqWn90c.js"
MODEL_ID = "TTS_EdgeTTS"
DEMO_TPL = "https://staticok.oss-cn-hangzhou.aliyuncs.com/audio/samples/%s.mp3"


def fetch(url, retries=3):
    last = None
    for _ in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read().decode("utf-8")
        except Exception as e:  # 站点偶发慢响应, 重试
            last = e
    raise last


def load_voices():
    js_path = FALLBACK_JS
    try:
        html = fetch(HOME)
        m = re.search(r'src="(/_astro/EdgeTTS[^"]+\.js)"', html)
        if m:
            js_path = m.group(1)
    except Exception:
        pass  # 首页抓不到时用已知 JS 路径
    js = fetch("https://edge-tts.com" + js_path)
    m = re.search(r"const i=(\{.*?\});var o=null", js, re.S)
    if not m:
        raise SystemExit("未找到内嵌音色对象")
    obj = re.sub(r'([{,])([A-Za-z_][A-Za-z0-9_]*):', r'\1"\2":', m.group(1))
    data = json.loads(obj)
    rows = []
    for _lang, genders in data.items():
        for _gender, items in genders.items():
            rows.extend(items)
    return rows


def languages_of(v):
    n = v["name"]
    if n.startswith("zh-CN-liaoning"):
        return "辽宁"
    if n.startswith("zh-CN-shaanxi"):
        return "陕西"
    if n.startswith("zh-CN"):
        return "普通话"
    if n.startswith("zh-HK"):
        return "粤语"
    return "%s-%s" % (v["language"], v["region"])


def name_of(v):
    prefix = "EdgeTTS男声-" if v["gender"] == "Male" else "EdgeTTS女声-"
    cand = prefix + v["chracter"]
    if len(cand) <= 20:  # name 列 VARCHAR(20)
        return cand
    return v["chracter"].replace("Multilingual", "Multi")[:20]


def q(s):
    if s is None:
        return "NULL"
    return "'" + s.replace("\\", "\\\\").replace("'", "''") + "'"


def demo_alive(url):
    for _ in range(2):
        try:
            req = urllib.request.Request(url, method="HEAD",
                                         headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status == 200
        except urllib.error.HTTPError as e:
            return e.code == 200
        except Exception:
            continue
    return False


def check_demos(rows):
    urls = [DEMO_TPL % v["name"] for v in rows]
    with ThreadPoolExecutor(max_workers=16) as ex:
        return list(ex.map(demo_alive, urls))


def build_sql(rows, alive):
    values = []
    for i, v in enumerate(rows):
        vid = hashlib.md5((MODEL_ID + v["name"]).encode("utf-8")).hexdigest()
        demo = (DEMO_TPL % v["name"]) if alive[i] else None
        values.append("(%s,%s,%s,%s,%s,%s,%d)" % (
            q(vid), q(name_of(v)), q(v["name"]), q(languages_of(v)),
            q(demo), q(v["gender"]), 1000 + i))
    return """-- edge-tts.com Voice 清单同步 (生成: sync_edge_voices.py)
-- 已有音色仅更新 voice_demo; 缺失音色新增; 可重复执行
SET NAMES utf8mb4;
START TRANSACTION;
CREATE TEMPORARY TABLE tmp_edge_voice (
  id VARCHAR(32) PRIMARY KEY,
  name VARCHAR(20),
  tts_voice VARCHAR(50),
  languages VARCHAR(50),
  voice_demo VARCHAR(500),
  remark VARCHAR(255),
  sort INT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO tmp_edge_voice VALUES
%s;
UPDATE ai_tts_voice a JOIN tmp_edge_voice t ON a.tts_voice = t.tts_voice
SET a.voice_demo = t.voice_demo
WHERE a.tts_model_id = '%s' AND t.voice_demo IS NOT NULL;
INSERT INTO ai_tts_voice
  (id, tts_model_id, name, tts_voice, languages, voice_demo, remark, sort, create_date)
SELECT t.id, '%s', t.name, t.tts_voice, t.languages, t.voice_demo, t.remark, t.sort, NOW()
FROM tmp_edge_voice t
LEFT JOIN ai_tts_voice a
  ON a.tts_voice = t.tts_voice AND a.tts_model_id = '%s'
WHERE a.id IS NULL;
COMMIT;
DROP TEMPORARY TABLE IF EXISTS tmp_edge_voice;
SELECT COUNT(*) AS edge_total,
       SUM(voice_demo IS NOT NULL AND voice_demo <> '') AS with_demo
FROM ai_tts_voice WHERE tts_model_id = '%s';
""" % (",\n".join(values), MODEL_ID, MODEL_ID, MODEL_ID, MODEL_ID)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="edge_voice_sync.sql")
    args = ap.parse_args()
    rows = load_voices()
    alive = check_demos(rows)
    missing = [v["name"] for v, ok in zip(rows, alive) if not ok]
    sql = build_sql(rows, alive)
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(sql)
    print("voices:", len(rows))
    print("demo_missing:", len(missing), missing)
    print("sql:", args.out)


if __name__ == "__main__":
    main()