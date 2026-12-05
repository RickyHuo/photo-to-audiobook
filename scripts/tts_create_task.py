#!/usr/bin/env python3
"""创建 MiniMax T2A 异步语音合成任务。

用法:
    MINIMAX_API_KEY='sk-...' python3 tts_create_task.py <输入文本.txt> [model] [voice_id]

默认参数（儿童绘本场景）:
    model    = speech-2.8-hd     # 支持语气词标签的高清模型
    voice_id = audiobook_female_1

API Key 通过环境变量 MINIMAX_API_KEY 传入，不落盘。
成功后打印 task_id / file_id（记下来，供 tts_poll_download.py 使用）。
"""
import json
import os
import sys
import urllib.request

API_URL = "https://api.minimaxi.com/v1/t2a_async_v2"


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 1

    api_key = os.environ.get("MINIMAX_API_KEY")
    if not api_key:
        print("ERROR: 请先设置环境变量 MINIMAX_API_KEY")
        return 1

    text_path = sys.argv[1]
    model = sys.argv[2] if len(sys.argv) > 2 else "speech-2.8-hd"
    voice_id = sys.argv[3] if len(sys.argv) > 3 else "audiobook_female_1"

    with open(text_path, encoding="utf-8") as f:
        text = f.read().strip()
    if not text:
        print("ERROR: 输入文本为空")
        return 1
    print(f"Text length: {len(text)} chars, model={model}, voice={voice_id}")

    payload = {
        "model": model,
        "text": text,
        "language_boost": "auto",
        "voice_setting": {"voice_id": voice_id, "speed": 1, "vol": 1, "pitch": 1},
        "audio_setting": {
            "audio_sample_rate": 32000,
            "bitrate": 128000,
            "format": "mp3",
            "channel": 2,
        },
    }

    req = urllib.request.Request(
        API_URL,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            print(json.dumps(body, ensure_ascii=False, indent=2))
            if body.get("base_resp", {}).get("status_code", -1) == 0:
                print(f"\n下一步: MINIMAX_API_KEY=... python3 tts_poll_download.py {body.get('task_id')} <输出.mp3>")
                return 0
            return 1
    except urllib.error.HTTPError as e:
        print(f"HTTP {e.code}")
        print(e.read().decode("utf-8", errors="replace"))
        return 1


if __name__ == "__main__":
    sys.exit(main())
