#!/usr/bin/env python3
"""轮询 MiniMax T2A 任务状态，完成后下载并解压 MP3。

用法:
    MINIMAX_API_KEY='sk-...' python3 tts_poll_download.py <task_id> <输出.mp3>

流程:
    1. GET /v1/query/t2a_async_query_v2?task_id=  每 5 秒轮询（该接口限 10 QPS）
    2. 状态 Success 后 GET /v1/files/retrieve?file_id= 获取 OSS 签名下载链接（9 小时有效）
    3. 下载 tar 包（内含 mp3 / titles 字幕 JSON / extra JSON），解压提取 mp3 与字幕

注意: OSS 签名 URL 下载时不要带 Authorization 头。
"""
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request

QUERY_URL = "https://api.minimaxi.com/v1/query/t2a_async_query_v2?task_id={}"
RETRIEVE_URL = "https://api.minimaxi.com/v1/files/retrieve?file_id={}"


def api_get_json(url: str, api_key: str) -> dict:
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {api_key}"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 1

    api_key = os.environ.get("MINIMAX_API_KEY")
    if not api_key:
        print("ERROR: 请先设置环境变量 MINIMAX_API_KEY")
        return 1

    task_id, out_mp3 = sys.argv[1], sys.argv[2]

    # 1. 轮询
    for i in range(1, 121):
        try:
            body = api_get_json(QUERY_URL.format(task_id), api_key)
        except urllib.error.HTTPError as e:
            print(f"[{i}] HTTP {e.code}: {e.read().decode('utf-8', errors='replace')[:200]}")
            time.sleep(5)
            continue
        status = body.get("status", "")
        print(f"[{i}] status = {status}")
        if status.lower() == "success":
            break
        if status.lower() in ("failed", "expired"):
            print(json.dumps(body, ensure_ascii=False, indent=2))
            return 2
        time.sleep(5)
    else:
        print("超时：任务长时间处于 Processing")
        return 3

    # 2. 拿下载链接
    file_id = body.get("file_id") or task_id
    rb = api_get_json(RETRIEVE_URL.format(file_id), api_key)
    fobj = rb.get("file") or rb
    download_url = fobj.get("download_url")
    if not download_url:
        print("ERROR: 未获取到 download_url")
        print(json.dumps(rb, ensure_ascii=False, indent=2))
        return 4

    # 3. 下载 tar 并解压（OSS 签名 URL 不带 Authorization 头）
    with tempfile.TemporaryDirectory() as tmp:
        tar_path = os.path.join(tmp, "out.tar")
        req = urllib.request.Request(download_url)  # no auth header
        with urllib.request.urlopen(req, timeout=300) as resp, open(tar_path, "wb") as f:
            f.write(resp.read())

        with tarfile.open(tar_path) as tar:
            tar.extractall(tmp)

        # 找 mp3 和 titles
        mp3_path = titles_path = None
        for root, _dirs, files in os.walk(tmp):
            for fn in files:
                if fn.endswith(".mp3") and not mp3_path:
                    mp3_path = os.path.join(root, fn)
                elif fn.endswith(".titles") and not titles_path:
                    titles_path = os.path.join(root, fn)

        if not mp3_path:
            print("ERROR: tar 包中未找到 mp3")
            return 5

        subprocess.run(["cp", mp3_path, out_mp3], check=True)
        print(f"MP3 已保存: {out_mp3} ({os.path.getsize(out_mp3)} bytes)")
        if titles_path:
            sub_out = os.path.splitext(out_mp3)[0] + "_字幕.json"
            subprocess.run(["cp", titles_path, sub_out], check=True)
            print(f"字幕已保存: {sub_out}")

    print("完成。可用 afinfo 查看时长。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
