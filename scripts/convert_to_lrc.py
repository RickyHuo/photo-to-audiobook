#!/usr/bin/env python3
"""把 MiniMax TTS 字幕 JSON 转成 LRC 字幕。

用法:
    python3 convert_to_lrc.py <字幕.json> <输出.lrc> [原文.txt] [标题]

参数:
    字幕.json  tts_poll_download.py 产出的 *_字幕.json
    输出.lrc   目标 LRC 路径
    原文.txt   可选。上传 TTS 的文本（段落间空行分隔），用于按段落边界精确切分
    标题       可选。写入 [ti:] 标签，默认取输出文件名

为什么需要原文:
    MiniMax 返回的字幕只有十几段，粒度很粗；且合成时会吞掉换行，导致标题与
    正文首句粘连（例如「樱桃分我一半天气好极了…」）。按原文段落在「去空白」
    坐标系下的偏移量切分，可还原段落边界。

LRC 格式约定:
    [ti:标题]        元信息
    [length:mm:ss]   总时长
    [mm:ss.xx]文本   每行一条，只有起始时间（标准 LRC 无结束时间）
    语气词标签（如 (chuckle)）在字幕中剥除，避免播放器显示
"""
import json
import os
import re
import sys

TAGS = re.compile(r"\([a-zA-Z]+\)")


def strip_tags(s: str) -> str:
    return TAGS.sub("", s)


def para_bounds(src_text: str):
    """返回每个段落在「去空白 + 含语气词标签」坐标系下的 (start, end)。

    坐标系必须与字幕 JSON 的 text_begin / text_end 一致（那是含标签的坐标）。
    之前按「去标签」统计，导致切点随标签数量累积偏移，越往后错位越多，
    表现为丢字与残留半截括号。
    """
    bounds, pos = [], 0
    for para in src_text.split("\n\n"):
        if not para.strip():
            continue
        n = len(re.sub(r"\s", "", para))
        bounds.append((pos, pos + n))
        pos += n
    return bounds


def split_sentences(text: str):
    """按 。！？ 拆句，并吸收紧随其后的收尾引号。"""
    parts, buf, i = [], "", 0
    while i < len(text):
        ch = text[i]
        buf += ch
        if ch in "。！？":
            j = i + 1
            while j < len(text) and text[j] in "”’\"'":
                buf += text[j]
                j += 1
            i = j
            parts.append(buf)
            buf = ""
            continue
        i += 1
    if buf.strip():
        parts.append(buf)
    return [p for p in parts if p.strip()]


def weight(s: str) -> int:
    return max(1, len(re.sub(r"\s", "", s)))


def ts_lrc(ms: float) -> str:
    ms = int(round(ms))
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"[{m:02d}:{s:02d}.{ms // 10:02d}]"


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 1

    seg_path, out_path = sys.argv[1], sys.argv[2]
    src_path = sys.argv[3] if len(sys.argv) > 3 else None
    title = sys.argv[4] if len(sys.argv) > 4 else os.path.splitext(os.path.basename(out_path))[0]

    segs = json.load(open(seg_path, encoding="utf-8"))
    bounds = para_bounds(open(src_path, encoding="utf-8").read()) if src_path else []

    # 字幕各段 text 已无空白，拼接即全局「去空白」文本（含语气词标签）。
    full = "".join(s["text"] for s in segs)
    TAG_SPANS = [(x.start(), x.end()) for x in TAGS.finditer(full)]

    def _safe_cut(idx: int) -> int:
        """切点落在语气词标签内部时，后移到标签终点（标签整块归属后一片）。

        MiniMax 会把标签计入字幕段尾部，导致 text_end 落在标签中间，
        切开后 strip_tags 只能匹配到半截，残留 "(crying" / ")" 这类碎片。
        """
        for s, e in TAG_SPANS:
            if s < idx < e:
                return e
        return idx

    # 1) 按段落边界把每个字幕段切开。
    #    关键：必须以每个字幕段自身的 [text_begin, text_end) 为基准切片。
    #    MiniMax 相邻段的坐标既可能重叠也可能有间隙，用「全局排序切点」切片会漏字
    #    （实测漏掉「，蹦蹦谁也不」等 7 处）。段落边界只用来在该段内部再细分。
    chunks = []
    for i, seg in enumerate(segs):
        t0, t1 = seg["time_begin"], seg["time_end"]
        b0 = _safe_cut(seg["text_begin"])
        b1 = _safe_cut(seg["text_end"])
        # 与下一段实际起点对齐，避免重叠或缝隙
        if i + 1 < len(segs):
            b1 = _safe_cut(segs[i + 1]["text_begin"])
        inner = sorted({_safe_cut(x) for (s, e) in bounds
                        for x in (s, e) if b0 < x < b1})
        cuts = [b0] + inner + [b1]
        pieces = [full[cuts[k]:cuts[k + 1]] for k in range(len(cuts) - 1)]
        pieces = [p for p in pieces if p.strip()]
        if not pieces:
            continue
        total = sum(weight(p) for p in pieces)
        cur = t0
        for k, piece in enumerate(pieces):
            dur = (t1 - t0) * weight(piece) / total
            end = t1 if k == len(pieces) - 1 else cur + dur
            chunks.append((cur, end, piece))
            cur = end

    # 2) 片段内再按句读拆分，时间按字数比例分配
    cues = []
    for (c0, c1, piece) in chunks:
        sents = split_sentences(strip_tags(piece))
        total = sum(weight(x) for x in sents)
        cur = c0
        for k, s in enumerate(sents):
            dur = (c1 - c0) * weight(s) / total
            end = c1 if k == len(sents) - 1 else cur + dur
            cues.append((cur, end, s.strip()))
            cur = end

    total_ms = segs[-1]["time_end"]
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(f"[ti:{title}]\n")
        f.write(f"[length:{int(total_ms // 60000):02d}:{int(total_ms % 60000 // 1000):02d}]\n")
        for b, _e, txt in cues:
            f.write(f"{ts_lrc(b)}{txt}\n")

    # 3) 自检
    mono = all(cues[i][0] <= cues[i + 1][0] for i in range(len(cues) - 1))
    empty = sum(1 for _b, _e, t in cues if not t.strip())
    joined = re.sub(r"\s", "", "".join(t for _b, _e, t in cues))
    expect = re.sub(r"\s", "", strip_tags(full))
    # 语气词标签必须被完整剥除，不得残留半截括号（如 "(gasps)" 被切成 ")"）
    residue = re.findall(r"[()（）]", joined)
    print(f"LRC 行数: {len(cues)}（原 {len(segs)} 段，{len(bounds)} 个段落）")
    print(f"总时长: {total_ms / 1000:.1f}s")
    print(f"时间单调: {mono} | 空文本条: {empty}")
    print(f"文本一致: {joined == expect}（{len(joined)} 字）")
    print(f"残留括号: {len(residue)}")
    print(f"已写出: {out_path}")
    ok = mono and empty == 0 and joined == expect and not residue
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
