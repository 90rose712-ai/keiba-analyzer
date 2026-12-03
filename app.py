import io
import math
import re
import unicodedata
from pathlib import Path
import numpy as np
import pandas as pd
import streamlit as st

# =========================================================
# 1. ページ設定 & スマホ最適化CSS（ダークモード対応）
# =========================================================
st.set_page_config(
    page_title="競馬予想スキル12.4｜46列完全統合アナライザー",
    page_icon="🏇",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    /* スマホでのセレクトボックスタップ時キーボード立ち上がり防止 */
    div[data-baseweb="select"] input {
        caret-color: transparent !important;
        pointer-events: none !important;
    }
    /* バッジ縦潰れ防止・横並び視認性確保 */
    .badge {
        display: inline-block;
        width: auto;
        height: auto;
        padding: 2px 8px;
        margin: 2px 4px 2px 0;
        border-radius: 6px;
        font-size: 0.78rem;
        font-weight: 700;
        line-height: 1.4;
        white-space: nowrap;
    }
    .badge-golden {
        background: linear-gradient(135deg, #ff4b1f, #ff9068);
        color: #ffffff;
    }
    .badge-value {
        background: linear-gradient(135deg, #11998e, #38ef7d);
        color: #0b2e13;
    }
    .badge-fup {
        background: linear-gradient(135deg, #6a11cb, #2575fc);
        color: #ffffff;
    }
    .badge-warn {
        background: #fff3cd;
        color: #856404;
        border: 1px solid #ffeeba;
    }
    .badge-trainer {
        background: #e8eaf6;
        color: #1a237e;
        border: 1px solid #c5cae9;
    }
    .badge-same {
        background: #fce4ec;
        color: #880e4f;
        border: 1px solid #f8bbd0;
    }
    .badge-muted {
        background: #eceff1;
        color: #546e7a;
    }
    .horse-card {
        border: 1px solid #dfe6e9;
        border-radius: 10px;
        padding: 12px 14px;
        margin-bottom: 10px;
        background-color: #ffffff;
        color: #1a1a1a !important;
    }
    .horse-card-top {
        border-left: 6px solid #ff4b1f;
        background-color: #fffaf8;
    }
    .horse-card-hole {
        border-left: 6px solid #11998e;
        background-color: #f6fffb;
    }
    .horse-card-low {
        border-left: 6px solid #b0bec5;
        background-color: #f5f5f5;
        opacity: 0.88;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# =========================================================
# 2. 定数定義（特選30厩舎）
# =========================================================
SPECIAL_TRAINERS = {
    "矢作芳人": "坂路A2(53秒台以下/キャリア7戦〜)",
    "杉山晴紀": "坂路A3(11秒台加速)・西村淳",
    "友道康夫": "坂路A1(地味追)・土日坂路A1",
    "森秀行": "坂路A3/A2/B3・53秒台以下先行",
    "堀宣行": "美W4F50-53秒台・土日坂路+当週W",
    "上村洋行": "栗W終11秒台・土日坂路60未満+W",
    "木村哲也": "土日坂路55秒台以下+W・ルメール",
    "中内田充": "芝新馬W5F67以下・土日坂路55以下+川田",
    "中内田充正": "芝新馬W5F67以下・土日坂路55以下+川田",
    "吉岡辰弥": "坂路A2・土日坂路52.4以下",
    "野中賢二": "ダート坂路A1/A2",
    "池添学": "栗東坂路A3/A2・土日坂路60未満",
    "高野友和": "土日58以下→坂路55以上+A1",
    "辻野泰之": "芝×坂路加速(A1/A2)",
    "竹内正洋": "美W5F67秒台以下",
    "斉藤崇史": "ダ坂路A1・栗W5F67以下+水〜金坂路",
    "吉村圭司": "栗東坂路A2",
    "寺島良": "ダート・栗W5F65.9以下・土日坂路A1/B2",
    "安田翔伍": "栗W4F52秒台以下",
    "藤原英昭": "坂路A3/B3・W併先着/単走・前日坂路無",
    "大竹正博": "芝・土日坂路57以下+当週W",
    "清水久詞": "障害W5F66-67秒台",
    "斎藤誠": "坂路53以下・土日56-59→坂路継続",
    "中竹和也": "土日坂路有+坂路51以下orW65以下",
    "武英智": "栗W4F50-51.9・土日坂路未使用",
    "大和田成": "芝・美W5F67以下・原オーナー",
    "松永幹夫": "坂路A2/A1・W5F70未満",
    "須貝尚介": "2〜3歳W1F11秒台(ヒモ向き)",
    "音無秀孝": "坂路A3・土日60以上→当週51以下",
    "国枝栄": "美W主軸・土日坂路59以下",
    "福永祐一": "栗東坂路A2・加速ラップ",
}

# =========================================================
# 3. ユーティリティ関数（正規化・パース・GitHub CSV探索）
# =========================================================
def norm_text(val) -> str:
    if pd.isna(val):
        return ""
    return unicodedata.normalize("NFKC", str(val)).strip()


def parse_first_int(val):
    s = norm_text(val)
    m = re.search(r"-?\d+", s)
    return int(m.group()) if m else np.nan


def parse_jockey_status(pair_str: str) -> str:
    s = norm_text(pair_str)
    if "→" in s:
        prev_j, curr_j = [x.strip() for x in s.split("→", 1)]
        if prev_j and curr_j:
            return "継続" if prev_j == curr_j else "テン乗り"
    return "初/不明"


def classify_class(cls_str: str):
    s = norm_text(cls_str)
    if "障害" in s or s.startswith("障"):
        return ("障害", -3)
    if "G1" in s or "GI" in s:
        return ("G1", 7)
    if "G2" in s or "GII" in s:
        return ("G2", 6)
    if "G3" in s or "GIII" in s:
        return ("G3", 5)
    if "OP" in s or "オープン" in s or "(L)" in s or "・L" in s:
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


def estimate_waku(umaban, headcount) -> int:
    if pd.isna(umaban) or pd.isna(headcount) or headcount <= 0:
        return 0
    u, n = int(umaban), int(headcount)
    if n <= 8:
        return u
    if n <= 16:
        two_start = 9 - (n - 8)
        if u < two_start:
            return u
        return two_start + (u - two_start) // 2
    if n == 17:
        return (u + 1) // 2 if u <= 14 else 8
    if n >= 18:
        if u <= 12:
            return (u + 1) // 2
        return 7 if u <= 15 else 8
    return 0


def load_csv_auto(file_bytes: bytes) -> pd.DataFrame:
    for enc in ("utf-8-sig", "utf-8", "cp932", "shift_jis"):
        try:
            df = pd.read_csv(io.BytesIO(file_bytes), encoding=enc)
            df.columns = [norm_text(c) for c in df.columns]
            return df
        except Exception:
            continue
    raise ValueError("CSVの文字コードを自動判別できませんでした（UTF-8 / CP932対応）。")


def find_repo_csv_files():
    """リポジトリ直下の統合CSVファイルを更新日時順（新しい順）で取得"""
    base_dir = Path(__file__).resolve().parent
    all_csvs = [p for p in base_dir.glob("*.csv") if p.is_file()]
    # 「統合」を含むファイルを優先し、更新日時の新しい順に並べる
    merged_csvs = [p for p in all_csvs if "統合" in p.name]
    target_list = merged_csvs if merged_csvs else all_csvs
    target_list.sort(key=lambda p: (p.stat().st_mtime, p.name), reverse=True)
    return target_list


def extract_race_sort_key(basho_r: str):
    s = norm_text(basho_r)
    m = re.match(r"([^\d]+)(\d+)", s)
    if m:
        return (m.group(1), int(m.group(2)))
    return (s, 99)


def fmt_rank(val) -> str:
    return str(int(val)) if pd.notna(val) else "-"


# =========================================================
# 4. 全46列データ解析 & スコアリングエンジン
# =========================================================
@st.cache_data(show_spinner=False)
def analyze_dataframe(raw_df: pd.DataFrame) -> pd.DataFrame:
    df = raw_df.copy()

    # 列名はすべてNFKC正規化済み（半角括弧）で統一
    expected_cols = [
        "日付", "場所R", "レースクラス", "距離", "馬番", "ブリンカー(B)",
        "馬名", "調教師", "騎手", "単勝人気順位", "印(C,N,Z,M)",
        "前走相手次走馬券内", "前走相手次走掲示板",
        "F指数", "F指数順位", "S指数", "S指数順位",
        "ARMS指数", "ARMS指数順位", "TUA指数", "TUA指数順位",
        "Fup2指数", "Fup2指数順位", "坂路調指数", "坂路調順位",
        "坂路血指数", "坂路血順位", "時計血指数", "時計血順位",
        "コース連指数", "コース連順位", "血統連指数", "血統連順位",
        "バランス指数", "バランス順位",
        "種牡馬", "芝ダート変わり", "前走脚質", "間隔", "距離差",
        "前馬体重", "前走着順", "前走騎手・今走騎手",
        "結果着順", "単勝配当", "複勝配当",
    ]
    for c in expected_cols:
        if c not in df.columns:
            df[c] = np.nan

    # 文字列正規化
    str_cols = [
        "場所R", "レースクラス", "距離", "ブリンカー(B)", "馬名", "調教師",
        "騎手", "種牡馬", "芝ダート変わり", "前走脚質", "前走着順", "間隔",
        "前走騎手・今走騎手",
    ]
    for col in str_cols:
        df[col] = df[col].apply(norm_text)

    df["印_norm"] = df["印(C,N,Z,M)"].apply(lambda x: norm_text(x).upper())

    # 数値変換
    num_cols = [
        "馬番", "単勝人気順位", "前走相手次走馬券内", "前走相手次走掲示板", "距離差",
        "F指数", "F指数順位", "S指数", "S指数順位",
        "ARMS指数", "ARMS指数順位", "TUA指数", "TUA指数順位",
        "Fup2指数", "Fup2指数順位", "坂路調指数", "坂路調順位",
        "坂路血指数", "坂路血順位", "時計血指数", "時計血順位",
        "コース連指数", "コース連順位", "血統連指数", "血統連順位",
        "バランス指数", "バランス順位",
    ]
    for c in num_cols:
        df[c] = pd.to_numeric(df[c], errors="coerce")

    df["前走着順_num"] = df["前走着順"].apply(parse_first_int)
    df["間隔_num"] = df["間隔"].apply(parse_first_int)
    df["前馬体重_num"] = df["前馬体重"].apply(parse_first_int)
    df["騎手区分"] = df["前走騎手・今走騎手"].apply(parse_jockey_status)

    cls_parsed = df["レースクラス"].apply(classify_class)
    df["クラス区分"] = [x[0] for x in cls_parsed]
    df["クラスLv"] = [x[1] for x in cls_parsed]
    df["トラック"] = [detect_track(d, ch) for d, ch in zip(df["距離"], df["芝ダート変わり"])]
    df["開催場"] = df["場所R"].apply(lambda s: re.sub(r"\d+", "", s))

    # 頭数・推定枠番
    df["頭数"] = df.groupby(["日付", "場所R"])["馬番"].transform("count")
    df["推定枠"] = [estimate_waku(u, n) for u, n in zip(df["馬番"], df["頭数"])]

    # 同馬番騎手（同日・同騎手・同馬番で2鞍以上騎乗）
    same_jockey_cnt = df.groupby(["日付", "騎手", "馬番"])["場所R"].transform("count")
    df["同馬番騎手"] = (same_jockey_cnt >= 2) & (df["騎手"] != "")

    # レース単位のF平均・S平均・F断層・F3要件
    race_f_mean = df.groupby(["日付", "場所R"])["F指数"].transform("mean")
    race_s_mean = df.groupby(["日付", "場所R"])["S指数"].transform("mean")
    df["F平均差"] = (df["F指数"] - race_f_mean).round(2)
    df["レースF平均"] = race_f_mean.round(1)
    df["レースS平均"] = race_s_mean.round(1)

    def calc_f_gap(series):
        vals = series.dropna().sort_values(ascending=False).values
        return round(float(vals[0] - vals[1]), 2) if len(vals) >= 2 else np.nan

    f_gap_map = df.groupby(["日付", "場所R"])["F指数"].apply(calc_f_gap).to_dict()
    df["F断層"] = [f_gap_map.get((d, r), np.nan) for d, r in zip(df["日付"], df["場所R"])]

    df["F要件C"] = False
    for (_, _), idx in df.groupby(["日付", "場所R"]).groups.items():
        sub = df.loc[idx, "F平均差"].dropna().sort_values(ascending=False)
        if len(sub) > 0:
            top_k = max(1, math.ceil(len(sub) * 0.20))
            df.loc[sub.head(top_k).index, "F要件C"] = True

    df["F要件数"] = (
        (df["F指数"] >= 66).astype(int)
        + (df["F指数順位"] <= 3).astype(int)
        + df["F要件C"].astype(int)
    )
    df["F3要件評価"] = df["F要件数"].map({3: "S", 2: "A", 1: "B", 0: "-"})

    # 各種狙い目フラグ
    df["flg_F72"] = df["F指数"] >= 72
    df["flg_F70_S3"] = (df["F指数"] >= 70) & (df["S指数順位"] <= 3)
    df["flg_F70_or_S60"] = (df["F指数"] >= 70) | (df["S指数"] >= 60)
    df["flg_F1_S3_C3"] = (df["F指数順位"] == 1) & (df["S指数順位"] <= 3) & (df["コース連順位"] <= 3)
    df["flg_F1_Course"] = (df["F指数順位"] == 1) & (df["コース連順位"] <= 3)
    df["flg_F1_Course1"] = (df["F指数順位"] == 1) & (df["コース連順位"] == 1)
    df["flg_F1_Blood"] = (df["F指数順位"] == 1) & (df["血統連順位"] <= 3)
    df["flg_F70_Blood"] = (df["F指数"] >= 70) & (df["血統連順位"] <= 3)
    df["flg_Dirt_TUA1_F3"] = (df["トラック"] == "ダ") & (df["TUA指数順位"] == 1) & (df["F指数順位"] <= 3)
    df["flg_Dirt_F1_TUA3"] = (df["トラック"] == "ダ") & (df["F指数順位"] == 1) & (df["TUA指数順位"] <= 3)
    df["flg_Course1_S3"] = (df["コース連順位"] == 1) & (df["S指数順位"] <= 3)
    df["flg_Shiba_S3_Fup3"] = (df["トラック"] == "芝") & (df["S指数順位"] <= 3) & (df["Fup2指数順位"] <= 3)
    df["flg_3Idx_FCB"] = (df["F指数順位"] <= 3) & (df["コース連順位"] <= 3) & (df["血統連順位"] <= 3)
    df["flg_3Idx_FSC"] = (df["F指数順位"] <= 3) & (df["坂路調順位"] <= 3) & (df["コース連順位"] <= 3)

    # ノートブック系
    df["flg_Dirt_GoldLead"] = (df["トラック"] == "ダ") & (df["S指数順位"] == 1) & (df["推定枠"] >= 6) & (df["前馬体重_num"] >= 480)
    df["flg_ARM1_Fup67"] = (df["ARMS指数順位"] == 1) & (df["Fup2指数"].isin([6, 7]))
    df["flg_TUA190_Dirt"] = (df["トラック"] == "ダ") & (df["TUA指数"] >= 190) & (df["TUA指数順位"] <= 3) & (df["S指数順位"] <= 8)
    df["flg_Mark_CNZM"] = df["印_norm"].apply(lambda s: any(ch in s for ch in ("C", "N", "Z", "M")))

    # FINISH-UP2 騎手狙い目ロジック
    df["flg_FUP2_Keizoku"] = (
        (df["騎手区分"] == "継続")
        & (df["Fup2指数"].isin([6, 7]))
        & (df["クラスLv"] >= 3)
        & (df["前走着順_num"].between(2, 5))
    )
    df["flg_FUP2_Keizoku_Pop1"] = df["flg_FUP2_Keizoku"] & (df["単勝人気順位"] == 1)

    df["flg_FUP2_Ten"] = (
        (df["騎手区分"] == "テン乗り")
        & (df["Fup2指数"].isin([6, 7]))
        & (df["クラスLv"].between(0, 3))
        & (df["前走着順_num"] != 1)
        & (~df["開催場"].isin(["福", "新", "小"]))
    )

    df["flg_Graded_F66_Ten"] = (df["クラスLv"] >= 5) & (df["F指数"] >= 66) & (df["騎手区分"] == "テン乗り")
    df["flg_TrackChange"] = df["芝ダート変わり"].isin(["芝→ダ", "ダ→芝"])

    # 特選30厩舎
    df["特選厩舎メモ"] = df["調教師"].map(lambda t: SPECIAL_TRAINERS.get(t, ""))
    df["flg_SpecialTrainer"] = df["特選厩舎メモ"] != ""

    # 動的スコア & 根拠タグ（辞書ベースで安全処理）
    scores, tags_list, tiers = [], [], []
    for row in df.to_dict("records"):
        sc = 0
        tags = []

        if row["flg_F72"]:
            sc += 65
            tags.append(("🔥F72超鉄板", "golden"))
        elif row["F3要件評価"] == "S":
            sc += 35
            tags.append(("⭐F3要件S", "golden"))
        elif row["F3要件評価"] == "A":
            sc += 18
            tags.append(("F3要件A", "value"))

        if row["flg_F70_S3"]:
            sc += 45
            tags.append(("⚡F70×S上位", "golden"))
        elif pd.notna(row["S指数"]) and row["S指数"] >= 60:
            sc += 30
            tags.append(("⚡S60超", "value"))

        if row["flg_F1_S3_C3"]:
            sc += 75
            tags.append(("👑F1×S3×コ3", "golden"))
        elif row["flg_F1_Course"]:
            sc += 50
            tags.append(("🎯F1×コース連", "golden"))
            if row["flg_F1_Course1"]:
                sc += 25
                tags.append(("💎F1×コース1", "golden"))

        if row["flg_F70_Blood"]:
            sc += 45
            tags.append(("🎯F70×血統連", "golden"))
        elif row["flg_F1_Blood"]:
            sc += 35
            tags.append(("🎯F1×血統連", "value"))

        if row["flg_Dirt_TUA1_F3"]:
            sc += 65
            tags.append(("🚀ダTUA1×F3", "golden"))
        elif row["flg_Dirt_F1_TUA3"]:
            sc += 45
            tags.append(("🚀ダF1×TUA3", "golden"))

        if row["flg_Course1_S3"]:
            sc += 45
            tags.append(("💣コース1×S3", "value"))

        if row["flg_3Idx_FCB"]:
            sc += 40
            tags.append(("🎯F×コ×血3位内", "value"))
        if row["flg_3Idx_FSC"]:
            sc += 40
            tags.append(("🎯F×坂調×コ3位内", "value"))
        if row["flg_Shiba_S3_Fup3"]:
            sc += 30
            tags.append(("🌿芝S3×Fup3", "value"))

        if row["flg_FUP2_Keizoku_Pop1"]:
            sc += 70
            tags.append(("🟣FUP2継続×1人気", "fup"))
        elif row["flg_FUP2_Keizoku"]:
            sc += 55
            tags.append(("🟣FUP2継続・上級", "fup"))

        if row["flg_FUP2_Ten"]:
            sc += 55
            tags.append(("🟣FUP2テン乗り", "fup"))
        if row["flg_Graded_F66_Ten"]:
            sc += 25
            tags.append(("重賞F66×テン乗り", "fup"))

        if row["flg_Dirt_GoldLead"]:
            sc += 45
            tags.append(("🏆ダ黄金先行", "golden"))
        if row["flg_ARM1_Fup67"]:
            sc += 50
            tags.append(("✨ARM1×Fup6-7", "golden"))
        if row["flg_TUA190_Dirt"]:
            sc += 30
            tags.append(("ダTUA190超", "value"))

        if row["flg_Mark_CNZM"]:
            sc += 20
            tags.append((f"印:{row['印_norm']}", "warn"))
        if row["同馬番騎手"]:
            sc += 10
            tags.append(("同馬番騎手", "same"))
        if row["flg_SpecialTrainer"]:
            sc += 8
            tags.append(("特選厩舎", "trainer"))
        if row["flg_TrackChange"] and sc >= 25:
            tags.append((f"替:{row['芝ダート変わり']}", "warn"))

        if row["F指数順位"] == 1:
            sc += 15
        elif row["F指数順位"] in (2, 3):
            sc += 8
        if row["S指数順位"] == 1:
            sc += 8
        if row["ARMS指数順位"] == 1:
            sc += 8
        if row["TUA指数順位"] == 1:
            sc += 8

        if sc >= 75:
            tier = "🔥 S狙い目（軸候補）"
        elif sc >= 45:
            tier = "🎯 A狙い目（本線・特注）"
        elif sc >= 20:
            tier = "⚪ B抑え（相手）"
        else:
            tier = "💤 見送り・低優先"

        scores.append(sc)
        tags_list.append(tags)
        tiers.append(tier)

    df["動的スコア"] = scores
    df["根拠タグ"] = tags_list
    df["狙い目区分"] = tiers
    return df


def judge_race_rating(rdf: pd.DataFrame):
    has_f72 = bool(rdf["flg_F72"].any())
    f_gap = rdf["F断層"].iloc[0] if len(rdf) else np.nan
    has_f66_strong = bool(
        (
            (rdf["F指数"] >= 66)
            & (
                (rdf["前走相手次走馬券内"] >= 3)
                | (rdf["前走相手次走掲示板"] >= 5)
                | rdf["flg_F1_Course"]
                | rdf["flg_Dirt_TUA1_F3"]
                | rdf["flg_FUP2_Keizoku"]
                | rdf["flg_FUP2_Ten"]
            )
        ).any()
    )
    max_score = int(rdf["動的スコア"].max()) if len(rdf) else 0

    if has_f72 or has_f66_strong or (pd.notna(f_gap) and f_gap >= 5.2):
        rating = "S級（勝負レース）"
    elif max_score >= 60:
        rating = "A級（狙い目あり）"
    elif pd.notna(f_gap) and f_gap <= 1.0 and max_score < 45:
        rating = "C級（大混戦・見送り推奨）"
    else:
        rating = "B級（標準・抑え）"

    mode = "モードA（F≧65 絶対主役）" if (rdf["F指数"] >= 65).any() else "モードB（F<65 期待値軸＋F1〜3補完）"

    if pd.notna(f_gap) and f_gap >= 5.2:
        gap_txt = f"👑 能力断層あり（F差 {f_gap:.1f}pt ➔ 頭固定推奨）"
    elif pd.notna(f_gap) and f_gap <= 1.0:
        gap_txt = f"⚠️ 大混戦（F差 {f_gap:.1f}pt ➔ 見送り/手広め）"
    elif pd.notna(f_gap):
        gap_txt = f"標準差（F差 {f_gap:.1f}pt）"
    else:
        gap_txt = "F差算出不可"

    f_avg = rdf["レースF平均"].iloc[0] if len(rdf) else np.nan
    s_avg = rdf["レースS平均"].iloc[0] if len(rdf) else np.nan
    if pd.notna(f_avg) and pd.notna(s_avg):
        if s_avg < 35 and f_avg >= 45:
            bal_txt = f"S低水準（S平{s_avg}/F平{f_avg}）➔ F上位重視"
        elif f_avg < 45 and s_avg >= 40:
            bal_txt = f"F低水準（S平{s_avg}/F平{f_avg}）➔ S上位重視"
        elif f_avg >= 55 and s_avg >= 45:
            bal_txt = f"両指数高水準（S平{s_avg}/F平{f_avg}）➔ 両上位軸"
        else:
            bal_txt = f"標準バランス（S平{s_avg}/F平{f_avg}）"
    else:
        bal_txt = "-"

    return rating, mode, gap_txt, bal_txt


def render_badges_html(tags) -> str:
    if not tags:
        return '<span class="badge badge-muted">特記なし</span>'
    return "".join(f'<span class="badge badge-{kind}">{text}</span>' for text, kind in tags)


def style_rank_cell(val):
    if pd.isna(val):
        return ""
    try:
        v = int(val)
    except Exception:
        return ""
    if v == 1:
        return "background-color: #ffe082; color: #000000; font-weight: bold;"
    if v == 2:
        return "background-color: #bbdefb; color: #000000; font-weight: bold;"
    if v == 3:
        return "background-color: #c8e6c9; color: #000000; font-weight: bold;"
    return ""


# =========================================================
# 5. メインUI（GitHub自動読み込み ＋ 手動アップロード併用）
# =========================================================
st.title("🏇 競馬予想スキル12.4｜新46列アナライザー")
st.caption("指数順: F → S → ARM → TUA → Fup2 → 坂路調 → 坂路血 → 時計血 → コース連 → 血統連 → バランス")

repo_csvs = find_repo_csv_files()

with st.sidebar:
    st.header("📂 データ読み込み")
    selected_repo_path = None
    if repo_csvs:
        repo_names = [p.name for p in repo_csvs]
        picked_name = st.selectbox("GitHub内CSV（最新を自動選択）", repo_names, index=0)
        selected_repo_path = next(p for p in repo_csvs if p.name == picked_name)
    else:
        st.caption("リポジトリ内に統合CSVが見つかりません。")

    uploaded = st.file_uploader("手動アップロード（こちらを優先）", type=["csv"])

csv_bytes = None
active_source = ""
if uploaded is not None:
    csv_bytes = uploaded.getvalue()
    active_source = f"手動アップロード: {uploaded.name}"
elif selected_repo_path is not None:
    csv_bytes = selected_repo_path.read_bytes()
    active_source = f"GitHub自動読込: {selected_repo_path.name}"

if csv_bytes is None:
    st.info("GitHubに統合CSVを置くか、左側のサイドバーからCSVをアップロードしてください。")
    st.stop()

try:
    raw_df = load_csv_auto(csv_bytes)
    df = analyze_dataframe(raw_df)
    st.sidebar.success(f"読込中: {active_source}")
except Exception as e:
    st.error(f"CSVの読み込み・解析に失敗しました: {e}")
    st.stop()

# =========================================================
# 6. サイドバー：チェックBOXフィルタ（15項目）
# =========================================================
with st.sidebar:
    st.divider()
    st.header("🔍 狙い目クイックフィルタ")
    only_targets = st.checkbox("🔥 狙い目（S/A区分）のみ表示", value=False)

    f_filters = {
        "🔥 F指数 72以上（鉄板級）": "flg_F72",
        "🟣 FINISH-UP2 継続・上級（3勝〜G1/前走2-5着）": "flg_FUP2_Keizoku",
        "🟣 FINISH-UP2 テン乗り（未〜3勝/1着・福新小除）": "flg_FUP2_Ten",
        "🎯 F1位 × コース連1〜3位": "flg_F1_Course",
        "🎯 F1位 × 血統連1〜3位": "flg_F1_Blood",
        "🚀 ダート TUA1位 × F1〜3位": "flg_Dirt_TUA1_F3",
        "💣 コース連1位 × S1〜3位（中穴）": "flg_Course1_S3",
        "⚡ F≧70 または S≧60（極限馬）": "flg_F70_or_S60",
        "👑 F1 × S1〜3 × コース連1〜3": "flg_F1_S3_C3",
        "🏆 ダート黄金先行（S1×6〜8枠×480kg〜）": "flg_Dirt_GoldLead",
        "✨ ARMS1位 × Fup2(6〜7)": "flg_ARM1_Fup67",
        "🌿 芝 × S1〜3 × Fup2 1〜3": "flg_Shiba_S3_Fup3",
        "📌 印（C, N, Z, M）該当馬": "flg_Mark_CNZM",
        "🏇 同馬番騎手（同日2鞍以上）": "同馬番騎手",
        "🏠 特選30厩舎": "flg_SpecialTrainer",
    }

    selected_filter_cols = [col for label, col in f_filters.items() if st.checkbox(label, value=False)]
    filter_mode = st.radio("複数チェック時の条件", ["いずれかに該当（OR）", "すべてに該当（AND）"], horizontal=True)

filtered_all = df.copy()
if only_targets:
    filtered_all = filtered_all[filtered_all["動的スコア"] >= 45]

if selected_filter_cols:
    mask = filtered_all[selected_filter_cols].any(axis=1) if filter_mode.startswith("いずれか") else filtered_all[selected_filter_cols].all(axis=1)
    filtered_all = filtered_all[mask]

# =========================================================
# 7. タブ切り替え：レース別分析 / 全レース狙い目一覧 / ハイブリッド馬券パック
# =========================================================
tab_race, tab_all, tab_pack = st.tabs(["📊 レース別分析・出走馬カルテ", "🎯 全レース狙い目横断一覧", "🎫 ハイブリッド馬券パック"])

with tab_race:
    race_list = sorted(df["場所R"].dropna().unique().tolist(), key=extract_race_sort_key)
    selected_race = st.selectbox("対象レースを選択", race_list, index=0)

    rdf = df[df["場所R"] == selected_race].sort_values("馬番").copy()
    rating, mode, gap_txt, bal_txt = judge_race_rating(rdf)

    st.subheader(f"{selected_race}｜{rdf['レースクラス'].iloc[0]}｜{rdf['距離'].iloc[0]}（{rdf['日付'].iloc[0]}）")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("レース評価", rating)
    c2.metric("馬券モード", "モードA" if "モードA" in mode else "モードB")
    c3.metric("F指数断層", f"{rdf['F断層'].iloc[0]:.1f} pt" if pd.notna(rdf["F断層"].iloc[0]) else "-")
    c4.metric("狙い目頭数(S/A)", f"{int((rdf['動的スコア'] >= 45).sum())} 頭 / {len(rdf)} 頭")
    st.caption(f"📌 {mode} ｜ {gap_txt} ｜ {bal_txt}")

    sort_opt = st.radio("並び順", ["動的スコア順（狙い目上位）", "馬番順"], horizontal=True)
    card_df = rdf.sort_values(["動的スコア", "F指数"], ascending=[False, False]) if sort_opt.startswith("動的") else rdf

    if selected_filter_cols or only_targets:
        valid_umaban = set(filtered_all[filtered_all["場所R"] == selected_race]["馬番"].tolist())
        card_df = card_df[card_df["馬番"].isin(valid_umaban)]
        st.caption(f"※サイドバーフィルタ適用中（表示: {len(card_df)}頭）")

    for row in card_df.to_dict("records"):
        card_cls = "horse-card"
        if row["動的スコア"] >= 75:
            card_cls += " horse-card-top"
        elif row["動的スコア"] >= 45:
            card_cls += " horse-card-hole"
        elif row["動的スコア"] < 20:
            card_cls += " horse-card-low"

        umaban_txt = fmt_rank(row["馬番"])
        pop_txt = f"{int(row['単勝人気順位'])}人気" if pd.notna(row["単勝人気順位"]) else "人気-"
        b_txt = " [B]" if row["ブリンカー(B)"] else ""
        badges_html = render_badges_html(row["根拠タグ"])
        trainer_note = f"（{row['特選厩舎メモ']}）" if row["特選厩舎メモ"] else ""

        st.markdown(
            f"""
            <div class="{card_cls}">
                <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap;">
                    <div style="font-size:1.05rem; font-weight:700; color:#111;">
                        {umaban_txt}番 {row['馬名']}{b_txt}
                        <span style="font-size:0.88rem; color:#444; font-weight:500;">
                            （{pop_txt}｜{row['騎手']} [{row['騎手区分']}]｜{row['調教師']}{trainer_note}）
                        </span>
                    </div>
                    <div style="font-weight:700; font-size:0.95rem; color:#111;">
                        {row['狙い目区分']}（スコア: {row['動的スコア']}）
                    </div>
                </div>
                <div style="margin-top:4px;">{badges_html}</div>
                <div style="margin-top:6px; font-size:0.84rem; color:#222;">
                    <b>F:</b> {row['F指数']}({fmt_rank(row['F指数順位'])}位/要件{row['F3要件評価']}) ｜
                    <b>S:</b> {row['S指数']}({fmt_rank(row['S指数順位'])}位) ｜
                    <b>ARM:</b> {row['ARMS指数']}({fmt_rank(row['ARMS指数順位'])}位) ｜
                    <b>TUA:</b> {row['TUA指数']}({fmt_rank(row['TUA指数順位'])}位) ｜
                    <b>Fup2:</b> {row['Fup2指数']}({fmt_rank(row['Fup2指数順位'])}位)
                </div>
                <div style="margin-top:3px; font-size:0.8rem; color:#444;">
                    種牡馬: {row['種牡馬']} ｜ 替わり: {row['芝ダート変わり']} ｜ 前走脚質: {row['前走脚質']} ｜ 前走着順: {row['前走着順']} ｜ 間隔: {row['間隔']} ｜ 騎手推移: {row['前走騎手・今走騎手']}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("#### 📋 全11指数一覧表（F → S → ARM → TUA → Fup2 → 坂路調 → 坂路血 → 時計血 → コース連 → 血統連 → バランス）")
    table_cols = [
        "馬番", "馬名", "狙い目区分", "動的スコア", "単勝人気順位", "騎手", "騎手区分",
        "F指数", "F指数順位", "S指数", "S指数順位", "ARMS指数", "ARMS指数順位",
        "TUA指数", "TUA指数順位", "Fup2指数", "Fup2指数順位",
        "坂路調指数", "坂路調順位", "坂路血指数", "坂路血順位",
        "時計血指数", "時計血順位", "コース連指数", "コース連順位",
        "血統連指数", "血統連順位", "バランス指数", "バランス順位",
        "前走着順", "前走脚質", "芝ダート変わり", "印(C,N,Z,M)",
    ]
    rank_cols = [c for c in table_cols if c.endswith("順位") and c != "単勝人気順位"]
    styled = rdf[table_cols].style.map(style_rank_cell, subset=rank_cols)
    st.dataframe(styled, use_container_width=True, hide_index=True)

with tab_all:
    st.subheader(f"🎯 全レース該当馬一覧（{len(filtered_all)}頭）")
    if len(filtered_all) == 0:
        st.warning("現在のフィルタ条件に該当する馬がいません。サイドバーのチェックを調整してください。")
    else:
        summary_df = filtered_all.sort_values(["動的スコア", "F指数"], ascending=[False, False]).copy()
        summary_df["根拠"] = summary_df["根拠タグ"].apply(lambda ts: " / ".join([t[0] for t in ts]))
        show_cols = [
            "場所R", "レースクラス", "距離", "馬番", "馬名", "単勝人気順位",
            "狙い目区分", "動的スコア", "根拠",
            "F指数", "F指数順位", "S指数順位", "ARMS指数順位", "TUA指数順位", "Fup2指数",
            "騎手区分", "前走着順", "前走騎手・今走騎手", "芝ダート変わり", "前走脚質",
        ]
        st.dataframe(summary_df[show_cols], use_container_width=True, hide_index=True)

with tab_pack:
    st.subheader(f"🎫 {selected_race} ハイブリッド馬券パック構成")
    rdf_sorted = rdf.sort_values(["動的スコア", "F指数"], ascending=[False, False])
    st.info(f"**{rating}** ｜ **{mode}** ｜ {gap_txt}")

    if rating.startswith("C級"):
        st.warning("⚠️ 大混戦・根拠薄のため「見送り推奨」または資金を抑えた手広め構えを推奨します。")

    axis = rdf_sorted.head(1)
    col2 = rdf_sorted.iloc[1:]
    col2_pick = col2[
        (col2["F指数順位"] <= 3)
        | (col2["動的スコア"] >= 45)
        | col2["flg_Dirt_TUA1_F3"]
        | col2["flg_Course1_S3"]
        | col2["flg_FUP2_Keizoku"]
        | col2["flg_FUP2_Ten"]
    ].head(4)

    used_uma = set(axis["馬番"].tolist() + col2_pick["馬番"].tolist())
    col3_pick = rdf_sorted[~rdf_sorted["馬番"].isin(used_uma)]
    col3_pick = col3_pick[
        (col3_pick["コース連順位"] <= 3)
        | (col3_pick["血統連順位"] <= 3)
        | (col3_pick["バランス順位"] <= 3)
        | col3_pick["flg_Shiba_S3_Fup3"]
        | (col3_pick["動的スコア"] >= 20)
    ].head(4)

    p1, p2, p3 = st.columns(3)
    with p1:
        st.markdown("### ◎ 1列目（本命軸）")
        for r in axis.to_dict("records"):
            st.success(f"**{fmt_rank(r['馬番'])}番 {r['馬名']}**（スコア{r['動的スコア']} / F:{r['F指数']}）")
    with p2:
        st.markdown("### ○▲ 2列目（本線相手）")
        if len(col2_pick) == 0:
            st.write("該当なし")
        for r in col2_pick.to_dict("records"):
            st.info(f"**{fmt_rank(r['馬番'])}番 {r['馬名']}**（スコア{r['動的スコア']} / F{fmt_rank(r['F指数順位'])}位）")
    with p3:
        st.markdown("### △☆ 3列目（ヒモ穴・押さえ）")
        if len(col3_pick) == 0:
            st.write("該当なし")
        for r in col3_pick.to_dict("records"):
            st.write(f"・**{fmt_rank(r['馬番'])}番 {r['馬名']}**（スコア{r['動的スコア']} / コ{fmt_rank(r['コース連順位'])}・血{fmt_rank(r['血統連順位'])}）")
