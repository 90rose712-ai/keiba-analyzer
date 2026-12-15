import io
import math
import re
import unicodedata
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="競馬全指数・標準偏差・クロス特注アナライザー V2.4",
    page_icon="🏇",
    layout="wide",
    initial_sidebar_state="expanded",
)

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
    坂路調教専用：終い2F・1Fの加速/減速6分類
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


def read_uploaded_csv(file_bytes: bytes) -> pd.DataFrame:
    for enc in ("utf-8-sig", "cp932", "shift_jis", "utf-8"):
        try:
            df = pd.read_csv(io.BytesIO(file_bytes), encoding=enc, dtype=str)
            df.columns = [norm_text(c) for c in df.columns]
            return df
        except Exception:
            continue
    raise ValueError("CSVの文字コードを自動判定できませんでした（UTF-8またはCP932で保存してください）。")


# ==============================================================================
# 2. V2.4 コア計算エンジン（標準偏差・信頼度S〜D・排他差分クロス加点・勝負レース判定）
# ==============================================================================
MARK_SPECS = {"N": 55, "C": 40, "F": 40, "Y": 35, "D": 35, "M": 30, "Z": 15}

RELIABILITY_META = {
    "S級": ("#d9381e", "#fff0ed", "超信頼・軸鉄板戦（1着固定・少点数推奨）"),
    "A級": ("#d97706", "#fffbeb", "高信頼・能力差明確（本線勝負・ARMS1位単勝も有効）"),
    "B級": ("#2563eb", "#eff6ff", "標準戦（クロス特注バッジ・調教で選別）"),
    "C級": ("#6b7280", "#f3f4f6", "混戦・見送り検討（ARMS単勝不向き・手広め/ケン）"),
    "D級": ("#7c3aed", "#f5f3ff", "低信頼・波乱警戒（新馬/少頭数混戦多め）"),
}


def compute_v24_analysis(df_raw: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
    df_all = df_raw.copy()
    text_cols = [
        "日付", "場所R", "レースクラス", "距離", "馬名", "騎手", "調教師",
        "芝ダート変わり", "前走脚質", "間隔", "前走着順", "前走騎手・今走騎手",
        "結果着順", "印(C,N,Z,M)", "種牡馬", "ブリンカー(B)",
    ]
    for c in text_cols:
        if c in df_all.columns:
            df_all[c] = df_all[c].apply(norm_text)
        else:
            df_all[c] = ""

    df_all["race_id"] = df_all["日付"] + "_" + df_all["場所R"]

    num_cols = [
        "馬番", "単勝人気順位", "距離差", "前馬体重", "前走相手次走馬券内",
        "F指数", "F指数順位", "S指数", "S指数順位",
        "ARMS指数", "ARMS指数順位", "TUA指数", "TUA指数順位",
        "Fup2指数", "Fup2指数順位", "坂路調指数", "坂路調順位",
        "コース連指数", "コース連順位", "血統連指数", "血統連順位",
        "バランス指数", "バランス順位", "時計血指数", "時計血順位",
    ]
    for c in num_cols:
        if c in df_all.columns:
            df_all[c] = pd.to_numeric(df_all[c].apply(norm_text), errors="coerce")
        else:
            df_all[c] = np.nan

    # --- 1) レース統計量（出走予定全馬から算出：取消除外前・順位繰上げ禁止） ---
    race_rows = []
    race_stat_map: Dict[str, dict] = {}
    for rid, grp in df_all.groupby("race_id", sort=False):
        fv = grp["F指数"].dropna().values
        av = grp["ARMS指数"].dropna().values
        tv = grp["TUA指数"].dropna().values
        fs = np.sort(fv)[::-1]

        f_sd = float(np.std(fs, ddof=0)) if len(fs) > 0 else np.nan
        f_diff12 = float(fs[0] - fs[1]) if len(fs) >= 2 else np.nan
        a_sd = float(np.std(av, ddof=0)) if len(av) > 0 else np.nan
        t_sd = float(np.std(tv, ddof=0)) if len(tv) > 0 else np.nan
        f_mean = float(np.mean(fs)) if len(fs) > 0 else np.nan
        k20 = max(1, math.ceil(len(fs) * 0.20)) if len(fs) > 0 else 1
        f_top20_th = float(fs[k20 - 1]) if len(fs) > 0 else np.inf

        f1_set = set(grp[grp["F指数順位"] == 1]["馬番"].dropna())
        a1_set = set(grp[grp["ARMS指数順位"] == 1]["馬番"].dropna())
        fup1_set = set(grp[grp["Fup2指数順位"] == 1]["馬番"].dropna())
        fa_agree = len(f1_set & a1_set) > 0
        ffup_agree = len(f1_set & fup1_set) > 0

        # V2.4 レース信頼度ランク判定
        if (fa_agree or ffup_agree) and pd.notna(a_sd) and a_sd >= 24.75:
            rel_rank = "S級"
        elif pd.notna(a_sd) and a_sd >= 24.75 and ((pd.notna(f_diff12) and f_diff12 >= 3.0) or (pd.notna(t_sd) and t_sd >= 49.25)):
            rel_rank = "A級"
        elif pd.notna(a_sd) and a_sd < 17.62 and pd.notna(f_sd) and f_sd < 14.69 and (not fa_agree):
            rel_rank = "D級"
        elif pd.notna(a_sd) and a_sd < 21.56 and pd.notna(f_diff12) and f_diff12 <= 2.0:
            rel_rank = "C級"
        else:
            rel_rank = "B級"

        asym_arms = pd.notna(f_sd) and pd.notna(a_sd) and (f_sd < 14.69) and (a_sd >= 24.75)

        info = {
            "race_id": rid,
            "日付": grp["日付"].iloc[0],
            "場所R": grp["場所R"].iloc[0],
            "レースクラス": grp["レースクラス"].iloc[0],
            "距離": grp["距離"].iloc[0],
            "予定頭数": len(grp),
            "F_sd": round(f_sd, 2) if pd.notna(f_sd) else np.nan,
            "F_diff12": round(f_diff12, 1) if pd.notna(f_diff12) else np.nan,
            "ARMS_sd": round(a_sd, 2) if pd.notna(a_sd) else np.nan,
            "TUA_sd": round(t_sd, 2) if pd.notna(t_sd) else np.nan,
            "F_mean": round(f_mean, 2) if pd.notna(f_mean) else np.nan,
            "F_top20_th": f_top20_th,
            "F1_ARMS1一致": fa_agree,
            "F1_Fup1一致": ffup_agree,
            "非対称ARMS戦": asym_arms,
            "信頼度ランク": rel_rank,
        }
        race_rows.append(info)
        race_stat_map[rid] = info

    race_df = pd.DataFrame(race_rows)

    # --- 2) 出走馬データ前処理（取消馬 '消'/'除' を除外、発走前指数順位は維持） ---
    df = df_all[~df_all["結果着順"].isin(["消", "除"])].copy().reset_index(drop=True)
    df["前走着順_num"] = df["前走着順"].apply(parse_first_int)
    df["騎手区分"] = df["前走騎手・今走騎手"].apply(parse_jockey_status)
    cls_res = df["レースクラス"].apply(classify_class)
    df["クラス区分"] = [x[0] for x in cls_res]
    df["クラスLv"] = [x[1] for x in cls_res]
    df["トラック"] = [detect_track(d, ch) for d, ch in zip(df["距離"], df["芝ダート変わり"])]
    df["距離帯"] = df["距離"].apply(detect_dist_band)
    df["開催場"] = df["場所R"].apply(lambda s: re.sub(r"\d+", "", s))

    df["予定頭数"] = [race_stat_map[r]["予定頭数"] for r in df["race_id"]]
    df["F_sd"] = [race_stat_map[r]["F_sd"] for r in df["race_id"]]
    df["ARMS_sd"] = [race_stat_map[r]["ARMS_sd"] for r in df["race_id"]]
    df["信頼度ランク"] = [race_stat_map[r]["信頼度ランク"] for r in df["race_id"]]
    df["非対称ARMS戦"] = [race_stat_map[r]["非対称ARMS戦"] for r in df["race_id"]]
    df["F要件C"] = [pd.notna(f) and f >= race_stat_map[r]["F_top20_th"] for f, r in zip(df["F指数"], df["race_id"])]
    df["F要件数"] = (df["F指数"] >= 66).astype(int) + (df["F指数順位"] <= 3).astype(int) + df["F要件C"].astype(int)
    df["F3要件"] = df["F要件数"].map({3: "S", 2: "A", 1: "B", 0: "-"})
    df["推定枠"] = [estimate_waku(u, n) for u, n in zip(df["馬番"], df["予定頭数"])]

    same_jockey_cnt = df.groupby(["日付", "騎手", "馬番"])["場所R"].transform("count")
    df["同馬番騎手"] = (same_jockey_cnt >= 2) & (df["騎手"] != "")
    df["印リスト"] = df["印(C,N,Z,M)"].apply(extract_marks)

    # --- 3) V2.4 排他・差分ブースト加点エンジン ---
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
# 3. Streamlit UI（メイン画面トップに拡張子制限なしのアップローダーを配置）
# ==============================================================================
st.title("🏇 競馬全指数・標準偏差・クロス特注アナライザー V2.4")
st.caption("V2.3既存ロジック＋ノートブック間クロス特注（排他差分ブースト）＋単回100%超え『🔥勝負レース』厳選版")

# メイン画面の最上部にファイル選択エリアを配置（大文字 .CSV やスマホ環境でも確実に選択可能）
with st.expander("📂 CSVファイルの読み込み（ここをクリック / ドラッグ＆ドロップ）", expanded=True):
    up_col1, up_col2 = st.columns(2)
    with up_col1:
        main_files = st.file_uploader(
            "① 全指数統合CSV（複数選択可・.csv/.CSV両対応）",
            type=None,
            accept_multiple_files=True,
            key="main_csv_uploader",
        )
    with up_col2:
        sakaro_file = st.file_uploader(
            "② 任意：坂路調教CSV（A1〜A3 / B1〜B3判定）",
            type=None,
            accept_multiple_files=False,
            key="sakaro_csv_uploader",
        )

with st.sidebar:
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

if not main_files:
    st.info("上の **「① 全指数統合CSV」** からCSVファイル（例：`1213 当日全指数統合.csv` など）を選択してください。")
    st.markdown(
        """
        ### V2.4（勝負レース厳選モード搭載版）の主な特徴
        * **🔥 単回100%超え『勝負レース』ワンクリック抽出**
          1. **3大特注軸**（`💣ダ食×TUA3` / `🏆継続Fup×F-A+` / `👑F72×ダ8枠`）：実証 単回 **114.9%**
          2. **🔄非対称ARMS1軸**（`F低SD<14.69 × ARMS高SD>=24.75` のARMS1位）：実証 単回 **111.8%**
          3. **S・A級 × クロス特注軸**：実証 単回 **103.9%** / 複回 **92.1%**
        * **既存V2.3とけんかしない排他・差分ブースト設計**：全4,566Rで勝率・連対率・3着内率・単回・複回すべて改善。
        """
    )
    st.stop()

# 複数CSVにも対応して結合読み込み
dfs_loaded = []
for f_obj in main_files:
    try:
        dfs_loaded.append(read_uploaded_csv(f_obj.getvalue()))
    except Exception as e:
        st.error(f"ファイル `{f_obj.name}` の読み込みに失敗しました: {e}")

if not dfs_loaded:
    st.stop()

raw_df = pd.concat(dfs_loaded, ignore_index=True)
race_df, horse_df = compute_v24_analysis(raw_df)

# 任意の坂路CSVマージ
if sakaro_file is not None:
    try:
        sk_df = read_uploaded_csv(sakaro_file.getvalue())
        name_col = next((c for c in sk_df.columns if "馬名" in c), None)
        f2_col = next((c for c in sk_df.columns if ("2F" in c or "Lap2" in c) and "1" not in c), None)
        f1_col = next((c for c in sk_df.columns if ("1F" in c or "Lap1" in c) and "2" not in c), None)
        if name_col and f2_col and f1_col:
            sk_df["馬名_key"] = sk_df[name_col].apply(norm_text)
            sk_df["坂路6分類"] = [
                classify_sakaro_lap(pd.to_numeric(a, errors="coerce"), pd.to_numeric(b, errors="coerce"))
                for a, b in zip(sk_df[f2_col], sk_df[f1_col])
            ]
            sk_map = sk_df.drop_duplicates("馬名_key").set_index("馬名_key")["坂路6分類"].to_dict()
            horse_df["坂路6分類"] = horse_df["馬名"].map(sk_map).fillna("-")
    except Exception as e:
        st.warning(f"坂路CSVの読み込みをスキップしました: {e}")

dates = sorted(race_df["日付"].unique(), reverse=True)
sel_date = st.sidebar.selectbox("開催日を選択", dates, index=0)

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
        st.markdown(
            f"""
            <div style="padding:12px 16px; border-left:6px solid {fg}; background:{bg}; border-radius:6px; margin-bottom:12px;">
                <b style="color:{fg}; font-size:1.1rem;">【{r_info['信頼度ランク']}】 {r_info['場所R']} {r_info['レースクラス']} ({r_info['距離']} / {int(r_info['予定頭数'])}頭)</b><br/>
                <span>{desc}</span>{shobu_banner}<br/>
                <small>F_SD: <b>{r_info['F_sd']}</b> (1-2位差: {r_info['F_diff12']}) ｜ ARMS_SD: <b>{r_info['ARMS_sd']}</b> ｜ TUA_SD: <b>{r_info['TUA_sd']}</b></small>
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
            "F3要件", "F指数", "F指数順位", "S指数順位", "ARMS指数", "ARMS指数順位",
            "TUA指数", "TUA指数順位", "Fup2指数", "騎手", "騎手区分", "単勝人気順位",
        ]
        if "坂路6分類" in sub_h.columns:
            disp_cols.insert(6, "坂路6分類")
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
        c_cols = ["場所R", "信頼度ランク", "馬番", "馬名", "スコア順位", "V24スコア", "特注バッジ", "F指数", "ARMS指数", "TUA指数", "Fup2指数", "単勝人気順位"]
        st.dataframe(cross_df[c_cols], use_container_width=True, hide_index=True)
        csv_bytes = cross_df[c_cols].to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig")
        st.download_button("📥 クロス特注馬リストをCSVダウンロード", data=csv_bytes, file_name=f"v24_cross_special_{sel_date}.csv", mime="text/csv")
    else:
        st.info("選択日のクロス特注バッジ該当馬はありません。")
