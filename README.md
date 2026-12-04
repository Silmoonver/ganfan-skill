# 干饭 Pro · 城市美食发现与选店 Skill

> _注意，本项目为 ~~图一乐~~ 项目，内容均为AI生成，仅供参考！！_


面向 WorkBuddy 的城市美食研究与规划技能。输入城市或地区，自动完成「找菜 → 找店 → 找路」三段流水线，输出结构化 Markdown 排表与可离线打开的交互式地图 HTML。

## 特色功能

- 接入 B站/抖音视频信号（元数据、字幕/口播、弹幕评论），用于发现非榜单店铺与高频菜品。
- 内置商单广告识别与降权，命中商业合作信号的来源剔除或降权并透明标注。
- 地图依赖库本地内联，成品双击即可打开，不依赖 CDN；底图默认高德瓦片。

## 安装

本仓库目录本身就是一个完整的 skill 目录。克隆后把整个文件夹重命名为 `ganfan-pro`，放进 WorkBuddy 的用户级技能目录：

```text
~/.workbuddy/skills/ganfan-pro/
├── SKILL.md          <- 必须有
├── README.md
├── .gitignore
├── references/
├── scripts/
└── assets/
```

重启 WorkBuddy 后即可通过自然语言触发，例如「帮我整理成都的美食」「做个西安美食地图」。

## 使用示例

- `帮我整理成都的美食，做个地图`
- `西安回民街有什么好吃的，去哪吃`
- `用 B站探店视频找几家顺德的非榜单小店`

## 可选依赖

技能本身零依赖即可跑通（退化为榜单 + 高德评分的保守推荐）。以下能力按需启用，凭证只写在本地 MCP 配置中，**不要提交到本仓库**：

- 高德地图 MCP / Web 服务 Key：提供权威 POI 与地理字段。
- 视频平台连接器（MoliData 链接提取文案 / 布梨笔记 BiliNote / Clip2MD 等）或自建 MCP（polylens-mcp、bilibili-video-info-mcp、SocialDataX 抖音 MCP）：提供字幕、评论、互动量。详见 `references/video-sources.md`。

## 脚本

```bash
# 商单信号扫描（机械扫描，需上下文复核误伤）
python scripts/detect_ad.py videos.json -o ad_result.json

# 跨源店名模糊匹配
python scripts/match.py a.json b.json -o matched.json

# 一致性评分
python scripts/score.py candidates.json -o scored.json

# 生成离线自包含地图（务必用此脚本，不要直接交付模板）
python scripts/build_map.py data.json output.html
```

## 目录结构

```text
SKILL.md                        主工作流、边界、质量校验
references/
  data-sources.md               数据源分层、合规红线、降级路径
  video-sources.md              B站/抖音连接器与 MCP 选型、字段映射
  ad-detection.md               商单信号、判定分级、误伤复核
  scoring.md                    评分公式、归一化、模糊匹配算法
  output-spec.md                字段字典、表格/地图/CSV 结构
scripts/
  detect_ad.py                  商单信号扫描
  build_map.py                  离线地图构建（内联库 + 注入数据）
  score.py                     一致性评分
  match.py                     跨源匹配
assets/
  food-map-template.html        地图模板（含占位符，不可直接打开）
  vendor/                       本地 Leaflet / MarkerCluster / heat 库
```

## 注意事项

- **凭证安全**：SESSDATA、bili_jct、API Key、Bearer Token 等只写本地 MCP 配置，切勿提交。
- **商单不可 100% 检出**：脚本只做关键词与结构扫描，命中后需结合上下文复核；「未检出」不等于「确认真实体验」。
- **地图坐标**：来自高德 API，为 GCJ-02；与 OSM 瓦片叠加会有偏移，默认使用高德瓦片。
- **合规**：不绕过反爬、不破解验证码、不将抓取数据用于实质性替代原平台。
- 人均价格、必点菜为检索时点参考，实际以到店为准。


