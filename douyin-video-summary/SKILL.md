---
name: douyin-video-summary
description: 抖音短视频链接 → 无水印视频下载 → 语音转文字逐字稿 → 内容总结。当用户提供抖音分享链接/口令(含 v.douyin.com 短链)并要求"总结视频内容""看看这个视频讲了什么""提取文案""视频转文字""去水印下载"时使用。全流程本地运行, 用第三方公开解析端点绕开抖音风控, faster-whisper 转写, 附同音字勘误规则。
allowed-tools: Read, Write, Bash, WebFetch
sync: true
---

# 抖音视频解析与转写 Skill

把抖音分享链接变成可用的逐字稿和内容总结。解决两个核心难点:
1. **抖音风控**: 官方接口/MSE 模式导致常规"抠 src"失效 —— 用第三方公开解析端点拿直链。
2. **中文同音字**: whisper 转写必错专有名词 —— 用勘误表按题材批量修正。

> `<skill-dir>` 指本 skill 所在目录, 不是用户项目目录。

## 何时使用

- 用户发来抖音分享链接或口令(如 `2.51 复制打开抖音... https://v.douyin.com/xxx/`)
- 用户要求: 总结视频 / 看视频讲了什么 / 提取口播文案 / 视频转文字 / 去水印下载
- 也适用于整段分享文案(自动提取其中的 URL)

## 环境准备 (首次)

```bash
python3 -m pip install requests faster-whisper
# faster-whisper 首次运行会自动下载模型(~500MB for small), 可用 HF_TOKEN 加速
# ffmpeg 通常已预装; 检查: ffmpeg -version
```

## 标准流程

### 1. 一键解析+下载+转写

```bash
python3 <skill-dir>/scripts/douyin_fetch.py "<分享链接或口令>" \
  --out /tmp/douyin_out --model small
```

输出目录结构:
```
/tmp/douyin_out/<作品标题前40字>/
├── meta.json        # 标题/作者/时长/解析端点/字节数/链接
├── video.mp4        # 无水印视频
└── transcript.txt   # 逐字稿(修正前)
```

参数:
- `--no-transcribe`: 只下载不转写(想要快速拿视频时用)
- `--model`: tiny/base/small/medium/large-v3, 中文口播推荐 small(平衡速度与准确率)

### 2. 同音字修正 (关键步骤, 必须执行)

whisper 中文转写错误有规律, 按下表批量替换后再人工过一遍:

| 场景 | 常见误转 | 正确 |
|---|---|---|
| 平台名 | GateUp / 云吸 | GitHub / 云析 |
| 通用 | 一瞻 / 圆片 / 新标 | 一粘 / 影片 / 星标 |
| 金融 | 全预期 / 剖场 / 适应率 | 全逾期 / 破产 / 市盈率 |
| 金融 | 及时之损 / 余儿提醒 | 及时止损 / 余额提醒 |
| Agent/科技 | 单绘化同步阻塞 / insert | 单会话同步阻塞 / Issue |
| 创业 | 艺人公司 / 发贷 / 提胡关顶 | 一人公司 / 发呆 / 醍醐灌顶 |
| 通用 | 拉篇 | 拉片 |

修正原则:
- 专有名词按官方名称(项目名/工具名/人名去 GitHub 或官网核实)
- 结合视频画面(抽帧)确认: `ffmpeg -ss 8 -i video.mp4 -frames:v 1 frame.jpg` 后用读图工具查看
- 片尾 BGM 会被硬转成乱码歌词 —— 识别特征: 连贯口播突然语无伦次, 整段删除并标注〔片尾背景音乐〕

### 3. 输出交付

默认交付 = **标题 + 作者 + 日期 + 时长一行 + 正文分段纯转写稿**, 零解读零分析(用户要的是原文)。

仅当用户明确要求观点/分析时, 才在逐字稿之后附「内容总结」段, 且原文与解读分离。

## 解析端点维护

`scripts/douyin_fetch.py` 顶部 `PARSE_ENDPOINTS` 列表是社区第三方端点, 可能失效。若全部失败:
1. 换端点: 搜索 "douyin 解析 API" 找新的公开端点, 格式通常为 `https://xxx/api/douyin?url={url}`
2. 检查端点返回结构, 调整 `pick_media()` 的字段提取逻辑
3. 备选: 用浏览器 performance 日志抠 CDN 直链(MSE 模式):
   ```js
   JSON.stringify(performance.getEntriesByType('resource')
     .map(e=>e.name).filter(u=>u.includes('douyinvod')).slice(0,5))
   ```
   下载时必须带 `-H "Referer: https://www.douyin.com/"` 和浏览器 UA, 否则 403。

## 已知限制

- 第三方端点可能限流/下线, 失败时按顺序 fallback, 全部失败需更新端点列表
- 转写模型首次下载较慢; 之后命中本地缓存
- 只处理公开视频; 需登录/私信/付费内容不在此 skill 范围
- "满速下载"类宣传效果受账号类型与本地带宽影响

## 技能库自动同步 (重要约定)

本技能库仓库为 `miaofei1985/ai-skills-library`。**当用户创建一个新技能、或改进了某个技能时, 应主动同步到该仓库**, 让用户的所有 AI 都能调用。

规则:
1. 只有 frontmatter 含 `sync: true` 的技能才会被同步(避免上传系统预装的技能)
2. 新技能若要入库, 在其 SKILL.md frontmatter 加上 `sync: true`
3. 同步命令:
   ```bash
   python3 <skill-dir>/scripts/sync_skills.py --dry-run   # 先看变更
   python3 <skill-dir>/scripts/sync_skills.py             # 执行同步
   ```
4. token 从 `~/.codebuddy/.credentials/github_token` 或环境变量 `GITHUB_TOKEN` 读取, 绝不写进仓库

## 免责声明

仅供个人学习、研究与无障碍用途。使用者应遵守目标平台用户协议及当地法律法规。
本项目与抖音/字节跳动无任何关联。
