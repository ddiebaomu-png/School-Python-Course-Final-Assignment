# -*- coding: utf-8 -*-
"""远山 · 国内旅行指南 —— Flask + SQLite 版

运行：
    pip install -r requirements.txt
    python app.py            # 打开 http://127.0.0.1:5000
    python app.py --reset    # 重建数据库（数据以 data.py 为准）

数据库：instance/yuanshan.db，首次启动自动建表并写入 18 条景点记录。
"""

import argparse
import csv
import io
import json
import os
import sqlite3
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import quote, urlencode

from flask import Flask, jsonify, render_template, request, Response, abort

from data import SPOTS

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "instance" / "yuanshan.db"

app = Flask(__name__)
app.json.ensure_ascii = False  # 接口直接输出中文

# ---------------------------------------------------------------- 数据库

SCHEMA = """
CREATE TABLE IF NOT EXISTS spots (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    ord       INTEGER NOT NULL,
    name      TEXT    NOT NULL UNIQUE,
    region    TEXT    NOT NULL,
    loc       TEXT    NOT NULL,
    type      TEXT    NOT NULL,
    level     TEXT    NOT NULL,
    price     TEXT    NOT NULL,
    price_num INTEGER NOT NULL DEFAULT 0,
    hours     TEXT    NOT NULL,
    best      TEXT    NOT NULL,
    whc       INTEGER NOT NULL DEFAULT 0,
    scale     TEXT    NOT NULL,
    intro     TEXT    NOT NULL,
    tips      TEXT    NOT NULL,
    src       TEXT    NOT NULL,
    url       TEXT    NOT NULL,
    img       TEXT    NOT NULL,
    alt       TEXT    NOT NULL,
    lon       REAL,
    lat       REAL,
    label_pos TEXT,
    dx        REAL DEFAULT 0,
    dy        REAL DEFAULT 0,
    haystack  TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_spots_region ON spots(region);
CREATE TABLE IF NOT EXISTS weather (
    name       TEXT PRIMARY KEY,
    fetched_at REAL NOT NULL,
    payload    TEXT NOT NULL
);
"""


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def build_haystack(s):
    """把一条记录压成一段可被 LIKE 命中的小写文本。"""
    parts = [
        s["name"], s["loc"], s["region"], s["type"], s["level"],
        s["price"], s["hours"], s["best"], s["scale"], s["intro"],
        " ".join(s["tips"]),
        "%d 年 世界遗产" % s["whc"] if s["whc"] else "",
    ]
    return " ".join(parts).lower()


def init_db(reset=False):
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if reset and DB_PATH.exists():
        DB_PATH.unlink()
    conn = connect()
    conn.executescript(SCHEMA)
    rows = [
        (
            i, s["name"], s["region"], s["loc"], s["type"], s["level"],
            s["price"], s["priceNum"], s["hours"], s["best"], s["whc"],
            s["scale"], s["intro"], json.dumps(s["tips"], ensure_ascii=False),
            s["src"], s["url"], s["img"], s["alt"],
            s["lon"], s["lat"], s["pos"], s["dx"], s["dy"], build_haystack(s),
        )
        for i, s in enumerate(SPOTS, start=1)
    ]
    conn.executemany(
        """INSERT OR REPLACE INTO spots
           (ord, name, region, loc, type, level, price, price_num, hours, best,
            whc, scale, intro, tips, src, url, img, alt, lon, lat, label_pos,
            dx, dy, haystack)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        rows,
    )
    conn.commit()
    conn.close()


def row_to_spot(row):
    """数据库行 → 前端/接口使用的字典。"""
    return {
        "order": row["ord"],
        "name": row["name"],
        "region": row["region"],
        "loc": row["loc"],
        "type": row["type"],
        "level": row["level"],
        "price": row["price"],
        "priceNum": row["price_num"],
        "hours": row["hours"],
        "best": row["best"],
        "whc": row["whc"],
        "scale": row["scale"],
        "intro": row["intro"],
        "tips": json.loads(row["tips"]),
        "src": row["src"],
        "url": row["url"],
        "img": row["img"],
        "alt": row["alt"],
        "lon": row["lon"],
        "lat": row["lat"],
        "pos": row["label_pos"] or "r",
        "dx": row["dx"] or 0,
        "dy": row["dy"] or 0,
    }


def like_escape(kw):
    return kw.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def query_spots(q="", region="all"):
    """多关键词空格分隔取交集，均按 AND 组合；region 为 all 时不限制大区。"""
    sql = "SELECT * FROM spots WHERE 1 = 1"
    args = []
    if region and region != "all":
        sql += " AND region = ?"
        args.append(region)
    for kw in (q or "").lower().split():
        sql += " AND haystack LIKE ? ESCAPE '\\'"
        args.append("%" + like_escape(kw) + "%")
    sql += " ORDER BY ord"
    conn = connect()
    rows = conn.execute(sql, args).fetchall()
    conn.close()
    return [row_to_spot(r) for r in rows]


def get_spot(name):
    conn = connect()
    row = conn.execute("SELECT * FROM spots WHERE name = ?", (name,)).fetchone()
    conn.close()
    return row_to_spot(row) if row else None


# ---------------------------------------------------------------- 联网：实时天气（Open-Meteo，免密钥）

WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
WEATHER_TTL = 1800  # 30 分钟内的重复打开直接用库里的缓存，不重复打接口

WMO_TEXT = {
    0: "晴", 1: "大部晴朗", 2: "多云", 3: "阴",
    45: "有雾", 48: "雾凇",
    51: "零星毛毛雨", 53: "毛毛雨", 55: "较密毛毛雨",
    56: "冻毛毛雨", 57: "强冻毛毛雨",
    61: "小雨", 63: "中雨", 65: "大雨",
    66: "冻雨", 67: "强冻雨",
    71: "小雪", 73: "中雪", 75: "大雪", 77: "雪粒",
    80: "阵雨", 81: "较强阵雨", 82: "强阵雨",
    85: "阵雪", 86: "强阵雪",
    95: "雷阵雨", 96: "雷暴伴冰雹", 99: "强雷暴伴冰雹",
}


def _t(value):
    """温度取整；-0.4 这种不要显示成 -0。"""
    if value is None:
        return "--"
    n = int(round(float(value)))
    return "0" if n == 0 else str(n)


def _hhmm(iso):
    """'2026-12-15T07:28' → '07:28'"""
    if not iso or "T" not in iso:
        return ""
    return iso.split("T", 1)[1][:5]


def fetch_weather(lon, lat):
    """按经纬度取当日实况与日出日落；失败抛异常，由上层的缓存兜底。"""
    query = urlencode({
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,weather_code,wind_speed_10m",
        "daily": "sunrise,sunset,temperature_2m_max,temperature_2m_min",
        "timezone": "Asia/Shanghai",
        "forecast_days": 1,
    })
    req = urllib.request.Request(
        WEATHER_URL + "?" + query,
        headers={"User-Agent": "YuanshanTravelGuide/1.0 (+local)"},
    )
    with urllib.request.urlopen(req, timeout=6) as resp:
        raw = json.loads(resp.read().decode("utf-8"))

    cur = raw.get("current") or {}
    daily = raw.get("daily") or {}
    code = int(cur.get("weather_code", -1))
    temp = cur.get("temperature_2m")
    tmax = (daily.get("temperature_2m_max") or [None])[0]
    tmin = (daily.get("temperature_2m_min") or [None])[0]
    sunrise = _hhmm((daily.get("sunrise") or [""])[0])
    sunset = _hhmm((daily.get("sunset") or [""])[0])

    text = WMO_TEXT.get(code, "天气")
    parts = ["今日 %s" % text]
    if temp is not None:
        parts.append("现 %s℃" % _t(temp))
    if tmax is not None and tmin is not None:
        parts.append("%s—%s℃" % (_t(tmin), _t(tmax)))
    if sunrise and sunset:
        parts.append("日出 %s · 日落 %s" % (sunrise, sunset))
    wind = cur.get("wind_speed_10m")
    if wind is not None:
        parts.append("风 %s km/h" % _t(wind))

    return {
        "summary": " · ".join(parts),
        "text": text,
        "temp": temp,
        "tmax": tmax,
        "tmin": tmin,
        "sunrise": sunrise,
        "sunset": sunset,
        "wind": wind,
        "code": code,
        "observed_at": cur.get("time", ""),
    }


def get_weather(name, lon, lat):
    """先读缓存；过期再联网。联网失败时只要库里有旧数据就照用（标记 stale）。"""
    conn = connect()
    row = conn.execute("SELECT fetched_at, payload FROM weather WHERE name = ?", (name,)).fetchone()
    conn.close()

    if row and time.time() - row["fetched_at"] < WEATHER_TTL:
        data = json.loads(row["payload"])
        data["source"] = "cache"
        return data

    if lon is None or lat is None:
        return None

    try:
        data = fetch_weather(lon, lat)
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError, KeyError, OSError):
        if row:
            data = json.loads(row["payload"])
            data["source"] = "stale"
            data["summary"] = data.get("summary", "") + "（离线缓存）"
            return data
        return None

    conn = connect()
    conn.execute(
        "INSERT OR REPLACE INTO weather (name, fetched_at, payload) VALUES (?,?,?)",
        (name, time.time(), json.dumps(data, ensure_ascii=False)),
    )
    conn.commit()
    conn.close()
    data["source"] = "live"
    return data


# ---------------------------------------------------------------- 页面与接口

@app.route("/")
def index():
    spots = query_spots()
    return render_template(
        "index.html",
        spots=spots,
        spots_json=json.dumps(spots, ensure_ascii=False),
        total=len(spots),
        regions=[
            {"name": r, "count": sum(1 for s in spots if s["region"] == r)}
            for r in ["华北", "华东", "华中", "华南", "西南", "西北"]
        ],
    )


@app.get("/api/spots")
def api_spots():
    items = query_spots(request.args.get("q", ""), request.args.get("region", "all"))
    return jsonify({"count": len(items), "items": items})


@app.get("/api/spots/<path:name>")
def api_spot(name):
    spot = get_spot(name)
    if not spot:
        abort(404, description="没有这处景点")
    return jsonify(spot)


@app.get("/api/compare")
def api_compare():
    a = get_spot(request.args.get("a", ""))
    b = get_spot(request.args.get("b", ""))
    if not a or not b:
        abort(404, description="对比的两处景点都要存在")
    return jsonify({"a": a, "b": b})


@app.get("/api/quote")
def api_quote():
    """清单预算：按名称列表求和，人数 1—9。"""
    names = [n for n in request.args.get("names", "").split(",") if n.strip()]
    try:
        people = max(1, min(9, int(request.args.get("people", 2))))
    except ValueError:
        people = 2
    items = [s for s in (get_spot(n.strip()) for n in names) if s]
    per_person = sum(s["priceNum"] for s in items)
    return jsonify({
        "people": people,
        "items": [{"name": s["name"], "price": s["price"], "priceNum": s["priceNum"]} for s in items],
        "per_person": per_person,
        "total": per_person * people,
    })


@app.get("/api/export.csv")
def api_export():
    """当前筛选结果导出为 CSV（带 BOM，Excel 直接打开不乱码）。"""
    items = query_spots(request.args.get("q", ""), request.args.get("region", "all"))
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "景点", "所在地", "分区", "类型", "等级", "门票", "门票参考价(元)",
        "开放时间", "最佳季节", "世界遗产年份", "体量", "数据来源", "官网",
    ])
    for s in items:
        writer.writerow([
            s["name"], s["loc"], s["region"], s["type"], s["level"], s["price"],
            s["priceNum"], s["hours"], s["best"], s["whc"] or "", s["scale"],
            s["src"], s["url"],
        ])
    body = "\ufeff" + buf.getvalue()
    zh_name = quote("远山·全国名胜数据集.csv")
    return Response(
        body,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition":
                 'attachment; filename="yuanshan-spots.csv"; filename*=UTF-8\'\'' + zh_name},
    )


@app.get("/api/weather/<path:name>")
def api_weather(name):
    """实时天气 + 日出日落；取不到也返回 200，前端据此显示离线提示。"""
    spot = get_spot(name)
    if not spot:
        abort(404, description="没有这处景点")
    data = get_weather(spot["name"], spot["lon"], spot["lat"])
    if not data:
        return jsonify({"ok": False, "name": spot["name"], "error": "天气服务暂时连不上"})
    return jsonify({"ok": True, "name": spot["name"], "data": data})


@app.get("/api/regions")
def api_regions():
    conn = connect()
    rows = conn.execute(
        "SELECT region, COUNT(*) AS n FROM spots GROUP BY region ORDER BY MIN(ord)"
    ).fetchall()
    conn.close()
    return jsonify([{"region": r["region"], "count": r["n"]} for r in rows])


@app.errorhandler(404)
def not_found(err):
    if request.path.startswith("/api/"):
        return jsonify({"error": str(getattr(err, "description", "not found"))}), 404
    return render_template("index.html", spots=query_spots(),
                           spots_json=json.dumps(query_spots(), ensure_ascii=False),
                           total=len(SPOTS), regions=[]), 404


init_db()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="远山 · 国内旅行指南")
    parser.add_argument("--reset", action="store_true", help="删除并重建数据库")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", 5000)))
    parser.add_argument("--debug", action="store_true", help="开启调试模式（改代码自动重载）")
    args = parser.parse_args()
    if args.reset:
        init_db(reset=True)
        print("数据库已重建：%s" % DB_PATH)
    print("远山 · 国内旅行指南  →  http://127.0.0.1:%d" % args.port)
    app.run(host="127.0.0.1", port=args.port, debug=args.debug)
