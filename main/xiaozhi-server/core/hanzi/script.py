"""汉字讲解稿模板。

要点：文案必须是确定性的，否则 TTS 音频无法按键复用。
所有句子只依赖字典字段，不调用大模型；模板版本参与缓存键。
"""

import hashlib

TEMPLATE_VERSION = "tpl_v1"


OPENERS = (
    "我们来学「{char}」字。",
    "下面我们看看「{char}」字。",
    "来认识一下「{char}」字。",
)

GUIDES = (
    "看屏幕上的笔顺，跟着写一写吧。",
    "跟着屏幕上的笔顺，我们一起写一遍。",
    "先看笔顺动画，再动手写一写。",
)


def _pick(options, char):
    """按字符码点稳定选择，保证同一个字每次文案一致。"""
    return options[ord(char) % len(options)]


def _version(style):
    """模板指纹：改了文案，旧的讲解稿缓存自动失效。"""
    raw = "|".join((TEMPLATE_VERSION, style) + OPENERS + GUIDES)
    fingerprint = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:8]
    return "%s-%s:%s" % (TEMPLATE_VERSION, fingerprint, style)


def _join(names, sep="、"):
    if not names:
        return ""
    return sep.join(names)


def _reading_sentence(entry):
    char = entry["char"]
    pinyins = [p for p in (entry.get("pinyin_list") or []) if p]
    if not pinyins:
        return ""
    if len(pinyins) == 1:
        return "它读 %s。" % pinyins[0]
    return "这个字有几个读音：%s。" % _join(pinyins[:3])


def _shape_sentence(entry):
    parts = []
    strokes = entry.get("stroke_count") or 0
    if strokes:
        parts.append("一共 %d 画" % strokes)
    structure = entry.get("structure") or ""
    if structure:
        parts.append("是%s结构" % structure if structure != "独体" else "是独体字")
    if not parts:
        return ""
    return "，".join(parts) + "。"


def _meaning_sentence(entry):
    defs = [d for d in (entry.get("definitions") or []) if d]
    if not defs:
        return ""
    return "意思是：%s。" % defs[0].rstrip("。")


NOISE_MARKERS = (
    "variant", "surname", "abbr", "old ", "archaic", "see also", "see ",
    "used in", "place name", "county", "province", "japanese", "korea",
    "taiwan pr", "erhua", "same as", "also written", "also pr",
)


def _is_noise(note):
    """CEDICT 英文释义里混着专名、异体、地名，念出来会很怪，先剔掉。"""
    if not note:
        return False
    low = note.lower()
    if any(marker in low for marker in NOISE_MARKERS):
        return True
    # 专名：释义里有首字母大写的英文单词（Qiantang / Ainu）
    for token in note.replace(",", " ").split():
        if len(token) > 1 and token[0].isupper() and token[1:].islower():
            return True
    return False


def _pick_words(entry, limit=2):
    """挑适合朗读的组词：中文释义优先、双字词优先、读音跟着主读音优先。"""
    words = [w for w in (entry.get("words") or []) if w.get("word")]
    words = [w for w in words if not _is_noise(w.get("note") or "")]
    if not words:
        return []
    primary = ((entry.get("pinyin_list") or [""])[0] or "").replace(" ", "")[:2].lower()

    def score(w):
        text = w.get("word") or ""
        note = w.get("note") or ""
        s = 0
        if any("\u4e00" <= ch <= "\u9fff" for ch in note):
            s += 4
        if primary and (w.get("pinyin") or "").replace(" ", "").lower().startswith(primary):
            s += 2
        if len(text) == 2:
            s += 2
        if "儿" in text:
            s -= 1
        return s

    ranked = sorted(words, key=score, reverse=True)
    return [w["word"] for w in ranked[:limit]]


def _words_sentence(entry):
    picked = _pick_words(entry)
    if not picked:
        return ""
    return "可以组词：%s。" % _join(picked)


def _tips_sentence(entry):
    tips = [t for t in (entry.get("tips") or []) if t]
    if not tips:
        return ""
    return tips[0].rstrip("。") + "。"


def render(entry, style="child"):
    """把一条字典记录渲染成可直接交给 TTS 的口语稿。

    style:
        full  完整讲解（默认）
        short 只讲读音和笔画，用于重复学习
    """
    if not entry:
        return ""
    char = entry["char"]
    sentences = [(_pick(OPENERS, char)).format(char=char)]
    for part in (
        _reading_sentence(entry),
        _shape_sentence(entry),
    ):
        if part:
            sentences.append(part)
    if style != "short":
        for part in (
            _meaning_sentence(entry),
            _words_sentence(entry),
            _tips_sentence(entry),
        ):
            if part:
                sentences.append(part)
    sentences.append(_pick(GUIDES, char))
    return "".join(sentences)


def get_script(store, char, style="child"):
    """取讲解稿：优先读 SQLite 缓存，未命中则生成并写回。

    缓存版本号带文案指纹，改模板后旧稿自动失效，不会读到过期文本。
    """
    entry = store.get(char)
    if entry is None:
        return ""
    version = _version(style)
    cached = store.get_script(char, version)
    if cached:
        return cached
    text = render(entry, style=style)
    if text:
        store.save_script(char, version, text)
    return text


if __name__ == "__main__":
    import sys

    sys.path.insert(0, r"D:\github\xiaozhi-esp32-server\main\xiaozhi-server")
    from core.hanzi.store import get_store

    store = get_store()
    for ch in (sys.argv[1:] or ["行", "永", "瓤", "学"]):
        print(ch, "->", get_script(store, ch))
