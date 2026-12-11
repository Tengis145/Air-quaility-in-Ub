# -*- coding: utf-8 -*-
"""
export_research_data.py
=======================
Web сайтын «Судалгаа» хэсэгт зориулж Web/data/research.js файлыг үүсгэнэ.

- Датаны тойм (жил, сарын NO2 дундаж, харуулын тоо) нь cache_daily_wide.parquet-с
  ШУУД тооцоологдоно.
- Загваруудын үр дүн (MAE/RMSE, feature importance, KNN k, feature engineering,
  100 айлын таамаглал) нь дипломын ажлын хүснэгтүүдээс (v9, 2026.06) авсан утга.

Ажиллуулах:  python export_research_data.py
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parent
OUT = BASE / "Web" / "data" / "research.js"


def r1(v):
    return None if pd.isna(v) else round(float(v), 1)


def daily_no2_2026() -> pd.DataFrame:
    """2026 оны NO2-ийн хоногийн дундаж (харуул тус бүрээр):
    1–5 сар: 2026.01.01-2026.05.31.xlsx, 11–12 сар: New excel data.../merged_hourly.csv.
    (cache_daily_wide.parquet-д 2026 оны дата бараг байхгүй тул эх файлаас уншина.)"""
    from no2_pipeline import _read_one_file, _split_column

    raw = _read_one_file(BASE / "2026.01.01-2026.05.31.xlsx")
    cols = {c: _split_column(str(c))[1] for c in raw.columns
            if c != "date" and _split_column(str(c))[0] == "NO2"}
    long = raw[["date"] + list(cols)].melt(id_vars="date", var_name="col", value_name="NO2")
    long["station"] = long["col"].map(cols)
    long["NO2"] = pd.to_numeric(long["NO2"], errors="coerce")
    parts = [long[["date", "station", "NO2"]]]

    new_dirs = sorted(BASE.glob("New excel data*"))
    if new_dirs and (new_dirs[-1] / "merged_hourly.csv").exists():
        h = pd.read_csv(new_dirs[-1] / "merged_hourly.csv", parse_dates=["time"])
        parts.append(h.rename(columns={"time": "date"})[["date", "station", "NO2"]])

    hourly = pd.concat(parts).dropna(subset=["NO2"])
    hourly = hourly[(hourly["NO2"] >= 0) & (hourly["date"].dt.year == 2026)]
    hourly["date"] = hourly["date"].dt.normalize()
    return hourly.groupby(["date", "station"])["NO2"].mean().reset_index()


def data_overview() -> dict:
    cache = pd.read_parquet(BASE / "cache_daily_wide.parquet")   # дипломын датасет (KPI-д)
    d = pd.concat([cache[cache["date"].dt.year <= 2025][["date", "station", "NO2"]], daily_no2_2026()])
    d["year"] = d["date"].dt.year
    d["month"] = d["date"].dt.month
    full_years = d
    winter = full_years[full_years["month"].isin([11, 12, 1, 2])]
    summer = full_years[full_years["month"].isin([6, 7, 8])]
    years = sorted(full_years["year"].unique())
    by_year = full_years.groupby("year")["NO2"].mean()
    w = winter.groupby("year")["NO2"].mean()
    s = summer.groupby("year")["NO2"].mean()
    months_2026 = sorted(d[d["year"] == 2026]["month"].unique().tolist())
    monthly = d.groupby("month")["NO2"].mean()
    return {
        "n_stations": int(cache["station"].nunique()),
        "n_station_days": int(len(cache)),
        "n_no2_days": int(cache["NO2"].notna().sum()),
        "date_from": cache["date"].min().strftime("%Y-%m-%d"),
        "date_to": cache["date"].max().strftime("%Y-%m-%d"),
        "months_2026": months_2026,          # 2026 онд аль саруудын дата байгаа
        "yearly": {
            "years": [int(y) for y in years],
            "all": [r1(by_year.get(y)) for y in years],
            "winter": [r1(w.get(y)) for y in years],
            "summer": [r1(s.get(y)) for y in years],
        },
        "monthly": {"months": list(range(1, 13)), "no2": [r1(monthly.get(m)) for m in range(1, 13)]},
    }


# ---- Дипломын ажлын хүснэгтүүд (Diplomiin_Ajil_v9_zassan_June1.docx) ----
THESIS = {
    "title": "NOxCast: Python-д суурилсан NO₂ таамаглалын модел",
    "school": "МУБИС · Математик, байгалийн ухааны сургууль · Мэдээлэл зүйн тэнхим",
    "author": "О.Тэнгис",
    "advisor": "Ч.Долгоржав (Магистр)",
    "reviewer": "Т.Батболд (Магистр)",
    "year": 2026,
    # Хүснэгт 2.4.2
    "models": [
        {"name": "Суурь мэдрэлийн сүлжээ (Baseline NN)", "mae": 55.57, "rmse": 61.20, "n": 61},
        {"name": "Шинэ мэдрэлийн сүлжээ (NN)", "mae": 25.31, "rmse": 30.34, "n": 59},
        {"name": "Сайжруулсан мэдрэлийн сүлжээ (NN)", "mae": 12.38, "rmse": 16.32, "n": 55},
        {"name": "XGBoost", "mae": 9.50, "rmse": 11.95, "n": 51},
    ],
    # Хүснэгт 2.3.1
    "architecture": {
        "cols": ["Суурь мэдрэлийн сүлжээ (Baseline NN)", "Шинэ мэдрэлийн сүлжээ (NN)", "Сайжруулсан мэдрэлийн сүлжээ (NN)", "XGBoost"],
        "rows": [
            ["Шинж чанарын тоо (Features)", "8", "11", "11", "12"],
            ["Давхаргын бүтэц (Architecture)", "128-64-32-1", "128-64-32-1", "256-128-64-32-1", "500 мод, гүн 6"],
            ["Алдааны функц (Loss)", "Дундаж квадрат алдаа (MSE)", "Дундаж квадрат алдаа (MSE)", "Хубер (Huber)", "–"],
            ["Багцын нормалчлал (BatchNorm)", "Үгүй", "Үгүй", "Тийм (2)", "–"],
            ["Санамсаргүй унтраалт (Dropout)", "0.2", "0.2", "0.3 / 0.2 / 0.1", "–"],
            ["Эрт зогсоолт (Early stopping)", "Үгүй", "Үгүй", "Тийм (хүлээх давталт (patience) 30)", "–"],
            ["Өмнөх өдрийн утга (Lag feature)", "Үгүй", "Тийм", "Тийм", "Тийм"],
        ],
    },
    # Хүснэгт 2.4.3
    "importance": [
        ["NO2_lag1", 0.32, "Өчигдрийн NO₂"],
        ["NO2_rolling7", 0.18, "7 хоногийн дундаж"],
        ["NO2_monthly_avg", 0.14, "Сарын дундаж"],
        ["NO2_lag3", 0.09, "3 хоногийн өмнөх"],
        ["T", 0.08, "Температур"],
        ["WS", 0.06, "Салхины хурд"],
        ["month_cos", 0.05, "Улирлын мөчлөг"],
    ],
    # Хүснэгт 2.2.3
    "knn": {"k": [3, 5, 7, 10], "mae": [17.4, 16.2, 16.9, 18.5]},
    # Хүснэгт 2.2.4
    "fe_steps": [
        ["Цаг уур,\nхугацаа", 8, 57.6],
        ["+ сарын дундаж\n(monthly avg)", 9, 21.8],
        ["+ мөчлөг\n(sin/cos)", 13, 20.0],
        ["+ өмнөх өдөр\n(lag 1, 3, 7)", 16, 18.0],
    ],
    # Хүснэгт 2.4.1 — 100 айл, NO2 (µg/m³); None = таамаглал гараагүй
    "sample_100ail": {
        "dates": ["2026-03-15", "2026-03-16", "2026-03-17", "2026-03-18", "2026-03-19", "2026-03-20", "2026-03-21",
                  "2026-03-22", "2026-03-24", "2026-03-25", "2026-03-26", "2026-03-27", "2026-04-17", "2026-04-18",
                  "2026-04-19", "2026-04-20", "2026-04-21", "2026-04-22", "2026-04-23", "2026-04-24", "2026-04-25",
                  "2026-04-26", "2026-04-27", "2026-04-28", "2026-04-29", "2026-04-30", "2026-05-01", "2026-05-02",
                  "2026-05-03", "2026-05-04", "2026-05-05", "2026-05-06", "2026-05-07", "2026-05-08", "2026-05-09",
                  "2026-05-10", "2026-05-11", "2026-05-12", "2026-05-13", "2026-05-14", "2026-05-15", "2026-05-16"],
        "actual": [10, 10, 12, 17, 16, 20, 19, 19, 17, 14, 45, 31, 10, 17, 3, 17, 19, 11, 10, 11, 9, 7, 30, 23, 19, 10,
                   15, 15, 24, 16, 7, 7, 10, 8, 7, 9, 26, 11, 10, 10, 5, 5],
        "Сайжруулсан NN": [22.45, 23.0, 23.89, 44.59, 36.5, 44.84, 35.41, 29.51, 39.63, 30.22, 45.08, 33.23, 2.89, 0.0,
                           29.36, 32.92, 54.83, 17.26, 26.86, 26.89, 9.93, 0.0, 15.07, 29.96, 7.22, 6.41, 7.44, 0.0,
                           16.78, 13.24, 4.58, 19.48, 16.61, 0.0, 27.19, 14.46, 22.06, 13.74, 0.0, 14.96, 2.7, 0.0],
        "XGBoost": [28.77, 26.66, 28.66, 40.53, 41.24, 41.01, 36.72, 24.8, 36.09, 23.51, 36.49, 28.67, 28.28, 18.84,
                    23.46, 18.3, 53.83, 19.49, 15.3, 19.32, 14.64, 8.85, 18.74, 21.91, 14.66, 20.73, 13.67, 16.41,
                    17.96, 31.97, 19.54, 19.48, 16.48, 12.73, 13.1, 15.4, 18.85, 13.69, 7.22, 18.1, 11.4, 9.18],
    },
}


def main():
    bundle = {"overview": data_overview(), "thesis": THESIS}
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("// Автоматаар үүсгэсэн файл — export_research_data.py\n")
        f.write("window.RESEARCH = ")
        f.write(json.dumps(bundle, ensure_ascii=False, indent=1))
        f.write(";\n")
    ov = bundle["overview"]
    print(f"[OK] {OUT}  ({ov['n_stations']} харуул, {ov['n_station_days']} харуул-өдөр, {ov['date_from']} – {ov['date_to']})")


if __name__ == "__main__":
    main()
