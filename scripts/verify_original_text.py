#!/usr/bin/env python3
"""校验「完善版逐字稿」是否完整保留了原文的所有句子。

用途：生成完善版/扩写版后运行，确保原文一字未改。
用法: python3 verify_original_text.py <原文.txt> <待校验版本.txt>
退出码: 0 = 全部保留; 1 = 有未保留句子（会逐句打印）

原理：把原文按 。！？ 分句、去掉空白与首尾引号后，逐句在待校验版
本中做子串匹配（引号归一化为英文双引号后比较）。
"""
import re
import sys


def norm(s: str) -> str:
    s = re.sub(r"\s", "", s)
    s = s.replace("\u201c", '"').replace("\u201d", '"')
    return s.strip('"')


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 1

    orig_path, check_path = sys.argv[1], sys.argv[2]
    with open(orig_path, encoding="utf-8") as f:
        orig = f.read()
    with open(check_path, encoding="utf-8") as f:
        check = f.read()

    check_norm = norm(check)
    missing = 0
    for line in orig.strip().split("\n"):
        for sent in re.split(r"(?<=[。！？])", line):
            s = norm(sent)
            if len(s) >= 4 and s not in check_norm:
                print("未保留:", sent)
                missing += 1

    check_chars = len(re.sub(r"\s", "", check))
    print(f"待校验版本字数（不含空白）: {check_chars}")
    print(f"未原样保留的句子数: {missing}")
    if missing == 0:
        print("校验通过：原文全部句子原样保留 ✓")
        return 0
    print("校验未通过：请修复上述句子（新增描述必须是独立句，不能改写原句）")
    return 1


if __name__ == "__main__":
    sys.exit(main())
