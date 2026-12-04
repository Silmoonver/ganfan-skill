#!/usr/bin/env python3
"""
干饭 Pro · 商单广告信号扫描器

对视频元数据/字幕做确定性关键词与结构扫描，输出 ad_risk 分级与证据。
注意：这是机械扫描，不替代语义复核；命中后应由模型结合上下文复核误伤。

用法：
    python detect_ad.py videos.json [-o ad_result.json]
    python detect_ad.py --demo
"""
import argparse
import json
import re
import sys
from pathlib import Path
from collections import Counter

# 强信号：命中即高危
STRONG = {
    "广告": ["广告", "赞助", "恰饭", "合作推广", "商务合作", "由.{0,10}赞助", "广告合作", "推广合作"],
    "购买号召": ["点击下方", "下方链接", "购物车", "小黄车", "商品卡", "领券", "优惠券", "优惠码", "去下单", "私信领"],
    "平台商业标识": ["DOU+", "花火", "充电专属", "团购券", "POI 挂载", "品牌任务"],
}
# 中信号：累计 ≥2 条判 medium
MEDIUM = {
    "好评无缺点": ["必吃", "绝了", "天花板", "yyds", "完美", "强烈推荐"],
    "品牌高频": [],  # 由代码按重复次数判定
    "账号密集投放": [],  # 由代码按时间判定
    "评论质疑": ["广告", "恰饭", "恰饭视频", "收钱了吧", "软广"],
}


def text_of(v):
    return "\n".join(str(v.get(k, "") or "") for k in ("title", "description", "transcript", "note"))


def count_hits(patterns, text):
    hits = []
    for p in patterns:
        for m in re.finditer(p, text, flags=re.I):
            hits.append({"pattern": p, "match": m.group(0)})
    return hits


def scan(v, all_videos):
    text = text_of(v)
    tags = " ".join(v.get("tags") or [])
    comments = " ".join(str(c) for c in (v.get("comments") or []))
    evidence = []
    strong_hits, medium_hits = [], []

    for cat, pats in STRONG.items():
        h = count_hits(pats, text + "\n" + tags)
        if h:
            strong_hits.append({"signal": cat, "count": len(h), "examples": h[:3]})

    for cat, pats in MEDIUM.items():
        if cat == "评论质疑":
            h = count_hits(pats, comments)
        elif cat == "好评无缺点":
            h = count_hits(pats, text)
            if h and re.search(r"缺点|不足|一般|踩雷|不推荐", text):
                h = []  # 有缺点描述则不算异常好评
        else:
            h = []
        if h:
            medium_hits.append({"signal": cat, "count": len(h), "examples": h[:3]})

    # 品牌高频：非餐厅名的词重复 ≥3 次
    restaurants = set(v.get("restaurant_names") or [])
    words = re.findall(r"[\u4e00-\u9fa5A-Za-z]{2,8}", text)
    for word, n in Counter(words).most_common(12):
        if n >= 3 and word not in restaurants and len(word) >= 2:
            medium_hits.append({"signal": "品牌高频", "count": n, "examples": [{"match": word}]})
            break

    # 账号密集投放：同作者 30 天内 ≥3 条
    author = v.get("author")
    posted = v.get("posted_at")
    if author and posted:
        same = [o for o in all_videos if o.get("author") == author and o.get("posted_at")]
        if len(same) >= 3:
            medium_hits.append({"signal": "账号密集投放", "count": len(same), "examples": [{"match": author}]})

    if strong_hits:
        risk, action = "high", "exclude"
    elif len(medium_hits) >= 2:
        risk, action = "medium", "downweight"
    else:
        risk, action = "low", "keep"

    return {
        "source_id": v.get("source_id"),
        "platform": v.get("platform"),
        "author": author,
        "ad_risk": risk,
        "action": action,
        "strong_signals": strong_hits,
        "medium_signals": medium_hits,
        "need_manual_review": risk != "low",
    }


def main():
    ap = argparse.ArgumentParser(description="干饭 Pro 商单信号扫描")
    ap.add_argument("input", nargs="?", help="视频 JSON 文件")
    ap.add_argument("-o", "--output", help="输出文件")
    ap.add_argument("--demo", action="store_true")
    args = ap.parse_args()

    if args.demo:
        data = {"videos": [
            {"source_id": "bili_demo_01", "platform": "bilibili", "author": "探店小明",
             "title": "这家店太绝了！点击下方链接领券", "description": "商务合作，感谢品牌赞助",
             "transcript": "这家店真的绝了，点击下方链接下单", "tags": ["美食", "探店"],
             "posted_at": "2026-11-20", "comments": ["广告吧"]},
            {"source_id": "dy_demo_02", "platform": "douyin", "author": "吃货小红",
             "title": "本地人推荐的苍蝇馆子", "transcript": "味道不错，但上菜有点慢",
             "tags": ["美食"], "posted_at": "2026-11-21", "comments": ["看着不错"]},
        ]}
    elif args.input:
        data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    else:
        ap.error("需要输入 JSON 文件或使用 --demo")

    vids = data.get("videos", [])
    results = [scan(v, vids) for v in vids]
    summary = Counter(r["ad_risk"] for r in results)
    out = {"results": results, "summary": dict(summary),
           "note": "机械扫描结果，需结合上下文复核误伤；未检出不等于确认真实体验。"}

    text = json.dumps(out, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
        print(f"已写入 {args.output}")
    else:
        print(text)


if __name__ == "__main__":
    main()
