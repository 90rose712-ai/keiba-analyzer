import csv
import datetime
import glob
import io
import os
import re
import unicodedata
import numpy as np
import pandas as pd
import streamlit as st
try:
    from sklearn.ensemble import HistGradientBoostingClassifier
    HAS_SKLEARN = True
except ImportError:
    HAS_SKLEARN = False

# ==============================================================================
# 競馬予想10 クッション値Vr 完全統合Webアプリケーション【V3.1-Pure 連続値AI(65特徴量)×確認バッジ2種×本日の厳選5Rタブ版】
# - V2.3 スマホ最適化UI完全固定（キーボード立ち上がり防止・バッジ縦潰れ防止）
# - GitHub内統合CSVの日付降順ソート＆最新ファイル自動初期ロード（38/42/46/49列全対応）
# - 開催場頭文字ボタン＋1〜12Rボタン常時表示（スマホでも縦積みにならず極小6列固定）
# - サイドバー下部：主要5指数（F / Fup2 / ARMS / TUA / S）1〜3位抽出フィルター
# - V2.5 再集計動的スコア＆8大新特注バッジ完全搭載
# - V2.8 全期間データ検証に基づく危険馬判定＆自動除外ロジック最適化
#   ① ⚠️人気F陥落は「F順位6位以下」のみに限定し-10pt（黄信号：軸回避・相手許可）へ適正化
#   ② 1〜3番人気は危険判定でも3列目（連下）まで残し、2〜3着粘りの取りこぼしを防止
#   ③ 激危険（完全自動除外）を「4番人気以下×減点-25pt以下」または「Fup2=1点(F65未満)」へ最適化
# - V2.8 坂路減速ラップ(B1〜B3)の減点を適正化
#   ④ 加速特化厩舎（杉山・矢作・松永幹）のみ⚠️減速ラップ(B)で-10pt減点、その他厩舎は参考バッジ(0pt)
# - V2.8 全期間検証（4,566R）で再現性確認済みの標準偏差・1-2位差シグナルを統合
#   ⑤ 抜出レース表示（F指数1位-2位差 ≧ 7pt / 11pt）をバナー＆F1位軸信頼度に反映
#   ⑥ 中穴妙味シグナル（F母標準偏差 ≧ 16.5 × F1位が2〜3番人気）をバッジ＆加点表示
#   ⑦ F団子警戒表示（14頭以上 × F母標準偏差 < 11.5）をバナー＆馬券パックで警告
# - V2.8 時系列アウトオブサンプル検証（1,884R）で再現性確認済みの大枠構造ルールを統合（S級130pt版）
#   ⑧ 大枠特注5条件（+12pt・重複上限+20pt）：芝×ARMS120+(1-3位) / 京都芝×ARMS1 / 芝〜1200×S1 / ダ1500-1600×TUA1 / 中京ダ×TUA1
#   ⑨ 大枠地雷2条件（参考警告バッジのみ0pt）：ダ2100m+×TUA/ARMS1 / 芝〜1200×F1
#   ⑩ S級グレード判定しきい値：S_GRADE_THRESHOLD = 130.0
# - V2.8.1 ARMS120+／非対称ARMS1の激危険（自動除外）免除ルールを追加
#   ⑪ Fup2≧2 かつ (ARMS≧120 / 🔄非対称ARMS1 / ダート×TUA1位) の馬は激危険自動除外を免除し、紐穴・3列目へ残す
# - V2.9 芝/ダート別 特化種牡馬×ARMS/TUA統合＆厳選ARMS/TUA特注パック（S1/S2）新設
#   ⑫ 芝ARMS120+(1-3位)×芝特化6種牡馬 / ダ(ARMS120+ or TUA190+ 1-3位)×ダート特化6種牡馬に+12pt加点
#   ⑬ 厳選ARMS/TUA特注馬（ダートは2100m+＆前走馬体重439kg以下カット、芝は馬体重足切りなし）を強化pt≧18で抽出
#   ⑭ 馬券パックタブにS1(特注1頭軸単勝・馬連流し)＆S2(F1/S1×特注クロス3連複)専用枠とFup役割ラベル(👑堅実軸/💣爆弾特注)を表示
# - V3.0 連続値AI（HistGradientBoostingClassifier）＋接戦度自動切替＋単勝・馬連70%重視シンプル構成を完全統合
#   ⑮ 全期間CSVから起動時に連続値AI（勝率・3着内率モデル）を自動学習＆キャッシュ（しきい値の崖を完全廃止）
#   ⑯ AI 1位−2位の勝率差(gap12)で『🚀明確抜出(1頭軸勝負)』『⚖️標準』『⚠️接戦(見送り/W軸BOX)』を自動切替
#   ⑰ AI上位4頭以内 × V2.9厳選AT特注を『🌟V3.1ハイブリッド特注』として強調＆単勝・馬連重視パックを表示
# - V3.1-Pure 安全6列（前走着順/間隔/前走脚質+展開/クラス/芝ダ替/ブリンカー）＋枠順（65特徴量）統合
#   ⑱ 発走前に欠損のない安全6列のみ追加（印・前走相手次走2列はAI学習から除外）。旧21列CSVでもV3.0互換で自動稼働
#   ⑲ ノートブック確認バッジ2種（🎯確認:ARMS堅軸 / 🔥確認:F72+ダ8枠）を後段確認用として表示（スコア非変更）
#   ⑳ 『🏆 本日の厳選5R』タブ新設（本線: V3.1 AI抜出上位3R ＋ 特注: AI4内×厳選AT裏付け上位2R・予算自動配分）
# ==============================================================================

st.set_page_config(
    page_title="競馬予想10 クッション値Vr - V3.1-Pure完成版システム",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ==============================================================================
# V2.3 スマホ最適化UI CSS（完全固定＋V2.6コンパクトボタンUIスタイル）
# ==============================================================================
st.markdown(
    """
<style>
/* スマホでセレクトボックスをタップした際のソフトウェアキーボード立ち上がり完全防止 */
div[data-baseweb="select"] input {
    inputmode: none !important;
    pointer-events: none !important;
    caret-color: transparent !important;
    user-select: none !important;
}

/* ★ レース選択エリア：スマホでも縦積みにならず強制横並び＆極小コンパクト化 */
div[data-testid="stHorizontalBlock"] {
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    gap: 4px !important;
    margin-bottom: 4px !important;
}
div[data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] {
    min-width: 0 !important;
    width: auto !important;
    flex: 1 1 0% !important;
    padding: 0 !important;
}
div[data-testid="stHorizontalBlock"] div.stButton {
    margin: 0 !important;
}
div.stButton > button {
    padding: 0.08rem 0.15rem !important;
    font-size: 12px !important;
    font-weight: 800 !important;
    min-height: 28px !important;
    height: 28px !important;
    line-height: 1.1 !important;
    border-radius: 5px !important;
    white-space: nowrap !important;
    overflow: hidden !important;
    text-overflow: ellipsis !important;
}
div.stButton > button p {
    font-size: 12px !important;
    line-height: 1.1 !important;
    margin: 0 !important;
}
.selector-label {
    font-size: 12px;
    font-weight: bold;
    color: #94a3b8;
    margin: 2px 0 4px 2px;
    line-height: 1.3;
}

/* 全体メトリクス・ヘッダー */
.metric-container {
    display: flex;
    justify-content: space-around;
    flex-wrap: wrap;
    gap: 10px;
    background-color: #161b22;
    padding: 14px;
    border-radius: 10px;
    margin-bottom: 18px;
    border: 1px solid #30363d;
}
.date-header-badge {
    display: inline-flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
    background: linear-gradient(135deg, #1f2937 0%, #111827 100%);
    border: 1px solid #3b82f6;
    padding: 5px 14px;
    border-radius: 20px;
    color: #60a5fa;
    font-size: 13px;
    font-weight: bold;
    margin-bottom: 8px;
}

/* レース判定バナー */
.race-type-banner {
    padding: 10px 14px;
    border-radius: 8px;
    margin-top: 6px;
    margin-bottom: 12px;
    font-size: 14px;
    font-weight: bold;
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 8px;
}
.race-type-solid {
    background: linear-gradient(135deg, #064e3b 0%, #047857 100%);
    color: #ecfdf5;
    border: 1px solid #34d399;
}
.race-type-bonus {
    background: linear-gradient(135deg, #7c2d12 0%, #b45309 50%, #d97706 100%);
    color: #fef3c7;
    border: 2px solid #fde68a;
    box-shadow: 0 0 12px rgba(245, 158, 11, 0.45);
}
.race-type-wave {
    background: linear-gradient(135deg, #31102f 0%, #6b21a8 100%);
    color: #f3e8ff;
    border: 1px solid #c084fc;
}

/* 推奨馬＆馬券パネル */
.recom-panel-go {
    background: linear-gradient(135deg, #111827 0%, #1f2937 100%);
    border: 2px solid #10b981;
    border-radius: 10px;
    padding: 16px 18px;
    margin-bottom: 18px;
}
.recom-title-go {
    font-size: 16px;
    font-weight: bold;
    color: #34d399;
    margin-bottom: 12px;
    border-bottom: 1px solid #374151;
    padding-bottom: 6px;
}
.recom-row {
    margin-bottom: 8px;
    font-size: 14px;
    line-height: 1.65;
    word-break: break-word;
}
.recom-block {
    background: rgba(255, 255, 255, 0.04);
    border: 1px solid rgba(255, 255, 255, 0.10);
    border-radius: 8px;
    padding: 10px 14px;
    margin-bottom: 10px;
    font-size: 14px;
    line-height: 1.65;
}
.recom-val-num {
    color: #ffffff;
    font-weight: bold;
    font-size: 15px;
    letter-spacing: 0.5px;
}

/* 出走馬詳細カルテ */
.horse-card {
    background-color: #161e2e;
    border-left: 5px solid #238636;
    padding: 14px 16px;
    border-radius: 8px;
    margin-bottom: 14px;
    border-top: 1px solid #30363d;
    border-right: 1px solid #30363d;
    border-bottom: 1px solid #30363d;
}
.horse-card-top {
    border-left: 5px solid #f59e0b;
    background: linear-gradient(135deg, #192234 0%, #161e2e 100%);
}
.horse-card-danger {
    border-left: 5px solid #ef4444;
    background: linear-gradient(135deg, #2b1418 0%, #161e2e 100%);
}
.horse-card-header {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
    margin-bottom: 8px;
}
.horse-card-title {
    font-size: 17.5px;
    font-weight: bold;
    color: #ffffff;
}
.race-badge-title {
    background: linear-gradient(135deg, #1e3a8a 0%, #3b82f6 100%);
    color: #ffffff;
    font-weight: bold;
    font-size: 13.5px;
    padding: 2px 10px;
    border-radius: 6px;
    border: 1px solid #93c5fd;
    white-space: nowrap;
}
.score-pill {
    display: inline-flex;
    align-items: center;
    background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);
    color: #38bdf8;
    border: 1px solid #0284c7;
    font-weight: 800;
    font-size: 12.5px;
    padding: 2px 9px;
    border-radius: 12px;
    white-space: nowrap;
}
.score-pill-danger {
    display: inline-flex;
    align-items: center;
    background: linear-gradient(135deg, #450a0a 0%, #7f1d1d 100%);
    color: #fecaca;
    border: 1px solid #ef4444;
    font-weight: 800;
    font-size: 12px;
    padding: 2px 9px;
    border-radius: 12px;
    white-space: nowrap;
}
.horse-card-list {
    list-style-type: none;
    padding-left: 0;
    margin: 0;
}
.horse-card-list li {
    font-size: 13.5px;
    color: #c9d1d9;
    margin-bottom: 5px;
    line-height: 1.65;
}
.horse-card-list li::before {
    content: "• ";
    color: #58a6ff;
    font-weight: bold;
}

/* マークバッジ縦潰れ防止（V2.3黄金仕様: width/height auto + padding 2px 8px） */
.badge-mark-honmei,
.badge-mark-taikou,
.badge-mark-tanana,
.badge-mark-himo,
.badge-mark-ana {
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    width: auto !important;
    height: auto !important;
    min-width: unset !important;
    padding: 2px 8px !important;
    font-size: 12.5px !important;
    font-weight: 900 !important;
    border-radius: 6px !important;
    line-height: 1.3 !important;
    white-space: nowrap !important;
    margin-right: 4px;
}
.badge-mark-honmei {
    background: linear-gradient(135deg, #dc2626 0%, #b91c1c 100%);
    color: #ffffff;
    border: 1.5px solid #fca5a5;
}
.badge-mark-taikou {
    background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%);
    color: #ffffff;
    border: 1.5px solid #93c5fd;
}
.badge-mark-tanana {
    background: linear-gradient(135deg, #059669 0%, #047857 100%);
    color: #ffffff;
    border: 1.5px solid #6ee7b7;
}
.badge-mark-himo {
    background-color: #374151;
    color: #f3f4f6;
    border: 1px solid #6b7280;
}
.badge-mark-ana {
    background: linear-gradient(135deg, #d97706 0%, #b45309 100%);
    color: #ffffff;
    border: 1px solid #fde68a;
}

/* 各種属性・指数・V2.4/V2.5/V2.6クロスバッジ */
.badge-mark-gtv {
    display: inline-flex;
    align-items: center;
    background: linear-gradient(135deg, #b45309 0%, #d97706 100%);
    color: #ffffff;
    font-weight: bold;
    font-size: 11.5px;
    padding: 2px 8px;
    border-radius: 4px;
    border: 1px solid #fde68a;
    white-space: nowrap;
}
.badge-mark-c {
    display: inline-flex;
    align-items: center;
    background: linear-gradient(135deg, #4338ca 0%, #6366f1 100%);
    color: #ffffff;
    font-weight: bold;
    font-size: 11.5px;
    padding: 2px 8px;
    border-radius: 4px;
    border: 1px solid #a5b4fc;
    white-space: nowrap;
}
.badge-accel-on {
    display: inline-flex;
    align-items: center;
    background: linear-gradient(135deg, #059669 0%, #10b981 100%);
    color: #ffffff;
    font-weight: bold;
    font-size: 11.5px;
    padding: 2px 8px;
    border-radius: 4px;
    border: 1px solid #34d399;
    white-space: nowrap;
}
.badge-style-senko { display: inline-flex; align-items: center; background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%); color: #ffffff; font-weight: bold; font-size: 11.5px; padding: 2px 8px; border-radius: 4px; white-space: nowrap; }
.badge-style-sashi { display: inline-flex; align-items: center; background: linear-gradient(135deg, #059669 0%, #047857 100%); color: #ffffff; font-weight: bold; font-size: 11.5px; padding: 2px 8px; border-radius: 4px; white-space: nowrap; }
.badge-style-nige  { display: inline-flex; align-items: center; background: linear-gradient(135deg, #e11d48 0%, #be123c 100%); color: #ffffff; font-weight: bold; font-size: 11.5px; padding: 2px 8px; border-radius: 4px; white-space: nowrap; }
.badge-style-other { display: inline-flex; align-items: center; background-color: #374151; color: #e5e7eb; font-weight: bold; font-size: 11.5px; padding: 2px 8px; border-radius: 4px; white-space: nowrap; }

.badge-synergy {
    display: inline-flex;
    align-items: center;
    padding: 2px 8px;
    border-radius: 6px;
    font-weight: bold;
    font-size: 11.5px;
    white-space: nowrap;
}
.badge-iron {
    background: linear-gradient(135deg, #FFE259 0%, #FFA751 100%);
    color: #1a1000;
    border: 1px solid #FFF275;
}
.badge-bomb {
    background: linear-gradient(135deg, #EB3349 0%, #F45C43 100%);
    color: #ffffff;
    border: 1px solid #FFA07A;
}
.badge-v24-gold {
    display: inline-flex;
    align-items: center;
    background: linear-gradient(135deg, #f59e0b 0%, #d97706 100%);
    color: #ffffff;
    font-weight: 800;
    font-size: 11.5px;
    padding: 2px 8px;
    border-radius: 6px;
    border: 1px solid #fef08a;
    white-space: nowrap;
}
.badge-v24-cross {
    display: inline-flex;
    align-items: center;
    background: linear-gradient(135deg, #7c3aed 0%, #4f46e5 100%);
    color: #ffffff;
    font-weight: 800;
    font-size: 11.5px;
    padding: 2px 8px;
    border-radius: 6px;
    border: 1px solid #c4b5fd;
    white-space: nowrap;
}
.badge-v24-cyan {
    display: inline-flex;
    align-items: center;
    background: linear-gradient(135deg, #0284c7 0%, #0369a1 100%);
    color: #ffffff;
    font-weight: 800;
    font-size: 11.5px;
    padding: 2px 8px;
    border-radius: 6px;
    border: 1px solid #7dd3fc;
    white-space: nowrap;
}
.badge-v25-emerald {
    display: inline-flex;
    align-items: center;
    background: linear-gradient(135deg, #047857 0%, #0d9488 100%);
    color: #ffffff;
    font-weight: 800;
    font-size: 11.5px;
    padding: 2px 8px;
    border-radius: 6px;
    border: 1px solid #5eead4;
    white-space: nowrap;
}
.badge-v25-magenta {
    display: inline-flex;
    align-items: center;
    background: linear-gradient(135deg, #be185d 0%, #9d174d 100%);
    color: #ffffff;
    font-weight: 800;
    font-size: 11.5px;
    padding: 2px 8px;
    border-radius: 6px;
    border: 1px solid #f9a8d4;
    white-space: nowrap;
}
.badge-cushion-fit {
    display: inline-flex;
    align-items: center;
    background: linear-gradient(135deg, #059669 0%, #10b981 100%);
    color: #ffffff;
    font-weight: bold;
    font-size: 11.5px;
    padding: 2px 8px;
    border-radius: 6px;
    border: 1px solid #34d399;
    white-space: nowrap;
}
.badge-cushion-danger {
    display: inline-flex;
    align-items: center;
    background: linear-gradient(135deg, #dc2626 0%, #ef4444 100%);
    color: #ffffff;
    font-weight: bold;
    font-size: 11.5px;
    padding: 2px 8px;
    border-radius: 6px;
    border: 1px solid #f87171;
    white-space: nowrap;
}
.badge-danger-yellow {
    display: inline-flex;
    align-items: center;
    background: linear-gradient(135deg, #854d0e 0%, #a16207 100%);
    color: #fef08a;
    font-weight: 800;
    font-size: 11.5px;
    padding: 2px 8px;
    border-radius: 6px;
    border: 1px solid #facc15;
    white-space: nowrap;
}
.badge-danger-ref {
    display: inline-flex;
    align-items: center;
    background: linear-gradient(135deg, #334155 0%, #475569 100%);
    color: #e2e8f0;
    font-weight: bold;
    font-size: 11px;
    padding: 2px 8px;
    border-radius: 6px;
    border: 1px solid #94a3b8;
    white-space: nowrap;
}

/* 指数ハイライト */
.val-rank1-gold { color: #1a1000; background-color: #fcd34d; font-weight: bold; padding: 1px 6px; border-radius: 4px; border: 1px solid #f59e0b; }
.val-top-rank   { color: #ffffff; background-color: #ea580c; font-weight: bold; padding: 1px 6px; border-radius: 4px; border: 1px solid #fb923c; }
.val-sub-rank   { color: #083344; background-color: #38bdf8; font-weight: bold; padding: 1px 6px; border-radius: 4px; border: 1px solid #0284c7; }
.val-normal     { color: #cbd5e1; font-weight: normal; }

/* V3.0 連続値AI ピル・バナー */
.score-pill-ai {
    display: inline-flex;
    align-items: center;
    background: linear-gradient(135deg, #1e1b4b 0%, #312e81 100%);
    color: #e0e7ff;
    border: 1.5px solid #818cf8;
    font-weight: 900;
    font-size: 12.5px;
    padding: 2px 9px;
    border-radius: 12px;
    white-space: nowrap;
}
.score-pill-ai-top {
    display: inline-flex;
    align-items: center;
    background: linear-gradient(135deg, #b45309 0%, #f59e0b 100%);
    color: #ffffff;
    border: 1.5px solid #fde68a;
    font-weight: 900;
    font-size: 12.5px;
    padding: 2px 9px;
    border-radius: 12px;
    white-space: nowrap;
}
.v30-panel {
    background: linear-gradient(135deg, #0f172a 0%, #1e1b4b 100%);
    border: 2px solid #818cf8;
    border-radius: 10px;
    padding: 16px 18px;
    margin-bottom: 18px;
}
.v30-title {
    font-size: 16px;
    font-weight: bold;
    color: #a5b4fc;
    margin-bottom: 12px;
    border-bottom: 1px solid #312e81;
    padding-bottom: 6px;
}

/* V3.1-Pure 確認バッジ2種（スコア非変更・後段確認用） */
.badge-confirm-arms {
    display: inline-flex;
    align-items: center;
    background: linear-gradient(135deg, #065f46 0%, #0e7490 100%);
    color: #ecfeff;
    border: 1.5px solid #67e8f9;
    font-weight: 900;
    font-size: 11.5px;
    padding: 2px 8px;
    border-radius: 6px;
    white-space: nowrap;
}
.badge-confirm-iron {
    display: inline-flex;
    align-items: center;
    background: linear-gradient(135deg, #991b1b 0%, #d97706 100%);
    color: #fef08a;
    border: 1.5px solid #fde047;
    font-weight: 900;
    font-size: 11.5px;
    padding: 2px 8px;
    border-radius: 6px;
    white-space: nowrap;
}
.score-pill-ai-super {
    display: inline-flex;
    align-items: center;
    background: linear-gradient(135deg, #be123c 0%, #f59e0b 100%);
    color: #ffffff;
    border: 1.5px solid #fef08a;
    font-weight: 900;
    font-size: 12.5px;
    padding: 2px 9px;
    border-radius: 12px;
    white-space: nowrap;
}
.pick5-summary-box {
    background: linear-gradient(135deg, #0f172a 0%, #1e1b4b 100%);
    border: 2px solid #818cf8;
    border-radius: 10px;
    padding: 14px 16px;
    margin-bottom: 14px;
    font-size: 13.5px;
    line-height: 1.65;
    color: #e2e8f0;
}
.pick5-card-main {
    background: linear-gradient(135deg, #0f172a 0%, #172554 100%);
    border-left: 6px solid #38bdf8;
    border-top: 1px solid #1d4ed8;
    border-right: 1px solid #1d4ed8;
    border-bottom: 1px solid #1d4ed8;
    border-radius: 10px;
    padding: 13px 15px;
    margin-bottom: 12px;
}
.pick5-card-special {
    background: linear-gradient(135deg, #1c1917 0%, #292524 100%);
    border-left: 6px solid #f59e0b;
    border-top: 1px solid #b45309;
    border-right: 1px solid #b45309;
    border-bottom: 1px solid #b45309;
    border-radius: 10px;
    padding: 13px 15px;
    margin-bottom: 12px;
}
.pick5-slot-main {
    display: inline-flex;
    align-items: center;
    background: linear-gradient(135deg, #0284c7 0%, #2563eb 100%);
    color: #ffffff;
    font-weight: 900;
    font-size: 12px;
    padding: 2px 9px;
    border-radius: 12px;
    white-space: nowrap;
}
.pick5-slot-special {
    display: inline-flex;
    align-items: center;
    background: linear-gradient(135deg, #d97706 0%, #b45309 100%);
    color: #fef3c7;
    font-weight: 900;
    font-size: 12px;
    padding: 2px 9px;
    border-radius: 12px;
    white-space: nowrap;
}
.pick5-ticket-box {
    background: rgba(255, 255, 255, 0.06);
    border: 1px solid rgba(255, 255, 255, 0.16);
    border-radius: 8px;
    padding: 9px 12px;
    margin-top: 8px;
    font-size: 13.8px;
    line-height: 1.7;
    color: #f8fafc;
}

/* スマホ幅最適化 */
@media (max-width: 768px) {
    div[data-testid="stHorizontalBlock"] {
        gap: 3px !important;
        margin-bottom: 3px !important;
    }
    div.stButton > button {
        padding: 0.05rem 0.1rem !important;
        font-size: 11px !important;
        min-height: 26px !important;
        height: 26px !important;
    }
    div.stButton > button p {
        font-size: 11px !important;
    }
    .horse-card { padding: 12px 12px; }
    .horse-card-title { font-size: 16px; }
    .horse-card-list li { font-size: 12.8px; }
    .recom-panel-go { padding: 12px 14px; }
}
</style>
""",
    unsafe_allow_html=True,
)

# ==============================================================================
# クッション値＆種牡馬マトリクス定数（2020-2026データブック準拠）
# ==============================================================================
SIRE_COURSE_MATRIX_TOP = {
    ('阪神', '1800', 'キズナ', '9.5-9.9 標準高'): '最重要特注 (勝19.6%/単421%)',
    ('東京', '1600', 'エピファネイア', '9.5-9.9 標準高'): '最重要特注 (勝13.3%/単277%)',
    ('東京', '1400', 'モーリス', '9.5-9.9 標準高'): '最重要特注 (勝10.1%/単408%)',
    ('東京', '1800', 'ディープインパクト', '9.5-9.9 標準高'): '最重要特注 (勝15.8%/単228%)',
    ('東京', '2000', 'キズナ', '8.6-9.4 やや低'): '最重要特注 (勝19.7%/単200%)',
    ('中京', '2000', 'ディープインパクト', '8.6-9.4 やや低'): '最重要特注 (勝18.0%/単178%)',
    ('東京', '1600', 'イスラボニータ', '8.6-9.4 やや低'): '最重要特注 (勝10.5%/単350%)',
    ('東京', '2000', 'エピファネイア', '8.6-9.4 やや低'): '最重要特注 (勝15.3%/単149%)',
    ('函館', '1800', 'キズナ', '≤8.5低'): '最重要特注 (勝17.7%/単143%)',
    ('小倉', '1200', 'ダイワメジャー', '9.5-9.9 標準高'): '最重要特注 (勝13.6%/単173%)',
    ('札幌', '2000', 'オルフェーヴル', '≤8.5低'): '最重要特注 (勝15.8%/単136%)',
    ('東京', '1400', 'ロードカナロア', '8.6-9.4 やや低'): '最重要特注 (勝15.6%/単123%)',
    ('阪神', '1600', 'ルーラーシップ', '8.6-9.4 やや低'): '最重要特注 (勝20.0%/単156%)',
    ('東京', '1600', 'モーリス', '9.5-9.9 標準高'): '最重要特注 (勝11.1%/単100%)',
    ('阪神', '2000', 'キズナ', '8.6-9.4 やや低'): '最重要特注 (勝11.8%/単152%)',
    ('東京', '1600', 'スクリーンヒーロー', '8.6-9.4 やや低'): '最重要特注 (勝9.9%/単72%)',
    ('小倉', '1200', 'ビッグアーサー', '8.6-9.4 やや低'): '最重要特注 (勝12.2%/単131%)',
    ('中京', '1600', 'ロードカナロア', '10.0-10.4高'): '最重要特注 (勝14.8%/単133%)',
    ('福島', '1200', 'ビッグアーサー', '8.6-9.4 やや低'): '最重要特注 (勝13.2%/単87%)',
    ('札幌', '1200', 'ロードカナロア', '≤8.5低'): '最重要特注 (勝15.0%/単121%)',
}

SIRE_COURSE_MATRIX_DANGER = {
    ('中山', '2000', 'ダノンバラード', '9.5-9.9 標準高'): '超危険 (複勝率0%)',
    ('東京', '2000', 'ルーラーシップ', '9.5-9.9 標準高'): '危険 (複勝率9.1%)',
    ('小倉', '1200', 'ジャスタウェイ', '8.6-9.4 やや低'): '超危険 (複勝率2.9%)',
    ('東京', '1400', 'シルバーステート', '8.6-9.4 やや低'): '超危険 (複勝率4.7%)',
    ('東京', '1600', 'ゴールドシップ', '8.6-9.4 やや低'): '超危険 (複勝率4.5%)',
    ('小倉', '1200', 'ヴィクトワールピサ', '8.6-9.4 やや低'): '超危険 (複勝率4.8%)',
    ('東京', '1800', 'ルーラーシップ', '9.5-9.9 標準高'): '危険 (複勝率10.5%)',
    ('阪神', '2000', 'ゴールドシップ', '8.6-9.4 やや低'): '危険 (複勝率10.0%)',
    ('東京', '1600', 'エイシンフラッシュ', '8.6-9.4 やや低'): '危険 (複勝率7.3%)',
    ('東京', '2000', 'オルフェーヴル', '8.6-9.4 やや低'): '危険 (複勝率13.2%)',
    ('福島', '2000', 'ルーラーシップ', '8.6-9.4 やや低'): '超危険 (複勝率4.7%)',
    ('新潟', '1400', 'リオンディーズ', '8.6-9.4 やや低'): '危険 (複勝率6.7%)',
    ('東京', '2400', 'ゴールドシップ', '9.5-9.9 標準高'): '危険 (複勝率11.1%)',
    ('小倉', '1800', 'ルーラーシップ', '9.5-9.9 標準高'): '危険 (複勝率10.0%)',
    ('阪神', '1800', 'ハービンジャー', '9.5-9.9 標準高'): '危険 (複勝率10.0%)',
    ('東京', '1600', 'サトノクラウン', '8.6-9.4 やや低'): '危険 (複勝率9.7%)',
    ('福島', '1200', 'マツリダゴッホ', '8.6-9.4 やや低'): '危険 (複勝率5.9%)',
    ('東京', '1600', 'シルバーステート', '9.5-9.9 標準高'): '危険 (複勝率8.9%)',
    ('福島', '1200', 'カレンブラックヒル', '8.6-9.4 やや低'): '危険 (複勝率9.7%)',
    ('中京', '2000', 'オルフェーヴル', '8.6-9.4 やや低'): '危険 (複勝率15.2%)',
}

# ==============================================================================
# ヘルパー関数群（日付降順ソート・クレンジング・クッション値判定）
# ==============================================================================
def extract_date_sort_key(filepath):
    fname = os.path.basename(filepath)
    is_prod = 0 if ('テスト' in fname or 'test' in fname.lower()) else 1
    is_daily = 0 if ('全期間' in fname or '年間進行形' in fname) else 1

    m_full = re.search(r'(20\d{2})[.\-_年]?(0?[1-9]|1[0-2])[.\-_月]?(0?[1-9]|[12]\d|3[01])', fname)
    if m_full:
        y, mo, d = int(m_full.group(1)), int(m_full.group(2)), int(m_full.group(3))
        return (is_daily, y, mo, d, is_prod, fname)

    m_sep = re.search(r'(?<!\d)(0?[1-9]|1[0-2])[.\-_月](0?[1-9]|[12]\d|3[01])(?!\d)', fname)
    if m_sep:
        mo, d = int(m_sep.group(1)), int(m_sep.group(2))
        return (is_daily, 2026, mo, d, is_prod, fname)

    m_4d = re.search(r'(?<!\d)(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])(?!\d)', fname)
    if m_4d:
        mo, d = int(m_4d.group(1)), int(m_4d.group(2))
        return (is_daily, 2026, mo, d, is_prod, fname)

    return (is_daily, 0, 0, 0, is_prod, fname)


def discover_integrated_csvs():
    search_patterns = ['*.csv', 'data/*.csv', 'csv/*.csv', '**/*.csv']
    found = set()
    for pat in search_patterns:
        for p in glob.glob(pat, recursive=True):
            norm_p = os.path.normpath(p)
            bname = os.path.basename(norm_p)
            if any(k in bname for k in ['統合', '全指数', '全11指数', '出馬表']):
                found.add(norm_p)

    if not found:
        for p in glob.glob('**/*.csv', recursive=True):
            found.add(os.path.normpath(p))

    return sorted(list(found), key=extract_date_sort_key, reverse=True)


def clean_name(name):
    if pd.isnull(name):
        return ''
    return str(name).strip().replace('*', '').replace('＊', '').replace('$', '').replace(' ', '').replace('\u3000', '')


def parse_finish_num(val):
    if pd.isnull(val):
        return np.nan
    s = unicodedata.normalize('NFKC', str(val)).strip()
    try:
        return int(float(s))
    except Exception:
        return np.nan


def detect_tennori(jockey_raw, prev_curr_jockey='', tennori_col_val=''):
    pc_str = str(prev_curr_jockey).strip()
    if '→' in pc_str:
        parts = pc_str.split('→')
        pj = clean_name(parts[0])
        cj = clean_name(parts[1])
        if pj and cj:
            return pj != cj

    t_str = str(tennori_col_val).strip()
    if t_str in ['1', 'True', 'true', 'テン', 'テン乗り', '替', '○', '●', '有']:
        return True
    if t_str in ['0', 'False', 'false', '継続', '無', '×']:
        return False

    j_str = str(jockey_raw).strip()
    if '*' in j_str or '＊' in j_str:
        return True
    return False


def get_cushion_band(venue, c_val):
    c = float(c_val)
    v = str(venue).strip()
    if v == '札幌':
        return '≤8.5低' if c <= 7.3 else ('8.6-9.4 やや低' if c >= 7.7 else '≤8.5低')
    if v == '函館':
        return '≤8.5低' if c <= 7.2 else ('8.6-9.4 やや低' if c >= 7.5 else '≤8.5低')
    if c <= 8.5:
        return '≤8.5低'
    elif c <= 9.4:
        return '8.6-9.4 やや低'
    elif c <= 9.9:
        return '9.5-9.9 標準高'
    elif c <= 10.4:
        return '10.0-10.4高'
    else:
        return '≥10.5 超高'


def get_current_cushion_bin_name(c_val):
    c = float(c_val)
    if c < 8.0:
        return '7以下'
    elif c < 9.0:
        return '8台'
    elif c < 10.0:
        return '9台'
    elif c < 11.0:
        return '10台'
    else:
        return '11以上'


def evaluate_sire_cushion(sire_name, venue, dist_str, band_str):
    sire = clean_name(sire_name)
    dist = re.sub(r'\D', '', str(dist_str))
    v = str(venue).strip()
    b = str(band_str).strip()
    key = (v, dist, sire, b)
    if key in SIRE_COURSE_MATRIX_TOP:
        return f"<span class='badge-cushion-fit'>🟢 {sire}特注 ({SIRE_COURSE_MATRIX_TOP[key]})</span>", 25.0
    if key in SIRE_COURSE_MATRIX_DANGER:
        return f"<span class='badge-cushion-danger'>⚠️ {sire}危険 ({SIRE_COURSE_MATRIX_DANGER[key]})</span>", -25.0
    if '≥10.5' in b or '10.5' in b:
        if sire in ['エピファネイア', 'キタサンブラック', 'イスラボニータ']:
            return f"<span class='badge-cushion-fit'>🟢 超高クッション特注 ({sire})</span>", 18.0
        if sire in ['キングカメハメハ', 'ビッグアーサー', 'レイデオロ', 'スワーヴリチャード', 'サートゥルナーリア', 'ゴールドシップ']:
            return f"<span class='badge-cushion-danger'>⚠️ 超高クッション危険 ({sire})</span>", -20.0
    return "", 0.0


def infer_track_type(venue, dist, r_no, track_col_val=''):
    t_raw = str(track_col_val).strip()
    if 'ダ' in t_raw:
        return 'ダ'
    if '障' in t_raw:
        return '障'
    if '芝' in t_raw:
        return '芝'
    d = int(dist)
    if d >= 2800:
        return '障'
    if d in [1150, 1300, 1700, 1900, 2100]:
        return 'ダ'
    if venue == '東京' and d == 1400 and r_no in [1, 2]:
        return 'ダ'
    if venue == '京都' and d in [1200, 1400, 1800] and r_no in [1, 2, 4]:
        return 'ダ'
    return '芝'


@st.cache_data(show_spinner=False)
def read_csv_auto_encoding(file_source):
    encodings = ['utf-8-sig', 'cp932', 'shift-jis', 'utf-8']
    if isinstance(file_source, str):
        for enc in encodings:
            try:
                df = pd.read_csv(file_source, encoding=enc, low_memory=False)
                if not df.empty:
                    df.columns = [str(c).strip() for c in df.columns]
                    return df
            except Exception:
                continue
    else:
        raw_bytes = file_source.getvalue()
        for enc in encodings:
            try:
                df = pd.read_csv(io.BytesIO(raw_bytes), encoding=enc, low_memory=False)
                if not df.empty:
                    df.columns = [str(c).strip() for c in df.columns]
                    return df
            except Exception:
                continue
    return pd.DataFrame()


# ==============================================================================
# ★ V3.1-Pure 連続値AI（HistGradientBoostingClassifier）自動学習・特徴量・予測エンジン
# - 27列（V3.0 21列＋安全6列：前走着順/間隔/前走脚質/クラス/芝ダ替/ブリンカー）＋枠順・展開 ＝ 65特徴量
# - 旧21列CSV（v30_train_*.csv）のみ配置時は自動で V3.0（43特徴量）互換稼働
# ==============================================================================
V30_IDX_COLS = [
    'F', 'S', 'ARM', 'TUA', 'Fup2',
    '坂路調', '坂路血', '時計血', 'コース連', '血統連', 'バランス'
]
V30_SHIBA_TOP_SIRES = {'フィエールマン', 'ダノンプレミアム', 'コントレイル', 'レイデオロ', 'ロードカナロア', 'アルアイン'}
V30_DIRT_TOP_SIRES  = {'ドレフォン', 'クリソベリル', 'ダノンレジェンド', 'ルヴァンスレーヴ', 'ナダル', 'キタサンブラック'}
V31_REQ_RAW_COLS = ['前走着順', '間隔', '前走脚質', 'レースクラス', '芝ダート変わり']


def parse_prev_finish_num(val):
    """'６着' や '11着' などの前走着順から数値を安全に抽出（空欄・初走はNaN）"""
    if pd.isnull(val):
        return np.nan
    s = unicodedata.normalize('NFKC', str(val)).strip()
    if s in ('', '消', '外', 'nan', 'None'):
        return np.nan
    m = re.search(r'(\d+)', s)
    return float(m.group(1)) if m else np.nan


def parse_interval_weeks(val):
    """間隔列を数値化（'初走' -> -1.0, '連闘' -> 1.0, その他 -> 週数）"""
    if pd.isnull(val):
        return np.nan
    s = unicodedata.normalize('NFKC', str(val)).strip()
    if '初' in s:
        return -1.0
    if '連' in s:
        return 1.0
    m = re.search(r'(\d+)', s)
    return float(m.group(1)) if m else np.nan


def parse_class_level_v31(val):
    s = unicodedata.normalize('NFKC', str(val))
    if '新馬' in s: return 0.0
    if '未勝利' in s: return 1.0
    if '1勝' in s: return 2.0
    if '2勝' in s: return 3.0
    if '3勝' in s: return 4.0
    if 'G1' in s or 'GⅠ' in s: return 7.0
    if 'G2' in s or 'GⅡ' in s or 'G3' in s or 'GⅢ' in s: return 6.0
    if 'オープン' in s or 'オープ' in s or 'L' in s or 'OP' in s or '重賞' in s: return 5.0
    return 2.5


def _csv_has_v31_columns(filepath):
    for enc in ['utf-8-sig', 'cp932', 'shift-jis', 'utf-8']:
        try:
            cols = [str(c).strip() for c in pd.read_csv(filepath, encoding=enc, nrows=0).columns]
            has_b = ('ブリンカー（B）' in cols) or ('ブリンカー(B)' in cols)
            return all(c in cols for c in V31_REQ_RAW_COLS) and has_b
        except Exception:
            continue
    return False


def discover_training_csvs(all_csvs):
    """学習用（結果着順あり・全期間）CSVを優先順位付きでリスト化（V3.1 27列を最優先）"""
    def train_sort_key(p):
        bn = os.path.basename(p)
        is_v31_name = 1 if 'v31' in bn.lower() else 0
        is_master = 2 if ('全期間' in bn or '年間進行形' in bn) else (1 if '結果' in bn else 0)
        has_v31_c = 1 if (is_master >= 1 and _csv_has_v31_columns(p)) else 0
        try:
            fsize = os.path.getsize(p)
        except Exception:
            fsize = 0
        return (is_master, is_v31_name, has_v31_c, fsize, bn)
    return sorted(all_csvs, key=train_sort_key, reverse=True)


def build_v30_feature_matrix(df_in, train_medians=None, use_v31=False):
    """
    V3.1-Pure（use_v31=True: 65特徴量）または V3.0（use_v31=False: 43特徴量）特徴量生成
    - しきい値の崖ゼロ・レース内Zスコア＆1位差
    - 発走前欠損が大きい『前走相手次走2列』や外部/特殊『印』はAI入力に一切含めない
    """
    d = pd.DataFrame(index=df_in.index)
    r_uid = df_in['race_uid'].astype(str)
    if '日付_str' in df_in.columns:
        grp_key = df_in['日付_str'].astype(str) + '_' + r_uid
    else:
        grp_key = r_uid

    meds = {} if train_medians is None else dict(train_medians)
    feat_cols = []

    for c in V30_IDX_COLS:
        vals = pd.to_numeric(df_in[c], errors='coerce')
        vals = vals.groupby(grp_key).transform(lambda s: s.fillna(s.median()))
        if train_medians is None:
            med_v = float(vals.median()) if vals.notna().any() else 0.0
            meds[c] = med_v
        else:
            med_v = meds.get(c, 0.0)
        vals = vals.fillna(med_v)

        g = vals.groupby(grp_key)
        mean = g.transform('mean')
        std = g.transform('std').replace(0, 1.0).fillna(1.0)
        mx = g.transform('max')

        d[c] = vals.astype(float)
        d[f'{c}_z'] = ((vals - mean) / std).astype(float)
        d[f'{c}_dtop'] = (vals - mx).astype(float)
        feat_cols += [c, f'{c}_z', f'{c}_dtop']

    is_dirt = (df_in['track'].astype(str) == 'ダ').astype(float)
    d['is_dirt'] = is_dirt
    d['dist'] = pd.to_numeric(df_in['dist'], errors='coerce').fillna(1600.0).astype(float)
    d['is_tennori'] = df_in['is_tennori'].astype(float)
    d['距離差_num'] = pd.to_numeric(df_in['距離差'], errors='coerce').fillna(0.0).astype(float)
    wt = pd.to_numeric(df_in['前場体重'], errors='coerce').replace(0, np.nan).fillna(470.0)
    d['前場体重'] = wt.astype(float)
    n_run = df_in.groupby(grp_key)['馬番'].transform('count').astype(float)
    d['n_run'] = n_run
    d['dirt_x_tua_z'] = is_dirt * d['TUA_z']
    d['shiba_x_arm_z'] = (1.0 - is_dirt) * d['ARM_z']
    sire_s = df_in['種牡馬'].fillna('').astype(str).apply(clean_name)
    d['sire_shiba_top'] = ((df_in['track'].astype(str) == '芝') & sire_s.isin(V30_SHIBA_TOP_SIRES)).astype(float)
    d['sire_dirt_top'] = ((df_in['track'].astype(str) == 'ダ') & sire_s.isin(V30_DIRT_TOP_SIRES)).astype(float)

    feat_cols += [
        'is_dirt', 'dist', 'is_tennori', '距離差_num', '前場体重', 'n_run',
        'dirt_x_tua_z', 'shiba_x_arm_z', 'sire_shiba_top', 'sire_dirt_top'
    ]

    if use_v31:
        # 1. 前走着順（生値・レース内Z・前走3着内）
        if '前走着順数値' in df_in.columns:
            pf = pd.to_numeric(df_in['前走着順数値'], errors='coerce')
        elif '前走着順' in df_in.columns:
            pf = df_in['前走着順'].apply(parse_prev_finish_num)
        else:
            pf = pd.Series(np.nan, index=df_in.index)
        d['prev_fin'] = pf.fillna(8.0).astype(float)
        pf_g = d['prev_fin'].groupby(grp_key)
        d['prev_fin_z'] = ((d['prev_fin'] - pf_g.transform('mean')) / pf_g.transform('std').replace(0, 1.0).fillna(1.0)).astype(float)
        d['is_prev_top3'] = (pf <= 3).fillna(False).astype(float)

        # 2. 間隔（初走・週数・休み明け12週+）
        iv_src = df_in['間隔生'] if '間隔生' in df_in.columns else (df_in['間隔'] if '間隔' in df_in.columns else pd.Series(np.nan, index=df_in.index))
        iv = iv_src.apply(parse_interval_weeks)
        d['is_first_run'] = (iv == -1.0).astype(float)
        d['interval_wks'] = iv.replace(-1.0, np.nan).fillna(5.0).clip(upper=52.0).astype(float)
        d['is_long_rest'] = (d['interval_wks'] >= 12.0).astype(float)

        # 3. 前走脚質 ＋ 展開（逃げ・先行頭数＆比率・単騎逃げ）
        st_src = df_in['前走脚質生'] if '前走脚質生' in df_in.columns else (df_in['前走脚質'] if '前走脚質' in df_in.columns else pd.Series('', index=df_in.index))
        st_raw = st_src.fillna('').astype(str).str.strip()
        d['style_nige'] = st_raw.str.contains('逃').astype(float)
        d['style_senko'] = st_raw.str.contains('先').astype(float)
        d['style_chudan'] = st_raw.str.contains('中|マ').astype(float)
        d['style_sashi'] = st_raw.str.contains('後|差|追').astype(float)
        race_nige_cnt = d['style_nige'].groupby(grp_key).transform('sum')
        race_front_cnt = (d['style_nige'] + d['style_senko']).groupby(grp_key).transform('sum')
        d['race_nige_cnt'] = race_nige_cnt.astype(float)
        d['race_front_ratio'] = (race_front_cnt / n_run.replace(0, 1.0)).astype(float)
        d['is_lone_nige'] = ((d['style_nige'] == 1.0) & (race_nige_cnt == 1.0)).astype(float)

        # 4. レースクラス（水準・新馬・牝馬限定・障害）
        cls_src = df_in['クラス'] if 'クラス' in df_in.columns else (df_in['レースクラス'] if 'レースクラス' in df_in.columns else pd.Series('', index=df_in.index))
        cls_s = cls_src.fillna('').astype(str).apply(lambda x: unicodedata.normalize('NFKC', x))
        d['class_lvl'] = cls_s.apply(parse_class_level_v31).astype(float)
        d['is_shinba'] = cls_s.str.contains('新馬').astype(float)
        d['is_hinba'] = cls_s.str.contains('牝').astype(float)
        d['is_shogai'] = (cls_s.str.contains('障害') | (df_in['track'].astype(str) == '障')).astype(float)

        # 5. 芝ダート変わり
        td_src = df_in['芝ダ替'] if '芝ダ替' in df_in.columns else (df_in['芝ダート変わり'] if '芝ダート変わり' in df_in.columns else pd.Series('', index=df_in.index))
        td_s = td_src.fillna('').astype(str)
        d['is_shiba_to_dirt'] = td_s.str.contains('芝→ダ').astype(float)
        d['is_dirt_to_shiba'] = td_s.str.contains('ダ→芝').astype(float)

        # 6. ブリンカー
        b_src = df_in['ブリンカー'] if 'ブリンカー' in df_in.columns else pd.Series('', index=df_in.index)
        b_s = b_src.fillna('').astype(str).apply(lambda x: unicodedata.normalize('NFKC', x).strip().upper())
        d['has_blinker'] = b_s.str.contains('B|初').astype(float)

        # 7. 枠順（馬番比率・ダート×外枠）
        uma_num = pd.to_numeric(df_in['馬番'], errors='coerce').fillna(1.0)
        d['umaban_ratio'] = ((uma_num - 1.0) / (n_run - 1.0).replace(0, 1.0)).clip(0.0, 1.0).astype(float)
        d['dirt_x_outer'] = is_dirt * d['umaban_ratio']

        feat_cols += [
            'prev_fin', 'prev_fin_z', 'is_prev_top3',
            'is_first_run', 'interval_wks', 'is_long_rest',
            'style_nige', 'style_senko', 'style_chudan', 'style_sashi',
            'race_nige_cnt', 'race_front_ratio', 'is_lone_nige',
            'class_lvl', 'is_shinba', 'is_hinba', 'is_shogai',
            'is_shiba_to_dirt', 'is_dirt_to_shiba',
            'has_blinker', 'umaban_ratio', 'dirt_x_outer',
        ]

    return d[feat_cols], feat_cols, meds


def _prepare_raw_for_v30_training(raw_tr):
    """学習用CSVの列名を正規化し、着順確定済みの実出走馬のみ抽出（V3.1 6列の有無も自動判定）"""
    if raw_tr is None or raw_tr.empty:
        return pd.DataFrame(), False
    fin_col = '結果着順' if '結果着順' in raw_tr.columns else ('着順' if '着順' in raw_tr.columns else None)
    if fin_col is None:
        return pd.DataFrame(), False

    df = raw_tr.copy()
    df['finish'] = df[fin_col].apply(parse_finish_num)
    df = df[df['finish'].notna() & (~df[fin_col].isin(['消', '外']))].copy()
    if len(df) < 300:
        return pd.DataFrame(), False

    df['日付_str'] = df['日付'].astype(str).str.strip() if '日付' in df.columns else '0'
    br_col = '場所R' if '場所R' in df.columns else ('レース' if 'レース' in df.columns else '場R')
    df['race_uid'] = df[br_col].astype(str).str.strip()
    grp_key = df['日付_str'] + '_' + df['race_uid']
    has_win = df.groupby(grp_key)['finish'].transform(lambda s: (s == 1).any())
    df = df[has_win].copy()

    dist_s = df['距離'].fillna('芝1600').astype(str) if '距離' in df.columns else pd.Series(['芝1600'] * len(df), index=df.index)
    df['track'] = dist_s.str[0]
    df['dist'] = pd.to_numeric(dist_s.str.extract(r'(\d+)')[0], errors='coerce').fillna(1600).astype(int)

    alias_val = {
        'F': ['F', 'F指数'], 'S': ['S', 'S指数'], 'ARM': ['ARM', 'ARMS指数'],
        'TUA': ['TUA', 'TUA指数'], 'Fup2': ['Fup2', 'Fup2指数'],
        '坂路調': ['坂路調', '坂路調指数'], '坂路血': ['坂路血', '坂路血指数'],
        '時計血': ['時計血', '時計血指数'], 'コース連': ['コース連', 'コース連指数'],
        '血統連': ['血統連', '血統連指数'], 'バランス': ['バランス', 'バランス指数'],
    }
    for k, cands in alias_val.items():
        found_c = next((c for c in cands if c in df.columns), None)
        df[k] = pd.to_numeric(df[found_c], errors='coerce') if found_c else np.nan

    df['馬番'] = pd.to_numeric(df['馬番'], errors='coerce').fillna(99).astype(int) if '馬番' in df.columns else 1
    j_ser = df['騎手'].fillna('').astype(str) if '騎手' in df.columns else pd.Series([''] * len(df), index=df.index)
    pc_ser = df['前走騎手・今走騎手'].fillna('').astype(str) if '前走騎手・今走騎手' in df.columns else pd.Series([''] * len(df), index=df.index)
    t_ser = df['テン乗り'].fillna('').astype(str) if 'テン乗り' in df.columns else pd.Series([''] * len(df), index=df.index)
    df['is_tennori'] = [detect_tennori(j, pc, t) for j, pc, t in zip(j_ser, pc_ser, t_ser)]
    df['距離差'] = pd.to_numeric(df['距離差'], errors='coerce') if '距離差' in df.columns else np.nan
    wt_col = next((c for c in ['前馬体重', '前場体重', '馬体重'] if c in df.columns), None)
    df['前場体重'] = pd.to_numeric(df[wt_col], errors='coerce') if wt_col else np.nan
    sire_col = next((c for c in ['種牡馬', '父'] if c in df.columns), None)
    df['種牡馬'] = df[sire_col].fillna('').astype(str) if sire_col else ''

    # V3.1-Pure 安全6列の存在チェック＆保持
    b_col = next((c for c in ['ブリンカー（B）', 'ブリンカー(B)', 'ブリンカー', 'B'] if c in df.columns), None)
    has_v31 = all(c in df.columns for c in V31_REQ_RAW_COLS) and (b_col is not None)
    if has_v31:
        df['前走着順数値'] = df['前走着順'].apply(parse_prev_finish_num)
        df['間隔生'] = df['間隔'].fillna('').astype(str)
        df['前走脚質生'] = df['前走脚質'].fillna('').astype(str)
        df['クラス'] = df['レースクラス'].fillna('').astype(str)
        df['芝ダ替'] = df['芝ダート変わり'].fillna('').astype(str)
        df['ブリンカー'] = df[b_col].fillna('').astype(str)

    return df, has_v31


@st.cache_resource(show_spinner="🤖 V3.1-Pure 連続値AI（GBDT）を自動学習中...")
def train_v30_ai_bundle(train_csv_path, file_mtime=0.0, uploaded_bytes=None):
    if not HAS_SKLEARN:
        return None
    if uploaded_bytes is not None:
        raw_tr = None
        for enc in ['utf-8-sig', 'cp932', 'shift-jis', 'utf-8']:
            try:
                raw_tr = pd.read_csv(io.BytesIO(uploaded_bytes), encoding=enc, low_memory=False)
                if not raw_tr.empty:
                    raw_tr.columns = [str(c).strip() for c in raw_tr.columns]
                    break
            except Exception:
                continue
    elif train_csv_path and os.path.exists(train_csv_path):
        raw_tr = read_csv_auto_encoding(train_csv_path)
    else:
        return None

    tr_df, use_v31 = _prepare_raw_for_v30_training(raw_tr)
    if tr_df.empty or len(tr_df) < 500:
        return None

    X_tr, feat_cols, meds = build_v30_feature_matrix(tr_df, train_medians=None, use_v31=use_v31)
    y_win = (tr_df['finish'] == 1).astype(int).values
    y_t3  = (tr_df['finish'] <= 3).astype(int).values

    gb_win = HistGradientBoostingClassifier(
        max_iter=150, max_depth=3, learning_rate=0.05,
        min_samples_leaf=80, l2_regularization=5.0, random_state=42
    )
    gb_t3 = HistGradientBoostingClassifier(
        max_iter=150, max_depth=3, learning_rate=0.05,
        min_samples_leaf=80, l2_regularization=5.0, random_state=42
    )
    gb_win.fit(X_tr, y_win)
    gb_t3.fit(X_tr, y_t3)

    # 学習データ上の1位−2位確率差の分位点（接戦／抜出／超抜出の自動判定基準）
    p_tr = gb_win.predict_proba(X_tr)[:, 1]
    grp_key = tr_df['日付_str'].astype(str) + '_' + tr_df['race_uid'].astype(str)
    p_norm = pd.Series(p_tr, index=tr_df.index).groupby(grp_key).transform(lambda s: s / s.sum())
    gaps = p_norm.groupby(grp_key).apply(
        lambda s: float(np.sort(s.values)[-1] - np.sort(s.values)[-2]) if len(s) >= 2 else 0.0
    )
    q50_gap = float(gaps.quantile(0.50))
    q75_gap = float(gaps.quantile(0.75))
    q90_gap = float(gaps.quantile(0.90))

    return {
        'gb_win': gb_win,
        'gb_t3': gb_t3,
        'feat_cols': feat_cols,
        'medians': meds,
        'use_v31': use_v31,
        'model_version': 'V3.1-Pure' if use_v31 else 'V3.0互換',
        'q50_gap': q50_gap,
        'q75_gap': q75_gap,
        'q90_gap': q90_gap,
        'n_races': int(grp_key.nunique()),
        'n_rows': int(len(tr_df)),
        'n_features': int(len(feat_cols)),
    }


def allocate_budget_100(amount, ratio):
    return int(round(amount * ratio / 100.0) * 100)


def build_pick5_plan(df_all, total_budget=10000, special_mode='win1'):
    """
    『🏆 本日の厳選5R』抽出（決定論的タイブレーク固定）
    - AI稼働時: 本線3R = gap12上位3R / 特注2R = 残りから AI4内×厳選AT特注 の裏付けpt上位2R
    - AI非稼働時（V2.9互換）: 本線3R = S級優先・◎総合pt上位3R / 特注2R = 残りから厳選AT裏付けpt上位2R
    """
    ai_on = ('ai_active' in df_all.columns) and bool(df_all['ai_active'].iloc[0])
    # レース別サマリー作成
    r_rows = []
    for r_uid_k, g in df_all.groupby('race_uid', sort=False):
        res_k = analyze_race_and_tickets_v261(g)
        v_name = str(g['競馬場名'].iloc[0])
        r_no = int(g['R番号'].iloc[0])
        cond = f"{g['track'].iloc[0]}{int(g['dist'].iloc[0])}m"
        n_h = int(len(g))
        if ai_on:
            vp = res_k['v30_pack']
            a1 = vp['ai_top1']
            a2 = vp['ai_top2']
            hyb_t = vp['hyb_top']
            r_rows.append({
                'race_uid': r_uid_k, 'venue': v_name, 'R': r_no, 'cond': cond, 'n_h': n_h,
                'gap12': float(vp['ai_gap12']),
                'a1_pwin': float(a1['ai_p_win']),
                'a1_pt3': float(a1['ai_p_t3']),
                'is_super': bool(a1.get('is_ai_super_nukedashi', False)),
                'is_nuke': bool(vp['is_nuke']),
                'is_close': bool(vp['is_close']),
                'ai_race_type': str(vp['ai_race_type']),
                'is_dango': bool(res_k['is_f_dango']),
                'grade': res_k['grade_label'],
                'has_hyb': hyb_t is not None,
                'hyb_pt': float(hyb_t['at_boost_pt']) if hyb_t is not None else 0.0,
                'hyb_pwin': float(hyb_t['ai_p_win']) if hyb_t is not None else 0.0,
                'res': res_k,
                'g': g,
            })
        else:
            atp = res_k['v29_at_pack']
            tg = atp['top_gold'] if atp is not None else None
            pw_k = res_k['pick_win']
            r_rows.append({
                'race_uid': r_uid_k, 'venue': v_name, 'R': r_no, 'cond': cond, 'n_h': n_h,
                'gap12': float(res_k['race_f_diff12']),
                'a1_pwin': float(pw_k['v25_score']),
                'a1_pt3': 0.0,
                'is_super': res_k['grade_label'] == 'S級',
                'is_nuke': res_k['grade_label'] in ('S級', 'A級'),
                'is_close': bool(res_k['is_f_dango']),
                'ai_race_type': f"V2.9 {res_k['grade_label']}",
                'is_dango': bool(res_k['is_f_dango']),
                'grade': res_k['grade_label'],
                'has_hyb': tg is not None,
                'hyb_pt': float(tg['at_boost_pt']) if tg is not None else 0.0,
                'hyb_pwin': float(tg['v25_score']) if tg is not None else 0.0,
                'res': res_k,
                'g': g,
            })

    rdf = pd.DataFrame(r_rows)
    if rdf.empty:
        return [], {'ai_on': ai_on, 'n_total': 0, 'n_super': 0, 'n_nuke': 0, 'n_close': 0, 'main_sum': 0, 'sp_sum': 0, 'grand_sum': 0}

    if ai_on:
        main3 = rdf.sort_values(['gap12', 'a1_pwin', 'R', 'race_uid'], ascending=[False, False, True, True]).head(3)
        rem_sp = rdf[(~rdf['race_uid'].isin(main3['race_uid'])) & rdf['has_hyb']]
        sp2 = rem_sp.sort_values(['hyb_pt', 'hyb_pwin', 'R', 'race_uid'], ascending=[False, False, True, True]).head(2)
    else:
        g_ord = {'S級': 1, 'A級': 2, 'B級': 3, 'C級': 4}
        rdf_ok = rdf[~rdf['is_dango']]
        if len(rdf_ok) < 5:
            rdf_ok = rdf
        rdf_ok = rdf_ok.copy()
        rdf_ok['g_ord'] = rdf_ok['grade'].map(g_ord).fillna(9)
        main3 = rdf_ok.sort_values(['g_ord', 'a1_pwin', 'R', 'race_uid'], ascending=[True, False, True, True]).head(3)
        rem_sp = rdf_ok[(~rdf_ok['race_uid'].isin(main3['race_uid'])) & rdf_ok['has_hyb']]
        sp2 = rem_sp.sort_values(['hyb_pt', 'hyb_pwin', 'R', 'race_uid'], ascending=[False, False, True, True]).head(2)

    # 予算配分（5R基準: 25%, 20%, 20%, 20%, 15% → 10,000円なら 2500/2000/2000/2000/1500）
    slot_ratios = [0.25, 0.20, 0.20, 0.20, 0.15]
    picks = []

    def _split_win_um(r_budget, n_opps):
        if n_opps <= 0 or r_budget < 400:
            return r_budget, 0, 0
        # 馬連を約60%・均等100円単位で配分、残りを単勝へ
        um_unit = max(100, int((r_budget * 0.60) // n_opps // 100) * 100)
        um_tot = um_unit * n_opps
        if um_tot >= r_budget:
            um_unit = max(100, int((r_budget - 100) // n_opps // 100) * 100)
            um_tot = um_unit * n_opps
        win_amt = r_budget - um_tot
        return int(win_amt), int(um_unit), int(um_tot)

    # 本線3R
    for idx_m, (_, row_m) in enumerate(main3.iterrows()):
        r_bud = max(400, allocate_budget_100(total_budget, slot_ratios[idx_m]))
        res_m = row_m['res']
        if ai_on:
            vp = res_m['v30_pack']
            axis_h = vp['ai_top1']
            opps = vp['ai_um_opp']
        else:
            axis_h = res_m['pick_win']
            opps = [x for x in res_m['rec_c2'] if x != int(axis_h['馬番'])][:3]
        win_amt, um_unit, um_tot = _split_win_um(r_bud, len(opps))
        picks.append({
            'slot_no': idx_m + 1,
            'slot_kind': 'main',
            'slot_label': f"本線 {idx_m + 1}位",
            'row': row_m,
            'axis_h': axis_h,
            'opps': opps,
            'win_amt': win_amt,
            'um_unit': um_unit,
            'um_tot': um_tot,
            'budget': win_amt + um_tot,
        })

    # 特注2R
    for idx_s, (_, row_s) in enumerate(sp2.iterrows()):
        r_bud = max(100, allocate_budget_100(total_budget, slot_ratios[3 + idx_s]))
        res_s = row_s['res']
        if ai_on:
            vp = res_s['v30_pack']
            axis_h = vp['hyb_top']
            opps = vp['hyb_opp']
        else:
            atp = res_s['v29_at_pack']
            axis_h = atp['top_gold']
            opps = atp['s1_um_opp'][:3]
        if special_mode == 'win1':
            win_amt, um_unit, um_tot = r_bud, 0, 0
        else:
            win_amt, um_unit, um_tot = _split_win_um(r_bud, len(opps))
        picks.append({
            'slot_no': 4 + idx_s,
            'slot_kind': 'special',
            'slot_label': f"特注 {idx_s + 1}位",
            'row': row_s,
            'axis_h': axis_h,
            'opps': opps,
            'win_amt': win_amt,
            'um_unit': um_unit,
            'um_tot': um_tot,
            'budget': win_amt + um_tot,
        })

    main_sum = sum(p['budget'] for p in picks if p['slot_kind'] == 'main')
    sp_sum = sum(p['budget'] for p in picks if p['slot_kind'] == 'special')
    meta = {
        'ai_on': ai_on,
        'n_total': int(len(rdf)),
        'n_super': int(rdf['is_super'].sum()),
        'n_nuke': int(rdf['is_nuke'].sum()),
        'n_close': int(rdf['is_close'].sum()),
        'main_sum': int(main_sum),
        'sp_sum': int(sp_sum),
        'grand_sum': int(main_sum + sp_sum),
    }
    return picks, meta


# ==============================================================================
# ★ サイドバー：統合CSV自動選択（日付新しい順・最新自動ロード）
# ==============================================================================
st.sidebar.markdown("### 📁 データソース設定（V3.1-Pure完成版）")

csv_files = discover_integrated_csvs()
uploaded_file = st.sidebar.file_uploader("📤 CSV手動アップロード（任意）", type=["csv"])

raw_df = pd.DataFrame()
active_source_label = ""

if uploaded_file is not None:
    raw_df = read_csv_auto_encoding(uploaded_file)
    active_source_label = f"アップロード: {uploaded_file.name}"
elif csv_files:
    file_display_map = {}
    for p in csv_files:
        _, y, mo, d, _, bname = extract_date_sort_key(p)
        date_tag = f"[{mo:02d}/{d:02d}] " if y > 0 else ""
        file_display_map[p] = f"{date_tag}{bname}"

    selected_csv_path = st.sidebar.selectbox(
        "統合CSV一覧（日付新しい順）",
        options=csv_files,
        index=0,
        format_func=lambda p: file_display_map.get(p, os.path.basename(p)),
        key="csv_file_selector",
    )
    raw_df = read_csv_auto_encoding(selected_csv_path)
    active_source_label = os.path.basename(selected_csv_path)
else:
    st.error("⚠️ リポジトリ内に統合CSVが見つかりません。サイドバーからCSVをアップロードするか、リポジトリに配置してください。")
    st.stop()

if raw_df.empty:
    st.error("⚠️ 選択されたCSVの読み込みに失敗したか、データが空です。")
    st.stop()

if st.session_state.get("last_loaded_source") != active_source_label:
    st.session_state["last_loaded_source"] = active_source_label
    st.session_state.pop("sync_venue", None)
    st.session_state.pop("sync_race_uid", None)


# ==============================================================================
# データクレンジング & 全列柔軟マッピング（38列・42列・46列・49列完全対応）
# ==============================================================================
def get_series(df, candidates, default_val=""):
    for col in candidates:
        if col in df.columns:
            return df[col]
    return pd.Series([default_val] * len(df), index=df.index)


df_work = raw_df.copy()

if '日付' in df_work.columns:
    avail_dates = sorted(df_work['日付'].dropna().unique().tolist(), reverse=True)
    if len(avail_dates) > 1:
        sel_date = st.sidebar.selectbox("📅 CSV内開催日フィルタ", avail_dates, index=0)
        df_work = df_work[df_work['日付'] == sel_date].copy()
    elif len(avail_dates) == 1:
        sel_date = avail_dates[0]
    else:
        sel_date = ""
else:
    sel_date = ""

venue_dict = {
    '東': '東京', '中': '中山', '京': '京都', '阪': '阪神', '名': '中京',
    '小': '小倉', '新': '新潟', '福': '福島', '函': '函館', '札': '札幌'
}
venue_short_dict = {v: k for k, v in venue_dict.items()}

def parse_basho_r(val):
    s = str(val).strip()
    m = re.match(r'([^\d]+)(\d+)', s)
    if m:
        v_short = m.group(1)
        r_num = int(m.group(2))
        return venue_dict.get(v_short, v_short), r_num
    return 'その他', 99

basho_r_ser = get_series(df_work, ['場所R', 'レース', '場R'], '東1')
parsed_vr = basho_r_ser.apply(parse_basho_r)
df_work['競馬場名'] = [p[0] for p in parsed_vr]
df_work['R番号'] = [p[1] for p in parsed_vr]
df_work['race_uid'] = basho_r_ser.fillna('').astype(str).str.strip()

dist_raw_ser = get_series(df_work, ['距離'], '芝1600').fillna('芝1600').astype(str)
df_work['dist'] = pd.to_numeric(dist_raw_ser.str.extract(r'(\d+)')[0], errors='coerce').fillna(1600).astype(int)
track_raw_ser = get_series(df_work, ['芝ダ', 'トラック', 'コース'], '')
df_work['track'] = [
    infer_track_type(v, d, r, tr if str(tr).strip() != '' else dr)
    for v, d, r, tr, dr in zip(df_work['競馬場名'], df_work['dist'], df_work['R番号'], track_raw_ser, dist_raw_ser)
]

index_alias_map = {
    'Fup2': (['Fup2', 'Fup2指数'], ['Fup2順位', 'Fup2指数順位']),
    'F': (['F', 'F指数'], ['F順位', 'F指数順位']),
    'ARM': (['ARM', 'ARMS指数'], ['ARM順位', 'ARMS指数順位']),
    'TUA': (['TUA', 'TUA指数'], ['TUA順位', 'TUA指数順位']),
    'S': (['S', 'S指数'], ['S順位', 'S指数順位']),
    '坂路調': (['坂路調', '坂路調指数'], ['坂路調順位']),
    '坂路血': (['坂路血', '坂路血指数'], ['坂路血順位']),
    '時計血': (['時計血', '時計血指数'], ['時計血順位']),
    'コース連': (['コース連', 'コース連指数'], ['コース連順位']),
    '血統連': (['血統連', '血統連指数'], ['血統連順位']),
    'バランス': (['バランス', 'バランス指数'], ['バランス順位']),
}
for canonical, (val_cands, rk_cands) in index_alias_map.items():
    df_work[canonical] = pd.to_numeric(get_series(df_work, val_cands, 0.0), errors='coerce').fillna(0.0)
    df_work[canonical + '順位'] = pd.to_numeric(get_series(df_work, rk_cands, 99), errors='coerce').fillna(99).astype(int)

df_work['人気'] = pd.to_numeric(get_series(df_work, ['人気順位', '単勝人気順位', '人気'], 99), errors='coerce').fillna(99).astype(int)
df_work['馬番'] = pd.to_numeric(get_series(df_work, ['馬番'], 99), errors='coerce').fillna(99).astype(int)
df_work['馬名'] = get_series(df_work, ['馬名'], '').fillna('').astype(str).apply(clean_name)
df_work['調教師'] = get_series(df_work, ['調教師', '厩舎'], '').fillna('').astype(str).apply(clean_name)

jockey_raw_ser = get_series(df_work, ['騎手'], '').fillna('').astype(str)
prev_curr_j_ser = get_series(df_work, ['前走騎手・今走騎手'], '').fillna('').astype(str)
tennori_raw_ser = get_series(df_work, ['テン乗り', '乗り替わり'], '').fillna('').astype(str)
df_work['is_tennori'] = [
    detect_tennori(j, pc, t)
    for j, pc, t in zip(jockey_raw_ser, prev_curr_j_ser, tennori_raw_ser)
]
df_work['騎手'] = jockey_raw_ser.apply(clean_name)
df_work['種牡馬'] = get_series(df_work, ['種牡馬', '父'], '').fillna('').astype(str).apply(clean_name)

df_work['坂路分類'] = get_series(df_work, ['坂路分類', '坂路ラップ分類', 'ラップ分類'], '').fillna('').astype(str).str.strip()
df_work['キャリア'] = pd.to_numeric(get_series(df_work, ['キャリア', '戦数', '出走数'], np.nan), errors='coerce')
df_work['単勝順位'] = pd.to_numeric(get_series(df_work, ['単勝順位'], np.nan), errors='coerce')
df_work['複勝順位'] = pd.to_numeric(get_series(df_work, ['複勝順位'], np.nan), errors='coerce')
df_work['断層直下'] = get_series(df_work, ['断層直下'], '').fillna('').astype(str).str.strip().isin(['1', 'True', 'true', '○', '●', '有', 'Yes'])

c_horse_ser = get_series(df_work, ['C(馬)', 'C馬'], '').fillna('').astype(str).str.strip()
gtv_mark_ser = get_series(df_work, ['印（C,N,Z,M）', '印(C,N,Z,M)', '印', 'GTV印'], '').fillna('').astype(str).str.strip()
df_work['C馬フラグ'] = c_horse_ser
df_work['GTV印'] = gtv_mark_ser
df_work['ブリンカー'] = get_series(df_work, ['ブリンカー（B）', 'ブリンカー(B)', 'ブリンカー', 'B'], '').fillna('').astype(str).str.strip()
df_work['前走相手掲示板'] = get_series(df_work, ['前走相手次走掲示板'], '').fillna('').astype(str).str.strip()
df_work['前走相手馬券内'] = get_series(df_work, ['前走相手次走馬券内'], '').fillna('').astype(str).str.strip()
df_work['クラス'] = get_series(df_work, ['レースクラス', 'クラス', '条件', 'レース名'], '').fillna('').astype(str).str.strip()
df_work['芝ダ替'] = get_series(df_work, ['芝ダート変わり', '芝ダ替'], '').fillna('').astype(str).str.strip()
df_work['前走着順数値'] = get_series(df_work, ['前走着順'], np.nan).apply(parse_prev_finish_num)
df_work['間隔生'] = get_series(df_work, ['間隔'], '').fillna('').astype(str).str.strip()
df_work['間隔'] = pd.to_numeric(df_work['間隔生'], errors='coerce').fillna(0)
df_work['距離差'] = pd.to_numeric(get_series(df_work, ['距離差'], np.nan), errors='coerce')
df_work['前場体重'] = pd.to_numeric(get_series(df_work, ['前場体重', '前馬体重', '馬体重'], 0), errors='coerce').fillna(0)
df_work['結果着順数値'] = get_series(df_work, ['結果着順', '着順'], np.nan).apply(parse_finish_num)

total_horses = df_work.groupby('race_uid')['馬番'].transform('count')
def calc_waku(u, total):
    if total <= 8:
        return max(1, min(8, int(u)))
    base = total // 8
    rem = total % 8
    waku_counts = [base + (1 if 8 - i <= rem else 0) for i in range(8)]
    curr = 1
    for w_idx, cnt in enumerate(waku_counts, start=1):
        if curr <= u < curr + cnt:
            return w_idx
        curr += cnt
    return 8

df_work['枠番'] = [calc_waku(u, t) for u, t in zip(df_work['馬番'], total_horses)]

front_style_ser = get_series(df_work, ['前走脚質', '前脚質', '脚質'], '').fillna('').astype(str)
df_work['前走脚質生'] = front_style_ser.str.strip()
def infer_style(s_raw, s_rank, f_rank):
    s1 = s_raw.strip()
    if '逃' in s1:
        return '逃げ'
    if '先' in s1:
        return '先行'
    if '差' in s1:
        return '差し'
    if '追' in s1 or '後' in s1:
        return '追込'
    if s_rank <= 2:
        return '先行'
    if f_rank <= 2 and s_rank >= 6:
        return '差し'
    return '中団'

df_work['脚質'] = [
    infer_style(sr, s_rk, f_rk)
    for sr, s_rk, f_rk in zip(front_style_ser, df_work['S順位'], df_work['F順位'])
]

df_work = df_work.sort_values(['競馬場名', '騎手', '馬番', 'R番号']).reset_index(drop=True)
same_grp_cols = ['競馬場名', '騎手', '馬番']
df_work['same_num_cnt'] = df_work.groupby(same_grp_cols)['R番号'].transform('count')
df_work['same_num_seq'] = df_work.groupby(same_grp_cols).cumcount() + 1

first_leg_df = df_work[df_work['same_num_seq'] == 1][same_grp_cols + ['R番号', '人気', '結果着順数値']].rename(
    columns={'R番号': 'same_first_r', '人気': 'same_first_pop', '結果着順数値': 'same_first_fin'}
)
df_work = pd.merge(df_work, first_leg_df, on=same_grp_cols, how='left')
df_work = df_work.sort_values(['競馬場名', 'R番号', '馬番']).reset_index(drop=True)

# ==============================================================================
# ★ サイドバー：V3.0 連続値AI 自動学習データ設定
# ==============================================================================
st.sidebar.markdown("---")
st.sidebar.markdown("### 🤖 V3.1-Pure 連続値AI設定")
v30_bundle = None
v30_train_label = "未学習（V2.9互換モード）"

if not HAS_SKLEARN:
    st.sidebar.warning("⚠️ `scikit-learn` 未インストールのためV2.9モードで稼働中。`requirements.txt` に `scikit-learn` を追記するとAIが有効になります。")
else:
    train_cands = discover_training_csvs(csv_files) if csv_files else []
    up_train = st.sidebar.file_uploader("📚 AI学習用全期間CSV（任意・自動検出済）", type=["csv"], key="v30_train_up")
    if up_train is not None:
        v30_bundle = train_v30_ai_bundle(None, 0.0, uploaded_bytes=up_train.getvalue())
        v30_train_label = f"アップロード: {up_train.name}"
    elif train_cands:
        default_tr = train_cands[0]
        mtime = os.path.getmtime(default_tr) if os.path.exists(default_tr) else 0.0
        v30_bundle = train_v30_ai_bundle(default_tr, mtime, uploaded_bytes=None)
        v30_train_label = os.path.basename(default_tr)

    if v30_bundle is not None:
        ver_lbl = v30_bundle.get('model_version', 'V3.1-Pure')
        st.sidebar.success(
            f"✅ {ver_lbl} AI稼働中（{v30_bundle['n_features']}特徴量）\n"
            f"学習: {v30_bundle['n_races']:,}R ({v30_bundle['n_rows']:,}頭)\n"
            f"抜出: ≧{v30_bundle['q75_gap']*100:.1f}% / 超抜出: ≧{v30_bundle['q90_gap']*100:.1f}%\n"
            f"CSV: {v30_train_label}"
        )
        if not v30_bundle.get('use_v31', False):
            st.sidebar.info("ℹ️ 旧21列CSVで学習中のためV3.0互換モードです。27列の `v31_train_全期間統合_*.csv` を配置するとV3.1-Pureへ自動昇格します。")
    else:
        st.sidebar.info("ℹ️ 結果着順付きの全期間CSVが見つからないため、V2.9ルールベースで稼働中です。")

# ==============================================================================
# ★ サイドバー：芝クッション値設定
# ==============================================================================
st.sidebar.markdown("---")
st.sidebar.markdown("### 🏟️ クッション値設定")
default_cushions = {
    '東京': 9.4, '中山': 9.6, '京都': 10.1, '阪神': 9.5, '中京': 9.6,
    '新潟': 9.2, '福島': 9.1, '小倉': 9.3, '札幌': 7.5, '函館': 7.4
}
cur_venues = df_work['競馬場名'].unique().tolist()
if not cur_venues:
    st.error("⚠️ 開催場データが見つかりません。")
    st.stop()

preview_venue = st.session_state.get("sync_venue", cur_venues[0])
if preview_venue not in cur_venues:
    preview_venue = cur_venues[0]

c_val = st.sidebar.number_input(
    f"芝クッション値 ({preview_venue})",
    min_value=6.5,
    max_value=12.5,
    value=float(default_cushions.get(preview_venue, 9.5)),
    step=0.1,
)

# ==============================================================================
# ★ サイドバー下部：主要指数 1〜3位抽出フィルター
# ==============================================================================
st.sidebar.markdown("---")
st.sidebar.markdown("### 🔍 主要指数 1〜3位抽出")
st.sidebar.caption("チェックした指数の1〜3位該当馬のみ右側に表示")

flt_f_top3 = st.sidebar.checkbox("F指数 (1〜3位)", value=False, key="flt_f_top3")
flt_fup_top3 = st.sidebar.checkbox("Fup2 (1〜3位)", value=False, key="flt_fup_top3")
flt_arm_top3 = st.sidebar.checkbox("ARMS指数 (1〜3位)", value=False, key="flt_arm_top3")
flt_tua_top3 = st.sidebar.checkbox("TUA指数 (1〜3位)", value=False, key="flt_tua_top3")
flt_s_top3 = st.sidebar.checkbox("S指数 (1〜3位)", value=False, key="flt_s_top3")

flt_mode = st.sidebar.radio(
    "抽出条件",
    ["すべて満たす (AND)", "いずれか (OR)"],
    index=0,
    horizontal=True,
    key="flt_top3_mode",
)

active_top3_filters = []
if flt_f_top3:
    active_top3_filters.append(("F指数1〜3位", "F順位"))
if flt_fup_top3:
    active_top3_filters.append(("Fup2 1〜3位", "Fup2順位"))
if flt_arm_top3:
    active_top3_filters.append(("ARMS1〜3位", "ARM順位"))
if flt_tua_top3:
    active_top3_filters.append(("TUA1〜3位", "TUA順位"))
if flt_s_top3:
    active_top3_filters.append(("S指数1〜3位", "S順位"))

# ==============================================================================
# ★ V2.8 危険馬警告バッジ＆減点スコアリングエンジン（全期間検証最適化）
# ==============================================================================
def evaluate_danger_horse_v261(row, is_sss=False, is_arms_exempt=False, is_dirt_tua1_exempt=False):
    danger_badges = []
    penalty = 0.0
    danger_reasons = []

    pop = int(row['人気'])
    f_val = float(row['F'])
    f_rk = int(row['F順位'])
    fup_val = int(round(float(row['Fup2'])))
    jockey = str(row['騎手'])
    trainer = str(row['調教師'])
    cls_str = str(row['クラス'])
    is_ten = bool(row['is_tennori'])
    lap_type = str(row['坂路分類']).strip().upper()
    career = row['キャリア']
    win_rk = row['単勝順位']
    place_rk = row['複勝順位']
    is_under_fault = bool(row['断層直下'])

    # 修正①：⚠️人気F陥落は「F順位6位以下」のみに限定し、-10pt（黄信号：軸回避・相手許可）へ適正化
    if pop <= 3 and f_rk >= 6:
        danger_badges.append("<span class='badge-danger-yellow'>⚠️人気F陥落</span>")
        penalty -= 10.0
        danger_reasons.append(f"人気1〜3位×F{f_rk}位(-10pt)")

    if 0 < fup_val <= 3 and f_rk >= 6:
        danger_badges.append("<span class='badge-cushion-danger'>⚠️Fup不振×低F</span>")
        penalty -= 15.0
        danger_reasons.append(f"Fup{fup_val}点×F{f_rk}位(-15pt)")

    if ('ルメール' in jockey) and ('木村' in trainer) and (0 < fup_val <= 4):
        danger_badges.append("<span class='badge-cushion-danger'>⚠️ルメ木村Fup低</span>")
        penalty -= 20.0
        danger_reasons.append(f"ルメール×木村×Fup{fup_val}点(-20pt)")

    if ('矢作' in trainer) and ('新馬' not in cls_str) and ('未勝利' not in cls_str):
        if pd.notna(career) and float(career) <= 6 and lap_type != 'A2':
            danger_badges.append("<span class='badge-danger-yellow'>⚠️矢作A2未達</span>")
            penalty -= 10.0
            danger_reasons.append(f"矢作1勝上×キャリア{int(career)}戦(-10pt)")

    # V2.8修正：坂路減速ラップ(B1〜B3)は加速特化厩舎のみ-10pt減点、その他厩舎は参考バッジのみ(0pt)
    ACCEL_SPECIALIST_TRAINERS = ('杉山', '矢作', '松永幹')
    if lap_type in ('B1', 'B2', 'B3'):
        if any(t in trainer for t in ACCEL_SPECIALIST_TRAINERS):
            danger_badges.append(f"<span class='badge-danger-yellow'>⚠️減速ラップ({lap_type})</span>")
            penalty -= 10.0
            danger_reasons.append(f"加速特化厩舎×坂路減速{lap_type}(-10pt)")
        else:
            danger_badges.append(f"<span class='badge-danger-ref'>ℹ️坂路減速({lap_type})</span>")

    eff_win_rk = float(win_rk) if pd.notna(win_rk) else float(pop)
    eff_place_rk = float(place_rk) if pd.notna(place_rk) else eff_win_rk
    if is_under_fault or (eff_win_rk <= 3 and eff_place_rk - eff_win_rk >= 3):
        danger_badges.append("<span class='badge-cushion-danger'>⚠️オッズ乖離</span>")
        penalty -= 15.0
        danger_reasons.append("単複乖離/断層直下(-15pt)")

    if is_ten and (0 < fup_val <= 3) and (f_val < 65.0):
        danger_badges.append("<span class='badge-danger-yellow'>⚠️テンFup低</span>")
        penalty -= 10.0
        danger_reasons.append(f"テン乗り×Fup{fup_val}点×F{f_val:.0f}(-10pt)")

    # 修正③：激危険（自動除外）を本当に走らない層へ最適化
    # - 4番人気以下 × 減点-25pt以下（Fup不振×低F + テンFup低等：全期間3着内率8.56%）
    # - Fup2=1点 かつ F65未満（SSS級除く：全期間3着内率4.19%）
    # V2.8.1〜V2.9修正⑪：Fup2≧2 かつ (ARMS≧120 / 非対称ARMS1 / ダート×TUA1位) は激危険の自動除外を免除し、穴・連下として残す
    is_fup1_dead = (fup_val == 1) and (f_val < 65.0) and (not is_sss)
    raw_extreme = (pop >= 4 and penalty <= -25.0)
    has_any_exempt = is_arms_exempt or is_dirt_tua1_exempt
    is_arms_exempted = raw_extreme and (not is_fup1_dead) and has_any_exempt and (fup_val >= 2)
    is_extreme_danger = (raw_extreme and (not is_arms_exempted)) or is_fup1_dead

    if is_fup1_dead:
        danger_badges.append("<span class='badge-cushion-danger'>🚫Fup1完全消し</span>")
        danger_reasons.append("Fup1点×F65未満(自動除外対象)")
    elif is_arms_exempted:
        if is_arms_exempt and is_dirt_tua1_exempt:
            ex_lbl = "ARMS/ダTUA1穴免除"
            ex_rsn = "ARMS特注＆ダートTUA1位により自動除外免除(穴・連下残し)"
        elif is_dirt_tua1_exempt:
            ex_lbl = "ダTUA1穴免除"
            ex_rsn = "ダートTUA1位(Fup2+)により自動除外免除(穴・連下残し)"
        else:
            ex_lbl = "ARMS穴免除"
            ex_rsn = "ARMS120+/非対称ARMS1により自動除外免除(穴・連下残し)"
        danger_badges.append(f"<span class='badge-v24-cyan'>🛡️{ex_lbl}</span>")
        danger_reasons.append(ex_rsn)

    if is_extreme_danger:
        danger_level = "激危険（完全消し）"
        danger_short = "激危険"
    elif is_arms_exempted:
        danger_level = "穴特注（激危険免除）"
        danger_short = "穴免除"
    elif penalty <= -20.0:
        danger_level = "危険（評価下げ）"
        danger_short = "危険"
    elif penalty <= -10.0:
        danger_level = "黄信号（押さえまで）"
        danger_short = "黄信号"
    else:
        danger_level = "問題なし"
        danger_short = ""

    return {
        'danger_score': penalty,
        'danger_badges_html': " ".join(danger_badges),
        'danger_level': danger_level,
        'danger_short': danger_short,
        'danger_reasons_str': " / ".join(danger_reasons),
        'is_yellow_or_worse': (penalty <= -10.0) or is_extreme_danger,
        'is_danger_or_worse': ((penalty <= -20.0) and (not is_arms_exempted)) or is_extreme_danger,
        'is_extreme_danger': is_extreme_danger,
        'is_arms_exempted': is_arms_exempted,
    }


# ==============================================================================
# ★ V2.5 + V2.8 再集計スコア＆特注・危険バッジ統合エンジン
# ==============================================================================
def get_second_arm_map(df_all):
    sec_map = {}
    for r_uid, grp in df_all.groupby('race_uid'):
        arms_sorted = sorted(grp['ARM'].tolist(), reverse=True)
        sec_map[r_uid] = arms_sorted[1] if len(arms_sorted) >= 2 else 0.0
    return sec_map


def get_race_f_stats_map(df_all):
    """
    各レースのF指数母標準偏差(ddof=0)・1-2位差・出走予定頭数を算出（V2.8）
    """
    stats_map = {}
    for r_uid, grp in df_all.groupby('race_uid'):
        f_vals = grp['F'].dropna().values.astype(float)
        n_entry = len(f_vals)
        if n_entry == 0:
            stats_map[r_uid] = {'f_std': 0.0, 'f_diff12': 0.0, 'n_entry': 0}
            continue
        f_sorted = np.sort(f_vals)[::-1]
        f_std = float(np.std(f_vals, ddof=0))
        f_diff12 = float(f_sorted[0] - f_sorted[1]) if n_entry >= 2 else 0.0
        stats_map[r_uid] = {
            'f_std': round(f_std, 2),
            'f_diff12': round(f_diff12, 1),
            'n_entry': int(n_entry),
        }
    return stats_map


second_arm_by_race = get_second_arm_map(df_work)
race_f_stats_map = get_race_f_stats_map(df_work)
S_GRADE_THRESHOLD = 130.0  # S級判定しきい値（調整あり: 130.0 / 調整なし: 125.0）
SHIBA_TOP_SIRES_V29 = {'フィエールマン', 'ダノンプレミアム', 'コントレイル', 'レイデオロ', 'ロードカナロア', 'アルアイン'}
DIRT_TOP_SIRES_V29 = {'ドレフォン', 'クリソベリル', 'ダノンレジェンド', 'ルヴァンスレーヴ', 'ナダル', 'キタサンブラック'}
TOP_SAME_NUM_JOCKEYS = {'岩田望来', '横山和生', '菅原明良', '嶋田純次', '岩田康誠'}


def evaluate_horse_v261(row):
    score = 0.0
    badges = []
    reasons = []

    f_val = float(row['F'])
    f_rk = int(row['F順位'])
    fup_val = int(round(float(row['Fup2'])))
    fup_rk = int(row['Fup2順位'])
    arm_val = float(row['ARM'])
    arm_rk = int(row['ARM順位'])
    tua_val = float(row['TUA'])
    tua_rk = int(row['TUA順位'])
    s_rk = int(row['S順位'])
    pop = int(row['人気'])
    waku = int(row['枠番'])
    track = row['track']
    venue = row['競馬場名']
    dist = int(row['dist'])
    r_num = int(row['R番号'])
    is_ten = bool(row['is_tennori'])
    cls_str = str(row['クラス'])
    weight = float(row['前場体重'])
    jockey = str(row['騎手'])
    trainer = str(row['調教師'])
    sire = str(row['種牡馬'])
    r_uid = row['race_uid']
    dd = row['距離差']

    mark_combined = unicodedata.normalize('NFKC', f"{row['C馬フラグ']}{row['GTV印']}").upper()
    blinker_str = unicodedata.normalize('NFKC', str(row['ブリンカー'])).upper()
    has_blinker = ('B' in blinker_str) or ('初' in blinker_str)
    prev_board_str = str(row['前走相手掲示板']).strip()
    has_prev_board = prev_board_str not in ['', 'nan', 'None', '0']

    is_f_s = (f_val >= 70.0)
    is_f_aplus = (f_val >= 65.0) or (f_val >= 63.0 and f_rk <= 2)
    is_f_bplus = (f_val >= 58.0) or (f_rk <= 3)

    is_sss = (f_val >= 65.0) and (arm_val >= 120.0) and (tua_val >= 200.0)
    is_four_crown = (f_rk <= 2) and (fup_rk <= 2) and (arm_rk <= 2) and (tua_rk <= 2)
    is_iron_partner = (f_rk == 1) and (arm_rk <= 3) and (tua_rk <= 3)

    # 1. 基礎指数スコア
    if f_val >= 72.0:
        score += 30.0
        reasons.append(f"F指数{f_val:.0f}(鉄板級+30pt)")
    elif f_val >= 65.0:
        score += 22.0
        reasons.append(f"F指数{f_val:.0f}(主役級+22pt)")
    elif f_val >= 60.0:
        score += 12.0

    if f_rk == 1:
        score += 15.0
    elif f_rk == 2:
        score += 8.0
    elif f_rk == 3:
        score += 5.0

    if arm_val >= 120.0:
        score += 14.0
        reasons.append(f"ARMS{arm_val:.0f}(高期待値+14pt)")
    if arm_rk == 1:
        score += 12.0
    elif arm_rk <= 3:
        score += 6.0

    if tua_val >= 190.0 and track == 'ダ' and tua_rk <= 3:
        score += 15.0
        reasons.append(f"ダートTUA{tua_val:.0f}({tua_rk}位+15pt)")
    elif tua_rk <= 3:
        score += 6.0

    if s_rk == 1:
        score += 10.0
    elif s_rk <= 3:
        score += 5.0

    if int(row['コース連順位']) <= 3:
        score += 12.0
    if int(row['血統連順位']) <= 3:
        score += 10.0
    if int(row['バランス順位']) <= 3:
        score += 12.0
    if int(row['坂路調順位']) <= 3:
        score += 10.0
    if int(row['坂路血順位']) <= 3 or int(row['時計血順位']) <= 3:
        score += 8.0

    if '芝→ダ' in str(row['芝ダ替']) and tua_rk <= 3:
        score += 18.0
        reasons.append("芝→ダ替わり×TUA上位(+18pt)")

    # 2. Fup2単体評価（検証済み：4点以上＝加点／3点以下＝減点）
    if fup_val in [1, 2] and (not is_sss) and f_val < 65.0:
        score -= 18.0
        reasons.append(f"Fup{fup_val}点地雷減点(-18pt)")
    elif fup_val == 3 and (not is_sss) and f_val < 65.0:
        score -= 6.0
        reasons.append("Fup3点減点(-6pt)")
    elif fup_val >= 5:
        if is_ten:
            if is_f_bplus:
                score += 25.0
                badges.append("<span class='badge-v24-cross'>🔥テンFup×F-B+</span>")
                reasons.append("🔥テンFup×F-B+クロス成立(+25pt)")
            else:
                score += 8.0
                reasons.append("テンFup単体抑制(+8pt)")
        else:
            base_fup = 20.0 if fup_val == 7 else (15.0 if fup_val == 6 else 11.0)
            score += base_fup
            reasons.append(f"継続Fup{fup_val}点(+{base_fup:.0f}pt)")
            if is_f_aplus:
                score += 15.0
                badges.append("<span class='badge-v24-gold'>🏆継続Fup×F-A+</span>")
                reasons.append("🏆継続Fup×F-A+クロス差分(+15pt)")
    elif fup_val == 4:
        score += 8.0
        reasons.append("Fup4点基準超え(+8pt)")

    # 3. 💣ダ食×TUA3 / 💣ダ食×Fup/F
    is_maiden_or_new = any(k in cls_str for k in ['新馬', '未勝利', '障害'])
    is_dashoku_base = (
        (track == 'ダ')
        and (s_rk == 1)
        and (waku in [6, 7, 8])
        and (weight >= 480 or weight == 0)
        and (not is_maiden_or_new)
    )
    if is_dashoku_base:
        if tua_rk <= 3 or tua_val >= 190.0:
            score += 70.0
            badges.append("<span class='badge-bomb'>💣ダ食×TUA3</span>")
            reasons.append("💣ダ食×TUA3特注(上限70pt)")
        elif (fup_val >= 5) or (f_val >= 62.0) or (f_rk <= 3):
            score += 65.0
            badges.append("<span class='badge-bomb'>💣ダ食×Fup/F</span>")
            reasons.append("💣ダ食×Fup/F特注(65pt)")
        else:
            score += 50.0
            badges.append("<span class='badge-bomb'>💣ダートで食う</span>")
            reasons.append("💣ダートで食う黄金先行(+50pt)")

    # 4. V2.4 既存クロス群
    if (f_val >= 72.0) and (track == 'ダ') and (waku == 8):
        score += 18.0
        badges.append("<span class='badge-v24-gold'>👑F72×ダ8枠</span>")
        reasons.append("👑F72×ダ8枠特注(+18pt)")

    if (f_val >= 72.0) and (fup_val in [6, 7]):
        score += 12.0
        badges.append("<span class='badge-v24-gold'>👑F72×Fup67</span>")
        reasons.append("👑F72×Fup67特注(+12pt)")

    if is_f_s and (arm_val >= 120.0):
        score += 12.0
        badges.append("<span class='badge-v24-cross'>⚡F-S×ARM120</span>")
        reasons.append("⚡F-S×ARM120クロス(+12pt)")

    if is_f_s and (fup_val in [6, 7]):
        score += 10.0
        badges.append("<span class='badge-v24-cross'>⚡F-S×Fup67</span>")
        reasons.append("⚡F-S×Fup67クロス(+10pt)")

    is_at_overlap = ((arm_val >= 120.0) or (arm_rk <= 3)) and ((tua_val >= 190.0) or (tua_rk <= 3))
    if (track == 'ダ') and ((tua_val >= 190.0) or (tua_rk <= 3 and tua_val >= 180.0)) and (fup_val in [6, 7]):
        add_pt = 8.0 if is_at_overlap else 18.0
        score += add_pt
        badges.append("<span class='badge-v24-cyan'>🎯ダTUA×Fup67</span>")
        reasons.append(f"🎯ダTUA×Fup67({'AT重複調整+8pt' if is_at_overlap else '+18pt'})")

    sec_arm = second_arm_by_race.get(r_uid, 0.0)
    is_asym_arm = (arm_rk == 1) and ((arm_val - sec_arm >= 12.0) or (arm_val >= 120.0)) and ((f_rk >= 3) or (pop >= 4))
    if is_asym_arm:
        score += 22.0
        badges.append("<span class='badge-v24-cyan'>🔄非対称ARMS1</span>")
        reasons.append("🔄非対称ARMS1特注(+22pt)")

    # 5. V2.5 新規追加8大ロジック＆特注バッジ
    if ('C' in mark_combined) and (arm_rk <= 3):
        score += 22.0
        badges.append("<span class='badge-v24-cyan'>💎C馬×ARMS3</span>")
        reasons.append("💎C馬×ARMS1〜3位(+22pt)")

    if ('N' in mark_combined) or ('M' in mark_combined):
        score += 20.0
        badges.append("<span class='badge-v25-magenta'>🔮特注印N/M</span>")
        reasons.append("🔮特注印N/M該当(+20pt)")

    sire_idx_detail = ""
    if (sire == 'シニスターミニスター') and (int(row['血統連順位']) == 1 or arm_rk == 1):
        sire_idx_detail = "シニスターミニスター×血統連/ARMS1位"
    elif (sire == 'ミッキーアイル') and (int(row['血統連順位']) == 1):
        sire_idx_detail = "ミッキーアイル×血統連1位"
    elif (sire == 'レイデオロ') and (arm_val >= 120.0):
        sire_idx_detail = "レイデオロ×ARMS120+"
    elif (sire == 'マジェスティックウォリアー') and (s_rk == 1 or (track == 'ダ' and tua_val >= 190.0)):
        sire_idx_detail = "マジェスティックウォリアー×S1/ダTUA190+"
    elif (sire == 'マインドユアビスケッツ') and (fup_val in [6, 7]):
        sire_idx_detail = "マインドユアビスケッツ×Fup6-7点"
    elif (sire == 'ドレフォン') and (fup_val in [6, 7] or int(row['血統連順位']) == 1 or arm_val >= 120.0):
        sire_idx_detail = "ドレフォン×Fup6-7/血統連1/ARMS120+"
    elif (sire == 'フィエールマン') and (arm_val >= 120.0):
        sire_idx_detail = "フィエールマン×ARMS120+"
    elif (sire == 'ドゥラメンテ') and (int(row['血統連順位']) == 1):
        sire_idx_detail = "ドゥラメンテ×血統連1位"
    elif (sire == 'カリフォルニアクローム') and (f_rk == 1):
        sire_idx_detail = "カリフォルニアクローム×F1位"
    elif (sire == 'シルバーステート') and (int(row['コース連順位']) == 1):
        sire_idx_detail = "シルバーステート×コース連1位"

    if sire_idx_detail:
        score += 18.0
        badges.append("<span class='badge-v25-emerald'>🧬種牡馬×指数特注</span>")
        reasons.append(f"🧬{sire_idx_detail}(+18pt)")

    course_sire_detail = ""
    if (sire == 'ゴールドドリーム') and (venue == '中山') and (track == 'ダ') and (dist == 1800):
        course_sire_detail = "ゴールドドリーム×中山ダ1800"
    elif (sire == 'リアルスティール') and (venue == '福島') and (track == 'ダ') and (dist == 1700):
        course_sire_detail = "リアルスティール×福島ダ1700"
    elif (sire in ['ダノンスマッシュ', 'モーリス']) and (venue == '東京') and (track == '芝') and (dist == 1400):
        course_sire_detail = f"{sire}×東京芝1400"
    elif (sire == 'シルバーステート') and (venue == '中山') and (track == '芝'):
        course_sire_detail = "シルバーステート×中山芝"
    elif (sire == 'シニスターミニスター') and (venue == '阪神') and (track == 'ダ'):
        course_sire_detail = "シニスターミニスター×阪神ダ"
    elif (sire == 'ドレフォン') and (venue == '京都') and (track == 'ダ'):
        course_sire_detail = "ドレフォン×京都ダ"
    elif (sire == 'サートゥルナーリア') and (venue == '京都') and (track == '芝') and (dist == 1600):
        course_sire_detail = "サートゥルナーリア×京都芝1600"
    elif (sire == 'ダイワメジャー') and (venue == '中山') and (track == 'ダ') and (dist == 1200):
        course_sire_detail = "ダイワメジャー×中山ダ1200"

    if course_sire_detail:
        score += 15.0
        badges.append("<span class='badge-v25-emerald'>🏟️コース巧者</span>")
        reasons.append(f"🏟️実証コース巧者({course_sire_detail}+15pt)")

    # 6. V2.6 動画「3つの罠」フィルター検証済み種牡馬ルール
    if (track == 'ダ') and (sire == 'グレーターロンドン'):
        score += 14.0
        badges.append("<span class='badge-v25-emerald'>✅検証本物:ダ×Gロンドン</span>")
        reasons.append("ダート×グレーターロンドン(換算勝19.8%/1発除外83.0%+14pt)")
    elif (track == 'ダ') and (sire == 'ナダル'):
        score += 10.0
        badges.append("<span class='badge-v25-emerald'>✅検証本物:ダ×ナダル</span>")
        reasons.append("ダート×ナダル(母数642/換算3着内40.3%+10pt)")
    elif (track == '芝') and pd.notna(dd) and (dd < 0) and (sire == 'サートゥルナーリア'):
        score += 12.0
        badges.append("<span class='badge-v25-emerald'>✅検証本物:短縮芝×サートゥル</span>")
        reasons.append("短縮・芝×サートゥルナーリア(1発除外単回99.6%+12pt)")
    elif (track == '芝') and pd.notna(dd) and (dd > 0) and (sire == 'キタサンブラック'):
        score -= 10.0
        badges.append("<span class='badge-danger-yellow'>⚠️延長芝×キタサン</span>")
        reasons.append("延長・芝×キタサンブラック(換算3着内24.9%/単46.2%-10pt)")
    elif (
        ((track == 'ダ') and pd.notna(dd) and (dd < 0) and (sire in ['ディスクリートキャット', 'ダノンレジェンド']))
        or ((track == 'ダ') and pd.notna(dd) and (dd > 0) and (sire == 'サートゥルナーリア'))
    ):
        badges.append("<span class='badge-danger-ref'>ℹ️参考(少母数/1発依存)</span>")
        reasons.append("種牡馬距離差:勝数10未満/1発寄与30%超のため参考扱い")

    # サブ指数連動
    is_sub_triple = (int(row['時計血順位']) == 1) and (int(row['坂路血順位']) == 1) and (fup_val >= 5)
    is_sub_cs = (int(row['コース連順位']) == 1) and (int(row['坂路調順位']) == 1)
    is_sub_bb = (int(row['血統連順位']) == 1) and (int(row['バランス順位']) == 1)

    if is_sub_triple:
        score += 16.0
        badges.append("<span class='badge-v25-emerald'>⚙️サブ指数連動</span>")
        reasons.append("⚙️時計血1×坂路血1×Fup5+(+16pt)")
    elif is_sub_cs:
        score += 10.0
        badges.append("<span class='badge-v25-emerald'>⚙️サブ指数連動</span>")
        reasons.append("⚙️コース連1×坂路調1(+10pt)")
    elif is_sub_bb and (pop >= 6):
        score += 10.0
        badges.append("<span class='badge-v25-emerald'>⚙️サブ指数連動</span>")
        reasons.append("⚙️血統連1×バランス1穴特注(+10pt)")

    is_shiba_short = False
    if pd.notna(dd):
        if (track == '芝') and (dd <= -400):
            is_shiba_short = True
            add_dd = 24.0 if arm_val >= 120.0 else 12.0
            score += add_dd
            badges.append("<span class='badge-v24-cyan'>📏芝大幅短縮</span>")
            reasons.append(f"📏芝大幅短縮({int(dd)}m+{add_dd:.0f}pt)")
        elif (track == 'ダ') and (dd >= 400):
            score -= 15.0
            reasons.append(f"⚠️ダート大幅延長({int(dd):+}m)減点(-15pt)")

    if int(row['same_num_seq']) >= 2:
        f_fin = row['same_first_fin']
        f_pop = row['same_first_pop']
        j_bonus = 6.0 if jockey in TOP_SAME_NUM_JOCKEYS else 0.0
        if pd.notna(f_fin):
            if int(f_fin) in [1, 3] or (int(f_pop) <= 3 and int(f_fin) >= 4):
                pt_sn = 12.0 + j_bonus
                score += pt_sn
                badges.append("<span class='badge-v24-cross'>🔄同馬番2戦目</span>")
                reasons.append(f"🔄同馬番{int(row['same_num_seq'])}戦目(+{pt_sn:.0f}pt)")
        else:
            if int(f_pop) <= 3 or jockey in TOP_SAME_NUM_JOCKEYS:
                pt_sn = 10.0 + j_bonus
                score += pt_sn
                badges.append("<span class='badge-v24-cross'>🔄同馬番2戦目</span>")
                reasons.append(f"🔄同馬番{int(row['same_num_seq'])}戦目候補(+{pt_sn:.0f}pt)")

    is_pop10_bomb24 = (pop >= 10) and (((fup_val >= 4) and (s_rk <= 5)) or ((f_rk <= 5) and (arm_rk <= 5)))
    is_pop10_gold25 = (pop >= 10) and (
        ((arm_val >= 100.0) and has_prev_board) or (has_blinker and (fup_val >= 4)) or ((f_rk <= 5) and (fup_val >= 4))
    )
    if is_pop10_gold25:
        add_b25 = 8.0 if is_pop10_bomb24 else 18.0
        score += add_b25
        badges.append("<span class='badge-synergy badge-bomb'>💣大穴黄金クロス</span>")
        reasons.append(f"💣10番人気以下黄金クロス成立(+{add_b25:.0f}pt)")
    elif is_pop10_bomb24:
        score += 15.0
        badges.append("<span class='badge-synergy badge-bomb'>💣 10番人気以下爆弾</span>")

    if ('中内田' in trainer) and ('川田' in jockey) and (f_rk == 1):
        score += 20.0
        badges.append("<span class='badge-synergy badge-iron'>🔥中内田×川田×F1</span>")
        reasons.append("中内田×川田×F指数1位鉄板(+20pt)")
    if ('木村' in trainer) and ('ルメール' in jockey) and (fup_val >= 5):
        score += 18.0
        badges.append("<span class='badge-synergy badge-iron'>🔥木村×ルメール×Fup5+</span>")
        reasons.append("木村×ルメール×Fup5点以上(+18pt)")
    if ('杉山' in trainer) and ('西村淳' in jockey):
        score += 10.0
        badges.append("<span class='badge-accel-on'>⚡杉山×西村淳</span>")
    if (r_num == 11 or 'G' in cls_str or '重賞' in cls_str or 'ステークス' in cls_str) and (f_val >= 66.0) and is_ten:
        score += 14.0
        badges.append("<span class='badge-v24-cross'>🔥重賞F66+テン乗り</span>")
        reasons.append("重賞×F66以上×テン乗り魅力(+14pt)")

    if is_sss:
        badges.insert(0, "<span class='badge-synergy badge-iron'>🔥 SSS級神域</span>")
    if is_four_crown:
        badges.append("<span class='badge-synergy badge-iron'>👑 指数の四冠馬</span>")
    if (int(row['コース連順位']) <= 3) and (f_rk <= 3):
        badges.append("<span class='badge-accel-on'>⚡ コース×F連動</span>")
    if (int(row['血統連順位']) <= 3) and (s_rk <= 3):
        badges.append("<span class='badge-accel-on'>⚡ 血統×S先行連動</span>")

    is_fup1_trap = (fup_val in [1, 2]) and (pop <= 3) and (not is_sss) and (f_val < 65.0)
    if is_fup1_trap:
        badges.append("<span class='badge-cushion-danger'>⚠️ Fup1-2地雷罠</span>")

    band_str = get_cushion_band(venue, c_val)
    c_badge, c_pt = ("", 0.0)
    if track == '芝':
        c_badge, c_pt = evaluate_sire_cushion(row['種牡馬'], venue, dist, band_str)
        score += c_pt
        if c_badge:
            badges.append(c_badge)

    # 7. ★ V2.8 レース内F標準偏差・1-2位差シグナル（全期間アウトオブサンプル検証済み）
    r_fstat = race_f_stats_map.get(r_uid, {'f_std': 0.0, 'f_diff12': 0.0, 'n_entry': 0})
    r_f_std = float(r_fstat['f_std'])
    r_f_diff12 = float(r_fstat['f_diff12'])
    r_n_entry = int(r_fstat['n_entry'])
    is_f_dango = (r_n_entry >= 14) and (r_f_std < 11.5)
    is_mid_hole_ev = (f_rk == 1) and (pop in [2, 3]) and (r_f_std >= 16.5)

    if f_rk == 1:
        if r_f_diff12 >= 11.0:
            score += 8.0
            badges.append(f"<span class='badge-v24-gold'>🚀F大抜出(+{r_f_diff12:.0f}pt)</span>")
            reasons.append(f"🚀F1-2位差{r_f_diff12:.0f}pt大抜出(再現性◎+8pt)")
        elif r_f_diff12 >= 7.0:
            score += 5.0
            badges.append(f"<span class='badge-v24-cyan'>🚀F抜出(+{r_f_diff12:.0f}pt)</span>")
            reasons.append(f"🚀F1-2位差{r_f_diff12:.0f}pt抜出(再現性◎+5pt)")

        if is_mid_hole_ev:
            score += 8.0
            badges.append(f"<span class='badge-v25-emerald'>💎中穴妙味(SD{r_f_std:.1f}×F1)</span>")
            reasons.append(f"💎中穴妙味:F標準偏差{r_f_std:.1f}×2〜3人気F1位(+8pt)")

        if is_f_dango:
            badges.append(f"<span class='badge-danger-yellow'>⚠️F団子警戒(SD{r_f_std:.1f})</span>")
            reasons.append(f"⚠️F団子警戒({r_n_entry}頭×SD{r_f_std:.1f}:単勝/1頭軸過信禁物)")

    # 8. ★ V2.8 大枠構造ルール（時系列アウトオブサンプル検証済み：案A）
    # 特注5条件（各+12pt・重複上限+20pt）／地雷2条件（参考警告バッジのみ0pt）
    v28_pos_pt = 0.0
    v28_pos_tags = []
    if (track == '芝') and (arm_val >= 120.0) and (arm_rk <= 3):
        v28_pos_pt += 12.0
        v28_pos_tags.append("芝ARMS120+")
    if (venue == '京都') and (track == '芝') and (arm_rk == 1):
        v28_pos_pt += 12.0
        v28_pos_tags.append("京都芝ARMS1")
    if (track == '芝') and (dist <= 1200) and (s_rk == 1):
        v28_pos_pt += 12.0
        v28_pos_tags.append("芝短S1")
    if (track == 'ダ') and (1500 <= dist <= 1600) and (tua_rk == 1):
        v28_pos_pt += 12.0
        v28_pos_tags.append("ダマイルTUA1")
    if (venue == '中京') and (track == 'ダ') and (tua_rk == 1):
        v28_pos_pt += 12.0
        v28_pos_tags.append("中京ダTUA1")

    if v28_pos_pt > 0.0:
        v28_add = min(v28_pos_pt, 20.0)
        score += v28_add
        tag_joined = "・".join(v28_pos_tags)
        badges.append(f"<span class='badge-v24-gold'>🌟大枠特注:{tag_joined}</span>")
        reasons.append(f"🌟V2.8大枠特注({tag_joined}+{v28_add:.0f}pt)")

    if (track == 'ダ') and (dist >= 2100) and ((tua_rk == 1) or (arm_rk == 1)):
        badges.append("<span class='badge-danger-ref'>ℹ️ダ長距離TUA/ARMS過信注意</span>")
        reasons.append("ℹ️参考警告:ダ2100m+×TUA/ARMS1位(減点なし0pt)")
    if (track == '芝') and (dist <= 1200) and (f_rk == 1):
        badges.append("<span class='badge-danger-ref'>ℹ️芝短距離F1過信注意</span>")
        reasons.append("ℹ️参考警告:芝〜1200m×F1位(減点なし0pt)")

    # 9. ★ V2.9 芝／ダート別 特化種牡馬 × ARMS/TUA（人気不問・時系列再現済み：+12pt）
    is_v29_shiba_sire = (track == '芝') and (sire in SHIBA_TOP_SIRES_V29) and (arm_val >= 120.0) and (arm_rk <= 3)
    is_v29_dirt_sire = (track == 'ダ') and (sire in DIRT_TOP_SIRES_V29) and (
        ((arm_val >= 120.0) and (arm_rk <= 3)) or ((tua_val >= 190.0) and (tua_rk <= 3))
    )
    if is_v29_shiba_sire:
        score += 12.0
        badges.append(f"<span class='badge-v25-emerald'>🐎V2.9芝特化:{sire}×ARMS</span>")
        reasons.append(f"🐎V2.9芝特化種牡馬({sire}×ARMS120++12pt)")
    elif is_v29_dirt_sire:
        score += 12.0
        badges.append(f"<span class='badge-v25-emerald'>🐎V2.9ダ特化:{sire}×AT</span>")
        reasons.append(f"🐎V2.9ダート特化種牡馬({sire}×ARMS/TUA+12pt)")

    # 10. ★ V2.9 厳選ARMS/TUA特注パック判定（ダートは2100m+＆〜439kgカット、芝は馬体重足切りなし）
    is_fup1_dead_for_at = (fup_val == 1) and (f_val < 65.0) and (not is_sss)
    wt_ok_dirt = (weight == 0) or (weight >= 440.0)
    base_shiba_arm = (track == '芝') and (arm_val >= 120.0) and (arm_rk <= 3)
    base_dirt_tua = (track == 'ダ') and (tua_rk == 1) and (tua_val >= 190.0) and (dist < 2100) and wt_ok_dirt
    base_dirt_arm = (track == 'ダ') and (arm_val >= 120.0) and (arm_rk <= 3) and (dist < 2100) and wt_ok_dirt

    at_boost_pt = 0.0
    at_boost_reasons = []
    wt_440_519 = (440.0 <= weight <= 519.0)
    is_same_dist = pd.notna(dd) and (float(dd) == 0.0)
    ket_rk = int(row['血統連順位'])
    bal_rk = int(row['バランス順位'])
    cor_rk = int(row['コース連順位'])
    has_cnm_mark = ('C' in mark_combined) or ('N' in mark_combined) or ('M' in mark_combined)

    if base_shiba_arm:
        if is_same_dist:
            at_boost_pt += 20.0; at_boost_reasons.append("同距離0m+20")
        if sire in SHIBA_TOP_SIRES_V29:
            at_boost_pt += 15.0; at_boost_reasons.append(f"芝特化{sire}+15")
        if s_rk <= 3:
            at_boost_pt += 12.0; at_boost_reasons.append("S上位+12")
        if ket_rk <= 3:
            at_boost_pt += 10.0; at_boost_reasons.append("血統連上位+10")
        if bal_rk <= 3:
            at_boost_pt += 10.0; at_boost_reasons.append("バランス上位+10")
        if is_ten:
            at_boost_pt += 8.0; at_boost_reasons.append("テン乗り+8")
        if wt_440_519:
            at_boost_pt += 8.0; at_boost_reasons.append("馬体440-519kg+8")
        if not has_blinker:
            at_boost_pt += 5.0; at_boost_reasons.append("Bなし+5")

    if base_dirt_tua:
        if fup_val >= 5:
            at_boost_pt += 20.0; at_boost_reasons.append(f"ダTUA×Fup{fup_val}+20")
        elif fup_val == 4:
            at_boost_pt += 10.0; at_boost_reasons.append("ダTUA×Fup4+10")
        if sire in DIRT_TOP_SIRES_V29:
            at_boost_pt += 15.0; at_boost_reasons.append(f"ダ特化{sire}+15")
        if ket_rk <= 3:
            at_boost_pt += 12.0; at_boost_reasons.append("血統連上位+12")
        if not has_blinker:
            at_boost_pt += 8.0; at_boost_reasons.append("Bなし+8")
        if wt_440_519:
            at_boost_pt += 8.0; at_boost_reasons.append("馬体440-519kg+8")

    if base_dirt_arm:
        sub2_cnt = int(cor_rk <= 3) + int(ket_rk <= 3) + int(bal_rk <= 3)
        if sire in DIRT_TOP_SIRES_V29:
            at_boost_pt += 15.0; at_boost_reasons.append(f"ダ特化{sire}+15")
        if has_cnm_mark:
            at_boost_pt += 15.0; at_boost_reasons.append("印C/N/M+15")
        if ket_rk <= 3:
            at_boost_pt += 12.0; at_boost_reasons.append("血統連上位+12")
        if sub2_cnt >= 2:
            at_boost_pt += 10.0; at_boost_reasons.append("サブ2冠以上+10")
        if is_same_dist:
            at_boost_pt += 10.0; at_boost_reasons.append("同距離0m+10")
        if wt_440_519:
            at_boost_pt += 8.0; at_boost_reasons.append("馬体440-519kg+8")

    is_at_base = (base_shiba_arm or base_dirt_tua or base_dirt_arm) and (not is_fup1_dead_for_at)
    is_at_gold = is_at_base and (at_boost_pt >= 18.0)
    if fup_val >= 5:
        at_fup_role = "👑堅実軸(Fup5+)"
    elif fup_val in [2, 3]:
        at_fup_role = "💣爆弾特注(Fup2-3)"
    else:
        at_fup_role = "⭐標準特注(Fup4)"

    if is_at_gold:
        badges.append(f"<span class='badge-v24-gold'>⭐厳選AT特注({at_boost_pt:.0f}pt)</span>")

    is_arms_exempt_cand = (arm_val >= 120.0) or is_asym_arm
    is_dirt_tua1_exempt_cand = (track == 'ダ') and (tua_rk == 1)
    danger_res = evaluate_danger_horse_v261(
        row,
        is_sss=is_sss,
        is_arms_exempt=is_arms_exempt_cand,
        is_dirt_tua1_exempt=is_dirt_tua1_exempt_cand,
    )
    score += danger_res['danger_score']
    if danger_res['danger_badges_html']:
        badges.append(danger_res['danger_badges_html'])
    if danger_res['danger_reasons_str']:
        reasons.append(f"【減点{int(danger_res['danger_score'])}pt】{danger_res['danger_reasons_str']}")

    badges_str = " ".join(badges)
    is_v25_special = any(
        k in badges_str
        for k in [
            '🏆継続Fup', '🔥テンFup', '💣ダ食', '👑F72', '⚡F-S', '🎯ダTUA', '🔄非対称ARMS1', 'SSS級',
            '💎C馬×ARMS3', '🔮特注印N/M', '🧬種牡馬×指数特注', '🏟️コース巧者', '⚙️サブ指数連動',
            '📏芝大幅短縮', '🔄同馬番2戦目', '💣大穴黄金クロス', '✅検証本物',
            '🚀F大抜出', '🚀F抜出', '💎中穴妙味', '🌟大枠特注', '🐎V2.9芝特化', '🐎V2.9ダ特化', '⭐厳選AT特注'
        ]
    )

    is_ev_axis_cand = is_v25_special or ((arm_val >= 120.0) and is_ten) or (fup_val == 7) or is_shiba_short
    is_himo_gold25 = (pop >= 4) and (is_v25_special or is_pop10_bomb24 or (is_sub_bb and pop >= 6) or is_shiba_short)
    is_trash_hole = (fup_val == 1) and (f_val < 30.0) and (not is_himo_gold25) and (f_rk >= 6)

    return pd.Series({
        'v25_score': round(score, 1),
        'v25_badges_html': badges_str,
        'v25_reasons_str': " / ".join(reasons) if reasons else "標準指数評価",
        'is_sss_level': is_sss,
        'is_four_crown': is_four_crown,
        'is_iron_partner': is_iron_partner,
        'is_fup1_trap': is_fup1_trap,
        'is_pop10_bomb': is_pop10_bomb24 or is_pop10_gold25,
        'cushion_badge_raw': c_badge,
        'is_cushion_danger': '危険' in c_badge,
        'is_v25_special': is_v25_special,
        'is_ev_axis_cand': is_ev_axis_cand,
        'is_himo_gold25': is_himo_gold25,
        'is_trash_hole': is_trash_hole,
        'danger_score': danger_res['danger_score'],
        'danger_level': danger_res['danger_level'],
        'danger_short': danger_res['danger_short'],
        'is_yellow_or_worse': danger_res['is_yellow_or_worse'],
        'is_danger_or_worse': danger_res['is_danger_or_worse'],
        'is_extreme_danger': danger_res['is_extreme_danger'],
        'is_arms_exempted': danger_res['is_arms_exempted'],
        'race_f_std': r_f_std,
        'race_f_diff12': r_f_diff12,
        'race_n_entry': r_n_entry,
        'is_f_dango': is_f_dango,
        'is_mid_hole_ev': is_mid_hole_ev,
        'is_v29_sire_at': is_v29_shiba_sire or is_v29_dirt_sire,
        'at_boost_pt': round(at_boost_pt, 1) if is_at_base else 0.0,
        'is_at_gold': is_at_gold,
        'at_fup_role': at_fup_role if is_at_gold else '',
        'at_boost_reasons': ' / '.join(dict.fromkeys(at_boost_reasons)) if is_at_gold else '',
    })


eval_df = df_work.apply(evaluate_horse_v261, axis=1)
df_work = pd.concat([df_work, eval_df], axis=1)

# ★ V3.1-Pure 連続値AI 予測勝率％・3着内率％・抜出/超抜出・ハイブリッド特注・確認バッジ2種を付与
if v30_bundle is not None:
    use_v31_cur = bool(v30_bundle.get('use_v31', False))
    X_cur, _, _ = build_v30_feature_matrix(df_work, train_medians=v30_bundle['medians'], use_v31=use_v31_cur)
    raw_pw = v30_bundle['gb_win'].predict_proba(X_cur)[:, 1]
    raw_pt3 = v30_bundle['gb_t3'].predict_proba(X_cur)[:, 1]
    df_work['ai_p_win_raw'] = raw_pw
    df_work['ai_p_t3_raw'] = raw_pt3
    df_work['ai_p_win'] = df_work.groupby('race_uid')['ai_p_win_raw'].transform(lambda x: x / x.sum() * 100.0)
    df_work['ai_p_t3'] = df_work.groupby('race_uid')['ai_p_t3_raw'].transform(lambda x: x / x.sum() * 300.0).clip(upper=99.0)
    df_work['ai_rank'] = df_work.groupby('race_uid')['ai_p_win'].rank(ascending=False, method='first').astype(int)

    gap_map = {}
    type_map = {}
    q50_pct = v30_bundle['q50_gap'] * 100.0
    q75_pct = v30_bundle['q75_gap'] * 100.0
    q90_pct = v30_bundle.get('q90_gap', v30_bundle['q75_gap'] * 1.5) * 100.0
    for r_uid_k, grp_k in df_work.groupby('race_uid'):
        vals_s = np.sort(grp_k['ai_p_win'].values)[::-1]
        g12 = float(vals_s[0] - vals_s[1]) if len(vals_s) >= 2 else 0.0
        gap_map[r_uid_k] = round(g12, 1)
        if g12 >= q90_pct:
            type_map[r_uid_k] = "👑 超抜出（最優先1頭軸）"
        elif g12 >= q75_pct:
            type_map[r_uid_k] = "🚀 明確抜出（1頭軸勝負）"
        elif g12 >= q50_pct:
            type_map[r_uid_k] = "⚖️ 標準（1頭軸＋相手3点）"
        else:
            type_map[r_uid_k] = "⚠️ 接戦（見送り / W軸・BOX推奨）"

    df_work['ai_gap12'] = df_work['race_uid'].map(gap_map).fillna(0.0)
    df_work['ai_race_type'] = df_work['race_uid'].map(type_map).fillna("⚖️ 標準")
    df_work['is_ai_super_nukedashi'] = df_work['ai_gap12'] >= q90_pct
    df_work['is_ai_nukedashi'] = df_work['ai_gap12'] >= q75_pct
    df_work['is_ai_close'] = df_work['ai_gap12'] < q50_pct
    df_work['is_v30_hyb'] = (df_work['ai_rank'] <= 4) & df_work['is_at_gold']
    df_work['ai_active'] = True
else:
    df_work['ai_p_win'] = 0.0
    df_work['ai_p_t3'] = 0.0
    df_work['ai_rank'] = 99
    df_work['ai_gap12'] = 0.0
    df_work['ai_race_type'] = "V2.9ルールベース"
    df_work['is_ai_super_nukedashi'] = False
    df_work['is_ai_nukedashi'] = False
    df_work['is_ai_close'] = False
    df_work['is_v30_hyb'] = False
    df_work['ai_active'] = False

# ★ ノートブック確認バッジ2種（スコア・AI勝率は一切変更せず後段の確認用として付与）
_cls_nfkc = df_work['クラス'].fillna('').astype(str).apply(lambda x: unicodedata.normalize('NFKC', x))
_is_shinba_c = _cls_nfkc.str.contains('新馬')
_is_shogai_c = _cls_nfkc.str.contains('障害') | (df_work['track'] == '障')
_is_central4 = df_work['競馬場名'].isin(['東京', '中山', '京都', '阪神'])
_nb_arms_base = (~_is_shinba_c) & (~_is_shogai_c) & np.where(_is_central4, df_work['ARM'] >= 120.0, df_work['ARM'] >= 140.0)
_pf_ok = df_work['前走着順数値'].isna() | (df_work['前走着順数値'] != 2.0)
_no_nige = ~df_work['前走脚質生'].fillna('').astype(str).str.contains('逃')
_nb_arms_filt = _nb_arms_base & (df_work['前場体重'] >= 460.0) & _pf_ok & _no_nige
_nb_arms_race_cnt = _nb_arms_filt.groupby(df_work['race_uid']).transform('sum')

df_work['is_confirm_arms_solid'] = (
    df_work['ai_active'] & (df_work['ai_rank'] <= 4) & _nb_arms_filt & (df_work['人気'] <= 3) & (_nb_arms_race_cnt <= 2)
)
df_work['is_confirm_f72_d8'] = (
    df_work['ai_active'] & (df_work['ai_rank'] == 1) & (df_work['F'] >= 72.0) & (df_work['track'] == 'ダ') & (df_work['枠番'] == 8)
)
df_work['confirm_badges_html'] = [
    " ".join(
        ([ "<span class='badge-confirm-arms'>🎯確認:ARMS堅軸</span>" ] if c1 else []) +
        ([ "<span class='badge-confirm-iron'>🔥確認:F72+ダ8枠</span>" ] if c2 else [])
    )
    for c1, c2 in zip(df_work['is_confirm_arms_solid'], df_work['is_confirm_f72_d8'])
]

# ==============================================================================
# ★ レース選択状態の初期化＆コンパクトボタン式セレクター（スマホ完全横並び）
# ==============================================================================
if st.session_state.get("sync_venue") not in cur_venues:
    st.session_state["sync_venue"] = cur_venues[0]

def get_race_options_for_venue(venue_name):
    v_sub = df_work[df_work['競馬場名'] == venue_name]
    races_meta = v_sub[['race_uid', 'R番号', 'track', 'dist']].drop_duplicates('race_uid').sort_values('R番号')
    opts = {}
    for _, r_row in races_meta.iterrows():
        r_horses = df_work[df_work['race_uid'] == r_row['race_uid']]
        opts[r_row['race_uid']] = f"{r_row['race_uid']} ({r_row['track']}{r_row['dist']}m) [{len(r_horses)}頭]"
    return opts

init_race_opts = get_race_options_for_venue(st.session_state["sync_venue"])
if st.session_state.get("sync_race_uid") not in init_race_opts:
    st.session_state["sync_race_uid"] = list(init_race_opts.keys())[0]


def render_button_race_selector(tab_key):
    cur_v = st.session_state["sync_venue"]
    cur_r = st.session_state["sync_race_uid"]
    opts = get_race_options_for_venue(cur_v)
    r_keys = list(opts.keys())
    cur_label = opts.get(cur_r, cur_r)

    st.markdown(
        f"<div class='selector-label'>🏟️ 開催場 / 🏁 現在: <span style='color:#f8fafc;'>{cur_label}</span></div>",
        unsafe_allow_html=True,
    )

    v_cols = st.columns(6)
    for i, v_name in enumerate(cur_venues[:6]):
        v_short = venue_short_dict.get(v_name, v_name[0])
        is_sel_v = (v_name == cur_v)
        if v_cols[i].button(
            v_short,
            key=f"btn_v_{tab_key}_{v_name}",
            type="primary" if is_sel_v else "secondary",
            use_container_width=True,
        ):
            st.session_state["sync_venue"] = v_name
            new_opts = get_race_options_for_venue(v_name)
            st.session_state["sync_race_uid"] = list(new_opts.keys())[0]
            st.rerun()

    for row_start in range(0, len(r_keys), 6):
        chunk = r_keys[row_start : row_start + 6]
        r_cols = st.columns(6)
        for j, r_uid in enumerate(chunk):
            is_sel_r = (r_uid == cur_r)
            if r_cols[j].button(
                r_uid,
                key=f"btn_r_{tab_key}_{r_uid}",
                type="primary" if is_sel_r else "secondary",
                use_container_width=True,
            ):
                st.session_state["sync_race_uid"] = r_uid
                st.rerun()

    return opts


# ==============================================================================
# メイン画面上部ステータスバッジ
# ==============================================================================
active_venue = st.session_state["sync_venue"]
band_str = get_cushion_band(active_venue, c_val)
bin_name = get_current_cushion_bin_name(c_val)

st.markdown(
    f"<div class='date-header-badge'>📅 データ: {active_source_label} | "
    f"🏟️ {active_venue} 芝クッション値: {c_val:.1f} ({bin_name}: {band_str}) | {(v30_bundle['model_version'] if v30_bundle is not None else 'V2.9互換')} 稼働中</div>",
    unsafe_allow_html=True,
)

# ==============================================================================
# V2.8 再構築ハイブリッド馬券パック生成エンジン
# - 激危険（4人気以下×-25pt以下 / Fup1×F65未満）は自動除外
# - 1〜3番人気は危険(-20pt以下)でも軸からは外しつつ3列目（連下）まで残す
# ==============================================================================
def analyze_race_and_tickets_v261(race_df):
    r_sorted = race_df.sort_values(['v25_score', 'F', 'ARM'], ascending=[False, False, False]).copy()

    # 修正③：激危険（本当に走らない層）を自動除外
    auto_excluded_df = r_sorted[r_sorted['is_extreme_danger']].copy()
    r_eligible = r_sorted[~r_sorted['is_extreme_danger']].copy()
    if r_eligible.empty:
        r_eligible = r_sorted.copy()

    # 軸候補（◎・◯）：危険(-20pt以下)を原則除外
    r_axis_safe = r_eligible[~r_eligible['is_danger_or_worse']].copy()
    if r_axis_safe.empty:
        r_axis_safe = r_eligible.copy()

    is_bonus_race = bool(((race_df['F順位'] <= 3) & (race_df['ARM順位'] <= 3) & (race_df['TUA順位'] <= 3)).sum() >= 3)
    f65_horses = r_axis_safe[r_axis_safe['F'] >= 65.0]
    is_mode_a = not f65_horses.empty

    top_score = float(r_axis_safe.iloc[0]['v25_score']) if not r_axis_safe.empty else 0.0
    if is_bonus_race or top_score >= S_GRADE_THRESHOLD:
        grade_label = "S級"
        grade_desc = "鉄板・超高期待値レース（迷わず勝負）"
    elif is_mode_a or top_score >= 95.0:
        grade_label = "A級"
        grade_desc = "主役明確・高信頼レース（本線厚め推奨）"
    elif top_score >= 70.0:
        grade_label = "B級"
        grade_desc = "期待値クロス混戦レース（F1〜3位補完で中穴〜万馬券狙い）"
    else:
        grade_label = "C級"
        grade_desc = "大混戦・見送りまたはワイド・単勝ピンポイント狙い"

    # ◎ 本命選定（黄信号以下を優先回避）
    r_honmei_pool = r_axis_safe[~r_axis_safe['is_yellow_or_worse']]
    if r_honmei_pool.empty:
        r_honmei_pool = r_axis_safe

    if is_mode_a:
        valid_f65 = r_honmei_pool[(r_honmei_pool['F'] >= 65.0) & (~r_honmei_pool['is_fup1_trap'])]
        if valid_f65.empty:
            valid_f65 = f65_horses[~f65_horses['is_fup1_trap']]
        pick_win = valid_f65.sort_values(['F順位', 'v25_score'], ascending=[True, False]).iloc[0] if not valid_f65.empty else f65_horses.iloc[0]
        mode_name = "モードA（F指数≧65 絶対主役モード）"
    else:
        ev_cands = r_honmei_pool[(~r_honmei_pool['is_fup1_trap']) & r_honmei_pool['is_ev_axis_cand']]
        if not ev_cands.empty:
            pick_win = ev_cands.iloc[0]
        else:
            valid_ev = r_honmei_pool[~r_honmei_pool['is_fup1_trap']]
            pick_win = valid_ev.iloc[0] if not valid_ev.empty else r_honmei_pool.iloc[0]
        mode_name = "モードB（期待値特注軸 × F指数1〜3位相手補完モード）"

    win_u = int(pick_win['馬番'])

    # ◯ 対抗選定
    rem_df = r_axis_safe[r_axis_safe['馬番'] != win_u]
    if rem_df.empty:
        rem_df = r_eligible[r_eligible['馬番'] != win_u]
    if is_mode_a:
        axis_pool = rem_df[(~rem_df['is_fup1_trap']) & (~rem_df['is_yellow_or_worse'])]
        pick_axis = axis_pool.iloc[0] if not axis_pool.empty else (rem_df.iloc[0] if not rem_df.empty else pick_win)
    else:
        f_top3 = rem_df[rem_df['F順位'] <= 3].sort_values(['F順位', 'v25_score'], ascending=[True, False])
        pick_axis = f_top3.iloc[0] if not f_top3.empty else (rem_df.iloc[0] if not rem_df.empty else pick_win)
    axis_u = int(pick_axis['馬番'])

    # 🔥 特注紐穴選定
    himo_pool = r_axis_safe[
        (r_axis_safe['馬番'] != win_u)
        & (r_axis_safe['馬番'] != axis_u)
        & r_axis_safe['is_himo_gold25']
    ]
    if himo_pool.empty:
        himo_pool = r_axis_safe[
            (r_axis_safe['馬番'] != win_u)
            & (r_axis_safe['馬番'] != axis_u)
            & (~r_axis_safe['is_trash_hole'])
            & (r_axis_safe['人気'] >= 6)
        ]
    pick_himo = himo_pool.iloc[0] if not himo_pool.empty else (rem_df.iloc[1] if len(rem_df) >= 2 else None)

    # ⚠️ 危険な人気馬表示（1〜3人気で黄信号以上、またはFup地雷・クッション危険）
    danger_pool = r_sorted[
        ((r_sorted['人気'] <= 3) & r_sorted['is_yellow_or_worse'])
        | r_sorted['is_fup1_trap']
        | r_sorted['is_cushion_danger']
    ].sort_values(['danger_score', '人気'])
    pick_danger = danger_pool.iloc[0] if not danger_pool.empty else None

    # 1列目・2列目（2列目は健全な馬を優先しつつ、枠が余ればr_axis_safeから補完）
    rec_c1 = [win_u]
    rec_c2 = [win_u, axis_u] if axis_u != win_u else [win_u]

    c2_base = r_axis_safe[~r_axis_safe['is_yellow_or_worse']]
    if len(c2_base) < 4:
        c2_base = r_axis_safe

    if is_mode_a:
        c2_cands = c2_base[
            (c2_base['F順位'] <= 3) | (c2_base['ARM順位'] <= 2) | (c2_base['TUA順位'] <= 2) | c2_base['is_v25_special']
        ]['馬番'].tolist()
        for u in c2_cands:
            iu = int(u)
            if iu not in rec_c2:
                rec_c2.append(iu)
            if len(rec_c2) >= 4:
                break
        if len(rec_c2) < 4:
            for u in r_axis_safe['馬番'].tolist():
                iu = int(u)
                if iu not in rec_c2:
                    rec_c2.append(iu)
                if len(rec_c2) >= 4:
                    break
    else:
        f123_list = c2_base[c2_base['F順位'] <= 3].sort_values('F順位')['馬番'].tolist()
        for u in f123_list:
            iu = int(u)
            if iu not in rec_c2:
                rec_c2.append(iu)
        for u in c2_base['馬番'].tolist():
            iu = int(u)
            if len(rec_c2) >= 4:
                break
            if iu not in rec_c2:
                rec_c2.append(iu)

    # 修正②・⑪：3列目（連下）は、激危険を除いた馬の中で「危険判定の1〜3番人気」および「ARMS穴免除馬」も許可
    r_c3_pool = r_eligible[
        (~r_eligible['is_trash_hole'])
        & ((~r_eligible['is_danger_or_worse']) | (r_eligible['人気'] <= 3) | r_eligible['is_arms_exempted'])
    ]
    rec_c3 = list(rec_c2)
    if pick_himo is not None and int(pick_himo['馬番']) not in rec_c3:
        rec_c3.append(int(pick_himo['馬番']))
    for u in r_c3_pool['馬番'].tolist():
        iu = int(u)
        if iu not in rec_c3:
            rec_c3.append(iu)
        if len(rec_c3) >= 7:
            break

    bet_marks = {win_u: "<span class='badge-mark-honmei'>◎ 本命</span>"}
    if axis_u != win_u:
        bet_marks[axis_u] = "<span class='badge-mark-taikou'>◯ 対抗</span>"
    for u in rec_c2:
        if u not in bet_marks:
            bet_marks[u] = "<span class='badge-mark-tanana'>▲ 単穴</span>"
    if pick_himo is not None and int(pick_himo['馬番']) not in bet_marks:
        bet_marks[int(pick_himo['馬番'])] = "<span class='badge-mark-ana'>🔥 穴特注</span>"
    for u in rec_c3:
        if u not in bet_marks:
            bet_marks[u] = "<span class='badge-mark-himo'>△ 連下</span>"

    # V2.8 レース単位F標準偏差・1-2位差サマリー
    r_uid_cur = str(race_df['race_uid'].iloc[0]) if not race_df.empty else ''
    r_fstat = race_f_stats_map.get(r_uid_cur, {'f_std': 0.0, 'f_diff12': 0.0, 'n_entry': len(race_df)})
    r_f_std = float(r_fstat['f_std'])
    r_f_diff12 = float(r_fstat['f_diff12'])
    r_n_entry = int(r_fstat['n_entry'])
    is_f_dango = (r_n_entry >= 14) and (r_f_std < 11.5)
    has_mid_hole_ev = bool(race_df['is_mid_hole_ev'].any()) if 'is_mid_hole_ev' in race_df.columns else False

    v27_tags = []
    if r_f_diff12 >= 11.0:
        v27_tags.append(f"🚀 F大抜出(+{r_f_diff12:.0f}pt)")
    elif r_f_diff12 >= 7.0:
        v27_tags.append(f"🚀 F抜出(+{r_f_diff12:.0f}pt)")
    if has_mid_hole_ev:
        v27_tags.append(f"💎 中穴妙味(SD{r_f_std:.1f}×F1)")
    if is_f_dango:
        v27_tags.append(f"⚠️ F団子警戒({r_n_entry}頭×SD{r_f_std:.1f})")
    v27_banner_str = " | ".join(v27_tags)

    # ★ V2.9 厳選ARMS/TUA特注パック（S1: 特注1頭軸流し / S2: F1・S1×特注クロス3連複）
    v29_at_pack = None
    if 'is_at_gold' in race_df.columns:
        gold_df = race_df[race_df['is_at_gold']].sort_values(['at_boost_pt', 'ARM', 'TUA'], ascending=[False, False, False])
        if not gold_df.empty:
            ok_pool = race_df[~((race_df['Fup2'].round() == 1) & (race_df['F'] < 65.0) & (~race_df['is_sss_level']))]
            if len(ok_pool) < 5:
                ok_pool = race_df.copy()

            f_top3 = [int(x) for x in ok_pool.sort_values(['F順位', 'F'], ascending=[True, False])['馬番'].tolist()[:3]]
            s_top3 = [int(x) for x in ok_pool.sort_values(['S順位', 'S'], ascending=[True, False])['馬番'].tolist()[:3]]
            ket_top2 = [int(x) for x in ok_pool.sort_values(['血統連順位', '血統連'], ascending=[True, False])['馬番'].tolist()[:2]]
            bal_top2 = [int(x) for x in ok_pool.sort_values(['バランス順位', 'バランス'], ascending=[True, False])['馬番'].tolist()[:2]]

            gold_list = [int(x) for x in gold_df['馬番'].tolist()[:2]]
            top_gold = gold_df.iloc[0]
            top_g_u = int(top_gold['馬番'])

            fs_partners = []
            for u in ([f_top3[0]] if f_top3 else []) + ([s_top3[0]] if s_top3 else []) + f_top3[1:3] + s_top3[1:2]:
                if u not in fs_partners:
                    fs_partners.append(u)

            s1_um_opp = [u for u in fs_partners if u != top_g_u][:4]
            c3_common = []
            for u in gold_list + f_top3 + s_top3 + ket_top2 + bal_top2:
                if u not in c3_common:
                    c3_common.append(u)
                if len(c3_common) >= 7:
                    break

            fs_axis2 = []
            for u in ([f_top3[0]] if f_top3 else []) + ([s_top3[0]] if s_top3 else []):
                if u not in fs_axis2:
                    fs_axis2.append(u)

            s2_sp_combos = {
                tuple(sorted((a, b, c)))
                for a in fs_axis2 for b in gold_list for c in c3_common
                if len({a, b, c}) == 3
            }

            v29_at_pack = {
                'gold_df': gold_df,
                'top_gold': top_gold,
                'gold_list': gold_list,
                's1_um_opp': s1_um_opp,
                's2_c1': fs_axis2,
                's2_c2': gold_list,
                's2_c3': c3_common,
                's2_pts': len(s2_sp_combos),
            }

    # ★ V3.0 連続値AI ハイブリッド馬券パック（単勝・馬連70%重視＋接戦度自動切替）
    v30_pack = None
    if ('ai_active' in race_df.columns) and bool(race_df['ai_active'].iloc[0]):
        ai_sorted = race_df.sort_values(['ai_p_win', 'ai_p_t3', 'v25_score'], ascending=[False, False, False]).copy()
        ai_top1 = ai_sorted.iloc[0]
        ai_top2 = ai_sorted.iloc[1] if len(ai_sorted) >= 2 else ai_top1
        ai_u_list = [int(x) for x in ai_sorted['馬番'].tolist()]
        ai_gap12 = float(ai_top1['ai_gap12'])
        ai_rtype = str(ai_top1['ai_race_type'])
        is_nuke = bool(ai_top1['is_ai_nukedashi'])
        is_close = bool(ai_top1['is_ai_close'])

        ai_um_opp = ai_u_list[1:4]
        ai_box4 = ai_u_list[:4]
        ai_sp_c2 = ai_u_list[1:4]
        ai_sp_c3 = ai_u_list[1:7]
        ai_sp_cnt = len({
            tuple(sorted((ai_u_list[0], b, c)))
            for b in ai_sp_c2 for c in ai_sp_c3
            if len({ai_u_list[0], b, c}) == 3
        })

        # AI上位4頭以内 × V2.9厳選AT特注
        hyb_df = ai_sorted.head(4)
        hyb_df = hyb_df[hyb_df['is_at_gold']].sort_values(['at_boost_pt', 'ai_p_win'], ascending=[False, False])
        hyb_top = hyb_df.iloc[0] if not hyb_df.empty else None
        hyb_opp = [u for u in ai_u_list[:4] if u != int(hyb_top['馬番'])][:3] if hyb_top is not None else []

        v30_pack = {
            'ai_sorted': ai_sorted,
            'ai_top1': ai_top1,
            'ai_top2': ai_top2,
            'ai_gap12': ai_gap12,
            'ai_race_type': ai_rtype,
            'is_nuke': is_nuke,
            'is_close': is_close,
            'ai_um_opp': ai_um_opp,
            'ai_box4': ai_box4,
            'ai_sp_c1': [ai_u_list[0]],
            'ai_sp_c2': ai_sp_c2,
            'ai_sp_c3': ai_sp_c3,
            'ai_sp_cnt': ai_sp_cnt,
            'hyb_top': hyb_top,
            'hyb_opp': hyb_opp,
        }

    return {
        'r_sorted': r_sorted,
        'v30_pack': v30_pack,
        'v29_at_pack': v29_at_pack,
        'auto_excluded_df': auto_excluded_df,
        'race_f_std': r_f_std,
        'race_f_diff12': r_f_diff12,
        'race_n_entry': r_n_entry,
        'is_f_dango': is_f_dango,
        'has_mid_hole_ev': has_mid_hole_ev,
        'v27_banner_str': v27_banner_str,
        'is_bonus_race': is_bonus_race,
        'is_mode_a': is_mode_a,
        'mode_name': mode_name,
        'grade_label': grade_label,
        'grade_desc': grade_desc,
        'pick_win': pick_win,
        'pick_axis': pick_axis,
        'pick_himo': pick_himo,
        'pick_danger': pick_danger,
        'rec_c1': rec_c1,
        'rec_c2': rec_c2,
        'rec_c3': rec_c3,
        'bet_marks': bet_marks,
    }


def fmt_badge(val, rank):
    v = f"{float(val):.0f}"
    r = int(rank)
    if r == 1:
        return f"<span class='val-rank1-gold'>{v}</span>(1位)"
    elif r <= 3:
        return f"<span class='val-top-rank'>{v}</span>({r}位)"
    elif r <= 5:
        return f"<span class='val-sub-rank'>{v}</span>({r}位)"
    return f"<span class='val-normal'>{v}</span>({r}位)"


def style_badge_html(style_str):
    if style_str == '逃げ':
        return "<span class='badge-style-nige'>逃げ</span>"
    elif style_str == '先行':
        return "<span class='badge-style-senko'>先行</span>"
    elif style_str == '差し':
        return "<span class='badge-style-sashi'>差し</span>"
    return f"<span class='badge-style-other'>{style_str}</span>"


# ==============================================================================
# ★ メインタブ構成（📊 レース別 / 🎫 馬券パック / 🔍 V2.5特注一覧）
# ==============================================================================
tab_pick5, tab_race, tab_ticket, tab_special = st.tabs(["🏆 本日の厳選5R", "📊 レース別", "🎫 馬券パック", "🔍 V3.1/V2.9特注一覧"])

# ------------------------------------------------------------------------------
# TAB 0: 🏆 本日の厳選5R（本線: V3.1 AI抜出上位3R ＋ 特注: AI4内×厳選AT裏付け上位2R）
# ------------------------------------------------------------------------------
with tab_pick5:
    st.markdown("### 🏆 本日の厳選5R（V3.1-Pure ポートフォリオ）")
    p5_budget = st.number_input(
        "💴 本日の合計予算（円）",
        min_value=1000,
        max_value=1000000,
        value=10000,
        step=1000,
        key="pick5_budget_input",
    )
    p5_sp_mode_lbl = st.radio(
        "⭐ 特注2R枠の買い方",
        ["単勝1点重視（検証単回143.9%・複回100.3%）", "単勝＋馬連3点（バランス型）"],
        index=0,
        key="pick5_sp_mode",
    )
    p5_sp_mode = "win1" if "単勝1点" in p5_sp_mode_lbl else "win_um"
    p5_list, p5_meta = build_pick5_plan(df_work, total_budget=int(p5_budget), special_mode=p5_sp_mode)

    if not p5_meta['ai_on']:
        st.warning("⚠️ 現在 AI 未稼働のため、V2.9 ルールベース（S級優先3R＋厳選AT特注2R）で抽出しています。")

    if not p5_list:
        st.info("抽出対象のレースがありません。")
    else:
        ver_disp = v30_bundle['model_version'] if v30_bundle is not None else 'V2.9互換'
        st.markdown(
            f"<div class='pick5-summary-box'>"
            f"<div><strong>🤖 エンジン</strong>: {ver_disp} ｜ 本日の全{p5_meta['n_total']}R "
            f"（👑超抜出: <strong>{p5_meta['n_super']}R</strong> / 🚀明確抜出: <strong>{p5_meta['n_nuke']}R</strong> / ⚠️接戦: {p5_meta['n_close']}R）</div>"
            f"<div><strong>💴 合計投資</strong>: <span style='color:#fde047; font-size:15.5px; font-weight:900;'>{p5_meta['grand_sum']:,}円</span> "
            f"（本線3R: {p5_meta['main_sum']:,}円 / 特注2R: {p5_meta['sp_sum']:,}円）</div>"
            f"<div style='font-size:12px; color:#94a3b8; margin-top:4px;'>※各レースは『1-2位勝率差(gap12)上位3R』＋残りから『AI4内×厳選AT裏付けpt上位2R』を機械抽出。接戦・F団子表示がある日は無理せず見送りもご検討ください。</div>"
            f"</div>",
            unsafe_allow_html=True,
        )

        for pk in p5_list:
            rw = pk['row']
            ax = pk['axis_h']
            ax_u = int(ax['馬番'])
            g_df = rw['g']
            opp_names = []
            for ou in pk['opps']:
                om = g_df[g_df['馬番'] == ou]
                oname = om.iloc[0]['馬名'] if not om.empty else ''
                opop = int(om.iloc[0]['人気']) if not om.empty else 99
                opp_names.append(f"{ou}番{oname}({opop}人)")
            opp_disp = ", ".join(opp_names) if opp_names else "相手なし"
            opp_nums = ", ".join(str(x) for x in pk['opps'])

            is_main = pk['slot_kind'] == 'main'
            card_c = "pick5-card-main" if is_main else "pick5-card-special"
            slot_c = "pick5-slot-main" if is_main else "pick5-slot-special"

            # 確認バッジ＆シグナル
            badge_parts = []
            if is_main:
                if rw['is_super']:
                    badge_parts.append("<span class='score-pill-ai-super'>👑超抜出</span>")
                elif rw['is_nuke']:
                    badge_parts.append("<span class='score-pill-ai-top'>🚀明確抜出</span>")
                elif rw['is_close']:
                    badge_parts.append("<span class='badge-danger-yellow'>⚠️接戦注意</span>")
                else:
                    badge_parts.append("<span class='score-pill-ai'>⚖️標準</span>")
            else:
                if ax.get('at_fup_role', ''):
                    badge_parts.append(f"<span class='badge-v24-gold'>{ax['at_fup_role']}</span>")
                badge_parts.append(f"<span class='score-pill'>裏付け {ax['at_boost_pt']:.0f}pt</span>")

            if rw['is_dango']:
                badge_parts.append("<span class='badge-danger-yellow'>⚠️F団子警戒</span>")
            if ax.get('confirm_badges_html', ''):
                badge_parts.append(ax['confirm_badges_html'])
            # 相手の確認バッジがあれば小さく補足
            opp_cfms = []
            for ou in pk['opps']:
                om = g_df[g_df['馬番'] == ou]
                if not om.empty and om.iloc[0].get('confirm_badges_html', ''):
                    opp_cfms.append(f"相手{ou}番:{om.iloc[0]['confirm_badges_html']}")

            ai_stat = (
                f"AI <strong>{int(ax['ai_rank'])}位</strong> (勝率 <strong>{ax['ai_p_win']:.1f}%</strong> / 3着内 {ax['ai_p_t3']:.1f}% / 1-2位差 +{rw['gap12']:.1f}%)"
                if p5_meta['ai_on'] else f"V2.9総合 <strong>{ax['v25_score']:.1f}pt</strong> ({rw['grade']})"
            )
            if pk['um_unit'] > 0:
                ticket_html = (
                    f"🥇 <strong>単勝</strong>: <span class='recom-val-num'>{ax_u}番</span>（<strong>{pk['win_amt']:,}円</strong>）<br>"
                    f"🎯 <strong>馬連流し({len(pk['opps'])}点)</strong>: <span class='recom-val-num'>{ax_u} − [{opp_nums}]</span>（各<strong>{pk['um_unit']:,}円</strong>＝{pk['um_tot']:,}円）"
                )
            else:
                ticket_html = (
                    f"🥇 <strong>単勝1点</strong>: <span class='recom-val-num'>{ax_u}番</span>（<strong>{pk['win_amt']:,}円</strong>）<br>"
                    f"<span style='font-size:12.3px; color:#cbd5e1;'>（参考：AI上位相手 [{opp_nums}] → 連勝式・ワイド検討用）</span>"
                )

            rsn_line = ax.get('at_boost_reasons', '') if not is_main else ax.get('v25_reasons_str', '')
            st.markdown(
                f"<div class='{card_c}'>"
                f"<div class='horse-card-header' style='margin-bottom:6px;'>"
                f"<span class='{slot_c}'>#{pk['slot_no']} {pk['slot_label']}</span>"
                f"<span class='race-badge-title'>{rw['race_uid']} ({rw['cond']} / {rw['n_h']}頭)</span>"
                f"<span style='color:#fde047; font-weight:900; font-size:13.5px;'>予算 {pk['budget']:,}円</span>"
                f"</div>"
                f"<div style='font-size:17px; font-weight:900; color:#ffffff; margin-bottom:5px;'>"
                f"{'◎' if is_main else '⭐'} {ax_u}番 {ax['馬名']} "
                f"<span style='font-size:13px; color:#94a3b8; font-weight:normal;'>({int(ax['人気'])}人気 / {ax['騎手']} / {int(ax['枠番'])}枠)</span>"
                f"</div>"
                f"<div style='display:flex; flex-wrap:wrap; gap:5px; margin-bottom:6px;'>{' '.join(badge_parts)}</div>"
                f"<div style='font-size:13px; color:#c7d2fe;'>📊 {ai_stat}</div>"
                f"<div style='font-size:12.5px; color:#cbd5e1; margin-top:2px;'>指数: F:{ax['F']:.0f}({int(ax['F順位'])}位) / Fup:{int(ax['Fup2'])}点 / ARMS:{ax['ARM']:.0f}({int(ax['ARM順位'])}位) / TUA:{ax['TUA']:.0f}({int(ax['TUA順位'])}位) / S:{int(ax['S順位'])}位</div>"
                f"<div class='pick5-ticket-box'>{ticket_html}</div>"
                f"<div style='font-size:12px; color:#94a3b8; margin-top:6px;'>相手: {opp_disp}</div>"
                + (f"<div style='display:flex; flex-wrap:wrap; gap:5px; margin-top:4px; font-size:11.5px; color:#93c5fd;'>{' '.join(opp_cfms)}</div>" if opp_cfms else "")
                + (f"<div style='font-size:11.8px; color:#93c5fd; margin-top:3px;'>根拠: {rsn_line}</div>" if rsn_line else "")
                + f"</div>",
                unsafe_allow_html=True,
            )

            if st.button(f"🔍 {rw['race_uid']} を『レース別 / 馬券パック』にセット", key=f"jump_p5_{pk['slot_no']}_{rw['race_uid']}", use_container_width=True):
                st.session_state["sync_venue"] = rw['venue']
                st.session_state["sync_race_uid"] = rw['race_uid']
                st.toast(f"✅ {rw['race_uid']} をセットしました。上の「📊 レース別」または「🎫 馬券パック」タブを開いてください。")


# ------------------------------------------------------------------------------
# TAB 1: 📊 レース別
# ------------------------------------------------------------------------------
with tab_race:
    opts1 = render_button_race_selector("tab1")

    cur_race_uid = st.session_state["sync_race_uid"]
    race_df = df_work[df_work['race_uid'] == cur_race_uid].copy()
    res = analyze_race_and_tickets_v261(race_df)

    banner_cls = "race-type-bonus" if res['is_bonus_race'] else ("race-type-solid" if res['is_mode_a'] else "race-type-wave")
    wave_title = "👑 ボーナスレース（上位3指標独占）" if res['is_bonus_race'] else res['mode_name']
    v27_sub_html = (
        f"<div style='width:100%; font-size:12.5px; opacity:0.95; border-top:1px solid rgba(255,255,255,0.22); padding-top:5px; margin-top:2px;'>"
        f"📊 F標準偏差: {res['race_f_std']:.1f} / F1-2位差: {res['race_f_diff12']:.0f}pt"
        + (f" ｜ <strong>{res['v27_banner_str']}</strong>" if res['v27_banner_str'] else "")
        + "</div>"
    )
    st.markdown(
        f"<div class='race-type-banner {banner_cls}'>"
        f"<div>🎯 {wave_title}</div>"
        f"<div>レース評価: 【{res['grade_label']}】</div>"
        f"{v27_sub_html}"
        f"</div>",
        unsafe_allow_html=True,
    )
    if res['is_f_dango']:
        st.warning(
            f"⚠️ **F団子警戒レース**（{res['race_n_entry']}頭立て × F母標準偏差 {res['race_f_std']:.1f} < 11.5）："
            f"F1位の勝率・回収率が低下しやすい条件のため、単勝や1頭軸の過信を避けボックス・ワイド併用を推奨します。"
        )

    pw = res['pick_win']
    pa = res['pick_axis']
    ph = res['pick_himo']
    pdg = res['pick_danger']

    himo_text = f"{int(ph['馬番'])}番 {ph['馬名']} (総合:{ph['v25_score']:.1f}pt / TUA:{ph['TUA']:.0f} / {int(ph['人気'])}人気)" if ph is not None else "上位均衡"
    danger_text = (
        f"{int(pdg['馬番'])}番 {pdg['馬名']} ({int(pdg['人気'])}人気 / {pdg['danger_level']} / 減点:{int(pdg['danger_score'])}pt)"
        if pdg is not None else "該当なし"
    )

    v30p = res.get('v30_pack')
    if v30p is not None:
        a1 = v30p['ai_top1']
        a2 = v30p['ai_top2']
        ai_top4_str = " / ".join(
            f"<strong>{int(r['ai_rank'])}位:{int(r['馬番'])}番{r['馬名']}</strong>({r['ai_p_win']:.1f}%)"
            for _, r in v30p['ai_sorted'].head(4).iterrows()
        )
        hyb_line = ""
        if v30p['hyb_top'] is not None:
            ht = v30p['hyb_top']
            hyb_line = (
                f"<div class='recom-row'>🌟 <strong>V3.0最強ハイブリッド（AI4内×厳選AT特注）</strong>: "
                f"<span class='recom-val-num'>{int(ht['馬番'])}番 {ht['馬名']}</span> "
                f"（AI {int(ht['ai_rank'])}位:{ht['ai_p_win']:.1f}% / {ht['at_fup_role']} / 裏付け:{ht['at_boost_pt']:.0f}pt）</div>"
            )
        st.markdown(
            f"<div class='v30-panel'>"
            f"<div class='v30-title'>🤖 V3.1-Pure 連続値AI 予測サマリー（{v30p['ai_race_type']} ｜ 1-2位差: +{v30p['ai_gap12']:.1f}%）</div>"
            f"<div class='recom-row'>🥇 <strong>AI 1位</strong>: <span class='recom-val-num'>{int(a1['馬番'])}番 {a1['馬名']}</span>（予測勝率: <strong>{a1['ai_p_win']:.1f}%</strong> / 3着内率: {a1['ai_p_t3']:.1f}% / {int(a1['人気'])}人気） {a1.get('confirm_badges_html', '')}</div>"
            f"<div class='recom-row'>🥈 <strong>AI 2位</strong>: <span class='recom-val-num'>{int(a2['馬番'])}番 {a2['馬名']}</span>（予測勝率: <strong>{a2['ai_p_win']:.1f}%</strong> / 3着内率: {a2['ai_p_t3']:.1f}% / {int(a2['人気'])}人気）</div>"
            f"{hyb_line}"
            f"<div class='recom-row' style='font-size:13px; color:#c7d2fe;'>📊 AI上位4頭: {ai_top4_str}</div>"
            f"</div>",
            unsafe_allow_html=True,
        )

    st.markdown(
        f"<div class='recom-panel-go'>"
        f"<div class='recom-title-go'>📋 V2.9 ルールベース推奨馬ピックアップ（参考併用）</div>"
        f"<div class='recom-row'>🥇 <strong>◎ 本命（1着狙い）</strong>: <span class='recom-val-num'>{int(pw['馬番'])}番 {pw['馬名']}</span>（総合: {pw['v25_score']:.1f}pt / F:{pw['F']:.0f}[{int(pw['F順位'])}位] / Fup:{int(pw['Fup2'])}点 / 枠{int(pw['枠番'])}）</div>"
        f"<div class='recom-row'>🛡️ <strong>◯ 対抗（連対軸）</strong>: <span class='recom-val-num'>{int(pa['馬番'])}番 {pa['馬名']}</span>（総合: {pa['v25_score']:.1f}pt / F:{pa['F']:.0f} / ARMS:{pa['ARM']:.0f}）</div>"
        f"<div class='recom-row'>💣 <strong>🔥 特注紐穴</strong>: <span class='recom-val-num'>{himo_text}</span></div>"
        f"<div class='recom-row'>⚠️ <strong>軸注意・危険人気馬</strong>: {danger_text}</div>"
        f"</div>",
        unsafe_allow_html=True,
    )

    st.markdown("### 🐎 出走馬詳細カルテ（全11指数・V2.5特注・V2.9危険判定）")
    sort_choices = ['🤖 V3.1 AI予測勝率順', 'V2.9総合スコア順', '馬番順', 'F指数順', 'Fup点数順', 'ARMS指数順', 'TUA指数順', 'S指数順', 'コース連動順', '血統連動順']
    sort_opt = st.selectbox(
        "🔄 カルテ並び替え",
        sort_choices,
        index=0 if v30_bundle is not None else 1,
        key="karte_sort_opt",
    )

    disp_df = race_df.copy()

    if active_top3_filters:
        masks = [(disp_df[rk_col] <= 3) for _, rk_col in active_top3_filters]
        if flt_mode == "すべて満たす (AND)":
            combined_mask = np.logical_and.reduce(masks)
        else:
            combined_mask = np.logical_or.reduce(masks)
        disp_df = disp_df[combined_mask].copy()
        flt_names = " / ".join(lbl for lbl, _ in active_top3_filters)
        st.info(f"🔍 **主要指数1〜3位抽出中**（{flt_mode}）: {flt_names} → **該当 {len(disp_df)}頭 / 全{len(race_df)}頭**")

    if sort_opt == '🤖 V3.1 AI予測勝率順' and v30_bundle is not None:
        disp_df = disp_df.sort_values(['ai_p_win', 'ai_p_t3', 'v25_score'], ascending=[False, False, False])
    elif sort_opt in ('V2.9総合スコア順', '🤖 V3.1 AI予測勝率順'):
        disp_df = disp_df.sort_values(['v25_score', 'F', 'ARM'], ascending=[False, False, False])
    elif sort_opt == '馬番順':
        disp_df = disp_df.sort_values('馬番')
    elif sort_opt == 'F指数順':
        disp_df = disp_df.sort_values(['F順位', 'F'], ascending=[True, False])
    elif sort_opt == 'Fup点数順':
        disp_df = disp_df.sort_values(['Fup2', 'Fup2順位'], ascending=[False, True])
    elif sort_opt == 'ARMS指数順':
        disp_df = disp_df.sort_values(['ARM順位', 'ARM'], ascending=[True, False])
    elif sort_opt == 'TUA指数順':
        disp_df = disp_df.sort_values(['TUA順位', 'TUA'], ascending=[True, False])
    elif sort_opt == 'S指数順':
        disp_df = disp_df.sort_values(['S順位', 'S'], ascending=[True, False])
    elif sort_opt == 'コース連動順':
        disp_df = disp_df.sort_values(['コース連順位', 'コース連'], ascending=[True, False])
    elif sort_opt == '血統連動順':
        disp_df = disp_df.sort_values(['血統連順位', '血統連'], ascending=[True, False])

    if disp_df.empty:
        st.warning("選択した主要指数1〜3位条件に該当する馬がいません。左側サイドバーのチェック条件を緩めてください。")

    for _, h in disp_df.iterrows():
        u_no = int(h['馬番'])
        mark_icon = res['bet_marks'].get(u_no, '')
        if h['is_extreme_danger'] or h['is_danger_or_worse']:
            card_cls = "horse-card horse-card-danger"
        elif u_no in res['rec_c2']:
            card_cls = "horse-card horse-card-top"
        else:
            card_cls = "horse-card"

        top_badges = []
        if mark_icon:
            top_badges.append(mark_icon)
        top_badges.append(style_badge_html(h['脚質']))
        if h['C馬フラグ'] and h['C馬フラグ'] not in ['0', 'nan', 'None', '']:
            top_badges.append(f"<span class='badge-mark-c'>C:{h['C馬フラグ']}</span>")
        if h['GTV印'] and h['GTV印'] not in ['0', 'nan', 'None', '']:
            top_badges.append(f"<span class='badge-mark-gtv'>印:{h['GTV印']}</span>")
        if h.get('confirm_badges_html', ''):
            top_badges.append(h['confirm_badges_html'])
        if h.get('is_v30_hyb', False):
            top_badges.append("<span class='badge-v24-gold'>🌟V3.1 AI4内×AT特注</span>")
        if h['v25_badges_html']:
            top_badges.append(h['v25_badges_html'])

        badges_line = " ".join([b for b in top_badges if b])
        tennori_tag = "【テン乗り】" if h['is_tennori'] else "【継続】"
        weight_disp = f"{int(h['前場体重'])}kg" if h['前場体重'] > 0 else "-"
        dd_disp = f"{int(h['距離差']):+}m" if pd.notna(h['距離差']) else "初走"
        if h.get('is_arms_exempted', False):
            danger_pill_html = f"<span class='score-pill'>🛡️{h['danger_short']} ({int(h['danger_score'])}pt)</span>"
        elif h['danger_short']:
            danger_pill_html = f"<span class='score-pill-danger'>🚨{h['danger_short']} {int(h['danger_score'])}pt</span>"
        else:
            danger_pill_html = "" 

        ai_pill_html = (
            f"<span class='{'score-pill-ai-top' if int(h['ai_rank']) == 1 else 'score-pill-ai'}'>🤖AI {int(h['ai_rank'])}位: {h['ai_p_win']:.1f}%</span>"
            if h.get('ai_active', False) else ""
        )

        st.markdown(
            f"<div class='{card_cls}'>"
            f"<div class='horse-card-header'>"
            f"<span class='race-badge-title'>{u_no}番</span>"
            f"<span class='horse-card-title'>{h['馬名']}</span>"
            f"{ai_pill_html}"
            f"<span class='score-pill'>総合: {h['v25_score']:.1f}pt</span>"
            f"{danger_pill_html}"
            f"<span style='color:#94a3b8; font-size:13px;'>（{int(h['人気'])}人気 / {int(h['枠番'])}枠 / {h['騎手']}{tennori_tag} / {h['調教師']} / 前体重:{weight_disp} / 距離差:{dd_disp}）</span>"
            f"</div>"
            f"<div style='display:flex; flex-wrap:wrap; gap:5px; margin-bottom:8px;'>{badges_line}</div>"
            f"<ul class='horse-card-list'>"
            f"<li><strong>主要4指数</strong>: F指数: {fmt_badge(h['F'], h['F順位'])} | Fup2: <strong style='color:#fcd34d;'>{int(h['Fup2'])}点</strong>({int(h['Fup2順位'])}位) | ARMS: {fmt_badge(h['ARM'], h['ARM順位'])} | TUA: {fmt_badge(h['TUA'], h['TUA順位'])}</li>"
            f"<li><strong>先行・総合</strong>: S指数: {fmt_badge(h['S'], h['S順位'])} | バランス: {fmt_badge(h['バランス'], h['バランス順位'])} | コース連: {fmt_badge(h['コース連'], h['コース連順位'])} | 血統連: {fmt_badge(h['血統連'], h['血統連順位'])}</li>"
            f"<li><strong>調教・血統</strong>: 坂路調: {fmt_badge(h['坂路調'], h['坂路調順位'])} | 坂路血: {fmt_badge(h['坂路血'], h['坂路血順位'])} | 時計血: {fmt_badge(h['時計血'], h['時計血順位'])} | 父: {h['種牡馬'] or '-'}</li>"
            f"<li><strong>判定根拠</strong>: <span style='color:#93c5fd;'>{h['v25_reasons_str']}</span></li>"
            f"</ul>"
            f"</div>",
            unsafe_allow_html=True,
        )

# ------------------------------------------------------------------------------
# TAB 2: 🎫 馬券パック（コンパクトボタン式レース選択＆最適化自動除外付き）
# ------------------------------------------------------------------------------
with tab_ticket:
    opts2 = render_button_race_selector("tab2")

    cur_race_uid_t = st.session_state["sync_race_uid"]
    race_df_t = df_work[df_work['race_uid'] == cur_race_uid_t].copy()
    res_t = analyze_race_and_tickets_v261(race_df_t)

    pw_t = res_t['pick_win']
    pa_t = res_t['pick_axis']
    ph_t = res_t['pick_himo']
    c1_str = ", ".join(str(x) for x in res_t['rec_c1'])
    c2_str = ", ".join(str(x) for x in res_t['rec_c2'])
    c3_str = ", ".join(str(x) for x in res_t['rec_c3'])

    v27_t_line = f"\n\n📊 **F指数分布**: 母標準偏差 `{res_t['race_f_std']:.1f}` / 1-2位差 `{res_t['race_f_diff12']:.0f}pt`" + (
        f" — **{res_t['v27_banner_str']}**" if res_t['v27_banner_str'] else ""
    )
    st.info(
        f"🎯 **レース判定グレード: {res_t['grade_label']}** — {res_t['grade_desc']}\n\n"
        f"📌 **適用ロジック**: **{res_t['mode_name']}**{v27_t_line}"
    )
    if res_t['is_f_dango']:
        st.warning(
            f"⚠️ **F団子警戒**（{res_t['race_n_entry']}頭 × F標準偏差 {res_t['race_f_std']:.1f}）："
            f"F1位の信頼度が落ちやすいため、単勝・1着固定の過信に注意してください。"
        )

    if not res_t['auto_excluded_df'].empty:
        excl_list = " / ".join(
            f"{int(r['馬番'])}番 {r['馬名']} ({int(r['人気'])}人気 / 減点{int(r['danger_score'])}pt)"
            for _, r in res_t['auto_excluded_df'].iterrows()
        )
        st.warning(f"🚫 **激危険（4人気以下×-25pt以下 / Fup1点）自動除外**: {excl_list}")

    sanrenpuku_combos = set()
    for a in res_t['rec_c1']:
        for b in res_t['rec_c2']:
            for c in res_t['rec_c3']:
                if len({a, b, c}) == 3:
                    sanrenpuku_combos.add(tuple(sorted((a, b, c))))

    sanrentan_combos = []
    for a in res_t['rec_c1']:
        for b in res_t['rec_c2']:
            for c in res_t['rec_c3']:
                if len({a, b, c}) == 3:
                    sanrentan_combos.append((a, b, c))

    wide_targets = [x for x in res_t['rec_c2'] if x != int(pw_t['馬番'])]
    if ph_t is not None and int(ph_t['馬番']) not in wide_targets:
        wide_targets.append(int(ph_t['馬番']))
    wide_str = " / ".join(f"{int(pw_t['馬番'])}-{w}" for w in wide_targets[:3]) if wide_targets else f"{int(pw_t['馬番'])}-{int(pa_t['馬番'])}"

    # ★ V3.0 連続値AI ハイブリッド馬券パック（単勝・馬連70%重視＋接戦度自動切替）
    v30_t = res_t.get('v30_pack')
    if v30_t is not None:
        a1_t = v30_t['ai_top1']
        a2_t = v30_t['ai_top2']
        a1_u = int(a1_t['馬番'])
        a2_u = int(a2_t['馬番'])
        um_opp_str = ", ".join(str(x) for x in v30_t['ai_um_opp'])
        box4_str = ", ".join(str(x) for x in v30_t['ai_box4'])
        sp_c2_str = ", ".join(str(x) for x in v30_t['ai_sp_c2'])
        sp_c3_str = ", ".join(str(x) for x in v30_t['ai_sp_c3'])

        if v30_t['is_nuke']:
            strategy_html = (
                f"<div class='recom-block' style='border-color:#fbbf24;'>"
                f"<strong>{'👑 最優先推奨：超抜出' if a1_t.get('is_ai_super_nukedashi', False) else '🚀 推奨戦略：明確抜出'}レース（1-2位差 +{v30_t['ai_gap12']:.1f}%）→ 1頭軸で厚く勝負！</strong> {a1_t.get('confirm_badges_html', '')}<br>"
                f"🥇 <strong>単勝（予算40%）</strong>: <span class='recom-val-num'>{a1_u}番 {a1_t['馬名']}</span>（AI勝率 {a1_t['ai_p_win']:.1f}% / 3着内 {a1_t['ai_p_t3']:.1f}%）<br>"
                f"🎯 <strong>馬連流し3点（予算60%）</strong>: 軸 <span class='recom-val-num'>{a1_u}番</span> → 相手 <span class='recom-val-num'>[{um_opp_str}]</span>"
                f"</div>"
            )
        elif v30_t['is_close']:
            strategy_html = (
                f"<div class='recom-block' style='border-color:#f87171;'>"
                f"<strong>⚠️ 推奨戦略：接戦レース（1-2位差 +{v30_t['ai_gap12']:.1f}%）→ 見送り推奨（買うならW軸・BOX）</strong><br>"
                f"🛡️ <strong>W単勝（2頭カバー）</strong>: <span class='recom-val-num'>{a1_u}番 {a1_t['馬名']}</span>（{a1_t['ai_p_win']:.1f}%）＆ <span class='recom-val-num'>{a2_u}番 {a2_t['馬名']}</span>（{a2_t['ai_p_win']:.1f}%）<br>"
                f"🎯 <strong>馬連4頭BOX（6点）</strong>: <span class='recom-val-num'>[{box4_str}]</span>（※1頭固定は取りこぼし注意）"
                f"</div>"
            )
        else:
            strategy_html = (
                f"<div class='recom-block' style='border-color:#818cf8;'>"
                f"<strong>⚖️ 推奨戦略：標準レース（1-2位差 +{v30_t['ai_gap12']:.1f}%）→ 単勝・馬連シンプル構成</strong><br>"
                f"🥇 <strong>単勝（予算40%）</strong>: <span class='recom-val-num'>{a1_u}番 {a1_t['馬名']}</span>（AI勝率 {a1_t['ai_p_win']:.1f}%）<br>"
                f"🎯 <strong>馬連流し3点（予算60%）</strong>: 軸 <span class='recom-val-num'>{a1_u}番</span> → 相手 <span class='recom-val-num'>[{um_opp_str}]</span>"
                f"</div>"
            )

        hyb_block_html = ""
        if v30_t['hyb_top'] is not None:
            ht = v30_t['hyb_top']
            ht_u = int(ht['馬番'])
            h_opp_str = ", ".join(str(x) for x in v30_t['hyb_opp'])
            hyb_block_html = (
                f"<div class='recom-block' style='border-color:#f59e0b; background:rgba(245,158,11,0.10);'>"
                f"<strong>🌟 V3.1 最強ハイブリッド狙い（AI上位4頭 × 厳選AT特注・高回収）</strong> {ht.get('confirm_badges_html', '')}<br>"
                f"単勝: <span class='recom-val-num'>{ht_u}番 {ht['馬名']}</span>（AI {int(ht['ai_rank'])}位:{ht['ai_p_win']:.1f}% / {ht['at_fup_role']} / 裏{ht['at_boost_pt']:.0f}pt）<br>"
                f"馬連3点流し: <span class='recom-val-num'>{ht_u}番</span> → AI上位 <span class='recom-val-num'>[{h_opp_str}]</span>"
                f"</div>"
            )

        st.markdown(
            f"<div class='v30-panel'>"
            f"<div class='v30-title'>🤖 V3.1-Pure AIハイブリッド馬券パック（{opts2.get(cur_race_uid_t, cur_race_uid_t)}）</div>"
            f"{strategy_html}"
            f"{hyb_block_html}"
            f"<div class='recom-block' style='font-size:13px;'><strong>🔥 参考：V3.0 AI 3連複フォーメーション（計{v30_t['ai_sp_cnt']}点・的中率33〜39%型）</strong>:<br>"
            f"1列目: <span class='recom-val-num'>[{a1_u}]</span> − 2列目: <span class='recom-val-num'>[{sp_c2_str}]</span> − 3列目: <span class='recom-val-num'>[{sp_c3_str}]</span></div>"
            f"</div>",
            unsafe_allow_html=True,
        )

    with st.expander("📋 従来のV2.9 ルールベース馬券パック（参考表示）", expanded=(v30_t is None)):
      st.markdown(
        f"<div class='recom-panel-go'>"
        f"<div class='recom-title-go'>🎫 V2.9ハイブリッド馬券パック（{opts2.get(cur_race_uid_t, cur_race_uid_t)}）</div>"
        f"<div class='recom-block'><strong>🥇 単勝（本線）</strong>: <span class='recom-val-num'>{int(pw_t['馬番'])}番 {pw_t['馬名']}</span>（総合スコア: {pw_t['v25_score']:.1f}pt）</div>"
        f"<div class='recom-block'><strong>🎯 馬連・馬単（1〜4点）</strong>: 軸 <span class='recom-val-num'>{int(pw_t['馬番'])}番</span> → 相手 <span class='recom-val-num'>[{', '.join(str(x) for x in res_t['rec_c2'] if x != int(pw_t['馬番']))}]</span></div>"
        f"<div class='recom-block'><strong>🛡️ ワイド（堅実・穴抑え）</strong>: <span class='recom-val-num'>{wide_str}</span></div>"
        f"<div class='recom-block'><strong>🔥 3連複フォーメーション（計{len(sanrenpuku_combos)}点）</strong>:<br>"
        f"1列目: <span class='recom-val-num'>[{c1_str}]</span><br>"
        f"2列目: <span class='recom-val-num'>[{c2_str}]</span><br>"
        f"3列目: <span class='recom-val-num'>[{c3_str}]</span></div>"
        f"<div class='recom-block'><strong>👑 3連単フォーメーション（計{len(sanrentan_combos)}点）</strong>:<br>"
        f"1着: <span class='recom-val-num'>[{c1_str}]</span> → 2着: <span class='recom-val-num'>[{c2_str}]</span> → 3着: <span class='recom-val-num'>[{c3_str}]</span></div>"
        f"</div>",
        unsafe_allow_html=True,
    )

    # ★ V2.9 厳選ARMS/TUA特注パック（該当馬出現レースのみ自動表示）
    at_pack = res_t.get('v29_at_pack')
    if at_pack is not None:
        tg = at_pack['top_gold']
        s1_opp_str = ", ".join(str(x) for x in at_pack['s1_um_opp'])
        s2_c1_str = ", ".join(str(x) for x in at_pack['s2_c1'])
        s2_c2_str = ", ".join(str(x) for x in at_pack['s2_c2'])
        s2_c3_str = ", ".join(str(x) for x in at_pack['s2_c3'])
        gold_lines_html = "".join(
            f"<div style='font-size:13px; margin-bottom:4px; color:#fef3c7;'>"
            f"・<strong>{int(gr['馬番'])}番 {gr['馬名']}</strong> "
            f"<span class='badge-v24-gold'>{gr['at_fup_role']}</span> "
            f"(裏付け:{gr['at_boost_pt']:.0f}pt / {int(gr['人気'])}人気 / ARMS:{gr['ARM']:.0f} / TUA:{gr['TUA']:.0f} / Fup:{int(gr['Fup2'])}点)"
            f"<br><span style='color:#cbd5e1; font-size:12px; margin-left:10px;'>根拠: {gr['at_boost_reasons']}</span>"
            f"</div>"
            for _, gr in at_pack['gold_df'].head(2).iterrows()
        )
        st.markdown(
            f"<div class='recom-panel-go' style='border-color:#f59e0b; background:linear-gradient(135deg, #1c1917 0%, #292524 100%);'>"
            f"<div class='recom-title-go' style='color:#fbbf24; border-bottom-color:#78350f;'>⭐ V2.9 厳選ARMS/TUA特注パック（回収率特化・自動抽出）</div>"
            f"<div class='recom-block' style='border-color:rgba(245,158,11,0.35);'>{gold_lines_html}</div>"
            f"<div class='recom-block'><strong>🎯 S1【特注1頭軸 流し】（回収率最優先）</strong>:<br>"
            f"単勝: <span class='recom-val-num'>{int(tg['馬番'])}番 {tg['馬名']}</span> ＋ 馬連流し: <span class='recom-val-num'>{int(tg['馬番'])}</span> → <span class='recom-val-num'>[{s1_opp_str}]</span>（F1〜3・S1〜2へ{len(at_pack['s1_um_opp'])}点）</div>"
            f"<div class='recom-block'><strong>🔥 S2【F/S × 特注 クロス3連複】（計{at_pack['s2_pts']}点・少点数高配当）</strong>:<br>"
            f"1列目(F1/S1): <span class='recom-val-num'>[{s2_c1_str}]</span> − 2列目(厳選特注): <span class='recom-val-num'>[{s2_c2_str}]</span> − 3列目(+血統連/バランス): <span class='recom-val-num'>[{s2_c3_str}]</span></div>"
            f"</div>",
            unsafe_allow_html=True,
        )

    st.markdown("#### 📌 フォーメーション選出馬ステータス")
    pick_nums = res_t['rec_c3']
    sub_picks = race_df_t[race_df_t['馬番'].isin(pick_nums)].copy()
    sub_picks['order_key'] = sub_picks['馬番'].apply(lambda x: pick_nums.index(int(x)))
    sub_picks = sub_picks.sort_values('order_key')

    for _, sp in sub_picks.iterrows():
        u_no = int(sp['馬番'])
        m_badge = res_t['bet_marks'].get(u_no, '')
        st.markdown(
            f"<div class='horse-card' style='padding:10px 14px; margin-bottom:8px;'>"
            f"<div class='horse-card-header' style='margin-bottom:4px;'>"
            f"{m_badge}"
            f"<span class='race-badge-title'>{u_no}番</span>"
            f"<span class='horse-card-title' style='font-size:15.5px;'>{sp['馬名']}</span>"
            f"<span class='score-pill'>総合: {sp['v25_score']:.1f}pt</span>"
            f"<span style='color:#94a3b8; font-size:12.5px;'>({int(sp['人気'])}人気 / F:{sp['F']:.0f} / Fup:{int(sp['Fup2'])} / ARMS:{sp['ARM']:.0f} / TUA:{sp['TUA']:.0f})</span>"
            f"</div>"
            f"<div style='display:flex; flex-wrap:wrap; gap:5px;'>{sp['v25_badges_html']}</div>"
            f"</div>",
            unsafe_allow_html=True,
        )

# ------------------------------------------------------------------------------
# TAB 3: 🔍 V2.5特注一覧（全開催場・全レース横断抽出）
# ------------------------------------------------------------------------------
with tab_special:
    st.markdown("### 🔍 本日のV2.5/V2.9 クロス＆特注馬・危険馬 横断ピックアップ")

    badge_filter = st.selectbox(
        "🏷️ カテゴリ絞り込み",
        [
            "👑 V3.1 AI超抜出レース 1位馬（上位10%・勝率45%ゾーン）",
            "🚀 V3.1 AI明確抜出レース 1位馬（上位25%・勝率36%ゾーン）",
            "🌟 V3.1 AI上位4頭 × 厳選AT特注（高回収ハイブリッド）",
            "🎯 確認バッジ該当馬（ARMS堅軸 / F72+ダ8枠）",
            "すべて表示（特注全馬）",
            "⭐ V2.9 厳選ARMS/TUA特注馬（特注パック対象）",
            "🐎 V2.9 芝/ダ特化種牡馬 × ARMS/TUA",
            "🌟 V2.8 大枠特注5条件（芝ARMS120+/芝短S1等）",
            "🚀 V2.8 抜出・中穴妙味（F差7+ / SD大×F1）",
            "🚨 危険・激危険馬（完全消し・評価下げ）",
            "⚠️ 軸注意の1〜3番人気（黄信号以上）",
            "💎 C馬×ARMS3 / 🔮 特注印N/M",
            "💣 ダートで食う（ダ食×TUA3 / Fup/F）",
            "🧬 種牡馬×指数特注 / 🏟️ コース巧者 / ✅ 検証本物",
            "⚙️ サブ指数連動 / 📏 芝大幅短縮 / 🔄 同馬番2戦目",
            "🏆 継続Fup×F-A+ / 🔥 テンFup×F-B+ / 👑 F72 / ⚡ F-S",
            "💣 大穴黄金クロス（10番人気以下）",
        ],
        index=0,
        key="v25_special_filter",
    )

    if badge_filter == "👑 V3.1 AI超抜出レース 1位馬（上位10%・勝率45%ゾーン）":
        special_df = df_work[(df_work['ai_rank'] == 1) & df_work['is_ai_super_nukedashi']].sort_values(['ai_gap12', 'ai_p_win'], ascending=[False, False]).copy()
    elif badge_filter == "🚀 V3.1 AI明確抜出レース 1位馬（上位25%・勝率36%ゾーン）":
        special_df = df_work[(df_work['ai_rank'] == 1) & df_work['is_ai_nukedashi']].sort_values(['ai_gap12', 'ai_p_win'], ascending=[False, False]).copy()
    elif badge_filter == "🌟 V3.1 AI上位4頭 × 厳選AT特注（高回収ハイブリッド）":
        special_df = df_work[df_work['is_v30_hyb']].sort_values(['at_boost_pt', 'ai_p_win'], ascending=[False, False]).copy()
    elif badge_filter == "🎯 確認バッジ該当馬（ARMS堅軸 / F72+ダ8枠）":
        special_df = df_work[df_work['is_confirm_arms_solid'] | df_work['is_confirm_f72_d8']].sort_values(['is_confirm_f72_d8', 'ai_p_win'], ascending=[False, False]).copy()
    elif badge_filter == "⭐ V2.9 厳選ARMS/TUA特注馬（特注パック対象）":
        special_df = df_work[df_work['is_at_gold']].sort_values(['at_boost_pt', 'v25_score'], ascending=[False, False]).copy()
    elif badge_filter == "🐎 V2.9 芝/ダ特化種牡馬 × ARMS/TUA":
        special_df = df_work[df_work['is_v29_sire_at']].sort_values(['v25_score', 'ARM'], ascending=[False, False]).copy()
    elif badge_filter == "🌟 V2.8 大枠特注5条件（芝ARMS120+/芝短S1等）":
        special_df = df_work[df_work['v25_badges_html'].str.contains('🌟大枠特注', na=False)].sort_values(['v25_score', 'F'], ascending=[False, False]).copy()
    elif badge_filter == "🚀 V2.8 抜出・中穴妙味（F差7+ / SD大×F1）":
        special_df = df_work[df_work['v25_badges_html'].str.contains('🚀F大抜出|🚀F抜出|💎中穴妙味', na=False)].sort_values(['v25_score', 'F'], ascending=[False, False]).copy()
    elif badge_filter == "🚨 危険・激危険馬（完全消し・評価下げ）":
        special_df = df_work[df_work['is_danger_or_worse'] | df_work['is_extreme_danger']].sort_values(['is_extreme_danger', 'danger_score', '人気'], ascending=[False, True, True]).copy()
    elif badge_filter == "⚠️ 軸注意の1〜3番人気（黄信号以上）":
        special_df = df_work[(df_work['人気'] <= 3) & df_work['is_yellow_or_worse']].sort_values(['danger_score', '人気'], ascending=[True, True]).copy()
    else:
        special_df = df_work[df_work['is_v25_special']].sort_values(['v25_score', 'F'], ascending=[False, False]).copy()
        if badge_filter == "💎 C馬×ARMS3 / 🔮 特注印N/M":
            special_df = special_df[special_df['v25_badges_html'].str.contains('💎C馬×ARMS3|🔮特注印N/M')]
        elif badge_filter == "💣 ダートで食う（ダ食×TUA3 / Fup/F）":
            special_df = special_df[special_df['v25_badges_html'].str.contains('💣ダ食|💣ダートで食う')]
        elif badge_filter == "🧬 種牡馬×指数特注 / 🏟️ コース巧者 / ✅ 検証本物":
            special_df = special_df[special_df['v25_badges_html'].str.contains('🧬種牡馬×指数特注|🏟️コース巧者|✅検証本物')]
        elif badge_filter == "⚙️ サブ指数連動 / 📏 芝大幅短縮 / 🔄 同馬番2戦目":
            special_df = special_df[special_df['v25_badges_html'].str.contains('⚙️サブ指数連動|📏芝大幅短縮|🔄同馬番2戦目')]
        elif badge_filter == "🏆 継続Fup×F-A+ / 🔥 テンFup×F-B+ / 👑 F72 / ⚡ F-S":
            special_df = special_df[special_df['v25_badges_html'].str.contains('🏆継続Fup|🔥テンFup|👑F72|⚡F-S|🎯ダTUA|🔄非対称ARMS1|SSS級')]
        elif badge_filter == "💣 大穴黄金クロス（10番人気以下）":
            special_df = special_df[special_df['v25_badges_html'].str.contains('💣大穴黄金クロス')]

    if special_df.empty:
        st.info("選択条件に該当する馬はありません。")
    else:
        st.caption(f"該当頭数: {len(special_df)}頭")
        for _, sh in special_df.iterrows():
            card_s_cls = "horse-card horse-card-danger" if (sh['is_danger_or_worse'] or sh['is_extreme_danger']) else "horse-card horse-card-top"
            if sh.get('is_arms_exempted', False):
                d_pill = f"<span class='score-pill'>🛡️{sh['danger_short']} ({int(sh['danger_score'])}pt)</span>"
            elif sh['danger_short']:
                d_pill = f"<span class='score-pill-danger'>🚨{sh['danger_short']} {int(sh['danger_score'])}pt</span>"
            else:
                d_pill = ""
            ai_pill_sh = (
                f"<span class='score-pill-ai'>🤖AI {int(sh['ai_rank'])}位: {sh['ai_p_win']:.1f}%</span>"
                if sh.get('ai_active', False) else ""
            )
            st.markdown(
                f"<div class='{card_s_cls}' style='padding:12px 15px; margin-bottom:10px;'>"
                f"<div class='horse-card-header'>"
                f"<span class='race-badge-title'>{sh['race_uid']} ({sh['track']}{sh['dist']}m)</span>"
                f"<span class='horse-card-title'>{int(sh['馬番'])}番 {sh['馬名']}</span>"
                f"{ai_pill_sh}"
                f"<span class='score-pill'>総合: {sh['v25_score']:.1f}pt</span>"
                f"{d_pill}"
                f"<span style='color:#94a3b8; font-size:13px;'>({int(sh['人気'])}人気 / {sh['騎手']} / F:{sh['F']:.0f} / Fup:{int(sh['Fup2'])} / ARMS:{sh['ARM']:.0f})</span>"
                f"</div>"
                f"<div style='display:flex; flex-wrap:wrap; gap:5px; margin-bottom:5px;'>{sh.get('confirm_badges_html', '')} {sh['v25_badges_html']}</div>"
                f"<div style='font-size:12.8px; color:#93c5fd;'>根拠: {sh['v25_reasons_str']}</div>"
                f"</div>",
                unsafe_allow_html=True,
            )
