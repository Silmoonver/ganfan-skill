#!/usr/bin/env python3
"""
干饭 skill · 一致性评分与推荐指数计算

用法：
    python score.py candidates.json [-o scored.json]
    python score.py --demo

输入 JSON：{"city": "成都", "restaurants": [...]}
每家餐厅可选字段：amap_rating, list_star, engagement, sentiments(数组), name, city_max_engagement
输出：为每家餐厅追加 normalized_amap_rating, normalized_engagement,
      rating_corr, engagement_val, sentiment_align, consistency_score,
      recommendation_score, consistency_label

规则详见 ../references/scoring.md。缺失项按权重重归一化；三项全缺时
consistency_score = "不可计算"，recommendation_score 仅按高德评分保守估计。
"""
import argparse
import json
import math
import sys
from pathlib import Path


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def norm_amap(r):
    if r is None:
        return None
    return clamp((float(r) - 3.5) / 1.5)


def norm_engagement(e, city_max):
    if e is None or not city_max:
        return None
    return clamp(math.log1p(float(e)) / math.log1p(float(city_max)))


def weighted_avg(parts):
    """parts: [(value, weight), ...]；跳过 None 并按剩余权重归一化。"""
    valid = [(v, w) for v, w in parts if v is not None]
    if not valid:
        return None
    total_w = sum(w for _, w in valid)
    return sum(v * w for v, w in valid) / total_w


def score_restaurant(r, city_max_engagement):
    na = norm_amap(r.get("amap_rating"))
    ne = norm_engagement(r.get("engagement"), city_max_engagement)

    list_star = r.get("list_star")
    blogger_rating = r.get("blogger_rating")
    if na is not None and list_star is not None:
        rating_corr = clamp(1 - abs(na - float(list_star)))
    elif na is not None and blogger_rating is not None:
        rating_corr = clamp(1 - abs(na - float(blogger_rating)))
    else:
        rating_corr = None

    engagement_val = clamp(ne * na) if (ne is not None and na is not None) else None

    sentiments = r.get("sentiments") or []
    if len(sentiments) >= 2:
        mean = sum(sentiments) / len(sentiments)
        var = sum((s - mean) ** 2 for s in sentiments) / len(sentiments)
        sentiment_align = clamp(1 - math.sqrt(var))
    else:
        sentiment_align = None

    consistency = weighted_avg([
        (rating_corr, 0.5),
        (engagement_val, 0.3),
        (sentiment_align, 0.2),
    ])

    src_count = r.get("source_count")
    if src_count is None:
        src_count = len(r.get("source_ids") or [])

    if consistency is None:
        rec = na * 10 if na is not None else None
        label = "低"
        note = "仅有地图平台评分，缺少跨源验证"
    else:
        rec = weighted_avg([
            (na, 0.4),
            (ne, 0.3),
            (consistency, 0.3),
        ])
        rec = rec * 10 if rec is not None else None
        if src_count < 2:
            label = "低"
        elif rec is not None and rec > 8.0:
            label = "高"
        elif rec is not None and rec >= 6.5:
            label = "中"
        else:
            label = "低"
        note = ("单一来源提及，仅供参考" if src_count < 2 else "")

    out = dict(r)
    out.update({
        "normalized_amap_rating": round(na, 4) if na is not None else None,
        "normalized_engagement": round(ne, 4) if ne is not None else None,
        "rating_corr": round(rating_corr, 4) if rating_corr is not None else None,
        "engagement_val": round(engagement_val, 4) if engagement_val is not None else None,
        "sentiment_align": round(sentiment_align, 4) if sentiment_align is not None else None,
        "consistency_score": round(consistency, 4) if consistency is not None else "不可计算",
        "recommendation_score": round(rec, 2) if rec is not None else None,
        "consistency_label": label,
    })
    if note:
        out["notes"] = (str(r.get("notes", "")) + "；" + note).strip("；")
    return out


def main():
    ap = argparse.ArgumentParser(description="干饭 skill 一致性评分")
    ap.add_argument("input", nargs="?", help="候选餐厅 JSON 文件")
    ap.add_argument("-o", "--output", help="输出文件；不指定则打印到 stdout")
    ap.add_argument("--demo", action="store_true", help="运行内置示例")
    args = ap.parse_args()

    if args.demo:
        data = {
            "city": "示例",
            "restaurants": [
                {"name": "高置信店", "amap_rating": 4.6, "list_star": 0.67,
                 "engagement": 1200, "sentiments": [0.9, 0.85], "source_ids": ["a", "b"]},
                {"name": "单源店", "amap_rating": 4.4, "source_ids": ["a"]},
            ],
        }
    elif args.input:
        data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    else:
        ap.error("需要提供输入 JSON 文件或使用 --demo")

    rlist = data.get("restaurants", [])
    city_max = data.get("city_max_engagement") or max(
        [r.get("engagement") or 0 for r in rlist], default=0
    )
    data["restaurants"] = [score_restaurant(r, city_max) for r in rlist]

    text = json.dumps(data, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
        print(f"已写入 {args.output}")
    else:
        print(text)


if __name__ == "__main__":
    main()
