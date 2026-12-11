# -*- coding: utf-8 -*-
"""
update_web_new_data.py
======================
"New excel data ..." хавтсанд байгаа харуулын «last_amb_hour_time» .xls
файлуудыг уншиж, Web/data/data.js дахь тухайн харуулуудын мэдээллийг шинэчилнэ.

Ажиллуулах:  python update_web_new_data.py
Шинэ .xls файл нэмэх бүрт дахин ажиллуулахад болно (давхардсан цагийг арилгана).
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pandas as pd

from no2_pipeline import overall_aqi, aqi_category

BASE = Path(__file__).resolve().parent
# "New excel data ..." нэртэй хавтас (нэрийн төгсгөл өөрчлөгдөж болно)
SRC_DIR = sorted(BASE.glob("New excel data*"))[-1]
WEB_DATA = BASE / "Web" / "data"
MERGED_CSV = SRC_DIR / "merged_hourly.csv"
HISTORY_DAYS = 120

# Файл доторх гарчгийн (2-р мөр) эхлэл -> data.js дахь станцын код (Тайлбар.xlsx-ийн дагуу).
# Файлын нэр буруу байж болох тул гарчгаар нь танина.
TITLE_TO_CODE = {
    "100 айл": "U2",
    "Баруун 4 зам": "RS",
    "Бөхийн өргөө": "U1",
    "Мишээл экспо": "MO",
    "Шархад": "UB14",
    "Амгалан": "AMG",
    "Налайх": "UB15",
    "Нисэх": "NIS",
    "Толгойт": "TOL",
    "Ургах наран": "BG",
    "Яармаг": "UB16",
    "МҮОНРТ": "MNB",
    "МНТҮ": "MNB",
    "Зурагт": "MNB",
    "Тахилт": "U3",
    "Цахилгаан станц": "IN",
    "Хайлааст": "UB11",
    "5-р буудал": "UB12",
    "5 буудал": "UB12",
    "Зайсан": "UB13",
}
# data.js-д байхгүй шинэ станц (байршил нь ойролцоо)
NEW_STATIONS = {
    "UB16": {"name": "Yarmag", "lat": 47.857, "lon": 106.822, "location_precision": "approx"},
}
# Гарчгийн мөрийн (4-р мөр) бохирдуулагчийн нэр -> багана
HEADER_TO_POL = {
    "PM10": "PM10",
    "PM2.5": "PM25",
    "Озон": "O3",
    "Азотын давхар исэл": "NO2",
    "Нүүрстөрөгчийн дутуу исэл": "CO",
    "Хүхрийн давхар исэл": "SO2",
}
POLS = list(HEADER_TO_POL.values())   # нэгж: µg/m³, CO нь mg/m³


def read_station_file(path: Path):
    xl = pd.read_excel(path, header=None)
    title = str(xl.iloc[1, 0]).strip()
    # Гарчигт латин/кирилл ижил харагддаг үсэг холилдсон байдаг (жишээ нь "MНTҮ-2")
    key = title.translate(str.maketrans("MTHABCEKOPX", "МТНАВСЕКОРХ"))
    code = next((c for k, c in TITLE_TO_CODE.items() if key.startswith(k)), None)
    if code is None:
        return None, title
    # Зарим файлд «нэгдсэн индекс» багана нэмэгдсэн байдаг тул баганыг нэрээр нь олно
    cols = {i: HEADER_TO_POL[str(h).strip()] for i, h in xl.iloc[3].items() if str(h).strip() in HEADER_TO_POL}
    raw = xl.iloc[6:]                                  # 0-5 мөр: гарчиг, нэгж
    raw = raw[raw[0].notna()]
    # Огноо "2026-12-08:24" хэлбэртэй: 24 цаг = дараагийн өдрийн 00:00
    parts = raw[0].astype(str).str.split(":", expand=True)
    time = pd.to_datetime(parts[0]) + pd.to_timedelta(parts[1].astype(int), unit="h")
    df = pd.DataFrame({"time": time.values, "station": code})
    for i, pol in cols.items():
        vals = pd.to_numeric(raw[i], errors="coerce")
        df[pol] = vals.where(vals >= 0).values      # сөрөг утга = мэдрэгчийн алдаа -> хоосон
    return df, title


def load_new_hourly() -> pd.DataFrame:
    frames, seen = [], {}
    for f in sorted(SRC_DIR.glob("*.xls")):
        df, title = read_station_file(f)
        if df is None:
            print(f"[!] Танигдаагүй харуул «{title}», алгаслаа: {f.name}")
            continue
        code = df["station"].iloc[0]
        key = (code, df["time"].min(), df["time"].max())
        if key in seen:
            print(f"[!] «{seen[key]}» ба «{f.name}» хоёр ижил «{title}»-ийн дата агуулж байна (нэгийг нь тооцно)")
        seen[key] = f.name
        frames.append(df)
    hourly = pd.concat(frames).sort_values(["station", "time"])
    hourly = hourly.drop_duplicates(["station", "time"], keep="last").reset_index(drop=True)
    hourly.to_csv(MERGED_CSV, index=False, encoding="utf-8-sig")
    return hourly


def to_daily(hourly: pd.DataFrame) -> pd.DataFrame:
    """no2_pipeline.build_daily_wide-тай ижил: цагийн утгын энгийн хоногийн дундаж."""
    h = hourly.copy()
    h["date"] = h["time"].dt.normalize()
    for pol in POLS:
        if pol not in h:
            h[pol] = float("nan")
    daily = h.groupby(["station", "date"])[POLS].mean().reset_index()
    daily[["AQI", "Dominant_Pollutant"]] = daily.apply(overall_aqi, axis=1)
    return daily


def r(v, nd=1):
    return None if pd.isna(v) else round(float(v), nd)


def main():
    hourly = load_new_hourly()
    daily = to_daily(hourly)
    print(f"[OK] {len(hourly)} цагийн мөр, {hourly.time.min()} – {hourly.time.max()}")

    js_path = WEB_DATA / "data.js"
    backup = WEB_DATA / "data.js.bak_before_new_data"
    if not backup.exists():
        shutil.copy2(js_path, backup)
    text = js_path.read_text(encoding="utf-8")
    bundle = json.loads(text.split("window.AQ_DATA = ", 1)[1].rstrip().rstrip(";"))

    new_last = daily["date"].max()
    by_code = {s["code"]: s for s in bundle["stations"]}

    for code, grp in daily.groupby("station"):
        grp = grp.sort_values("date")
        valid = grp.dropna(subset=["NO2"])
        if valid.empty:
            valid = grp.dropna(subset=["AQI"])
        if valid.empty:
            print(f"[!] {code}: ашиглах утга алга, алгаслаа")
            continue
        latest = valid.iloc[-1]
        cat, color = aqi_category(latest["AQI"])
        if code not in by_code:                      # шинэ станц (жишээ нь Яармаг)
            s = {"code": code, **NEW_STATIONS[code]}
            bundle["stations"].append(s)
            by_code[code] = s
        s = by_code[code]
        s.update({
            "aqi": None if pd.isna(latest["AQI"]) else round(float(latest["AQI"])),
            "dominant_pollutant": latest["Dominant_Pollutant"],
            "category": cat,
            "color": color,
            "no2": r(latest["NO2"]), "pm25": r(latest["PM25"]), "pm10": r(latest["PM10"]),
            "co": r(latest["CO"], 2), "so2": r(latest["SO2"]),
            "temp": None,  # шинэ файлд температур байхгүй
            "last_reported": latest["date"].strftime("%Y-%m-%d"),
        })
        hist = grp[grp["date"] > grp["date"].max() - pd.Timedelta(days=HISTORY_DAYS)]
        bundle["history"][code] = {
            "dates": hist["date"].dt.strftime("%Y-%m-%d").tolist(),
            "no2": [r(v) for v in hist["NO2"]],
            "aqi": [None if pd.isna(v) else round(float(v)) for v in hist["AQI"]],
        }
        # Хуучин таамаглал 2026.06-ын тул шинэ түүхийн ард хуучирсан огноогоор
        # гарна — загварыг дахин ажиллуулах хүртэл хасна.
        bundle["forecast"].pop(code, None)

    # Хуучирсан эсэхийг шинэ сүүлийн огноогоор дахин тооцох
    for s in bundle["stations"]:
        s["days_stale"] = int((new_last - pd.Timestamp(s["last_reported"])).days)
        s["is_stale"] = s["days_stale"] > 3

    bundle["meta"]["n_stations"] = len(bundle["stations"])

    # Хотын дундаж AQI — зөвхөн шинэ (хуучраагүй) станцуудаар
    fresh = [s["aqi"] for s in bundle["stations"] if not s["is_stale"] and s["aqi"] is not None]
    city = round(sum(fresh) / len(fresh)) if fresh else None
    city_cat, city_color = aqi_category(city)
    bundle["meta"].update({
        "generated_at": pd.Timestamp.now().isoformat(),
        "last_data_date": new_last.strftime("%Y-%m-%d"),
        "city_avg_aqi": city,
        "city_category": city_cat,
        "city_color": city_color,
    })

    with open(js_path, "w", encoding="utf-8") as f:
        f.write("// Автоматаар үүсгэсэн файл — no2_pipeline.export_web_json() + update_web_new_data.py\n")
        f.write("window.AQ_DATA = ")
        f.write(json.dumps(bundle, ensure_ascii=False, indent=2))
        f.write(";\n")

    print(f"[OK] Web/data шинэчлэгдлээ. Сүүлийн огноо: {new_last.date()}, хотын дундаж AQI: {city} ({city_cat})")
    for code in sorted(daily["station"].unique()):
        s = by_code[code]
        print(f"     {code:5} {s['name']:<16} AQI {s['aqi']}  NO2 {s['no2']}  PM2.5 {s['pm25']}  ({s['last_reported']})")


if __name__ == "__main__":
    main()
