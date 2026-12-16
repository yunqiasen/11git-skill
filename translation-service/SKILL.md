---
name: translation-service
description: "多渠道翻译路由、格式保护与长文本分段工作流，支持英译简中、简中译英双向翻译。Use this skill when: 需要翻译普通文本、网页正文、Markdown、YAML、TXT、HTML、DOC、DOCX、PDF 提取文本，或把中文翻译成英文、英文翻译成中文，或翻译超长文档，或需要批量翻译文件并根据内容类型自动选择 DeepLX、GoogleTrans、SiliconFlow 渠道，同时保护代码块、链接、YAML frontmatter、术语表和不应翻译的专有名词"
---

# Translation Service

## 翻译方向

默认英译简中。用 `--target` 指定目标语言，源语言自动检测：

- `--target zh-cn`（默认）译为简体中文
- `--target en` 译为英文

三个通道都贯通该参数，中英互译走同一套路由和降级逻辑。输出文件名按目标语言打标签，如 `file.zh.md` / `file.en.md`

## 长文本自动分段

脚本对超长文本（>3000 字符）自动按段落切分，单段仍超长再按句子切，逐段翻译后用原始空行拼回。分段在占位符保护之后执行，代码块/URL/术语已被替换为不含空行的短记号，不会被切断。短文本只有一段，等同直发，无额外开销。无需手动指定，`route_translate.py` 和 `batch_translate.py` 都自动处理

## 自动路由规则

脚本自动检测输入类型并选择翻译渠道，不需要手动指定：

| 输入类型 | 检测方式 | 主通道 | 降级通道 |
|---------|---------|--------|---------|
| 纯文本、短句、段落 | 直接传入 `--text` | `deeplx` | `siliconflow` |
| `markdown` | 文件扩展名 `.md` 或内容特征 | `googletrans` | `siliconflow` |
| `yaml` | 文件扩展名 `.yaml` / `.yml` | `googletrans` | `siliconflow` |
| `txt` / `html` / `doc` / `docx` / `pdf` | 文件扩展名 | `siliconflow` | `googletrans` |

通道选择原因：
- `deeplx` 速度快，适合普通文本，但会破坏 YAML 和 Markdown 结构
- `googletrans` 适合 Markdown/YAML，配合占位符保护结构，但受 IP 限制可能失败
- `siliconflow` 速度慢但稳定，适合长文档，作为通用降级通道

## 使用方式

### 场景1：翻译一段文本

用户给出字符串时，用 `route_translate.py`：

```bash
source .venv/bin/activate
python scripts/route_translate.py --text "要翻译的文本" --output-format json
```

返回 JSON 包含 `translated_text` 字段

中译英加 `--target en`：

```bash
python scripts/route_translate.py --text "你好世界" --target en --output-format json
```

### 场景2：翻译单个文件

用户提供文件路径时，用 `route_translate.py`：

```bash
source .venv/bin/activate
python scripts/route_translate.py --file /path/to/file.md --output /path/to/output.zh.md --output-format json
```

脚本自动检测文件类型、保护代码块和术语、长文本自动分段、选择主通道、失败后自动降级
输出路径可选，不提供则按目标语言生成 `file.zh.md`（`--target en` 时为 `file.en.md`）

### 场景3：批量翻译目录

用户要求翻译整个目录时，用 `batch_translate.py`：

```bash
source .venv/bin/activate
python scripts/batch_translate.py \
  --input-dir /path/to/docs \
  --output-dir /path/to/output \
  --dispatch-mode primary_then_fallback
```

`primary_then_fallback`：每个文件先走主通道，失败再用降级通道重试
`split_channels`：文件交替分配给两个通道，失败最后用对侧补跑（吞吐优先，风格一致性降低）

### 场景4：检查渠道可用性

执行翻译前或翻译异常时，先检查：

```bash
source .venv/bin/activate
python scripts/healthcheck.py
```

返回各渠道是否可用，用于决定是否可以依赖主通道

## 格式保护（脚本自动处理）

调用脚本前不需要手动保护，脚本内部已处理：

- 代码块和行内代码：替换为占位符 `__CODE_0__`，翻译后还原
- URL 和 Markdown 链接 URL：保留原样
- 术语表中的专有名词：替换为占位符，翻译后还原（默认加载 `assets/glossary.yaml`，可通过 `TRANSLATION_GLOSSARY` 指定自定义路径）
- `yaml`：只翻译值，不翻译 key
- `markdown` frontmatter：只翻译值，不翻译 key

如果术语表缺失，脚本仍运行，只是不保护额外术语

## 环境配置

首次使用前运行：

```bash
bash scripts/setup.sh
```

运行时从环境变量读取密钥，不要写进任何文件：

- `DEEPLX_URL`（完整 endpoint 如 `https://api.deeplx.org/<key>/translate`）或 `DEEPLX_API_KEY`
- `SILICONFLOW_API_KEY`

缺少必需变量时脚本会直接报错并提示，不会继续执行

可选变量：
- `DEEPLX_API_BASE`，默认 `https://api.deeplx.org`
- `SILICONFLOW_API_BASE`，默认 `https://api.siliconflow.cn/v1`
- `SILICONFLOW_MODEL`，默认 `tencent/Hunyuan-MT-7B`
- `GOOGLETRANS_DELAY`，默认 `1.5`（Google 限流时增大）
- `TRANSLATION_GLOSSARY`，自定义术语表路径

## 输出格式

所有脚本输出 JSON：

成功时：

```json
{
  "success": true,
  "input_type": "markdown",
  "primary_channel": "googletrans",
  "fallback_channel": "siliconflow",
  "channel_used": "googletrans",
  "fallback_used": false,
  "output_path": "/path/to/output.zh.md",
  "translated_text": "翻译后的内容",
  "latency_sec": 4.2
}
```

失败时：

```json
{
  "success": false,
  "error": "googletrans unavailable",
  "input_type": "markdown",
  "primary_channel": "googletrans",
  "fallback_channel": "siliconflow",
  "channel_used": null,
  "fallback_used": false,
  "output_path": null,
  "translated_text": "",
  "latency_sec": 0.0
}
```

## 错误处理

- 主通道失败且降级通道也失败：返回 `success: false`，`translated_text` 为空
- 渠道健康检查失败：继续尝试，但优先选择健康渠道
- 单个文件批量失败：记录到 `failed_files` 列表，最后尝试对侧通道补跑

## 脚本清单

- `scripts/setup.sh`：安装依赖、创建虚拟环境
- `scripts/healthcheck.py`：检查三个渠道是否可用
- `scripts/route_translate.py`：单文本 / 单文件入口，自动路由和降级
- `scripts/batch_translate.py`：目录批量入口，支持 `primary_then_fallback` 和 `split_channels`

参考文档（按需读取）：
- `references/routing.md`：路由规则详解
- `references/configuration.md`：环境变量说明
- `references/failure-modes.md`：各渠道失败模式和应对
