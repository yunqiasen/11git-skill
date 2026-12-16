# Openclaw Skill 扩展指南

为 Openclaw 平台创建 skill 时，除标准的 `name` 和 `description` 外，可使用以下扩展 YAML frontmatter 字段。这些字段仅 Openclaw 平台识别，其他 AI 客户端（Claude Code 等）会忽略

## 扩展字段

### read_when

场景列表，控制 SKILL.md body 何时加载。未命中场景时只加载 metadata，节省上下文

```yaml
read_when:
  - 用户要求生成图片
  - 用户提到 AI 绘图或图像创作
  - 用户上传图片要求修改
```

### homepage

技能主页或文档链接，展示在 Openclaw 技能市场

```yaml
homepage: https://github.com/user/my-skill
```

### metadata

依赖声明、安装方案、图标等扩展元数据

```yaml
metadata:
  emoji: 🔧
  os:
    - macos
    - linux
  requires:
    bins:
      - ffmpeg
      - python3
    env:
      - OPENAI_API_KEY
  install:
    brew: brew install ffmpeg
    apt: sudo apt install ffmpeg
    pip: pip install openai
```

字段说明：

| 字段 | 用途 |
|------|------|
| `emoji` | 技能图标，展示在列表中 |
| `os` | 支持的操作系统列表 |
| `requires.bins` | 依赖的系统命令行工具 |
| `requires.env` | 依赖的环境变量 |
| `install` | 各包管理器的安装命令 |

## 完整示例

```yaml
---
name: video-transcriber
description: 视频转录和字幕提取。Use this skill when: 处理视频字幕、转录音频、提取视频文本内容
read_when:
  - 用户要求转录视频
  - 用户提到字幕提取
homepage: https://github.com/user/video-transcriber
metadata:
  emoji: 🎬
  os:
    - macos
    - linux
  requires:
    bins:
      - ffmpeg
      - yt-dlp
    env:
      - BCUT_API_KEY
  install:
    brew: brew install ffmpeg yt-dlp
    pip: pip install yt-dlp
---
```

## 注意事项

- 其他流程（skill 结构、Progressive Disclosure、eval/iterate）与标准 skill 完全一致
- description 同样使用 `介绍做什么，Use this skill when: 触发场景` 格式
- 扩展字段是可选的，按需添加
