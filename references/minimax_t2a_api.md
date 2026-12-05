# MiniMax T2A 异步语音合成 API 参考

文档入口：https://platform.minimaxi.com/docs/api-reference/speech-t2a-async-create

## 三个接口

| 步骤 | 方法 | URL |
|------|------|-----|
| 创建任务 | POST | `https://api.minimaxi.com/v1/t2a_async_v2` |
| 查询状态 | GET | `https://api.minimaxi.com/v1/query/t2a_async_query_v2?task_id={task_id}` |
| 文件检索 | GET | `https://api.minimaxi.com/v1/files/retrieve?file_id={file_id}` |

⚠️ **已知坑**：
1. **查询接口真实路径文档里没写清楚**（页面只显示 "GET /v1"）。实际路径是 `/v1/query/t2a_async_query_v2`，不是直觉上的 `/v1/t2a_async_query`（后者返回 404 page not found）。若路径再次变更，用以下命令从文档页 HTML 中提取真实路径：
   ```bash
   curl -s 'https://platform.minimaxi.com/docs/api-reference/speech-t2a-async-query' \
     | grep -oE 'https://api\.minimaxi\.com[^"'"'"' ]*' | sort -u
   ```
2. 下载链接是 **OSS 签名 URL，9 小时有效**，下载时**不要带 Authorization 头**（带了可能报错）。
3. 任务产物是 **tar 包**，内含三个文件：`*.mp3`（音频）、`*.titles`（逐句字幕 JSON）、`*.extra`（元数据 JSON）。

## 创建任务请求体

```json
{
  "model": "speech-2.8-hd",
  "text": "待合成文本，可插入(laughs)等语气词标签",
  "language_boost": "auto",
  "voice_setting": { "voice_id": "audiobook_female_1", "speed": 1, "vol": 1, "pitch": 1 },
  "audio_setting": { "audio_sample_rate": 32000, "bitrate": 128000, "format": "mp3", "channel": 2 }
}
```

- model 可选：`speech-2.8-hd` / `speech-2.8-turbo` / `speech-2.6-hd` / `speech-2.6-turbo` / `speech-02-hd` / `speech-02-turbo` / `speech-01-hd` / `speech-01-turbo`
- text 最长 5 万字符；`text` 与 `text_file_id` 二选一
- language_boost 可设 `auto` 或具体语种（中文 `Chinese`，粤语 `Chinese,Yue`）
- speed/vol/pitch 范围 [0.5, 2]

## 语气词标签（仅 speech-2.8 系列支持）

| 标签 | 含义 | 标签 | 含义 |
|------|------|------|------|
| `(laughs)` | 笑声 | `(sighs)` | 叹气 |
| `(chuckle)` | 轻笑 | `(crying)` | 抽泣 |
| `(coughs)` | 咳嗽 | `(sniffs)` | 吸鼻子 |
| `(breath)` | 正常换气 | `(gasps)` | 倒吸气 |
| `(pant)` | 喘气 | `(humming)` | 哼唱 |
| `(inhale)` | 吸气 | `(whistles)` | 口哨 |
| `(exhale)` | 呼气 | `(sneezes)` | 打喷嚏 |
| `(groans)` | 呻吟 | `(applause)` | 鼓掌 |
| `(emm)` | 嗯 | `(snorts)` | 喷鼻息 |

用法：直接嵌入文本，如「大家都哈哈大笑(laughs)。」「"不见了(crying)！我的公主装不见了！"」。儿童绘本建议每千字 5–8 处，放在情绪对应的句子处。

## 响应

创建任务成功返回 `task_id`、`file_id`（两者通常相同）、`task_token`、`usage_characters`（计费字符数）。

查询状态 `status` 取值：`Processing` / `Success` / `Failed` / `Expired`（限 10 QPS，建议 5 秒轮询一次，一般 1-3 分钟完成）。

## 儿童绘本推荐参数

- model: `speech-2.8-hd`（要用语气词标签必须选 2.8 系列）
- voice_id: `audiobook_female_1`（有声书女声，温柔亲切）
- 1500 字左右的故事约计费 3000 字符（语气词标签等会计入计费字符），生成音频约 6 分钟
