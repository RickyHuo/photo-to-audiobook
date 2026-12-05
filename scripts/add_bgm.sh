#!/bin/bash
# 给朗读 MP3 添加背景音乐（BGM 循环 + 音量压低 + 淡入淡出）
#
# 用法:
#   ./add_bgm.sh <朗读.mp3> <背景音乐.mp3> <输出.mp3> [BGM音量(0-1,默认0.18)]
#
# 效果:
#   - 朗读声保持原音量为主轨
#   - BGM 自动循环/裁剪到与朗读等长
#   - BGM 淡入 2s、结尾随朗读淡出 3s
#   - 输出 128kbps 立体声 MP3（与朗读格式一致）
set -euo pipefail

VOICE="$1"
BGM="$2"
OUT="$3"
VOL="${4:-0.18}"

if [ ! -f "$VOICE" ] || [ ! -f "$BGM" ]; then
  echo "ERROR: 找不到输入文件" >&2
  echo "用法: $0 <朗读.mp3> <背景音乐.mp3> <输出.mp3> [BGM音量(0-1,默认0.18)]" >&2
  exit 1
fi

# 朗读时长（秒）
DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$VOICE")

ffmpeg -y -i "$VOICE" -stream_loop -1 -i "$BGM" \
  -filter_complex "
    [1:a]volume=${VOL},afade=t=in:st=0:d=2,afade=t=out:st=$(python3 -c "print(max(0, ${DUR%%.*} - 3))"):d=3[bgm];
    [0:a][bgm]amix=inputs=2:duration=first:dropout_transition=3:weights=1 0.8[aout]
  " \
  -map "[aout]" -t "$DUR" \
  -ar 32000 -b:a 128000 -ac 2 \
  "$OUT" 2>&1 | grep -E "^(ERROR|size=|Output)" || true

echo "完成: $OUT (朗读 ${DUR%.*}s, BGM音量 ${VOL})"
