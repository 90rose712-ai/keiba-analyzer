import io
import math
import re
import unicodedata
from datetime import datetime, timedelta
from pathlib import Path
import numpy as np
import pandas as pd
import streamlit as st

# =========================================================
# 1. ページ設定 & スマホ徹底最適化CSS（既存デザイン完全維持）
# =========================================================
st.set_page_config(
    page_title="競馬 V2.5｜種牡馬黄金優先＆SD信頼度・調教アナライザー",
    page_icon="🏇",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """<style>
.block-container {
    padding-top: 2.2rem !important;
    padding-bottom: 1.5rem !important;
    padding-left: 0.8rem !important;
    padding-right: 0.8rem !important;
}
.app-header {
    font-size: 1.00rem;
    font-weight: 800;
    margin: 0 0 6px 0;
    padding: 6px 8px;
    line-height: 1.35;
    border-radius: 8px;
    background: rgba(128, 128, 128, 0.10);
    border-bottom: 1px solid rgba(150, 150, 150, 0.25);
}
.app-date-pill {
    display: inline-block;
    padding: 1px 8px;
    margin-left: 4px;
    border-radius: 6px;
    background: #ff4b1f;
    color: #ffffff;
    font-size: 0.86rem;
    font-weight: 800;
}
.app-sub {
    font-size: 0.72rem;
    opacity: 0.85;
    font-weight: 500;
    display: block;
    margin-top: 3px;
}
div[data-baseweb="select"] input {
    caret-color: transparent !important;
    pointer-events: none !important;
}
ul[data-testid="stSelectboxVirtualDropdown"],
div[data-baseweb="popover"] ul {
    max-height: 45vh !important;
    overflow-y: auto !important;
}
.race-summary {
    background: rgba(128, 128, 128, 0.12);
    border: 1px solid rgba(128, 128, 128, 0.25);
    border-radius: 8px;
    padding: 8px 10px;
    margin: 6px 0 10px 0;
    font-size: 0.83rem;
    line-height: 1.5;
}
.race-summary-title {
    font-size: 0.95rem;
    font-weight: 800;
    margin-bottom: 4px;
}
.race-kpi-row {
    display: flex;
    flex-wrap: wrap;
    gap: 5px 12px;
    font-size: 0.81rem;
}
.badge {
    display: inline-block;
    width: auto;
    height: auto;
    padding: 2px 7px;
    margin: 2px 4px 2px 0;
    border-radius: 6px;
    font-size: 0.73rem;
    font-weight: 700;
    line-height: 1.35;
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
.badge-hole {
    background: linear-gradient(135deg, #d31027, #ea384d);
    color: #ffffff;
    border: 1px solid #ffd54f;
}
.badge-train-acc {
    background: linear-gradient(135deg, #f7971e, #ffd200);
    color: #3e2723;
}
.badge-train-dec {
    background: #e0f2f1;
    color: #004d40;
    border: 1px solid #80cbc4;
}
.badge-train-c {
    background: linear-gradient(135deg, #00b09b, #96c93d);
    color: #ffffff;
}
.badge-train-match {
    background: linear-gradient(135deg, #8e2de2, #4a00e0);
    color: #ffffff;
}
.badge-prevday {
    background: #fff8e1;
    color: #e65100;
    border: 1px solid #ffcc80;
}
.badge-warn {
    background: #fff3cd;
    color: #856404;
    border: 1px solid #ffeeba;
}
.badge-down {
    background: #cfd8dc;
    color: #37474f;
    border: 1px solid #90a4ae;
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
    padding: 10px 12px;
    margin-bottom: 8px;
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
.horse-card-bomb {
    border-left: 6px solid #d31027;
    background-color: #fff5f7;
}
.horse-card-low {
    border-left: 6px solid #b0bec5;
    background-color: #f5f5f5;
    opacity: 0.88;
}
.hole-box {
    margin-top: 6px;
    padding: 5px 8px;
    border-radius: 6px;
    background: #ffebee;
    border: 1px solid #ef9a9a;
    color: #b71c1c;
    font-size: 0.78rem;
    font-weight: 700;
}
.train-box {
    margin-top: 5px;
    padding: 4px 8px;
    border-radius: 6px;
    background: #f3f6fb;
    border: 1px solid #d6e0f0;
    color: #1e293b;
    font-size: 0.77rem;
}
</style>""",
    unsafe_allow_html=True,
)

# =========================================================
# 2. 定数定義（印マスタ・SD境界・PDF基準表・特選30厩舎）
# =========================================================
MARK_SPECS = {
    "N": ("🔥印N(なごり)", 55, "golden", "印N(なごり)"),
    "C": ("✨印C(ウッド)", 40, "golden", "印C(複回131%)"),
    "F": ("💎印F(ARMS×FUP)", 40, "golden", "印F(ARMS×FUP)"),
    "Y": ("🏠印Y(吉岡厩舎)", 35, "golden", "印Y(吉岡厩舎)"),
    "D": ("🏜️印D(ダートで食う)", 35, "value", "印D(ダートで食う)"),
    "M": ("💣印M(穴)", 30, "value", "印M(穴)"),
    "Z": ("印Z", 15, "warn", "印Z"),
}
TARGET_MARK_SET = set(MARK_SPECS.keys())
STRONG_MARK_SET = {"N", "C", "F", "Y", "D", "M"}

# 全期間検証（設定期間2025/08〜2026/05固定・検証期間2026/06〜12再現確認済）の母SD境界
SD_ARMS_HIGH = 24.75   # 60%分位点（大きい・非常に大きい境界）
SD_ARMS_LOW  = 21.56   # 40%分位点（小さい以下境界）
SD_ARMS_VLOW = 17.62   # 20%分位点（非常に小さい境界）
SD_F_LOW     = 14.69   # 40%分位点（F指数団子境界）
SD_TUA_HIGH  = 49.25   # 60%分位点（TUA高分散境界）

SF_THRESH = {
    ("芝", "1勝"):     (52.3, 55.3, 62.6, 65.0),
    ("芝", "2勝・3勝"): (53.3, 55.7, 64.0, 66.0),
    ("芝", "OP・L"):   (53.3, 56.0, 62.7, 65.0),
    ("芝", "重賞"):     (53.7, 56.7, 66.0, 68.3),
    ("ダ", "1勝"):     (53.7, 56.0, 62.0, 64.3),
    ("ダ", "2勝・3勝"): (54.3, 56.7, 63.7, 65.7),
    ("ダ", "OP・L"):   (53.7, 56.3, 63.7, 66.0),
    ("ダ", "重賞"):     (57.0, 58.3, 64.0, 67.3),
}

SPECIAL_TRAINERS = {
    "矢作芳人": "坂路A2(53秒台以下)",
    "杉山晴紀": "坂路A3(11秒台加速)・52秒台終12.2以下",
    "友道康夫": "坂路A1(地味追)",
    "森秀行": "坂路A3/A2/B3・53秒台以下",
    "堀宣行": "美W4F50-53秒台・土日坂路+W",
    "上村洋行": "栗W終11秒台・土日坂路60未満+W",
    "木村哲也": "W終11.5以下・土日坂路55以下+W",
    "中内田充": "W終11.3以下・芝新馬W5F67以下",
    "中内田充正": "W終11.3以下・芝新馬W5F67以下",
    "吉岡辰弥": "坂路A2・土日坂路52.4以下",
    "野中賢二": "ダート坂路A1/A2",
    "池添学": "栗東坂路A3/A2",
    "高野友和": "坂路55以上+A1",
    "辻野泰之": "芝×坂路加速(A1/A2)",
    "竹内正洋": "美W5F67秒台以下",
    "斉藤崇史": "ダ坂路A1・栗W5F67以下",
    "吉村圭司": "栗東坂路A2",
    "寺島良": "ダート・栗W5F65.9以下",
    "安田翔伍": "栗W4F52秒台以下",
    "藤原英昭": "坂路A3/B3・W6F82以下・前日坂路無",
    "大竹正博": "芝・土日坂路57以下+W",
    "清水久詞": "障害W5F66-67秒台",
    "斎藤誠": "坂路53以下",
    "中竹和也": "坂路51以下orW5F65以下",
    "武英智": "栗W4F50-51.9・土日坂路無",
    "大和田成": "芝・美W5F67以下",
    "松永幹夫": "坂路A2/A1(終12.0以下)・W5F70未満",
    "須貝尚介": "W終11秒台",
    "音無秀孝": "坂路A3・51秒台以下",
    "国枝栄": "美W主軸・土日坂路59以下",
    "福永祐一": "栗東坂路A2・加速ラップ",
}

# =========================================================
# 3. ユーティリティ関数
# =========================================================
def norm_text(val) -> str:
    if pd.isna(val):
        return ""
    return unicodedata.normalize("NFKC", str(val)).strip()


def norm_horse_name(val) -> str:
    s = norm_text(val)
    s = re.sub(r"^[\$\*★☆●○◎▲△◆◇]+", "", s)
    s = re.sub(r"\s+", "", s)
    return s


def extract_marks(val) -> list:
    s = norm_text(val).upper()
    if not s:
        return []
    seen = []
    for ch in re.findall(r"[A-Z]", s):
        if ch not in seen:
            seen.append(ch)
    return seen


def parse_first_int(val):
    s = norm_text(val)
    m = re.search(r"-?\d+", s)
    return int(m.group()) if m else np.nan


def parse_ymd(val) -> str:
    raw = norm_text(val)
    if not raw:
        return ""
    m = re.match(r"^(\d{4})[/\-\.](\d{1,2})[/\-\.](\d{1,2})", raw)
    if m:
        return f"{int(m.group(1)):04d}{int(m.group(2)):02d}{int(m.group(3)):02d}"
    return re.sub(r"[^\d]", "", raw)


def format_display_date(ymd_str: str) -> str:
    s = norm_text(ymd_str)
    if len(s) == 8 and s.isdigit():
        return f"{s[:4]}/{s[4:6]}/{s[6:8]}"
    if len(s) == 4 and s.isdigit():
        return f"{s[:2]}/{s[2:4]}"
    return s if s else "日付未設定"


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


def map_sf_class(cls_k: str) -> str:
    if cls_k == "1勝":
        return "1勝"
    if cls_k in ("2勝", "3勝"):
        return "2勝・3勝"
    if cls_k == "OP":
        return "OP・L"
    if cls_k in ("G1", "G2", "G3"):
        return "重賞"
    return ""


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
        if u <= 12:
            return (u + 1) // 2
        return 7 if u <= 15 else 8
    return 0


def load_csv_auto(file_bytes: bytes) -> pd.DataFrame:
    for enc in ("utf-8-sig", "utf-8", "cp932", "shift_jis"):
        try:
            df = pd.read_csv(io.BytesIO(file_bytes), encoding=enc, dtype=str)
            df.columns = [norm_text(c) for c in df.columns]
            return df
        except Exception:
            continue
    raise ValueError("CSVの文字コードを自動判別できませんでした（UTF-8 / CP932対応）。")


def _extract_csv_date_sort_key(p: Path):
    s = unicodedata.normalize("NFKC", p.name)
    is_all_period = 1 if "全期間" in s else 0
    is_test = 1 if "テスト" in s else 0
    is_new_tag = 0 if "新" in s else 1

    # 1. CSV内部の「日付」または「年月日」列から最新の開催日(YYYYMMDD)を取得
    ymd_int = 0
    for enc in ("utf-8-sig", "utf-8", "cp932", "shift_jis"):
        try:
            head_df = pd.read_csv(p, encoding=enc, dtype=str, nrows=20)
            head_df.columns = [unicodedata.normalize("NFKC", str(c)).strip() for c in head_df.columns]
            date_col = (
                "日付"
                if "日付" in head_df.columns
                else ("年月日" if "年月日" in head_df.columns else next((c for c in head_df.columns if "日付" in c or "年月日" in c), ""))
            )
            if date_col and len(head_df) > 0:
                ymds = [parse_ymd(v) for v in head_df[date_col].dropna().tolist()]
                valid_ymds = [int(y) for y in ymds if len(y) == 8 and y.isdigit()]
                if valid_ymds:
                    ymd_int = max(valid_ymds)
            break
        except Exception:
            continue

    if ymd_int > 0:
        return (is_all_period, is_test, -ymd_int, is_new_tag, s)

    # 2. フォールバック：ファイル名から日付を抽出して降順ソート
    m_ymd = re.search(r"(20\d{2})[年/\-\.]?(\d{1,2})[月/\-\.]?(\d{1,2})", s)
    if m_ymd:
        y, m, d = int(m_ymd.group(1)), int(m_ymd.group(2)), int(m_ymd.group(3))
        return (is_all_period, is_test, -(y * 10000 + m * 100 + d), is_new_tag, s)

    m_md = re.search(r"(?<!\d)(\d{1,2})[/\-\.](\d{1,2})(?!\d)", s)
    if m_md:
        m, d = int(m_md.group(1)), int(m_md.group(2))
        if 1 <= m <= 12 and 1 <= d <= 31:
            return (is_all_period, is_test, -(m * 100 + d), is_new_tag, s)

    m_mmdd = re.search(r"(?<!\d)(\d{2})(\d{2})(?!\d)", s)
    if m_mmdd:
        m, d = int(m_mmdd.group(1)), int(m_mmdd.group(2))
        if 1 <= m <= 12 and 1 <= d <= 31:
            return (is_all_period, is_test, -(m * 100 + d), is_new_tag, s)

    return (is_all_period, is_test, 0, is_new_tag, s)


def find_repo_csv_files():
    base_dir = Path(__file__).resolve().parent
    all_csvs = [p for p in base_dir.glob("*.csv") if p.is_file()]
    hanro_csvs = [p for p in all_csvs if "坂路" in p.name and "統合" not in p.name]
    wood_csvs = [p for p in all_csvs if "ウッド" in p.name and "統合" not in p.name]
    exclude_set = set(hanro_csvs) | set(wood_csvs)

    merged_csvs = [p for p in all_csvs if p not in exclude_set]
    merged_csvs.sort(key=_extract_csv_date_sort_key)
    hanro_csvs.sort(key=_extract_csv_date_sort_key)
    wood_csvs.sort(key=_extract_csv_date_sort_key)
    return merged_csvs, hanro_csvs, wood_csvs


def extract_race_sort_key(basho_r: str):
    s = norm_text(basho_r)
    m = re.match(r"([^\d]+)(\d+)", s)
    return (m.group(1), int(m.group(2))) if m else (s, 99)


def fmt_rank(val) -> str:
    return str(int(val)) if pd.notna(val) else "-"


def fmt_val(val) -> str:
    if pd.isna(val):
        return "-"
    if isinstance(val, float) and val.is_integer():
        return str(int(val))
    return str(val)


def mobile_chip_selector(label: str, options: list, state_key: str):
    if not options:
        return None
    if state_key not in st.session_state or st.session_state[state_key] not in options:
        st.session_state[state_key] = options[0]

    if hasattr(st, "pills"):
        picked = st.pills(
            label,
            options,
            default=st.session_state[state_key],
            selection_mode="single",
            label_visibility="collapsed",
            key=f"pills_{state_key}",
        )
        if picked is not None:
            st.session_state[state_key] = picked
        return st.session_state[state_key]
    else:
        idx = options.index(st.session_state[state_key])
        picked = st.radio(
            label,
            options,
            index=idx,
            horizontal=True,
            label_visibility="collapsed",
            key=f"radio_{state_key}",
        )
        st.session_state[state_key] = picked
        return picked


# =========================================================
# 4. 調教データ解析エンジン（要件①〜⑥）
# =========================================================
def classify_sakaro_lap(t4, l4, l3, l2, l1):
    if pd.isna(t4) or pd.isna(l2) or pd.isna(l1):
        return ("", False)
    if t4 > 56.0:
        return ("軽め", False)

    is_full_acc = bool(pd.notna(l4) and pd.notna(l3) and (l4 > l3 > l2 > l1))
    is_acc = l1 < l2

    if is_acc:
        if l1 <= 11.9:
            return ("A3", is_full_acc)
        if 12.0 <= l2 <= 12.9 and 12.0 <= l1 <= 12.9:
            return ("A2", is_full_acc)
        if l2 >= 13.0 and 12.0 <= l1 <= 12.9:
            return ("A1", is_full_acc)
        return ("軽め", False)
    else:
        if l2 <= 11.9:
            return ("B3", False)
        if 12.0 <= l2 <= 12.9 and 12.0 <= l1 <= 12.9:
            return ("B2", False)
        if 12.0 <= l2 <= 12.9 and l1 >= 13.0:
            return ("B1", False)
        return ("軽め", False)


@st.cache_data(show_spinner=False)
def parse_training_data(hanro_bytes: bytes, wood_bytes: bytes, race_date_str: str):
    train_map = {}
    meta = {"has_hanro": False, "has_wood": False, "has_prev_weekend": False, "prev_day_str": ""}

    prev_day_str = ""
    prev_wknd_dates = set()
    if race_date_str and len(race_date_str) == 8:
        try:
            race_dt = datetime.strptime(race_date_str, "%Y%m%d")
            prev_day_str = (race_dt - timedelta(days=1)).strftime("%Y%m%d")
            meta["prev_day_str"] = prev_day_str
            for delta in range(5, 10):
                d_cand = race_dt - timedelta(days=delta)
                if d_cand.weekday() in (5, 6):
                    prev_wknd_dates.add(d_cand.strftime("%Y%m%d"))
        except Exception:
            pass

    def ensure_entry(key):
        if key not in train_map:
            train_map[key] = {
                "hanro_place": "", "hanro_date": "", "hanro_wday": "",
                "hanro_4f": np.nan, "hanro_l2": np.nan, "hanro_l1": np.nan,
                "hanro_lap_type": "", "hanro_full_acc": False,
                "hanro_wknd_best": np.nan, "hanro_wknd_date": "", "hanro_prevday": False,
                "wood_place": "", "wood_date": "", "wood_wday": "",
                "wood_6f": np.nan, "wood_5f": np.nan, "wood_4f": np.nan, "wood_l1": np.nan,
                "wood_wedthu_5f": np.nan, "wood_wedthu_date": "", "wood_prevday": False,
                "flg_train_c": False, "flg_prevday": False,
            }
        return train_map[key]

    if hanro_bytes:
        try:
            hdf = load_csv_auto(hanro_bytes)
            meta["has_hanro"] = True
            for col in ("Time1", "Time2", "Time3", "Time4", "Lap4", "Lap3", "Lap2", "Lap1"):
                hdf[col] = pd.to_numeric(hdf[col].apply(norm_text), errors="coerce") if col in hdf.columns else np.nan

            hdf["馬名_key"] = hdf["馬名"].apply(norm_horse_name) if "馬名" in hdf.columns else ""
            hdf["年月日_str"] = hdf["年月日"].apply(parse_ymd) if "年月日" in hdf.columns else ""
            hdf["曜日_str"] = hdf["曜日"].apply(norm_text) if "曜日" in hdf.columns else ""
            hdf["場所_str"] = hdf["場所"].apply(norm_text) if "場所" in hdf.columns else ""

            if prev_wknd_dates and hdf["年月日_str"].isin(prev_wknd_dates).any():
                meta["has_prev_weekend"] = True

            for r in hdf.to_dict("records"):
                key = r["馬名_key"]
                if not key:
                    continue
                ent = ensure_entry(key)
                ymd = r["年月日_str"]
                t4 = r["Time1"]
                if prev_day_str and ymd == prev_day_str:
                    ent["hanro_prevday"] = True
                    ent["flg_prevday"] = True
                if ymd in prev_wknd_dates and pd.notna(t4):
                    if pd.isna(ent["hanro_wknd_best"]) or t4 < ent["hanro_wknd_best"]:
                        ent["hanro_wknd_best"] = float(t4)
                        ent["hanro_wknd_date"] = ymd

            h_valid = hdf[(hdf["馬名_key"] != "") & (hdf["Time1"].notna())].copy()
            if len(h_valid) > 0:
                h_fastest = (
                    h_valid.sort_values(["Time1", "Lap1"], ascending=[True, True])
                    .groupby("馬名_key", as_index=False)
                    .first()
                )
                for r in h_fastest.to_dict("records"):
                    ent = ensure_entry(r["馬名_key"])
                    lap_type, full_acc = classify_sakaro_lap(
                        r["Time1"], r["Lap4"], r["Lap3"], r["Lap2"], r["Lap1"]
                    )
                    ent["hanro_place"] = r["場所_str"]
                    ent["hanro_date"] = r["年月日_str"]
                    ent["hanro_wday"] = r["曜日_str"]
                    ent["hanro_4f"] = float(r["Time1"])
                    ent["hanro_l2"] = float(r["Lap2"]) if pd.notna(r["Lap2"]) else np.nan
                    ent["hanro_l1"] = float(r["Lap1"]) if pd.notna(r["Lap1"]) else np.nan
                    ent["hanro_lap_type"] = lap_type
                    ent["hanro_full_acc"] = full_acc
        except Exception as e:
            st.sidebar.warning(f"坂路CSV解析エラー: {e}")

    if wood_bytes:
        try:
            wdf = load_csv_auto(wood_bytes)
            meta["has_wood"] = True
            for col in ("6F", "5F", "4F", "3F", "2F", "1F", "Lap6", "Lap5", "Lap4", "Lap3", "Lap2", "Lap1"):
                wdf[col] = pd.to_numeric(wdf[col].apply(norm_text), errors="coerce") if col in wdf.columns else np.nan

            wdf["馬名_key"] = wdf["馬名"].apply(norm_horse_name) if "馬名" in wdf.columns else ""
            wdf["年月日_str"] = wdf["年月日"].apply(parse_ymd) if "年月日" in wdf.columns else ""
            wdf["曜日_str"] = wdf["曜日"].apply(norm_text) if "曜日" in wdf.columns else ""
            wdf["場所_str"] = wdf["場所"].apply(norm_text) if "場所" in wdf.columns else ""

            for r in wdf.to_dict("records"):
                key = r["馬名_key"]
                if not key:
                    continue
                ent = ensure_entry(key)
                ymd = r["年月日_str"]
                wday = r["曜日_str"]
                t5 = r["5F"]
                if prev_day_str and ymd == prev_day_str:
                    ent["wood_prevday"] = True
                    ent["flg_prevday"] = True
                if wday in ("水", "木") and pd.notna(t5):
                    if (not race_date_str) or (ymd < race_date_str):
                        if pd.isna(ent["wood_wedthu_5f"]) or t5 < ent["wood_wedthu_5f"]:
                            ent["wood_wedthu_5f"] = float(t5)
                            ent["wood_wedthu_date"] = ymd

            w_valid = wdf[(wdf["馬名_key"] != "") & (wdf["5F"].notna() | wdf["4F"].notna())].copy()
            if len(w_valid) > 0:
                w_valid["_has5f"] = w_valid["5F"].notna().astype(int)
                w_fastest = (
                    w_valid.sort_values(["_has5f", "5F", "4F", "Lap1"], ascending=[False, True, True, True])
                    .groupby("馬名_key", as_index=False)
                    .first()
                )
                for r in w_fastest.to_dict("records"):
                    ent = ensure_entry(r["馬名_key"])
                    ent["wood_place"] = r["場所_str"]
                    ent["wood_date"] = r["年月日_str"]
                    ent["wood_wday"] = r["曜日_str"]
                    ent["wood_6f"] = float(r["6F"]) if pd.notna(r["6F"]) else np.nan
                    ent["wood_5f"] = float(r["5F"]) if pd.notna(r["5F"]) else np.nan
                    ent["wood_4f"] = float(r["4F"]) if pd.notna(r["4F"]) else np.nan
                    ent["wood_l1"] = float(r["Lap1"]) if pd.notna(r["Lap1"]) else np.nan
        except Exception as e:
            st.sidebar.warning(f"ウッドCSV解析エラー: {e}")

    for key, ent in train_map.items():
        if (
            pd.notna(ent["hanro_wknd_best"])
            and ent["hanro_wknd_best"] <= 60.0
            and pd.notna(ent["wood_wedthu_5f"])
            and ent["wood_wedthu_5f"] <= 70.0
            and ent["wood_wedthu_date"] > ent["hanro_wknd_date"]
        ):
            ent["flg_train_c"] = True

    return train_map, meta


def match_trainer_training_rule(row: dict) -> list:
    tr = row["調教師"]
    if not tr:
        return []
    hits = []
    lap = row["坂路ラップ型"]
    h4 = row["坂路4F"]
    hl1 = row["坂路L1"]
    h_place = row["坂路場所"]
    h_wknd = row["土日坂路最速"]
    h_prev = row["坂路前日"]
    w6, w5, w4, wl1 = row["ウッド6F"], row["ウッド5F"], row["ウッド4F"], row["ウッドL1"]
    w_place = row["ウッド場所"]
    has_w = pd.notna(w5) or pd.notna(w4)
    track, cls = row["トラック"], row["クラス区分"]

    if tr == "矢作芳人":
        if lap == "A2" and pd.notna(h4) and h4 <= 53.9:
            hits.append("矢作×坂路A2(53秒台以下)")
        elif lap == "A2":
            hits.append("矢作×坂路A2")
    elif tr == "杉山晴紀":
        if lap == "A3":
            hits.append("杉山×坂路A3(11s加速)")
        elif pd.notna(h4) and h4 <= 52.9 and pd.notna(hl1) and hl1 <= 12.2:
            hits.append("杉山×坂路52s終12.2以下")
    elif tr == "友道康夫" and lap == "A1":
        hits.append("友道×坂路A1")
    elif tr == "森秀行" and lap in ("A3", "A2", "B3") and pd.notna(h4) and h4 <= 53.9:
        hits.append(f"森×坂路{lap}(53s以下)")
    elif tr == "堀宣行" and w_place == "美浦" and pd.notna(w4) and 50.0 <= w4 <= 53.9:
        hits.append("堀×美W4F50-53s台")
    elif tr == "上村洋行" and w_place == "栗東" and pd.notna(wl1) and wl1 <= 11.9:
        hits.append("上村×栗W終11s台")
    elif tr == "木村哲也":
        if pd.notna(wl1) and wl1 <= 11.5:
            hits.append("木村×W終11.5以下")
        elif pd.notna(h_wknd) and h_wknd <= 55.9 and has_w:
            hits.append("木村×土日坂路55s+W")
    elif tr in ("中内田充", "中内田充正"):
        if pd.notna(wl1) and wl1 <= 11.3:
            hits.append("中内田×W終11.3以下")
        elif track == "芝" and cls == "新馬" and pd.notna(w5) and w5 <= 67.0:
            hits.append("中内田×芝新馬W5F67以下")
    elif tr == "吉岡辰弥":
        if lap == "A2":
            hits.append("吉岡×坂路A2")
        elif pd.notna(h_wknd) and h_wknd <= 52.4:
            hits.append("吉岡×土日坂路52.4以下")
    elif tr == "野中賢二" and track == "ダ" and lap in ("A1", "A2"):
        hits.append(f"野中×ダ坂路{lap}")
    elif tr == "池添学" and h_place == "栗東" and lap in ("A3", "A2"):
        hits.append(f"池添×栗坂路{lap}")
    elif tr == "高野友和" and lap == "A1" and pd.notna(h4) and h4 >= 55.0:
        hits.append("高野×坂路55s+A1")
    elif tr == "辻野泰之" and track == "芝" and lap in ("A1", "A2"):
        hits.append(f"辻野×芝坂路{lap}")
    elif tr == "竹内正洋" and w_place == "美浦" and pd.notna(w5) and w5 <= 67.9:
        hits.append("竹内×美W5F67s以下")
    elif tr == "斉藤崇史":
        if track == "ダ" and lap == "A1":
            hits.append("斉藤崇×ダ坂路A1")
        elif w_place == "栗東" and pd.notna(w5) and w5 <= 67.0:
            hits.append("斉藤崇×栗W5F67以下")
    elif tr == "吉村圭司" and h_place == "栗東" and lap == "A2":
        hits.append("吉村×栗坂路A2")
    elif tr == "寺島良" and track == "ダ" and w_place == "栗東" and pd.notna(w5) and w5 <= 65.9:
        hits.append("寺島×ダ栗W5F65.9以下")
    elif tr == "安田翔伍" and w_place == "栗東" and pd.notna(w4) and w4 <= 52.9:
        hits.append("安田翔×栗W4F52s以下")
    elif tr == "藤原英昭":
        if lap in ("A3", "B3") and (not h_prev):
            hits.append(f"藤原×坂路{lap}(前日無)")
        elif pd.notna(w6) and w6 <= 82.0:
            hits.append("藤原×W6F82以下")
    elif tr == "大竹正博" and track == "芝" and pd.notna(h_wknd) and h_wknd <= 57.9 and has_w:
        hits.append("大竹×芝土日57s+W")
    elif tr == "清水久詞" and cls == "障害" and pd.notna(w5) and 66.0 <= w5 <= 67.9:
        hits.append("清水久×障害W5F66-67s")
    elif tr == "斎藤誠" and pd.notna(h4) and h4 <= 53.0:
        hits.append("斎藤誠×坂路53.0以下")
    elif tr == "中竹和也" and ((pd.notna(h4) and h4 <= 51.9) or (pd.notna(w5) and w5 <= 65.9)):
        hits.append("中竹×好時計(坂51/W65)")
    elif tr == "武英智" and w_place == "栗東" and pd.notna(w4) and 50.0 <= w4 <= 51.9:
        hits.append("武英×栗W4F50-51.9")
    elif tr == "大和田成" and track == "芝" and w_place == "美浦" and pd.notna(w5) and w5 <= 67.9:
        hits.append("大和田×芝美W5F67s以下")
    elif tr == "松永幹夫":
        if lap in ("A2", "A1", "A3") and pd.notna(hl1) and hl1 <= 12.0:
            hits.append(f"松永幹×坂路{lap}終12.0以下")
        elif lap in ("A2", "A1"):
            hits.append(f"松永幹×坂路{lap}")
    elif tr == "須貝尚介" and pd.notna(wl1) and wl1 <= 11.9:
        hits.append("須貝×W終11s台")
    elif tr == "音無秀孝" and (lap == "A3" or (pd.notna(h4) and h4 <= 51.9)):
        hits.append("音無×坂路A3/51s台")
    elif tr == "国枝栄" and w_place == "美浦" and pd.notna(h_wknd) and h_wknd <= 59.9:
        hits.append("国枝×美W+土日坂路59s")
    elif tr == "福永祐一" and h_place == "栗東" and lap in ("A2", "A3"):
        hits.append(f"福永×栗坂路{lap}")
    return hits


def match_sire_golden_rule(row: dict):
    """
    種牡馬黄金条件（全62,308頭検証：17パターン・勝率29.1%・単回229.7%）
    戻り値: (ラベル, 加点pt, 全体フラグ, 距離7パターンフラグ, 開催場10パターンフラグ)
    """
    s = row["種牡馬"]
    if not s:
        return ("", 0, False, False, False)

    v = row["開催場"]
    d = row["距離"]
    f1 = row["F指数順位"] == 1
    a1 = row["ARMS指数順位"] == 1
    t1 = row["TUA指数順位"] == 1
    fup1 = row["Fup2指数順位"] == 1
    bl1 = row["血統連順位"] == 1

    # 1. ピンポイントコース距離7パターン（勝率29.2%・単回351.1%）
    if s == "レイデオロ" and f1 and d == "芝1600":
        return ("👑種牡馬鉄板:レイデオロ×F1×芝1600(勝50%/単回180%)", 55, True, True, False)
    if s == "ドレフォン" and fup1 and d == "ダ1200":
        return ("💎種牡馬黄金:ドレフォン×Fup1×ダ1200(単回615%)", 50, True, True, False)
    if s == "モズアスコット" and t1 and d == "芝1600":
        return ("💎種牡馬黄金:モズアスコット×TUA1×芝1600(単回384%)", 45, True, True, False)
    if s == "ミッキーアイル" and bl1 and d == "芝1400":
        return ("💎種牡馬黄金:ミッキーアイル×血統1×芝1400(単回351%)", 45, True, True, False)
    if s == "レイデオロ" and fup1 and d == "芝2400":
        return ("💎種牡馬黄金:レイデオロ×Fup1×芝2400(単回268%)", 45, True, True, False)
    if s == "サトノダイヤモンド" and fup1 and d == "芝2000":
        return ("💎種牡馬黄金:サトノダイヤ×Fup1×芝2000(単回209%)", 45, True, True, False)
    if s == "ルーラーシップ" and fup1 and d == "芝2000":
        return ("💎種牡馬黄金:ルーラーシップ×Fup1×芝2000(単回307%)", 40, True, True, False)

    # 2. 開催場所別10パターン（勝率29.1%・単回184.7%）
    if s == "エピファネイア" and f1 and v == "名":
        return ("👑種牡馬鉄板:エピファ×F1×中京(勝52%/単回132%)", 55, True, False, True)
    if s == "ルヴァンスレーヴ" and f1 and v == "中":
        return ("👑種牡馬鉄板:ルヴァンス×F1×中山(勝44%/単回132%)", 50, True, False, True)
    if s == "シルバーステート" and bl1 and v == "京":
        return ("👑種牡馬鉄板:シルステ×血統1×京都(勝38%/単回180%)", 50, True, False, True)
    if s == "エピファネイア" and fup1 and v == "名":
        return ("👑種牡馬鉄板:エピファ×Fup1×中京(勝33%/単回189%)", 48, True, False, True)
    if s == "モーリス" and f1 and v == "京":
        return ("🎯種牡馬鉄板:モーリス×F1×京都(勝32%/単回147%)", 45, True, False, True)
    if s == "モズアスコット" and t1 and v == "阪":
        return ("💎種牡馬黄金:モズアスコット×TUA1×阪神(単回333%)", 45, True, False, True)
    if s == "モズアスコット" and a1 and v == "阪":
        return ("💎種牡馬黄金:モズアスコット×ARM1×阪神(単回322%)", 45, True, False, True)
    if s == "エピファネイア" and fup1 and v == "新":
        return ("💎種牡馬黄金:エピファ×Fup1×新潟(単回273%)", 45, True, False, True)
    if s == "キズナ" and t1 and v == "阪":
        return ("💎種牡馬黄金:キズナ×TUA1×阪神(単回235%)", 45, True, False, True)
    if s == "キズナ" and fup1 and v == "京":
        return ("🎯種牡馬黄金:キズナ×Fup1×京都(単回145%)", 38, True, False, True)

    return ("", 0, False, False, False)


# =========================================================
# 5. 全46列データ解析 & V2.5 最強統合ロジック（種牡馬優先搭載）
# =========================================================
@st.cache_data(show_spinner=False)
def analyze_dataframe(raw_df: pd.DataFrame, train_map: dict) -> pd.DataFrame:
    df = raw_df.copy()

    if "印(C,N,Z,M)" not in df.columns:
        mark_candidates = [c for c in df.columns if "印" in c]
        if mark_candidates:
            df["印(C,N,Z,M)"] = df[mark_candidates[0]]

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

    str_cols = [
        "日付", "場所R", "レースクラス", "距離", "ブリンカー(B)", "馬名", "調教師",
        "騎手", "種牡馬", "芝ダート変わり", "前走脚質", "前走着順", "間隔",
        "前走騎手・今走騎手", "結果着順",
    ]
    for col in str_cols:
        df[col] = df[col].apply(norm_text)

    df["日付_norm"] = df["日付"].apply(parse_ymd)
    df["日付表示"] = df["日付_norm"].apply(format_display_date)
    df["馬名_key"] = df["馬名"].apply(norm_horse_name)
    df["印リスト"] = df["印(C,N,Z,M)"].apply(extract_marks)
    df["印_norm"] = df["印リスト"].apply(lambda lst: ",".join(lst))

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

    df["単勝配当_num"] = pd.to_numeric(df["単勝配当"].apply(norm_text), errors="coerce").fillna(0)
    df["複勝配当_num"] = pd.to_numeric(df["複勝配当"].apply(norm_text), errors="coerce").fillna(0)
    df["確定着順_num"] = df["結果着順"].apply(parse_first_int)

    df["前走着順_num"] = df["前走着順"].apply(parse_first_int)
    df["間隔_num"] = df["間隔"].apply(parse_first_int)
    df["前馬体重_num"] = df["前馬体重"].apply(parse_first_int)
    df["騎手区分"] = df["前走騎手・今走騎手"].apply(parse_jockey_status)

    cls_parsed = df["レースクラス"].apply(classify_class)
    df["クラス区分"] = [x[0] for x in cls_parsed]
    df["クラスLv"] = [x[1] for x in cls_parsed]
    df["SFクラス"] = df["クラス区分"].apply(map_sf_class)
    df["トラック"] = [detect_track(d, ch) for d, ch in zip(df["距離"], df["芝ダート変わり"])]
    df["距離帯"] = df["距離"].apply(detect_dist_band)
    df["開催場"] = df["場所R"].apply(lambda s: re.sub(r"\d+", "", s))

    df["頭数"] = df.groupby(["日付_norm", "場所R"])["馬番"].transform("count")
    df["推定枠"] = [estimate_waku(u, n) for u, n in zip(df["馬番"], df["頭数"])]

    same_jockey_cnt = df.groupby(["日付_norm", "騎手", "馬番"])["場所R"].transform("count")
    df["同馬番騎手"] = (same_jockey_cnt >= 2) & (df["騎手"] != "")

    # =====================================================
    # レース内母標準偏差（ddof=0）＆SD信頼度ランク（S〜D）
    # ※発走前の全登録馬ベースで算出し、元の指数順位は一切繰り上げない
    # =====================================================
    sd_info_map = {}
    for (d_v, br_v), grp in df.groupby(["日付_norm", "場所R"]):
        f_vals = np.sort(grp["F指数"].dropna().values)[::-1]
        a_vals = np.sort(grp["ARMS指数"].dropna().values)[::-1]
        t_vals = np.sort(grp["TUA指数"].dropna().values)[::-1]

        f_sd = round(float(np.std(f_vals, ddof=0)), 2) if len(f_vals) > 0 else np.nan
        a_sd = round(float(np.std(a_vals, ddof=0)), 2) if len(a_vals) > 0 else np.nan
        t_sd = round(float(np.std(t_vals, ddof=0)), 2) if len(t_vals) > 0 else np.nan
        f_d12 = round(float(f_vals[0] - f_vals[1]), 2) if len(f_vals) >= 2 else np.nan

        f1_set = set(grp[grp["F指数順位"] == 1]["馬番"].dropna())
        a1_set = set(grp[grp["ARMS指数順位"] == 1]["馬番"].dropna())
        fup1_set = set(grp[grp["Fup2指数順位"] == 1]["馬番"].dropna())
        fa_agree = len(f1_set & a1_set) > 0
        ffup_agree = len(f1_set & fup1_set) > 0

        arms_hi = pd.notna(a_sd) and a_sd >= SD_ARMS_HIGH
        arms_lo = pd.notna(a_sd) and a_sd < SD_ARMS_LOW
        arms_vlo = pd.notna(a_sd) and a_sd < SD_ARMS_VLOW
        f_lo = pd.notna(f_sd) and f_sd < SD_F_LOW
        tua_hi = pd.notna(t_sd) and t_sd >= SD_TUA_HIGH

        if (fa_agree or ffup_agree) and arms_hi:
            sd_rank = "S級（超信頼・軸鉄板）"
        elif arms_hi and ((pd.notna(f_d12) and f_d12 >= 3.0) or tua_hi):
            sd_rank = "A級（高信頼・能力差明確）"
        elif arms_vlo and f_lo and (not fa_agree):
            sd_rank = "D級（低信頼・波乱警戒）"
        elif arms_lo and (pd.notna(f_d12) and f_d12 <= 2.0):
            sd_rank = "C級（混戦・見送り検討）"
        else:
            sd_rank = "B級（標準戦）"

        is_f_low_arms_high = bool(f_lo and arms_hi)
        sd_info_map[(d_v, br_v)] = (f_sd, a_sd, t_sd, f_d12, sd_rank, is_f_low_arms_high)

    f_sd_list, a_sd_list, t_sd_list, f_d12_list, sd_rank_list, flg_fl_ah_list = [], [], [], [], [], []
    for d_v, br_v in zip(df["日付_norm"], df["場所R"]):
        f_sd, a_sd, t_sd, f_d12, sd_rk, flg_flah = sd_info_map.get(
            (d_v, br_v), (np.nan, np.nan, np.nan, np.nan, "B級（標準戦）", False)
        )
        f_sd_list.append(f_sd)
        a_sd_list.append(a_sd)
        t_sd_list.append(t_sd)
        f_d12_list.append(f_d12)
        sd_rank_list.append(sd_rk)
        flg_fl_ah_list.append(flg_flah)

    df["F_SD"] = f_sd_list
    df["ARMS_SD"] = a_sd_list
    df["TUA_SD"] = t_sd_list
    df["F断層"] = f_d12_list
    df["SD信頼度ランク"] = sd_rank_list
    df["flg_SD_SA"] = df["SD信頼度ランク"].str.startswith(("S級", "A級"))
    df["flg_SD_S"] = df["SD信頼度ランク"].str.startswith("S級")
    df["flg_F低_ARMS高"] = flg_fl_ah_list

    # 指数混在レース判定（主要5指数の1位馬が3頭以上に分散）
    major_ranks = ["F指数順位", "S指数順位", "ARMS指数順位", "TUA指数順位", "Fup2指数順位"]
    df["_is_maj1"] = (df[major_ranks] == 1).sum(axis=1)
    mixed_map = {}
    for (d_v, br_v), grp in df.groupby(["日付_norm", "場所R"]):
        top_horses = grp[grp["_is_maj1"] >= 1]["馬番"].nunique()
        max_sweep = grp["_is_maj1"].max()
        mixed_map[(d_v, br_v)] = bool(top_horses >= 3 and max_sweep <= 3)
    df["flg_MixedRace"] = [mixed_map.get((d, r), False) for d, r in zip(df["日付_norm"], df["場所R"])]
    df.drop(columns=["_is_maj1"], inplace=True)

    race_f_mean = df.groupby(["日付_norm", "場所R"])["F指数"].transform("mean")
    df["F平均差"] = (df["F指数"] - race_f_mean).round(2)

    df["F要件C"] = False
    for (_, _), idx in df.groupby(["日付_norm", "場所R"]).groups.items():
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

    # PDF基準表による S・F水準判定
    s_top3_mean = df[df["S指数順位"] <= 3].groupby(["日付_norm", "場所R"])["S指数"].mean().to_dict()
    f_top3_mean = df[df["F指数順位"] <= 3].groupby(["日付_norm", "場所R"])["F指数"].mean().to_dict()

    s_top3_list, f_top3_list, s_lv_list, f_lv_list = [], [], [], []
    for d_v, br_v, tr_v, sfc_v in zip(df["日付_norm"], df["場所R"], df["トラック"], df["SFクラス"]):
        sm = s_top3_mean.get((d_v, br_v), np.nan)
        fm = f_top3_mean.get((d_v, br_v), np.nan)
        s_top3_list.append(round(sm, 1) if pd.notna(sm) else np.nan)
        f_top3_list.append(round(fm, 1) if pd.notna(fm) else np.nan)
        th = SF_THRESH.get((tr_v, sfc_v))
        if not th:
            s_lv_list.append("")
            f_lv_list.append("")
        else:
            s_low, s_high, f_low, f_high = th
            s_lv_list.append(("低" if sm <= s_low else ("高" if sm >= s_high else "標準")) if pd.notna(sm) else "")
            f_lv_list.append(("低" if fm <= f_low else ("高" if fm >= f_high else "標準")) if pd.notna(fm) else "")

    df["S上位3平均"] = s_top3_list
    df["F上位3平均"] = f_top3_list
    df["S水準"] = s_lv_list
    df["F水準"] = f_lv_list

    # 調教データの結合
    t_cols = {
        "坂路場所": [], "坂路日付": [], "坂路曜日": [], "坂路4F": [], "坂路L2": [], "坂路L1": [],
        "坂路ラップ型": [], "坂路完全加速": [], "土日坂路最速": [], "坂路前日": [],
        "ウッド場所": [], "ウッド日付": [], "ウッド曜日": [], "ウッド6F": [], "ウッド5F": [], "ウッド4F": [], "ウッドL1": [],
        "flg_調教C": [], "flg_調前日": [], "調教サマリー": [],
    }
    for key in df["馬名_key"]:
        ent = train_map.get(key)
        if not ent:
            for k_str in ("坂路場所", "坂路日付", "坂路曜日", "坂路ラップ型", "ウッド場所", "ウッド日付", "ウッド曜日", "調教サマリー"):
                t_cols[k_str].append("")
            for k_num in ("坂路4F", "坂路L2", "坂路L1", "土日坂路最速", "ウッド6F", "ウッド5F", "ウッド4F", "ウッドL1"):
                t_cols[k_num].append(np.nan)
            for k_flg in ("坂路完全加速", "坂路前日", "flg_調教C", "flg_調前日"):
                t_cols[k_flg].append(False)
        else:
            t_cols["坂路場所"].append(ent["hanro_place"])
            t_cols["坂路日付"].append(ent["hanro_date"])
            t_cols["坂路曜日"].append(ent["hanro_wday"])
            t_cols["坂路4F"].append(ent["hanro_4f"])
            t_cols["坂路L2"].append(ent["hanro_l2"])
            t_cols["坂路L1"].append(ent["hanro_l1"])
            t_cols["坂路ラップ型"].append(ent["hanro_lap_type"])
            t_cols["坂路完全加速"].append(ent["hanro_full_acc"])
            t_cols["土日坂路最速"].append(ent["hanro_wknd_best"])
            t_cols["坂路前日"].append(ent["hanro_prevday"])
            t_cols["ウッド場所"].append(ent["wood_place"])
            t_cols["ウッド日付"].append(ent["wood_date"])
            t_cols["ウッド曜日"].append(ent["wood_wday"])
            t_cols["ウッド6F"].append(ent["wood_6f"])
            t_cols["ウッド5F"].append(ent["wood_5f"])
            t_cols["ウッド4F"].append(ent["wood_4f"])
            t_cols["ウッドL1"].append(ent["wood_l1"])
            t_cols["flg_調教C"].append(ent["flg_train_c"])
            t_cols["flg_調前日"].append(ent["flg_prevday"])

            parts = []
            if pd.notna(ent["hanro_4f"]):
                d_short = f"{ent['hanro_date'][4:6]}/{ent['hanro_date'][6:8]}({ent['hanro_wday']})" if len(ent["hanro_date"]) == 8 else ""
                l_txt = f" [{ent['hanro_lap_type']}]" if ent["hanro_lap_type"] else ""
                acc_txt = "★完全加速" if ent["hanro_full_acc"] else ""
                parts.append(f"坂路最速({ent['hanro_place']} {d_short}): {ent['hanro_4f']:.1f}-{ent['hanro_l2']:.1f}-{ent['hanro_l1']:.1f}{l_txt}{acc_txt}")
            if pd.notna(ent["wood_5f"]) or pd.notna(ent["wood_4f"]):
                wd_short = f"{ent['wood_date'][4:6]}/{ent['wood_date'][6:8]}({ent['wood_wday']})" if len(ent["wood_date"]) == 8 else ""
                if pd.notna(ent["wood_5f"]):
                    parts.append(f"ウッド最速({ent['wood_place']} {wd_short}): 5F {ent['wood_5f']:.1f} (4F {ent['wood_4f']:.1f} / 1F {ent['wood_l1']:.1f})")
                else:
                    parts.append(f"ウッド最速({ent['wood_place']} {wd_short}): 4F {ent['wood_4f']:.1f} (1F {ent['wood_l1']:.1f})")
            t_cols["調教サマリー"].append(" ｜ ".join(parts))

    for k, v in t_cols.items():
        df[k] = v

    # =====================================================
    # V2.5 最強統合フラグ定義（種牡馬黄金条件・優先統合）
    # =====================================================
    df["flg_F72"] = df["F指数"] >= 72
    df["flg_F70_S3"] = (df["F指数"] >= 70) & (df["S指数順位"] <= 3)
    df["flg_F1_S3_C3"] = (df["F指数順位"] == 1) & (df["S指数順位"] <= 3) & (df["コース連順位"] <= 3)
    df["flg_F1_Course"] = (df["F指数順位"] == 1) & (df["コース連順位"] <= 3)
    df["flg_F1_Course1"] = (df["F指数順位"] == 1) & (df["コース連順位"] == 1)
    df["flg_F1_Blood"] = (df["F指数順位"] == 1) & (df["血統連順位"] <= 3)
    df["flg_F70_Blood"] = (df["F指数"] >= 70) & (df["血統連順位"] <= 3)

    # 混在レース特効軸（勝率30.8〜35.2%）
    df["flg_F1_Fup1"] = (df["F指数順位"] == 1) & (df["Fup2指数順位"] == 1)
    df["flg_Mixed_F1_Fup1_ARM3"] = df["flg_F1_Fup1"] & (df["ARMS指数順位"] <= 3)
    df["flg_Mixed_F1_Fup1_S3"] = df["flg_F1_Fup1"] & (df["S指数順位"] <= 3)

    # 排他4階層（ATシステム：重複ゼロ）
    at_base = (df["ARMS指数順位"] <= 3) & (df["TUA指数順位"] <= 3)
    fs5_cond = (df["F指数順位"] <= 5) | (df["S指数順位"] <= 5)
    fup_hi_cond = (df["Fup2指数順位"] == 1) | (df["Fup2指数"].isin([5, 6, 7]))

    df["flg_AT_Tier1"] = at_base & fs5_cond & fup_hi_cond            # 両方合致（勝率20.3%・複47.9%）
    df["flg_AT_Tier2"] = at_base & (~fs5_cond) & fup_hi_cond         # Fup穴特化（単回122.9%・複回88.7%）
    df["flg_AT_Tier3"] = at_base & fs5_cond & (~fup_hi_cond)         # FS5安定本線（勝率14.9%・複41.1%）
    df["flg_AT_Tier4"] = at_base & (~fs5_cond) & (~fup_hi_cond)      # 素のATヒモ（単回90.3%）
    df["flg_AT_Fup_All"] = at_base & fup_hi_cond                     # AT×Fup全体（Tier1 + Tier2）
    df["flg_AT_FS5_All"] = at_base & fs5_cond                        # AT×FS5全体（Tier1 + Tier3）
    df["flg_ARM1_TUA1"] = (df["ARMS指数順位"] == 1) & (df["TUA指数順位"] == 1)

    # SD逆転ロジック（F低SD × ARMS高SD時のARMS1位逆転・中山除く）
    df["flg_SD_ARMS1_Reversal"] = df["flg_F低_ARMS高"] & (df["開催場"] != "中") & (df["ARMS指数順位"] == 1)

    # 数値階段（ARMS120+・TUA190+/210+）
    df["flg_ARMS120"] = (~df["クラス区分"].isin(["新馬", "障害"])) & (df["ARMS指数"] >= 120)
    df["flg_ARMS120_TUA190"] = df["flg_ARMS120"] & (df["TUA指数"] >= 190)
    df["flg_TUA190_Top3"] = (df["TUA指数"] >= 190) & (df["TUA指数順位"] <= 3)
    df["flg_TUA210_Top3"] = (df["TUA指数"] >= 210) & (df["TUA指数順位"] <= 3)

    # 5大必勝公式（開催場・距離・クラス別）
    df["flg_MidShort"] = df["距離差"].between(-350, -200)
    df["flg_SakaroCho_Top3"] = df["坂路調順位"] <= 3
    df["flg_Formula1_VenueMidShort"] = df["開催場"].isin(["名", "小", "東"]) & df["flg_MidShort"] & df["flg_AT_Fup_All"]
    df["flg_Formula2_UpperMidShort"] = (df["クラスLv"] >= 3) & df["flg_MidShort"] & df["flg_AT_Fup_All"]
    df["flg_Formula3_HanshinFukushimaSakaro"] = df["開催場"].isin(["阪", "福"]) & df["flg_SakaroCho_Top3"] & df["flg_ARMS120"]
    df["flg_Formula4_VenueSameJockey"] = df["開催場"].isin(["名", "小", "東"]) & df["同馬番騎手"] & df["flg_AT_Fup_All"]
    df["flg_Formula5_MisenMileTen"] = (
        ((df["クラス区分"] == "未勝利") | (df["距離帯"] == "マイル"))
        & (df["騎手区分"] == "テン乗り")
        & (df["flg_ARMS120"] | df["flg_AT_Fup_All"])
    )
    df["flg_Nakayama_Ten_Boost"] = (df["開催場"] == "中") & (df["騎手区分"] == "テン乗り") & (df["flg_AT_Fup_All"] | df["flg_ARMS120"])

    # その他実績パターン
    df["flg_Dirt_F1_TUA3"] = (df["トラック"] == "ダ") & (df["F指数順位"] == 1) & (df["TUA指数順位"] <= 3)
    df["flg_Shiba_TUA1_F3"] = (df["トラック"] == "芝") & (df["TUA指数順位"] == 1) & (df["F指数順位"] <= 3)
    df["flg_Course1_S3"] = (df["コース連順位"] == 1) & (df["S指数順位"] <= 3)
    df["flg_Shiba_S3_Fup3"] = (df["トラック"] == "芝") & (df["S指数順位"] <= 3) & (df["Fup2指数順位"] <= 3)
    df["flg_3Idx_FCB"] = (df["F指数順位"] <= 3) & (df["コース連順位"] <= 3) & (df["血統連順位"] <= 3)
    df["flg_3Idx_FSC"] = (df["F指数順位"] <= 3) & (df["坂路調順位"] <= 3) & (df["コース連順位"] <= 3)
    df["flg_Dirt_GoldLead"] = (df["トラック"] == "ダ") & (df["S指数順位"] == 1) & (df["推定枠"] >= 6) & (df["前馬体重_num"] >= 480)
    df["flg_ARM1_Fup67"] = (df["ARMS指数順位"] == 1) & (df["Fup2指数"].isin([6, 7]))

    df["flg_Mark_Any"] = df["印リスト"].apply(lambda lst: any(m in TARGET_MARK_SET for m in lst))
    df["flg_Mark_Strong"] = df["印リスト"].apply(lambda lst: any(m in STRONG_MARK_SET for m in lst))
    df["flg_Mark_N"] = df["印リスト"].apply(lambda lst: "N" in lst)
    df["flg_Mark_F"] = df["印リスト"].apply(lambda lst: "F" in lst)
    df["flg_Mark_Y"] = df["印リスト"].apply(lambda lst: "Y" in lst)
    df["flg_Mark_D"] = df["印リスト"].apply(lambda lst: "D" in lst)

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

    df["flg_SF_SHigh_F1_68"] = (df["S水準"] == "高") & (df["F指数順位"] == 1) & (df["F指数"] >= 68)
    df["flg_SF_SLow_F70"] = (df["S水準"] == "低") & (df["F指数順位"] <= 3) & (df["F指数"] >= 70)
    df["flg_SF_BothHigh"] = (df["S水準"] == "高") & (df["F水準"] == "高") & (df["S指数順位"] <= 3) & (df["F指数順位"] <= 3)
    df["flg_SF_BothLow"] = (df["S水準"] == "低") & (df["F水準"] == "低") & (df["S指数順位"] <= 3) & (df["F指数順位"] <= 3)

    df["flg_Sakaro_Acc"] = df["坂路ラップ型"].isin(["A1", "A2", "A3"])
    df["flg_Sakaro_A3"] = df["坂路ラップ型"] == "A3"
    df["flg_Sakaro_A2"] = df["坂路ラップ型"] == "A2"
    df["flg_Sakaro_A1"] = df["坂路ラップ型"] == "A1"

    df["特選厩舎メモ"] = df["調教師"].map(lambda t: SPECIAL_TRAINERS.get(t, ""))
    df["flg_SpecialTrainer"] = df["特選厩舎メモ"] != ""

    # =====================================================
    # スコアリング（V2.5：種牡馬黄金条件・優先統合）
    # =====================================================
    scores, tags_list, tiers, trainer_match_list = [], [], [], []
    sire_gold_list, sire_course_list, sire_venue_list, sire_memo_list = [], [], [], []

    for row in df.to_dict("records"):
        sc = 0
        tags = []

        # 0. 種牡馬黄金条件（最優先バッジ＆加点：勝率29.1%・単回229.7%）
        s_lbl, s_pts, is_sg, is_sc, is_sv = match_sire_golden_rule(row)
        sire_gold_list.append(is_sg)
        sire_course_list.append(is_sc)
        sire_venue_list.append(is_sv)
        sire_memo_list.append(s_lbl)
        if is_sg:
            sc += s_pts
            tags.append((s_lbl, "golden"))

        # 1. F指数ベース
        if row["flg_F72"]:
            sc += 55
            tags.append(("🔥F72超鉄板(勝31%)", "golden"))
        elif row["F3要件評価"] == "S":
            sc += 30
            tags.append(("⭐F3要件S", "golden"))
        elif row["F3要件評価"] == "A":
            sc += 15
            tags.append(("F3要件A", "value"))

        if row["flg_F70_S3"]:
            sc += 35
            tags.append(("⚡F70×S上位", "golden"))
        elif pd.notna(row["S指数"]) and row["S指数"] >= 60:
            sc += 25
            tags.append(("⚡S60超", "value"))

        # 2. 混在レース特効軸（排他階段）
        if row["flg_Mixed_F1_Fup1_ARM3"]:
            sc += 45
            tags.append(("👑混在最強軸:F1×Fup1×ARM3(勝35%)", "golden"))
        elif row["flg_Mixed_F1_Fup1_S3"]:
            sc += 38
            tags.append(("👑混在特効:F1×Fup1×S3(勝32%)", "golden"))
        elif row["flg_F1_Fup1"]:
            sc += 30
            tags.append(("🎯F1×Fup1重複(勝31%)", "golden"))

        # 軸信頼度4条件ブースト（継続 / 中短縮 / 坂路調1-3 / 同馬番）
        if row["flg_F1_Fup1"] and (
            row["騎手区分"] == "継続" or row["flg_MidShort"] or row["flg_SakaroCho_Top3"] or row["同馬番騎手"]
        ):
            sc += 12
            tags.append(("🔒軸信頼度4条件合致(勝33-34%)", "value"))

        # 3. 排他4階層（ATシステム：1つだけ適用）
        if row["flg_AT_Tier1"]:
            sc += 45
            tags.append(("👑Tier1:AT×FS5×Fup完全合致", "golden"))
            if row["flg_ARM1_TUA1"]:
                sc += 10
                tags.append(("💎ARMS1×TUA1", "golden"))
        elif row["flg_AT_Tier2"]:
            sc += 35
            tags.append(("💣Tier2:AT×Fup穴特化(単回123%)", "hole"))
        elif row["flg_AT_Tier3"]:
            sc += 25
            tags.append(("🎯Tier3:AT×FS5安定本線", "value"))
            if row["flg_ARM1_TUA1"]:
                sc += 10
                tags.append(("💎ARMS1×TUA1", "golden"))
        elif row["flg_AT_Tier4"]:
            sc += 10
            tags.append(("⚪Tier4:AT上位ヒモ", "muted"))

        # 3.5. SD信頼度ピンポイント加点（重複インフレ防止階段式）
        if row["flg_SD_ARMS1_Reversal"]:
            if row["flg_AT_Tier1"] or row["flg_Mixed_F1_Fup1_ARM3"]:
                sc += 10
                tags.append(("⚡F団子×ARMS突出:逆転軸(+10)", "golden"))
            else:
                sc += 25
                tags.append(("⚡F団子×ARMS突出:逆転軸(+25)", "golden"))

        if row["flg_SD_S"] and row["F指数順位"] == 1 and (row["ARMS指数順位"] == 1 or row["Fup2指数順位"] == 1):
            sc += 15
            tags.append(("👑SD信頼S級一致軸(+15)", "golden"))

        # 4. 数値階段（ARMS120+・TUA190+/210+：重複インフレ防止）
        if row["flg_ARMS120_TUA190"]:
            sc += 25
            tags.append(("💎ARMS120×TUA190(単回99%)", "golden"))
        elif row["flg_ARMS120"]:
            sc += 15
            tags.append(("💰ARMS120+(単回97%)", "value"))
        elif row["flg_TUA210_Top3"]:
            sc += 20
            tags.append(("🔥TUA210超×3位内", "golden"))
        elif row["flg_TUA190_Top3"]:
            sc += 12
            tags.append(("⚡TUA190超×3位内", "value"))

        # 5. 5大必勝公式（開催場・距離・クラス別）
        if row["flg_Formula1_VenueMidShort"]:
            sc += 30
            tags.append(("🏆公式①中京小倉東京×中短縮(単回172%)", "golden"))
        elif row["flg_Formula2_UpperMidShort"]:
            sc += 30
            tags.append(("🏆公式②上級戦×中短縮(単回172%)", "golden"))

        if row["flg_Formula3_HanshinFukushimaSakaro"]:
            sc += 25
            tags.append(("🏆公式③阪神福島×坂路調×ARM120(単回133%)", "golden"))
        if row["flg_Formula4_VenueSameJockey"]:
            sc += 20
            tags.append(("🏆公式④中京小倉東京×同馬番(単回123%)", "golden"))
        if row["flg_Formula5_MisenMileTen"]:
            sc += 20
            tags.append(("🏆公式⑤未勝利マイル×テン乗り(単回113%)", "golden"))
        elif row["flg_Nakayama_Ten_Boost"]:
            sc += 18
            tags.append(("🎯中山×テン乗り期待値(単回104%)", "value"))

        # 6. コース連・血統連・その他パターン
        if row["flg_F1_S3_C3"]:
            sc += 45
            tags.append(("👑F1×S3×コ3", "golden"))
        elif row["flg_F1_Course"]:
            sc += 30
            tags.append(("🎯F1×コース連", "golden"))
            if row["flg_F1_Course1"]:
                sc += 15
                tags.append(("💎F1×コース1", "golden"))

        if row["flg_F70_Blood"]:
            sc += 40
            tags.append(("🎯F70×血統連", "golden"))
        elif row["flg_F1_Blood"]:
            sc += 25
            tags.append(("🎯F1×血統連", "value"))

        if row["flg_Dirt_F1_TUA3"]:
            sc += 35
            tags.append(("🚀ダF1×TUA3", "golden"))
        if row["flg_Shiba_TUA1_F3"]:
            sc += 20
            tags.append(("🌿芝TUA1×F3", "value"))

        if row["flg_Course1_S3"]:
            sc += 15
            tags.append(("コース1×S3", "value"))
        if row["flg_3Idx_FCB"]:
            sc += 40
            tags.append(("🎯F×コ×血3位内", "golden"))
        if row["flg_3Idx_FSC"]:
            sc += 25
            tags.append(("🎯F×坂調×コ3位内", "value"))
        if row["flg_Shiba_S3_Fup3"]:
            sc += 40
            tags.append(("🌿芝S3×Fup3", "golden"))

        if row["flg_FUP2_Keizoku_Pop1"]:
            sc += 65
            tags.append(("🟣FUP2継続×1人気", "fup"))
        elif row["flg_FUP2_Keizoku"]:
            sc += 60
            tags.append(("🟣FUP2継続・上級", "fup"))

        if row["flg_FUP2_Ten"]:
            sc += 20
            tags.append(("🟣FUP2テン乗り", "fup"))
        if row["flg_Graded_F66_Ten"]:
            sc += 15
            tags.append(("重賞F66×テン乗り", "fup"))

        if row["flg_Dirt_GoldLead"]:
            sc += 55
            tags.append(("🏆ダ黄金先行", "golden"))
        if row["flg_ARM1_Fup67"] and not (row["flg_AT_Tier1"] or row["flg_AT_Tier2"]):
            sc += 35
            tags.append(("✨ARM1×Fup6-7", "golden"))

        # 7. 印（C, N, Z, M, F, Y, D + 任意）
        for m_ch in row["印リスト"]:
            if m_ch in MARK_SPECS:
                lbl, pts, kind, _ = MARK_SPECS[m_ch]
                sc += pts
                tags.append((lbl, kind))
            else:
                sc += 10
                tags.append((f"印{m_ch}", "warn"))

        # 8. 調教バッジ＆加点
        lap = row["坂路ラップ型"]
        if lap == "A3":
            sc += 20
            tags.append(("⚡坂路A3(11s加速)", "train-acc"))
        elif lap == "A2":
            sc += 15
            tags.append(("🔥坂路A2(12s加速)", "train-acc"))
        elif lap == "A1":
            sc += 10
            tags.append(("✨坂路A1(終12s加速)", "train-acc"))
        elif lap in ("B3", "B2", "B1"):
            tags.append((f"坂路{lap}(減速)", "train-dec"))

        if row["坂路完全加速"]:
            sc += 8
            tags.append(("🚀4F完全加速", "train-acc"))
        if row["flg_調教C"]:
            sc += 35
            tags.append(("✨調教C(土日坂路+水木W)", "train-c"))

        t_matches = match_trainer_training_rule(row)
        trainer_match_list.append(" / ".join(t_matches))
        if t_matches:
            sc += 25
            for tm in t_matches:
                tags.append((f"🎯厩舎合致:{tm}", "train-match"))

        if row["flg_調前日"]:
            tags.append(("📅調前日", "prevday"))

        # 9. PDF S・Fバランス攻略
        if row["flg_SF_SHigh_F1_68"]:
            sc += 25
            tags.append(("📈S高×F1(68+)", "golden"))
        elif row["flg_SF_SLow_F70"]:
            sc += 15
            tags.append(("📈S低×F70+", "value"))
        elif row["flg_SF_BothHigh"]:
            sc += 15
            tags.append(("📈両高×SF上位", "value"))

        if row["flg_SF_BothLow"]:
            sc -= 15
            tags.append(("⚠️両低水準割引(-15)", "down"))

        if row["同馬番騎手"]:
            sc += 3
            tags.append(("同馬番騎手", "same"))
        if row["flg_SpecialTrainer"] and not t_matches:
            sc += 5
            tags.append(("特選厩舎", "trainer"))
        if row["flg_TrackChange"] and sc >= 25:
            tags.append((f"替:{row['芝ダート変わり']}", "warn"))

        # 10. 各主要指数の順位基礎点
        if row["F指数順位"] == 1:
            sc += 15
        elif row["F指数順位"] in (2, 3):
            sc += 8
        if row["S指数順位"] == 1:
            sc += 8
        if row["ARMS指数順位"] == 1:
            sc += 15
        elif row["ARMS指数順位"] in (2, 3):
            sc += 5
        if row["TUA指数順位"] == 1:
            sc += 15
        elif row["TUA指数順位"] in (2, 3):
            sc += 5
        if row["Fup2指数順位"] == 1:
            sc += 15

        if sc >= 90:
            tier = "🔥 S狙い目（軸）"
        elif sc >= 55:
            tier = "🎯 A狙い目（本線）"
        elif sc >= 25:
            tier = "⚪ B抑え"
        else:
            tier = "💤 見送り"

        scores.append(sc)
        tags_list.append(tags)
        tiers.append(tier)

    df["動的スコア"] = scores
    df["根拠タグ"] = tags_list
    df["狙い目区分"] = tiers
    df["厩舎調教合致"] = trainer_match_list
    df["flg_厩舎調教合致"] = df["厩舎調教合致"] != ""
    df["flg_SireGolden"] = sire_gold_list
    df["flg_SireGolden_Course"] = sire_course_list
    df["flg_SireGolden_Venue"] = sire_venue_list
    df["種牡馬黄金条件"] = sire_memo_list

    # =====================================================
    # 黄金穴馬アラート（人気薄の逆転パターン＋Tier2穴）
    # =====================================================
    hole_flags, hole_patterns_list = [], []
    hole_arms_flags, hole_nige_flags, hole_short_flags, hole_fup_flags, hole_mark_flags = [], [], [], [], []

    for idx_r, row in enumerate(df.to_dict("records")):
        pop_v = row["単勝人気順位"]
        is_pop9plus = pd.notna(pop_v) and pop_v >= 9
        is_pop5plus = pd.notna(pop_v) and pop_v >= 5
        h_pats = []
        f_arms = f_nige = f_short = f_fup = f_mark = False

        if is_pop5plus:
            if row["flg_AT_Tier2"]:
                h_pats.append("Tier2:AT×Fup穴特化(単回123%)")
                f_fup = True
            if row["flg_ARMS120_TUA190"]:
                h_pats.append("5人気以下×ARMS120×TUA190(単回112%)")
                f_arms = True

        if is_pop9plus:
            is_nige = row["前走脚質"] == "逃"
            is_nige_sen = row["前走脚質"] in ("逃", "先")
            is_short = pd.notna(row["距離差"]) and row["距離差"] < 0
            is_big_short = pd.notna(row["距離差"]) and row["距離差"] <= -400
            is_rest12 = pd.notna(row["間隔_num"]) and row["間隔_num"] >= 12
            is_shiba = row["トラック"] == "芝"

            if row["動的スコア"] >= 25 and is_nige:
                h_pats.append("スコア25+×前走逃(単回178%)")
                f_nige = True
            if row["flg_ARMS120"] and is_nige_sen:
                h_pats.append("ARMS120+×前走逃先(単回168%)")
                f_arms = True
            if is_rest12 and is_short:
                h_pats.append("休み12週+×短縮(単回148%)")
                f_short = True
            if row["flg_ARMS120"] and row["騎手区分"] == "テン乗り":
                h_pats.append("ARMS120+×テン乗り(単回141%)")
                f_arms = True
            if row["flg_ARMS120"] and (not row["flg_TrackChange"]):
                h_pats.append("ARMS120+×芝ダ継続(単回135%)")
                f_arms = True
            if is_big_short and is_shiba:
                h_pats.append("大幅短縮-400×芝(単回126%)")
                f_short = True
            if is_nige and pd.notna(row["Fup2指数順位"]) and row["Fup2指数順位"] <= 3:
                h_pats.append("前走逃×Fup2上位(単回124%)")
                f_nige = True
            if row["Fup2指数順位"] == 1 and is_shiba:
                h_pats.append("Fup2 1位×芝(単回123%)")
                f_fup = True
            if is_nige and is_shiba:
                h_pats.append("前走逃×芝(単回120%)")
                f_nige = True
            if row["flg_Mark_Any"] or row["flg_調教C"]:
                m_labels = [MARK_SPECS[m][3] for m in row["印リスト"] if m in MARK_SPECS]
                if row["flg_調教C"]:
                    m_labels.append("調教C")
                h_pats.append("・".join(m_labels))
                f_mark = True

        is_gold_hole = len(h_pats) > 0
        hole_flags.append(is_gold_hole)
        hole_patterns_list.append(h_pats)
        hole_arms_flags.append(f_arms)
        hole_nige_flags.append(f_nige)
        hole_short_flags.append(f_short)
        hole_fup_flags.append(f_fup)
        hole_mark_flags.append(f_mark)

        if is_gold_hole:
            df.at[idx_r, "根拠タグ"] = [("🌋黄金穴馬アラート", "hole")] + df.at[idx_r, "根拠タグ"]

    df["flg_GoldHole"] = hole_flags
    df["穴馬パターン"] = hole_patterns_list
    df["穴馬情報"] = [" / ".join(p) if p else "" for p in hole_patterns_list]
    df["flg_Hole_ARMS"] = hole_arms_flags
    df["flg_Hole_Nige"] = hole_nige_flags
    df["flg_Hole_Short"] = hole_short_flags
    df["flg_Hole_Fup"] = hole_fup_flags
    df["flg_Hole_Mark"] = hole_mark_flags

    return df


def judge_race_rating(rdf: pd.DataFrame):
    has_f72 = bool(rdf["flg_F72"].any())
    has_sire_gold = bool(rdf["flg_SireGolden"].any())
    f_gap = rdf["F断層"].iloc[0] if len(rdf) else np.nan
    is_mixed = bool(rdf["flg_MixedRace"].iloc[0]) if len(rdf) else False
    sd_rank = rdf["SD信頼度ランク"].iloc[0] if len(rdf) else "B級（標準戦）"
    f_sd = rdf["F_SD"].iloc[0] if len(rdf) else np.nan
    a_sd = rdf["ARMS_SD"].iloc[0] if len(rdf) else np.nan
    is_fl_ah = bool(rdf["flg_F低_ARMS高"].iloc[0]) if len(rdf) else False

    has_strong_axis = bool(
        (
            rdf["flg_SireGolden"]
            | rdf["flg_Mark_N"]
            | rdf["flg_FUP2_Keizoku_Pop1"]
            | rdf["flg_Mixed_F1_Fup1_ARM3"]
            | rdf["flg_AT_Tier1"]
            | rdf["flg_Formula1_VenueMidShort"]
            | rdf["flg_Formula2_UpperMidShort"]
            | rdf["flg_SD_S"]
            | (
                (rdf["F指数"] >= 66)
                & (
                    (rdf["前走相手次走馬券内"] >= 3)
                    | (rdf["前走相手次走掲示板"] >= 5)
                    | rdf["flg_F1_Course"]
                    | rdf["flg_Dirt_F1_TUA3"]
                    | rdf["flg_FUP2_Keizoku"]
                )
            )
        ).any()
    )
    max_score = int(rdf["動的スコア"].max()) if len(rdf) else 0

    if has_f72 or has_strong_axis or (pd.notna(f_gap) and f_gap >= 5.2):
        rating = "S級（勝負）"
    elif max_score >= 70 or sd_rank.startswith("A級"):
        rating = "A級（狙い目）"
    elif pd.notna(f_gap) and f_gap <= 1.0 and max_score < 55:
        rating = "C級（見送り）"
    else:
        rating = "B級（標準）"

    mix_tag = "混在戦" if is_mixed else "集中戦"
    mode = f"モードA（F≧65主役/{mix_tag}）" if (rdf["F指数"] >= 65).any() else f"モードB（期待値軸/{mix_tag}）"
    if has_sire_gold:
        mode += "・🐎種牡馬優先"

    sd_part = f"SD信頼:{sd_rank.split('（')[0]}(F{f_sd:.1f}/ARM{a_sd:.1f})" if (pd.notna(f_sd) and pd.notna(a_sd)) else f"SD信頼:{sd_rank.split('（')[0]}"
    if is_fl_ah:
        sd_part += "⚡ARMS突出"

    if pd.notna(f_gap) and f_gap >= 5.2:
        gap_txt = f"👑断層あり(F差{f_gap:.1f}pt) ｜ {sd_part}"
    elif pd.notna(f_gap) and f_gap <= 1.0:
        gap_txt = f"⚠️大混戦(F差{f_gap:.1f}pt) ｜ {sd_part}"
    elif pd.notna(f_gap):
        gap_txt = f"F差{f_gap:.1f}pt ｜ {sd_part}"
    else:
        gap_txt = f"F差- ｜ {sd_part}"

    s_lv = rdf["S水準"].iloc[0] if len(rdf) else ""
    f_lv = rdf["F水準"].iloc[0] if len(rdf) else ""
    s_m = rdf["S上位3平均"].iloc[0] if len(rdf) else np.nan
    f_m = rdf["F上位3平均"].iloc[0] if len(rdf) else np.nan

    if s_lv and f_lv:
        if s_lv == "低" and f_lv == "低":
            guide = "⚠️両低(上位割引)"
        elif s_lv == "高" and f_lv == "高":
            guide = "🔥両高(両上位軸)"
        elif s_lv == "低":
            guide = "➔F上位重視(F68+)"
        elif f_lv == "低":
            guide = "➔S上位重視(S60+)"
        elif s_lv == "高":
            guide = "➔S高×F1(F68+)強"
        else:
            guide = "標準戦"
        bal_txt = f"PDF水準: S{s_lv}({s_m})/F{f_lv}({f_m}) {guide}"
    else:
        bal_txt = f"S上位平{s_m}/F上位平{f_m}(未勝利・新馬等)"

    return rating, mode, gap_txt, bal_txt


def render_badges_html(tags) -> str:
    if not tags:
        return '<span class="badge badge-muted">特記なし</span>'
    return "".join(f'<span class="badge badge-{kind}">{text}</span>' for text, kind in tags)


def build_horse_card_html(row: dict) -> str:
    card_cls = "horse-card"
    if row["flg_GoldHole"]:
        card_cls += " horse-card-bomb"
    elif row["動的スコア"] >= 90 or row["flg_SireGolden"]:
        card_cls += " horse-card-top"
    elif row["動的スコア"] >= 55:
        card_cls += " horse-card-hole"
    elif row["動的スコア"] < 25:
        card_cls += " horse-card-low"

    umaban_txt = fmt_rank(row["馬番"])
    pop_txt = f"{int(row['単勝人気順位'])}人気" if pd.notna(row["単勝人気順位"]) else "人気-"
    res_txt = ""
    if row.get("結果着順"):
        pay_s = f"/単{int(row['単勝配当_num'])}円" if row.get("単勝配当_num", 0) > 0 else ""
        res_txt = f" ｜ 結果:{row['結果着順']}着{pay_s}"
    b_txt = " [B]" if row["ブリンカー(B)"] else ""
    badges_html = render_badges_html(row["根拠タグ"])
    trainer_note = f"（{row['特選厩舎メモ']}）" if row["特選厩舎メモ"] else ""
    dist_diff_txt = f"{int(row['距離差']):+d}m" if pd.notna(row["距離差"]) else "-"

    parts = [
        f'<div class="{card_cls}">',
        '<div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:4px;">',
        f'<div style="font-size:0.98rem; font-weight:700; color:#111;">{umaban_txt}番 {row["馬名"]}{b_txt} '
        f'<span style="font-size:0.82rem; color:#444; font-weight:500;">（{pop_txt}｜{row["騎手"]}[{row["騎手区分"]}]｜{row["調教師"]}{trainer_note}{res_txt}）</span></div>',
        f'<div style="font-weight:700; font-size:0.88rem; color:#111;">{row["狙い目区分"]}（{row["動的スコア"]}pt）</div>',
        '</div>',
        f'<div style="margin-top:4px;">{badges_html}</div>',
    ]

    if row["flg_GoldHole"]:
        parts.append(f'<div class="hole-box">🌋 高期待値・黄金穴馬アラート：{row["穴馬情報"]}</div>')

    if row["調教サマリー"]:
        parts.append(f'<div class="train-box">🐎 <b>調教:</b> {row["調教サマリー"]}</div>')

    parts.append(
        f'<div style="margin-top:5px; font-size:0.81rem; color:#222;">'
        f'<b>F:</b>{fmt_val(row["F指数"])}({fmt_rank(row["F指数順位"])}位/{row["F3要件評価"]}) ｜ '
        f'<b>S:</b>{fmt_val(row["S指数"])}({fmt_rank(row["S指数順位"])}位) ｜ '
        f'<b>ARM:</b>{fmt_val(row["ARMS指数"])}({fmt_rank(row["ARMS指数順位"])}位) ｜ '
        f'<b>TUA:</b>{fmt_val(row["TUA指数"])}({fmt_rank(row["TUA指数順位"])}位) ｜ '
        f'<b>Fup2:</b>{fmt_val(row["Fup2指数"])}({fmt_rank(row["Fup2指数順位"])}位)'
        f'</div>'
    )
    parts.append(
        f'<div style="margin-top:3px; font-size:0.77rem; color:#444;">'
        f'父:{row["種牡馬"]} ｜ {row["芝ダート変わり"]} ｜ 距離差:{dist_diff_txt} ｜ 脚質:{row["前走脚質"]} ｜ 前走:{row["前走着順"]} ｜ 間隔:{row["間隔"]} ｜ {row["前走騎手・今走騎手"]}'
        f'</div>'
    )
    parts.append('</div>')
    return "".join(parts)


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
# 6. サイドバー：CSV選択（開催日付降順＆毎回最新CSV自動選択）
# =========================================================
repo_merged, repo_hanro, repo_wood = find_repo_csv_files()

with st.sidebar:
    st.header("📂 データ読み込み")

    source_options = []
    if repo_merged:
        source_options.append("GitHub内CSV（記憶ファイル）")
    source_options.append("手動アップロードCSV")

    def _on_source_change():
        for k in ("sel_venue", "sel_race", "pills_sel_venue", "pills_sel_race", "radio_sel_venue", "radio_sel_race"):
            st.session_state.pop(k, None)

    source_mode = st.radio(
        "読み込み元",
        source_options,
        index=0,
        key="csv_source_mode",
        on_change=_on_source_change,
    )

    selected_repo_path = None
    if repo_merged:
        repo_names = [p.name for p in repo_merged]
        newest_name = repo_names[0]
        if (
            st.session_state.get("_latest_repo_csv") != newest_name
            or st.session_state.get("repo_csv_selectbox") not in repo_names
        ):
            st.session_state["_latest_repo_csv"] = newest_name
            st.session_state["repo_csv_selectbox"] = newest_name

        picked_name = st.selectbox(
            "GitHub内 統合CSV一覧（新しい順）",
            repo_names,
            index=0,
            key="repo_csv_selectbox",
            on_change=_on_source_change,
        )
        selected_repo_path = next(p for p in repo_merged if p.name == picked_name)

    def _on_upload_change():
        st.session_state["csv_source_mode"] = "手動アップロードCSV"
        _on_source_change()

    uploaded = st.file_uploader(
        "統合CSV 手動アップロード",
        type=["csv"],
        key="manual_merged_uploader",
        on_change=_on_upload_change,
    )

    st.subheader("🐎 調教CSV（自動読込＋手動上書き）")
    up_hanro = st.file_uploader("出馬表_坂路.csv（任意・上書き用）", type=["csv"], key="manual_hanro_uploader")
    up_wood = st.file_uploader("出馬表_ウッド.csv（任意・上書き用）", type=["csv"], key="manual_wood_uploader")

csv_bytes = None
active_source = ""
if source_mode == "手動アップロードCSV" and uploaded is not None:
    csv_bytes = uploaded.getvalue()
    active_source = f"手動: {uploaded.name}"
elif selected_repo_path is not None:
    csv_bytes = selected_repo_path.read_bytes()
    active_source = f"GitHub: {selected_repo_path.name}"
elif uploaded is not None:
    csv_bytes = uploaded.getvalue()
    active_source = f"手動: {uploaded.name}"

if csv_bytes is None:
    st.info("GitHubに統合CSVを置くか、左側のサイドバーからCSVをアップロードしてください。")
    st.stop()

hanro_bytes = up_hanro.getvalue() if up_hanro is not None else (repo_hanro[0].read_bytes() if repo_hanro else b"")
hanro_src = f"手動:{up_hanro.name}" if up_hanro is not None else (f"GitHub:{repo_hanro[0].name}" if repo_hanro else "なし")

wood_bytes = up_wood.getvalue() if up_wood is not None else (repo_wood[0].read_bytes() if repo_wood else b"")
wood_src = f"手動:{up_wood.name}" if up_wood is not None else (f"GitHub:{repo_wood[0].name}" if repo_wood else "なし")

try:
    raw_df = load_csv_auto(csv_bytes)
    date_col_name = "日付" if "日付" in raw_df.columns else next((c for c in raw_df.columns if "日付" in c), "")
    date_series = raw_df[date_col_name].apply(parse_ymd) if date_col_name else pd.Series([""] * len(raw_df))
    all_dates = sorted([d for d in date_series.unique().tolist() if d], reverse=True)
    selected_date = all_dates[0] if all_dates else ""

    if len(all_dates) > 1:
        with st.sidebar:
            selected_date = st.selectbox(
                "📅 対象開催日（最新自動選択）",
                all_dates,
                index=0,
                format_func=format_display_date,
                key=f"date_select_{active_source}",
                on_change=_on_source_change,
            )
        raw_df = raw_df[date_series == selected_date].copy()

    train_map, train_meta = parse_training_data(hanro_bytes, wood_bytes, selected_date)
    df = analyze_dataframe(raw_df, train_map)

    disp_date = format_display_date(selected_date)
    st.sidebar.success(f"📅 開催日: {disp_date}\n\n統合CSV: {active_source}\n\n坂路: {hanro_src} ｜ ウッド: {wood_src}")
    if (train_meta["has_hanro"] or train_meta["has_wood"]) and not train_meta["has_prev_weekend"]:
        st.sidebar.caption("※前週土日データがCSVに含まれていないため、調教C（土日坂路＋水木W）は未検出です。TARGET出力期間を10日以上にすると自動判定されます。")
except Exception as e:
    st.error(f"CSVの読み込み・解析に失敗しました: {e}")
    st.stop()

# =========================================================
# 7. 最上部ヘッダー（選択中の日付・ファイル名を常に表示）
# =========================================================
st.markdown(
    f'<div class="app-header">🏇 競馬 V2.5｜種牡馬黄金優先＆SD信頼度・調教アナライザー'
    f'<span class="app-date-pill">📅 {disp_date}</span>'
    f'<span class="app-sub">読込中: <b>{active_source}</b>（{df["場所R"].nunique()}R / {len(df)}頭）</span>'
    f'</div>',
    unsafe_allow_html=True,
)

# =========================================================
# 8. サイドバー：チェックBOXフィルタ（種牡馬黄金＋SD信頼度＋排他4階層＋5大公式＋調教＋穴馬）
# =========================================================
with st.sidebar:
    st.divider()
    st.header("🧬 種牡馬黄金条件（最優先）フィルタ")
    sire_filters = {
        "👑 種牡馬黄金条件すべて（全17パターン・勝29%/単回230%）": "flg_SireGolden",
        "💎 種牡馬×コース距離7パターン（勝29%/単回351%）": "flg_SireGolden_Course",
        "🎯 種牡馬×開催場10パターン（勝29%/単回185%）": "flg_SireGolden_Venue",
    }
    selected_filter_cols = [col for label, col in sire_filters.items() if st.checkbox(label, value=False)]

    st.divider()
    st.header("📐 SD信頼度（標準偏差）フィルタ")
    sd_filters = {
        "👑 SD信頼度 S級・A級（勝負レース）のみ": "flg_SD_SA",
        "👑 SD信頼度 S級（超信頼・軸鉄板）のみ": "flg_SD_S",
        "⚡ F低SD × ARMS高SD（ARMS1位逆転軸）": "flg_SD_ARMS1_Reversal",
    }
    selected_filter_cols += [col for label, col in sd_filters.items() if st.checkbox(label, value=False)]

    st.divider()
    st.header("👑 排他4階層＆混在特効フィルタ")
    at_filters = {
        "👑 Tier1: AT×FS5×Fup完全合致（勝20%・複48%）": "flg_AT_Tier1",
        "💣 Tier2: AT×Fup穴特化（単回122.9%・FS6位以下）": "flg_AT_Tier2",
        "🎯 Tier3: AT×FS5安定本線（勝15%・複41%）": "flg_AT_Tier3",
        "💎 AT×Fup全体（Tier1 + Tier2）": "flg_AT_Fup_All",
        "👑 混在最強軸: F1×Fup1×ARM3（勝率35.2%）": "flg_Mixed_F1_Fup1_ARM3",
        "🎯 F1位 × Fup2 1位（勝率30.8%・単回86%）": "flg_F1_Fup1",
        "💎 ARMS120+ × TUA190+（単回99.0%）": "flg_ARMS120_TUA190",
    }
    selected_filter_cols += [col for label, col in at_filters.items() if st.checkbox(label, value=False)]

    st.divider()
    st.header("🏆 5大必勝公式（場所・距離・クラス別）")
    formula_filters = {
        "🏆 公式① 中京・小倉・東京×中短縮×AT×Fup（単回172%）": "flg_Formula1_VenueMidShort",
        "🏆 公式② 3勝・OP・重賞×中短縮×AT×Fup（単回172%）": "flg_Formula2_UpperMidShort",
        "🏆 公式③ 阪神・福島×坂路調1-3×ARM120（単回133%）": "flg_Formula3_HanshinFukushimaSakaro",
        "🏆 公式④ 中京・小倉・東京×同馬番×AT×Fup（単回123%）": "flg_Formula4_VenueSameJockey",
        "🏆 公式⑤ 未勝利・マイル×テン乗り（単回113%）": "flg_Formula5_MisenMileTen",
        "🎯 中山×テン乗り×(AT×Fup or ARM120)（単回104%）": "flg_Nakayama_Ten_Boost",
    }
    selected_filter_cols += [col for label, col in formula_filters.items() if st.checkbox(label, value=False)]

    st.divider()
    st.header("🐎 調教クイックフィルタ")
    train_filters = {
        "⚡ 坂路加速すべて（A1 / A2 / A3）": "flg_Sakaro_Acc",
        "⚡ 坂路 A3（終い11秒台加速）": "flg_Sakaro_A3",
        "🔥 坂路 A2（終い2F 12秒台加速）": "flg_Sakaro_A2",
        "✨ 坂路 A1（終いのみ12秒台加速）": "flg_Sakaro_A1",
        "🚀 坂路 4F完全加速": "坂路完全加速",
        "✨ 調教C（前週土日坂路60s以下＋水木W70s以下）": "flg_調教C",
        "🎯 狙い目調教師の調教条件に合致": "flg_厩舎調教合致",
        "📅 開催前日調教あり（調前日）": "flg_調前日",
    }
    selected_filter_cols += [col for label, col in train_filters.items() if st.checkbox(label, value=False)]

    st.divider()
    st.header("🌋 穴馬クイックフィルタ")
    hole_filters = {
        "🌋 黄金穴馬すべて（5人気以下爆穴＋9人気以下）": "flg_GoldHole",
        "💰 穴×ARMS120+ / ARMS・TUA上位": "flg_Hole_ARMS",
        "🏃 穴×前走逃げ（スコア25+/Fup上位/芝）": "flg_Hole_Nige",
        "✂️ 穴×距離短縮（休み12週+/大幅短縮芝）": "flg_Hole_Short",
        "🌿 穴×Tier2 / Fup2 1位×芝": "flg_Hole_Fup",
        "📌 穴×印（N/C/M/Z/F/Y/D）": "flg_Hole_Mark",
    }
    selected_filter_cols += [col for label, col in hole_filters.items() if st.checkbox(label, value=False)]

    st.divider()
    st.header("🔍 本線・狙い目クイックフィルタ")
    only_targets = st.checkbox("🔥 狙い目（S/A区分・55pt以上）のみ表示", value=False)

    f_filters = {
        "📌 印すべて（N/C/M/Z/F/Y/D）": "flg_Mark_Any",
        "💎 印 F（ARMS×FUP）": "flg_Mark_F",
        "🏠 印 Y（吉岡厩舎狙い目）": "flg_Mark_Y",
        "🏜️ 印 D（ダートで食う）": "flg_Mark_D",
        "🔥 F指数 72以上（鉄板級）": "flg_F72",
        "🟣 FINISH-UP2 継続・上級（3勝〜G1/前2-5着）": "flg_FUP2_Keizoku",
        "🟣 FINISH-UP2 テン乗り（未〜3勝/1着・福新小除）": "flg_FUP2_Ten",
        "🏆 ダート黄金先行（S1×6〜8枠×480kg〜）": "flg_Dirt_GoldLead",
        "🌿 芝 × S1〜3 × Fup2 1〜3": "flg_Shiba_S3_Fup3",
        "🚀 ダート F1位 × TUA1〜3位": "flg_Dirt_F1_TUA3",
        "🎯 F1位 × コース連1〜3位": "flg_F1_Course",
        "🎯 F1位 × 血統連1〜3位": "flg_F1_Blood",
        "📈 PDF: S高水準 × F1位(68+)": "flg_SF_SHigh_F1_68",
        "⚠️ PDF: 両低水準・割引対象": "flg_SF_BothLow",
        "🏠 特選30厩舎": "flg_SpecialTrainer",
    }
    selected_filter_cols += [col for label, col in f_filters.items() if st.checkbox(label, value=False)]
    filter_mode = st.radio("複数チェック時の条件", ["いずれか（OR）", "すべて（AND）"], horizontal=True)

filtered_all = df.copy()
if only_targets:
    filtered_all = filtered_all[filtered_all["動的スコア"] >= 55]

if selected_filter_cols:
    mask = (
        filtered_all[selected_filter_cols].any(axis=1)
        if filter_mode.startswith("いずれか")
        else filtered_all[selected_filter_cols].all(axis=1)
    )
    filtered_all = filtered_all[mask]

# =========================================================
# 9. タブ切り替え：レース別 / 全R狙い目＆調教 / 馬券パック
# =========================================================
tab_race, tab_all, tab_pack = st.tabs(["📊 レース別", "🎯 全R狙い目＆調教", "🎫 馬券パック"])

with tab_race:
    all_races = sorted(df["場所R"].dropna().unique().tolist(), key=extract_race_sort_key)
    venues = []
    for r_name in all_races:
        v = re.sub(r"\d+", "", r_name)
        if v not in venues:
            venues.append(v)

    if len(venues) > 1:
        selected_venue = mobile_chip_selector("開催場", venues, "sel_venue")
        venue_races = [r for r in all_races if re.sub(r"\d+", "", r) == selected_venue]
    else:
        venue_races = all_races

    selected_race = mobile_chip_selector("対象レース", venue_races, "sel_race")

    rdf = df[df["場所R"] == selected_race].sort_values("馬番").copy()
    rating, mode, gap_txt, bal_txt = judge_race_rating(rdf)
    target_cnt = int((rdf["動的スコア"] >= 55).sum())
    sire_cnt = int(rdf["flg_SireGolden"].sum())
    hole_cnt = int(rdf["flg_GoldHole"].sum())
    mark_cnt = int(rdf["flg_Mark_Any"].sum())
    acc_cnt = int(rdf["flg_Sakaro_Acc"].sum())
    tmatch_cnt = int(rdf["flg_厩舎調教合致"].sum())

    summary_html = "".join([
        '<div class="race-summary">',
        f'<div class="race-summary-title">{selected_race}｜{rdf["レースクラス"].iloc[0]}｜{rdf["距離"].iloc[0]}（{rdf["日付表示"].iloc[0]}）</div>',
        '<div class="race-kpi-row">',
        f'<span>評価: <b>{rating}</b></span>',
        f'<span><b>{mode}</b></span>',
        f'<span>{gap_txt}</span>',
        f'<span>狙い目: <b>{target_cnt}/{len(rdf)}頭</b></span>',
        f'<span>🧬種牡馬黄金: <b>{sire_cnt}</b></span>',
        f'<span>📌印: <b>{mark_cnt}</b></span>',
        f'<span>⚡坂加速: <b>{acc_cnt}</b></span>',
        f'<span>🎯厩舎合致: <b>{tmatch_cnt}</b></span>',
        f'<span>🌋黄金穴: <b>{hole_cnt}</b></span>',
        f'<span>{bal_txt}</span>',
        '</div></div>',
    ])
    st.markdown(summary_html, unsafe_allow_html=True)

    sort_opt = st.radio("並び順", ["スコア順", "馬番順", "黄金穴馬優先"], horizontal=True, label_visibility="collapsed")
    if sort_opt == "スコア順":
        card_df = rdf.sort_values(["flg_SireGolden", "動的スコア", "F指数"], ascending=[False, False, False])
    elif sort_opt == "黄金穴馬優先":
        card_df = rdf.sort_values(["flg_GoldHole", "flg_SireGolden", "動的スコア"], ascending=[False, False, False])
    else:
        card_df = rdf

    if selected_filter_cols or only_targets:
        valid_umaban = set(filtered_all[filtered_all["場所R"] == selected_race]["馬番"].tolist())
        card_df = card_df[card_df["馬番"].isin(valid_umaban)]
        st.caption(f"※フィルタ適用中（表示: {len(card_df)}頭）")

    for row in card_df.to_dict("records"):
        st.markdown(build_horse_card_html(row), unsafe_allow_html=True)

    with st.expander("📋 全11指数＆調教・SD・種牡馬一覧表を開く", expanded=False):
        table_cols = [
            "馬番", "馬名", "種牡馬", "種牡馬黄金条件", "印_norm", "狙い目区分", "動的スコア", "単勝人気順位",
            "SD信頼度ランク", "F_SD", "ARMS_SD",
            "坂路ラップ型", "坂路4F", "坂路L1", "ウッド5F", "ウッドL1", "厩舎調教合致", "flg_調前日",
            "穴馬情報", "騎手", "騎手区分",
            "F指数", "F指数順位", "S指数", "S指数順位", "ARMS指数", "ARMS指数順位",
            "TUA指数", "TUA指数順位", "Fup2指数", "Fup2指数順位",
            "坂路調指数", "坂路調順位", "坂路血指数", "坂路血順位",
            "時計血指数", "時計血順位", "コース連指数", "コース連順位",
            "血統連指数", "血統連順位", "バランス指数", "バランス順位",
            "前走着順", "前走脚質", "距離差", "間隔", "芝ダート変わり", "結果着順",
        ]
        rank_cols = [c for c in table_cols if c.endswith("順位") and c != "単勝人気順位"]
        styled = rdf[table_cols].rename(columns={"印_norm": "印", "flg_調前日": "調前日"}).style.map(style_rank_cell, subset=rank_cols)
        st.dataframe(styled, use_container_width=True, hide_index=True)

with tab_all:
    sire_total = int(filtered_all["flg_SireGolden"].sum())
    hole_total = int(filtered_all["flg_GoldHole"].sum())
    mark_total = int(filtered_all["flg_Mark_Any"].sum())
    tmatch_total = int(filtered_all["flg_厩舎調教合致"].sum())
    st.markdown(f"**🎯 全レース該当馬一覧（{disp_date}｜{len(filtered_all)}頭｜🧬種牡馬黄金 {sire_total}｜📌印 {mark_total}｜🎯厩舎合致 {tmatch_total}｜🌋黄金穴 {hole_total}）**")
    if len(filtered_all) == 0:
        st.warning("現在のフィルタ条件に該当する馬がいません。サイドバーのチェックを調整してください。")
    else:
        summary_df = filtered_all.sort_values(["flg_SireGolden", "flg_GoldHole", "動的スコア", "F指数"], ascending=[False, False, False, False]).copy()
        summary_df["根拠"] = summary_df["根拠タグ"].apply(lambda ts: " / ".join([t[0] for t in ts]))
        show_cols = [
            "場所R", "SD信頼度ランク", "レースクラス", "距離", "馬番", "馬名", "種牡馬", "種牡馬黄金条件", "印_norm", "単勝人気順位",
            "狙い目区分", "動的スコア", "F_SD", "ARMS_SD", "坂路ラップ型", "坂路4F", "ウッド5F",
            "厩舎調教合致", "flg_調前日", "穴馬情報", "根拠", "F指数", "F指数順位", "ARMS指数", "ARMS指数順位", "TUA指数", "TUA指数順位",
        ]
        st.dataframe(
            summary_df[show_cols].rename(columns={"印_norm": "印", "flg_調前日": "調前日"}),
            use_container_width=True,
            hide_index=True,
        )

with tab_pack:
    st.markdown(f"**🎫 {selected_race}（{disp_date}）ハイブリッド馬券パック（V2.5・種牡馬黄金最優先＆SD信頼度実装）**")
    rdf_sorted = rdf.sort_values(["flg_SireGolden", "動的スコア", "F指数"], ascending=[False, False, False])
    st.info(f"**{rating}** ｜ **{mode}** ｜ {gap_txt} ｜ {bal_txt}")

    sd_rk_now = rdf["SD信頼度ランク"].iloc[0] if len(rdf) else ""
    if rating.startswith("C級") or sd_rk_now.startswith(("C級", "D級")):
        st.warning("⚠️ 混戦・低信頼（SD信頼度C/D級または断層なし）のため、資金を抑えるか手広め・穴流し推奨です。")

    # 1列目（本命軸）：種牡馬黄金条件該当馬がいれば最優先で1列目に据える
    if rdf_sorted["flg_SireGolden"].any():
        axis = rdf_sorted[rdf_sorted["flg_SireGolden"]].head(1)
    else:
        axis_pool = rdf_sorted[~rdf_sorted["flg_AT_Tier2"]]
        axis = axis_pool.head(1) if len(axis_pool) > 0 else rdf_sorted.head(1)
    used_uma = set(axis["馬番"].tolist())

    # 2列目（本線相手）：他種牡馬黄金 / Tier1 / Tier3 / SD逆転ARMS1位 / 5大公式 / F1-3位 / 印 / 調教合致
    col2_pool = rdf_sorted[(~rdf_sorted["馬番"].isin(used_uma)) & (~rdf_sorted["flg_AT_Tier2"])]
    col2_pick = col2_pool[
        col2_pool["flg_SireGolden"]
        | (col2_pool["動的スコア"] >= 55)
        | col2_pool["flg_AT_Tier1"]
        | col2_pool["flg_AT_Tier3"]
        | col2_pool["flg_SD_ARMS1_Reversal"]
        | col2_pool["flg_Mixed_F1_Fup1_ARM3"]
        | col2_pool["flg_Formula1_VenueMidShort"]
        | col2_pool["flg_Formula2_UpperMidShort"]
        | col2_pool["flg_Formula3_HanshinFukushimaSakaro"]
        | (col2_pool["F指数順位"] <= 3)
        | col2_pool["flg_Mark_Strong"]
        | col2_pool["flg_調教C"]
        | col2_pool["flg_厩舎調教合致"]
        | col2_pool["flg_FUP2_Keizoku"]
    ].head(4)
    used_uma.update(col2_pick["馬番"].tolist())

    # 3列目（ヒモ穴・押さえ）：Tier2 / 黄金穴馬 / Tier4 / 坂路加速 / バランス・血統連1位
    col3_pool = rdf_sorted[~rdf_sorted["馬番"].isin(used_uma)]
    col3_holes = col3_pool[col3_pool["flg_GoldHole"] | col3_pool["flg_AT_Tier2"]]
    col3_others = col3_pool[
        (~col3_pool["flg_GoldHole"])
        & (~col3_pool["flg_AT_Tier2"])
        & (
            col3_pool["flg_AT_Tier4"]
            | (col3_pool["ARMS指数順位"] <= 3)
            | (col3_pool["TUA指数順位"] <= 3)
            | col3_pool["flg_Sakaro_Acc"]
            | (col3_pool["バランス順位"] == 1)
            | (col3_pool["血統連順位"] == 1)
            | (col3_pool["コース連順位"] <= 3)
            | (col3_pool["動的スコア"] >= 25)
        )
    ]
    col3_pick = pd.concat([col3_holes, col3_others], ignore_index=True).head(5)

    bomb_horses = rdf_sorted[rdf_sorted["flg_GoldHole"] | rdf_sorted["flg_AT_Tier2"]]

    p1, p2, p3 = st.columns(3)
    with p1:
        st.markdown("#### ◎ 1列目（本命軸）")
        for r in axis.to_dict("records"):
            warn_s = " ⚠️両低割引" if r["flg_SF_BothLow"] else ""
            s_tag = " [🧬種牡馬黄金]" if r["flg_SireGolden"] else ""
            m_tag = f" [印:{r['印_norm']}]" if r["印_norm"] else ""
            l_tag = f" [{r['坂路ラップ型']}]" if r["坂路ラップ型"] in ("A1", "A2", "A3") else ""
            st.success(f"**{fmt_rank(r['馬番'])}番 {r['馬名']}{s_tag}{m_tag}{l_tag}**（{r['動的スコア']}pt / F:{fmt_val(r['F指数'])} / ARM{fmt_rank(r['ARMS指数順位'])}・TUA{fmt_rank(r['TUA指数順位'])} / {fmt_rank(r['単勝人気順位'])}人気）{warn_s}")
    with p2:
        st.markdown("#### ○▲ 2列目（本線相手）")
        if len(col2_pick) == 0:
            st.write("該当なし")
        for r in col2_pick.to_dict("records"):
            s_tag = " [🧬種牡馬黄金]" if r["flg_SireGolden"] else ""
            m_tag = f" [印:{r['印_norm']}]" if r["印_norm"] else ""
            l_tag = f" [{r['坂路ラップ型']}]" if r["坂路ラップ型"] in ("A1", "A2", "A3") else ""
            st.info(f"**{fmt_rank(r['馬番'])}番 {r['馬名']}{s_tag}{m_tag}{l_tag}**（{r['動的スコア']}pt / F{fmt_rank(r['F指数順位'])}・ARM{fmt_rank(r['ARMS指数順位'])}・TUA{fmt_rank(r['TUA指数順位'])} / {fmt_rank(r['単勝人気順位'])}人気）")
    with p3:
        st.markdown("#### △☆ 3列目（ヒモ穴・押さえ）")
        if len(col3_pick) == 0:
            st.write("該当なし")
        for r in col3_pick.to_dict("records"):
            h_mark = "🌋" if (r["flg_GoldHole"] or r["flg_AT_Tier2"]) else "・"
            m_tag = f" [印:{r['印_norm']}]" if r["印_norm"] else ""
            l_tag = f" [{r['坂路ラップ型']}]" if r["坂路ラップ型"] in ("A1", "A2", "A3") else ""
            st.write(f"{h_mark}**{fmt_rank(r['馬番'])}番 {r['馬名']}{m_tag}{l_tag}**（{r['動的スコア']}pt / ARM{fmt_rank(r['ARMS指数順位'])}・TUA{fmt_rank(r['TUA指数順位'])} / {fmt_rank(r['単勝人気順位'])}人気）")

    st.divider()
    st.markdown("#### 🌋 高期待値・黄金穴馬 特注枠（単勝・ワイド・3連ヒモ推奨）")
    if len(bomb_horses) == 0:
        st.caption("このレースには黄金穴馬（Tier2 / 5人気以下爆穴 / 9人気以下穴パターン）の該当馬はありません。")
    else:
        for r in bomb_horses.to_dict("records"):
            info_txt = r["穴馬情報"] if r["穴馬情報"] else "Tier2:AT×Fup穴特化(単回123%)"
            st.error(
                f"🌋 **{fmt_rank(r['馬番'])}番 {r['馬名']}**（{fmt_rank(r['単勝人気順位'])}人気 / スコア{r['動的スコア']}pt）\n\n"
                f"該当穴パターン：**{info_txt}**"
            )
