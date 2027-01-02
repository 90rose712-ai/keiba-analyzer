import glob
import io
import os
import re
import zipfile
import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(page_title="JRA競馬予想 V3.4.5（リポジトリCSV選択対応・49/51列自動・9年実証調教特注）", page_icon="🏇", layout="wide")

st.markdown("""
<style>
.horse-card-ss   {background:#2d1f0b;border-left:6px solid #ffd700;padding:10px 14px;border-radius:8px;margin-bottom:8px;color:#fff;}
.horse-card-s    {background:#2b1622;border-left:5px solid #ff6b6b;padding:10px 14px;border-radius:8px;margin-bottom:8px;color:#fff;}
.horse-card-cln  {background:#142836;border-left:5px solid #3498db;padding:10px 14px;border-radius:8px;margin-bottom:8px;color:#fff;}
.horse-card-tr   {background:#231934;border-left:5px solid #a371f7;padding:10px 14px;border-radius:8px;margin-bottom:8px;color:#fff;}
.horse-card-top  {background:#162b22;border-left:5px solid #2ecc71;padding:10px 14px;border-radius:8px;margin-bottom:8px;color:#fff;}
.horse-card-hole {background:#2b2316;border-left:5px solid #f39c12;padding:10px 14px;border-radius:8px;margin-bottom:8px;color:#fff;}
.horse-card-low  {background:#1c2128;border-left:5px solid #6e7681;padding:10px 14px;border-radius:8px;margin-bottom:8px;color:#c9d1d9;}
.badge {display:inline-block;padding:2px 7px;margin:2px 3px 2px 0;border-radius:12px;font-size:11px;font-weight:600;background:#30363d;color:#f0f6fc;}
.b-ss   {background:linear-gradient(90deg,#ffd700,#ff8c00);color:#111;font-weight:800;}
.b-s    {background:#c0392b;color:#fff;font-weight:800;}
.b-cln  {background:#1f6feb;color:#fff;font-weight:700;}
.b-tr   {background:#8957e5;color:#fff;font-weight:700;}
.b-excl {background:#4a2323;color:#ffb4b4;border:1px solid #8b3a3a;}
.b-gold {background:#b8860b;color:#fff;}
.b-red  {background:#8b1e1e;color:#fff;}
.b-blue {background:#1f4e78;color:#fff;}
.b-grn  {background:#1e6b3a;color:#fff;}
.b-purp {background:#5a3b8c;color:#fff;}
.idx-r1 {display:inline-block;background:#f1c40f;color:#111;font-weight:800;padding:1px 6px;border-radius:4px;margin:1px 2px;}
.idx-r2 {display:inline-block;background:#2980b9;color:#fff;font-weight:700;padding:1px 6px;border-radius:4px;margin:1px 2px;}
.idx-r3 {display:inline-block;background:#27ae60;color:#fff;font-weight:700;padding:1px 6px;border-radius:4px;margin:1px 2px;}
.idx-ot {display:inline-block;color:#c9d1d9;opacity:0.82;padding:1px 3px;margin:1px 1px;}
.hl-hot {color:#f1c40f;font-weight:700;}
.rank-pill {display:inline-block;background:#21262d;border:1px solid #58a6ff;color:#58a6ff;padding:1px 7px;border-radius:10px;font-size:12px;font-weight:700;margin-right:6px;}
</style>
""", unsafe_allow_html=True)

# =========================================================
# 1. レイアウト定義 & 頭数補正SD基準テーブル（Train 2022-2024実測）
# =========================================================
COLS_OLD_51 = [
    '日付', '場R', 'クラス', '芝ダ', '距離', '馬番', 'ブリンカー', '馬名', '所属記号', '調教師', '騎手',
    '印1', '印2', '印3', '印4',
    'F指数', 'F順', 'S指数', 'S順', 'ARMS指数', 'ARMS順', 'TUA指数', 'TUA順',
    '種牡馬', '前芝ダ', '今芝ダ', '前走脚質', '間隔', '距離差', '前走馬体重', '前走着順', '前走騎手', '結果着順',
    '母父名', '誕生日', '前走着差', '前走上3F順位',
    'Fup2点', 'Fup2順', '坂路調指数', '坂路調順', '坂路血指数', '坂路血順', '時計血指数', '時計血順',
    'コース連指数', 'コース連順', '血統連指数', '血統連順', 'バランス指数', 'バランス順'
]

COLS_NEW_GAS_51 = [
    '日付', '場R', 'クラス', '芝ダ', '距離', '馬番', 'ブリンカー', '馬名', '所属記号', '調教師', '騎手',
    '印1', '印2', '印3', '印4',
    'F指数', 'F順', 'S指数', 'S順', 'ARMS指数', 'ARMS順', 'TUA指数', 'TUA順',
    'Fup2点', 'Fup2順', '坂路調指数', '坂路調順', '坂路血指数', '坂路血順', '時計血指数', '時計血順',
    'コース連指数', 'コース連順', '血統連指数', '血統連順', 'バランス指数', 'バランス順',
    '種牡馬', '前芝ダ', '今芝ダ', '前走脚質', '間隔', '距離差', '前走馬体重', '前走着順', '前走騎手', '結果着順',
    '母父名', '誕生日', '前走着差', '前走上3F順位'
]

F_SD_NORM = {
    8:  (10.6565, 3.8656), 9:  (12.0745, 3.7063), 10: (12.5992, 3.4187),
    11: (13.2187, 3.3182), 12: (13.7702, 3.3351), 13: (14.5478, 3.1182),
    14: (14.9716, 3.1848), 15: (15.9746, 2.6527), 16: (16.3868, 2.6983),
    17: (16.1420, 3.0762), 18: (16.7782, 2.6277),
}

ARMS_SD_NORM = {
    8:  (17.4485, 6.5759), 9:  (18.2844, 6.3055), 10: (19.3842, 5.9903),
    11: (19.8841, 6.0750), 12: (20.5026, 5.9800), 13: (20.9348, 6.0379),
    14: (21.0161, 5.9030), 15: (22.4945, 5.7505), 16: (22.6420, 6.0938),
    17: (21.8458, 6.8043), 18: (23.9978, 6.3421),
}

F_SD_Z_Q40, F_SD_Z_Q60 = 49.17, 53.70
A_SD_Z_Q40, A_SD_Z_Q60 = 47.91, 52.67

TRAINER_BIAS_RULES = {
    '森秀行':   ('A3',    'SOLO', '森秀行×A3'),
    '吉村圭司': ('A3',    'SOLO', '吉村×A3'),
    '松永幹夫': ('A3_W',  'SOLO', '松永幹×A3/W11.4'),
    '大竹正博': ('A3',    'SOLO', '大竹×A3'),
    '須貝尚介': ('A3',    'SOLO', '須貝×A3'),
    '清水久詞': ('A3',    'SOLO', '清水久×A3'),
    '木村哲也': ('A3',    'SOLO', '木村×A3'),
    '武英智':   ('H515',  'SOLO', '武英智×猛時計'),
    '安田翔伍': ('H515',  'SOLO', '安田翔×猛時計'),
    '寺島良':   ('B2',    'SOLO', '寺島×坂路B2'),
    '斎藤誠':   ('B2',    'SOLO', '斎藤誠×坂路B2'),
    '池添学':   ('H52A',  'SOLO', '池添学×52s加速'),
    '福永祐一': ('H52A',  'SOLO', '福永×52s加速'),
    '上村洋行': ('W114',  'SOLO', '上村×W11.4'),
    '竹内正洋': ('W114',  'SOLO', '竹内×W11.4'),
    '堀宣行':   ('W114',  'SOLO', '堀×W11.4'),
    '矢作芳人': ('A3',    'IDX',  '矢作×A3'),
    '友道康夫': ('A3',    'IDX',  '友道×A3'),
    '吉岡辰弥': ('A3',    'IDX',  '吉岡×A3'),
    '高野友和': ('A3',    'IDX',  '高野×A3'),
    '斉藤崇史': ('A3',    'IDX',  '斉藤崇×A3'),
    '藤原英昭': ('A3',    'IDX',  '藤原英×A3'),
    '杉山晴紀': ('W114_52A', 'IDX', '杉山晴×W11.4/52s加速'),
    '大和田成': ('W114',  'IDX',  '大和田×W11.4'),
    '中内田充': ('H52A',  'IDX',  '中内田×52s加速'),
    '辻野泰之': ('H52A',  'IDX',  '辻野×52s加速'),
    '音無秀孝': ('H52A',  'IDX',  '音無×52s加速'),
    '野中賢二': ('H515',  'IDX',  '野中×猛時計'),
    '国枝栄':   ('H515',  'IDX',  '国枝×猛時計'),
    '中竹和也': ('WKW69', 'IDX',  '中竹×土日坂+W69'),
}

BMS_COURSE_BONUS = {
    ('スペシャルウィーク', '阪ダ1400'), ('スペシャルウィーク', '京ダ1800'),
    ('シンボリクリスエス', '阪ダ1800'), ('ディープインパクト', '東芝1600'),
    ('ディープインパクト', '中京芝1400'), ('ディープインパクト', '函芝2000'),
    ('キングカメハメハ', '新ダ1800'), ('フジキセキ', '札ダ1700'),
    ('アグネスデジタル', '中ダ1800'), ('クロフネ', '中ダ1200'),
    ('ゴールドアリュール', '小ダ1700'), ('ゴールドアリュール', '阪ダ1800'),
    ('タイキシャトル', '東芝1600'), ('ゼンノロブロイ', '小芝1200'),
}
BMS_TRACK_BONUS = {
    ('キングカメハメハ', '新ダ'), ('アグネスデジタル', '中ダ'),
    ('フレンチデピュティ', '阪芝'), ('スペシャルウィーク', '京ダ'),
    ('スペシャルウィーク', '阪ダ'), ('ゴールドアリュール', '小ダ'),
    ('ディープインパクト', '札芝'), ('ディープインパクト', '函芝'),
    ('ディープインパクト', '東芝'), ('ハーツクライ', '福芝'),
    ('マンハッタンカフェ', '京芝'), ('クロフネ', '中ダ'),
}

SIRE_HARD_UP   = {'キタサンブラック', 'エピファネイア', 'ディープインパクト', 'キズナ', 'ファインニードル'}
SIRE_HARD_DOWN = {'ロードカナロア', 'ゴールドシップ', 'レイデオロ'}
SIRE_SOFT_UP   = {'サートゥルナーリア', 'ブリックスアンドモルタル', 'キズナ', 'ベンバトル', 'モズアスコット'}

# 動画検証済み（2022-2026マスター再現確認済み）の追加・補完ルール
VIDEO_B1_EXEMPT_TRAINERS = {'河嶋宏樹', '松永幹夫', '加藤征弘', '福永祐一'}
VIDEO_PREVDAY_FAST_TRAINERS = {'斎藤誠', '加藤士津', '上村洋行', '伊藤圭三', '斉藤崇史', '松永幹夫', '加藤征弘'}
VIDEO_PREVDAY_SLOW_TRAINERS = {'奥村武'}      # 前日坂路70s+で穴
VIDEO_PREVDAY_NG_TRAINERS   = {'佐藤悠太'}    # 前日坂路早めは割引
VERIFIED_PREVDAY_3TRAINERS  = {'吉岡辰弥', '田中博康', '千田輝彦'}  # 9年検証・前後半とも除1頭100%超
VERIFIED_WKH_WTW_TRAINERS   = {'武英智', '蛯名正義', '鹿戸雄一', '武井亮'}  # 5年検証・土日坂×水木W超再現

SUPER_RANK_ORDER = {'👑SS特注': 0, '🔥S特注': 1, '💎クリーン': 2, '⚡調教特注': 3, '⚠️除外': 4, '-': 5}
SUPER_ACTIVE_RANKS = ['👑SS特注', '🔥S特注', '💎クリーン', '⚡調教特注']

# =========================================================
# 2. ユーティリティ
# =========================================================
def clean_name(s):
    if pd.isna(s):
        return ''
    return (
        str(s).strip()
        .replace('*', '').replace('＊', '').replace('$', '')
        .replace(' ', '').replace('\u3000', '')
    )

def read_csv_auto(file_or_path, header=None, usecols=None):
    for enc in ('utf-8-sig', 'cp932', 'utf-8'):
        try:
            if hasattr(file_or_path, 'seek'):
                file_or_path.seek(0)
            return pd.read_csv(file_or_path, header=header, usecols=usecols, encoding=enc, low_memory=False)
        except Exception:
            continue
    return None

def src_label(src):
    if src is None:
        return 'なし'
    if isinstance(src, str):
        return os.path.basename(src)
    return getattr(src, 'name', 'uploaded')

def parse_waku(umaban_series):
    n = len(umaban_series)
    u = pd.to_numeric(umaban_series, errors='coerce').fillna(1).astype(int).values
    if n <= 8:
        return u
    counts = [1] * 8
    for i in range(n - 8):
        counts[7 - (i % 8)] += 1
    cum = np.cumsum(counts)
    return np.searchsorted(cum, u, side='left') + 1

def parse_target_date8(date_str, default_year=2026):
    s = str(date_str).strip().replace('.0', '')
    digits = re.findall(r'\d+', s)
    if len(digits) == 3:
        y, m, d = int(digits[0]), int(digits[1]), int(digits[2])
        if y < 100:
            y += 2000
        return y * 10000 + m * 100 + d
    if len(digits) == 2:
        return default_year * 10000 + int(digits[0]) * 100 + int(digits[1])
    if len(digits) == 1:
        num = digits[0]
        if len(num) == 8:
            return int(num)
        if len(num) in (3, 4):
            return default_year * 10000 + int(num)
    return default_year * 10000 + 1231

def classify_hanro(lap2, lap1):
    if pd.isna(lap2) or pd.isna(lap1):
        return ''
    lap2, lap1 = float(lap2), float(lap1)
    if lap1 < lap2:
        if 11.0 <= lap1 < 12.0: return 'A3'
        if 12.0 <= lap2 < 13.0 and 12.0 <= lap1 < 13.0: return 'A2'
        if 12.0 <= lap1 < 13.0: return 'A1'
    elif lap1 > lap2:
        if 11.0 <= lap2 < 12.0 and 11.0 <= lap1 < 12.0: return 'B3'
        if 12.0 <= lap2 < 13.0 and 12.0 <= lap1 < 13.0: return 'B2'
        if 12.0 <= lap2 < 13.0 and lap1 >= 13.0: return 'B1'
    return ''

def parse_class_info(cls_str):
    s = str(cls_str).strip()
    is_shogai = ('障' in s) or ('JG' in s) or ('ＪＧ' in s)
    is_handicap = (not is_shogai) and (('Ｈ' in s) or ('ハンデ' in s) or bool(re.search(r'[ァ-ヴー]H(?:\b|･|・)', s)))
    if is_shogai:
        cat = '障害'
    elif '新馬' in s:
        cat = '新馬'
    elif '未勝利' in s:
        cat = '未勝利'
    elif any(k in s for k in ('1勝', '１勝', '500万')):
        cat = '1勝クラス'
    elif any(k in s for k in ('2勝', '２勝', '1000万')):
        cat = '2勝クラス'
    elif any(k in s for k in ('3勝', '３勝', '1600万')):
        cat = '3勝クラス'
    elif any(k in s for k in ('G1', 'G2', 'G3', 'Ｇ１', 'Ｇ２', 'Ｇ３', '重賞')):
        cat = '重賞'
    elif any(k in s for k in ('OP', 'ｵｰﾌﾟﾝ', 'オープン', '(L)', 'L')):
        cat = 'OP・L'
    else:
        cat = 'OP・L'  # ギャラクシーS等のオープン特別名のみ表記
    return cat, is_shogai, is_handicap

def is_2_3yo_race(cls_str, is_shogai=False):
    if is_shogai:
        return False
    s = str(cls_str)
    if any(k in s for k in ('3歳上', '3歳以上', '３歳上', '３歳以上', '4歳', '４歳')):
        return False
    return any(k in s for k in ('新馬', '未勝利', '2歳', '3歳', '２歳', '３歳'))

def match_trainer_pattern(pat_code, h4, h_cls, wk_h, w5, w1):
    is_acc = h_cls in ('A1', 'A2', 'A3')
    is_h52a = pd.notna(h4) and (h4 <= 52.9) and is_acc
    is_h515 = pd.notna(h4) and (h4 <= 51.5)
    is_w114 = pd.notna(w1) and (w1 <= 11.4)
    if pat_code == 'A3':       return h_cls == 'A3'
    if pat_code == 'B2':       return h_cls == 'B2'
    if pat_code == 'H52A':     return is_h52a
    if pat_code == 'H515':     return is_h515
    if pat_code == 'W114':     return is_w114
    if pat_code == 'A3_W':     return (h_cls == 'A3') or is_w114
    if pat_code == 'W114_52A': return is_w114 or is_h52a
    if pat_code == 'WKW69':    return pd.notna(wk_h) and (wk_h <= 59.9) and pd.notna(w5) and (w5 <= 69.9)
    return False

def fmt_num(val, fmt="{:.0f}", fallback="-"):
    if pd.isna(val):
        return fallback
    try:
        return fmt.format(float(val))
    except Exception:
        return fallback

def fmt_idx_html(label, val, rk, extra=""):
    v_str = fmt_num(val)
    r_str = fmt_num(rk)
    txt = f"{label}:{v_str}({r_str}){extra}"
    if pd.notna(rk):
        try:
            r_int = int(float(rk))
            if r_int == 1: return f'<span class="idx-r1">{txt}</span>'
            if r_int == 2: return f'<span class="idx-r2">{txt}</span>'
            if r_int == 3: return f'<span class="idx-r3">{txt}</span>'
        except Exception:
            pass
    return f'<span class="idx-ot">{txt}</span>'

def _find_col(cols, candidates):
    for cand in candidates:
        for c in cols:
            if cand.lower() in str(c).lower():
                return c
    return None

# =========================================================
# 2B. マスターZIP/CSV 軽量キャッシュ読込＆前走HL・キャリア・前走人気 自動補完
# =========================================================
@st.cache_data(show_spinner=False)
def load_master_slim(file_bytes_or_path, is_zip=False):
    want_cols = ['日付8', '場R', '馬名', '血統登録番号', '結果着順', '人気', 'キャリア']
    mdf = None
    if is_zip:
        zf_src = io.BytesIO(file_bytes_or_path) if isinstance(file_bytes_or_path, (bytes, bytearray)) else file_bytes_or_path
        with zipfile.ZipFile(zf_src, 'r') as z:
            csv_names = [n for n in z.namelist() if n.lower().endswith('.csv')]
            if not csv_names:
                return pd.DataFrame()
            with z.open(csv_names[0]) as f:
                avail = pd.read_csv(f, nrows=0).columns.tolist()
            use_c = [c for c in want_cols if c in avail]
            with z.open(csv_names[0]) as f:
                mdf = pd.read_csv(f, usecols=use_c, low_memory=False)
    else:
        src = io.BytesIO(file_bytes_or_path) if isinstance(file_bytes_or_path, (bytes, bytearray)) else file_bytes_or_path
        head = read_csv_auto(src, header=0)
        if head is not None:
            use_c = [c for c in want_cols if c in head.columns]
            mdf = head[use_c].copy()

    if mdf is None or mdf.empty or '日付8' not in mdf.columns:
        return pd.DataFrame()

    for opt_c in ('人気', 'キャリア'):
        if opt_c not in mdf.columns:
            mdf[opt_c] = np.nan

    res_s = mdf['結果着順'].fillna('').astype(str).str.strip()
    mdf = mdf[~res_s.isin(['', '消', '除', 'nan'])].copy()
    zen = str.maketrans('０１２３４５６７８９', '0123456789')
    res_s = mdf['結果着順'].astype(str).str.strip()
    mdf['着順'] = pd.to_numeric(res_s.str.translate(zen).str.extract(r'^(\d+)')[0], errors='coerce').astype(float)
    mdf.loc[res_s.isin(['止', '外', '失', '中']), '着順'] = 99.0
    mdf = mdf[mdf['着順'].notna()].copy()

    mdf['日付8'] = pd.to_numeric(mdf['日付8'], errors='coerce').astype(int)
    mdf['人気'] = pd.to_numeric(mdf['人気'], errors='coerce')
    mdf['キャリア'] = pd.to_numeric(mdf['キャリア'], errors='coerce')
    mdf['馬名_k'] = mdf['馬名'].apply(clean_name)
    mdf['血統登録番号'] = mdf['血統登録番号'].astype(str).str.strip()
    mdf['race_key'] = mdf['日付8'].astype(str) + '_' + mdf['場R'].astype(str).str.strip()
    mdf['win'] = (mdf['着順'] == 1).astype(np.int8)
    mdf['top3'] = (mdf['着順'] <= 3).astype(np.int8)
    mdf['top5'] = (mdf['着順'] <= 5).astype(np.int8)
    return mdf[['日付8', '場R', '馬名_k', '血統登録番号', 'race_key', 'win', 'top3', 'top5', '人気', 'キャリア']].reset_index(drop=True)

def merge_master_features(df, mdf):
    df['前走race_key'] = pd.Series(pd.NA, index=df.index, dtype="object")
    df['相手次走3着内'] = pd.Series(np.nan, index=df.index, dtype="float64")
    df['相手次走5着内'] = pd.Series(np.nan, index=df.index, dtype="float64")
    df['相手次走1着'] = pd.Series(np.nan, index=df.index, dtype="float64")
    df['推定キャリア'] = pd.Series(np.nan, index=df.index, dtype="float64")
    df['前走人気_補完'] = pd.Series(np.nan, index=df.index, dtype="float64")
    if mdf is None or mdf.empty:
        return df, 0, 0, 0

    max_year = int(mdf['日付8'].max() // 10000)
    df['target_date8'] = df['日付_k'].apply(lambda s: parse_target_date8(s, default_year=max_year))

    for d8 in df['target_date8'].unique():
        idx_mask = (df['target_date8'] == d8)
        target_names = set(df.loc[idx_mask, '馬名_k'])
        m_rec = mdf[mdf['日付8'] >= (d8 - 30000)].sort_values(['血統登録番号', '日付8', '場R']).copy()
        if m_rec.empty:
            continue
        gh = m_rec.groupby('血統登録番号', sort=False)
        m_rec['next_date8'] = gh['日付8'].shift(-1)
        m_rec['next_win'] = gh['win'].shift(-1)
        m_rec['next_top3'] = gh['top3'].shift(-1)
        m_rec['next_top5'] = gh['top5'].shift(-1)

        m_prev = m_rec[(m_rec['日付8'] < d8) & (m_rec['馬名_k'].isin(target_names))]
        if m_prev.empty:
            continue
        latest_prev = m_prev.sort_values('日付8').drop_duplicates('馬名_k', keep='last').set_index('馬名_k')
        mapped_rk = df.loc[idx_mask, '馬名_k'].map(latest_prev['race_key']).astype(object)
        df.loc[idx_mask, '前走race_key'] = mapped_rk
        df.loc[idx_mask, '前走人気_補完'] = pd.to_numeric(df.loc[idx_mask, '馬名_k'].map(latest_prev['人気']), errors='coerce').astype("float64")
        df.loc[idx_mask, '推定キャリア'] = (pd.to_numeric(df.loc[idx_mask, '馬名_k'].map(latest_prev['キャリア']), errors='coerce') + 1).astype("float64")

        prev_keys = set(mapped_rk.dropna().unique())
        m_opp_before = m_rec[(m_rec['race_key'].isin(prev_keys)) & (m_rec['next_date8'] < d8)]
        opp_t3 = m_opp_before.groupby('race_key')['next_top3'].sum().to_dict()
        opp_t5 = m_opp_before.groupby('race_key')['next_top5'].sum().to_dict()
        opp_w  = m_opp_before.groupby('race_key')['next_win'].sum().to_dict()

        df.loc[idx_mask, '相手次走3着内'] = pd.to_numeric(mapped_rk.map(opp_t3).fillna(0).where(mapped_rk.notna()), errors='coerce').astype("float64")
        df.loc[idx_mask, '相手次走5着内'] = pd.to_numeric(mapped_rk.map(opp_t5).fillna(0).where(mapped_rk.notna()), errors='coerce').astype("float64")
        df.loc[idx_mask, '相手次走1着'] = pd.to_numeric(mapped_rk.map(opp_w).fillna(0).where(mapped_rk.notna()), errors='coerce').astype("float64")

    matched_n = int(df['前走race_key'].notna().sum())
    hl3_5_n = int((df['相手次走3着内'] >= 5).sum())
    hl5_7_n = int((df['相手次走5着内'] >= 7).sum())
    return df, matched_n, hl3_5_n, hl5_7_n

# =========================================================
# 3. 統合CSV・調教CSV読込
# =========================================================
def load_integrated_csv(file_or_path):
    raw = read_csv_auto(file_or_path, header=None)
    if raw is None or raw.empty:
        return pd.DataFrame(), '読込失敗'

    ncols = raw.shape[1]
    row0_str = [str(x).strip() for x in raw.iloc[0].tolist()]
    is_header49 = ('場所R' in row0_str and 'レースクラス' in row0_str and '馬番' in row0_str and '距離' in row0_str)

    if is_header49:
        # 49列ヘッダー付き統合CSV（距離に芝ダ結合・前走騎手・今走騎手結合など）を51列標準構造へ正規化
        src_df = raw.iloc[1:].copy().reset_index(drop=True)
        src_df.columns = row0_str
        df = pd.DataFrame(index=src_df.index)
        def _g(c): return src_df[c] if c in src_df.columns else np.nan
        df['日付'] = _g('日付')
        df['場R'] = _g('場所R')
        df['クラス'] = _g('レースクラス')
        dist_raw = _g('距離').astype(str).str.strip() if '距離' in src_df.columns else pd.Series('', index=src_df.index)
        df['芝ダ'] = dist_raw.str.extract(r'^([芝ダ障])')[0].fillna('')
        df['距離'] = dist_raw.str.extract(r'(\d+)')[0]
        df['馬番'] = _g('馬番')
        df['ブリンカー'] = _g('ブリンカー(B)')
        df['馬名'] = _g('馬名')
        df['所属記号'] = ''
        df['調教師'] = _g('調教師')
        df['騎手'] = _g('騎手')
        df['印1'] = _g('印(C,N,Z,M)')
        df['印2'] = ''; df['印3'] = ''; df['印4'] = ''
        df['F指数'] = _g('F指数'); df['F順'] = _g('F指数順位')
        df['S指数'] = _g('S指数'); df['S順'] = _g('S指数順位')
        df['ARMS指数'] = _g('ARMS指数'); df['ARMS順'] = _g('ARMS指数順位')
        df['TUA指数'] = _g('TUA指数'); df['TUA順'] = _g('TUA指数順位')
        df['Fup2点'] = _g('Fup2指数'); df['Fup2順'] = _g('Fup2指数順位')
        df['坂路調指数'] = _g('坂路調指数'); df['坂路調順'] = _g('坂路調順位')
        df['坂路血指数'] = _g('坂路血指数'); df['坂路血順'] = _g('坂路血順位')
        df['時計血指数'] = _g('時計血指数'); df['時計血順'] = _g('時計血順位')
        df['コース連指数'] = _g('コース連指数'); df['コース連順'] = _g('コース連順位')
        df['血統連指数'] = _g('血統連指数'); df['血統連順'] = _g('血統連順位')
        df['バランス指数'] = _g('バランス指数'); df['バランス順'] = _g('バランス順位')
        df['種牡馬'] = _g('種牡馬')
        td_chg_s = _g('芝ダート変わり').astype(str).str.strip() if '芝ダート変わり' in src_df.columns else pd.Series('', index=src_df.index)
        td_parts = td_chg_s.str.split('→', n=1, expand=True)
        df['前芝ダ'] = td_parts[0].fillna('') if td_parts.shape[1] >= 1 else ''
        df['今芝ダ'] = td_parts[1].fillna(df['芝ダ']) if td_parts.shape[1] >= 2 else df['芝ダ']
        df['前走脚質'] = _g('前走脚質')
        df['間隔'] = _g('間隔')
        df['距離差'] = _g('距離差')
        df['前走馬体重'] = _g('前馬体重')
        df['前走着順'] = _g('前走着順')
        jk_pair = _g('前走騎手・今走騎手').astype(str).str.strip() if '前走騎手・今走騎手' in src_df.columns else pd.Series('', index=src_df.index)
        df['前走騎手'] = jk_pair.str.split('・', n=1).str[0].fillna('')
        df['結果着順'] = _g('結果着順')
        df['母父名'] = ''; df['誕生日'] = np.nan; df['前走着差'] = np.nan; df['前走上3F順位'] = np.nan
        layout_name = f'ヘッダー付{ncols}列'
    elif ncols >= 51:
        df = raw.iloc[:, :51].copy()
        sample_23 = pd.to_numeric(df.iloc[:10, 23], errors='coerce').notna().mean()
        if sample_23 < 0.3:
            df.columns = COLS_OLD_51
            layout_name = '旧51列'
        else:
            df.columns = COLS_NEW_GAS_51
            layout_name = '新GAS51列'
    else:
        df = raw.copy()
        df.columns = COLS_NEW_GAS_51[:ncols]
        for c in COLS_NEW_GAS_51[ncols:]:
            df[c] = np.nan
        layout_name = f'{ncols}列'

    df = df[~df['場R'].astype(str).str.strip().isin(['場所R', '場R', 'nan', ''])].copy()
    df = df[pd.to_numeric(df['馬番'], errors='coerce').notna()].copy()
    if df.empty:
        return pd.DataFrame(), layout_name

    num_cols = [
        '距離', '馬番', 'F指数', 'F順', 'S指数', 'S順', 'ARMS指数', 'ARMS順', 'TUA指数', 'TUA順',
        'Fup2点', 'Fup2順', '坂路調指数', '坂路調順', '坂路血指数', '坂路血順', '時計血指数', '時計血順',
        'コース連指数', 'コース連順', '血統連指数', '血統連順', 'バランス指数', 'バランス順',
        '間隔', '距離差', '前走馬体重', '誕生日', '前走着差', '前走上3F順位'
    ]
    for c in num_cols:
        df[c] = pd.to_numeric(df[c], errors='coerce')

    df['Fup2表示'] = df['Fup2点']
    df['Fup2点'] = df['Fup2点'].where(df['Fup2点'].between(1, 7))

    df['印_結合'] = (
        df[['印1', '印2', '印3', '印4']]
        .fillna('')
        .astype(str)
        .apply(lambda r: ' '.join([x.strip() for x in r if x.strip() and x.strip().lower() != 'nan']), axis=1)
    )

    zen = str.maketrans('０１２３４５６７８９', '0123456789')
    df['日付_k'] = df['日付'].astype(str).str.strip().str.replace(r'\.0$', '', regex=True)
    df['場R_k'] = df['場R'].astype(str).str.strip()
    df['レースキー'] = df['日付_k'] + '_' + df['場R_k']
    df['前着'] = pd.to_numeric(
        df['前走着順'].astype(str).str.translate(zen).str.extract(r'^(\d+)')[0],
        errors='coerce'
    )
    df['生月'] = np.floor(df['誕生日'] / 100)
    df['馬名_k'] = df['馬名'].apply(clean_name)
    df['騎手_k'] = df['騎手'].astype(str).str.strip()
    df['前騎_k'] = df['前走騎手'].astype(str).str.strip()
    df['継続騎乗'] = (df['騎手_k'] != '') & (df['騎手_k'] == df['前騎_k'])
    df['場略'] = df['場R_k'].str.extract(r'^([^\d]+)')[0].fillna('')
    df['R番号'] = pd.to_numeric(df['場R_k'].str.extract(r'(\d+)$')[0], errors='coerce')
    df['枠番'] = df.groupby('レースキー', sort=False)['馬番'].transform(parse_waku)
    df['馬ID_表示'] = df['場R_k'] + ' ' + df['馬番'].astype(int).astype(str) + '番 ' + df['馬名'].astype(str)

    cls_parsed = df['クラス'].apply(parse_class_info)
    df['クラス区分'] = [x[0] for x in cls_parsed]
    df['is_障害'] = [x[1] for x in cls_parsed]
    df['is_ハンデ'] = [x[2] for x in cls_parsed]

    # 取消除外前（全予定馬ベース）でレース内SD・頭数補正SD偏差値・新SDランクを確定
    grp_all = df.groupby('レースキー', sort=False)
    df['予定頭数'] = grp_all['馬番'].transform('count')
    df['F_sd'] = grp_all['F指数'].transform(lambda s: s.dropna().std(ddof=0))
    df['ARMS_sd'] = grp_all['ARMS指数'].transform(lambda s: s.dropna().std(ddof=0))

    f_sorted = df.sort_values(['レースキー', 'F指数'], ascending=[True, False])
    f_top2 = f_sorted.groupby('レースキー')['F指数'].agg(
        f1=lambda s: s.iloc[0] if len(s) >= 1 else np.nan,
        f2=lambda s: s.iloc[1] if len(s) >= 2 else np.nan
    )
    f_top2['F差'] = f_top2['f1'] - f_top2['f2']
    df = df.merge(f_top2[['F差']], on='レースキー', how='left')

    bin_n = df['予定頭数'].clip(lower=8, upper=18).astype(int)
    f_mu = bin_n.map({k: v[0] for k, v in F_SD_NORM.items()})
    f_sg = bin_n.map({k: v[1] for k, v in F_SD_NORM.items()})
    a_mu = bin_n.map({k: v[0] for k, v in ARMS_SD_NORM.items()})
    a_sg = bin_n.map({k: v[1] for k, v in ARMS_SD_NORM.items()})
    df['F_sd_z'] = (50.0 + 10.0 * (df['F_sd'] - f_mu) / f_sg).round(1)
    df['ARMS_sd_z'] = (50.0 + 10.0 * (df['ARMS_sd'] - a_mu) / a_sg).round(1)

    f1_map = df[df['F順'] == 1].groupby('レースキー')['馬番'].apply(set).to_dict()
    a1_map = df[df['ARMS順'] == 1].groupby('レースキー')['馬番'].apply(set).to_dict()
    df['F1_eq_A1'] = [len(f1_map.get(k, set()) & a1_map.get(k, set())) > 0 for k in df['レースキー']]

    is_sh = df['クラス区分'] == '新馬'
    df['SD信頼ランク'] = np.select(
        [
            is_sh,
            df['F1_eq_A1'] & (df['ARMS_sd_z'] >= A_SD_Z_Q60),
            (df['ARMS_sd_z'] >= A_SD_Z_Q60) & ((df['F_sd_z'] >= F_SD_Z_Q60) | (df['F差'] >= 3.0)),
            (df['ARMS_sd_z'] < A_SD_Z_Q40) & (df['F差'] <= 2.0),
        ],
        ['新馬', 'S', 'A', 'C'],
        default='B'
    )
    df['is_Fhi_Alo'] = (~is_sh) & (~df['is_障害']) & (df['F_sd_z'] >= F_SD_Z_Q60) & (df['ARMS_sd_z'] < A_SD_Z_Q40)

    # 取消・除外馬のみ除外（発走前の元順位・SDランクは繰り上げない）
    df['結果文字'] = df['結果着順'].astype(str).str.strip()
    df = df[~df['結果文字'].isin(['消', '除'])].copy()
    return df.reset_index(drop=True), layout_name

def _parse_yyyymmdd_series(ser):
    s = ser.astype(str).str.replace(r'[^0-9]', '', regex=True)
    return pd.to_datetime(s.str[:8], format='%Y%m%d', errors='coerce')

def _compute_hanro_rel5min(h_df, loc_col, dt_col, time_col):
    """同日・同トレセンの前後5分(±5分)1F中央値との差(rel_1f)・比較頭数・日次1F中央値を高速算出"""
    n = len(h_df)
    rel_1f = np.full(n, np.nan, dtype=np.float32)
    w5_cnt = np.zeros(n, dtype=np.int32)
    day_med1f = np.full(n, np.nan, dtype=np.float32)
    if time_col is None or dt_col is None:
        return rel_1f, w5_cnt, day_med1f

    ts = h_df[time_col].astype(str).str.strip().str.extract(r'^(\d{1,2}):(\d{2})')
    mins = pd.to_numeric(ts[0], errors='coerce') * 60 + pd.to_numeric(ts[1], errors='coerce')
    loc_v = h_df[loc_col].fillna('ALL').astype(str).values if loc_col is not None else np.full(n, 'ALL', dtype=object)
    dt_v = h_df[dt_col].astype(str).str.replace(r'[^0-9]', '', regex=True).str[:8].values
    l1_v = h_df['l1'].values

    valid_idx = np.where(mins.notna().values & pd.notna(l1_v))[0]
    if len(valid_idx) == 0:
        return rel_1f, w5_cnt, day_med1f

    tmp = pd.DataFrame({
        '_pos': valid_idx, 'loc': loc_v[valid_idx], 'dt': dt_v[valid_idx],
        'm': mins.values[valid_idx].astype(np.int32), 'l1': l1_v[valid_idx].astype(np.float32)
    }).sort_values(['loc', 'dt', 'm'])

    pos_a = tmp['_pos'].values
    m_a = tmp['m'].values
    l1_a = tmp['l1'].values
    loc_a = tmp['loc'].values
    dt_a = tmp['dt'].values
    m_n = len(tmp)

    chg = (loc_a[1:] != loc_a[:-1]) | (dt_a[1:] != dt_a[:-1])
    bounds = np.concatenate(([0], np.where(chg)[0] + 1, [m_n]))

    for b0, b1 in zip(bounds[:-1], bounds[1:]):
        mm = m_a[b0:b1]
        v1 = l1_a[b0:b1]
        d_med = float(np.median(v1))
        day_med1f[pos_a[b0:b1]] = d_med

        u_m, inv = np.unique(mm, return_inverse=True)
        ls = np.searchsorted(mm, u_m - 5, side='left')
        rs = np.searchsorted(mm, u_m + 5, side='right')
        u_med = np.array([np.median(v1[l:r]) for l, r in zip(ls, rs)], dtype=np.float32)
        u_cnt = (rs - ls).astype(np.int32)
        rel_1f[pos_a[b0:b1]] = np.round(v1 - u_med[inv], 2)
        w5_cnt[pos_a[b0:b1]] = u_cnt[inv]

    return rel_1f, w5_cnt, day_med1f

def merge_training_csv(df, hanro_file=None, wood_file=None, weekend_hanro_file=None):
    # 基本列（当週追切・最速）＋ 4フェーズ列 ＋ V3.4.3相対評価・ラップ列を初期化
    for col in [
        '坂路4F', '坂路4F_L4', '坂路4F_L3', '坂路2F', '坂路1F', '土日坂路',
        '前日坂路4F', '1週前坂路4F', '中間坂路4F',
        '坂路rel1F', '坂路w5頭数', '坂路日中央1F',
        'ウッド5F', 'ウッド4F', 'ウッド1F',
        '1週前W1F', '中間W1F', '水木W1F'
    ]:
        df[col] = np.nan
    for col in ['坂路分類', '1週前坂路分類', '中間坂路分類', '土日坂路分類']:
        df[col] = ''
    df['is_lap1313_acc'] = False
    df['has_水木W'] = False

    hanro_hits = 0
    weekend_hits = 0
    prevday_hits = 0
    wood_hits = 0
    rel5_hits = 0

    if 'target_date8' in df.columns:
        race_dt = pd.to_datetime(df['target_date8'].astype(str), format='%Y%m%d', errors='coerce')
    else:
        race_dt = pd.to_datetime(df['日付_k'].apply(lambda x: str(parse_target_date8(x))), format='%Y%m%d', errors='coerce')
    df['_race_dt'] = race_dt
    max_race_dt = race_dt.max()

    if hanro_file is not None:
        h = read_csv_auto(hanro_file, header=0)
        if h is not None and not h.empty:
            nm_col = _find_col(h.columns, ['馬名', 'horse'])
            t1_col = _find_col(h.columns, ['Time1', '坂路4F', '4F', '合計'])
            l4_col = _find_col(h.columns, ['Lap4'])
            l3_col = _find_col(h.columns, ['Lap3'])
            l2_col = _find_col(h.columns, ['Lap2', '坂路2F', '2F'])
            l1_col = _find_col(h.columns, ['Lap1', '坂路1F', '1F'])
            wd_col = _find_col(h.columns, ['曜日', 'day'])
            dt_col = _find_col(h.columns, ['年月日', '日付', 'date'])
            tm_col = _find_col(h.columns, ['時刻', 'time'])
            loc_col = _find_col(h.columns, ['場所', 'トレセン'])
            if nm_col and t1_col:
                h = h.copy()
                h['馬名_k'] = h[nm_col].apply(clean_name)
                h['t1'] = pd.to_numeric(h[t1_col], errors='coerce')
                h['l4'] = pd.to_numeric(h[l4_col], errors='coerce') if l4_col else np.nan
                h['l3'] = pd.to_numeric(h[l3_col], errors='coerce') if l3_col else np.nan
                h['l2'] = pd.to_numeric(h[l2_col], errors='coerce') if l2_col else np.nan
                h['l1'] = pd.to_numeric(h[l1_col], errors='coerce') if l1_col else np.nan
                h['cls'] = [classify_hanro(a, b) for a, b in zip(h['l2'], h['l1'])]
                h_all = h[(h['t1'] >= 46.0) & (h['t1'] <= 85.0)].copy()
                h_valid = h[(h['t1'] >= 46.0) & (h['t1'] <= 69.9)].copy()

                # 時刻列があれば前後5分相対1F・日次1F中央値を全有効行で算出
                if tm_col is not None and dt_col is not None and not h_valid.empty:
                    r1f, w5c, dmed = _compute_hanro_rel5min(h_valid, loc_col, dt_col, tm_col)
                    h_valid['rel_1f'] = r1f
                    h_valid['w5_cnt'] = w5c
                    h_valid['day_med1f'] = dmed
                else:
                    h_valid['rel_1f'] = np.nan
                    h_valid['w5_cnt'] = 0
                    h_valid['day_med1f'] = np.nan

                # 年月日列があれば4フェーズ自動分離（前日:1日、当週追切:2〜4日、中間:5〜8日、1週前:9〜12日）
                if dt_col is not None and pd.notna(max_race_dt):
                    h_all['_tdt'] = _parse_yyyymmdd_series(h_all[dt_col])
                    h_all['_diff'] = (max_race_dt - h_all['_tdt']).dt.days
                    h_valid['_tdt'] = _parse_yyyymmdd_series(h_valid[dt_col])
                    h_valid['_diff'] = (max_race_dt - h_valid['_tdt']).dt.days

                    # 前日坂路（diff==1）
                    h_prev = h_all[h_all['_diff'] == 1]
                    if not h_prev.empty:
                        hp_b = h_prev.sort_values('t1').drop_duplicates('馬名_k').set_index('馬名_k')
                        df['前日坂路4F'] = df['馬名_k'].map(hp_b['t1'])
                        prevday_hits = int(df['前日坂路4F'].notna().sum())

                    # 当週追切（2〜4日前・水木中心）
                    h_wk_final = h_valid[h_valid['_diff'].between(2, 4)]
                    if not h_wk_final.empty:
                        hf_b = h_wk_final.sort_values(['t1', 'l1']).drop_duplicates('馬名_k').set_index('馬名_k')
                        df['坂路4F'] = df['馬名_k'].map(hf_b['t1'])
                        df['坂路4F_L4'] = df['馬名_k'].map(hf_b['l4'])
                        df['坂路4F_L3'] = df['馬名_k'].map(hf_b['l3'])
                        df['坂路2F'] = df['馬名_k'].map(hf_b['l2'])
                        df['坂路1F'] = df['馬名_k'].map(hf_b['l1'])
                        df['坂路分類'] = df['馬名_k'].map(hf_b['cls']).fillna('')
                        df['坂路rel1F'] = df['馬名_k'].map(hf_b['rel_1f'])
                        df['坂路w5頭数'] = df['馬名_k'].map(hf_b['w5_cnt'])
                        df['坂路日中央1F'] = df['馬名_k'].map(hf_b['day_med1f'])

                    # 中間（5〜8日前：前週金〜当週月・土日含む）
                    h_mid = h_valid[h_valid['_diff'].between(5, 8)]
                    if not h_mid.empty:
                        hm_b = h_mid.sort_values(['t1', 'l1']).drop_duplicates('馬名_k').set_index('馬名_k')
                        df['中間坂路4F'] = df['馬名_k'].map(hm_b['t1'])
                        df['中間坂路分類'] = df['馬名_k'].map(hm_b['cls']).fillna('')

                    # 前週土日坂路（5〜9日前かつ土/日）
                    if wd_col is not None:
                        h_ss = h_valid[h_valid['_diff'].between(5, 9) & h_valid[wd_col].astype(str).str.contains('土|日', na=False)]
                        if not h_ss.empty:
                            hss_b = h_ss.sort_values(['t1', 'l1']).drop_duplicates('馬名_k').set_index('馬名_k')
                            df['土日坂路'] = df['馬名_k'].map(hss_b['t1'])
                            df['土日坂路分類'] = df['馬名_k'].map(hss_b['cls']).fillna('')
                            weekend_hits = int(df['土日坂路'].notna().sum())

                    # 1週前（9〜12日前：前週水木）
                    h_1w = h_valid[h_valid['_diff'].between(9, 12)]
                    if not h_1w.empty:
                        h1_b = h_1w.sort_values(['t1', 'l1']).drop_duplicates('馬名_k').set_index('馬名_k')
                        df['1週前坂路4F'] = df['馬名_k'].map(h1_b['t1'])
                        df['1週前坂路分類'] = df['馬名_k'].map(h1_b['cls']).fillna('')

                # 当週追切が未埋まりの馬は全行最速で補完（後方互換性）
                h_best = h_valid.sort_values(['t1', 'l1']).drop_duplicates('馬名_k').set_index('馬名_k')
                miss_h = df['坂路4F'].isna()
                df.loc[miss_h, '坂路4F'] = df.loc[miss_h, '馬名_k'].map(h_best['t1'])
                df.loc[miss_h, '坂路4F_L4'] = df.loc[miss_h, '馬名_k'].map(h_best['l4'])
                df.loc[miss_h, '坂路4F_L3'] = df.loc[miss_h, '馬名_k'].map(h_best['l3'])
                df.loc[miss_h, '坂路2F'] = df.loc[miss_h, '馬名_k'].map(h_best['l2'])
                df.loc[miss_h, '坂路1F'] = df.loc[miss_h, '馬名_k'].map(h_best['l1'])
                df.loc[miss_h, '坂路分類'] = df.loc[miss_h, '馬名_k'].map(h_best['cls']).fillna('')
                hanro_hits = int(df['坂路4F'].notna().sum())
                rel5_hits = int((df['坂路rel1F'].notna() & (df['坂路w5頭数'] >= 5)).sum())

                # 13-13-11/12-11/12加速フラグ（Lap4/Lap3がある場合）
                df['is_lap1313_acc'] = (
                    df['坂路4F_L4'].between(13.0, 13.9)
                    & df['坂路4F_L3'].between(13.0, 13.9)
                    & df['坂路2F'].between(11.0, 12.9)
                    & df['坂路1F'].between(11.0, 12.9)
                    & (df['坂路1F'] < df['坂路2F'])
                ).fillna(False)

                if wd_col is not None and weekend_hanro_file is None and weekend_hits == 0:
                    h_wk = h_valid[h_valid[wd_col].astype(str).str.contains('土|日', na=False)]
                    if not h_wk.empty:
                        h_wk_best = h_wk.sort_values(['t1', 'l1']).drop_duplicates('馬名_k').set_index('馬名_k')
                        df['土日坂路'] = df['馬名_k'].map(h_wk_best['t1'])
                        df['土日坂路分類'] = df['馬名_k'].map(h_wk_best['cls']).fillna('')
                        weekend_hits = int(df['土日坂路'].notna().sum())

    if weekend_hanro_file is not None:
        wk = read_csv_auto(weekend_hanro_file, header=0)
        if wk is not None and not wk.empty:
            nm_col = _find_col(wk.columns, ['馬名', 'horse'])
            t1_col = _find_col(wk.columns, ['土日坂路', 'Time1', '坂路4F', '4F', '合計'])
            l2_col = _find_col(wk.columns, ['Lap2', '坂路2F', '2F'])
            l1_col = _find_col(wk.columns, ['Lap1', '坂路1F', '1F'])
            if nm_col and t1_col:
                wk = wk.copy()
                wk['馬名_k'] = wk[nm_col].apply(clean_name)
                wk['t1'] = pd.to_numeric(wk[t1_col], errors='coerce')
                wk['l2'] = pd.to_numeric(wk[l2_col], errors='coerce') if l2_col else np.nan
                wk['l1'] = pd.to_numeric(wk[l1_col], errors='coerce') if l1_col else np.nan
                wk['cls'] = [classify_hanro(a, b) for a, b in zip(wk['l2'], wk['l1'])]
                wk = wk[(wk['t1'] >= 46.0) & (wk['t1'] <= 69.9)].sort_values('t1').drop_duplicates('馬名_k').set_index('馬名_k')
                df['土日坂路'] = df['馬名_k'].map(wk['t1'])
                df['土日坂路分類'] = df['馬名_k'].map(wk['cls']).fillna('')
                weekend_hits = int(df['土日坂路'].notna().sum())

    if wood_file is not None:
        w = read_csv_auto(wood_file, header=0)
        if w is not None and not w.empty:
            nm_col = _find_col(w.columns, ['馬名', 'horse'])
            w5_col = _find_col(w.columns, ['ウッド5F', '5F', 'Time1'])
            w4_col = _find_col(w.columns, ['ウッド4F', '4F'])
            w1_col = _find_col(w.columns, ['ウッド1F', '1F', 'Lap1'])
            dt_col = _find_col(w.columns, ['年月日', '日付', 'date'])
            wd_col = _find_col(w.columns, ['曜日', 'day'])
            if nm_col and (w5_col or w4_col):
                w = w.copy()
                w['馬名_k'] = w[nm_col].apply(clean_name)
                w['w5'] = pd.to_numeric(w[w5_col], errors='coerce') if w5_col else np.nan
                w['w4'] = pd.to_numeric(w[w4_col], errors='coerce') if w4_col else np.nan
                w['w1'] = pd.to_numeric(w[w1_col], errors='coerce') if w1_col else np.nan
                sort_col = 'w5' if w5_col else 'w4'

                if dt_col is not None and pd.notna(max_race_dt):
                    w['_tdt'] = _parse_yyyymmdd_series(w[dt_col])
                    w['_diff'] = (max_race_dt - w['_tdt']).dt.days
                    w_fin = w[w['_diff'].between(2, 5)].sort_values(sort_col).drop_duplicates('馬名_k').set_index('馬名_k')
                    if not w_fin.empty:
                        df['ウッド5F'] = df['馬名_k'].map(w_fin['w5'])
                        df['ウッド4F'] = df['馬名_k'].map(w_fin['w4'])
                        df['ウッド1F'] = df['馬名_k'].map(w_fin['w1'])
                    # 当週水木ウッド判定
                    if wd_col is not None:
                        w_wt = w[w['_diff'].between(2, 5) & w[wd_col].astype(str).str.contains('水|木', na=False)]
                    else:
                        w_wt = w[w['_diff'].between(2, 4)]
                    if not w_wt.empty:
                        wwt_b = w_wt.sort_values([sort_col, 'w1']).drop_duplicates('馬名_k').set_index('馬名_k')
                        df['水木W1F'] = df['馬名_k'].map(wwt_b['w1'])
                        df['has_水木W'] = df['馬名_k'].isin(wwt_b.index)

                    w_mid = w[w['_diff'].between(5, 8)].sort_values('w1').drop_duplicates('馬名_k').set_index('馬名_k')
                    if not w_mid.empty:
                        df['中間W1F'] = df['馬名_k'].map(w_mid['w1'])
                    w_1w = w[w['_diff'].between(9, 12)].sort_values('w1').drop_duplicates('馬名_k').set_index('馬名_k')
                    if not w_1w.empty:
                        df['1週前W1F'] = df['馬名_k'].map(w_1w['w1'])

                w_best = w.sort_values(sort_col).drop_duplicates('馬名_k').set_index('馬名_k')
                miss_w = df['ウッド5F'].isna()
                df.loc[miss_w, 'ウッド5F'] = df.loc[miss_w, '馬名_k'].map(w_best['w5'])
                df.loc[miss_w, 'ウッド4F'] = df.loc[miss_w, '馬名_k'].map(w_best['w4'])
                df.loc[miss_w, 'ウッド1F'] = df.loc[miss_w, '馬名_k'].map(w_best['w1'])
                wood_hits = int(df['ウッド5F'].notna().sum())

    df.drop(columns=['_race_dt'], inplace=True, errors='ignore')
    df['坂路4F順'] = df.groupby('レースキー')['坂路4F'].rank(ascending=True, method='min')
    df['坂路1F順'] = df.groupby('レースキー')['坂路1F'].rank(ascending=True, method='min')
    df['ウッド1F順'] = df.groupby('レースキー')['ウッド1F'].rank(ascending=True, method='min')
    return df, hanro_hits, wood_hits, weekend_hits, prevday_hits, rel5_hits

# =========================================================
# 4. V3.4 2階建て評価エンジン（通常ロジック ＋ 超最強ロジック）
# =========================================================
def evaluate_v34(df, cushion_val=None, z11_confirmed_ids=None):
    z11_confirmed_ids = set(z11_confirmed_ids or [])

    df['頭数'] = df.groupby('レースキー')['馬番'].transform('count')
    df['ARMS120頭数'] = df.groupby('レースキー')['ARMS指数'].transform(lambda s: (s >= 120).sum())
    df['同馬番鞍数'] = df.groupby(['日付_k', '騎手_k', '馬番'])['レースキー'].transform('count')

    df['F平均'] = df.groupby('レースキー')['F指数'].transform('mean')
    df['F平均差'] = df['F指数'] - df['F平均']
    df['F平均差順'] = df.groupby('レースキー')['F平均差'].rank(ascending=False, method='min')
    df['top20_lim'] = np.ceil(df['頭数'] * 0.2)
    f3_cnt = (
        (df['F指数'] >= 66).astype(int)
        + (df['F順'] <= 3).astype(int)
        + (df['F平均差順'] <= df['top20_lim']).astype(int)
    )
    df['F3評価'] = np.where(f3_cnt == 3, 'S', np.where(f3_cnt == 2, 'A', np.where(f3_cnt == 1, 'B', '-')))

    norm_scores, badges_list = [], []
    super_ranks, super_details, super_excl_reasons = [], [], []

    for _, r in df.iterrows():
        sc = 0.0
        bg = []

        cls = str(r['クラス'])
        cls_cat = str(r['クラス区分'])
        is_shogai = bool(r['is_障害'])
        is_handi = bool(r['is_ハンデ'])
        is_shinba = (cls_cat == '新馬')
        is_mishori = (cls_cat == '未勝利')
        is_1win_plus = (not is_shinba) and (not is_mishori) and (not is_shogai)
        is_young = is_2_3yo_race(cls, is_shogai=is_shogai)

        turf = str(r['芝ダ']).strip()
        prev_td = str(r['前芝ダ']).strip()
        curr_td = str(r['今芝ダ']).strip() or turf
        td_chg = f"{prev_td}→{curr_td}" if (prev_td in ('芝', 'ダ') and curr_td in ('芝', 'ダ')) else ''
        is_same_td = (prev_td in ('芝', 'ダ')) and (prev_td == curr_td)

        dist = int(r['距離']) if pd.notna(r['距離']) else 0
        dist_diff = r['距離差']
        waku = int(r['枠番']) if pd.notna(r['枠番']) else 0
        wt = r['前走馬体重'] if pd.notna(r['前走馬体重']) else np.nan
        kankaku = r['間隔'] if pd.notna(r['間隔']) else np.nan
        career = r['推定キャリア']
        prev_pop = r['前走人気_補完']
        p_ch = r['前着']
        p_diff = r['前走着差']
        p_3f = r['前走上3F順位']
        p_leg = str(r['前走脚質']).strip()
        is_cont = bool(r['継続騎乗'])

        f_val, f_rk = r['F指数'], r['F順']
        f3_rank = r['F3評価']
        s_rk = r['S順']
        a_val, a_rk = r['ARMS指数'], r['ARMS順']
        t_val, t_rk = r['TUA指数'], r['TUA順']
        c_rk = r['コース連順']
        fup = r['Fup2点']
        b_mo = r['生月']
        sire = str(r['種牡馬']).strip()
        bms = str(r['母父名']).strip()
        trainer = str(r['調教師']).strip()
        jo = str(r['場略']).strip()

        h4 = r['坂路4F']
        h4_rk = r['坂路4F順']
        h_cls = str(r['坂路分類'])
        h1_rk = r['坂路1F順']
        wk_h = r['土日坂路']
        w5 = r['ウッド5F']
        w1 = r['ウッド1F']
        w1_rk = r['ウッド1F順']
        sd_rank = r['SD信頼ランク']
        is_fhi_alo = bool(r['is_Fhi_Alo'])
        opp_t3 = r['相手次走3着内']
        opp_t5 = r['相手次走5着内']
        horse_disp_id = r['馬ID_表示']

        has_any_top3 = any(pd.notna(x) and x <= 3 for x in (f_rk, s_rk, a_rk, t_rk))

        # =================================================
        # 【ロジック②】通常ロジック（純粋バランス基礎指数：相手ヒモ・WIN5序列用）
        #  ※濃い単体武器を混ぜず、能力・連対バランスを保つ設計（V3.4.2）
        # =================================================
        if pd.notna(f_rk) and f_rk <= 3: sc += (4 - f_rk) * 8
        if pd.notna(s_rk) and s_rk <= 3: sc += (4 - s_rk) * 5
        if pd.notna(a_rk) and a_rk <= 3: sc += (4 - a_rk) * 6
        if pd.notna(t_rk) and t_rk <= 3: sc += (4 - t_rk) * 6

        if pd.notna(f_val) and f_val > 72:
            sc += 14
            bg.append(('F72+', 'b-gold'))
        elif f3_rank == 'S':
            sc += 10
            bg.append(('F3要件S', 'b-blue'))
        elif f3_rank == 'A':
            sc += 6
            bg.append(('F3要件A', 'badge'))

        if turf == 'ダ' and s_rk == 1 and waku >= 6 and pd.notna(wt) and wt >= 480:
            sc += (12 if is_1win_plus else 8)
            bg.append(('ダ食', 'b-gold'))
            if pd.notna(t_rk) and t_rk <= 3:
                sc += 4

        if f_rk == 1 and pd.notna(s_rk) and s_rk <= 3 and pd.notna(c_rk) and c_rk <= 3:
            sc += 8
            bg.append(('F1×S3×コース連', 'b-gold'))
        if turf == 'ダ' and f_rk == 1 and pd.notna(t_rk) and t_rk <= 3:
            sc += 6
            bg.append(('ダF1×TUA3', 'b-blue'))
        if a_rk == 1 and pd.notna(fup) and fup >= 5:
            sc += 10
            bg.append((f'ARMS1×Fup{int(fup)}', 'b-gold'))
        if sd_rank == 'S' and f_rk == 1 and a_rk == 1:
            sc += 8
            bg.append(('SD-S一致軸', 'b-gold'))
        if pd.notna(a_rk) and a_rk <= 3 and pd.notna(w5) and w5 <= 69.9 and pd.notna(wk_h) and wk_h <= 59.9:
            sc += 6
            bg.append(('C馬', 'b-purp'))

        # 基礎調教バランス加点（上限+14pt：能力序列を壊さない範囲）
        tr_b = 0
        if h_cls == 'A3':
            tr_b = max(tr_b, 10 if f_rk == 1 else 8)
            bg.append(('坂路A3', 'b-grn'))
        elif h_cls in ('A1', 'A2') and f_rk == 1:
            tr_b = max(tr_b, 5)
            bg.append((f'坂路{h_cls}', 'b-grn'))
        if pd.notna(w1) and w1 <= 11.4:
            tr_b = max(tr_b, 10 if f_rk == 1 else 7)
            bg.append((f'W1F{w1:.1f}', 'b-grn'))
        if h1_rk == 1 or w1_rk == 1:
            tr_b = min(14, tr_b + 3)
        sc += tr_b

        # 通常ロジックの減点（過度な押し出しを防ぎつつ警告バッジで明示）
        if pd.notna(fup) and fup == 1:
            sc -= 20
            bg.append(('⚠️Fup1(消候補)', 'b-red'))
        rel_1f = r.get('坂路rel1F', np.nan)
        w5_cnt = r.get('坂路w5頭数', 0)
        day_m1f = r.get('坂路日中央1F', np.nan)
        is_heavy_hanro = pd.notna(day_m1f) and (day_m1f >= 13.0)

        if h_cls == 'B1':
            if trainer in VIDEO_B1_EXEMPT_TRAINERS:
                bg.append(('B1例外厩舎(減点免除)', 'badge'))
            elif is_heavy_hanro:
                bg.append((f'重馬場B1免除(中央{day_m1f:.1f})', 'badge'))
            else:
                sc -= 10
                bg.append(('⚠️坂路B1失速', 'b-red'))

        # V3.4.3追加：前後5分1F相対差 +0.3秒以上遅い馬への警告（9年単回56.4%・通常スコアは歪めない）
        if pd.notna(rel_1f) and (w5_cnt >= 5) and (rel_1f >= 0.3):
            bg.append((f'⚠️周囲+{rel_1f:.1f}s遅(単56%)', 'b-red'))

        # 4フェーズ補助値（独立特注枠・警告判定で使用）
        prev_h4 = r.get('前日坂路4F', np.nan)
        w1_1w   = r.get('1週前W1F', np.nan)
        h1w_cls = str(r.get('1週前坂路分類', ''))
        hmid_cls = str(r.get('中間坂路分類', ''))

        # 時期別地雷・前日注意（通常スコアを歪めず警告バッジ表示のみ）
        if trainer == '池江泰寿' and h1w_cls == 'A2':
            bg.append(('⚠️池江1週前A2(地雷)', 'b-red'))
        if trainer == '福永祐一' and hmid_cls == 'A2':
            bg.append(('⚠️福永中間A2(地雷)', 'b-red'))
        if pd.notna(prev_h4) and trainer in VIDEO_PREVDAY_NG_TRAINERS and (prev_h4 <= 67.9):
            bg.append(('⚠️佐藤悠前日早め注意', 'b-red'))
        if td_chg == 'ダ→芝' and pd.notna(f_rk) and f_rk <= 3:
            sc -= 8
        if turf == 'ダ' and pd.notna(t_val) and t_val >= 190 and pd.notna(t_rk) and t_rk <= 3 and b_mo in (1, 2):
            sc -= 8

        # 母父・クッション値補助
        course_key = f'{jo}{turf}{dist}'
        track_key = f'{jo}{turf}'
        if (bms, course_key) in BMS_COURSE_BONUS: sc += 5
        elif (bms, track_key) in BMS_TRACK_BONUS: sc += 2
        if turf == '芝' and cushion_val is not None:
            if cushion_val >= 10.0:
                if sire in SIRE_HARD_UP: sc += 4
                elif sire in SIRE_HARD_DOWN: sc -= 4
            elif cushion_val <= 9.9 and sire in SIRE_SOFT_UP:
                sc += 3

        # =================================================
        # 【ロジック①】超最強ロジック（4ロジック統合・クラス別・地雷除外・S特注・SSブースト）
        # =================================================
        hit_levels = []   # list of (rank_str, detail_str)
        excl_notes = []   # list of exclusion reason strings

        # --- L1: 前走HL5着内7頭+ × 距離短縮 ---
        if pd.notna(opp_t5) and opp_t5 >= 7 and pd.notna(dist_diff) and dist_diff < 0:
            l1_ex = []
            if not (cls_cat == '未勝利' or (cls_cat == '3勝クラス' and not is_handi) or is_handi):
                l1_ex.append(f'対象外クラス({cls_cat})')
            if pd.notna(career) and career >= 16: l1_ex.append('16戦+')
            if td_chg == 'ダ→芝': l1_ex.append('ダ→芝')
            if pd.notna(p_ch) and p_ch <= 3: l1_ex.append('前走1-3着')
            if pd.notna(prev_pop) and prev_pop <= 5: l1_ex.append('前走1-5人気')
            if h_cls == 'B2': l1_ex.append('坂路B2')
            if pd.notna(kankaku) and kankaku <= 5: l1_ex.append('間隔5週↓')

            if l1_ex:
                excl_notes.append(f"L1除外:{','.join(l1_ex[:2])}")
            else:
                is_l1_s = (
                    (pd.notna(career) and career <= 3 and (is_same_td or p_leg in ('中', '後') or (pd.notna(p_3f) and p_3f >= 10)))
                    or (pd.notna(p_ch) and p_ch >= 10 and pd.notna(w5) and w5 <= 67.9)
                )
                if pd.notna(opp_t3) and opp_t3 >= 5:
                    hit_levels.append(('👑SS特注', f'L1:HL5着{int(opp_t5)}短縮×3着{int(opp_t3)}'))
                elif is_l1_s:
                    hit_levels.append(('🔥S特注', f'L1:HL5着{int(opp_t5)}短縮S'))
                else:
                    hit_levels.append(('💎クリーン', f'L1:HL5着{int(opp_t5)}短縮'))

        # --- L2: F大×A小のARMS1 ---
        if is_fhi_alo and a_rk == 1:
            l2_ex = []
            if is_handi or (cls_cat not in ('1勝クラス', '2勝クラス', '3勝クラス', '重賞')):
                l2_ex.append('ハンデ/対象外クラス')
            if pd.notna(kankaku) and kankaku <= 5: l2_ex.append('間隔5週↓')
            if is_cont: l2_ex.append('継続騎乗')
            if h_cls in ('B1', 'B2'): l2_ex.append(f'坂路{h_cls}')
            if h4_rk == 1: l2_ex.append('坂4F1位過剰')
            if pd.notna(p_diff) and (1.0 <= p_diff <= 1.9): l2_ex.append('着差1.0-1.9')

            if l2_ex:
                excl_notes.append(f"L2除外:{','.join(l2_ex[:2])}")
            else:
                h4_low = pd.isna(h4_rk) or (h4_rk >= 7)
                is_l2_s = (
                    (pd.notna(p_ch) and p_ch >= 4 and (td_chg == 'ダ→ダ' or h4_low))
                    or (pd.notna(career) and (8 <= career <= 15) and h4_low)
                )
                if is_l2_s:
                    hit_levels.append(('🔥S特注', 'L2:F大A小ARMS1(S)'))
                else:
                    hit_levels.append(('💎クリーン', 'L2:F大A小ARMS1'))

        # --- L3: 特選30厩舎 ---
        if trainer in TRAINER_BIAS_RULES:
            pat_code, tr_mode, tr_label = TRAINER_BIAS_RULES[trainer]
            if match_trainer_pattern(pat_code, h4, h_cls, wk_h, w5, w1) and (tr_mode == 'SOLO' or has_any_top3):
                l3_ex = []
                if is_shogai: l3_ex.append('障害')
                if h_cls == 'B1': l3_ex.append('坂路B1')
                if pd.notna(w5) and w5 >= 70.0: l3_ex.append('W70s+')
                if pd.notna(dist_diff) and dist_diff >= 400: l3_ex.append('大幅延長')
                if pd.notna(w1_rk) and w1_rk >= 4: l3_ex.append('W1F4位↓')
                if pd.notna(p_diff) and p_diff <= 0.0: l3_ex.append('前走勝')

                if l3_ex:
                    excl_notes.append(f"L3除外({tr_label}):{','.join(l3_ex[:2])}")
                else:
                    is_l3_s = (
                        (pd.notna(dist_diff) and dist_diff == 0 and td_chg == 'ダ→ダ')
                        or (h_cls in ('A3', 'B2') and pd.notna(h4_rk) and h4_rk <= 3)
                        or (pd.notna(kankaku) and kankaku >= 6 and pd.notna(dist_diff) and dist_diff == 0)
                    )
                    h_tag = '[ハンデ◎]' if is_handi else ''
                    if is_l3_s:
                        hit_levels.append(('🔥S特注', f'L3:{tr_label}{h_tag}'))
                    else:
                        hit_levels.append(('💎クリーン', f'L3:{tr_label}{h_tag}'))

        # --- L4: 最強3強 ---
        c_f72 = pd.notna(f_val) and (f_val > 72) and (turf == 'ダ') and (waku == 8) and is_young
        c_kyo = (jo == '京') and (turf == 'ダ') and (dist == 1200) and (s_rk == 1) and (waku >= 6) and pd.notna(wt) and (wt >= 480)
        c_z11 = pd.notna(kankaku) and (kankaku >= 12) and (h_cls == 'A3') and (horse_disp_id in z11_confirmed_ids)
        c_z11_cand = pd.notna(kankaku) and (kankaku >= 12) and (h_cls == 'A3') and (horse_disp_id not in z11_confirmed_ids)

        if c_f72 or c_kyo or c_z11:
            l4_name = 'F72ダ8枠' if c_f72 else ('京都ダ1200' if c_kyo else 'Z11確定')
            l4_ex = []
            if is_shogai: l4_ex.append('障害')
            if is_handi: l4_ex.append('ハンデ戦(即消)')
            if pd.notna(wt) and wt <= 479: l4_ex.append('479kg↓')
            if pd.notna(dist_diff) and (100 <= dist_diff <= 300): l4_ex.append('距離延長')
            if td_chg == 'ダ→芝': l4_ex.append('ダ→芝')
            if h_cls == 'B1': l4_ex.append('坂路B1')
            if pd.notna(w5) and w5 >= 70.0: l4_ex.append('W70s+')
            if p_leg == '後': l4_ex.append('前走後方')

            if l4_ex:
                excl_notes.append(f"L4除外({l4_name}):{','.join(l4_ex[:2])}")
            else:
                is_l4_s = (
                    (pd.notna(p_3f) and p_3f >= 6 and pd.notna(wk_h) and wk_h <= 59.9)
                    or (pd.notna(wt) and wt >= 500 and pd.notna(p_3f) and p_3f >= 6)
                    or (pd.notna(wt) and wt >= 500 and pd.notna(wk_h) and wk_h <= 59.9)
                )
                if pd.notna(opp_t3) and opp_t3 >= 5:
                    hit_levels.append(('👑SS特注', f'L4:{l4_name}×3着{int(opp_t3)}'))
                elif is_l4_s:
                    hit_levels.append(('🔥S特注', f'L4:{l4_name}(S)'))
                else:
                    hit_levels.append(('💎クリーン', f'L4:{l4_name}'))
        elif c_z11_cand:
            bg.append(('Z11候補(体重増でL4確定)', 'b-purp'))

        # --- L5（独立特注枠）: ⚡9年/5年実証済み 調教特注ロジック（通常スコアから完全分離） ---
        if not is_shogai:
            tr_hits = []
            is_1313_acc = bool(r.get('is_lap1313_acc', False))
            wk_h_cls = str(r.get('土日坂路分類', ''))
            has_wt_w = bool(r.get('has_水木W', False))
            wt_w1 = r.get('水木W1F', np.nan)

            # 【V3.4.3新設①】9年検証：13-13-11/12-11/12加速 × レース内1F 1位 × F1-3 or ARMS1-3（単回126〜180%）
            if is_1313_acc and (h1_rk == 1) and ((pd.notna(f_rk) and f_rk <= 3) or (pd.notna(a_rk) and a_rk <= 3)):
                idx_tag = 'F1' if f_rk == 1 else ('F1-3' if (pd.notna(f_rk) and f_rk <= 3) else 'ARMS1-3')
                tr_hits.append(f'13-13加速1F1位×{idx_tag}(9年単126-180%)')

            # 【V3.4.3新設②】9年検証：前日坂路 ≦67.9秒 × 超再現3厩舎（吉岡・田中博・千田：前後半とも除1頭100%超）
            if pd.notna(prev_h4):
                if trainer in VERIFIED_PREVDAY_3TRAINERS and (prev_h4 <= 67.9):
                    tr_hits.append(f'前日坂({prev_h4:.1f})×{trainer}(9年除1超)')
                elif trainer in VIDEO_PREVDAY_FAST_TRAINERS and (prev_h4 <= 67.9):
                    tr_hits.append(f'前日坂早め({prev_h4:.1f})')
                elif trainer in VIDEO_PREVDAY_SLOW_TRAINERS and (prev_h4 >= 70.0):
                    tr_hits.append(f'奥村前日遅め({prev_h4:.1f})')

            # 【V3.4.3新設③】9年検証：前後5分1F相対差 -0.7秒以下 × (坂路加速 or ARMS1-3)（後半単回105.9%）
            if pd.notna(rel_1f) and (w5_cnt >= 5) and (rel_1f <= -0.7):
                if (h_cls in ('A1', 'A2', 'A3')) or (pd.notna(a_rk) and a_rk <= 3):
                    tr_hits.append(f'±5分1F{rel_1f:.1f}s×加速/ARMS(後半106%)')

            # 【V3.4.3新設④】5年検証：前週土日坂路A3 × 当週水木ウッド1F ≦11.9秒（単回128.2%・除1頭111.6%）
            if (wk_h_cls == 'A3') and has_wt_w and pd.notna(wt_w1) and (wt_w1 <= 11.9):
                tr_hits.append(f'土日坂A3×水木W{wt_w1:.1f}(単128%)')

            # 【V3.4.3新設⑤】5年検証：前週土日坂路 × 当週水木ウッド × 超安定4厩舎（武英智・蛯名・鹿戸・武井）
            if pd.notna(wk_h) and has_wt_w and (trainer in VERIFIED_WKH_WTW_TRAINERS):
                tr_hits.append(f'土日坂×水木W×{trainer}(5年単106-173%)')

            # 既存の動画版・検証済み厩舎バイアス
            if trainer == '安田翔伍' and ((pd.notna(w1) and w1 <= 11.5) or (pd.notna(w1_1w) and w1_1w <= 11.5)):
                tr_hits.append('安田翔×W11.5↓(単174%)')
            if trainer == '中舘英二' and h_cls == 'A1':
                tr_hits.append('中舘×坂路A1(単139%)')
            if trainer == '奥村武' and pd.notna(w1) and w1 <= 11.5:
                tr_hits.append('奥村×W11.5↓(単117%)')
            if trainer == '鹿戸雄一' and (hmid_cls in ('A1', 'A2', 'A3') or (pd.notna(wk_h) and wk_h <= 59.9)) and not (pd.notna(wk_h) and has_wt_w):
                tr_hits.append('鹿戸×中間坂路(単104%)')
            if trainer == '矢作芳人' and turf == 'ダ' and pd.notna(w5):
                tr_hits.append('矢作×ダートW(直近125%)')

            for th in tr_hits:
                hit_levels.append(('⚡調教特注', f'⚡{th}'))

        # 最終の超最強ランク決定
        if hit_levels:
            hit_levels.sort(key=lambda x: SUPER_RANK_ORDER[x[0]])
            best_rk = hit_levels[0][0]
            det_str = ' / '.join([d for _, d in hit_levels])
            super_ranks.append(best_rk)
            super_details.append(det_str)
            super_excl_reasons.append(' / '.join(excl_notes))
        elif excl_notes:
            super_ranks.append('⚠️除外')
            super_details.append('')
            super_excl_reasons.append(' / '.join(excl_notes))
        else:
            super_ranks.append('-')
            super_details.append('')
            super_excl_reasons.append('')

        norm_scores.append(round(sc, 1))
        badges_list.append(bg)

    df['通常スコア'] = norm_scores
    df['通常順'] = df.groupby('レースキー')['通常スコア'].rank(ascending=False, method='min')
    df['バッジ'] = badges_list
    df['超最強ランク'] = super_ranks
    df['超最強詳細'] = super_details
    df['除外理由'] = super_excl_reasons
    df['超最強順キー'] = df['超最強ランク'].map(SUPER_RANK_ORDER)
    return df

# =========================================================
# 5. UI & 左サイドバー（ワンクリックモード切替）
# =========================================================
st.title("🏇 JRA競馬予想 V3.4.5（リポジトリCSV選択対応・49/51列自動・9年実証調教特注）")

def list_local_files(keywords, exclude_keywords=None, exts=("*.csv",), include_all_fallback=False):
    exclude_keywords = exclude_keywords or []
    all_files = []
    for ext in exts:
        all_files.extend(glob.glob(ext))
    all_files = sorted(set(all_files))
    matched = [
        f for f in all_files
        if all(k.lower() not in os.path.basename(f).lower() for k in exclude_keywords)
        and any(k.lower() in os.path.basename(f).lower() for k in keywords)
    ]
    if include_all_fallback:
        # キーワード外でも除外対象でないCSVは末尾に追加して選び漏れを防ぐ
        others = [
            f for f in all_files
            if f not in matched
            and all(k.lower() not in os.path.basename(f).lower() for k in exclude_keywords)
        ]
        matched.extend(others)
    matched.sort(key=lambda f: (
        0 if 'slim' in os.path.basename(f).lower() else 1,
        0 if 'full2026' in os.path.basename(f).lower() else 1,
        0 if '出馬表' in os.path.basename(f).lower() else 1,
        0 if '新gas' in os.path.basename(f).lower() else 1,
        -int(re.search(r'(\d{4})', os.path.basename(f)).group(1)) if re.search(r'(\d{4})', os.path.basename(f)) else 0,
        os.path.basename(f)
    ))
    return matched

main_candidates = list_local_files(
    ['新gas', '指数', '統合'],
    ['坂路', 'ウッド', 'cushion', 'master', 'train', '全期間', 'cross_4logics'],
    include_all_fallback=True
)
hanro_candidates = list_local_files(['坂路'], ['土日', 'master', 'train'])
wood_candidates = list_local_files(['ウッド'], ['master', 'train'])
wk_hanro_candidates = list_local_files(['土日'], ['master', 'train'])
master_candidates = list_local_files(['master_slim', 'master', 'integrated'], ['cross_4logics'], exts=("*.zip", "*.csv"))

with st.sidebar:
    st.header("🎯 表示モード（ワンクリック切替）")
    view_mode = st.radio(
        "モード選択",
        ["📊 全レース（通常＋特注）", "👑 超最強＋⚡調教特注のみ", "🎯 WIN5支援（10〜11R自動抽出）"],
        index=0
    )

    st.divider()
    st.header("📂 アップロード済みCSV選択")

    sel_main = st.selectbox(
        "全指数統合CSV",
        options=(main_candidates if main_candidates else ["（リポジトリに該当なし）"]),
        index=0,
        key="sb_main_csv"
    )
    sel_hanro = st.selectbox(
        "坂路調教CSV",
        options=["（使用しない）"] + hanro_candidates,
        index=(1 if hanro_candidates else 0),
        key="sb_hanro_csv"
    )
    sel_wood = st.selectbox(
        "ウッド調教CSV",
        options=["（使用しない）"] + wood_candidates,
        index=(1 if wood_candidates else 0),
        key="sb_wood_csv"
    )
    sel_wk_hanro = st.selectbox(
        "土日坂路CSV（任意）",
        options=["（使用しない）"] + wk_hanro_candidates,
        index=(1 if wk_hanro_candidates else 0),
        key="sb_wk_hanro_csv"
    )
    sel_master = st.selectbox(
        "マスターZIP/CSV",
        options=["（使用しない）"] + master_candidates,
        index=(1 if master_candidates else 0),
        key="sb_master_csv"
    )

    with st.expander("📤 手元のPCから一時アップロード（選択より優先）", expanded=False):
        up_main = st.file_uploader("全指数統合CSV（51列・49列ヘッダー付き両対応）", type=["csv"])
        up_hanro = st.file_uploader("坂路調教CSV（任意）", type=["csv"])
        up_wood = st.file_uploader("ウッド調教CSV（任意）", type=["csv"])
        up_wk_hanro = st.file_uploader("土日坂路CSV（C馬用・任意）", type=["csv"])
        up_master = st.file_uploader("マスターZIP/CSV（スリム版・完全版両対応）", type=["zip", "csv"])

main_src = up_main if up_main is not None else (sel_main if sel_main in main_candidates else None)
hanro_src = up_hanro if up_hanro is not None else (sel_hanro if sel_hanro != "（使用しない）" else None)
wood_src = up_wood if up_wood is not None else (sel_wood if sel_wood != "（使用しない）" else None)
wk_hanro_src = up_wk_hanro if up_wk_hanro is not None else (sel_wk_hanro if sel_wk_hanro != "（使用しない）" else None)
master_src = up_master if up_master is not None else (sel_master if sel_master != "（使用しない）" else None)

if main_src is None:
    st.info("左のサイドバーから全指数統合CSVをアップロードしてください。")
    st.stop()

df_raw, layout_name = load_integrated_csv(main_src)
if df_raw.empty:
    st.error("有効な出走データが見つかりませんでした。")
    st.stop()

df_tr, hanro_hits, wood_hits, wk_hits, prevday_hits, rel5_hits = merge_training_csv(
    df_raw, hanro_file=hanro_src, wood_file=wood_src, weekend_hanro_file=wk_hanro_src
)

hl_matched, hl3_5_cnt, hl5_7_cnt = 0, 0, 0
if master_src is not None:
    with st.spinner("マスターデータから前走HL・キャリア・前走人気を自動補完中..."):
        if isinstance(master_src, str):
            is_z = master_src.lower().endswith('.zip')
            mdf_slim = load_master_slim(master_src, is_zip=is_z)
        else:
            is_z = master_src.name.lower().endswith('.zip')
            mdf_slim = load_master_slim(master_src.getvalue(), is_zip=is_z)
        df_tr, hl_matched, hl3_5_cnt, hl5_7_cnt = merge_master_features(df_tr, mdf_slim)
else:
    df_tr['前走race_key'] = pd.Series(pd.NA, index=df_tr.index, dtype="object")
    df_tr['相手次走3着内'] = np.nan
    df_tr['相手次走5着内'] = np.nan
    df_tr['相手次走1着'] = np.nan
    df_tr['推定キャリア'] = np.nan
    df_tr['前走人気_補完'] = np.nan

z11_candidates = df_tr[(df_tr['間隔'] >= 12) & (df_tr['坂路分類'] == 'A3')]['馬ID_表示'].tolist()

with st.sidebar:
    st.divider()
    st.header("⚖️ Z11 当日馬体重増（L4確定）")
    if z11_candidates:
        z11_confirmed = st.multiselect("馬体重増で出走したZ11候補を選択", options=z11_candidates, default=[])
    else:
        st.caption("本日のZ11候補（12週+×坂路A3）は0頭です。")
        z11_confirmed = []

    st.divider()
    st.header("🔍 絞込オプション")
    sd_rank_filter = st.multiselect("SD信頼度ランク", ["S", "A", "B", "C", "新馬"], default=["S", "A", "B", "C", "新馬"])
    q_word = st.text_input("馬名・騎手・調教師 検索", placeholder="例: ルメール / 森秀行")
    hide_fup1 = st.checkbox("Fup1（消し）を除外", value=False)
    use_cv = st.checkbox("芝クッション値を適用する", value=False)
    cv_val = st.slider("当日クッション値", 6.5, 12.0, 9.5, 0.1, disabled=not use_cv)

df = evaluate_v34(df_tr, cushion_val=(cv_val if use_cv else None), z11_confirmed_ids=z11_confirmed)

ss_n = int((df['超最強ランク'] == '👑SS特注').sum())
s_n  = int((df['超最強ランク'] == '🔥S特注').sum())
c_n  = int((df['超最強ランク'] == '💎クリーン').sum())
tr_n = int((df['超最強ランク'] == '⚡調教特注').sum())
st.caption(
    f"読込: `{src_label(main_src)}` [{layout_name}] | マスター: `{src_label(master_src)}` (照合{hl_matched}/{len(df)}) | "
    f"👑SS:{ss_n} / 🔥S:{s_n} / 💎クリーン:{c_n} / ⚡調教特注:{tr_n} | "
    f"坂路:{hanro_hits} / ±5分:{rel5_hits} / 土日:{wk_hits} / 前日坂:{prevday_hits} / ウッド:{wood_hits}"
)

# モード別フィルタ
mask = pd.Series(True, index=df.index)
if view_mode == "👑 超最強＋⚡調教特注のみ":
    mask &= df['超最強ランク'].isin(SUPER_ACTIVE_RANKS)
elif view_mode == "🎯 WIN5支援（10〜11R自動抽出）":
    mask &= df['R番号'].isin([10, 11]) & (~df['is_障害'])

if sd_rank_filter:
    mask &= df['SD信頼ランク'].isin(sd_rank_filter)
if q_word.strip():
    kw = q_word.strip().lower()
    mask &= (
        df['馬名'].astype(str).str.lower().str.contains(kw, na=False)
        | df['騎手'].astype(str).str.lower().str.contains(kw, na=False)
        | df['調教師'].astype(str).str.lower().str.contains(kw, na=False)
    )
if hide_fup1:
    mask &= ~(df['Fup2点'] == 1)

df_f = df[mask].copy()
if df_f.empty:
    st.warning("現在のモード・条件に一致する馬がありません。左サイドバーのモードまたは絞込を変更してください。")
    st.stop()

dates = sorted(list(dict.fromkeys(df_f['日付_k'].tolist())), reverse=True)
sel_date = st.pills("開催日", dates, default=dates[0], key="sel_date_pill") if len(dates) > 1 else dates[0]
df_view = df_f[df_f['日付_k'] == sel_date].copy()

venues = list(dict.fromkeys(df_view['場略'].tolist()))
if len(venues) > 1:
    sel_venue = st.pills("開催場", ["すべて"] + venues, default="すべて", key="sel_venue_pill")
    if sel_venue and sel_venue != "すべて":
        df_view = df_view[df_view['場略'] == sel_venue].copy()

races = list(dict.fromkeys(df_view['場R_k'].tolist()))
if not races:
    st.warning("対象レースがありません。")
    st.stop()
if 'sel_race' not in st.session_state or st.session_state['sel_race'] not in races:
    st.session_state['sel_race'] = races[0]

tab1, tab2, tab3, tab4 = st.tabs(["📊 レース別（2階建て）", "👑 超最強一覧", "🎯 WIN5支援パネル", "🎫 買い目パック"])

with tab1:
    sel = st.pills("レース選択", races, default=st.session_state['sel_race'], key="p_tab1")
    if sel:
        st.session_state['sel_race'] = sel
    # レース別は該当レースの全馬を表示（超最強モードでも比較しやすいよう同レース全員を表示）
    sub_all = df[(df['日付_k'] == sel_date) & (df['場R_k'] == st.session_state['sel_race'])].copy()
    sort_by = st.radio("並び順", ["通常ロジック順位", "超最強ランク優先"], horizontal=True, key="sort_t1")
    if sort_by == "通常ロジック順位":
        sub = sub_all.sort_values(['通常スコア', '超最強順キー'], ascending=[False, True])
    else:
        sub = sub_all.sort_values(['超最強順キー', '通常スコア'], ascending=[True, False])

    r0 = sub.iloc[0]
    dist_txt = f"{int(r0['距離'])}m" if pd.notna(r0['距離']) else ""
    handi_txt = "【ハンデ戦】" if bool(r0['is_ハンデ']) else ""
    st.subheader(f"{r0['日付_k']} {r0['場R_k']}　{r0['クラス']}{handi_txt}　{r0['芝ダ']}{dist_txt}（{len(sub)}頭）")
    st.markdown(
        f'<span style="font-size:12px;">📐 <b>SD信頼度: {r0["SD信頼ランク"]}</b> '
        f'(F_z:{fmt_num(r0["F_sd_z"], "{:.1f}")} / A_z:{fmt_num(r0["ARMS_sd_z"], "{:.1f}")})　｜　'
        f'指数色分け：<span class="idx-r1">1位</span> <span class="idx-r2">2位</span> <span class="idx-r3">3位</span></span>',
        unsafe_allow_html=True
    )

    for _, row in sub.iterrows():
        srk = row['超最強ランク']
        if srk == '👑SS特注':   cls_css, srk_badge = 'horse-card-ss',  f'<span class="badge b-ss">👑SS特注: {row["超最強詳細"]}</span>'
        elif srk == '🔥S特注':  cls_css, srk_badge = 'horse-card-s',   f'<span class="badge b-s">🔥S特注: {row["超最強詳細"]}</span>'
        elif srk == '💎クリーン': cls_css, srk_badge = 'horse-card-cln', f'<span class="badge b-cln">💎クリーン: {row["超最強詳細"]}</span>'
        elif srk == '⚡調教特注': cls_css, srk_badge = 'horse-card-tr',  f'<span class="badge b-tr">⚡調教特注: {row["超最強詳細"]}</span>'
        elif srk == '⚠️除外':   cls_css, srk_badge = ('horse-card-top' if row['通常順'] <= 3 else 'horse-card-low'), f'<span class="badge b-excl">⚠️{row["除外理由"]}</span>'
        else:
            cls_css = 'horse-card-top' if row['通常順'] <= 3 else ('horse-card-hole' if row['通常順'] <= 5 else 'horse-card-low')
            srk_badge = ''

        b_html = srk_badge + ''.join(f'<span class="badge {c}">{t}</span>' for t, c in row['バッジ'])
        w_txt = f"{int(row['枠番'])}" if pd.notna(row['枠番']) else "-"
        u_txt = f"{int(row['馬番']):02d}" if pd.notna(row['馬番']) else "--"
        n_rk_txt = f"通常#{int(row['通常順'])}" if pd.notna(row['通常順']) else "通常#-"

        idx_html = " / ".join([
            fmt_idx_html("F", row['F指数'], row['F順'], f"[{row['F3評価']}]"),
            fmt_idx_html("S", row['S指数'], row['S順']),
            fmt_idx_html("ARMS", row['ARMS指数'], row['ARMS順']),
            fmt_idx_html("TUA", row['TUA指数'], row['TUA順']),
            fmt_idx_html("Fup2", row['Fup2表示'], row['Fup2順']),
            fmt_idx_html("コース連", row['コース連指数'], row['コース連順']),
        ])

        tr_txt = ''
        if pd.notna(row['坂路4F']): tr_txt += f" | 坂路 {row['坂路4F']:.1f}-{fmt_num(row['坂路1F'], '{:.1f}')}({row['坂路分類']})"
        if pd.notna(row['土日坂路']): tr_txt += f" | 土日 {row['土日坂路']:.1f}"
        if pd.notna(row.get('坂路rel1F', np.nan)) and (row.get('坂路w5頭数', 0) >= 5): tr_txt += f" [±5分:{row['坂路rel1F']:+.1f}s]"
        if pd.notna(row.get('前日坂路4F', np.nan)): tr_txt += f" | 前日坂 {row['前日坂路4F']:.1f}"
        if pd.notna(row['ウッド5F']): tr_txt += f" | W {row['ウッド5F']:.1f}-{fmt_num(row['ウッド1F'], '{:.1f}')}"

        hl_html = ''
        if pd.notna(row['相手次走3着内']) or pd.notna(row['相手次走5着内']):
            t3_n = int(row['相手次走3着内']) if pd.notna(row['相手次走3着内']) else 0
            t5_n = int(row['相手次走5着内']) if pd.notna(row['相手次走5着内']) else 0
            hl_cls = ' class="hl-hot"' if (t3_n >= 5 or t5_n >= 7) else ''
            hl_html = f' | <span{hl_cls}>相手3着:{t3_n}/5着:{t5_n}</span>'

        st.markdown(f"""
        <div class="{cls_css}">
          <span class="rank-pill">{n_rk_txt}</span>
          <b>{w_txt}枠 {u_txt}番 {row['馬名']}</b>
          （{row['騎手']} / {row['調教師']} / キャリア:{fmt_num(row['推定キャリア'])}）
          <span style="float:right;font-size:15px;font-weight:700;">通常 {row['通常スコア']} pt</span><br>
          <div style="font-size:12px;margin:4px 0;line-height:1.7;">
            {idx_html}<span style="opacity:0.88;">{tr_txt}{hl_html}</span>
          </div>
          {b_html}
        </div>
        """, unsafe_allow_html=True)

with tab2:
    st.subheader("👑 本日の特注該当馬（👑SS / 🔥S / 💎クリーン / ⚡調教特注）")
    sp_df = df[(df['日付_k'] == sel_date) & (df['超最強ランク'].isin(SUPER_ACTIVE_RANKS))].sort_values(['超最強順キー', '通常スコア'], ascending=[True, False])
    if sp_df.empty:
        st.info("本日の超最強ロジック該当馬は0頭です（通常ロジックまたは除外理由一覧を確認してください）。")
    else:
        cols_sp = ['場R_k', 'クラス区分', 'is_ハンデ', '超最強ランク', '超最強詳細', '通常順', '通常スコア', '馬番', '馬名', '騎手', '調教師', 'F指数', 'ARMS指数', '相手次走3着内', '相手次走5着内', '坂路分類']
        st.dataframe(sp_df[cols_sp], use_container_width=True, hide_index=True)

    st.divider()
    st.subheader("⚠️ 地雷・クラス条件で除外された候補馬（参考）")
    ex_df = df[(df['日付_k'] == sel_date) & (df['超最強ランク'] == '⚠️除外')].sort_values('通常スコア', ascending=False)
    if ex_df.empty:
        st.caption("除外馬はありません。")
    else:
        cols_ex = ['場R_k', 'クラス', '通常順', '通常スコア', '馬番', '馬名', '除外理由', 'F指数', 'ARMS指数', '相手次走5着内']
        st.dataframe(ex_df[cols_ex], use_container_width=True, hide_index=True)

with tab3:
    st.subheader("🎯 WIN5支援パネル（10〜11R 自動抽出・2階建て点数配分ガイド）")
    w5_df = df[(df['日付_k'] == sel_date) & (df['R番号'].isin([10, 11])) & (~df['is_障害'])].copy()
    if w5_df.empty:
        st.info("10〜11Rのデータが見つかりません。")
    else:
        w5_rows = []
        for rk, g in w5_df.groupby('場R_k', sort=False):
            g = g.sort_values('通常スコア', ascending=False)
            r0 = g.iloc[0]
            sup = g[g['超最強ランク'].isin(SUPER_ACTIVE_RANKS)]
            sup_str = ', '.join([f"{int(x['馬番'])}.{x['馬名']}({x['超最強ランク']})" for _, x in sup.iterrows()]) if not sup.empty else 'なし'
            top5 = ', '.join([f"{int(x['馬番'])}.{x['馬名']}({x['通常スコア']:.0f})" for _, x in g.head(5).iterrows()])
            if not sup.empty or r0['SD信頼ランク'] == 'S':
                guide = "1〜2点（節約ゾーン）"
            elif r0['SD信頼ランク'] in ('A', 'B') and not bool(r0['is_ハンデ']):
                guide = "2〜3点（標準）"
            else:
                guide = "4〜5点（波乱・手広く）"
            w5_rows.append({
                '場R': rk, 'クラス': r0['クラス'], 'ハンデ': 'H' if bool(r0['is_ハンデ']) else '-',
                'SD': r0['SD信頼ランク'], '推奨点数目安': guide,
                '👑超最強該当馬': sup_str, '通常ロジック上位5頭': top5
            })
        st.dataframe(pd.DataFrame(w5_rows), use_container_width=True, hide_index=True)

with tab4:
    sel4 = st.pills("対象レース切替", races, default=st.session_state['sel_race'], key="p_tab4")
    if sel4:
        st.session_state['sel_race'] = sel4
    sub4 = df[(df['日付_k'] == sel_date) & (df['場R_k'] == st.session_state['sel_race'])].sort_values('通常スコア', ascending=False)
    r4 = sub4.iloc[0]
    sup4 = sub4[sub4['超最強ランク'].isin(SUPER_ACTIVE_RANKS)].sort_values(['超最強順キー', '通常スコア'], ascending=[True, False])

    st.subheader(f"🎫 {st.session_state['sel_race']} 2階建て買い目パック（SD:{r4['SD信頼ランク']}）")
    budget_r = st.select_slider("1レース予算目安（円）", options=[1000, 1500, 2000, 3000, 5000], value=2000, key="b_tab4")

    if not sup4.empty:
        s0 = sup4.iloc[0]
        ax_u = int(s0['馬番'])
        partners = [int(u) for u in sub4['馬番'].dropna().tolist() if int(u) != ax_u]
        # 単勝40〜50%・馬連4点50〜60%の100円単位配分
        uma_per = max(100, int((budget_r * 0.55 // 4) // 100 * 100))
        tan_amt = max(100, budget_r - uma_per * 4)
        st.success(
            f"**{s0['超最強ランク']} 本線勝負**：`{ax_u}`番 {s0['馬名']}（{s0['超最強詳細']}）\n\n"
            f"▶ **本線① 単勝（厚張りメイン・回収実証227%）**：`{ax_u}`　【目安：**{tan_amt:,}円**】\n"
            f"▶ **本線② 馬連 4点流し（通常バランス上位4頭・回収実証115%）**：`{ax_u}` ー `{', '.join(map(str, partners[:4]))}`　【目安：**各{uma_per:,}円 × 4点 = {uma_per*4:,}円**】"
        )
        if len(sup4) >= 2:
            sub_axes = ', '.join([f"{int(x['馬番'])}番{x['馬名']}({x['超最強ランク']})" for _, x in sup4.iloc[1:].iterrows()])
            st.caption(f"💡 同レースの他の特注該当馬：{sub_axes}")
        with st.expander("📌 押さえ（任意）：3連複 軸1頭流し（10点）※回収効率84%のため少額推奨"):
            st.markdown(f"* **3連複 10点**：`{ax_u}` ー `{', '.join(map(str, partners[:5]))}`（各100円＝1,000円）")
    else:
        st.warning(
            "⚠️ **特注該当馬なし（平場は見送り推奨）**\n\n"
            "通常ロジックのみのレースは2026年実測で回収率77.9%（希釈要因）です。平場はケンし、WIN5対象レースやメイン戦など買う必要がある場合のみ下の参考買い目をご活用ください。"
        )

    top_u = [int(x) for x in sub4['馬番'].dropna().head(6).tolist()]
    if len(top_u) >= 6:
        u1, u2, u3, u4, u5, u6 = top_u[:6]
        with st.expander("📌 参考：通常ロジック標準フォーメーション（メイン戦・WIN5用）", expanded=False):
            st.markdown(f"""
            * **馬連 3点**：`{u1}` ー `{u2}, {u3}, {u4}`
            * **馬連 4点**：`{u1}` ー `{u2}, {u3}, {u4}, {u5}`
            * **3連複 フォーメーション（7点）**：`{u1}` ー `{u2}, {u3}` ー `{u2}, {u3}, {u4}, {u5}, {u6}`
            * **3連単 8点パック**：1・2着 `{u1} ⇄ {u2}` → 3着 `{u3}, {u4}, {u5}, {u6}`
            """)
