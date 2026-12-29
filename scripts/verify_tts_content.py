#!/usr/bin/env python3
"""校验 TTS 产物（字幕 JSON）与上传文本是否一致，防止 MP3 内容与文稿差别巨大。

用法:
    python3 verify_tts_content.py <字幕.json> <上传文本.txt> [mp3文件]

检查项:
  1. 字幕拼接文本与上传文本逐字一致（忽略空白差异）
  2. 语气词标签数量一致
  3. 字幕段落数与总时长
  4. 提供 mp3 文件时：字幕总时长与 afinfo 实测时长对账（差 > 2s 报警）

退出码: 0 = 通过, 1 = 不一致（建议排查文本后重新上传合成）
"""
import json
import os
import re
import subprocess
import sys

TAG_RE = r"\((?:chuckle|laughs|crying|sniffs|sighs|gasps|humming|clears_throat|whispers|exhales)\)"


def norm(s: str) -> str:
    return re.sub(r"\s", "", s)


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 1
    sub_path, text_path = sys.argv[1], sys.argv[2]
    mp3_path = sys.argv[3] if len(sys.argv) > 3 else None

    with open(sub_path, encoding="utf-8") as f:
        data = json.load(f)
    with open(text_path, encoding="utf-8") as f:
        source = f.read().strip()

    # 兼容可能的包裹结构（{titles: [...]} / {data: [...]}）
    if isinstance(data, dict):
        for k in ("titles", "subtitles", "data"):
            if isinstance(data.get(k), list):
                data = data[k]
                break

    sub_text = "".join(seg.get("text", "") for seg in data)
    a, b = norm(source), norm(sub_text)
    ok = True

    print(f"上传文本（去空白）: {len(a)} 字")
    print(f"字幕拼接（去空白）: {len(b)} 字")

    if a == b:
        print("内容一致: 逐字匹配 ✓")
    else:
        ok = False
        print("内容不一致 ✗")
        for i in range(min(len(a), len(b))):
            if a[i] != b[i]:
                print(f"  首个差异 @ {i}: 上传[...{a[max(0, i - 10):i + 10]}...] vs 字幕[...{b[max(0, i - 10):i + 10]}...]")
                break
        else:
            print(f"  前缀相同，长度差 {len(a) - len(b)} 字")
        print("  建议: 排查上传文本是否被截断/漏段，修复后重新上传合成")

    n_src = len(re.findall(TAG_RE, source))
    n_sub = len(re.findall(TAG_RE, sub_text))
    line = f"语气词标签: 上传 {n_src} 处 / 字幕 {n_sub} 处"
    print(line + (" ✓" if n_src == n_sub else " ✗"))

    if data:
        t_sub = data[-1].get("time_end", 0) / 1000
        gaps = [
            (data[i].get("time_end", 0), data[i + 1].get("time_begin", 0))
            for i in range(len(data) - 1)
        ]
        max_gap = max((g2 - g1 for g1, g2 in gaps), default=0) / 1000
        print(f"字幕: {len(data)} 段，总时长 {t_sub:.1f}s，段间最大停顿 {max_gap:.1f}s")

    if mp3_path and os.path.exists(mp3_path):
        out = subprocess.run(["afinfo", mp3_path], capture_output=True, text=True).stdout
        m = re.search(r"estimated duration:\s*([\d.]+)", out)
        if m:
            t_mp3 = float(m.group(1))
            diff = abs(t_mp3 - t_sub)
            line = f"MP3 实测时长: {t_mp3:.1f}s，与字幕差 {diff:.1f}s"
            print(line + (" ✓" if diff <= 2 else " ✗（时长对不上，可能有截断）"))
        else:
            print("警告: afinfo 未能读取 MP3 时长")

    print("校验结果:", "通过 ✓" if ok else "未通过 ✗")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
