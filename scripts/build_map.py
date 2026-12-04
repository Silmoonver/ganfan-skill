#!/usr/bin/env python3
"""
干饭 Pro · 离线自包含地图构建器

把地图数据 JSON 注入模板，并把 vendor/ 下的 Leaflet/MarkerCluster/heat 库
内联进 HTML，产出一个可以直接双击打开、无需联网加载 JS/CSS 的单文件地图。
底图瓦片仍走高德（国内可达），可切换 OSM。

用法：
    python build_map.py data.json output.html
    python build_map.py --demo output.html
"""
import argparse
import json
import re
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATE = SKILL_DIR / "assets" / "food-map-template.html"
VENDOR = SKILL_DIR / "assets" / "vendor"

CSS_FILES = ["leaflet.css", "MarkerCluster.css", "MarkerCluster.Default.css"]
JS_FILES = ["leaflet.js", "leaflet.markercluster.js", "leaflet-heat.js"]


def js_string(s: str) -> str:
    """把文本安全嵌入 <script>/<style> 之间（避免 </script> 提前闭合）。"""
    return s.replace("</", "<\\/")


def build(data: dict) -> str:
    html = TEMPLATE.read_text(encoding="utf-8")
    city = data.get("city", "美食")

    vendor_css = "\n".join(
        "<style>\n" + js_string((VENDOR / f).read_text(encoding="utf-8")) + "\n</style>"
        for f in CSS_FILES if (VENDOR / f).exists()
    )
    vendor_js = "\n".join(
        "<script>\n" + js_string((VENDOR / f).read_text(encoding="utf-8")) + "\n</script>"
        for f in JS_FILES if (VENDOR / f).exists()
    )

    html = html.replace("__VENDOR_CSS__", vendor_css)
    html = html.replace("__VENDOR_JS__", vendor_js)
    html = html.replace("__CITY__", str(city).replace("<", "&lt;").replace(">", "&gt;"))

    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    html, n = re.subn(
        r"/\*__DATA__\*/\s*\{.*?\}",
        "/*__DATA__*/ " + payload,
        html,
        count=1,
        flags=re.S,
    )
    if n != 1:
        raise RuntimeError("模板中的 /*__DATA__*/ 占位符未被找到，构建失败")

    if "__VENDOR_" in html or "__CITY__" in html or 'city:"__CITY__"' in html:
        raise RuntimeError("仍有未替换的占位符，构建失败")
    return html


def main():
    ap = argparse.ArgumentParser(description="干饭 Pro 离线地图构建器")
    ap.add_argument("data", nargs="?", help="地图数据 JSON 文件")
    ap.add_argument("output", nargs="?", help="输出 HTML 路径")
    ap.add_argument("--demo", action="store_true", help="用内置示例数据生成")
    args = ap.parse_args()

    if args.demo:
        data = {
            "city": "示例城市",
            "center": [30.657, 104.081],
            "restaurants": [
                {"id": "r_01", "name": "示例老字号", "dish": "示例菜", "category": "传统宴席",
                 "lat": 30.657, "lng": 104.081, "score": 8.7, "avg_price": "约 ¥60",
                 "must_order": ["示例菜", "招牌汤"], "confidence": "high", "consistency": "高",
                 "sources": ["amap_demo"], "note": "演示数据，非真实推荐", "ad_risk": "low"},
                {"id": "r_02", "name": "示例小吃店", "dish": "示例小吃", "category": "市井小吃",
                 "lat": 30.664, "lng": 104.074, "score": 7.2, "avg_price": "约 ¥20",
                 "must_order": ["示例小吃"], "confidence": "medium", "consistency": "中",
                 "sources": ["ugc_demo"], "note": "演示数据，非真实推荐", "ad_risk": "medium"},
            ],
        }
        out = Path(args.output or "food-map-demo.html")
    elif args.data and args.output:
        data = json.loads(Path(args.data).read_text(encoding="utf-8"))
        out = Path(args.output)
    else:
        ap.error("需要数据 JSON 与输出路径，或使用 --demo")

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build(data), encoding="utf-8")
    print(f"已生成离线地图：{out.resolve()}  ({out.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
