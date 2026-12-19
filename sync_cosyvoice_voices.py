# -*- coding: utf-8 -*-
"""同步百炼 CosyVoice 官方音色表(含试听链接)到面板音色库 ai_tts_voice。

示例脚本(评审版): 默认只生成 SQL 文件, 不连数据库、不执行任何写操作。
数据来源: https://help.aliyun.com/zh/model-studio/cosyvoice-voice-list
目标表结构: main/manager-api/.../db/changelog/202503141346.sql (ai_tts_voice)
既有种子数据: 202509161701.sql (TTS_AliBLStreamTTS_0001~..., voice_demo 为 NULL)

用法:
  python sync_cosyvoice_voices.py --out sample.sql                 # 在线抓页并生成 SQL
  python sync_cosyvoice_voices.py --html page.html --out sample.sql  # 用已下载的 HTML
  python sync_cosyvoice_voices.py --section cosyvoice-v3-flash --model-id TTS_AliBLStreamTTS

生成策略(先清后全量插入, 破坏性, 执行前确认角色音色引用):
  1) DELETE: 清空该 tts_model_id 下全部旧音色行;
  2) INSERT: 官方表全量直插, id 用 md5(model_id|voice) 保证 32 位且稳定, 不与旧种子 ID 复用,
     避免角色旧引用静默指向错误音色(旧引用会失效, 需在角色配置重选音色)。
"""
import argparse
import hashlib
import html as html_mod
import json
import re
import urllib.request

DOC_URL = "https://help.aliyun.com/zh/model-studio/cosyvoice-voice-list"
DEFAULT_MODEL_ID = "TTS_AliBLStreamTTS"  # 面板中阿里百炼流式TTS的模型配置ID, 按需改


def fetch_html(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read().decode("utf-8", "replace")


def extract_content(raw):
    """页面正文藏在 window.__ICE_PAGE_PROPS__ 的 JSON content 字段里(转义HTML)。"""
    key = '"content":"'
    start = raw.index(key) + len(key)
    out, esc = [], False
    for ch in raw[start:]:
        if esc:
            out.append(ch)
            esc = False
        elif ch == "\\":
            out.append(ch)
            esc = True
        elif ch == '"':
            break
        else:
            out.append(ch)
    return json.loads('"' + "".join(out) + '"')


def strip_tags(s):
    return html_mod.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def map_languages(s):
    """官方语言描述 -> 面板既有种子行的语言写法(保持风格一致)。"""
    s = s.strip()
    if "普通话" in s or s == "中文":
        return "中文及中英文混合" if "英文" in s else "中文"
    for tag, label in (("粤语", "中文(粤语)及中英文混合"), ("东北", "中文(东北)及中英文混合"),
                       ("闽南", "中文(闽南)及中英文混合"), ("陕西", "中文(陕西)及中英文混合"),
                       ("四川", "中文(四川)及中英文混合"), ("天津", "中文(天津)及中英文混合")):
        if tag in s:
            return label
    return s[:50]


def parse_section(content, section):
    m = re.search(r'<h2 id="%s">' % re.escape(section), content)
    if not m:
        raise SystemExit("未找到章节 %s, 页面结构可能已变化" % section)
    rest = content[m.end():]
    nxt = re.search(r"<h2 ", rest)
    body = rest[: nxt.start()] if nxt else rest
    rows, scene = [], ""
    for tr in body.split("<tr>")[1:]:
        name = re.search(r"<strong>名称</strong>：([^<]+)", tr)
        voice = re.search(r"<code>([^<]+)</code>", tr)
        if not name or not voice:
            continue
        trait = re.search(r"<strong>特质</strong>：([^<]+)", tr)
        lang = re.search(r"<strong>语言</strong>：([^<]+)", tr)
        demo = re.search(r'data-src="([^"]+)"', tr) or re.search(r'src="(http[^"]+)"', tr)
        sc = re.match(r'<td(?: rowspan="\d+")?><p>([^<]+)</p>', tr)
        if sc:
            scene = strip_tags(sc.group(1))
        region = strip_tags(tr.split("</td>")[-2]) if tr.count("</td>") >= 2 else ""
        rows.append({
            "name": strip_tags(name.group(1)),
            "voice": voice.group(1).strip(),
            "trait": strip_tags(trait.group(1)) if trait else "",
            "lang_raw": strip_tags(lang.group(1)) if lang else "",
            "scene": scene,
            "region": region,
            "demo": demo.group(1) if demo else "",
        })
    return rows


def sql_str(v):
    return "NULL" if v is None or v == "" else "'" + v.replace("\\", "\\\\").replace("'", "''") + "'"


def build_sql(rows, model_id):
    lines = ["-- 由 sync_cosyvoice_voices.py 生成: 官方音色表 -> ai_tts_voice (先清后全量插入)",
             "-- 目标模型配置: %s" % model_id,
             "-- 警告: DELETE 会清空该模型下旧音色行, 角色已绑定的旧音色ID将失效, 执行后需在角色配置重选音色",
             "DELETE FROM `ai_tts_voice` WHERE `tts_model_id`=%s;" % sql_str(model_id)]
    for i, r in enumerate(rows, 1):
        name = ("%s-%s" % (r["name"], r["trait"]))[:20]  # name 列 VARCHAR(20)
        langs = map_languages(r["lang_raw"])
        remark = ("特质:%s; 场景:%s; 语言:%s; 地域:%s" % (r["trait"], r["scene"], r["lang_raw"], r["region"]))[:255]
        demo = r["demo"] or None
        new_id = hashlib.md5(("%s|%s" % (model_id, r["voice"])).encode()).hexdigest()
        lines.append(
            "INSERT INTO `ai_tts_voice` (`id`,`tts_model_id`,`name`,`tts_voice`,`languages`,`voice_demo`,`remark`,`sort`,`create_date`) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%d,NOW());"
            % (sql_str(new_id), sql_str(model_id), sql_str(name), sql_str(r["voice"]),
               sql_str(langs), sql_str(demo), sql_str(remark), i))
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--html", help="已下载的页面 HTML 路径(缺省在线抓取)")
    ap.add_argument("--section", default="cosyvoice-v2", help="官方页章节 id, 默认 cosyvoice-v2")
    ap.add_argument("--model-id", default=DEFAULT_MODEL_ID, help="面板 ai_model_config 中 TTS 配置 ID")
    ap.add_argument("--out", default="cosyvoice_voices_sync.sql", help="输出 SQL 文件")
    ap.add_argument("--limit", type=int, default=3, help="控制台预览条数")
    args = ap.parse_args()

    raw = open(args.html, encoding="utf-8").read() if args.html else fetch_html(DOC_URL)
    rows = parse_section(extract_content(raw), args.section)
    if not rows:
        raise SystemExit("章节 %s 未解析到音色行" % args.section)
    sql = build_sql(rows, args.model_id)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(sql)
    missing = [r["voice"] for r in rows if not r["demo"]]
    print("章节=%s 音色数=%d 缺试听链接=%d 输出=%s" % (args.section, len(rows), len(missing), args.out))
    if missing:
        print("缺试听:", ", ".join(missing))
    for r in rows[: args.limit]:
        print("  %s | %s | %s | %s" % (r["voice"], r["name"], r["lang_raw"], r["demo"] or "(无试听)"))


if __name__ == "__main__":
    main()