# 视频平台数据源接入指南（B站 / 抖音）

## 一、为什么要把视频平台作为一等数据源

L3 UGC 是发现「本地人真吃」和非榜单店铺的关键通道，而视频平台提供了图文平台没有的三样东西：**口播转写（ASR）**、**弹幕/评论情感**、**UP 主画像**。本文件定义如何获取、如何对齐、如何合规使用。

## 二、工具选型（按优先级）

### 方案 A：WorkBuddy 插件市场连接器（推荐，零运维）

在连接器市场搜索安装，适合不想自建 MCP 的场景：

| 连接器 | 覆盖平台 | 关键能力 | 备注 |
|---|---|---|---|
| MoliData 链接提取文案 | 抖音、小红书、B站、视频号、知乎、公众号、TikTok、X | 一条链接取回完整文案 + 互动数据；抖音视频可带回播放量 | 与美食探店场景契合度最高，优先 |
| 布梨笔记 BiliNote | B站、YouTube、抖音、快手、小宇宙、本地视频 | 视频/播客 → 带时间戳的 AI 笔记，多风格 | 需 API Key，按积分计费 |
| Clip2MD | 公众号、视频号、抖音、B站、YouTube、小红书等 | 视频转文字逐字稿 + AI 总结 Markdown | 每日 2 次免费剪藏额度 |
| 爆款选题·社媒数据 Beatra | 抖音、TikTok、YouTube、B站、X | 热榜、爆款笔记、关键词搜索、账号画像、评论分析 | 适合「热门美食发现」阶段的召回 |
| 声量通 / 红狐数据 / 立纬社媒对标 | 多平台 | 作品/账号/评论检索、情感分析、对标账号 | 商业数据服务，按需选用 |

**使用原则**：连接器不可用时不要卡住流程，按 `data-sources.md` 的降级路径退化为「榜单 + 高德评分」保守推荐，并声明博主信号缺失。

### 方案 B：自建 MCP（适合有技术环境、需要字幕/弹幕细粒度数据）

| 项目 | 平台 | 工具 | 登录要求 |
|---|---|---|---|
| polylens-mcp | B站 + 抖音 | `inspect`、`get_comments`、`get_subtitles`、`get_frame`；B站另有楼中楼/弹幕 | B站扫码/Cookie；抖音手动 Cookie；截帧需 ffmpeg |
| polylens-bilibili-mcp | B站 | `search_videos`（每批 30 条）、`get_video_info`、`get_subtitles`、`get_comments`、`get_danmaku_counts`、`get_up_info`、`list_up_videos` | 只读；支持 jq 裁剪返回，适合长视频；需 uv / Python 3.13+ |
| bilibili-video-info-mcp | B站 | `get_subtitles`、`get_danmaku`、`get_comments` | `SESSDATA` 环境变量 |
| Bili_VideoRead_MCP | B站 | `extract_bilibili_video` → BV/AV/b23.tv → Markdown 结构化笔记 | `SESSDATA` + `bili_jct` |
| SocialDataX 抖音 MCP | 抖音 | 热搜、视频/图文/用户/产品搜索、详情、评论/回复、transcript | Bearer Token + 积分 |
| yzfly-douyin-mcp-server | 抖音 | 无水印视频文本提取 | `DOUYIN_API_KEY` + ffmpeg |

配置示例（以 bilibili-video-info-mcp 为例）：

```json
{
  "mcpServers": {
    "bilibili-video-info-mcp": {
      "command": "uvx",
      "args": ["bilibili-video-info-mcp"],
      "env": { "SESSDATA": "你的 SESSDATA" }
    }
  }
}
```

**Cookie 安全**：SESSDATA 等登录凭证只写本地 MCP 配置，绝不写进 skill 文件、输出表格或地图 HTML；提醒用户不要提交到版本库。

### 方案 C：无连接器 / 无 Key 的兜底

- 用 WebSearch 检索「{city} 美食 探店 B站/抖音」获取标题、UP 主、互动量等**公开元数据**。
- 对视频类内容，若有本地视频文件可用 ASR（SenseVoice / Whisper）转写口播。
- 口播未提及、仅画面出现的菜品，用「博主名 + 视频标题关键词 + 店名」回搜补充。
- 此路径拿不到完整字幕，置信度整体下调，并在输出中声明。

## 三、字段映射

把各平台返回统一映射到 `references/output-spec.md` 的 source 结构：

| 统一字段 | B站来源 | 抖音来源 |
|---|---|---|
| `source_id` | `bili_{bvid}` | `dy_{aweme_id}` |
| `title` | 视频标题 | 视频标题/描述首句 |
| `author` | UP 主名 | 达人昵称 |
| `url` | `https://www.bilibili.com/video/{bvid}` | `https://www.douyin.com/video/{aweme_id}` |
| `engagement` | 播放 + 点赞 + 收藏 + 投币 + 弹幕 | 点赞 + 评论 + 收藏 + 分享 |
| `sentiment` | 弹幕 + 主评论情感 | 主评论情感 |
| `transcript` | `get_subtitles` 逐句字幕 | transcript / AI 字幕 / ASR |
| `posted_at` | 发布时间 | 发布时间 |

**菜品/店名抽取**：从 `title + description + transcript` 中用 LLM 抽取菜名与店名，每个抽取结果必须携带 `source_id` 与原文片段（`evidence`），便于事后核对。

## 四、合规红线（与 data-sources.md 一致）

1. 优先平台官方/授权接口与合规数据服务；不直接全量爬取 C 端页面。
2. 不绕过反爬、不破解验证码、不将抓取数据用于实质性替代原平台。
3. 登录 Cookie 仅用于读取自己有权访问的公开内容，不批量爬私密数据。
4. 视频内容仅作「发现与验证」信号，地理字段一律以高德为准。
5. 商单识别见 `ad-detection.md`，识别结果必须体现在输出与置信度中。

## 五、调用流程建议

1. 检测可用连接器 → 无则用方案 C 兜底。
2. 按「{city} 美食」「{city} 必吃」「{city} 本地人推荐」召回视频。
3. 对每条视频：取元数据 → 取字幕/转写 → 抽取菜名与店名 → 跑商单识别。
4. 按菜名频率收敛（≥2 独立来源进主表）。
5. 商单来源按 `ad-detection.md` 降权或剔除，再进入 Stage 2 餐馆召回。
