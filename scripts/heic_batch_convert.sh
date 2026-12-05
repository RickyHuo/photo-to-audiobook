#!/bin/bash
# 批量将绘本照片 HEIC 转 JPEG 并旋转 180°（绘本平放拍摄导致画面倒置）
# 用法: ./heic_batch_convert.sh <照片目录>
# 产物: <照片目录>/jpg/（未旋转）、<照片目录>/jpg_rotated/（正立，供 Read 工具读取）

set -euo pipefail

DIR="${1:?用法: $0 <照片目录>}"
cd "$DIR"

mkdir -p jpg jpg_rotated

# Step 1: HEIC -> JPEG（压缩质量 80，足够 OCR 识别）
if ls *.HEIC *.heic >/dev/null 2>&1; then
    sips -s format jpeg -s formatOptions 80 *.HEIC *.heic --out jpg/ 2>/dev/null || true
fi

# 已有 jpg 但未转换的也纳入
cp -n *.jpg jpg/ 2>/dev/null || true

# Step 2: 旋转 180°（注意：必须先转 JPEG 再旋转，HEIC 直接旋转可能失败）
cd jpg
for f in *.jpg; do
    [ -e "$f" ] || continue
    sips -r 180 "$f" --out "../jpg_rotated/$f" >/dev/null 2>&1
done

echo "完成。正立图片位于: $DIR/jpg_rotated/（共 $(ls ../jpg_rotated | wc -l | tr -d ' ') 张）"
