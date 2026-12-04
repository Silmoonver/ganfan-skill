# 一致性评分与置信度分层

本文件定义 `scripts/score.py` 使用的全部计算规则。目标是让「有多硬」可计算、可复现，而不是靠直觉。

## 一、输入变量

对每家候选餐厅，收集以下信号（缺失项记为 `null`，不默认为 0 或高分）：

| 变量 | 含义 | 来源 | 取值 |
|---|---|---|---|
| `amap_rating` | 高德评分 | L1 | 3.5—5.0 |
| `list_star` | 榜单星级 | L2 | 归一化到 0—1（如黑珍珠 1—3 钻 → 0.33/0.67/1.0） |
| `engagement` | 互动量 | L3 | 原始互动数（点赞+收藏+评论），先做 log 归一化 |
| `sentiment` | 情感倾向 | L2/L3 | 正面比例 0—1 |
| `source_count` | 独立来源数 | 全部 | 整数 |
| `coordinate` | 经纬度 | L1 | (lat, lng) |

## 二、归一化

**高德评分归一化**（城市内相对位置，避免城市间评分通胀差异）：

```text
normalized_amap_rating = clamp((amap_rating - 3.5) / 1.5, 0, 1)
```

若城市样本数 < 5，退化为固定区间映射，不计算分位数。

**互动量归一化**：

```text
normalized_engagement = log1p(engagement) / log1p(max_engagement_in_city)
```

`max_engagement_in_city` 取本城市本批次候选的最大值；无互动数据记为 `null`，不视为 0 参与加权。

## 三、三项分量

**1. `rating_corr`（评分相关性，权重 0.5）** — 高德评分与榜单/博主信号的相关程度：

```text
若有 list_star：  rating_corr = 1 - |normalized_amap_rating - list_star|
若只有博主评分： rating_corr = 1 - |normalized_amap_rating - normalized_blogger_rating|
若两者都无：     rating_corr = null（不可计算）
```
clamp 到 [0, 1]。

**2. `engagement_val`（互动有效性，权重 0.3）** — 高互动是否伴随高评分：

```text
engagement_val = normalized_engagement × normalized_amap_rating
```

若 `normalized_engagement` 为 `null`，记 `null`。高互动但评分低会自然被压低，避免「网红但难吃」被推高。

**3. `sentiment_align`（情感一致性，权重 0.2）** — 跨平台情感倾向是否一致：

```text
若 ≥2 个平台有 sentiment：
    sentiment_align = 1 - std(sentiments)   # 标准差越小越一致，clamp [0,1]
若仅 1 个平台有 sentiment：
    sentiment_align = null（不可计算）
```

## 四、合成公式

```text
consistency_score =
    rating_corr     × 0.5
  + engagement_val × 0.3
  + sentiment_align × 0.2

recommendation_score =
    (normalized_amap_rating × 0.4
   + normalized_engagement   × 0.3
   + consistency_score       × 0.3) × 10
```

**缺失项处理（关键）**：
- 若某项为 `null`，从分子中剔除该项，并把该项权重从分母中剔除后重新归一化剩余权重。
- 若 3 项分量全部为 `null`（典型：只有高德评分、没有任何 UGC/榜单信号），则 `consistency_score` = **不可计算**，不输出数字。
- 不可计算时，`recommendation_score` 只按 `normalized_amap_rating` 给出「保守估计」，并在表格中标注「仅有地图平台评分，缺少跨源验证」，`consistency_label` = 低。

## 五、阈值与标签

| `recommendation_score` | `consistency_label` | 处理 |
|---|---|---|
| > 8.0 | 高 | 高置信推荐，进主表 |
| 6.5 — 8.0 | 中 | 可考虑，附注意事项，进主表 |
| < 6.5 | 低 | 不进主表，仅列附录 |
| 不满足最低来源数（< 2） | 低 | 同上，标注「单一来源提及，仅供参考」 |

## 六、跨源模糊匹配

对齐「XX 店」与「XX 店（分店）」等变体，综合三个信号：

```text
name_sim = 1 - levenshtein(name_a, name_b) / max(len(name_a), len(name_b))
geo_sim  = exp(-distance_meters / 500)        # 500m 内快速衰减
addr_sim = 地址关键词 Jaccard 相似度

match = (name_sim ≥ 0.75 AND distance_meters ≤ 300)
     OR (name_sim ≥ 0.6  AND distance_meters ≤ 100 AND addr_sim ≥ 0.5)
```

- 无坐标时只用 `name_sim ≥ 0.8` 并要求地址关键词至少 1 个重合。
- 匹配成功的多个来源合并为同一 `restaurant_id`，各自贡献信号。
- 匹配失败则视为不同店铺，不合并评分。

`scripts/match.py` 实现上述逻辑。

## 七、计算示例

某店：高德 4.6、榜单星级 0.67、互动量经 log 归一后 0.8、两平台情感 [0.9, 0.85]。

```text
normalized_amap_rating = (4.6 - 3.5) / 1.5 = 0.733
rating_corr      = 1 - |0.733 - 0.67|  = 0.937
engagement_val   = 0.8 × 0.733         = 0.586
sentiment_align  = 1 - std([0.9,0.85]) ≈ 0.975
consistency_score = 0.937×0.5 + 0.586×0.3 + 0.975×0.2 = 0.852
recommendation_score = (0.733×0.4 + 0.8×0.3 + 0.852×0.3) × 10
                     = (0.293 + 0.240 + 0.256) × 10 = 7.89  → 中（可考虑）
```

若该店完全没有榜单与博主信号，则 `consistency_score` = 不可计算，`recommendation_score` 仅按 0.733×10 = 7.33 作保守估计，并标注「缺少跨源验证」。

## 八、人工抽查对齐

V1 验收要求：对 3 个城市人工抽查，推荐餐厅的「必点菜」与至少 2 个公开来源一致的比例 ≥ 70%；`consistency_label` 与人工判断的吻合度达到可接受水平。不达标时优先检查归一化区间与阈值，而不是放宽标注。
