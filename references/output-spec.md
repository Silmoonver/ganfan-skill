# 输出字段字典与数据结构规范

## 一、字段字典

### 美食（food）

| 字段 | 类型 | 说明 |
|---|---|---|
| `food_id` | string | 唯一标识，如 `food_01` |
| `dish_name` | string | 标准菜名 |
| `dish_type` | enum | `traditional`（传统）/ `trending`（热门） |
| `category` | string | 分组：传统宴席 / 市井小吃 / 早餐 / 夜市 / 面食 / 其他 |
| `description` | string | 一句话简述（做法或特色） |
| `mention_sources` | string[] | 出现该菜品的来源 ID 列表 |
| `confidence` | enum | `high` / `medium` / `low`（≥2 独立来源为 high） |

### 餐馆（restaurant）

| 字段 | 类型 | 说明 |
|---|---|---|
| `restaurant_id` | string | 唯一标识，如 `r_01` |
| `food_id` | string | 关联美食 |
| `name` | string | 店名 |
| `address` | string | 来自高德；无来源写「暂无可靠数据」 |
| `lat` / `lng` | number | 来自高德；无来源不填 |
| `rating` | number | 高德评分；无来源写「暂无可靠数据」 |
| `avg_price` | string | 人均，**一律写「约 ¥N」** |
| `cuisine_tags` | string[] | 菜系标签 |
| `must_order_dishes` | string[] | 共现频率最高的 2—3 道菜；单一来源项追加「（单一来源提及，仅供参考）」 |
| `source_ids` | string[] | 该店/字段的来源 ID 列表，**必填** |
| `confidence_level` | enum | `high` / `medium` / `low` |
| `recommendation_score` | number \| string | 0—10；不可计算时写「不可计算」 |
| `consistency_label` | enum | `高` / `中` / `低` |
| `ad_risk` | enum | `high` / `medium` / `low`（视频来源商单扫描结果，见 ad-detection.md） |
| `notes` | string | 关键理由、降级说明、商单处置等 |

### 来源（source）

| 字段 | 类型 | 说明 |
|---|---|---|
| `source_id` | string | 如 `amap_poi_01`、`dsn_2025_001`、`bili_BV1xx`、`dy_123456` |
| `type` | enum | `amap` / `meituan` / `榜单` / `视频- B站` / `视频-抖音` / `UGC` / `政府公开数据` / `其他` |
| `title` | string | 来源标题或 POI 名称 |
| `url` | string | 链接或数据集标识；无则注明来源主体 |
| `author` | string | 视频来源填写 UP 主/达人昵称 |
| `engagement` | number | 视频来源填写互动量 |
| `ad_risk` | enum | `high` / `medium` / `low`，商单扫描结果 |
| `retrieved_at` | string | 检索日期 |

## 二、Markdown 主表模板

```markdown
## {category}

### {dish_name}（{dish_type_label}）

| 美食 | 餐厅 | 推荐指数 | 人均 | 必点菜参考 | 一致性 | 关键理由 |
|---|---|---|---|---|---|---|
| {dish_name} | {name} | {score}/10 | {avg_price} | {must_order_dishes} | {consistency_label} | {notes} |

> 小结：{该类别推荐集中区域与一句提示}

## 来源摘要

- {source_id}｜{type}｜{title}｜{url}
- 降级说明：{如有，逐条列出}
- 提示：博主推荐可能包含商业合作，请结合多源信号判断。
```

## 三、地图数据 JSON（注入模板）

复制 `assets/food-map-template.html`，把 `const DATA = __DATA__;` 中的 `__DATA__` 替换为下列结构：

```json
{
  "city": "成都",
  "center": [30.5728, 104.0668],
  "legend": { "high": "高置信（≥8）", "medium": "可考虑（6.5-8）", "low": "低（<6.5，仅附录）" },
  "restaurants": [
    {
      "id": "r_01",
      "name": "示例店",
      "dish": "火锅",
      "category": "传统宴席",
      "lat": 30.65,
      "lng": 104.06,
      "score": 8.7,
      "avg_price": "约 ¥80",
      "must_order": ["毛肚", "鸭肠"],
      "confidence": "high",
      "consistency": "高",
      "sources": ["amap_poi_01", "dsn_2025_001"],
      "note": "高德 4.6，榜单在册，菜品共现集中"
    }
  ]
}
```

字段映射：`confidence`（英文 high/medium/low）决定 Marker 着色；`category` 决定筛选选项；`score` 作为热力图权重。

## 四、CSV 结构

`foods.csv` 列：`food_id, dish_name, dish_type, category, description, mention_sources, confidence`

`restaurants.csv` 列：`restaurant_id, food_id, name, address, lat, lng, rating, avg_price, cuisine_tags, must_order_dishes, source_ids, confidence_level, recommendation_score, consistency_label, notes`

`sources.csv` 列：`source_id, type, title, url, retrieved_at`

注意：CSV 中数组字段用 `|` 分隔（如 `毛肚|鸭肠`），避免逗号破坏列结构。

## 五、交付前一致性校验

1. 表格餐馆行数 = 地图 `restaurants` 数组长度 = `restaurants.csv` 行数。
2. 地图上每个 Marker 的 `id` 与表格 `restaurant_id` 一一对应。
3. 每条推荐 `source_ids` 非空，且能在 `sources.csv` 中找到对应行。
4. 所有人均字段带「约」字。
5. 低置信推荐只出现在附录，不出现在主表；若地图中包含低置信点，须在说明中标注「灰色点仅供参考」。
