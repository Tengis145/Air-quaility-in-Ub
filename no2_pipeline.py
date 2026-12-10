# -*- coding: utf-8 -*-
"""
no2_pipeline.py
================
Улаанбаатар хотын агаарын чанарын (NO2 болон бусад бохирдуулагч) өгөгдлийг
цэвэрлэх, нэгтгэх, загварчлах, 30 хоногийн урьдчилсан таамаглал гаргах,
мөн Web dashboard-д зориулж JSON экспортлох нэгдсэн pipeline.

Хоёр Jupyter notebook (АБ 1-different-version of NO2 .ipynb ба
АБ 1-different-version of NO2 -final-version.ipynb) энэ модулийг импортлож
ашигладаг тул логик нэг газар байрлаж, давхардал багасна.

Author: pipeline generated for Kaggle ML — Air quality in UB project.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent

# ---------------------------------------------------------------------------
# 1. Эх сурвалж файлууд
# ---------------------------------------------------------------------------
# Excel файлууд өдөр бүр давхардсан (cumulative snapshot) хэлбэрээр хадгалагддаг
# тул хамгийн бүрэн хувилбаруудыг сонгож, давхардлыг арилгана.
YEARLY_FILES = [
    "2020.01.01-12.31.xlsx",
    "2021.01.01-12.31.xlsx",
    "2022.01.01-12.31.xlsx",
    "2023.01.01-12.31.xlsx",
    "2024.01.01-12.31.xlsx",
    "2025.01.01-2026.03.20.xlsx",
    "2026.01.01-2026.05.31.xlsx"

]
# 2025 болон 2026 оны хамгийн сүүлийн (хамгийн урт хугацаа хамарсан) snapshot-ууд
FILL_2025 = "2025.01.01-2026.03.20.xlsx"
FILL_2026 = "2026.01.01-2026.05.31.xlsx"

SOURCE_FILES = YEARLY_FILES + [FILL_2025, FILL_2026]

# ---------------------------------------------------------------------------
# 2. Станцын код normalize хийх (файлуудад нэг станцыг өөр өөрөөр бичсэн байдаг:
#    жишээ нь UB14 / U14 / ub14 — эдгээрийг нэг канон код руу нэгтгэнэ)
# ---------------------------------------------------------------------------
STATION_ALIASES = {
    "MO": ["mo"],
    "RS": ["rs"],
    "U3": ["u3"],
    "U1": ["u1"],
    "U2": ["u2"],
    "IN": ["in"],
    "BG": ["bg"],
    "UB11": ["u11", "ub11"],
    "UB12": ["ub12"],
    "UB13": ["u13", "ub13"],
    "UB14": ["u14", "ub14"],
    "UB15": ["u15", "ub15"],
    "TOL": ["tol"],
    "MNB": ["mnb"],
    "AMG": ["amg"],
    "NIS": ["nis"],
}
ALIAS_TO_CANON = {alias: canon for canon, aliases in STATION_ALIASES.items() for alias in aliases}

# Станцын дэлгэрэнгүй мэдээлэл: (Монгол/Англи нэр, өргөрөг, уртраг)
# Координат: боломжтой тохиолдолд WAQI/aqicn.org-ийн станцын индекс
# (https://api.waqi.info/search/) болон Wikipedia-с баталгаажуулсан БОДИТ солбилцол
# ("exact"); тэнд байхгүй станцуудад дүүргийн/хорооллын нэрд үндэслэсэн ойролцоо
# байрлал ("approx", доор тайлбартай) ашигласан. Өмнөх хувилбарт бүх 16 станцад
# зохиомол/ойролцоо координат ашигласан нь газрын зураг дээр буруу харагдах шалтгаан
# байсныг энд засав.
STATION_INFO = {
    # --- Баталгаажсан бодит координат (WAQI станцын индекс) ---
    "MO":   {"name": "Misheel Expo",          "official_code": "УБ-1",  "lat": 47.894281, "lon": 106.882475, "precision": "exact"},
    "RS":   {"name": "Baruun 4 zam",          "official_code": "УБ-2",  "lat": 47.915911, "lon": 106.895014, "precision": "exact"},
    "U1":   {"name": "Bukhiin Urguu",         "official_code": "УБ-4",  "lat": 47.917606, "lon": 106.937361, "precision": "exact"},
    "U2":   {"name": "100 ail",               "official_code": "УБ-5",  "lat": 47.932906, "lon": 106.921383, "precision": "exact"},
    "BG":   {"name": "Urgakh naran khoroolol","official_code": "УБ-8",  "lat": 47.866461, "lon": 107.118019, "precision": "exact"},
    "TOL":  {"name": "Tolgoit",               "official_code": "APRD-1","lat": 47.922495, "lon": 106.794805, "precision": "exact"},
    "MNB":  {"name": "MNB stants",            "official_code": "MNB",   "lat": 47.929732, "lon": 106.888629, "precision": "exact"},
    "AMG":  {"name": "Amgalan",               "official_code": "APRD-3","lat": 47.913429, "lon": 106.997907, "precision": "exact"},
    "NIS":  {"name": "Nisekh",                "official_code": "APRD-4","lat": 47.863943, "lon": 106.779094, "precision": "exact"},
    # Nalaikh: WAQI-д алга, гэхдээ Nalaikh дүүргийн төвийн координат Wikipedia-аар
    # баталгаажсан ("Nalaikh, Ulaanbaatar", 47°46'21"N 107°15'13"E)
    "UB15": {"name": "Nalaikh",               "official_code": "УБ-15", "lat": 47.772500, "lon": 107.253610, "precision": "exact"},
    # --- WAQI/aqicn-д ганц ч тохирол олдоогүй, дүүргийн нэрд үндэслэсэн ОЙРОЛЦОО байршил ---
    "U3":   {"name": "Takhilt",               "official_code": "УБ-3",  "lat": 47.885000, "lon": 106.905000, "precision": "approx"},
    "IN":   {"name": "Tsahilgaan stants",     "official_code": "УБ-7",  "lat": 47.902000, "lon": 106.867000, "precision": "approx"},
    "UB11": {"name": "Khailaast",             "official_code": "УБ-11", "lat": 47.940000, "lon": 106.725000, "precision": "approx"},
    "UB12": {"name": "5-n buudal",            "official_code": "УБ-12", "lat": 47.907000, "lon": 106.879000, "precision": "approx"},
    "UB13": {"name": "Zaisan",                "official_code": "УБ-13", "lat": 47.884500, "lon": 106.937600, "precision": "approx"},
    "UB14": {"name": "Sharkhad",              "official_code": "УБ-14", "lat": 47.925000, "lon": 106.965000, "precision": "approx"},
}
ALL_STATIONS = list(STATION_INFO.keys())

# ---------------------------------------------------------------------------
# 3. Бохирдуулагч/цаг уурын код normalize
# ---------------------------------------------------------------------------
POLLUTANT_ALIASES = {
    "NO2": ["no2"],
    "NO": ["no"],
    "NOX": ["nox"],
    "SO2": ["so2"],
    "CO": ["co"],
    "O3": ["o3"],
    "PM10": ["p10", "pm10", "cpm10"],
    "PM25": ["p25", "pm25", "cpm25"],
    "T": ["t", "tc"],
    "WS": ["ws"],
    "WD": ["wd"],
    "RH": ["rh"],
    "AP": ["ap"],
    "PR": ["pr", "pre"],
}
ALIAS_TO_POLLUTANT = {a: p for p, aliases in POLLUTANT_ALIASES.items() for a in aliases}
KEEP_POLLUTANTS = list(POLLUTANT_ALIASES.keys())


def _split_column(col_name: str):
    """'NO2_Mo' -> ('NO2', 'MO'); returns (None, None) if not recognised."""
    parts = col_name.split("_", 1)
    if len(parts) != 2:
        return None, None
    raw_pol, raw_station = parts
    pol = ALIAS_TO_POLLUTANT.get(raw_pol.lower())
    station = ALIAS_TO_CANON.get(raw_station.lower())
    if pol is None or station is None:
        return None, None
    return pol, station


# ---------------------------------------------------------------------------
# 4. Excel файл унших (эхний өгөгдлийн мөр нь нэгж (unit), header дараа нь)
# ---------------------------------------------------------------------------
def _read_one_file(path: Path) -> pd.DataFrame:
    df = pd.read_excel(path, header=0)
    first_col = df.columns[0]
    if first_col != "date":
        df = df.rename(columns={first_col: "date"})
    # Эхний өгөгдлийн мөр бол хэмжлийн нэгж (unit) байдаг тул хасна
    df = df.iloc[1:].copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date"])
    return df


def load_all_raw(data_dir: Path | str = BASE_DIR, verbose: bool = True) -> pd.DataFrame:
    """Бүх эх сурвалж xlsx файлыг уншиж, нэг цагийн (hourly) long-format
    DataFrame болгож нэгтгэнэ: columns = [date, station, pollutant, value].
    """
    data_dir = Path(data_dir)
    frames = []
    for fname in SOURCE_FILES:
        fpath = data_dir / fname
        if not fpath.exists():
            if verbose:
                print(f"  [АНХААР] Файл олдсонгүй, алгасав: {fname}")
            continue
        raw = _read_one_file(fpath)
        value_cols = [c for c in raw.columns if c != "date"]

        # Багана бүрийг pollutant/station болгож задлаад зөвхөн танигдсан
        # (KEEP_POLLUTANTS, ALL_STATIONS) баганыг үлдээнэ
        keep_map = {}
        for c in value_cols:
            pol, station = _split_column(str(c))
            if pol is not None and station is not None:
                keep_map[c] = (pol, station)

        sub = raw[["date"] + list(keep_map.keys())].copy()
        long = sub.melt(id_vars="date", var_name="raw_col", value_name="value")
        long["pollutant"] = long["raw_col"].map(lambda c: keep_map[c][0])
        long["station"] = long["raw_col"].map(lambda c: keep_map[c][1])
        long["value"] = pd.to_numeric(long["value"], errors="coerce")
        long = long.drop(columns="raw_col").dropna(subset=["value"])

        frames.append(long)
        if verbose:
            print(f"  [OK] {fname}: {len(raw):,} мөр цагийн өгөгдөл ачааллаа "
                  f"({raw['date'].min().date()} -> {raw['date'].max().date()})")

    all_long = pd.concat(frames, ignore_index=True)
    # Давхардсан snapshot-уудаас үүссэн (date, station, pollutant) давхардлыг арилгах:
    # сүүлд ачаалагдсан файл (илүү шинэ snapshot) утгыг эрхэмлэнэ.
    all_long = all_long.drop_duplicates(subset=["date", "station", "pollutant"], keep="last")
    return all_long


# ---------------------------------------------------------------------------
# 5. Цагийн өгөгдлийг өдрийн дундаж болгон нэгтгэх (wide format)
# ---------------------------------------------------------------------------
def build_daily_wide(hourly_long: pd.DataFrame) -> pd.DataFrame:
    """long hourly -> daily wide: index=[date, station], columns=pollutants."""
    hourly_long = hourly_long.copy()
    hourly_long["date_only"] = hourly_long["date"].dt.normalize()

    daily = (
        hourly_long
        .groupby(["date_only", "station", "pollutant"])["value"]
        .mean()
        .reset_index()
        .rename(columns={"date_only": "date"})
    )
    wide = daily.pivot_table(index=["date", "station"], columns="pollutant", values="value").reset_index()
    wide.columns.name = None

    # Станцын мета мэдээлэл нэмэх
    wide["station_name"] = wide["station"].map(lambda s: STATION_INFO[s]["name"])
    wide["lat"] = wide["station"].map(lambda s: STATION_INFO[s]["lat"])
    wide["lon"] = wide["station"].map(lambda s: STATION_INFO[s]["lon"])

    wide = wide.sort_values(["station", "date"]).reset_index(drop=True)
    return wide


CACHE_PATH = BASE_DIR / "cache_daily_wide.parquet"


def load_daily_wide(data_dir: Path | str = BASE_DIR, cache_path: Path | str = CACHE_PATH,
                     force_reload: bool = False, verbose: bool = True) -> pd.DataFrame:
    """Өдрийн дундаж (wide) DataFrame-ийг эх Excel файлуудаас угсарна. Excel
    файлууд том (нийт ~7 сая мөр цагийн өгөгдөл) тул унших нь хэдэн минут
    зарцуулдаг — иймд эхний удаа боловсруулсны дараа parquet кэш файлд
    хадгалж, дараагийн дуудлагууд түүнээс шууд уншина (force_reload=True бол
    дахин боловсруулна)."""
    cache_path = Path(cache_path)
    if cache_path.exists() and not force_reload:
        if verbose:
            print(f"[КЭШ] {cache_path.name} файлаас өдрийн датаг уншиж байна...")
        df = pd.read_parquet(cache_path)
        df["date"] = pd.to_datetime(df["date"])
        return _refresh_station_meta(df)

    if verbose:
        print("[БОЛОВСРУУЛАЛТ] Эх Excel файлуудаас цагийн өгөгдлийг ачааллаж байна "
              "(анхны удаад ~2-3 минут зарцуулж болно)...")
    hourly = load_all_raw(data_dir, verbose=verbose)
    daily = build_daily_wide(hourly)
    daily.to_parquet(cache_path, index=False)
    if verbose:
        print(f"[OK] Өдрийн дата кэшлэгдлээ -> {cache_path.name} ({len(daily):,} мөр)")
    return daily


def _refresh_station_meta(df: pd.DataFrame) -> pd.DataFrame:
    """Кэшлэгдсэн parquet файл дахь station_name/lat/lon нь хуучин (кэш үүсгэх үеийн)
    STATION_INFO-г шингээсэн байдаг тул — станцын координат засварлагдах бүрд кэшийг
    устгах шаардлагагүйн тулд — уншсан даруйд STATION_INFO-с ШИНЭЭР дахин холбож
    бичнэ."""
    df = df.copy()
    df["station_name"] = df["station"].map(lambda s: STATION_INFO[s]["name"])
    df["lat"] = df["station"].map(lambda s: STATION_INFO[s]["lat"])
    df["lon"] = df["station"].map(lambda s: STATION_INFO[s]["lon"])
    return df


# ---------------------------------------------------------------------------
# 6. AQI тооцоолол (US EPA-ийн breakpoint-д үндэслэсэн, олон бохирдуулагч)
# ---------------------------------------------------------------------------
# EPA-ийн албан ёсны breakpoint-ууд ppm/ppb нэгжтэй тул, манай өгөгдөл µg/m3 (эсвэл
# mg/m3) байдаг тул стандарт хөрвүүлэлт хийж байж AQI тооцоолно (25°C, 1 atm):
#   NO2: 1 ppb  = 1.88  µg/m3
#   SO2: 1 ppb  = 2.62  µg/m3
#   CO : 1 ppm  = 1.145 mg/m3
_UGM3_PER_PPB_NO2 = 1.88
_UGM3_PER_PPB_SO2 = 2.62
_MGM3_PER_PPM_CO = 1.145

_BP_NO2_PPB = [(0, 50, 0, 53), (51, 100, 54, 100), (101, 150, 101, 360),
               (151, 200, 361, 649), (201, 300, 650, 1249), (301, 500, 1250, 2049)]
_BP_SO2_PPB = [(0, 50, 0, 35), (51, 100, 36, 75), (101, 150, 76, 185),
               (151, 200, 186, 304), (201, 300, 305, 604), (301, 500, 605, 1004)]
_BP_CO_PPM = [(0, 50, 0.0, 4.4), (51, 100, 4.5, 9.4), (101, 150, 9.5, 12.4),
              (151, 200, 12.5, 15.4), (201, 300, 15.5, 30.4), (301, 500, 30.5, 50.4)]
_BP_PM25 = [(0, 50, 0.0, 12.0), (51, 100, 12.1, 35.4), (101, 150, 35.5, 55.4),
            (151, 200, 55.5, 150.4), (201, 300, 150.5, 250.4), (301, 500, 250.5, 500.4)]
_BP_PM10 = [(0, 50, 0, 54), (51, 100, 55, 154), (101, 150, 155, 254),
            (151, 200, 255, 354), (201, 300, 355, 424), (301, 500, 425, 604)]


def _breakpoint_aqi(value: float, breakpoints) -> float | None:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return None
    for lo_aqi, hi_aqi, lo_bp, hi_bp in breakpoints:
        if lo_bp <= value <= hi_bp:
            return (hi_aqi - lo_aqi) / (hi_bp - lo_bp) * (value - lo_bp) + lo_aqi
    return 500.0 if value > breakpoints[-1][3] else 0.0


def sub_aqi_no2(ugm3):
    if ugm3 is None or (isinstance(ugm3, float) and np.isnan(ugm3)):
        return None
    return _breakpoint_aqi(ugm3 / _UGM3_PER_PPB_NO2, _BP_NO2_PPB)


def sub_aqi_so2(ugm3):
    if ugm3 is None or (isinstance(ugm3, float) and np.isnan(ugm3)):
        return None
    return _breakpoint_aqi(ugm3 / _UGM3_PER_PPB_SO2, _BP_SO2_PPB)


def sub_aqi_co(mgm3):
    if mgm3 is None or (isinstance(mgm3, float) and np.isnan(mgm3)):
        return None
    return _breakpoint_aqi(mgm3 / _MGM3_PER_PPM_CO, _BP_CO_PPM)


def sub_aqi_pm25(ugm3):
    return _breakpoint_aqi(ugm3, _BP_PM25)


def sub_aqi_pm10(ugm3):
    return _breakpoint_aqi(ugm3, _BP_PM10)


SUB_AQI_FUNCS = {
    "NO2": sub_aqi_no2,
    "SO2": sub_aqi_so2,
    "CO": sub_aqi_co,
    "PM25": sub_aqi_pm25,
    "PM10": sub_aqi_pm10,
}


def overall_aqi(row: pd.Series):
    """Тухайн мөрөнд байгаа бүх бохирдуулагчийн sub-AQI-с хамгийн ихийг сонгож,
    давамгайлсан бохирдуулагчийг (dominant pollutant) буцаана. IQAir/AQICN
    маягийн 'нэгдсэн AQI' тооцооллын логик."""
    best_aqi, best_pol = None, None
    for pol, func in SUB_AQI_FUNCS.items():
        if pol not in row.index:
            continue
        aqi = func(row[pol])
        if aqi is None:
            continue
        if best_aqi is None or aqi > best_aqi:
            best_aqi, best_pol = aqi, pol
    return pd.Series({"AQI": best_aqi, "Dominant_Pollutant": best_pol})


# AQI-ийн 6 түвшний өнгө нь дэлхий нийтэд танигдсан стандарт конвенц (ногооноос
# хүрэн хүртэл), iqair.com / aqicn.org зэрэг сайтуудтай ижил логик.
AQI_LEVELS = [
    (50, "Цэвэр", "#0ca30c"),
    (100, "Дунд зэрэг", "#fab219"),
    (150, "Мэдрэмтгий бүлэгт хортой", "#ec835a"),
    (200, "Эрүүл мэндэд хортой", "#d03b3b"),
    (300, "Маш их хортой", "#4a3aa7"),
    (float("inf"), "Аюултай", "#7e0023"),
]


def aqi_category(aqi: float):
    if aqi is None or (isinstance(aqi, float) and np.isnan(aqi)):
        return "Мэдээлэлгүй", "#9e9e9e"
    for threshold, label, color in AQI_LEVELS:
        if aqi <= threshold:
            return label, color
    return AQI_LEVELS[-1][1], AQI_LEVELS[-1][2]


# ---------------------------------------------------------------------------
# 7. KNN импутаци (дутуу утгыг нөхөх)
# ---------------------------------------------------------------------------
def knn_impute_daily(daily_wide: pd.DataFrame, target_cols=None, n_neighbors: int = 5) -> pd.DataFrame:
    from sklearn.impute import KNNImputer

    if target_cols is None:
        target_cols = ["NO2", "NO", "NOX", "SO2", "CO", "O3", "PM10", "PM25", "T", "WS", "WD", "RH", "AP"]
    target_cols = [c for c in target_cols if c in daily_wide.columns]

    out = daily_wide.copy()
    for station, grp in out.groupby("station"):
        idx = grp.index
        sub = grp[target_cols]
        if sub.notna().sum().sum() == 0:
            continue
        # keep_empty_features=True: зарим станц тодорхой бохирдуулагчийг огт
        # хэмждэггүй тул тухайн багана бүхэлдээ NaN байж болно — sklearn
        # анхныхаараа ийм баганыг гаралтаас хасдаг тул баганын тоо (mismatch)
        # алдаа гаргадаг байсныг засав.
        imputer = KNNImputer(n_neighbors=n_neighbors, keep_empty_features=True)
        try:
            imputed = imputer.fit_transform(sub)
        except ValueError:
            continue
        out.loc[idx, target_cols] = imputed
    return out


# ---------------------------------------------------------------------------
# 8. Feature engineering
# ---------------------------------------------------------------------------
def add_calendar_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["month"] = df["date"].dt.month
    df["day"] = df["date"].dt.day
    df["weekday"] = df["date"].dt.weekday
    df["doy"] = df["date"].dt.dayofyear
    df["doy_sin"] = np.sin(2 * np.pi * df["doy"] / 365.25)
    df["doy_cos"] = np.cos(2 * np.pi * df["doy"] / 365.25)
    df["weekday_sin"] = np.sin(2 * np.pi * df["weekday"] / 7)
    df["weekday_cos"] = np.cos(2 * np.pi * df["weekday"] / 7)
    df["is_heating_season"] = df["month"].isin([10, 11, 12, 1, 2, 3]).astype(int)
    return df


def add_lag_roll_features(df: pd.DataFrame, target: str = "NO2") -> pd.DataFrame:
    df = df.sort_values(["station", "date"]).copy()
    g = df.groupby("station")[target]
    for lag in (1, 3, 7, 14):
        df[f"{target}_lag{lag}"] = g.shift(lag)
    df[f"{target}_roll7"] = df.groupby("station")[target].transform(
        lambda x: x.shift(1).rolling(7, min_periods=2).mean())
    df[f"{target}_roll30"] = df.groupby("station")[target].transform(
        lambda x: x.shift(1).rolling(30, min_periods=5).mean())
    return df


def monthly_climatology(df: pd.DataFrame, cols=("T", "WS", "AP", "RH")) -> pd.DataFrame:
    """Станц, сар тус бүрийн түүхэн дундаж (ирээдүйн цаг уурыг тооцох сурогч
    (proxy) утга болгон ирээдүйн features-д ашиглана)."""
    cols = [c for c in cols if c in df.columns]
    clim = df.groupby(["station", "month"])[cols].mean().reset_index()
    clim.columns = ["station", "month"] + [f"{c}_clim" for c in cols]
    return clim


FEATURE_COLS_BASE = [
    "month", "doy_sin", "doy_cos", "weekday_sin", "weekday_cos", "is_heating_season",
    "NO2_lag1", "NO2_lag3", "NO2_lag7", "NO2_lag14", "NO2_roll7", "NO2_roll30",
    "T_clim", "WS_clim", "AP_clim", "RH_clim",
]


def prepare_model_frame(daily_wide: pd.DataFrame):
    df = add_calendar_features(daily_wide)
    df = add_lag_roll_features(df, target="NO2")
    clim = monthly_climatology(df)
    df = df.merge(clim, on=["station", "month"], how="left")
    station_dummies = pd.get_dummies(df["station"], prefix="st")
    df = pd.concat([df, station_dummies], axis=1)  # 'station' (текст код) баганыг хадгална
    station_dummy_cols = list(station_dummies.columns)
    feature_cols = FEATURE_COLS_BASE + station_dummy_cols
    return df, feature_cols, station_dummy_cols


# ---------------------------------------------------------------------------
# 9. Загвар сургах / үнэлэх
# ---------------------------------------------------------------------------
def train_no2_model(df_model: pd.DataFrame, feature_cols: list[str], test_days: int = 60):
    """Сүүлийн test_days өдрийг тест болгон авч, үлдсэнийг сургалтад ашиглана.
    Станц бүр өөр өөр огноонд мэдээлэл дуусдаг (заримынх 2025-11-25, зөвхөн
    U2 л 2026-05-31 хүртэл үргэлжилдэг) тул хугацааны тайрлагыг НЭГ ЛАВ
    огноогоор биш, СТАНЦ ТУС БҮРИЙН өөрийн сүүлийн огнооноос тооцно — эс
    тэгвэл ихэнх станцын тест мөр алга болж, үнэлгээ гажигтай гарна."""
    from xgboost import XGBRegressor
    from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

    data = df_model.dropna(subset=["NO2"] + feature_cols).copy()
    data = data.sort_values("date")

    station_max_date = data.groupby("station")["date"].transform("max")
    cutoff = station_max_date - pd.Timedelta(days=test_days)
    train = data[data["date"] <= cutoff]
    test = data[data["date"] > cutoff]

    model = XGBRegressor(
        n_estimators=400, max_depth=5, learning_rate=0.04,
        subsample=0.85, colsample_bytree=0.85, reg_lambda=1.0,
        random_state=42, n_jobs=-1,
    )
    model.fit(train[feature_cols], train["NO2"])

    metrics = {}
    if len(test) > 0:
        pred = model.predict(test[feature_cols])
        metrics = {
            "MAE": float(mean_absolute_error(test["NO2"], pred)),
            "RMSE": float(np.sqrt(mean_squared_error(test["NO2"], pred))),
            "R2": float(r2_score(test["NO2"], pred)),
            "n_test": int(len(test)),
            "n_train": int(len(train)),
        }
    return model, metrics, (train, test)


# ---------------------------------------------------------------------------
# 10. 30 хоногийн урьдчилсан таамаглал (recursive multi-step forecast)
# ---------------------------------------------------------------------------
def forecast_next_days(model, daily_wide: pd.DataFrame, station_dummy_cols: list[str],
                        n_days: int = 30) -> pd.DataFrame:
    """Станц бүрийн хувьд сүүлийн мэдэгдэж буй өдрөөс хойш n_days өдрийн NO2-ийг
    алхам алхмаар (recursive) таамаглана: өчигдрийн таамаглалыг өнөөдрийн lag
    feature болгон ашиглана.

    АНХААРАХ: станц бүр өөрийн мэдээллийн сүүлийн огнооноос эхлэн таамаглана
    (нэг ерөнхий сүүлийн огноо биш) — учир нь зарим станц удаан хугацаанд
    (жишээ нь сүүлийн 6 сар) мэдээлэл ирүүлээгүй байж болно; тэдгээрийг
    хамгийн идэвхтэй станцтай ижил өдрөөс таамаглавал lag/rolling feature-үүд
    хэт хуучирсан (stale) утга дээр суурилж, таамаглал бодит бус болно."""
    clim = monthly_climatology(add_calendar_features(daily_wide))

    results = []
    for station in daily_wide["station"].unique():
        hist = daily_wide[daily_wide["station"] == station].sort_values("date").copy()
        hist = hist.dropna(subset=["NO2"])
        if hist.empty:
            continue
        hist = add_calendar_features(hist)
        no2_hist = list(hist["NO2"].values)

        station_last_date = hist["date"].max()
        future_dates = pd.date_range(station_last_date + pd.Timedelta(days=1), periods=n_days, freq="D")

        st_clim = clim[clim["station"] == station].set_index("month")

        for d in future_dates:
            month = d.month
            row = {
                "month": month,
                "doy_sin": np.sin(2 * np.pi * d.dayofyear / 365.25),
                "doy_cos": np.cos(2 * np.pi * d.dayofyear / 365.25),
                "weekday_sin": np.sin(2 * np.pi * d.weekday() / 7),
                "weekday_cos": np.cos(2 * np.pi * d.weekday() / 7),
                "is_heating_season": int(month in (10, 11, 12, 1, 2, 3)),
                "NO2_lag1": no2_hist[-1] if len(no2_hist) >= 1 else np.nan,
                "NO2_lag3": no2_hist[-3] if len(no2_hist) >= 3 else np.nan,
                "NO2_lag7": no2_hist[-7] if len(no2_hist) >= 7 else np.nan,
                "NO2_lag14": no2_hist[-14] if len(no2_hist) >= 14 else np.nan,
                "NO2_roll7": np.nanmean(no2_hist[-7:]) if len(no2_hist) >= 1 else np.nan,
                "NO2_roll30": np.nanmean(no2_hist[-30:]) if len(no2_hist) >= 1 else np.nan,
            }
            if month in st_clim.index:
                row["T_clim"] = st_clim.loc[month, "T_clim"] if "T_clim" in st_clim.columns else np.nan
                row["WS_clim"] = st_clim.loc[month, "WS_clim"] if "WS_clim" in st_clim.columns else np.nan
                row["AP_clim"] = st_clim.loc[month, "AP_clim"] if "AP_clim" in st_clim.columns else np.nan
                row["RH_clim"] = st_clim.loc[month, "RH_clim"] if "RH_clim" in st_clim.columns else np.nan
            for c in station_dummy_cols:
                row[c] = 1 if c == f"st_{station}" else 0

            X_row = pd.DataFrame([row])[FEATURE_COLS_BASE + station_dummy_cols]
            pred = float(model.predict(X_row)[0])
            pred = max(pred, 0.0)
            no2_hist.append(pred)

            results.append({"date": d, "station": station, "Predicted_NO2": pred})

    fdf = pd.DataFrame(results)
    fdf["station_name"] = fdf["station"].map(lambda s: STATION_INFO[s]["name"])
    return fdf


# ---------------------------------------------------------------------------
# 11. Web dashboard-д зориулсан JSON экспорт
# ---------------------------------------------------------------------------
def export_web_json(daily_wide_aqi: pd.DataFrame, forecast_df: pd.DataFrame,
                     metrics: dict, out_dir: Path | str, history_days: int = 120):
    out_dir = Path(out_dir)
    (out_dir / "data").mkdir(parents=True, exist_ok=True)

    last_date = daily_wide_aqi["date"].max()

    # --- stations.json: станц бүрийн ХАМГИЙН СҮҮЛИЙН МЭДЭЭЛЭЛТЭЙ өдөр ---
    # (Нэг ерөнхий сүүлийн огноог бүх станцад хэрэглэхгүй — станцууд өөр өөр
    # огноонд зогссон тул ингэвэл ихэнх станц "мэдээлэлгүй" гарна. Үүний
    # оронд станц тус бүрийн өөрийн сүүлийн NO2-той өдрийг ашиглаж, хэрэглэгчид
    # мэдээлэл хэдийнээс хойш шинэчлэгдээгүйг (last_reported) харуулна.)
    valid = daily_wide_aqi.dropna(subset=["NO2"])
    latest_idx = valid.groupby("station")["date"].idxmax()
    latest = daily_wide_aqi.loc[latest_idx].copy()

    stations_out = []
    for _, r in latest.iterrows():
        cat, color = aqi_category(r.get("AQI"))
        days_stale = int((last_date - r["date"]).days)
        stations_out.append({
            "code": r["station"],
            "name": r["station_name"],
            "lat": r["lat"],
            "lon": r["lon"],
            "location_precision": STATION_INFO.get(r["station"], {}).get("precision", "approx"),
            "aqi": None if pd.isna(r.get("AQI")) else round(float(r["AQI"])),
            "dominant_pollutant": r.get("Dominant_Pollutant"),
            "category": cat,
            "color": color,
            "no2": None if pd.isna(r.get("NO2")) else round(float(r["NO2"]), 1),
            "pm25": None if pd.isna(r.get("PM25")) else round(float(r["PM25"]), 1),
            "pm10": None if pd.isna(r.get("PM10")) else round(float(r["PM10"]), 1),
            "co": None if pd.isna(r.get("CO")) else round(float(r["CO"]), 2),
            "so2": None if pd.isna(r.get("SO2")) else round(float(r["SO2"]), 1),
            "temp": None if pd.isna(r.get("T")) else round(float(r["T"]), 1),
            "last_reported": r["date"].strftime("%Y-%m-%d"),
            "days_stale": days_stale,
            "is_stale": days_stale > 3,
        })

    valid_aqi = [s["aqi"] for s in stations_out if s["aqi"] is not None]
    city_avg_aqi = round(sum(valid_aqi) / len(valid_aqi)) if valid_aqi else None
    city_cat, city_color = aqi_category(city_avg_aqi)

    meta = {
        "generated_at": pd.Timestamp.now().isoformat(),
        "last_data_date": last_date.strftime("%Y-%m-%d"),
        "n_stations": len(stations_out),
        "city_avg_aqi": city_avg_aqi,
        "city_category": city_cat,
        "city_color": city_color,
        "model_metrics": metrics,
    }
    with open(out_dir / "data" / "stations.json", "w", encoding="utf-8") as f:
        json.dump({"meta": meta, "stations": stations_out}, f, ensure_ascii=False, indent=2)

    # --- history.json: станц тус бүрийн СҮҮЛИЙН N ӨДРИЙН NO2 & AQI трэнд ---
    # (мөн адил станц тус бүрийн өөрийн сүүлийн огнооноос хойш тооцно)
    station_max = daily_wide_aqi.groupby("station")["date"].transform("max")
    hist = daily_wide_aqi[daily_wide_aqi["date"] > (station_max - pd.Timedelta(days=history_days))].copy()
    history_out = {}
    for station, grp in hist.groupby("station"):
        grp = grp.sort_values("date")
        history_out[station] = {
            "dates": grp["date"].dt.strftime("%Y-%m-%d").tolist(),
            "no2": [None if pd.isna(v) else round(float(v), 1) for v in grp["NO2"]],
            "aqi": [None if pd.isna(v) else round(float(v)) for v in grp["AQI"]],
        }
    with open(out_dir / "data" / "history.json", "w", encoding="utf-8") as f:
        json.dump(history_out, f, ensure_ascii=False, indent=2)

    # --- forecast.json: 30 хоногийн NO2 таамаглал ---
    forecast_out = {}
    for station, grp in forecast_df.groupby("station"):
        grp = grp.sort_values("date")
        aqi_vals = [sub_aqi_no2(v) for v in grp["Predicted_NO2"]]
        forecast_out[station] = {
            "dates": pd.to_datetime(grp["date"]).dt.strftime("%Y-%m-%d").tolist(),
            "no2": [round(float(v), 1) for v in grp["Predicted_NO2"]],
            "aqi_no2": [None if a is None else round(a) for a in aqi_vals],
        }
    with open(out_dir / "data" / "forecast.json", "w", encoding="utf-8") as f:
        json.dump(forecast_out, f, ensure_ascii=False, indent=2)

    # --- data.js: index.html-ийг file:// -ээр шууд нээхэд fetch()-ийн CORS
    # хязгаарлалтад өртөхгүйн тулд бүх датаг нэг JS bundle болгож нэмж хадгална ---
    bundle = {
        "meta": meta,
        "stations": stations_out,
        "history": history_out,
        "forecast": forecast_out,
    }
    with open(out_dir / "data" / "data.js", "w", encoding="utf-8") as f:
        f.write("// Автоматаар үүсгэсэн файл — no2_pipeline.export_web_json()-с гарна.\n")
        f.write("window.AQ_DATA = ")
        f.write(json.dumps(bundle, ensure_ascii=False, indent=2))
        f.write(";\n")

    print(f"[OK] Web JSON экспорт хийгдлээ -> {out_dir / 'data'}")
    print(f"     stations.json  : {len(stations_out)} станц")
    print(f"     history.json   : {len(history_out)} станцын сүүлийн {history_days} өдөр")
    print(f"     forecast.json  : {len(forecast_out)} станцын 30 хоногийн таамаглал")
    print(f"     data.js        : dashboard-ийн шууд ашиглах нэгдсэн bundle")
    return meta
