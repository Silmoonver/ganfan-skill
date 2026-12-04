#!/usr/bin/env python3
"""
干饭 skill · 跨源店名模糊匹配

用法：
    python match.py a.json b.json [-o matched.json]
    python match.py --demo

输入：两个 JSON 文件，各含 restaurants 数组（name / address / lat / lng）。
输出：匹配对列表与置信度，规则见 ../references/scoring.md 第六节。

匹配规则：
    name_sim = 1 - levenshtein(a,b) / max(len(a),len(b))
    geo_sim  = exp(-distance_m / 500)
    match = (name_sim>=0.75 且 distance<=300m)
        或 (name_sim>=0.60 且 distance<=100m 且 addr_sim>=0.5)
    无坐标时：name_sim>=0.8 且地址关键词至少 1 个重合。
"""
import argparse
import json
import math
import re
from pathlib import Path


def levenshtein(a, b):
    a, b = a or "", b or ""
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def name_sim(a, b):
    na, nb = normalize_name(a), normalize_name(b)
    if not na or not nb:
        return 0.0
    return clamp(1 - levenshtein(na, nb) / max(len(na), len(nb)))


def normalize_name(s):
    s = (s or "").strip()
    s = re.sub(r"[（(].*?[）)]", "", s)      # 去掉分店/括号备注
    s = re.sub(r"[\s·、，,.\-—_]+", "", s)
    return s


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def haversine(lat1, lng1, lat2, lng2):
    R = 6371000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


def addr_tokens(s):
    return set(re.findall(r"[\u4e00-\u9fa5A-Za-z0-9]{2,}", (s or "")))


def addr_sim(a, b):
    ta, tb = addr_tokens(a), addr_tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def match_pair(a, b):
    ns = name_sim(a.get("name"), b.get("name"))
    la, ln = a.get("lat"), a.get("lng")
    lb, lngb = b.get("lat"), b.get("lng")
    has_geo = all(isinstance(x, (int, float)) for x in (la, ln, lb, lngb))
    if has_geo:
        dist = haversine(la, ln, lb, lngb)
        geo = math.exp(-dist / 500)
        asim = addr_sim(a.get("address"), b.get("address"))
        ok = (ns >= 0.75 and dist <= 300) or (ns >= 0.6 and dist <= 100 and asim >= 0.5)
    else:
        dist = None
        geo = None
        asim = addr_sim(a.get("address"), b.get("address"))
        ok = ns >= 0.8 and len(addr_tokens(a.get("address")) & addr_tokens(b.get("address"))) >= 1
    return {
        "a": a.get("name"), "b": b.get("name"),
        "name_sim": round(ns, 4),
        "distance_m": round(dist, 1) if dist is not None else None,
        "geo_sim": round(geo, 4) if geo is not None else None,
        "addr_sim": round(asim, 4),
        "matched": bool(ok),
    }


def main():
    ap = argparse.ArgumentParser(description="干饭 skill 跨源店名匹配")
    ap.add_argument("a", nargs="?", help="来源 A JSON")
    ap.add_argument("b", nargs="?", help="来源 B JSON")
    ap.add_argument("-o", "--output", help="输出文件")
    ap.add_argument("--demo", action="store_true")
    args = ap.parse_args()

    if args.demo:
        A = {"restaurants": [
            {"name": "老张火锅（春熙路店）", "address": "锦江区春熙路 1 号", "lat": 30.657, "lng": 104.081},
            {"name": "完全不同的店", "address": "武侯区", "lat": 30.64, "lng": 104.06},
        ]}
        B = {"restaurants": [
            {"name": "老张火锅", "address": "春熙路 1 号", "lat": 30.6571, "lng": 104.0812},
        ]}
    elif args.a and args.b:
        A = json.loads(Path(args.a).read_text(encoding="utf-8"))
        B = json.loads(Path(args.b).read_text(encoding="utf-8"))
    else:
        ap.error("需要两个 JSON 文件或使用 --demo")

    results = []
    for ra in A.get("restaurants", []):
        for rb in B.get("restaurants", []):
            res = match_pair(ra, rb)
            if res["matched"]:
                results.append(res)

    text = json.dumps({"matches": results}, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
        print(f"已写入 {args.output}")
    else:
        print(text)


if __name__ == "__main__":
    main()
