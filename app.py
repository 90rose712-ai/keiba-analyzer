import glob
import io
import os
import re
import zipfile
import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(page_title="JRA競馬予想 V3.3.3（マスター連携・HL5着短縮対応）", page_icon="🏇", layout="wide")

st.markdown("""
<style>
.horse-card-top  {background:#162b22;border-left:5px solid #2ecc71;padding:10px 14px;border-radius:8px;margin-bottom:8px;color:#fff;}
.horse-card-hole {background:#2b2316;border-left:5px solid #f39c12;padding:10px 14px;border-radius:8px;margin-bottom:8px;color:#fff;}
.horse-card-bomb {background:#2b1622;border-left:5px solid #e74c3c;padding:10px 14px;border-radius:8px;margin-bottom:8px;color:#fff;}
.horse-card-low  {background:#1c2128;border-left:5px solid #6e7681;padding:10px 14px;border-radius:8px;margin-bottom:8px;color:#c9d1d9;}
.badge {display:inline-block;padding:2px 7px;margin:2px 3px 2px 0;border-radius:12px;font-size:11px;font-weight:600;background:#30363d;color:#f0f6fc;}
.b-gold {background:#b8860b;color:#fff;}
.b-red  {background:#8b1e1e;color:#fff;}
.b-blue {background:#1f4e78;color:#fff;}
.b-grn  {background:#1e6b3a;color:#fff;}
.b-purp {background:#5a3b8c;color:#fff;}
.b-king {background:linear-gradient(90deg,#d4af37,#ff8c00);color:#111;font-weight:800;}
.idx-r1 {display:inline-block;background:#f1c40f;color:#111;font-weight:800;padding:1px 6px;border-radius:4px;margin:1px 2px;}
.idx-r2 {display:inline-block;background:#2980b9;color:#fff;font-weight:700;padding:1px 6px;border-radius:4px;margin:1px 2px;}
.idx-r3 {display:inline-block;background:#27ae60;color:#fff;font-weight:700;padding:1px 6px;border-radius:4px;margin:1px 2px;}
.idx-ot {display:inline-block;color:#c9d1d9;opacity:0.82;padding:1px 3px;margin:1px 1px;}
.hl-hot {color:#f1c40f;font-weight:700;}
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
            if r_int == 1:
                return f'<span class="idx-r1">{txt}</span>'
            if r_int == 2:
                return f'<span class="idx-r2">{txt}</span>'
            if r_int == 3:
                return f'<span class="idx-r3">{txt}</span>'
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
# 2B. マスターZIP/CSV 軽量キャッシュ読込＆前走ハイレベル自動判定
# =========================================================
@st.cache_data(show_spinner=False)
def load_master_slim(file_bytes_or_path, is_zip=False):
    cols_need = ['日付8', '場R', '馬名', '血統登録番号', '結果着順']
    mdf = None
    if is_zip:
        zf_src = io.BytesIO(file_bytes_or_path) if isinstance(file_bytes_or_path, (bytes, bytearray)) else file_bytes_or_path
        with zipfile.ZipFile(zf_src, 'r') as z:
            csv_names = [n for n in z.namelist() if n.lower().endswith('.csv')]
            if not csv_names:
                return pd.DataFrame()
            with z.open(csv_names[0]) as f:
                mdf = pd.read_csv(f, usecols=cols_need, low_memory=False)
    else:
        src = io.BytesIO(file_bytes_or_path) if isinstance(file_bytes_or_path, (bytes, bytearray)) else file_bytes_or_path
        mdf = read_csv_auto(src, header=0, usecols=cols_need)

    if mdf is None or mdf.empty:
        return pd.DataFrame()

    res_s = mdf['結果着順'].fillna('').astype(str).str.strip()
    mdf = mdf[~res_s.isin(['', '消', '除', 'nan'])].copy()
    zen = str.maketrans('０１２３４５６７８９', '0123456789')
    res_s = mdf['結果着順'].astype(str).str.strip()
    mdf['着順'] = pd.to_numeric(res_s.str.translate(zen).str.extract(r'^(\d+)')[0], errors='coerce')
    mdf.loc[res_s.isin(['止', '外', '失', '中']), '着順'] = 99
    mdf = mdf[mdf['着順'].notna()].copy()

    mdf['日付8'] = pd.to_numeric(mdf['日付8'], errors='coerce').astype(int)
    mdf['馬名_k'] = mdf['馬名'].apply(clean_name)
    mdf['血統登録番号'] = mdf['血統登録番号'].astype(str).str.strip()
    mdf['race_key'] = mdf['日付8'].astype(str) + '_' + mdf['場R'].astype(str).str.strip()
    mdf['win'] = (mdf['着順'] == 1).astype(np.int8)
    mdf['top3'] = (mdf['着順'] <= 3).astype(np.int8)
    mdf['top5'] = (mdf['着順'] <= 5).astype(np.int8)
    return mdf[['日付8', '場R', '馬名_k', '血統登録番号', 'race_key', 'win', 'top3', 'top5']].reset_index(drop=True)

def merge_high_level_prev(df, mdf):
    df['前走race_key'] = np.nan
    df['相手次走3着内'] = np.nan
    df['相手次走5着内'] = np.nan
    df['相手次走1着'] = np.nan
    if mdf is None or mdf.empty:
        return df, 0, 0, 0

    max_year = int(mdf['日付8'].max() // 10000)
    df['target_date8'] = df['日付_k'].apply(lambda s: parse_target_date8(s, default_year=max_year))

    # 対象日付ごとに直近3年分へ絞って高速計算（リークなし：next_date8 < target_date8）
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
        mapped_rk = df.loc[idx_mask, '馬名_k'].map(latest_prev['race_key'])
        df.loc[idx_mask, '前走race_key'] = mapped_rk

        prev_keys = set(mapped_rk.dropna().unique())
        m_opp_before = m_rec[(m_rec['race_key'].isin(prev_keys)) & (m_rec['next_date8'] < d8)]
        opp_t3 = m_opp_before.groupby('race_key')['next_top3'].sum().to_dict()
        opp_t5 = m_opp_before.groupby('race_key')['next_top5'].sum().to_dict()
        opp_w  = m_opp_before.groupby('race_key')['next_win'].sum().to_dict()

        df.loc[idx_mask, '相手次走3着内'] = mapped_rk.map(opp_t3).fillna(0).where(mapped_rk.notna())
        df.loc[idx_mask, '相手次走5着内'] = mapped_rk.map(opp_t5).fillna(0).where(mapped_rk.notna())
        df.loc[idx_mask, '相手次走1着'] = mapped_rk.map(opp_w).fillna(0).where(mapped_rk.notna())

    matched_n = int(df['前走race_key'].notna().sum())
    hl3_4_n = int((df['相手次走3着内'] >= 4).sum())
    hl5_7_n = int((df['相手次走5着内'] >= 7).sum())
    return df, matched_n, hl3_4_n, hl5_7_n

# =========================================================
# 3. 統合CSV・調教CSV読込
# =========================================================
def load_integrated_csv(file_or_path):
    raw = read_csv_auto(file_or_path, header=None)
    if raw is None or raw.empty:
        return pd.DataFrame(), '読込失敗'

    ncols = raw.shape[1]
    if ncols >= 51:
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

    is_sh = df['クラス'].astype(str).str.contains('新馬')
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
    df['is_Fhi_Alo'] = (~is_sh) & (df['F_sd_z'] >= F_SD_Z_Q60) & (df['ARMS_sd_z'] < A_SD_Z_Q40)

    # 取消・除外馬のみ除外（発走前の元順位・SDランクは繰り上げ・再計算しない）
    df['結果文字'] = df['結果着順'].astype(str).str.strip()
    df = df[~df['結果文字'].isin(['消', '除'])].copy()
    return df.reset_index(drop=True), layout_name

def merge_training_csv(df, hanro_file=None, wood_file=None, weekend_hanro_file=None):
    df['坂路4F'] = np.nan
    df['坂路2F'] = np.nan
    df['坂路1F'] = np.nan
    df['坂路分類'] = ''
    df['土日坂路'] = np.nan
    hanro_hits = 0
    weekend_hits = 0

    if hanro_file is not None:
        h = read_csv_auto(hanro_file, header=0)
        if h is not None and not h.empty:
            nm_col = _find_col(h.columns, ['馬名', 'horse'])
            t1_col = _find_col(h.columns, ['Time1', '坂路4F', '4F', '合計'])
            l2_col = _find_col(h.columns, ['Lap2', '坂路2F', '2F'])
            l1_col = _find_col(h.columns, ['Lap1', '坂路1F', '1F'])
            wd_col = _find_col(h.columns, ['曜日', 'day'])
            if nm_col and t1_col:
                h = h.copy()
                h['馬名_k'] = h[nm_col].apply(clean_name)
                h['t1'] = pd.to_numeric(h[t1_col], errors='coerce')
                h['l2'] = pd.to_numeric(h[l2_col], errors='coerce') if l2_col else np.nan
                h['l1'] = pd.to_numeric(h[l1_col], errors='coerce') if l1_col else np.nan
                h_valid = h[(h['t1'] >= 46.0) & (h['t1'] <= 69.9)].copy()

                h_best = h_valid.sort_values('t1').drop_duplicates('馬名_k').set_index('馬名_k')
                df['坂路4F'] = df['馬名_k'].map(h_best['t1'])
                df['坂路2F'] = df['馬名_k'].map(h_best['l2'])
                df['坂路1F'] = df['馬名_k'].map(h_best['l1'])
                df['坂路分類'] = [classify_hanro(l2, l1) for l2, l1 in zip(df['坂路2F'], df['坂路1F'])]
                hanro_hits = int(df['坂路4F'].notna().sum())

                if wd_col is not None and weekend_hanro_file is None:
                    h_wk = h_valid[h_valid[wd_col].astype(str).str.contains('土|日', na=False)]
                    if not h_wk.empty:
                        h_wk_best = h_wk.sort_values('t1').drop_duplicates('馬名_k').set_index('馬名_k')
                        df['土日坂路'] = df['馬名_k'].map(h_wk_best['t1'])
                        weekend_hits = int(df['土日坂路'].notna().sum())

    if weekend_hanro_file is not None:
        wk = read_csv_auto(weekend_hanro_file, header=0)
        if wk is not None and not wk.empty:
            nm_col = _find_col(wk.columns, ['馬名', 'horse'])
            t1_col = _find_col(wk.columns, ['土日坂路', 'Time1', '坂路4F', '4F', '合計'])
            if nm_col and t1_col:
                wk = wk.copy()
                wk['馬名_k'] = wk[nm_col].apply(clean_name)
                wk['t1'] = pd.to_numeric(wk[t1_col], errors='coerce')
                wk = wk[(wk['t1'] >= 46.0) & (wk['t1'] <= 69.9)].sort_values('t1').drop_duplicates('馬名_k')
                df['土日坂路'] = df['馬名_k'].map(wk.set_index('馬名_k')['t1'])
                weekend_hits = int(df['土日坂路'].notna().sum())

    df['ウッド5F'] = np.nan
    df['ウッド4F'] = np.nan
    df['ウッド1F'] = np.nan
    wood_hits = 0

    if wood_file is not None:
        w = read_csv_auto(wood_file, header=0)
        if w is not None and not w.empty:
            nm_col = _find_col(w.columns, ['馬名', 'horse'])
            w5_col = _find_col(w.columns, ['ウッド5F', '5F', 'Time1'])
            w4_col = _find_col(w.columns, ['ウッド4F', '4F'])
            w1_col = _find_col(w.columns, ['ウッド1F', '1F', 'Lap1'])
            if nm_col and (w5_col or w4_col):
                w = w.copy()
                w['馬名_k'] = w[nm_col].apply(clean_name)
                w['w5'] = pd.to_numeric(w[w5_col], errors='coerce') if w5_col else np.nan
                w['w4'] = pd.to_numeric(w[w4_col], errors='coerce') if w4_col else np.nan
                w['w1'] = pd.to_numeric(w[w1_col], errors='coerce') if w1_col else np.nan
                sort_col = 'w5' if w5_col else 'w4'
                w = w.sort_values(sort_col).drop_duplicates('馬名_k')
                wm = w.set_index('馬名_k')
                df['ウッド5F'] = df['馬名_k'].map(wm['w5'])
                df['ウッド4F'] = df['馬名_k'].map(wm['w4'])
                df['ウッド1F'] = df['馬名_k'].map(wm['w1'])
                wood_hits = int(df['ウッド5F'].notna().sum())

    df['坂路1F順'] = df.groupby('レースキー')['坂路1F'].rank(ascending=True, method='min')
    df['ウッド1F順'] = df.groupby('レースキー')['ウッド1F'].rank(ascending=True, method='min')
    return df, hanro_hits, wood_hits, weekend_hits

# =========================================================
# 4. V3.3.3 スコアリング（前走HL5着短縮＋HL3着巻返＋30厩舎＋頭数補正SD＋最強3強）
# =========================================================
def calc_v333_scores(df, cushion_val=None, z11_confirmed_ids=None):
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

    scores, badges_list, tiers, top3_tags = [], [], [], []
    for _, r in df.iterrows():
        sc = 0.0
        bg = []
        t3_tag = []
        cls = str(r['クラス'])
        turf = str(r['芝ダ']).strip()
        prev_td = str(r['前芝ダ']).strip()
        curr_td = str(r['今芝ダ']).strip() or turf
        dist = int(r['距離']) if pd.notna(r['距離']) else 0
        dist_diff = r['距離差']
        waku = int(r['枠番']) if pd.notna(r['枠番']) else 0
        wt = r['前走馬体重'] if pd.notna(r['前走馬体重']) else 0
        kankaku = r['間隔'] if pd.notna(r['間隔']) else 0
        f_val, f_rk = r['F指数'], r['F順']
        f3_rank = r['F3評価']
        s_rk = r['S順']
        a_val, a_rk = r['ARMS指数'], r['ARMS順']
        t_val, t_rk = r['TUA指数'], r['TUA順']
        c_rk = r['コース連順']
        fup = r['Fup2点']
        p_ch = r['前着']
        p_diff = r['前走着差']
        p_3f = r['前走上3F順位']
        b_mo = r['生月']
        sire = str(r['種牡馬']).strip()
        bms = str(r['母父名']).strip()
        trainer = str(r['調教師']).strip()
        jo = str(r['場略']).strip()
        h4 = r['坂路4F']
        h_cls = str(r['坂路分類'])
        h1_rk = r['坂路1F順']
        wk_h = r['土日坂路']
        w5 = r['ウッド5F']
        w1 = r['ウッド1F']
        w1_rk = r['ウッド1F順']
        f_gap = r['F差']
        f_sd_z = r['F_sd_z']
        a_sd_z = r['ARMS_sd_z']
        sd_rank = r['SD信頼ランク']
        is_fhi_alo = bool(r['is_Fhi_Alo'])
        opp_t3 = r['相手次走3着内']
        opp_t5 = r['相手次走5着内']
        horse_disp_id = r['馬ID_表示']

        is_shinba = '新馬' in cls
        is_mishori = '未勝利' in cls
        is_shogai = ('障' in cls) or ('JG' in cls)
        is_1win_plus = (not is_shinba) and (not is_mishori) and (not is_shogai)
        is_3win_plus = any(k in cls for k in ('3勝', '1600万', 'OP', 'オープン', 'L', 'リステッド', 'G1', 'G2', 'G3', 'GI', 'GII', 'GIII'))
        is_young = is_2_3yo_race(cls, is_shogai=is_shogai)

        is_short = (0 < dist <= 1400)
        is_mile_mid = (1500 <= dist <= 1800)
        is_mid_1500_2200 = (1500 <= dist <= 2200)
        is_wood_mid = pd.notna(w1) and (11.5 <= w1 <= 11.9)
        is_f70_tua1 = pd.notna(f_val) and (f_val >= 70) and (t_rk == 1)
        has_any_top3 = any(pd.notna(x) and x <= 3 for x in (f_rk, s_rk, a_rk, t_rk))
        is_same_td = (prev_td != '') and (prev_td != 'nan') and (prev_td == curr_td)
        is_td_change = (prev_td != '') and (prev_td != 'nan') and (prev_td != curr_td)
        exempt_b1_penalty = False

        # 基礎順位スコア
        if pd.notna(f_rk) and f_rk <= 3: sc += (4 - f_rk) * 8
        if pd.notna(s_rk) and s_rk <= 3: sc += (4 - s_rk) * 5
        if pd.notna(a_rk) and a_rk <= 3: sc += (4 - a_rk) * 6
        if pd.notna(t_rk) and t_rk <= 3: sc += (4 - t_rk) * 6

        # =================================================
        # 【第1階層】前走HL（5着7+短縮 & 3着4+巻返）・最強3強・頭数補正SD・30厩舎
        # =================================================

        # ★ V3.3.3：前走ハイレベル戦 統合判定（二重加点防止）
        hl5_bonus = 0
        hl3_bonus = 0
        hl5_penalty = 0

        # (A) 相手次走5着内 7頭以上 × 距離差・同馬場（前半111%→後半126%再現）
        if pd.notna(opp_t5) and opp_t5 >= 7:
            o5 = int(opp_t5)
            is_dist_short = pd.notna(dist_diff) and (dist_diff < 0)
            is_dist_long  = pd.notna(dist_diff) and (dist_diff > 0)
            has_at_top3 = (pd.notna(a_rk) and a_rk <= 3) or (pd.notna(t_rk) and t_rk <= 3)

            if is_dist_short and is_same_td:
                if has_at_top3:
                    hl5_bonus = 24
                    bg.append((f'👑HL5着{o5}頭×短縮×指数(単117%)', 'b-king'))
                    t3_tag.append(f'HL5着短縮×指数({o5})')
                else:
                    hl5_bonus = 14
                    bg.append((f'🔥HL5着{o5}頭×短縮同馬場(単118%)', 'b-gold'))
                    t3_tag.append(f'HL5着短縮({o5})')
            elif is_dist_long:
                hl5_penalty -= 12
                bg.append((f'⚠️HL5着{o5}頭×延長(消)', 'b-red'))
            if is_td_change:
                hl5_penalty -= 10
                bg.append((f'⚠️HL5着{o5}頭×芝ダ替(割引)', 'b-red'))

        # (B) 相手次走3着内 4頭以上 × 前走4着以下巻き返し（5年連続単100%超）
        if pd.notna(opp_t3) and opp_t3 >= 4:
            o3 = int(opp_t3)
            is_hl_train = (h_cls in ('A1', 'A2', 'A3')) or (pd.notna(w1) and w1 <= 11.4)
            if pd.notna(p_ch) and p_ch >= 4 and pd.notna(a_rk) and a_rk <= 3 and is_hl_train:
                hl3_bonus = 26 if p_ch >= 10 else 22
                if p_ch >= 10:
                    bg.append((f'🔥HL巻返大敗一変(3着{o3}頭)', 'b-king'))
                    t3_tag.append(f'HL巻返一変({o3})')
                else:
                    bg.append((f'🔥HL巻返×ARMS×調教(3着{o3}頭)', 'b-king'))
                    t3_tag.append(f'HL巻返×調教({o3})')
            elif pd.notna(p_ch) and p_ch >= 4 and pd.notna(a_rk) and a_rk <= 3:
                hl3_bonus = 10
                bg.append((f'📈HL巻返×ARMS(3着{o3}頭)', 'b-blue'))
                t3_tag.append(f'HL巻返×ARMS({o3})')
            elif hl5_bonus == 0 and hl5_penalty == 0:
                hl3_bonus = 4
                bg.append((f'前走HL(3着{o3}頭)', 'badge'))

        # HL加点の統合（両方強い場合は上限を抑えて重複ボーナス+6pt）
        if hl5_bonus > 0 and hl3_bonus >= 10:
            sc += max(hl5_bonus, hl3_bonus) + 6
        else:
            sc += max(hl5_bonus, hl3_bonus)
        sc += hl5_penalty

        # ★ 最強3強②：ダートで食う（京都ダ1200m特化 / 1勝〜重賞）
        if turf == 'ダ' and s_rk == 1 and waku >= 6 and wt >= 480:
            if is_1win_plus:
                sc += 50
                bg.append(('💣ダ食(1勝+)', 'b-gold'))
                t3_tag.append('ダ食(1勝+)')
            else:
                sc += 35
                bg.append(('💣ダ食(下級)', 'b-blue'))
            if pd.notna(t_rk) and t_rk <= 3:
                sc += 15
                bg.append(('×TUA3', 'b-gold'))
            if jo == '京' and dist == 1200:
                sc += 20
                bg.append(('👑最強:京都ダ1200(単184%)', 'b-king'))
                t3_tag.append('最強:京都ダ1200')

        if a_rk == 1 and pd.notna(fup) and fup >= 5:
            sc += 28
            bg.append((f'🏆ARMS1×Fup{int(fup)}', 'b-gold'))

        if bool(r['継続騎乗']) and pd.notna(fup) and fup >= 6 and is_3win_plus and pd.notna(p_ch) and (2 <= p_ch <= 5):
            sc += 15
            bg.append(('継続Fup上級', 'b-gold'))

        # ★ 最強3強①：F72超 × ダート8枠 × 2〜3歳戦
        if pd.notna(f_val) and f_val > 72:
            sc += 45
            bg.append(('👑F72+', 'b-gold'))
            if turf == 'ダ' and waku == 8:
                sc += 18
                if is_young:
                    sc += 12
                    bg.append(('👑最強:F72×ダ8枠若駒(勝53%)', 'b-king'))
                    t3_tag.append('最強:F72×ダ8枠若駒')
                else:
                    bg.append(('👑F72×ダ8枠(勝52%)', 'b-gold'))
                    t3_tag.append('F72×ダ8枠')
        elif f3_rank == 'S':
            sc += 14
            bg.append(('F3要件S', 'b-blue'))
        elif f3_rank == 'A':
            sc += 8
            bg.append(('F3要件A', 'badge'))
        elif f3_rank == 'B':
            sc += 4
            bg.append(('F3要件B(穴)', 'badge'))

        # ★ 最強3強③：Z11（12週以上休み明け × 坂路A3 × 当日馬体重増）
        if kankaku >= 12 and h_cls == 'A3':
            if horse_disp_id in z11_confirmed_ids:
                sc += 27
                bg.append(('👑最強:Z11確定(直近3年130%+)', 'b-king'))
                t3_tag.append('最強:Z11確定')
            else:
                sc += 15
                bg.append(('🔥Z11候補(体重増で確定)', 'b-purp'))
                t3_tag.append('Z11候補')

        # ★ 頭数補正SD特注
        if sd_rank == 'S' and f_rk == 1 and a_rk == 1:
            sc += 14
            bg.append(('💎SD-S級一致軸(複60%)', 'b-gold'))
            t3_tag.append('SD-S級一致軸')

        if is_fhi_alo and a_rk == 1:
            sc += (22 if turf == 'ダ' else 18)
            bg.append(('🎯F大×A小ARMS1(単100%)', 'b-king'))
            t3_tag.append('F大×A小ARMS1')
        elif (not is_shinba) and pd.notna(f_sd_z) and pd.notna(a_sd_z) and (f_sd_z < F_SD_Z_Q40) and (a_sd_z >= A_SD_Z_Q60) and a_rk == 1:
            sc += 20
            bg.append(('🔄非対称ARMS1(頭数補正)', 'b-gold'))

        # ★ 特選30厩舎バイアス
        if trainer in TRAINER_BIAS_RULES:
            pat_code, tr_mode, tr_label = TRAINER_BIAS_RULES[trainer]
            if match_trainer_pattern(pat_code, h4, h_cls, wk_h, w5, w1):
                if tr_mode == 'SOLO':
                    if has_any_top3:
                        sc += (18 if trainer in ('森秀行', '吉村圭司', '武英智', '安田翔伍', '寺島良', '斎藤誠') else 15)
                        bg.append((f'🔥{tr_label}◎', 'b-gold'))
                        t3_tag.append(f'厩舎勝負:{tr_label}')
                    else:
                        sc += 12
                        bg.append((f'💣{tr_label}(穴)', 'b-purp'))
                        t3_tag.append(f'厩舎穴:{tr_label}')
                elif tr_mode == 'IDX' and has_any_top3:
                    sc += 12
                    bg.append((f'🏇{tr_label}◎', 'b-grn'))

        # F70×TUA1
        if is_f70_tua1:
            if h_cls == 'A3':
                sc += 22
                bg.append(('👑F70×TUA1×A3(複80%)', 'b-gold'))
            elif h_cls == 'A2':
                sc += 18
                bg.append(('🏆F70×TUA1×A2(複99%)', 'b-gold'))
            elif h_cls in ('B1', 'B2', 'B3'):
                sc += 14
                exempt_b1_penalty = True
                bg.append(('⚡F70×TUA1×減速(単102%)', 'b-purp'))

        # 主要指数クロス
        if f_rk == 1 and pd.notna(s_rk) and s_rk <= 3 and pd.notna(c_rk) and c_rk <= 3:
            sc += 12
            bg.append(('F1×S3×コース連', 'b-gold'))
        if turf == 'ダ':
            if f_rk == 1 and pd.notna(t_rk) and t_rk <= 3:
                sc += 10
                bg.append(('ダF1×TUA3', 'b-blue'))
            elif t_rk == 1 and pd.notna(f_rk) and f_rk <= 3:
                sc += 8
                bg.append(('ダTUA1×F3', 'b-blue'))

        # C馬
        if pd.notna(a_rk) and a_rk <= 3 and pd.notna(w5) and w5 <= 69.9 and pd.notna(wk_h) and wk_h <= 59.9:
            sc += 12
            bg.append(('🌟C馬', 'b-purp'))

        # 調教加点（二重加点防止：上限+25pt排他）
        tr_bonus = 0
        if h_cls == 'A3':
            tr_bonus = max(tr_bonus, 22 if f_rk == 1 else 16)
            bg.append(('坂路A3', 'b-grn'))
        elif h_cls in ('A1', 'A2') and f_rk == 1:
            tr_bonus = max(tr_bonus, 10)
            bg.append((f'坂路{h_cls}', 'b-grn'))
        elif pd.notna(h4) and h4 <= 51.5 and h_cls in ('B2', 'B3'):
            tr_bonus = max(tr_bonus, 10)
            bg.append(('猛時計仕上げ', 'b-grn'))
        if pd.notna(w1) and w1 <= 11.4:
            tr_bonus = max(tr_bonus, 20 if f_rk == 1 else 14)
            bg.append((f'ウッド{w1:.1f}', 'b-grn'))
        if h1_rk == 1:
            tr_bonus = min(25, tr_bonus + 5)
            bg.append(('坂1F最速', 'b-grn'))
        elif w1_rk == 1:
            tr_bonus = min(25, tr_bonus + 5)
            bg.append(('ウ1F最速', 'b-grn'))
        sc += tr_bonus

        if f_rk == 1 and pd.notna(f_gap):
            if f_gap >= 5.2:
                bg.append(('断層F1(連軸)', 'b-blue'))
            elif f_gap <= 1.0:
                sc += 4
                bg.append(('混戦F1(妙味)', 'b-gold'))

        # =================================================
        # 【第2階層】強い減点・除外
        # =================================================
        if pd.notna(fup) and fup == 1:
            sc -= 50
            bg.append(('⚠️Fup1(消)', 'b-red'))
        if h_cls == 'B1' and not exempt_b1_penalty:
            sc -= 18
            bg.append(('⚠️坂路B1失速', 'b-red'))
        if prev_td == 'ダ' and curr_td == '芝' and pd.notna(f_rk) and f_rk <= 3:
            sc -= 8
            bg.append(('⚠️ダ→芝割引', 'b-red'))

        if turf == 'ダ' and pd.notna(t_val) and t_val >= 190 and pd.notna(t_rk) and t_rk <= 3:
            if b_mo in (1, 2):
                sc -= 10
                bg.append(('⚠️1-2月生', 'b-red'))
            elif pd.notna(s_rk) and s_rk <= 8:
                sc += 12
                bg.append(('🎯ダTUA190+', 'b-blue'))
        if pd.notna(p_ch) and p_ch == 2 and pd.notna(a_val) and a_val >= 120:
            sc -= 6
        if pd.notna(p_3f) and p_3f in (1, 2) and turf == 'ダ' and pd.notna(t_val) and t_val >= 190:
            sc -= 6

        # =================================================
        # 【第3階層】補助加点・コース特性
        # =================================================
        if pd.notna(a_val) and a_val >= 120 and (not is_shinba) and (not is_shogai):
            if r['ARMS120頭数'] <= 2:
                sc += 10
                bg.append(('ARMS120少数', 'b-blue'))
            if pd.notna(p_diff) and p_diff >= 0.6:
                sc += 6
                bg.append(('巻返0.6s+', 'b-blue'))
        if r['同馬番鞍数'] >= 2:
            sc += 3
            bg.append(('同馬番2鞍+', 'badge'))

        course_key = f'{jo}{turf}{dist}'
        track_key = f'{jo}{turf}'
        if (bms, course_key) in BMS_COURSE_BONUS:
            sc += 6
            bg.append(('母父コース◎', 'b-grn'))
        elif (bms, track_key) in BMS_TRACK_BONUS:
            sc += 3
            bg.append(('母父場○', 'badge'))

        if turf == 'ダ':
            if sire == 'ロードカナロア' and h_cls == 'A2' and (is_short or is_mile_mid):
                sc += 6
                bg.append(('ダカナロアA2◎', 'b-grn'))
            elif sire == 'シニスターミニスター' and h_cls in ('A1', 'A2') and is_mile_mid:
                sc += 6
                bg.append(('ダシニスタ中A◎', 'b-grn'))
            elif sire == 'ヘニーヒューズ' and h_cls == 'A2':
                if is_short:
                    sc += 6
                    bg.append(('ダヘニー短A2◎', 'b-grn'))
                elif is_mile_mid:
                    sc -= 4
                    bg.append(('⚠️ヘニー中A2割引', 'b-red'))
            elif sire == 'パイロ' and h_cls == 'B1' and is_mile_mid:
                bg.append(('パイロB1中距※', 'badge'))

            if jo == '名' and is_short and h_cls == 'A1':
                sc += 6
                bg.append(('中京ダ短×A1', 'b-blue'))
            elif jo == '福' and is_mile_mid and h_cls == 'A1':
                sc += 6
                bg.append(('福島ダ中×A1', 'b-blue'))
            elif jo == '中' and is_mile_mid and h_cls == 'A2':
                sc += 5
                bg.append(('中山ダ中×A2', 'b-blue'))

        if turf == '芝' and cushion_val is not None:
            if cushion_val >= 10.0:
                if sire in SIRE_HARD_UP:
                    sc += 5
                    bg.append(('硬馬場種牡馬◎', 'b-grn'))
                elif sire in SIRE_HARD_DOWN:
                    sc -= 5
                    bg.append(('硬馬場割引', 'b-red'))
            elif cushion_val <= 9.9 and sire in SIRE_SOFT_UP:
                sc += 4
                bg.append(('軟標種牡馬○', 'b-blue'))

            is_cv_std = (9.0 <= cushion_val <= 9.9)
            is_cv_hard = (cushion_val >= 10.0)
            s_top3 = (pd.notna(s_rk) and s_rk <= 3)
            if jo == '中' and is_mid_1500_2200 and h_cls == 'A1' and (is_cv_std or is_cv_hard):
                sc += 5
                bg.append(('中山芝中×A1◎', 'b-grn'))
            if jo == '阪' and is_mile_mid and s_top3 and h_cls == 'A2' and is_cv_std:
                sc += 6
                bg.append(('阪神芝×S3×A2', 'b-grn'))
            if jo == '中' and is_mile_mid and s_top3 and is_wood_mid and is_cv_hard:
                sc += 6
                bg.append(('中山芝硬×S3×W', 'b-grn'))
            if jo == '福' and is_short and s_top3 and h_cls == 'A1' and is_cv_std:
                sc += 6
                bg.append(('福島芝短×S3×A1', 'b-grn'))

        scores.append(round(sc, 1))
        badges_list.append(bg)
        tiers.append('TOP' if sc >= 70 else ('HOLE' if sc >= 40 else ('BOMB' if sc >= 20 else 'LOW')))
        top3_tags.append(' / '.join(t3_tag))

    df['V33スコア'] = scores
    df['バッジ'] = badges_list
    df['ランク'] = tiers
    df['特注タグ'] = top3_tags
    df['スコア順'] = df.groupby('レースキー')['V33スコア'].rank(ascending=False, method='min')
    return df

# =========================================================
# 5. UI & 左サイドバー
# =========================================================
st.title("🏇 JRA競馬予想 V3.3.3（マスター連携・HL5着短縮対応）")

def pick_csv(uploaded, keywords, exclude_keywords=None, exts=("*.csv",)):
    if uploaded is not None:
        return uploaded
    exclude_keywords = exclude_keywords or []
    files = []
    for ext in exts:
        files.extend(glob.glob(ext))
    files = [
        f for f in files
        if all(k.lower() not in os.path.basename(f).lower() for k in exclude_keywords)
        and any(k.lower() in os.path.basename(f).lower() for k in keywords)
    ]
    if not files:
        return None
    files.sort(key=lambda f: (
        0 if '新gas' in os.path.basename(f).lower() else 1,
        0 if '1227' in os.path.basename(f).lower() else 1,
        -int(re.search(r'(\d{4})', os.path.basename(f)).group(1)) if re.search(r'(\d{4})', os.path.basename(f)) else 0,
        os.path.basename(f)
    ))
    return files[0]

with st.sidebar:
    st.header("📂 データ読込")
    up_main = st.file_uploader("全指数統合CSV（旧51列・新GAS51列）", type=["csv"])
    up_hanro = st.file_uploader("坂路調教CSV（任意）", type=["csv"])
    up_wood = st.file_uploader("ウッド調教CSV（任意）", type=["csv"])
    up_wk_hanro = st.file_uploader("土日坂路CSV（C馬用・任意）", type=["csv"])
    up_master = st.file_uploader("過去マスターZIP/CSV（前走HL自動判定・任意）", type=["zip", "csv"])

main_src = pick_csv(up_main, ['新gas', '指数', '統合'], ['坂路', 'ウッド', 'cushion', 'master', 'train', '全期間'])
hanro_src = pick_csv(up_hanro, ['坂路'], ['土日', 'master', 'train'])
wk_hanro_src = pick_csv(up_wk_hanro, ['土日'], ['master', 'train'])
wood_src = pick_csv(up_wood, ['ウッド'], ['master', 'train'])
master_src = pick_csv(up_master, ['master', 'integrated'], [], exts=("*.zip", "*.csv"))

if main_src is None:
    st.info("左のサイドバーから全指数統合CSVをアップロードしてください。")
    st.stop()

df_raw, layout_name = load_integrated_csv(main_src)
if df_raw.empty:
    st.error("有効な出走データが見つかりませんでした。")
    st.stop()

df_tr, hanro_hits, wood_hits, wk_hits = merge_training_csv(
    df_raw, hanro_file=hanro_src, wood_file=wood_src, weekend_hanro_file=wk_hanro_src
)

# マスター連携（前走ハイレベル戦の自動判定）
hl_matched, hl3_4_cnt, hl5_7_cnt = 0, 0, 0
if master_src is not None:
    with st.spinner("マスターデータから前走ハイレベル戦（3着内・5着内）を自動判定中..."):
        if isinstance(master_src, str):
            is_z = master_src.lower().endswith('.zip')
            mdf_slim = load_master_slim(master_src, is_zip=is_z)
        else:
            is_z = master_src.name.lower().endswith('.zip')
            mdf_slim = load_master_slim(master_src.getvalue(), is_zip=is_z)
        df_tr, hl_matched, hl3_4_cnt, hl5_7_cnt = merge_high_level_prev(df_tr, mdf_slim)
else:
    df_tr['前走race_key'] = np.nan
    df_tr['相手次走3着内'] = np.nan
    df_tr['相手次走5着内'] = np.nan
    df_tr['相手次走1着'] = np.nan

z11_candidates = df_tr[(df_tr['間隔'] >= 12) & (df_tr['坂路分類'] == 'A3')]['馬ID_表示'].tolist()

with st.sidebar:
    st.divider()
    st.header("⚖️ Z11 当日馬体重増（確定）")
    if z11_candidates:
        z11_confirmed = st.multiselect(
            "馬体重増で出走したZ11候補を選択（+12pt昇格）",
            options=z11_candidates,
            default=[]
        )
    else:
        st.caption("本日のZ11候補（12週+×坂路A3）は0頭です。")
        z11_confirmed = []

    st.divider()
    st.header("📐 新SD信頼度・HL絞込")
    sd_rank_filter = st.multiselect(
        "頭数補正SDランク（S/A/B/C/新馬）",
        ["S", "A", "B", "C", "新馬"],
        default=["S", "A", "B", "C", "新馬"]
    )
    only_fhi_alo = st.checkbox("🎯 F大×A小（ARMS1狙いR）のみ", value=False)
    only_hl = st.checkbox("🔥 前走HL（3着4+ / 5着7+短縮）のみ", value=False)

    st.divider()
    st.header("🔍 基本指数検索欄")
    q_word = st.text_input("馬名・騎手・調教師・母父 検索", placeholder="例: ルメール / 森秀行")
    f_min = st.number_input("F指数 下限", value=0.0, step=5.0)
    arms_min = st.number_input("ARMS指数 下限", value=0.0, step=10.0)
    tua_min = st.number_input("TUA指数 下限", value=0.0, step=10.0)
    rank_max = st.selectbox("主要指数 順位上限（いずれか）", ["指定なし", "1位のみ", "2位以内", "3位以内", "5位以内"])
    score_min = st.slider("V3.3.3スコア 下限", -60.0, 180.0, -60.0, 5.0)

    st.divider()
    st.header("✒️ 印・特注検索欄")
    mark_word = st.text_input("印欄キーワード（印1〜4）", placeholder="例: ◎, ○, ▲, C, 1")
    tier_filter = st.multiselect("ランク絞込", ["TOP", "HOLE", "BOMB", "LOW"], default=["TOP", "HOLE", "BOMB", "LOW"])
    badge_word = st.text_input("バッジ・条件検索", placeholder="例: HL5着, HL巻返, 厩舎, 最強")
    only_special = st.checkbox("👑 最強3強・HL特注・SD特注・厩舎勝負のみ", value=False)
    hide_fup1 = st.checkbox("Fup1（消し）を除外", value=False)

    st.divider()
    use_cv = st.checkbox("芝クッション値を適用する", value=False)
    cv_val = st.slider("当日クッション値", 6.5, 12.0, 9.5, 0.1, disabled=not use_cv)

df = calc_v333_scores(
    df_tr,
    cushion_val=(cv_val if use_cv else None),
    z11_confirmed_ids=z11_confirmed
)

sp_cnt = int((df['特注タグ'] != '').sum())
fhi_alo_races = df[df['is_Fhi_Alo']]['レースキー'].nunique()
st.caption(
    f"読込: `{src_label(main_src)}` [{layout_name}] | 👑特注: {sp_cnt}頭 | 🎯F大×A小: {fhi_alo_races}R | "
    f"🔥前走HL: 3着4+={hl3_4_cnt}頭 / 5着7+={hl5_7_cnt}頭（照合{hl_matched}/{len(df)}） | "
    f"坂路: {hanro_hits}件 | 土日坂路: {wk_hits}件 | ウッド: {wood_hits}件"
)

mask = pd.Series(True, index=df.index)
if sd_rank_filter:
    mask &= df['SD信頼ランク'].isin(sd_rank_filter)
if only_fhi_alo:
    mask &= df['is_Fhi_Alo']
if only_hl:
    mask &= ((df['相手次走3着内'] >= 4) | ((df['相手次走5着内'] >= 7) & (df['距離差'] < 0)))
if q_word.strip():
    kw = q_word.strip().lower()
    mask &= (
        df['馬名'].astype(str).str.lower().str.contains(kw, na=False)
        | df['騎手'].astype(str).str.lower().str.contains(kw, na=False)
        | df['調教師'].astype(str).str.lower().str.contains(kw, na=False)
        | df['母父名'].astype(str).str.lower().str.contains(kw, na=False)
    )
if f_min > 0:
    mask &= df['F指数'].fillna(-1) >= f_min
if arms_min > 0:
    mask &= df['ARMS指数'].fillna(-1) >= arms_min
if tua_min > 0:
    mask &= df['TUA指数'].fillna(-1) >= tua_min
if rank_max != "指定なし":
    lim = {"1位のみ": 1, "2位以内": 2, "3位以内": 3, "5位以内": 5}[rank_max]
    mask &= (df['F順'] <= lim) | (df['S順'] <= lim) | (df['ARMS順'] <= lim) | (df['TUA順'] <= lim)
mask &= df['V33スコア'] >= score_min

if mark_word.strip():
    mw = mark_word.strip().lower()
    mask &= df['印_結合'].astype(str).str.lower().str.contains(mw, na=False)
if tier_filter:
    mask &= df['ランク'].isin(tier_filter)
if badge_word.strip():
    bw = badge_word.strip().lower()
    mask &= df['バッジ'].apply(lambda bg: any(bw in t.lower() for t, _ in bg))
if only_special:
    mask &= (df['特注タグ'] != '')
if hide_fup1:
    mask &= ~(df['Fup2点'] == 1)

df_f = df[mask].copy()
if df_f.empty:
    st.warning("検索条件に一致する馬がありません。サイドバーの条件を緩めてください。")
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
    st.warning("選択条件に一致するレースがありません。")
    st.stop()

if 'sel_race' not in st.session_state or st.session_state['sel_race'] not in races:
    st.session_state['sel_race'] = races[0]

tab1, tab2, tab3, tab4 = st.tabs(["📊 レース別", "🎯 全R狙い目＆特注", "🎫 馬券パック", "🔎 検索結果一覧"])

with tab1:
    sel = st.pills("レース選択", races, default=st.session_state['sel_race'], key="p_tab1")
    if sel:
        st.session_state['sel_race'] = sel
    sub = df_view[df_view['場R_k'] == st.session_state['sel_race']].sort_values('V33スコア', ascending=False)
    r0 = sub.iloc[0]
    dist_txt = f"{int(r0['距離'])}m" if pd.notna(r0['距離']) else ""
    gap_txt = f" | F差:{r0['F差']:.1f}" if pd.notna(r0['F差']) else ""
    sd_txt = f"SD:{r0['SD信頼ランク']} (F_z:{fmt_num(r0['F_sd_z'], '{:.1f}')} / A_z:{fmt_num(r0['ARMS_sd_z'], '{:.1f}')})"
    st.subheader(f"{r0['日付_k']} {r0['場R_k']} {r0['クラス']} {r0['芝ダ']}{dist_txt}（{len(sub)}頭）")
    st.markdown(
        f'<span style="font-size:12px;opacity:0.9;">📐 <b>{sd_txt}</b>{gap_txt} ｜ 指数順位色分け：'
        f'<span class="idx-r1">1位</span> <span class="idx-r2">2位</span> <span class="idx-r3">3位</span></span>'
        + ('<br><span style="font-size:12px;color:#f1c40f;font-weight:700;">🎯 F大×A小（ARMS1単勝＋馬連F1〜4位流し推奨R）</span>' if bool(r0['is_Fhi_Alo']) else ''),
        unsafe_allow_html=True
    )

    for _, row in sub.iterrows():
        cls_css = {'TOP': 'horse-card-top', 'HOLE': 'horse-card-hole', 'BOMB': 'horse-card-bomb'}.get(row['ランク'], 'horse-card-low')
        b_html = ''.join(f'<span class="badge {c}">{t}</span>' for t, c in row['バッジ'])
        w_txt = f"{int(row['枠番'])}" if pd.notna(row['枠番']) else "-"
        u_txt = f"{int(row['馬番']):02d}" if pd.notna(row['馬番']) else "--"
        mark_txt = f" [印:{row['印_結合']}]" if row['印_結合'] else ""

        idx_html = " / ".join([
            fmt_idx_html("F", row['F指数'], row['F順'], f"[{row['F3評価']}]"),
            fmt_idx_html("S", row['S指数'], row['S順']),
            fmt_idx_html("ARMS", row['ARMS指数'], row['ARMS順']),
            fmt_idx_html("TUA", row['TUA指数'], row['TUA順']),
            fmt_idx_html("Fup2", row['Fup2表示'], row['Fup2順']),
            fmt_idx_html("コース連", row['コース連指数'], row['コース連順']),
            fmt_idx_html("バランス", row['バランス指数'], row['バランス順']),
        ])

        tr_txt = ''
        if pd.notna(row['坂路4F']):
            tr_txt += f" | 坂路 {row['坂路4F']:.1f}-{fmt_num(row['坂路1F'], '{:.1f}')}({row['坂路分類']})"
        if pd.notna(row['土日坂路']):
            tr_txt += f" | 土日 {row['土日坂路']:.1f}"
        if pd.notna(row['ウッド5F']):
            tr_txt += f" | W {row['ウッド5F']:.1f}-{fmt_num(row['ウッド1F'], '{:.1f}')}"

        hl_html = ''
        if pd.notna(row['相手次走3着内']) or pd.notna(row['相手次走5着内']):
            t3_n = int(row['相手次走3着内']) if pd.notna(row['相手次走3着内']) else 0
            t5_n = int(row['相手次走5着内']) if pd.notna(row['相手次走5着内']) else 0
            w_n = int(row['相手次走1着']) if pd.notna(row['相手次走1着']) else 0
            hl_cls = ' class="hl-hot"' if (t3_n >= 4 or t5_n >= 7) else ''
            hl_html = f' | <span{hl_cls}>前走相手 3着:{t3_n} / 5着:{t5_n} (1着:{w_n})</span>'

        st.markdown(f"""
        <div class="{cls_css}">
          <b>{w_txt}枠 {u_txt}番 {row['馬名']}</b>{mark_txt}
          （{row['騎手']} / {row['調教師']} / 母父:{row['母父名']}）
          <span style="float:right;font-size:16px;font-weight:700;">{row['V33スコア']} pt</span><br>
          <div style="font-size:12px;margin:4px 0;line-height:1.7;">
            {idx_html}<span style="opacity:0.88;">{tr_txt}{hl_html}</span>
          </div>
          {b_html}
        </div>
        """, unsafe_allow_html=True)

with tab2:
    st.subheader("👑 本日の最強3強・前走HL（5着短縮/3着巻返）・頭数補正SD特注・特選厩舎")
    sp_picks = df_view[df_view['特注タグ'] != ''].sort_values('V33スコア', ascending=False)
    if sp_picks.empty:
        st.info("選択範囲に該当馬はありません。")
    else:
        sp_cols = ['日付_k', '場R_k', 'SD信頼ランク', 'クラス', '芝ダ', '距離', '距離差', '枠番', '馬番', '馬名', '調教師', '特注タグ', 'V33スコア', 'F指数', 'ARMS指数', 'TUA順', '前着', '相手次走3着内', '相手次走5着内', '坂路分類']
        st.dataframe(sp_picks[sp_cols], use_container_width=True, hide_index=True)

    st.divider()
    st.subheader("🎯 全R狙い目（V3.3.3スコア60pt以上）")
    picks = df_view[df_view['V33スコア'] >= 60].sort_values('V33スコア', ascending=False)
    if picks.empty:
        st.info("該当馬はありません。")
    else:
        cols = ['日付_k', '場R_k', 'SD信頼ランク', '芝ダ', '距離', '距離差', '馬番', '馬名', '調教師', '特注タグ', '騎手', 'V33スコア', 'F指数', 'F3評価', 'S順', 'ARMS指数', 'TUA指数', '相手次走3着内', '相手次走5着内', '坂路分類', 'ウッド1F']
        st.dataframe(picks[cols], use_container_width=True, hide_index=True)

with tab3:
    sel3 = st.pills("対象レース切替", races, default=st.session_state['sel_race'], key="p_tab3")
    if sel3:
        st.session_state['sel_race'] = sel3
    sub3_all = df[(df['日付_k'] == sel_date) & (df['場R_k'] == st.session_state['sel_race'])].sort_values('V33スコア', ascending=False)
    r3 = sub3_all.iloc[0]
    top_u = [int(x) for x in sub3_all['馬番'].dropna().head(6).tolist()]

    st.subheader(f"🎫 {st.session_state['sel_race']} 推奨フォーメーション（SDランク：{r3['SD信頼ランク']}）")

    # 前走HL5着短縮特注馬がいる場合のガイド
    hl5_sp = sub3_all[sub3_all['特注タグ'].str.contains('HL5着短縮', na=False)]
    if not hl5_sp.empty:
        hl5_list = ' / '.join([f"`{int(x['馬番'])}`番 {x['馬名']}(5着内{int(x['相手次走5着内'])}頭・距離差{int(x['距離差'])})" for _, x in hl5_sp.iterrows()])
        st.success(f"👑 **前走HL5着内7頭+ × 距離短縮 × 同馬場 特注馬あり（前後半とも単回110〜128%再現）**：{hl5_list} → 単勝・馬連軸／ヒモ本線に最優先で組み込んでください。")

    # 前走HL3着巻返特注馬がいる場合のガイド
    hl3_sp = sub3_all[sub3_all['特注タグ'].str.contains('HL巻返', na=False)]
    if not hl3_sp.empty:
        hl3_list = ' / '.join([f"`{int(x['馬番'])}`番 {x['馬名']}(3着内{int(x['相手次走3着内'])}頭)" for _, x in hl3_sp.iterrows()])
        st.success(f"🔥 **前走ハイレベル戦巻き返し特注馬あり（5年連続単回100%超ゾーン）**：{hl3_list} → 単勝・馬連ヒモ本線に必ず組み込んでください。")

    if bool(r3['is_Fhi_Alo']):
        a1_rows = sub3_all[sub3_all['ARMS順'] == 1].sort_values('F指数', ascending=False)
        if not a1_rows.empty:
            a1_u = int(a1_rows.iloc[0]['馬番'])
            a1_name = a1_rows.iloc[0]['馬名']
            f_partners = [int(u) for u in sub3_all.sort_values(['F指数', 'ARMS指数'], ascending=False)['馬番'].dropna().tolist() if int(u) != a1_u]
            p3 = ', '.join(map(str, f_partners[:3]))
            p4 = ', '.join(map(str, f_partners[:4]))
            st.success(
                f"🎯 **F大×A小 特注レース（頭数補正版：ARMS1単勝 通算100.3% / ダート105.2%）**\n\n"
                f"* **単勝（主軸）**：`{a1_u}`番 {a1_name}（特に2〜6番人気で高期待値）\n"
                f"* **馬連 3点流し（F1〜3位）**：`{a1_u}` ー `{p3}`\n"
                f"* **馬連 4点流し（F1〜4位・推奨）**：`{a1_u}` ー `{p4}`\n"
                f"* ※ARMS2〜4位流し・3連複は検証で低回収のため非推奨"
            )

    top1_tag = str(r3['特注タグ'])
    if 'F72×ダ8枠' in top1_tag:
        st.success("👑 **最強3強①（F72×ダート8枠）軸**：勝率50%超の鉄板級。単勝＋馬連＋3連単1着固定（12点パック）が最有力です。")
    elif '京都ダ1200' in top1_tag:
        st.success("💣 **最強3強②（京都ダ1200ダ食）軸**：改修後単回収184%ゾーン。単勝・馬連を厚めに勝負できます。")
    elif 'Z11確定' in top1_tag:
        st.success("🔥 **最強3強③（Z11確定）軸**：直近3年単回収130%超。単勝・複勝＋3連複軸での妙味が抜群です。")
    elif 'Z11候補' in top1_tag:
        st.info("⚖️ **Z11候補あり**：当日馬体重が前走比プラスなら左サイドバーでチェックを入れてください（Z11確定へ昇格）。")
    elif r3['SD信頼ランク'] == 'S':
        st.info("💎 **SD信頼度S級（F1=ARMS1一致×高ARMS_sd）**：3着内率約60%の高信頼レース。馬連・3連複の軸として堅実です。")
    elif r3['SD信頼ランク'] == 'C':
        st.warning("⚠️ **SD信頼度C級（拮抗レース）**：上位が僅差のため、特注根拠が薄い場合は見送りまたは少額抑えを推奨します。")

    if len(top_u) >= 6:
        u1, u2, u3, u4, u5, u6 = top_u[:6]
        st.markdown(f"""
        **標準スコア順フォーメーション**
        * **馬連 3点パック**：`{u1}` ー `{u2}, {u3}, {u4}`
        * **馬連 4点パック**：`{u1}` ー `{u2}, {u3}, {u4}, {u5}`
        * **3連単 8点パック**：1・2着 `{u1} ⇄ {u2}` → 3着 `{u3}, {u4}, {u5}, {u6}`
        * **3連単 12点パック**：1着 `{u1}` → 2着 `{u2}, {u3}, {u4}` → 3着 `{u2}, {u3}, {u4}, {u5}, {u6}`
        """)
    else:
        st.write("出走頭数が不足しているためフォーメーションを省略します。")

with tab4:
    st.subheader(f"🔎 検索ヒット一覧（{len(df_f)}頭）")
    cols4 = ['日付_k', '場R_k', 'SD信頼ランク', 'F_sd_z', 'ARMS_sd_z', '馬番', '馬名', '調教師', '特注タグ', '印_結合', '騎手', 'ランク', 'V33スコア', 'F指数', 'F順', 'ARMS指数', 'ARMS順', 'TUA順', '距離差', '前着', '相手次走3着内', '相手次走5着内', '相手次走1着', '坂路分類']
    st.dataframe(df_f.sort_values('V33スコア', ascending=False)[cols4], use_container_width=True, hide_index=True)
