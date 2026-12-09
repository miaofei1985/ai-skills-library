# AI Skills Library

一个集中托管、方便多个 AI Agent 调取的技能库。每个 skill 遵循统一的 `SKILL.md` 规范（YAML frontmatter + 说明文档），可被 Claude Code、Codex、OpenClaw、WorkBuddy、Cursor 等支持 SKILL.md 格式的 Agent 直接加载。

## 技能列表

| Skill | 说明 | 触发场景 |
|---|---|---|
| [douyin-video-summary](./douyin-video-summary/) | 抖音链接 → 无水印视频 → 逐字稿 → 内容总结 | 用户发抖音链接要求"总结视频/视频转文字/提取文案/去水印下载" |

## 目录结构

```
douyin-skills-library/
├── README.md                       # 本文件
└── douyin-video-summary/           # 抖音解析转写 skill
    ├── SKILL.md                    # Skill 定义(触发条件/流程/勘误规则)
    └── scripts/
        └── douyin_fetch.py         # 一键解析+下载+转写脚本
```

## 如何调用

### 方式一: 直接加载 skill 目录

把某个 skill 目录放到你的 Agent 的 skills 目录下即可, 例如:

```bash
# Claude Code
cp -r douyin-video-summary ~/.claude/skills/
# WorkBuddy / CodeBuddy
cp -r douyin-video-summary ~/.codebuddy/skills/
```

### 方式二: 单独运行脚本

```bash
pip install requests faster-whisper
python3 douyin-video-summary/scripts/douyin_fetch.py "https://v.douyin.com/xxx/" --out ./output
```

## Skill 规范

每个 skill 包含:
- `SKILL.md`: 必须有 YAML frontmatter (`name`, `description`, `allowed-tools`), 正文说明何时使用、环境准备、标准流程、已知限制
- `scripts/`: 可执行脚本
- 可选的 `references/`: 补充资料(如勘误表)

## 免责声明

本仓库技能仅供个人学习、研究与无障碍用途。使用者应遵守目标平台用户协议及当地法律法规。
