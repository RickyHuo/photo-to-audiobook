---
name: photo-to-audiobook
description: 把绘本/图书的照片（HEIC/JPEG）加工成儿童故事逐字稿并生成有声书 MP3 与 LRC 字幕的完整流水线。当用户提供一组书籍或绘本照片、要求提取图中文字、生成逐字稿/连贯故事文本、调用 MiniMax 语音合成 API 生成朗读 MP3，或要求生成/转换字幕（LRC）时使用此技能。典型触发语：「读取照片生成绘本逐字稿」「提取图片里的文字」「把这些照片做成有声书」「调用 MiniMax T2A 生成 mp3」「字幕转成 lrc」。
agent_created: true
---

# Photo To Audiobook

## Overview

将用户拍摄的绘本/图书照片（常见为 iPhone HEIC 格式、平放拍摄导致画面倒置）经过：格式转换 → 旋转正立 → 逐张多模态识别（图中文字 + 画面内容）→ **先提取原文** → 生成完善版逐字稿（原文零改动 + 新增 ≤ 原文 30%，增强故事连贯性与丰满度）→ 插入语气词标签 → **返回用户确认后才上传** → 可选精简版 → 调用 MiniMax T2A 异步 API 合成有声书 MP3 → **内容校验（字幕与文稿逐字比对 + 时长对账）** → 生成 **LRC 字幕**（默认交付格式）→ 可选 BGM → 交付。

## Workflow

按顺序执行。各步骤产物均保存在照片所在目录。

### Step 1: 批量转换 HEIC 为 JPEG

使用 macOS 自带 `sips`，不要安装额外依赖：

```bash
mkdir -p <照片目录>/jpg
cd <照片目录>
sips -s format jpeg -s formatOptions 80 *.HEIC --out jpg/
```

单个文件转换（用户只给一张时）：

```bash
sips -s format jpeg -s formatOptions 90 IMG_XXXX.HEIC --out IMG_XXXX.jpg
```

### Step 2: 旋转正立后再读图（关键坑）

绘本照片几乎都是**平放拍摄**，成像是上下颠倒的，直接读图会导致文字倒置无法识别。必须先旋转 180° 再用 Read 工具查看：

```bash
mkdir -p <照片目录>/jpg_rotated
cd <照片目录>/jpg
for f in *.jpg; do sips -r 180 "$f" --out "../jpg_rotated/$f"; done
```

然后用 Read 工具逐张读取 `jpg_rotated/` 下的图片。注意：HEIC 直接旋转可能失败，务必先转 JPEG 再旋转。

### Step 3: 逐张识别并提取原文

对每张旋转后的图片：
1. **逐字转录图中的所有文字**（这是「原文」，后续任何产物不得改动）
2. 记录画面内容（角色、动作、表情、环境、颜色）供后续扩写使用

将原文按页序整理成 `原图文字提取.txt`，段落用空行分隔，不加页码标记。

### Step 4: 生成完善版逐字稿（原文零改动 + 新增 ≤ 原文 30%）

在原文基础上适当增加内容，完善整个故事的连贯性，使内容更加丰满，生成 `<书名>_完善版.txt`。**铁律**：

- 原文每一个句子（包括"XX说""XX问"这类对话标签）必须一字不差原样保留
- 所有新增描述必须是**独立句**，插在原文句子前后，不得嵌入原句内部（例如把"小蝴蝶飞飞说"改成"小蝴蝶飞飞扇着翅膀说"是违规的隐式改写）
- **补充内容总量 ≤ 原文长度 × 30%**。新增以增强连贯性和丰满度为目标，优先补在情节跳跃、场景切换处；用脚本实测新增字数，不要目测
- 用户另有限定字数（如 1500 字内）时，按 `原文实际字数 + 新增描述 ≤ min(限制, 原文 × 1.3)` 分配

**完成后必须运行校验脚本**（见 scripts/verify_original_text.py）：

```bash
python3 <skill目录>/scripts/verify_original_text.py <原文.txt> <完善版.txt>
```

输出 `未原样保留的句子数: 0` 才算通过。同时核对新增比例：

```bash
python3 -c "
import re
orig = len(re.sub(r'\s', '', open('<原文.txt>', encoding='utf-8').read()))
full = len(re.sub(r'\s', '', open('<完善版.txt>', encoding='utf-8').read()))
print(f'原文 {orig} 字，完善版 {full} 字，新增比例 {(full - orig) / orig:.1%}')"
```

新增比例超过 30% 时删减新增描述后重新校验；有未保留句子时逐句修复后重新校验。

### Step 5: 在完善版文本中插入语气词标签

在已通过校验的完善版文本中插入语气词标签增强表现力：`(chuckle)` 轻笑、`(laughs)` 大笑、`(crying)` 抽泣、`(sniffs)` 吸鼻子、`(sighs)` 叹气、`(gasps)` 倒吸气、`(humming)` 哼唱等。规则：

- 每千字 5–8 处为宜，放在情绪对应的句子末尾或句中停顿处
- 标签只能加在句子前后，不得改动或嵌入原句文字
- 建议另存为 `tts_input.txt`（后续 TTS 以此文件为输入），完善版原文件保留无标签版本

### Step 6: 返回用户确认（上传前必经关口）

**得到完善后的内容（含语气词标签）后，必须先返回给用户确认，确认通过才能上传 TTS**：

- 完整展示或交付含标签的最终文本（如 `tts_input.txt`），并说明新增比例（如"原文 X 字 + 新增 Y 字，新增 Z% ≤ 30%"）与语气词标签数量
- 用户提出修改意见 → 回到 Step 4/5 修改并重新校验，再次返回确认
- 用户明确同意（如"可以""没问题""上传吧"）→ 进入 TTS 步骤
- **未获确认前，绝不调用 tts_create_task.py**（避免浪费字符额度与合成时间）

### Step 7:（可选）生成精简版

用户要求更短版本时，压缩修饰词和列举，但保留主线情节与全部角色，字数用脚本实测，不要目测。精简版同样需经用户确认后才可用于 TTS。

### Step 8: 生成有声书 MP3（MiniMax T2A 异步 API）

**前置条件：Step 6 已获得用户对完善版内容的确认。** 需要向用户索取 **MiniMax API Key**。

用户不知道去哪里申请时，**直接给出控制台地址**：https://platform.minimax.cn/console/keys
（注册登录后点「创建新密钥」；密钥只显示一次，需立即复制保存）

注意：控制台域名是 `minimax.cn`，与脚本请求的 API 域名 `api.minimaxi.com` 不同，属正常情况，无需向用户解释。

API Key 只通过环境变量传入脚本，**绝不写入文件或记忆**。

推荐参数（儿童绘本场景，需与用户确认）：
- 模型 `speech-2.8-hd`（唯一支持语气词标签的高清系列）
- 音色 `audiobook_female_1`（有声书女声，适合童话）
- 格式 mp3 / 32000 / 128000 / channel 2

上传文本即 Step 5 产出的含标签文件（如 `tts_input.txt`），已含语气词标签、已获用户确认，直接作为 `tts_create_task.py` 的输入，**无需在上传阶段再改文本**。

执行流程（三个脚本，均可直接运行，用法见脚本头部注释）：

```bash
# 1. 创建任务（从已确认的 tts_input.txt 读文本）
MINIMAX_API_KEY='sk-...' python3 <skill目录>/scripts/tts_create_task.py <输入文本.txt> [model] [voice_id]
# 返回 task_id / file_id

# 2. 轮询 + 下载（约 1-3 分钟，每 5 秒查一次）
MINIMAX_API_KEY='sk-...' python3 <skill目录>/scripts/tts_poll_download.py <task_id> <输出.mp3>
# 自动完成：轮询 → file retrieve 拿 OSS 链接 → 下载 tar → 解压提取 mp3

# 3. 校验原文完整性（若 Step 4 未做）
python3 <skill目录>/scripts/verify_original_text.py <原文.txt> <完善版.txt>

# 4. 校验 MP3 内容与上传文本一致（必做，防止内容跑偏/截断）
python3 <skill目录>/scripts/verify_tts_content.py <输出_字幕.json> <输入文本.txt> <输出.mp3>
```

API 详细参数、已知坑（查询接口真实路径等）见 references/minimax_t2a_api.md。

### Step 9: 生成 LRC 字幕（默认交付格式）

**字幕统一交付 LRC 格式**，除非用户明确要求 SRT 或其他格式。

```bash
python3 <skill目录>/scripts/convert_to_lrc.py <字幕.json> <输出.lrc> [原文.txt] [标题]
```

- 第三个参数传上传 TTS 的文本（如 `tts_input.txt`）以启用段落边界切分，**强烈建议传**——不传会少切分、标题可能与首句粘连
- 输出含 `[ti:]`、`[length:]` 元信息与逐行 `[mm:ss.xx]文本`
- 语气词标签（如 `(chuckle)`）自动剥除，避免播放器显示
- 脚本自带自检：时间单调、无空文本条、文本与原文一致；任一不通过退出码为 2，需排查后再交付

**已知坑**：MiniMax 字幕 JSON 只有十几段、粒度很粗，且合成时会吞掉换行导致标题与正文首句粘连（如「樱桃分我一半天气好极了…」）。必须靠原文段落边界还原，不要直接拿 JSON 的段当字幕行。

### Step 10:（可选）添加背景音乐

用 ffmpeg 混音（`brew install ffmpeg` 需预先安装）：

```bash
<skill目录>/scripts/add_bgm.sh <朗读.mp3> <背景音乐.mp3> <输出.mp3> [BGM音量(0-1,默认0.18)]
```

- 朗读声为主轨，BGM 循环/裁剪到等长，音量压低（0.15–0.20 适合睡前故事），自动淡入 2s、结尾淡出 3s
- BGM 素材来源：用户提供的纯音乐（钢琴/八音盒/尤克里里等无人声）；或 incompetech.com 免版权直链（CC-BY，需在发布处署名 Kevin MacLeod），如 `https://incompetech.com/music/royalty-free/mp3-royaltyfree/Wholesome.mp3`（八音盒，适合绘本）
- 混音后用 afinfo 确认时长与朗读版一致

### Step 11: 交付与安全提醒

- **交付前必须通过内容校验**（Step 8 第 4 步）：用 `verify_tts_content.py` 比对字幕 JSON 与上传文本（逐字一致 + 标签数一致 + 字幕/MP3 时长对账 ≤ 2s）。校验未通过时**不得交付**，先排查文本是否被截断/漏段，必要时用同一份已确认文本重新上传合成
- 交付 MP3（用 afinfo 确认时长）、**LRC 字幕**（Step 9 产出，默认格式）和字幕 JSON（tar 包内的 `.titles` 文件，留作原始数据）
- 清理中间产物（tar 包、解压目录），保留源文件与最终产物
- 提醒用户：API Key 已在对话中明文出现过，建议在平台重新生成
- 在 `.workbuddy/memory/YYYY-MM-DD.md` 追加工作记录

## Resources

### scripts/

- `heic_batch_convert.sh` — HEIC 批量转 JPEG 并旋转 180°（Step 1+2 一键执行）
- `verify_original_text.py` — 原文完整性逐句校验（Step 4 必用）
- `verify_tts_content.py` — TTS 产物内容校验：字幕 JSON vs 上传文本逐字比对 + 标签计数 + 时长对账（Step 8 第 4 步 / Step 11 交付门禁，必用）
- `tts_create_task.py` — 创建 MiniMax T2A 异步任务
- `tts_poll_download.py` — 轮询任务状态并下载解压 MP3
- `convert_to_lrc.py` — 字幕 JSON 转 LRC（Step 9 用，默认交付格式；建议传入原文以启用段落边界切分）
- `add_bgm.sh` — 给朗读 MP3 叠加背景音乐（BGM 循环等长 + 音量压低 + 淡入淡出，Step 10 用）

### references/

- `minimax_t2a_api.md` — MiniMax T2A 异步 API 完整参数、语气词标签列表、已知坑与排障
