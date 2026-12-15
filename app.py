import io
import math
import os
import re
import unicodedata
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="競馬全指数・標準偏差・クロス特注アナライザー V2.4",
    page_icon="🏇",
    layout="wide",
    initial_sidebar_state="expanded",
)

APP_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()

# 設定期間（2025/08〜2026/05/31）固定の5段階分位点境界 [20%, 40%, 60%, 80%]
FIXED_SD_QUANTILES: Dict[str, List[float]] = {
    "F": [12.014978, 14.692669, 16.115519, 17.591779],
    "ARMS": [17.618300, 21.561779, 24.746372, 28.771861],
    "TUA": [33.724677, 42.905566, 49.248331, 56.141176],
    "S": [11.940264, 13.876227, 15.203930, 16.440613],
    "Fup2": [0.986013, 1.210307, 1.406408, 1.604186],
}

SD_CAT_LABELS = ["1.非常に小さい", "2.小さい", "3.標準的", "4.大きい", "5.非常に大きい"]

# ==============================================================================
# 1. 共通ユーティリティ
# ==============================================================================
def norm_text(v) -> str:
    if pd.isna(v):
        return ""
    return unicodedata.normalize("NFKC", str(v)).strip()


def parse_first_int(v):
    s = norm_text(v)
    m = re.search(r"-?\d+", s)
    return int(m.group()) if m else np.nan


def parse_first_float(v):
    s = norm_text(v)
    m = re.search(r"-?\d+(?:\.\d+)?", s)
    return float(m.group()) if m else np.nan


def extract_marks(val) -> List[str]:
    s = norm_text(val).upper()
    if not s:
        return []
    seen = []
    for ch in re.findall(r"[A-Z]", s):
        if ch not in seen:
            seen.append(ch)
    return seen


def parse_jockey_status(pair_str: str) -> str:
    s = norm_text(pair_str)
    if "→" in s:
        prev_j, curr_j = [x.strip() for x in s.split("→", 1)]
        if prev_j and curr_j:
            return "継続" if prev_j == curr_j else "テン乗り"
    return "初/不明"


def classify_class(cls_str: str) -> Tuple[str, int]:
    s = norm_text(cls_str)
    if "障害" in s or s.startswith("障"):
        return ("障害", -3)
    if "G1" in s or "GI" in s or "GⅠ" in s:
        return ("G1", 7)
    if "G2" in s or "GII" in s or "GⅡ" in s:
        return ("G2", 6)
    if "G3" in s or "GIII" in s or "GⅢ" in s:
        return ("G3", 5)
    if "OP" in s or "オープン" in s or "(L)" in s or "・L" in s or ("L" in s and "特" not in s and "勝" not in s):
        return ("OP", 4)
    if "3勝" in s:
        return ("3勝", 3)
    if "2勝" in s:
        return ("2勝", 2)
    if "1勝" in s:
        return ("1勝", 1)
    if "未勝利" in s:
        return ("未勝利", 0)
    if "新馬" in s:
        return ("新馬", -1)
    return ("その他", -2)


def detect_track(dist_str: str, change_str: str) -> str:
    d = norm_text(dist_str)
    c = norm_text(change_str)
    if "障" in d or c.endswith("障"):
        return "障"
    if "ダ" in d or c.endswith("ダ"):
        return "ダ"
    if "芝" in d or c.endswith("芝"):
        return "芝"
    return "不明"


def detect_dist_band(dist_str: str) -> str:
    m = re.search(r"(\d{4})", norm_text(dist_str))
    if not m:
        return "不明"
    dist = int(m.group(1))
    if dist <= 1400:
        return "短距離"
    if dist <= 1600:
        return "マイル"
    if dist <= 2000:
        return "中距離"
    return "長距離"


def estimate_waku(umaban, headcount) -> int:
    if pd.isna(umaban) or pd.isna(headcount) or headcount <= 0:
        return 0
    u, n = int(umaban), int(headcount)
    if n <= 8:
        return u
    if n <= 16:
        two_start = 9 - (n - 8)
        return u if u < two_start else two_start + (u - two_start) // 2
    if n == 17:
        return (u + 1) // 2 if u <= 14 else 8
    if n >= 18:
        return (u + 1) // 2 if u <= 12 else (7 if u <= 15 else 8)
    return 0


def classify_sakaro_lap(f2, f1) -> str:
    """
    坂路調教専用：終い2F・1Fの加速/減速6分類（ウッド調教には適用しない）
    - A1: 終い1Fのみ12秒台の加速
    - B1: 終い2Fのみ12秒台の減速
    - A2: 終い2F・1Fともに12秒台の加速
    - B2: 終い2F・1Fともに12秒台の減速
    - A3: 終い1Fが11秒台の加速ラップ（2Fが11秒台含む）
    - B3: 終い2F・1Fともに11秒台の減速ラップ
    """
    if pd.isna(f2) or pd.isna(f1):
        return "-"
    f2, f1 = float(f2), float(f1)
    is_acc = f1 <= f2
    is_dec = f1 > f2
    f1_11 = 11.0 <= f1 < 12.0
    f2_11 = 11.0 <= f2 < 12.0
    f1_12 = 12.0 <= f1 < 13.0
    f2_12 = 12.0 <= f2 < 13.0

    if is_acc and f1_11:
        return "A3"
    if is_dec and f2_11 and f1_11:
        return "B3"
    if is_acc and f2_12 and f1_12:
        return "A2"
    if is_dec and f2_12 and f1_12:
        return "B2"
    if is_acc and f1_12 and not f2_12:
        return "A1"
    if is_dec and f2_12 and not f1_12:
        return "B1"
    return "-"


def read_csv_bytes(file_bytes: bytes) -> pd.DataFrame:
    for enc in ("utf-8-sig", "cp932", "shift_jis", "utf-8"):
        try:
            df = pd.read_csv(io.BytesIO(file_bytes), encoding=enc, dtype=str)
            df.columns = [norm_text(c) for c in df.columns]
            return df
        except Exception:
            continue
    raise ValueError("CSVの文字コードを自動判定できませんでした（UTF-8またはCP932で保存してください）。")


def read_csv_path(filepath: str) -> pd.DataFrame:
    with open(filepath, "rb") as f:
        return read_csv_bytes(f.read())


def scan_repo_csvs(base_dir: str) -> Tuple[List[str], List[str], List[str]]:
    """
    GitHubリポジトリ（app.py と同じフォルダ）内のCSVファイルを自動検出し、
    1) 全指数統合CSV候補（ファイル名内の日付・更新順で最新が先頭）
    2) 坂路調教CSV候補
    3) ウッド調教CSV候補
    に分類して返す。
    """
    if not os.path.isdir(base_dir):
        return [], [], []
    all_csv = [
        fn for fn in os.listdir(base_dir)
        if os.path.isfile(os.path.join(base_dir, fn)) and fn.lower().endswith(".csv")
    ]

    def sort_key(fn: str):
        m = re.search(r"(\d{4})", fn)
        dt_hint = m.group(1) if m else "0000"
        return (dt_hint, os.path.getmtime(os.path.join(base_dir, fn)), fn)

    all_csv.sort(key=sort_key, reverse=True)

    sakaro_csvs = [fn for fn in all_csv if "坂路" in fn]
    wood_csvs = [fn for fn in all_csv if "ウッド" in fn]
    main_csvs = [
        fn for fn in all_csv
        if ("坂路" not in fn) and ("ウッド" not in fn) and (not fn.startswith("v24_"))
    ]
    return main_csvs, sakaro_csvs, wood_csvs


def parse_training_df(tr_df: pd.DataFrame, is_sakaro: bool) -> Dict[str, str]:
    """
    坂路CSV / ウッドCSV から馬名ごとの調教要約を生成する。
    ・坂路：6分類（A1〜A3/B1〜B3）＋4F-2F-1F時計
    ・ウッド：時計表示のみ（A1〜A3は付けない）
    """
    cols = tr_df.columns.tolist()
    name_col = next((c for c in cols if "馬名" in c), None)
    if not name_col:
        return {}

    f4_col = next((c for c in cols if re.search(r"(4F|Lap4|全体)", c, re.I)), None)
    f2_col = next((c for c in cols if re.search(r"(2F|Lap2)", c, re.I) and "1" not in c), None)
    f1_col = next((c for c in cols if re.search(r"(1F|Lap1|終い|ラスト)", c, re.I) and "2" not in c), None)

    res: Dict[str, str] = {}
    for _, r in tr_df.iterrows():
        hname = norm_text(r.get(name_col, ""))
        if not hname or hname in res:
            continue
        v4 = parse_first_float(r[f4_col]) if f4_col else np.nan
        v2 = parse_first_float(r[f2_col]) if f2_col else np.nan
        v1 = parse_first_float(r[f1_col]) if f1_col else np.nan

        if is_sakaro:
            cls6 = classify_sakaro_lap(v2, v1)
            t_parts = []
            if pd.notna(v4):
                t_parts.append(f"{v4:.1f}")
            if pd.notna(v2) and pd.notna(v1):
                t_parts.append(f"({v2:.1f}-{v1:.1f})")
            elif pd.notna(v1):
                t_parts.append(f"(終{v1:.1f})")
            t_str = "".join(t_parts)
            res[hname] = f"{cls6} {t_str}".strip() if cls6 != "-" else (t_str if t_str else "-")
        else:
            t_parts = []
            if pd.notna(v4):
                t_parts.append(f"{v4:.1f}")
            if pd.notna(v1):
                t_parts.append(f"終{v1:.1f}")
            res[hname] = "/".join(t_parts) if t_parts else "有"
    return res


# ==============================================================================
# 2. 標準偏差・レース信頼度エンジン（analyze_race_sd 完全準拠）
# ==============================================================================
def analyze_race_sd_df(df_input: pd.DataFrame, split_date: str = "20260531") -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    出走予定全馬から母標準偏差（ddof=0）および各種統計量を算出し、
    5段階SDカテゴリ・信頼度ランク（S〜D級）を付与する。
    ・結果確定済みレース：消・除・空欄を除外し、止・外は着順99の実出走馬として保持
    ・発走前の当日レース（結果着順が全馬未入力）：消・除のみ除外し、全予定馬を出走対象として保持
    ・元の発走前指数順位は一切繰り上げ・変更しない
    """
    df_raw = df_input.copy()
    text_cols = [
        "日付", "場所R", "レースクラス", "距離", "馬名", "騎手", "調教師",
        "芝ダート変わり", "前走脚質", "間隔", "前走着順", "前走騎手・今走騎手",
        "結果着順", "印(C,N,Z,M)", "種牡馬", "ブリンカー(B)",
    ]
    for c in text_cols:
        if c in df_raw.columns:
            df_raw[c] = df_raw[c].apply(norm_text)
        else:
            df_raw[c] = ""

    df_raw["race_id"] = df_raw["日付"] + "_" + df_raw["場所R"]

    num_cols = [
        "馬番", "単勝人気順位", "距離差", "前馬体重", "前走相手次走馬券内",
        "F指数", "F指数順位", "S指数", "S指数順位",
        "ARMS指数", "ARMS指数順位", "TUA指数", "TUA指数順位",
        "Fup2指数", "Fup2指数順位", "坂路調指数", "坂路調順位",
        "コース連指数", "コース連順位", "血統連指数", "血統連順位",
        "バランス指数", "バランス順位", "時計血指数", "時計血順位",
    ]
    for c in num_cols:
        if c in df_raw.columns:
            df_raw[c] = pd.to_numeric(df_raw[c].apply(norm_text), errors="coerce")
        else:
            df_raw[c] = np.nan

    for pay_c, out_c in [("単勝配当", "単勝配当_num"), ("複勝配当", "複勝配当_num")]:
        if pay_c in df_raw.columns:
            df_raw[out_c] = pd.to_numeric(df_raw[pay_c].apply(norm_text), errors="coerce").fillna(0)
        else:
            df_raw[out_c] = 0.0

    # 実出走判定（消・除・空欄は除外、止・外は着順99の実出走馬として保持）
    df_raw["着順_num"] = df_raw["結果着順"].apply(parse_first_int)
    df_raw["実出走"] = (~df_raw["結果着順"].isin(["消", "除", ""])) & (
        df_raw["着順_num"].notna() | df_raw["結果着順"].isin(["止", "外"])
    )
    df_raw.loc[df_raw["実出走"] & df_raw["着順_num"].isna(), "着順_num"] = 99

    # 発走前CSV（結果着順が1頭も入っていないレース）でも出走馬が消えないよう出走対象フラグを設定
    race_has_res = df_raw.groupby("race_id")["実出走"].transform("sum") > 0
    df_raw["分析対象馬"] = np.where(race_has_res, df_raw["実出走"], ~df_raw["結果着順"].isin(["消", "除"]))

    # 研究1：出走予定全馬から母標準偏差（ddof=0）および各種統計量を算出
    race_rows = []
    for rid, grp in df_raw.groupby("race_id", sort=False):
        row = {
            "race_id": rid,
            "日付": grp["日付"].iloc[0],
            "場所R": grp["場所R"].iloc[0],
            "レースクラス": grp["レースクラス"].iloc[0],
            "距離": grp["距離"].iloc[0],
            "予定頭数": len(grp),
            "実出走頭数": int(grp["実出走"].sum()),
        }
        for p, vc in [("F", "F指数"), ("S", "S指数"), ("ARMS", "ARMS指数"), ("TUA", "TUA指数"), ("Fup2", "Fup2指数")]:
            vals = np.sort(grp[vc].dropna().values)[::-1]
            if len(vals) > 0:
                row[f"{p}_sd"] = float(np.std(vals, ddof=0))
                row[f"{p}_mean"] = float(np.mean(vals))
                row[f"{p}_max"] = float(vals[0])
                row[f"{p}_min"] = float(vals[-1])
                row[f"{p}_median"] = float(np.median(vals))
                row[f"{p}_range"] = float(vals[0] - vals[-1])
                row[f"{p}_diff12"] = float(vals[0] - vals[1]) if len(vals) >= 2 else np.nan
                row[f"{p}_diff34"] = float(vals[2] - vals[3]) if len(vals) >= 4 else np.nan
                row[f"{p}_top3_sd"] = float(np.std(vals[:3], ddof=0)) if len(vals) >= 3 else np.nan
                if p == "F":
                    k20 = max(1, math.ceil(len(vals) * 0.20))
                    row["F_top20_th"] = float(vals[k20 - 1])
            else:
                row[f"{p}_sd"] = np.nan
                row[f"{p}_mean"] = np.nan
                row[f"{p}_diff12"] = np.nan
                if p == "F":
                    row["F_top20_th"] = np.inf

        f1 = set(grp[grp["F指数順位"] == 1]["馬番"].dropna())
        a1 = set(grp[grp["ARMS指数順位"] == 1]["馬番"].dropna())
        fup1 = set(grp[grp["Fup2指数順位"] == 1]["馬番"].dropna())
        row["race_FA_agree"] = len(f1 & a1) > 0
        row["race_FFup_agree"] = len(f1 & fup1) > 0
        race_rows.append(row)

    race_df = pd.DataFrame(race_rows)

    # 研究2・6：設定期間（split_date以前）の分位点で5段階境界を固定（当日CSV時は固定基準を使用）
    train_r = race_df[race_df["日付"] <= split_date]
    for p in ["F", "ARMS", "TUA", "S", "Fup2"]:
        tr_vals = train_r[f"{p}_sd"].dropna() if len(train_r) >= 30 else pd.Series(dtype=float)
        if len(tr_vals) >= 30:
            qs = np.percentile(tr_vals, [20, 40, 60, 80])
        else:
            qs = FIXED_SD_QUANTILES[p]
        race_df[f"{p}_sd_cat"] = pd.cut(
            race_df[f"{p}_sd"],
            bins=[-np.inf, qs[0], qs[1], qs[2], qs[3], np.inf],
            labels=SD_CAT_LABELS,
            right=False,
        ).astype(str).replace("nan", "-")

    # 研究7：レース信頼度ランク（S〜D）付与
    def judge_rank(r):
        if (r["race_FA_agree"] or r["race_FFup_agree"]) and pd.notna(r["ARMS_sd"]) and r["ARMS_sd"] >= 24.75:
            return "S級"
        if pd.notna(r["ARMS_sd"]) and r["ARMS_sd"] >= 24.75 and (
            (pd.notna(r["F_diff12"]) and r["F_diff12"] >= 3.0) or (pd.notna(r["TUA_sd"]) and r["TUA_sd"] >= 49.25)
        ):
            return "A級"
        if pd.notna(r["ARMS_sd"]) and r["ARMS_sd"] < 17.62 and pd.notna(r["F_sd"]) and r["F_sd"] < 14.69 and (not r["race_FA_agree"]):
            return "D級"
        if pd.notna(r["ARMS_sd"]) and r["ARMS_sd"] < 21.56 and (pd.notna(r["F_diff12"]) and r["F_diff12"] <= 2.0):
            return "C級"
        return "B級"

    race_df["信頼度ランク"] = race_df.apply(judge_rank, axis=1)
    race_df["非対称ARMS戦"] = (
        race_df["F_sd"].notna()
        & race_df["ARMS_sd"].notna()
        & (race_df["F_sd"] < 14.69)
        & (race_df["ARMS_sd"] >= 24.75)
    )

    # 元の発走前指数順位を変更せずマージ
    merge_cols = [c for c in race_df.columns if c not in ("日付", "場所R", "レースクラス", "距離")]
    merged = df_raw[df_raw["分析対象馬"]].merge(race_df[merge_cols], on="race_id", how="left").reset_index(drop=True)
    return race_df, merged


def analyze_race_sd(csv_path: str, split_date: str = "20260531") -> Tuple[pd.DataFrame, pd.DataFrame]:
    """ファイルパス指定での互換ラッパー"""
    df_raw = read_csv_path(csv_path)
    return analyze_race_sd_df(df_raw, split_date=split_date)


# ==============================================================================
# 3. V2.4 コア計算エンジン（排他差分クロス加点・勝負レース判定）
# ==============================================================================
MARK_SPECS = {"N": 55, "C": 40, "F": 40, "Y": 35, "D": 35, "M": 30, "Z": 15}

RELIABILITY_META = {
    "S級": ("#d9381e", "#fff0ed", "超信頼・軸鉄板戦（1着固定・少点数推奨）"),
    "A級": ("#d97706", "#fffbeb", "高信頼・能力差明確（本線勝負・ARMS1位単勝も有効）"),
    "B級": ("#2563eb", "#eff6ff", "標準戦（クロス特注バッジ・調教で選別）"),
    "C級": ("#6b7280", "#f3f4f6", "混戦・見送り検討（ARMS単勝不向き・手広め/ケン）"),
    "D級": ("#7c3aed", "#f5f3ff", "低信頼・波乱警戒（新馬/少頭数混戦多め）"),
}


def compute_v24_analysis(df_raw: pd.DataFrame, split_date: str = "20260531") -> Tuple[pd.DataFrame, pd.DataFrame]:
    race_df, df = analyze_race_sd_df(df_raw, split_date=split_date)

    df["前走着順_num"] = df["前走着順"].apply(parse_first_int)
    df["騎手区分"] = df["前走騎手・今走騎手"].apply(parse_jockey_status)
    cls_res = df["レースクラス"].apply(classify_class)
    df["クラス区分"] = [x[0] for x in cls_res]
    df["クラスLv"] = [x[1] for x in cls_res]
    df["トラック"] = [detect_track(d, ch) for d, ch in zip(df["距離"], df["芝ダート変わり"])]
    df["距離帯"] = df["距離"].apply(detect_dist_band)
    df["開催場"] = df["場所R"].apply(lambda s: re.sub(r"\d+", "", s))

    df["F要件C"] = df["F指数"].notna() & (df["F指数"] >= df["F_top20_th"])
    df["F要件数"] = (df["F指数"] >= 66).astype(int) + (df["F指数順位"] <= 3).astype(int) + df["F要件C"].astype(int)
    df["F3要件"] = df["F要件数"].map({3: "S", 2: "A", 1: "B", 0: "-"})
    df["推定枠"] = [estimate_waku(u, n) for u, n in zip(df["馬番"], df["予定頭数"])]

    same_jockey_cnt = df.groupby(["日付", "騎手", "馬番"])["場所R"].transform("count")
    df["同馬番騎手"] = (same_jockey_cnt >= 2) & (df["騎手"] != "")
    df["印リスト"] = df["印(C,N,Z,M)"].apply(extract_marks)

    scores_v24 = []
    badges_v24 = []
    cross_hits = []
    top3_special_hits = []
    asym_arms1_hits = []

    for row in df.to_dict("records"):
        f = row["F指数"]; f_r = row["F指数順位"]; f_req = row["F要件数"]
        s_v = row["S指数"]; s_r = row["S指数順位"]
        a_v = row["ARMS指数"]; a_r = row["ARMS指数順位"]
        t_v = row["TUA指数"]; t_r = row["TUA指数順位"]
        fup_v = row["Fup2指数"]; fup_r = row["Fup2指数順位"]
        c_r = row["コース連順位"]; b_r = row["血統連順位"]; sk_r = row["坂路調順位"]
        trk = row["トラック"]; cls = row["クラス区分"]; cls_lv = row["クラスLv"]
        venue = row["開催場"]; j_st = row["騎手区分"]; d_diff = row["距離差"]
        waku = row["推定枠"]; bw = row["前馬体重"]; p_rnk = row["前走着順_num"]; pop = row["単勝人気順位"]

        f72 = pd.notna(f) and f >= 72
        f72_gt = pd.notna(f) and f > 72
        f70_s3 = pd.notna(f) and f >= 70 and s_r <= 3
        f1_fup1 = (f_r == 1) and (fup_r == 1)
        at_base = (a_r <= 3) and (t_r <= 3)
        fs5 = (f_r <= 5) or (s_r <= 5)
        fup_hi = (fup_r == 1) or (fup_v in (5, 6, 7))
        at_t1 = at_base and fs5 and fup_hi
        at_t2 = at_base and (not fs5) and fup_hi
        at_t3 = at_base and fs5 and (not fup_hi)
        at_t4 = at_base and (not fs5) and (not fup_hi)
        at_fup_all = at_base and fup_hi
        arm1_tua1 = (a_r == 1) and (t_r == 1)
        arm120 = (cls not in ("新馬", "障害")) and pd.notna(a_v) and (a_v >= 120)
        tua190_3 = pd.notna(t_v) and (t_v >= 190) and (t_r <= 3)
        tua210_3 = pd.notna(t_v) and (t_v >= 210) and (t_r <= 3)
        mid_short = pd.notna(d_diff) and (-350 <= d_diff <= -200)
        sk3 = sk_r <= 3
        fup67 = fup_v in (6, 7)
        fup3p = pd.notna(fup_v) and fup_v >= 3
        dirt_s_base = (trk == "ダ") and (s_r == 1) and (waku >= 6) and pd.notna(bw) and (bw >= 480)
        fup_keizoku = (j_st == "継続") and fup67 and (cls_lv >= 3) and pd.notna(p_rnk) and (2 <= p_rnk <= 5)
        fup_ten = (j_st == "テン乗り") and fup67 and (0 <= cls_lv <= 3) and (p_rnk != 1) and (venue not in ("福", "新", "小"))

        sc = 0
        bdg = []
        has_cross = False
        has_top3_special = False
        has_asym_arms1 = False

        # === A. 既存V2.3 共通ベース ===
        if f70_s3:
            sc += 35
        elif pd.notna(s_v) and s_v >= 60:
            sc += 25

        if f1_fup1 and a_r <= 3:
            sc += 45
            bdg.append("F1×Fup1×ARM3")
        elif f1_fup1 and s_r <= 3:
            sc += 38
        elif f1_fup1:
            sc += 30

        if f1_fup1 and (j_st == "継続" or mid_short or sk3 or row["同馬番騎手"]):
            sc += 12

        if at_t1:
            sc += 45 + (10 if arm1_tua1 else 0)
            bdg.append("AT-T1")
        elif at_t2:
            sc += 35
            bdg.append("AT-T2")
        elif at_t3:
            sc += 25 + (10 if arm1_tua1 else 0)
        elif at_t4:
            sc += 10

        if venue in ("名", "小", "東") and mid_short and at_fup_all:
            sc += 30
        elif cls_lv >= 3 and mid_short and at_fup_all:
            sc += 30
        if venue in ("阪", "福") and sk3 and arm120:
            sc += 25
        if venue in ("名", "小", "東") and row["同馬番騎手"] and at_fup_all:
            sc += 20
        if ((cls == "未勝利") or (row["距離帯"] == "マイル")) and (j_st == "テン乗り") and (arm120 or at_fup_all):
            sc += 20
        elif (venue == "中") and (j_st == "テン乗り") and (arm120 or at_fup_all):
            sc += 18

        if (f_r == 1) and (s_r <= 3) and (c_r <= 3):
            sc += 45
        elif (f_r == 1) and (c_r <= 3):
            sc += 30 + (15 if c_r == 1 else 0)
        if pd.notna(f) and f >= 70 and (b_r <= 3):
            sc += 40
        elif (f_r == 1) and (b_r <= 3):
            sc += 25
        if (trk == "ダ") and (f_r == 1) and (t_r <= 3):
            sc += 35
        if (trk == "芝") and (t_r == 1) and (f_r <= 3):
            sc += 20
        if (c_r == 1) and (s_r <= 3):
            sc += 15
        if (f_r <= 3) and (c_r <= 3) and (b_r <= 3):
            sc += 40
        if (f_r <= 3) and sk3 and (c_r <= 3):
            sc += 25
        if (trk == "芝") and (s_r <= 3) and (fup_r <= 3):
            sc += 40
        if (cls_lv >= 5) and pd.notna(f) and f >= 66 and (j_st == "テン乗り"):
            sc += 15
        if (a_r == 1) and fup67 and not (at_t1 or at_t2):
            sc += 35

        for m_ch in row["印リスト"]:
            sc += MARK_SPECS.get(m_ch, 10)
        if row["同馬番騎手"]:
            sc += 3

        if f_r == 1:
            sc += 15
        elif f_r in (2, 3):
            sc += 8
        if s_r == 1:
            sc += 8
        if a_r == 1:
            sc += 15
        elif a_r in (2, 3):
            sc += 5
        if t_r == 1:
            sc += 15
        elif t_r in (2, 3):
            sc += 5
        if fup_r == 1:
            sc += 15

        # === B. V2.4 排他・差分ブースト（既存とけんかしない新クロス特注層） ===
        if f72:
            f_pts = 55
            if f72_gt and (trk == "ダ") and (waku == 8):
                f_pts += 18
                bdg.append("👑F72×ダ8枠")
                has_cross = True
                has_top3_special = True
            elif f72_gt and fup67:
                f_pts += 12
                bdg.append("👑F72×Fup67")
                has_cross = True
            sc += f_pts
        elif f_req == 3:
            f_pts = 30
            if arm120:
                f_pts += 12
                bdg.append("⚡F-S×ARM120")
                has_cross = True
            elif fup67 and not f1_fup1:
                f_pts += 10
                bdg.append("⚡F-S×Fup67")
                has_cross = True
            sc += f_pts
        elif f_req == 2:
            sc += 15

        if arm120 and pd.notna(t_v) and t_v >= 190:
            sc += 25
        elif arm120:
            sc += 15
        elif tua210_3:
            sc += 20
        elif tua190_3:
            sc += 12

        if (trk == "ダ") and tua190_3 and fup67:
            sc += 8 if (at_t1 or at_t2) else 18
            bdg.append("🎯ダTUA×Fup67")
            has_cross = True

        if fup_keizoku:
            k_pts = 65 if pop == 1 else 60
            if f_req >= 2:
                k_pts += 15
                bdg.append("🏆継続Fup×F-A+")
                has_cross = True
                has_top3_special = True
            else:
                bdg.append("継続Fup67")
            sc += k_pts

        if fup_ten:
            if f_req >= 1:
                sc += 25
                bdg.append("🔥テンFup×F-B+")
                has_cross = True
            else:
                sc += 8

        if dirt_s_base:
            d_pts = 50 if (cls_lv >= 1) else 35
            if t_r <= 3:
                d_pts += 15
                bdg.append("💣ダ食×TUA3")
                has_cross = True
                has_top3_special = True
            elif fup3p or (f_req >= 1):
                d_pts += 10
                bdg.append("💣ダ食×Fup/F")
                has_cross = True
            else:
                bdg.append("ダ食(S1外480+)")
            sc += min(d_pts, 70)

        if row["非対称ARMS戦"] and (a_r == 1):
            sc += 22
            bdg.append("🔄非対称ARMS1")
            has_cross = True
            has_asym_arms1 = True

        scores_v24.append(sc)
        badges_v24.append(" ".join(bdg))
        cross_hits.append(has_cross)
        top3_special_hits.append(has_top3_special)
        asym_arms1_hits.append(has_asym_arms1)

    df["V24スコア"] = scores_v24
    df["特注バッジ"] = badges_v24
    df["クロス特注該当"] = cross_hits
    df["三大特注該当"] = top3_special_hits
    df["非対称ARMS1該当"] = asym_arms1_hits

    df = df.sort_values(
        ["race_id", "V24スコア", "F指数", "ARMS指数"],
        ascending=[True, False, False, False],
    ).reset_index(drop=True)
    df["スコア順位"] = df.groupby("race_id").cumcount() + 1

    top_summary = (
        df.groupby("race_id")
        .agg(
            軸馬番=("馬番", "first"),
            軸馬名=("馬名", "first"),
            軸特注バッジ=("特注バッジ", "first"),
            軸クロス特注=("クロス特注該当", "first"),
            軸三大特注=("三大特注該当", "first"),
            軸非対称ARMS1=("非対称ARMS1該当", "first"),
            最高スコア=("V24スコア", "first"),
            クロス特注頭数=("クロス特注該当", "sum"),
        )
        .reset_index()
    )
    race_df = race_df.merge(top_summary, on="race_id", how="left")

    shobu_flags = []
    shobu_reasons = []
    for r in race_df.to_dict("records"):
        reasons = []
        if r["軸三大特注"]:
            reasons.append("3大特注(単回114.9%)")
        if r["軸非対称ARMS1"]:
            reasons.append("非対称ARMS1(単回111.8%)")
        if r["信頼度ランク"] in ("S級", "A級") and r["軸クロス特注"]:
            reasons.append("S/A級×特注(単回103.9%)")
        shobu_flags.append(len(reasons) > 0)
        shobu_reasons.append(" / ".join(reasons) if reasons else "-")

    race_df["勝負レース該当"] = shobu_flags
    race_df["勝負レース理由"] = shobu_reasons
    return race_df, df


def build_ticket_pack(race_horses: pd.DataFrame) -> Dict[str, str]:
    sub = race_horses.sort_values("スコア順位")
    u = [int(x) for x in sub["馬番"].dropna().tolist()]
    names = {int(r["馬番"]): r["馬名"] for _, r in sub.iterrows() if pd.notna(r["馬番"])}

    def fmt(lst):
        return ", ".join(f"{x}({names.get(x, '')[:5]})" for x in lst)

    if len(u) < 4:
        return {"馬連3点": "頭数不足", "3連単8点": "頭数不足", "3連単12点": "頭数不足"}

    return {
        "単勝1点（勝負レース軸狙い撃ち｜実証103.9〜114.9%）": f"軸: {fmt(u[:1])}",
        "馬連3点（1列×2列｜実証78.7〜80.8%）": f"1列: {fmt(u[:1])}  ×  2列: {fmt(u[1:4])}",
        "3連単8点（1・2着折返→3着3〜6位｜実証100.9%）": f"1・2着: {fmt(u[:2])}  →  3着: {fmt(u[2:6])}",
        "3連単12点（1着固定→2着2〜4→3着2〜6｜実証95.9%）": f"1着: {fmt(u[:1])}  →  2着: {fmt(u[1:4])}  →  3着: {fmt(u[1:6])}",
    }


# ==============================================================================
# 4. Streamlit UI（リポジトリCSV自動検出 ＋ ローカルアップロード両対応）
# ==============================================================================
st.title("🏇 競馬全指数・標準偏差・クロス特注アナライザー V2.4")
st.caption("V2.3既存ロジック＋ノートブック間クロス特注（排他差分ブースト）＋単回100%超え『🔥勝負レース』厳選版")

repo_main_csvs, repo_sakaro_csvs, repo_wood_csvs = scan_repo_csvs(APP_DIR)

with st.sidebar:
    st.header("📂 データ選択（リポジトリ / アップロード）")

    source_modes = []
    if repo_main_csvs:
        source_modes.append("📁 リポジトリ内のCSVから選択")
    source_modes.append("📤 PC / スマホからCSVアップロード")

    source_mode = st.radio("読み込み方法", source_modes, index=0)

    raw_df: Optional[pd.DataFrame] = None
    active_file_label = ""

    if source_mode == "📁 リポジトリ内のCSVから選択" and repo_main_csvs:
        sel_repo_file = st.selectbox(
            "全指数統合CSVを選択",
            repo_main_csvs,
            index=0,
            help="GitHubリポジトリ直下にあるCSVを自動検出しています。",
        )
        raw_df = read_csv_path(os.path.join(APP_DIR, sel_repo_file))
        active_file_label = sel_repo_file
    else:
        up_files = st.file_uploader(
            "全指数統合CSVを選択（複数可）",
            type=None,
            accept_multiple_files=True,
        )
        if up_files:
            dfs = [read_csv_bytes(f.getvalue()) for f in up_files]
            raw_df = pd.concat(dfs, ignore_index=True)
            active_file_label = ", ".join(f.name for f in up_files)

    # 調教CSV（リポジトリ内の 出馬表_坂路.csv / 出馬表_ウッド.csv 自動検出 ＋ 手動アップロード）
    st.divider()
    st.subheader("🐎 調教CSV連携（坂路6分類 / ウッド）")
    use_repo_training = st.checkbox(
        "リポジトリ内の調教CSVを自動連携",
        value=True,
        disabled=(len(repo_sakaro_csvs) == 0 and len(repo_wood_csvs) == 0),
    )
    if use_repo_training and (repo_sakaro_csvs or repo_wood_csvs):
        detected_tr = repo_sakaro_csvs + repo_wood_csvs
        st.caption(f"検出済み: {', '.join(detected_tr)}")

    up_sakaro = st.file_uploader("任意：坂路CSVを上書きアップロード", type=None)

    st.divider()
    st.subheader("🎯 ワンクリック勝負レース厳選")
    only_shobu = st.checkbox(
        "🔥 単回100%超え『勝負レース』のみ抽出",
        value=False,
        help="S/A級×特注(103.9%)・非対称ARMS1(111.8%)・3大特注(114.9%)のいずれかに該当するレースだけを表示します。",
    )

    st.divider()
    st.subheader("🔍 詳細フィルタ")
    sel_ranks = st.multiselect(
        "信頼度ランク",
        ["S級", "A級", "B級", "C級", "D級"],
        default=["S級", "A級", "B級", "C級", "D級"],
    )
    only_cross = st.checkbox("クロス特注バッジ保有馬がいるレースのみ", value=False)
    only_asym = st.checkbox("🔄非対称ARMS戦（F低SD×ARMS高SD）のみ", value=False)

if raw_df is None:
    st.info("左のサイドバーから **全指数統合CSV** を選択またはアップロードしてください。")
    st.stop()

race_df, horse_df = compute_v24_analysis(raw_df)

# --- 坂路CSV / ウッドCSV のマージ ---
sakaro_map: Dict[str, str] = {}
wood_map: Dict[str, str] = {}

if up_sakaro is not None:
    try:
        sakaro_map = parse_training_df(read_csv_bytes(up_sakaro.getvalue()), is_sakaro=True)
    except Exception as e:
        st.sidebar.warning(f"坂路CSV読み込みエラー: {e}")
elif use_repo_training and repo_sakaro_csvs:
    try:
        sakaro_map = parse_training_df(read_csv_path(os.path.join(APP_DIR, repo_sakaro_csvs[0])), is_sakaro=True)
    except Exception:
        pass

if use_repo_training and repo_wood_csvs:
    try:
        wood_map = parse_training_df(read_csv_path(os.path.join(APP_DIR, repo_wood_csvs[0])), is_sakaro=False)
    except Exception:
        pass

if sakaro_map:
    horse_df["坂路調教(6分類)"] = horse_df["馬名"].map(sakaro_map).fillna("-")
if wood_map:
    horse_df["ウッド時計"] = horse_df["馬名"].map(wood_map).fillna("-")

# 開催日選択
dates = sorted(race_df["日付"].unique(), reverse=True)
sel_date = st.sidebar.selectbox("開催日を選択", dates, index=0)

st.caption(f"📄 読込中ファイル: **{active_file_label}** ｜ 開催日: **{sel_date}**")

rdf_day = race_df[race_df["日付"] == sel_date].copy()
rdf_view = rdf_day[rdf_day["信頼度ランク"].isin(sel_ranks)].copy()
if only_shobu:
    rdf_view = rdf_view[rdf_view["勝負レース該当"]]
if only_cross:
    rdf_view = rdf_view[rdf_view["クロス特注頭数"] > 0]
if only_asym:
    rdf_view = rdf_view[rdf_view["非対称ARMS戦"]]

# サマリーKPI
c1, c2, c3, c4 = st.columns(4)
c1.metric("表示レース数", f"{len(rdf_view)} / {len(rdf_day)} R")
c2.metric("🔥 勝負レース（単回100%超枠）", f"{int(rdf_day['勝負レース該当'].sum())} R")
c3.metric("S級・A級（高信頼）", f"{int(rdf_day['信頼度ランク'].isin(['S級', 'A級']).sum())} R")
c4.metric("🔄 非対称ARMS戦", f"{int(rdf_day['非対称ARMS戦'].sum())} R")

tab1, tab2 = st.tabs(["📋 レース別詳細 ＆ 馬券パック", "🔥 勝負レース・特注馬一覧"])

with tab1:
    if len(rdf_view) == 0:
        st.warning("条件に一致するレースがありません。サイドバーのフィルタを緩めてください。")
    else:
        race_options = [
            f"{'🔥' if r['勝負レース該当'] else ' '}{r['場所R']} | {r['信頼度ランク']} | {r['レースクラス']} {r['距離']} | 軸:{int(r['軸馬番']) if pd.notna(r['軸馬番']) else '-'} {r['軸馬名']} ({int(r['最高スコア'])}pt)"
            for _, r in rdf_view.iterrows()
        ]
        sel_idx = st.selectbox("分析レースを選択", range(len(race_options)), format_func=lambda i: race_options[i])
        r_info = rdf_view.iloc[sel_idx]
        rid = r_info["race_id"]

        fg, bg, desc = RELIABILITY_META[r_info["信頼度ランク"]]
        shobu_banner = f"<br/><b style='color:#b91c1c;'>🔥 勝負レース該当：{r_info['勝負レース理由']}</b>" if r_info["勝負レース該当"] else ""
        f_sd_disp = f"{r_info['F_sd']:.2f} ({r_info['F_sd_cat']})" if pd.notna(r_info["F_sd"]) else "-"
        a_sd_disp = f"{r_info['ARMS_sd']:.2f} ({r_info['ARMS_sd_cat']})" if pd.notna(r_info["ARMS_sd"]) else "-"
        t_sd_disp = f"{r_info['TUA_sd']:.2f} ({r_info['TUA_sd_cat']})" if pd.notna(r_info["TUA_sd"]) else "-"
        diff12_disp = f"{r_info['F_diff12']:.1f}" if pd.notna(r_info["F_diff12"]) else "-"

        st.markdown(
            f"""
            <div style="padding:12px 16px; border-left:6px solid {fg}; background:{bg}; border-radius:6px; margin-bottom:12px;">
                <b style="color:{fg}; font-size:1.1rem;">【{r_info['信頼度ランク']}】 {r_info['場所R']} {r_info['レースクラス']} ({r_info['距離']} / 予定{int(r_info['予定頭数'])}頭)</b><br/>
                <span>{desc}</span>{shobu_banner}<br/>
                <small>F_SD: <b>{f_sd_disp}</b> (1-2位差: {diff12_disp}) ｜ ARMS_SD: <b>{a_sd_disp}</b> ｜ TUA_SD: <b>{t_sd_disp}</b></small>
            </div>
            """,
            unsafe_allow_html=True,
        )

        sub_h = horse_df[horse_df["race_id"] == rid].copy()

        st.subheader("🎫 V2.4 実証済み馬券パック")
        packs = build_ticket_pack(sub_h)
        for pk_name, pk_str in packs.items():
            st.markdown(f"- **{pk_name}**： `{pk_str}`")

        st.subheader("📊 出走馬 V2.4 評価一覧（スコア順）")
        disp_cols = [
            "スコア順位", "馬番", "推定枠", "馬名", "V24スコア", "特注バッジ",
            "坂路調教(6分類)", "ウッド時計",
            "F3要件", "F指数", "F指数順位", "S指数順位", "ARMS指数", "ARMS指数順位",
            "TUA指数", "TUA指数順位", "Fup2指数", "騎手", "騎手区分", "単勝人気順位",
        ]
        disp_cols = [c for c in disp_cols if c in sub_h.columns]
        st.dataframe(sub_h[disp_cols], use_container_width=True, hide_index=True)

with tab2:
    st.subheader(f"🔥 {sel_date} 単回100%超え『勝負レース』一覧")
    shobu_df = rdf_day[rdf_day["勝負レース該当"]].copy()
    if len(shobu_df) > 0:
        s_cols = ["場所R", "信頼度ランク", "勝負レース理由", "レースクラス", "距離", "軸馬番", "軸馬名", "最高スコア", "軸特注バッジ"]
        st.dataframe(shobu_df[s_cols], use_container_width=True, hide_index=True)
        shobu_csv = shobu_df[s_cols].to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig")
        st.download_button("📥 勝負レース一覧をCSVダウンロード", data=shobu_csv, file_name=f"v24_shobu_races_{sel_date}.csv", mime="text/csv")
    else:
        st.info("選択日の勝負レース該当はありません。")

    st.divider()
    st.subheader(f"📋 {sel_date} 全クロス特注バッジ保有馬リスト")
    cross_df = horse_df[(horse_df["日付"] == sel_date) & (horse_df["クロス特注該当"])].copy()
    if len(cross_df) > 0:
        c_cols = ["場所R", "信頼度ランク", "馬番", "馬名", "スコア順位", "V24スコア", "特注バッジ", "坂路調教(6分類)", "F指数", "ARMS指数", "TUA指数", "Fup2指数", "単勝人気順位"]
        c_cols = [c for c in c_cols if c in cross_df.columns]
        st.dataframe(cross_df[c_cols], use_container_width=True, hide_index=True)
        csv_bytes = cross_df[c_cols].to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig")
        st.download_button("📥 クロス特注馬リストをCSVダウンロード", data=csv_bytes, file_name=f"v24_cross_special_{sel_date}.csv", mime="text/csv")
    else:
        st.info("選択日のクロス特注バッジ該当馬はありません。")
