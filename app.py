# =============================================================================
# IHSG FUNDAMENTAL SCREENER — app.py
# =============================================================================
# ZONE MAP (untuk AI / developer baca ini dulu sebelum edit):
#
#  ZONE 1 | IMPORTS & INIT        | baris   1 –   36
#  ZONE 2 | CSS STYLES            | baris  37 –  750
#  ZONE 3 | TICKER LISTS          | baris 750 –  765
#  ZONE 4 | CALC HELPERS          | baris 766 –  870  ← HARUS level modul (0 indent)
#  ZONE 5 | DATA FETCH FUNCTIONS  | baris 870 – 1800
#  ZONE 6 | RENDER FUNCTIONS      | baris 1800 – 2280
#  ZONE 7 | MAIN UI + 3 SECTIONS  | baris 2280 – 2900
#  ZONE 8 | MULTI-TICKER SEARCH   | baris 2900 – EOF  ← gated, aktif setelah 3 analisa
#
# DOCS: lihat docs/ARCHITECTURE.md, docs/SOP_DEVELOPER.md, docs/AI_PROMPT_GUIDE.md
# SYNTAX CHECK: python -c "import ast; ast.parse(open('app.py',encoding='utf-8').read())"
# =============================================================================

import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import datetime
import json
import os
import urllib.request
import urllib.parse
import xml.etree.ElementTree as _ET


@st.cache_data(ttl=900, show_spinner=False)  # cache 15 menit
def _fetch_news(ticker: str, max_items: int = 3) -> list:
    """
    Ambil berita terbaru via Google News RSS.
    Return list of dict: {title, source, url, age}
    """
    # Prioritas sumber berita Indonesia + finance
    _TRUSTED = [
        "cnbcindonesia.com", "bloombergtechnoz.com",
        "kontan.co.id", "bisnis.com",
        "idxchannel.com", "stockbit.com",
        "investing.com", "katadata.co.id",
    ]
    query  = urllib.parse.quote(f"{ticker} saham")
    url    = f"https://news.google.com/rss/search?q={query}&hl=id&gl=ID&ceid=ID:id"
    items  = []
    try:
        req  = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=6) as r:
            raw  = r.read()
        root = _ET.fromstring(raw)
        ns   = {"media": "http://search.yahoo.com/mrss/"}
        for item in root.iter("item"):
            title  = (item.findtext("title") or "").strip()
            link   = (item.findtext("link")  or "").strip()
            source = (item.findtext("source") or "").strip()
            pubdate= (item.findtext("pubDate") or "").strip()
            if not title or not link:
                continue
            # relative time
            try:
                from email.utils import parsedate_to_datetime
                pub_dt  = parsedate_to_datetime(pubdate)
                delta   = datetime.datetime.now(datetime.timezone.utc) - pub_dt
                hrs     = int(delta.total_seconds() // 3600)
                age     = f"{hrs}j lalu" if hrs < 24 else f"{hrs//24}h lalu"
            except Exception:
                age = ""
            items.append({"title": title, "source": source, "url": link, "age": age})
            if len(items) >= max_items:
                break
    except Exception:
        pass
    return items

FAV_FILE = "favorites.json"

def load_favorites():
    if os.path.exists(FAV_FILE):
        try:
            with open(FAV_FILE, "r") as f:
                return json.load(f)
        except:
            return []
    return []

def save_favorites(favs):
    try:
        with open(FAV_FILE, "w") as f:
            json.dump(list(set(favs)), f)
    except:
        pass

# ─── Page Configuration ───────────────────────────────────────────────
st.set_page_config(
    page_title="IHSG Fundamental Screener",
    page_icon="📊",
    layout="wide",
)

if "favorites" not in st.session_state:
    st.session_state.favorites = load_favorites()

# ─── Custom CSS ───────────────────────────────────────────────────────
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif;
    }

    .main-header {
        background: linear-gradient(135deg, #0f2027 0%, #203a43 50%, #2c5364 100%);
        padding: 2rem 2.5rem;
        border-radius: 16px;
        margin-bottom: 1.5rem;
        box-shadow: 0 8px 32px rgba(0,0,0,0.25);
    }
    .main-header h1 {
        color: #ffffff; font-size: 1.8rem; font-weight: 800;
        margin: 0; letter-spacing: -0.5px;
    }
    .main-header p {
        color: rgba(255,255,255,0.7); font-size: 0.95rem; margin: 0.4rem 0 0 0;
    }

    .metric-row {
        display: flex; gap: 1rem; margin-bottom: 1.5rem; flex-wrap: wrap;
    }
    .metric-card {
        background: linear-gradient(135deg, #1e293b 0%, #334155 100%);
        border: 1px solid rgba(255,255,255,0.08);
        border-radius: 12px; padding: 1.2rem 1.5rem;
        flex: 1; min-width: 140px; text-align: center;
        box-shadow: 0 4px 16px rgba(0,0,0,0.15);
    }
    .metric-card .label {
        color: rgba(255,255,255,0.55); font-size: 0.72rem;
        text-transform: uppercase; letter-spacing: 1px; font-weight: 600;
    }
    .metric-card .value {
        color: #f1f5f9; font-size: 1.6rem; font-weight: 700; margin-top: 0.3rem;
    }

    .table-header {
        display: flex; justify-content: space-between; align-items: center;
        margin-bottom: 0.75rem;
    }
    .table-header h3 { color: #f1f5f9; font-weight: 700; margin: 0; }
    .table-header span { color: rgba(255,255,255,0.45); font-size: 0.8rem; }

    .stDataFrame {
        border-radius: 12px; overflow: hidden;
        box-shadow: 0 4px 24px rgba(0,0,0,0.2);
    }

    .stButton > button {
        background: linear-gradient(135deg, #06b6d4, #3b82f6);
        color: white; border: none; padding: 0.6rem 2rem;
        font-weight: 600; border-radius: 10px; font-size: 0.95rem;
        transition: all 0.3s ease;
        box-shadow: 0 4px 16px rgba(59,130,246,0.3);
    }
    .stButton > button:hover {
        background: linear-gradient(135deg, #0891b2, #2563eb);
        box-shadow: 0 6px 20px rgba(59,130,246,0.45);
        transform: translateY(-1px);
    }

    .legend-box {
        background: rgba(30,41,59,0.7);
        border: 1px solid rgba(255,255,255,0.08);
        border-radius: 10px; padding: 0.8rem 1.2rem;
        margin-bottom: 1rem; font-size: 0.8rem;
        color: rgba(255,255,255,0.7);
        display: flex; gap: 1.5rem; flex-wrap: wrap; align-items: center;
    }
    .legend-box b { color: #f1f5f9; }
    .legend-green { color: #4ade80; font-weight: 600; }
    .legend-red   { color: #f87171; font-weight: 600; }

    .footer {
        text-align: center; color: rgba(255,255,255,0.3);
        font-size: 0.75rem; margin-top: 2rem; padding: 1rem 0;
        border-top: 1px solid rgba(255,255,255,0.06);
    }

    /* ─── Detail Card Styles ─── */
    .detail-card {
        background: #080d1a !important;
        border: 1px solid rgba(255,255,255,0.12);
        border-radius: 16px; padding: 0;
        margin: 1.5rem 0; overflow: hidden;
        box-shadow: 0 12px 48px rgba(0,0,0,0.5);
        color: #e2e8f0 !important;
    }
    .detail-top {
        display: flex; align-items: center; gap: 1.2rem;
        padding: 1.5rem 2rem;
        background: #0c1424 !important;
        border-bottom: 1px solid rgba(255,255,255,0.1);
    }
    .detail-ticker-icon {
        width: 56px; height: 56px; border-radius: 14px;
        background: linear-gradient(135deg, #2563eb, #7c3aed) !important;
        display: flex; align-items: center; justify-content: center;
        font-size: 1.2rem; font-weight: 800; color: #ffffff !important;
        box-shadow: 0 4px 16px rgba(37,99,235,0.4);
    }
    .detail-ticker-info h2 {
        margin: 0; color: #ffffff !important; font-size: 1.5rem; font-weight: 800;
        display: flex; align-items: center; gap: 0.6rem;
    }
    .detail-ticker-info h2 .price-tag {
        font-size: 1.5rem; font-weight: 800; color: #ffffff !important;
    }
    .detail-ticker-info h2 .currency { color: #94a3b8 !important; font-size: 0.85rem; font-weight: 600; }
    .detail-ticker-info .sector-label {
        color: #94a3b8 !important; font-size: 0.75rem;
        text-transform: uppercase; letter-spacing: 1.2px; font-weight: 600;
        margin-top: 0.15rem;
    }
    .detail-badges { display: flex; gap: 0.5rem; margin-top: 0.5rem; flex-wrap: wrap; }
    .badge {
        font-size: 0.65rem; font-weight: 800; padding: 4px 12px;
        border-radius: 6px; text-transform: uppercase; letter-spacing: 0.5px;
    }
    .badge-green { background: #064e3b !important; color: #34d399 !important; border: 1px solid #059669; }
    .badge-red   { background: #450a0a !important; color: #fca5a5 !important; border: 1px solid #b91c1c; }
    .badge-yellow { background: #422006 !important; color: #fbbf24 !important; border: 1px solid #b45309; }
    .badge-blue  { background: #172554 !important; color: #60a5fa !important; border: 1px solid #2563eb; }
    .badge-purple { background: #2e1065 !important; color: #c4b5fd !important; border: 1px solid #7c3aed; }

    .verdict-box {
        margin: 1.2rem 2rem 0 2rem; padding: 1.3rem 1.6rem;
        background: #0a101f !important;
        border-radius: 12px;
        border-left: 5px solid #3b82f6 !important;
        border: 1px solid rgba(255,255,255,0.15);
    }
    .verdict-box h4 {
        margin: 0 0 0.5rem 0; color: #ffffff !important; font-size: 0.95rem; font-weight: 800;
        display: flex; align-items: center; gap: 0.5rem;
    }
    .verdict-box p {
        margin: 0; color: #cbd5e1 !important; font-size: 0.82rem; line-height: 1.6;
    }
    .verdict-meta {
        display: flex; gap: 2rem; margin-top: 0.8rem;
        font-size: 0.76rem; color: #94a3b8 !important;
    }
    .verdict-meta span b { color: #f1f5f9 !important; font-weight: 700; }

    .detail-sections {
        display: grid; grid-template-columns: 1fr 1fr 1fr;
        gap: 1rem; padding: 1.5rem 2rem;
    }
    .detail-section {
        background: #0d1525 !important;
        border: 1px solid rgba(255,255,255,0.1);
        border-radius: 12px; padding: 1.3rem 1.4rem;
        color: #e2e8f0 !important;
    }
    .detail-section h5 {
        margin: 0 0 1rem 0; font-size: 0.76rem; font-weight: 800;
        text-transform: uppercase; letter-spacing: 1.2px;
        display: flex; align-items: center; gap: 0.5rem;
        padding-bottom: 0.6rem;
        border-bottom: 1px solid rgba(255,255,255,0.08);
    }
    .sec-blue h5   { color: #3b82f6 !important; }
    .sec-green h5  { color: #22c55e !important; }
    .sec-purple h5 { color: #a855f7 !important; }

    .detail-row {
        display: flex; justify-content: space-between; align-items: center;
        padding: 0.5rem 0; border-bottom: 1px solid rgba(255,255,255,0.04);
    }
    .detail-row:last-child { border-bottom: none; }
    .detail-row .dl { color: #94a3b8 !important; font-size: 0.82rem; font-weight: 500; }
    .detail-row .dv { font-size: 0.88rem; font-weight: 700; }
    .dv-green  { color: #22c55e !important; text-shadow: 0 0 8px rgba(34,197,94,0.4); }
    .dv-red    { color: #ef4444 !important; text-shadow: 0 0 8px rgba(239,68,68,0.4); }
    .dv-yellow { color: #eab308 !important; text-shadow: 0 0 8px rgba(234,179,8,0.3); }
    .dv-white  { color: #f1f5f9 !important; }

    .exec-plan {
        padding: 0 2rem 1.5rem 2rem;
        background: transparent !important;
    }
    .exec-plan h5 {
        margin: 0 0 1rem 0; font-size: 0.78rem; font-weight: 800;
        text-transform: uppercase; letter-spacing: 1.2px;
        color: #f59e0b !important; display: flex; align-items: center; gap: 0.5rem;
    }
    .exec-cards { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 1rem; }
    .exec-card {
        border-radius: 12px; padding: 1.2rem 1.4rem; text-align: center;
    }
    .exec-card .exec-label {
        font-size: 0.66rem; font-weight: 800; text-transform: uppercase;
        letter-spacing: 1px; margin-bottom: 0.5rem;
    }
    .exec-card .exec-price {
        font-size: 1.4rem; font-weight: 800;
    }
    .exec-card .exec-sub {
        font-size: 0.72rem; margin-top: 0.3rem; font-weight: 600;
    }
    .exec-sl   { background: #1c0a0a !important; border: 2px solid #991b1b !important; }
    .exec-sl .exec-label { color: #f87171 !important; }
    .exec-sl .exec-price { color: #ffffff !important; }
    .exec-sl .exec-sub   { color: #ef4444 !important; }
    .exec-buy  { background: #0a1628 !important; border: 2px solid #1d4ed8 !important; }
    .exec-buy .exec-label { color: #60a5fa !important; }
    .exec-buy .exec-price { color: #ffffff !important; }
    .exec-buy .exec-sub   { color: #93c5fd !important; }
    .exec-tp   { background: #052e16 !important; border: 2px solid #15803d !important; }
    .exec-tp .exec-label { color: #4ade80 !important; }
    .exec-tp .exec-price { color: #ffffff !important; }
    .exec-tp .exec-sub   { color: #22c55e !important; }

    .pro-tip {
        margin: 0 2rem 1.5rem 2rem; padding: 1rem 1.4rem;
        background: #1a1400 !important; border: 1px solid #854d0e !important;
        border-radius: 10px; font-size: 0.8rem; color: #e2e8f0 !important;
        line-height: 1.5;
    }
    .pro-tip b { color: #f59e0b !important; font-weight: 800; }

    /* ─── High Conviction Setup Cards ─── */
    .hc-header {
        background: linear-gradient(135deg, #0a0f1e 0%, #0d1a2d 50%, #0a1628 100%);
        border: 1px solid rgba(0,255,200,0.15);
        border-radius: 14px; padding: 2rem 2.5rem; margin: 1.5rem 0 1rem 0;
        text-align: center;
    }
    .hc-header h2 {
        color: #f1f5f9; font-size: 1.5rem; font-weight: 800; margin: 0 0 0.3rem 0;
    }
    .hc-header .hc-sub {
        color: rgba(255,255,255,0.4); font-size: 0.72rem; text-transform: uppercase;
        letter-spacing: 2px; font-weight: 600;
    }
    .hc-card {
        background: linear-gradient(180deg, #0b1121 0%, #111827 100%);
        border: 1px solid rgba(255,255,255,0.08);
        border-radius: 14px; padding: 1.5rem 1.8rem; margin: 0.8rem 0;
        transition: border-color 0.3s;
    }
    .hc-card:hover { border-color: rgba(0,255,200,0.3); }
    .hc-card-top {
        display: flex; justify-content: space-between; align-items: flex-start;
        margin-bottom: 1rem;
    }
    .hc-card-left { display: flex; align-items: center; gap: 0.7rem; }
    .hc-ticker-badge {
        background: linear-gradient(135deg, rgba(0,255,200,0.15), rgba(0,200,255,0.12));
        border: 1px solid rgba(0,255,200,0.3);
        color: #5eead4; font-weight: 800; font-size: 0.8rem;
        padding: 6px 14px; border-radius: 8px; letter-spacing: 1px;
    }
    .hc-price { color: #f1f5f9; font-size: 1.2rem; font-weight: 700; }
    .hc-flow-badge {
        font-size: 0.62rem; font-weight: 700; padding: 3px 10px;
        border-radius: 5px; margin-left: 0.5rem;
    }
    .hc-flow-buy { background: rgba(34,197,94,0.2); color: #4ade80; border: 1px solid rgba(34,197,94,0.4); }
    .hc-flow-sell { background: rgba(239,68,68,0.2); color: #f87171; border: 1px solid rgba(239,68,68,0.4); }
    .hc-rrr-box { text-align: right; }
    .hc-rrr-val {
        color: #5eead4; font-size: 1.1rem; font-weight: 800;
    }
    .hc-rrr-label { color: rgba(255,255,255,0.4); font-size: 0.65rem; }
    .hc-levels {
        display: grid; grid-template-columns: 1fr 1fr 1fr;
        gap: 0.8rem; background: rgba(0,0,0,0.25);
        border-radius: 10px; padding: 1rem 1.2rem; margin: 0.8rem 0;
        border: 1px solid rgba(255,255,255,0.04);
    }
    .hc-level { text-align: center; }
    .hc-level-label {
        color: rgba(255,255,255,0.4); font-size: 0.6rem; font-weight: 700;
        text-transform: uppercase; letter-spacing: 1px; margin-bottom: 0.3rem;
    }
    .hc-level-price { font-size: 0.95rem; font-weight: 700; }
    .hc-level-sub { font-size: 0.65rem; margin-top: 0.1rem; }
    .hc-level-entry .hc-level-price { color: #f1f5f9; }
    .hc-level-sl .hc-level-price { color: #f87171; }
    .hc-level-sl .hc-level-sub { color: #fca5a5; }
    .hc-level-tp .hc-level-price { color: #4ade80; }
    .hc-level-tp .hc-level-sub { color: #86efac; }
    .hc-badges {
        display: flex; gap: 0.5rem; flex-wrap: wrap; margin-top: 0.6rem;
    }
    .hc-badge {
        font-size: 0.58rem; font-weight: 700; padding: 3px 9px;
        border-radius: 5px; display: flex; align-items: center; gap: 3px;
    }
    .hc-badge-green {
        background: rgba(34,197,94,0.12); color: #4ade80;
        border: 1px solid rgba(34,197,94,0.25);
    }
    .hc-badge-blue {
        background: rgba(59,130,246,0.12); color: #60a5fa;
        border: 1px solid rgba(59,130,246,0.25);
    }
    .hc-badge-purple {
        background: rgba(139,92,246,0.12); color: #c4b5fd;
        border: 1px solid rgba(139,92,246,0.25);
    }
    .hc-badge-yellow {
        background: rgba(234,179,8,0.12); color: #fbbf24;
        border: 1px solid rgba(234,179,8,0.25);
    }

    /* ─── Search Box Styles ─── */
    .search-box {
        background: #02040d !important;
        border: 1px solid rgba(96,165,250,0.4) !important;
        border-radius: 16px; padding: 1.8rem; margin-bottom: 2rem;
        box-shadow: 0 8px 40px rgba(0,0,0,0.9);
    }

    /* ── New Premium Search Card ── */
    .sc2-card {
        background: linear-gradient(160deg, #060d1e 0%, #0a1228 100%) !important;
        border: 1px solid rgba(96,165,250,0.18) !important;
        border-radius: 16px;
        padding: 0;
        margin-bottom: 1.2rem;
        overflow: hidden;
        transition: border-color 0.25s, box-shadow 0.25s, transform 0.25s;
        box-shadow: 0 4px 20px rgba(0,0,0,0.5);
    }
    .sc2-card:hover {
        border-color: rgba(96,165,250,0.55) !important;
        box-shadow: 0 8px 36px rgba(96,165,250,0.18);
        transform: translateY(-2px);
    }

    /* Header Row */
    .sc2-header {
        display: flex; align-items: center; gap: 1rem;
        padding: 1.2rem 1.6rem 1rem 1.6rem;
        border-bottom: 1px solid rgba(255,255,255,0.07);
        flex-wrap: wrap;
    }
    .sc2-ticker-badge {
        font-size: 1.3rem; font-weight: 900; color: #60a5fa !important;
        background: rgba(96,165,250,0.1);
        padding: 6px 18px; border-radius: 8px;
        border: 1px solid rgba(96,165,250,0.45);
        letter-spacing: 1px;
    }
    .sc2-price {
        font-size: 1.4rem; font-weight: 700; color: #f1f5f9 !important;
    }
    .sc2-change-up   { font-size: 0.95rem; font-weight: 700; color: #4ade80 !important; background: rgba(74,222,128,0.1); padding: 3px 10px; border-radius: 20px; border: 1px solid rgba(74,222,128,0.3); white-space: nowrap; }
    .sc2-change-down { font-size: 0.95rem; font-weight: 700; color: #f87171 !important; background: rgba(248,113,113,0.1); padding: 3px 10px; border-radius: 20px; border: 1px solid rgba(248,113,113,0.3); white-space: nowrap; }
    .sc2-change-flat { font-size: 0.95rem; font-weight: 700; color: #94a3b8 !important; background: rgba(148,163,184,0.08); padding: 3px 10px; border-radius: 20px; border: 1px solid rgba(148,163,184,0.2); white-space: nowrap; }
    .sc2-vibe {
        margin-left: auto;
        font-size: 0.78rem; font-weight: 800;
        padding: 5px 14px; border-radius: 8px;
        text-transform: uppercase; letter-spacing: 0.5px;
        white-space: nowrap;
    }

    /* Body: two-panel grouping */
    .sc2-body {
        display: grid; grid-template-columns: 1fr 1fr;
        gap: 0; 
    }
    .sc2-panel {
        padding: 1.1rem 1.6rem;
    }
    .sc2-panel-left  { border-right: 1px solid rgba(255,255,255,0.06); }
    .sc2-panel-title {
        font-size: 0.62rem; font-weight: 800; letter-spacing: 1.5px;
        text-transform: uppercase; margin-bottom: 0.9rem;
        display: flex; align-items: center; gap: 0.4rem;
        padding-bottom: 0.5rem;
        border-bottom: 1px solid rgba(255,255,255,0.06);
    }
    .sc2-panel-title.fund { color: #60a5fa !important; }
    .sc2-panel-title.tech { color: #a78bfa !important; }
    .sc2-metrics-grid {
        display: grid; grid-template-columns: 1fr 1fr;
        gap: 0.7rem 1.2rem;
    }
    .sc2-metric {
        display: flex; flex-direction: column; gap: 2px;
    }
    .sc2-m-label {
        font-size: 0.67rem; font-weight: 700; color: #64748b !important;
        text-transform: uppercase; letter-spacing: 0.8px;
    }
    .sc2-m-val {
        font-size: 1.0rem; font-weight: 800; color: #e2e8f0 !important;
        line-height: 1.2;
    }
    .sc2-m-val.tp  { color: #4ade80 !important; }
    .sc2-m-val.sl  { color: #f87171 !important; }
    .sc2-m-val.rrr { color: #facc15 !important; }
    .sc2-m-val.blue { color: #60a5fa !important; }
    .sc2-m-val.teal { color: #2dd4bf !important; }

    /* Conviction Footer */
    .sc2-footer {
        padding: 1rem 1.6rem 1.2rem 1.6rem;
        border-top: 1px solid rgba(255,255,255,0.07);
        background: rgba(0,0,0,0.25);
    }
    .sc2-conv-header {
        display: flex; align-items: center; justify-content: space-between;
        margin-bottom: 0.9rem;
    }
    .sc2-conv-title {
        font-size: 0.82rem; font-weight: 900; color: #ffffff !important;
        letter-spacing: 0.8px;
    }
    .sc2-conv-badge {
        font-size: 0.82rem; font-weight: 900;
        padding: 4px 14px; border-radius: 20px;
    }
    /* Progress bar for conviction score */
    .sc2-progress-wrap {
        background: rgba(255,255,255,0.07);
        border-radius: 6px; height: 7px;
        margin-bottom: 0.9rem; overflow: hidden;
    }
    .sc2-progress-bar {
        height: 100%; border-radius: 6px;
        transition: width 0.6s ease;
    }
    /* Checklist items grid */
    .sc2-checklist {
        display: grid; grid-template-columns: repeat(3, 1fr);
        gap: 0.45rem;
    }
    .sc2-ci {
        display: flex; align-items: center; gap: 0.4rem;
        padding: 0.38rem 0.65rem;
        border-radius: 7px;
        font-size: 0.76rem; font-weight: 700;
    }
    .sc2-ci.pass { background: rgba(34,197,94,0.1); color: #4ade80; border: 1px solid rgba(34,197,94,0.2); }
    .sc2-ci.fail { background: rgba(239,68,68,0.08); color: #f87171; border: 1px solid rgba(239,68,68,0.18); }
    .sc2-ci-icon { font-size: 0.9rem; flex-shrink: 0; }
    .sc2-ci-text { line-height: 1.2; }
    .sc2-ci-detail { font-size: 0.68rem; font-weight: 500; color: #94a3b8 !important; margin-left: auto; white-space: nowrap; }

    /* legacy compatibility */
    .sc-v-val { color: #e2e8f0 !important; }
    .sc-v-val.bright { color: #5eead4 !important; }
    .sc-v-val.blue { color: #60a5fa !important; }

    /* ── Confidence + Sector Strip ── */
    .sc2-conf-strip {
        display: flex; align-items: center; justify-content: space-between;
        padding: 0.55rem 1.6rem; flex-wrap: wrap; gap: 0.5rem;
    }
    .sc2-conf-left { display: flex; align-items: center; gap: 0.7rem; }
    .sc2-conf-badge {
        font-size: 0.72rem; font-weight: 900; letter-spacing: 1px;
        padding: 3px 12px; border-radius: 20px;
        border: 1px solid; text-transform: uppercase;
    }
    .sc2-sector-tag {
        font-size: 0.72rem; font-weight: 700;
        color: #94a3b8 !important; background: rgba(255,255,255,0.05);
        padding: 2px 10px; border-radius: 6px;
        border: 1px solid rgba(255,255,255,0.08);
    }
    .sc2-triple-a {
        font-size: 0.72rem; font-weight: 900; letter-spacing: 0.5px;
        padding: 3px 14px; border-radius: 20px;
        border: 1px solid; text-transform: uppercase;
        background: rgba(0,0,0,0.3);
    }

    /* ── Quality Score (inside left panel) ── */
    .sc2-quality-row {
        display: flex; align-items: center; gap: 0.5rem;
        margin-top: 0.8rem; padding-top: 0.7rem;
        border-top: 1px solid rgba(255,255,255,0.06);
    }
    .sc2-q-label {
        font-size: 0.65rem; font-weight: 700; color: #64748b !important;
        text-transform: uppercase; letter-spacing: 0.8px; flex: 1;
    }
    .sc2-q-score { font-size: 0.88rem; font-weight: 900; }
    .sc2-q-cf    { font-size: 0.72rem; font-weight: 700; }
    .sc2-q-bar-wrap {
        height: 5px; background: rgba(255,255,255,0.07);
        border-radius: 4px; overflow: hidden;
        margin-top: 0.35rem;
    }

    /* ── MA200 Trend Safety Box ── */
    .sc2-ma200-box {
        margin-top: 0.8rem; padding-top: 0.7rem;
        border-top: 1px solid rgba(255,255,255,0.06);
    }
    .sc2-ma200-top {
        display: flex; align-items: center; justify-content: space-between;
        margin-bottom: 0.35rem;
    }
    .sc2-ma200-label {
        font-size: 0.65rem; font-weight: 700; color: #64748b !important;
        text-transform: uppercase; letter-spacing: 0.8px;
    }
    .sc2-ma200-badge {
        display: inline-block; font-size: 0.72rem; font-weight: 800;
        padding: 3px 10px; border-radius: 6px; border: 1px solid;
        background: rgba(0,0,0,0.25);
    }

    /* ── SL Room Bar ── */
    .sc2-sl-room-box {
        margin-top: 0.7rem; padding-top: 0.7rem;
        border-top: 1px solid rgba(255,255,255,0.06);
    }
    .sc2-sl-room-top {
        display: flex; align-items: center; justify-content: space-between;
        margin-bottom: 0.35rem;
    }
    .sc2-sl-bar-wrap {
        height: 6px; background: rgba(255,255,255,0.07);
        border-radius: 4px; overflow: hidden;
    }

    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    
    /* ─── Global Ticker List (Multiselect) ─── */
    .stMultiSelect div[data-baseweb="select"] {
        background: #000000 !important;
        border: 1px solid rgba(59,130,246,0.5) !important;
    }
    .stMultiSelect [data-baseweb="tag"] {
        background: #111827 !important;
        border: 1px solid rgba(59,130,246,0.5) !important;
        color: #ffffff !important;
    }
    .stMultiSelect input {
        color: #ffffff !important;
        background: transparent !important;
    }
    [data-baseweb="popover"] [role="option"] {
        background: #000000 !important;
        color: #e2e8f0 !important;
    }
    [data-baseweb="popover"] [role="option"]:hover {
        background: #1e3a5f !important;
        color: #ffffff !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ─── Global Tickers (40 Big Cap BEI) ─────────────────────────────────
tickers = [
    # ── Perbankan ─────────────────────────────────────────────────────
    "BBCA.JK", "BMRI.JK", "BBRI.JK", "BBNI.JK", "BBTN.JK",
    "BNGA.JK", "NISP.JK", "MEGA.JK",
    # ── Energi & Tambang ──────────────────────────────────────────────
    "ADRO.JK", "PTBA.JK", "PGAS.JK", "BYAN.JK", "HRUM.JK",
    "ITMG.JK", "ANTM.JK", "MDKA.JK", "AMMN.JK", "ESSA.JK",
    # ── Konsumer & Ritel ──────────────────────────────────────────────
    "ICBP.JK", "UNVR.JK", "HMSP.JK", "INDF.JK", "MYOR.JK",
    "SIDO.JK", "ACES.JK", "MAPI.JK",
    # ── Teknologi & Telko ─────────────────────────────────────────────
    "TLKM.JK", "EXCL.JK", "ISAT.JK", "TOWR.JK", "GOTO.JK",
    # ── Industri & Material ───────────────────────────────────────────
    "ASII.JK", "SMGR.JK", "INKP.JK", "TKIM.JK", "CPIN.JK",
    # ── Properti ──────────────────────────────────────────────────────
    "BSDE.JK", "SMRA.JK", "PWON.JK",
    # ── Kesehatan ─────────────────────────────────────────────────────
    "KLBF.JK",
]
clean_ticker_list = sorted([t.replace(".JK", "") for t in tickers])

# ─── Holy Grail Thresholds ───────────────────────────────────────────
THRESHOLDS = {
    "MOS (%)":       {"green": lambda v: v > 20,   "red": lambda v: v < 0},
    "PER":           {"green": lambda v: v < 10,    "red": lambda v: v > 20},
    "PBV":           {"green": lambda v: v < 1.2,   "red": lambda v: v > 3.0},
    "ROE (%)":       {"green": lambda v: v > 15,    "red": lambda v: v < 10},
    "PEG":           {"green": lambda v: v < 1.0,   "red": lambda v: v > 2.0},
    "DER":           {"green": lambda v: v < 1.0,   "red": lambda v: v > 2.0},
    "NPM (%)":       {"green": lambda v: v > 10,    "red": lambda v: v < 5},
    "DIV YIELD (%)": {"green": lambda v: v > 5,     "red": lambda v: v < 1},
}


# ─── Helpers ──────────────────────────────────────────────────────────
def _safe(value):
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _pct(value):
    if value is None:
        return "N/A"
    try:
        return f"{value * 100:.1f}%"
    except (TypeError, ValueError):
        return "N/A"

def _pct_raw(value):
    if value is None:
        return "N/A"
    try:
        return f"{value:.1f}%"
    except (TypeError, ValueError):
        return "N/A"


def _ratio(value):
    if value is None:
        return "N/A"
    try:
        return f"{value:.2f}x"
    except (TypeError, ValueError):
        return "N/A"


def _price(value):
    if value is None:
        return "N/A"
    try:
        return f"{value:,.0f}"
    except (TypeError, ValueError):
        return "N/A"


def _mos_val(price, fair_val):
    if price is None or fair_val is None or fair_val == 0:
        return None
    try:
        return ((fair_val - price) / fair_val) * 100
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def _mos_fmt(raw):
    return "N/A" if raw is None else f"{raw:.1f}%"


def _der_val(info: dict):
    val = info.get("debtToEquity")
    if val is None:
        return None
    try:
        return float(val) / 100.0
    except (TypeError, ValueError):
        return None


def _compute_points(raw: dict) -> int:
    points = 0
    for col, th in THRESHOLDS.items():
        val = raw.get(col)
        if val is not None:
            try:
                if th["green"](val):
                    points += 1
            except (TypeError, ValueError):
                pass
    return points


def get_stock_data(ticker_symbol):
    """Retrieve fundamental data using yfinance (Accurate metrics)."""
    try:
        ticker = yf.Ticker(ticker_symbol)
        info = ticker.info

        # Mengambil metrik yang sudah jadi dari Yahoo Finance (Lebih Akurat)
        # Menghindari angka PBV 14.000x karena salah pembagi
        price = info.get('currentPrice') or info.get('regularMarketPrice')
        pbv = info.get('priceToBook')  # Data sudah terhitung otomatis
        per = info.get('trailingPE')   # Data sudah terhitung otomatis
        roe = info.get('returnOnEquity')  # Dalam desimal, misal 0.19 = 19%

        # Konversi ROE ke Persen
        roe_pct = (roe * 100) if roe else None

        # Ambil Fair Value Berdasarkan Consensus Target Price jika ada
        fair_value = info.get('targetMeanPrice')

        # Hitung Margin of Safety (MOS)
        mos = None
        if fair_value and price:
            mos = ((fair_value - price) / fair_value) * 100

        return {
            "TICKER": ticker_symbol.replace(".JK", ""),
            "PRICE": price,
            "PBV": pbv,
            "PER": per,
            "ROE_PCT": roe_pct,
            "FAIR_VAL": fair_value,
            "MOS_PCT": mos,
            "raw_info": info
        }
    except Exception as e:
        st.error(f"Error pada {ticker_symbol}: {e}")
        return None

def _get_vibe(roe_pct, per, points):
    """Categorize stock vibe based on professional metrics."""
    if roe_pct is not None and roe_pct > 15 and points >= 5:
        return "💎 PROFESSIONAL PLAN"
    if (roe_pct is not None and roe_pct < 0) or (per is not None and (per > 100 or per < 2)):
        return "⚠️ MARKET TRAP"
    if points >= 6:
        return "🌟 HIGH QUALITY"
    if points >= 4:
        return "📈 VALUE PICK"
    return "⚖️ NEUTRAL"


# ─── Header ───────────────────────────────────────────────────────────
st.markdown(
    """
    <div class="main-header">
        <h1>📊 Fundamental Analysis Screener (&gt; 10T Market Cap)</h1>
    </div>
    """,
    unsafe_allow_html=True,
)

def calc_rsi(series, period=14):
    """Calculate RSI from a price series."""
    delta = series.diff()
    gain = delta.where(delta > 0, 0.0)
    loss = -delta.where(delta < 0, 0.0)
    avg_gain = gain.rolling(window=period, min_periods=period).mean()
    avg_loss = loss.rolling(window=period, min_periods=period).mean()
    rs = avg_gain / avg_loss
    rsi = 100 - (100 / (1 + rs))
    return rsi


def calc_adx(high, low, close, period=14):
    """Calculate ADX from high/low/close series."""
    try:
        tr1 = high - low
        tr2 = abs(high - close.shift())
        tr3 = abs(low - close.shift())
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(window=period).mean()

        up_move = high - high.shift()
        down_move = low.shift() - low
        plus_dm = up_move.where((up_move > down_move) & (up_move > 0), 0.0)
        minus_dm = down_move.where((down_move > up_move) & (down_move > 0), 0.0)

        plus_di = 100 * (plus_dm.rolling(window=period).mean() / atr)
        minus_di = 100 * (minus_dm.rolling(window=period).mean() / atr)
        dx = 100 * abs(plus_di - minus_di) / (plus_di + minus_di)
        adx = dx.rolling(window=period).mean()
        return adx
    except Exception:
        return pd.Series([None])


def calc_dmi(high, low, close, period=14):
    """Calculate +DI and -DI."""
    try:
        tr1 = high - low
        tr2 = abs(high - close.shift())
        tr3 = abs(low - close.shift())
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(window=period).mean()
        up_move = high - high.shift()
        down_move = low.shift() - low
        plus_dm = up_move.where((up_move > down_move) & (up_move > 0), 0.0)
        minus_dm = down_move.where((down_move > up_move) & (down_move > 0), 0.0)
        plus_di = 100 * (plus_dm.rolling(window=period).mean() / atr)
        minus_di = 100 * (minus_dm.rolling(window=period).mean() / atr)
        return plus_di, minus_di
    except Exception:
        return pd.Series([None]), pd.Series([None])


def calc_macd(close, fast=12, slow=26, signal=9):
    """Calculate MACD line, signal line, and histogram."""
    try:
        ema_fast = close.ewm(span=fast, adjust=False).mean()
        ema_slow = close.ewm(span=slow, adjust=False).mean()
        macd_line = ema_fast - ema_slow
        signal_line = macd_line.ewm(span=signal, adjust=False).mean()
        histogram = macd_line - signal_line
        return macd_line, signal_line, histogram
    except Exception:
        s = pd.Series([None])
        return s, s, s


def calc_stochastic(high, low, close, k_period=14, d_period=3, smooth=3):
    """Calculate Stochastic %K and %D."""
    try:
        lowest_low = low.rolling(window=k_period).min()
        highest_high = high.rolling(window=k_period).max()
        fast_k = 100 * (close - lowest_low) / (highest_high - lowest_low)
        k = fast_k.rolling(window=smooth).mean()
        d = k.rolling(window=d_period).mean()
        return k, d
    except Exception:
        return pd.Series([None]), pd.Series([None])


def calc_bollinger(close, period=20, std_dev=2):
    """Calculate Bollinger Bands upper, middle, lower."""
    try:
        middle = close.rolling(window=period).mean()
        std = close.rolling(window=period).std()
        upper = middle + (std * std_dev)
        lower = middle - (std * std_dev)
        return upper, middle, lower
    except Exception:
        s = pd.Series([None])
        return s, s, s


def get_trend_label(close, ma200):
    """Determine trend based on price vs MA200."""
    if close is None or ma200 is None:
        return "N/A", "dv-white"
    if close > ma200 * 1.05:
        return "Bullish", "dv-green"
    elif close < ma200 * 0.95:
        return "Bearish", "dv-red"
    else:
        return "Sideways", "dv-yellow"


def get_rsi_label(rsi_val):
    if rsi_val is None:
        return "N/A", "N/A", "dv-white"
    rsi_val = round(rsi_val, 1)
    if rsi_val > 70:
        return f"{rsi_val}", "Overbought", "dv-red"
    elif rsi_val < 30:
        return f"{rsi_val}", "Oversold", "dv-green"
    else:
        return f"{rsi_val}", "Neutral", "dv-yellow"


def get_adx_label(adx_val):
    if adx_val is None:
        return "N/A", "N/A", "dv-white"
    adx_val = round(adx_val, 1)
    if adx_val > 25:
        return f"{adx_val}", "Strong", "dv-green"
    elif adx_val > 20:
        return f"{adx_val}", "Moderate", "dv-yellow"
    else:
        return f"{adx_val}", "Choppy", "dv-red"


def generate_verdict(mos, trend, rsi_val, points, price, fair_val):
    """Generate a professional verdict based on the data."""
    if mos is not None and mos > 20 and trend == "Bullish":
        verdict = "ACCUMULATE ON DIPS"
        desc = "Primary trend is bullish. Wait for a retrace to EMA20 or VWAP to enter. Don't chase green candles."
        border = "#4ade80"
    elif mos is not None and mos > 20 and trend != "Bearish":
        verdict = "BUY — UNDERVALUED"
        desc = "Stock is trading at a significant discount to fair value. Fundamentals are solid for accumulation."
        border = "#3b82f6"
    elif mos is not None and mos < 0:
        verdict = "OVERVALUED — AVOID"
        desc = "Price exceeds fair value. Wait for a correction before considering entry. Risk-reward is unfavorable."
        border = "#ef4444"
    elif trend == "Bearish":
        verdict = "WAIT — DOWNTREND"
        desc = "Primary trend is bearish. Do not catch a falling knife. Wait for trend reversal confirmation."
        border = "#f59e0b"
    else:
        verdict = "HOLD — NEUTRAL"
        desc = "Mixed signals. Monitor price action near key support/resistance for clearer direction."
        border = "#64748b"
    return verdict, desc, border


# ─── Data Fetching ────────────────────────────────────────────────────
def fetch_screener_data(ticker_list: list[str]) -> tuple[pd.DataFrame, dict]:
    """Returns (display_df, raw_info_dict)."""
    rows = []
    info_store = {}
    progress = st.progress(0, text="Initializing…")

    for idx, ticker in enumerate(ticker_list):
        progress.progress(
            (idx + 1) / len(ticker_list),
            text=f"Fetching {ticker} ({idx + 1}/{len(ticker_list)})…",
        )
        try:
            tk = yf.Ticker(ticker)
            info = tk.info
            if not info:
                continue

            price = _safe(info.get("currentPrice") or info.get("regularMarketPrice"))
            fair_val = _safe(info.get("targetMeanPrice"))
            sector = info.get("sector", "")

            mos_raw = _mos_val(price, fair_val)
            per_raw = _safe(info.get("trailingPE"))
            pbv_raw = _safe(info.get("priceToBook"))
            roe_raw = _safe(info.get("returnOnEquity"))
            roe_pct = roe_raw * 100 if roe_raw is not None else None
            peg_raw = _safe(info.get("pegRatio"))
            der_raw = _der_val(info)
            npm_raw = _safe(info.get("profitMargins"))
            npm_pct = npm_raw * 100 if npm_raw is not None else None
            
            # 🛠️ FIX 1: Kalkulasi Manual Dividend Yield
            div_rate = _safe(info.get("dividendRate") or info.get("trailingAnnualDividendRate"))
            if div_rate is not None and price is not None and price > 0:
                div_yield_raw = div_rate / price
            else:
                div_yield_raw = _safe(info.get("dividendYield") or info.get("trailingAnnualDividendYield"))
            
            div_yield_pct = div_yield_raw * 100 if div_yield_raw is not None else None

            roic_raw = _safe(info.get("returnOnAssets"))
            gpm_raw = _safe(info.get("grossMargins"))
            payout_raw = _safe(info.get("payoutRatio"))
            ev_ebitda_raw = _safe(info.get("enterpriseToEbitda"))

            # 🛠️ FIX 2: Membersihkan rasio yang tidak relevan untuk Sektor Bank
            if sector == "Financial Services":
                gpm_raw = None
                ev_ebitda_raw = None
                der_raw = None

            raw_vals = {
                "MOS (%)": mos_raw,
                "PER": per_raw,
                "PBV": pbv_raw,
                "ROE (%)": roe_pct,
                "PEG": peg_raw,
                "DER": der_raw,
                "NPM (%)": npm_pct,
                "DIV YIELD (%)": div_yield_pct,
            }
            points = _compute_points(raw_vals)

            # Store raw info for detail card
            code = ticker.replace(".JK", "")
            info_store[code] = {
                "info": info,
                "price": price,
                "fair_val": fair_val,
                "mos": mos_raw,
                "per": per_raw,
                "pbv": pbv_raw,
                "roe": roe_raw,
                "roe_pct": roe_pct,
                "peg": peg_raw,
                "der": der_raw,
                "npm": npm_raw,
                "npm_pct": npm_pct,
                "div_yield": div_yield_raw,
                "div_yield_pct": div_yield_pct,
                "roic": roic_raw,
                "gpm": gpm_raw,
                "payout": payout_raw,
                "ev_ebitda": ev_ebitda_raw,
                "points": points,
                "sector": sector,
                "industry": info.get("industry", ""),
            }

            vibe = _get_vibe(roe_pct, per_raw, points)

            rows.append({
                "VIBE": vibe,
                "POINT": points,
                "TICKER": code,
                "PRICE": _price(price),
                "FAIR VAL": _price(fair_val),
                "MOS (%)": _mos_fmt(mos_raw),
                "PBV": _ratio(pbv_raw),
                "PER": _ratio(per_raw),
                "ROE (%)": _pct_raw(roe_pct),
                "DIV YIELD (%)": _pct_raw(div_yield_pct),
                "GPM (%)": _pct_raw(gpm_raw * 100 if gpm_raw else None),
                "NPM (%)": _pct_raw(npm_pct),
                "ROIC (%)": _pct_raw(roic_raw * 100 if roic_raw else None),
                "PAYOUT (%)": _pct_raw(payout_raw * 100 if payout_raw else None),
                "DER": _ratio(der_raw),
                "PEG": _ratio(peg_raw),
                "EV/EBITDA": _ratio(ev_ebitda_raw),
                "ICR": "N/A",
                "NETDEBT/EB": "N/A",
            })

        except Exception as e:
            st.toast(f"⚠️ Skipped {ticker}: {e}", icon="⚠️")
            continue

    progress.empty()
    return pd.DataFrame(rows), info_store

# ─── Technical Data Fetching ──────────────────────────────────────────
TECH_SCORED_COLS = ["MA200", "CROSS", "RSI", "MACD", "VOL%", "STOCH", "ADX", "BB"]

def fetch_technical_data(ticker_list: list[str]) -> tuple[pd.DataFrame, dict]:
    """Fetch 1yr history and calculate 8 technical indicators with scoring."""
    rows = []
    tech_store = {}
    progress = st.progress(0, text="Initializing technical analysis…")

    for idx, ticker in enumerate(ticker_list):
        progress.progress(
            (idx + 1) / len(ticker_list),
            text=f"Analyzing {ticker} ({idx + 1}/{len(ticker_list)})…",
        )
        try:
            tk = yf.Ticker(ticker)
            hist = tk.history(period="1y")
            if hist.empty or len(hist) < 30:
                continue

            code = ticker.replace(".JK", "")
            close = hist["Close"]
            high = hist["High"]
            low = hist["Low"]
            volume = hist["Volume"]
            last_close = close.iloc[-1]
            prev_close = close.iloc[-2] if len(close) > 1 else last_close

            score = 0

            # 1. MA-200
            ma200_val = close.rolling(200).mean().iloc[-1] if len(close) >= 200 else close.rolling(min(len(close), 50)).mean().iloc[-1]
            ma200_green = last_close >= ma200_val
            if ma200_green:
                score += 1

            # 2. Golden/Death Cross (MA20 vs MA50)
            ma20 = close.rolling(20).mean().iloc[-1]
            ma50 = close.rolling(50).mean().iloc[-1] if len(close) >= 50 else ma20
            cross_green = ma20 > ma50
            cross_sig = "Golden" if cross_green else "Death"
            if cross_green:
                score += 1

            # 3. RSI (14)
            rsi_series = calc_rsi(close)
            rsi_val = round(rsi_series.iloc[-1], 1) if pd.notna(rsi_series.iloc[-1]) else None
            rsi_green = rsi_val is not None and rsi_val < 30
            rsi_red = rsi_val is not None and rsi_val > 70
            if rsi_green:
                score += 1

            # 4. MACD
            macd_l, sig_l, hist_l = calc_macd(close)
            macd_last = macd_l.iloc[-1] if pd.notna(macd_l.iloc[-1]) else None
            sig_last = sig_l.iloc[-1] if pd.notna(sig_l.iloc[-1]) else None
            hist_last = hist_l.iloc[-1] if pd.notna(hist_l.iloc[-1]) else None
            if macd_last is not None and sig_last is not None and hist_last is not None:
                macd_green = macd_last > sig_last and hist_last > 0
                macd_sig = "Bullish" if macd_green else "Bearish"
                if macd_green:
                    score += 1
            else:
                macd_sig = "N/A"
                macd_green = False

            # 5. Volume vs VMA-20
            vol_avg = volume.tail(20).mean()
            vol_last = volume.iloc[-1]
            vol_ratio = (vol_last / vol_avg * 100) if vol_avg > 0 else 0
            price_up = last_close > prev_close
            vol_green = vol_ratio > 150 and price_up
            vol_red = vol_ratio > 150 and not price_up
            if vol_green:
                score += 1

            # 6. Stochastic (14,3,3)
            k_series, d_series = calc_stochastic(high, low, close)
            k_val = round(k_series.iloc[-1], 1) if pd.notna(k_series.iloc[-1]) else None
            d_val = round(d_series.iloc[-1], 1) if pd.notna(d_series.iloc[-1]) else None
            stoch_green = k_val is not None and d_val is not None and k_val < 20 and k_val > d_val
            stoch_red = k_val is not None and d_val is not None and k_val > 80 and k_val < d_val
            if stoch_green:
                score += 1

            # 7. ADX + DMI
            adx_series = calc_adx(high, low, close)
            adx_val = round(adx_series.iloc[-1], 1) if pd.notna(adx_series.iloc[-1]) else None
            plus_di, minus_di = calc_dmi(high, low, close)
            pdi_val = round(plus_di.iloc[-1], 1) if pd.notna(plus_di.iloc[-1]) else None
            mdi_val = round(minus_di.iloc[-1], 1) if pd.notna(minus_di.iloc[-1]) else None
            adx_green = adx_val is not None and pdi_val is not None and mdi_val is not None and adx_val > 25 and pdi_val > mdi_val
            adx_red = adx_val is not None and pdi_val is not None and mdi_val is not None and adx_val > 25 and mdi_val > pdi_val
            if adx_green:
                score += 1

            # 8. Bollinger Bands (20,2)
            bb_upper, bb_mid, bb_lower = calc_bollinger(close)
            bb_u = bb_upper.iloc[-1] if pd.notna(bb_upper.iloc[-1]) else None
            bb_l = bb_lower.iloc[-1] if pd.notna(bb_lower.iloc[-1]) else None
            if bb_l is not None and bb_u is not None:
                if last_close <= bb_l:
                    bb_sig = "Lower"
                    score += 1
                elif last_close >= bb_u:
                    bb_sig = "Upper"
                else:
                    bb_sig = "Mid"
            else:
                bb_sig = "N/A"

            # 9. ATR (14) - For Risk Management
            tr1 = high - low
            tr2 = abs(high - close.shift())
            tr3 = abs(low - close.shift())
            tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
            atr_val = tr.rolling(14).mean().iloc[-1] if len(tr) >= 14 else None

            # 10. VWAP (20-day approx) - For Smart Money Flow
            typical_price = (high + low + close) / 3
            cum_vol = volume.tail(20).cumsum()
            cum_tp_vol = (typical_price.tail(20) * volume.tail(20)).cumsum()
            vwap_val = (cum_tp_vol.iloc[-1] / cum_vol.iloc[-1]) if cum_vol.iloc[-1] > 0 else last_close

            # Store raw data for detail card
            tech_store[code] = {
                "price": last_close, "score": score,
                "ma200": ma200_val, "ma200_green": ma200_green,
                "ma20": ma20, "ma50": ma50, "cross": cross_sig, "cross_green": cross_green,
                "rsi": rsi_val, "rsi_green": rsi_green, "rsi_red": rsi_red,
                "macd_sig": macd_sig, "macd_green": macd_green,
                "macd_val": macd_last, "macd_signal": sig_last, "macd_hist": hist_last,
                "vol_ratio": vol_ratio, "vol_avg": vol_avg, "vol_last": vol_last,
                "vol_green": vol_green, "vol_red": vol_red, "price_up": price_up,
                "k_val": k_val, "d_val": d_val, "stoch_green": stoch_green, "stoch_red": stoch_red,
                "adx": adx_val, "pdi": pdi_val, "mdi": mdi_val, "adx_green": adx_green, "adx_red": adx_red,
                "bb_sig": bb_sig, "bb_upper": bb_u, "bb_lower": bb_l,
                "bb_mid": bb_mid.iloc[-1] if bb_mid is not None and len(bb_mid) > 0 and pd.notna(bb_mid.iloc[-1]) else None,
                "atr": atr_val,
                "vwap": vwap_val
            }

            rows.append({
                "SCORE": score,
                "TICKER": code,
                "PRICE": _price(last_close),
                "MA200": _price(ma200_val),
                "CROSS": cross_sig,
                "RSI": f"{rsi_val:.1f}" if rsi_val is not None else "N/A",
                "MACD": macd_sig,
                "VOL%": f"{vol_ratio:.0f}%",
                "STOCH": f"{k_val:.1f}" if k_val is not None else "N/A",
                "ADX": f"{adx_val:.1f}" if adx_val is not None else "N/A",
                "BB": bb_sig,
                "_ma200_green": 1 if ma200_green else 0,
                "_cross_green": 1 if cross_green else 0,
                "_rsi_green": 1 if rsi_green else 0,
                "_rsi_red": 1 if rsi_red else 0,
                "_macd_green": 1 if macd_green else 0,
                "_vol_green": 1 if vol_green else 0,
                "_vol_red": 1 if vol_red else 0,
                "_stoch_green": 1 if stoch_green else 0,
                "_stoch_red": 1 if stoch_red else 0,
                "_adx_green": 1 if adx_green else 0,
                "_adx_red": 1 if adx_red else 0,
                "_bb_green": 1 if bb_sig == "Lower" else 0,
                "_bb_red": 1 if bb_sig == "Upper" else 0,
            })

        except Exception as e:
            st.toast(f"⚠️ Tech skip {ticker}: {e}", icon="⚠️")
            continue

    progress.empty()
    return pd.DataFrame(rows), tech_store


# ─── Pro Technical Data Fetching ─────────────────────────────────────
def fetch_pro_technical(ticker_list: list[str]) -> pd.DataFrame:
    """Fetch institutional-grade technical indicators."""
    rows = []
    progress = st.progress(0, text="Initializing Pro Technical Analysis…")

    for idx, ticker in enumerate(ticker_list):
        progress.progress(
            (idx + 1) / len(ticker_list),
            text=f"Pro Analysis {ticker} ({idx + 1}/{len(ticker_list)})…",
        )
        try:
            tk = yf.Ticker(ticker)
            hist = tk.history(period="1y")
            if hist.empty or len(hist) < 30:
                continue

            code = ticker.replace(".JK", "")
            close = hist["Close"]
            high = hist["High"]
            low = hist["Low"]
            volume = hist["Volume"]
            last_close = close.iloc[-1]

            # EMA 20 / 50 / 200
            ema20 = close.ewm(span=20, adjust=False).mean().iloc[-1]
            ema50 = close.ewm(span=50, adjust=False).mean().iloc[-1]
            ema200 = close.ewm(span=200, adjust=False).mean().iloc[-1] if len(close) >= 200 else close.ewm(span=min(len(close), 50), adjust=False).mean().iloc[-1]

            # VWAP (rolling 20-day approx)
            typical_price = (high + low + close) / 3
            cum_vol = volume.tail(20).cumsum()
            cum_tp_vol = (typical_price.tail(20) * volume.tail(20)).cumsum()
            vwap = (cum_tp_vol.iloc[-1] / cum_vol.iloc[-1]) if cum_vol.iloc[-1] > 0 else last_close

            # Volume Profile (Bid/Ask level)
            vol_avg_20 = volume.tail(20).mean()
            vol_last = volume.iloc[-1]
            prev_close = close.iloc[-2] if len(close) > 1 else last_close
            if vol_last > vol_avg_20 and last_close > prev_close:
                vol_profile = "Bid"
            elif vol_last > vol_avg_20 and last_close < prev_close:
                vol_profile = "Ask"
            else:
                vol_profile = "Neutral"

            # ADX
            adx_series = calc_adx(high, low, close)
            adx_val = round(adx_series.iloc[-1], 1) if pd.notna(adx_series.iloc[-1]) else None

            # MACD Histogram
            macd_l, sig_l, hist_l = calc_macd(close)
            macd_hist_val = round(hist_l.iloc[-1], 1) if pd.notna(hist_l.iloc[-1]) else None
            prev_macd_hist = round(hist_l.iloc[-2], 1) if len(hist_l) > 1 and pd.notna(hist_l.iloc[-2]) else None
            if macd_hist_val is not None and prev_macd_hist is not None:
                macd_trend = "↑" if macd_hist_val > prev_macd_hist else "↓"
            else:
                macd_trend = ""

            # Stochastic K/D
            k_s, d_s = calc_stochastic(high, low, close)
            k_val = round(k_s.iloc[-1], 0) if pd.notna(k_s.iloc[-1]) else None
            d_val = round(d_s.iloc[-1], 0) if pd.notna(d_s.iloc[-1]) else None

            # ATR (14)
            tr1 = high - low
            tr2 = abs(high - close.shift())
            tr3 = abs(low - close.shift())
            tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
            atr_val = round(tr.rolling(14).mean().iloc[-1], 0) if len(tr) >= 14 else None

            # Bollinger Bands Squeeze
            bb_upper, bb_mid, bb_lower = calc_bollinger(close)
            if bb_upper is not None and bb_lower is not None and pd.notna(bb_upper.iloc[-1]) and pd.notna(bb_lower.iloc[-1]):
                bb_width = round(bb_upper.iloc[-1] - bb_lower.iloc[-1], 0)
                bb_width_prev = round(bb_upper.iloc[-5] - bb_lower.iloc[-5], 0) if len(bb_upper) > 5 else bb_width
                bb_squeeze = bb_width
            else:
                bb_squeeze = None

            # Scoring (0-10)
            score = 0
            # 1. EMA alignment (EMA20 > EMA50 > EMA200)
            if ema20 > ema50 > ema200: score += 2
            elif ema20 > ema50: score += 1
            # 2. Price vs VWAP
            if last_close > vwap: score += 1
            # 3. Vol Profile Bid
            if vol_profile == "Bid": score += 1
            # 4. ADX strong trend up
            plus_di, minus_di = calc_dmi(high, low, close)
            pdi_val = plus_di.iloc[-1] if pd.notna(plus_di.iloc[-1]) else 0
            mdi_val = minus_di.iloc[-1] if pd.notna(minus_di.iloc[-1]) else 0
            if adx_val is not None and adx_val > 25 and pdi_val > mdi_val: score += 1
            # 5. MACD Hist positive & rising
            if macd_hist_val is not None and macd_hist_val > 0: score += 1
            if macd_hist_val is not None and prev_macd_hist is not None and macd_hist_val > prev_macd_hist: score += 1
            # 6. Stoch not overbought
            if k_val is not None and k_val < 80: score += 1
            # 7. BB not at upper (room to run)
            if bb_squeeze is not None and bb_upper is not None and last_close < bb_upper.iloc[-1]: score += 1
            # 8. Price above EMA20 (short term bullish)
            if last_close > ema20: score += 1

            rows.append({
                "POINT": score,
                "TICKER": code,
                "PRICE": _price(last_close),
                "EMA 20": _price(ema20),
                "EMA 50": _price(ema50),
                "EMA 200": _price(ema200),
                "VWAP": _price(vwap),
                "VOL PROFILE": vol_profile,
                "ADX": f"{adx_val}" if adx_val is not None else "N/A",
                "MACD HIST": f"{macd_hist_val:+.1f} {macd_trend}" if macd_hist_val is not None else "N/A",
                "STOCH K/D": f"{int(k_val)} / {int(d_val)}" if k_val is not None else "N/A",
                "ATR": f"{int(atr_val)}" if atr_val is not None else "N/A",
                "BB SQUEEZE": f"{int(bb_squeeze)}" if bb_squeeze is not None else "N/A",
                # hidden cols for coloring
                "_ema_aligned": 1 if ema20 > ema50 > ema200 else 0,
                "_vwap_green": 1 if last_close > vwap else 0,
                "_vol_bid": 1 if vol_profile == "Bid" else 0,
                "_vol_ask": 1 if vol_profile == "Ask" else 0,
                "_adx_strong": 1 if (adx_val is not None and adx_val > 25) else 0,
                "_macd_pos": 1 if (macd_hist_val is not None and macd_hist_val > 0) else 0,
                "_macd_neg": 1 if (macd_hist_val is not None and macd_hist_val < 0) else 0,
                "_stoch_over": 1 if (k_val is not None and k_val > 80) else 0,
                "_stoch_under": 1 if (k_val is not None and k_val < 20) else 0,
            })

        except Exception as e:
            st.toast(f"⚠️ Pro skip {ticker}: {e}", icon="⚠️")
            continue

    progress.empty()
    return pd.DataFrame(rows)


def style_pro_dataframe(df: pd.DataFrame):
    """Color-code the Pro Technical table."""
    green_css = "background-color: rgba(74, 222, 128, 0.22); color: #4ade80; font-weight: 600;"
    red_css = "background-color: rgba(248, 113, 113, 0.22); color: #f87171; font-weight: 600;"
    yellow_css = "background-color: rgba(253, 224, 71, 0.15); color: #fde047; font-weight: 600;"

    def _apply(row):
        styles = []
        for col in row.index:
            if col.startswith("_"):
                styles.append("display:none;")
            elif col == "POINT":
                styles.append(_color_point(row[col]))
            elif col == "VOL PROFILE":
                if row.get("_vol_bid") == 1: styles.append(green_css)
                elif row.get("_vol_ask") == 1: styles.append(red_css)
                else: styles.append(yellow_css)
            elif col == "MACD HIST":
                if row.get("_macd_pos") == 1: styles.append(green_css)
                elif row.get("_macd_neg") == 1: styles.append(red_css)
                else: styles.append("")
            elif col == "STOCH K/D":
                if row.get("_stoch_under") == 1: styles.append(green_css)
                elif row.get("_stoch_over") == 1: styles.append(red_css)
                else: styles.append("")
            elif col == "ADX":
                styles.append(green_css if row.get("_adx_strong") == 1 else "")
            elif col in ("EMA 20", "EMA 50", "EMA 200"):
                styles.append(green_css if row.get("_ema_aligned") == 1 else "")
            elif col == "VWAP":
                styles.append(green_css if row.get("_vwap_green") == 1 else red_css if row.get("_vwap_green") == 0 else "")
            else:
                styles.append("")
        return styles

    return df.style.apply(_apply, axis=1)


# ─── Tech Table Color-Coding ─────────────────────────────────────────
def style_tech_dataframe(df: pd.DataFrame):
    """Apply green/red coloring to the technical table."""
    green_css = "background-color: rgba(74, 222, 128, 0.22); color: #4ade80; font-weight: 600;"
    red_css = "background-color: rgba(248, 113, 113, 0.22); color: #f87171; font-weight: 600;"

    color_map = {
        "MA200": ("_ma200_green", None),
        "CROSS": ("_cross_green", None),
        "RSI":   ("_rsi_green", "_rsi_red"),
        "MACD":  ("_macd_green", None),
        "VOL%":  ("_vol_green", "_vol_red"),
        "STOCH": ("_stoch_green", "_stoch_red"),
        "ADX":   ("_adx_green", "_adx_red"),
        "BB":    ("_bb_green", "_bb_red"),
    }

    def _apply(row):
        styles = []
        for col_name in row.index:
            if col_name.startswith("_"):
                styles.append("display:none;")
            elif col_name == "SCORE":
                styles.append(_color_point(row[col_name]))
            elif col_name in color_map:
                g_key, r_key = color_map[col_name]
                if g_key and row.get(g_key) == 1:
                    styles.append(green_css)
                elif r_key and row.get(r_key) == 1:
                    styles.append(red_css)
                elif col_name in ("MA200", "CROSS", "MACD") and g_key and row.get(g_key) == 0:
                    styles.append(red_css)
                else:
                    styles.append("")
            else:
                styles.append("")
        return styles

    return df.style.apply(_apply, axis=1)



def _color_cell(val, col: str) -> str:
    if col not in THRESHOLDS or val == "N/A":
        return ""
    try:
        num = float(str(val).replace("%", "").replace("x", "").replace(",", ""))
    except (ValueError, TypeError):
        return ""
    th = THRESHOLDS[col]
    if th["green"](num):
        return "background-color: rgba(74, 222, 128, 0.22); color: #4ade80; font-weight: 600;"
    elif th["red"](num):
        return "background-color: rgba(248, 113, 113, 0.22); color: #f87171; font-weight: 600;"
    return ""


def _color_point(val) -> str:
    try:
        v = int(val)
    except (ValueError, TypeError):
        return ""
    if v >= 6:
        return "background-color: rgba(74, 222, 128, 0.30); color: #22c55e; font-weight: 800; font-size: 1.05em;"
    elif v >= 4:
        return "background-color: rgba(250, 204, 21, 0.22); color: #facc15; font-weight: 700;"
    elif v >= 2:
        return "background-color: rgba(251, 146, 60, 0.22); color: #fb923c; font-weight: 600;"
    else:
        return "background-color: rgba(248, 113, 113, 0.22); color: #f87171; font-weight: 600;"


def _color_vibe(val) -> str:
    if "PROFESSIONAL" in val:
        return "background-color: rgba(37, 99, 235, 0.25); color: #60a5fa; font-weight: 800;"
    if "TRAP" in val:
        return "background-color: rgba(239, 68, 68, 0.25); color: #f87171; font-weight: 800;"
    if "QUALITY" in val:
        return "background-color: rgba(168, 85, 247, 0.25); color: #c084fc; font-weight: 700;"
    if "PICK" in val:
        return "background-color: rgba(34, 197, 94, 0.2); color: #4ade80; font-weight: 600;"
    return "color: rgba(255,255,255,0.4);"


# ── CSV-aware: Technical styling (tidak butuh _* columns) ──────────────
def _style_tech_from_csv(df: pd.DataFrame):
    """Color-code technical table langsung dari nilai string kolom CSV."""
    GRN = "background-color:rgba(74,222,128,0.22);color:#4ade80;font-weight:600;"
    RED = "background-color:rgba(248,113,113,0.22);color:#f87171;font-weight:600;"
    YEL = "background-color:rgba(253,224,71,0.15);color:#fde047;font-weight:600;"

    def _apply(row):
        styles = []
        for col in row.index:
            v = str(row[col]).strip()
            if col == "SCORE":
                styles.append(_color_point(row[col]))
            elif col == "MA200":
                # MA200 value = numeric price; price > ma200 = green
                try:
                    price = float(str(row.get("PRICE", "0")).replace(",", ""))
                    ma    = float(v.replace(",", ""))
                    styles.append(GRN if price >= ma else RED)
                except Exception:
                    styles.append("")
            elif col == "CROSS":
                styles.append(GRN if v == "Golden" else RED)
            elif col == "RSI":
                try:
                    r = float(v)
                    styles.append(GRN if r < 30 else (RED if r > 70 else YEL))
                except Exception:
                    styles.append("")
            elif col == "MACD":
                styles.append(GRN if v == "Bullish" else RED)
            elif col == "VOL%":
                try:
                    pct = float(v.replace("%", "").replace(",", ""))
                    styles.append(GRN if pct > 150 else (YEL if pct > 80 else ""))
                except Exception:
                    styles.append("")
            elif col == "STOCH":
                try:
                    k = float(v.split("/")[0].strip())
                    styles.append(GRN if k < 20 else (RED if k > 80 else YEL))
                except Exception:
                    styles.append("")
            elif col == "ADX":
                try:
                    styles.append(GRN if float(v) > 25 else "")
                except Exception:
                    styles.append("")
            elif col == "BB":
                styles.append(GRN if v == "Lower" else (RED if v == "Upper" else YEL))
            else:
                styles.append("")
        return styles

    return df.style.apply(_apply, axis=1)


# ── CSV-aware: Pro Technical styling (tidak butuh _* columns) ──────────
def _style_pro_from_csv(df: pd.DataFrame):
    """Color-code pro_technical table langsung dari nilai string kolom CSV."""
    GRN = "background-color:rgba(74,222,128,0.22);color:#4ade80;font-weight:600;"
    RED = "background-color:rgba(248,113,113,0.22);color:#f87171;font-weight:600;"
    YEL = "background-color:rgba(253,224,71,0.15);color:#fde047;font-weight:600;"

    def _apply(row):
        styles = []
        price_str = str(row.get("PRICE", "0")).replace(",", "")
        try:
            price = float(price_str)
        except Exception:
            price = 0
        for col in row.index:
            v = str(row[col]).strip()
            if col == "POINT":
                styles.append(_color_point(row[col]))
            elif col in ("EMA 20", "EMA 50", "EMA 200"):
                try:
                    ema = float(v.replace(",", ""))
                    styles.append(GRN if price > ema else RED)
                except Exception:
                    styles.append("")
            elif col == "VWAP":
                try:
                    vwap = float(v.replace(",", ""))
                    styles.append(GRN if price > vwap else RED)
                except Exception:
                    styles.append("")
            elif col == "VOL PROFILE":
                styles.append(GRN if v == "Bid" else (RED if v == "Ask" else YEL))
            elif col == "ADX":
                try:
                    styles.append(GRN if float(v) > 25 else "")
                except Exception:
                    styles.append("")
            elif col == "MACD HIST":
                styles.append(GRN if v.startswith("+") else (RED if v.startswith("-") else ""))
            elif col == "STOCH K/D":
                try:
                    k = float(v.split("/")[0].strip())
                    styles.append(GRN if k < 20 else (RED if k > 80 else YEL))
                except Exception:
                    styles.append("")
            else:
                styles.append("")
        return styles

    return df.style.apply(_apply, axis=1)


def style_dataframe(df: pd.DataFrame):
    def _apply_styles(row):
        styles = []
        for col_name in row.index:
            if col_name == "VIBE":
                styles.append(_color_vibe(str(row[col_name])))
            elif col_name == "POINT":
                styles.append(_color_point(row[col_name]))
            elif col_name in THRESHOLDS:
                styles.append(_color_cell(row[col_name], col_name))
            else:
                styles.append("")
        return styles
    return df.style.apply(_apply_styles, axis=1)


# ─── Detail Card Renderer ────────────────────────────────────────────
def render_detail_card(code: str, data: dict):
    """Fetch technical data and render the professional detail card."""
    info = data["info"]
    price = data["price"]
    fair_val = data["fair_val"]
    mos = data["mos"]
    points = data["points"]
    sector = data.get("sector") or data.get("industry") or "N/A"

    # Fetch historical data for technicals
    with st.spinner(f"Loading {code}.JK detail…"):
        try:
            hist = yf.Ticker(f"{code}.JK").history(period="1y")
        except Exception:
            hist = pd.DataFrame()

    # Calculate technicals
    ma200 = None
    rsi_val = None
    adx_val = None
    vwap_val = None
    support = None

    if not hist.empty and len(hist) > 20:
        close = hist["Close"]
        high = hist["High"]
        low = hist["Low"]
        volume = hist["Volume"]

        if len(close) >= 200:
            ma200 = close.rolling(200).mean().iloc[-1]
        elif len(close) >= 50:
            ma200 = close.rolling(50).mean().iloc[-1]

        rsi_series = calc_rsi(close)
        rsi_val = rsi_series.iloc[-1] if not rsi_series.empty and pd.notna(rsi_series.iloc[-1]) else None

        adx_series = calc_adx(high, low, close)
        adx_val = adx_series.iloc[-1] if not adx_series.empty and pd.notna(adx_series.iloc[-1]) else None

        tp = (high + low + close) / 3
        cum_vol = volume.cumsum()
        cum_tp_vol = (tp * volume).cumsum()
        vwap_series = cum_tp_vol / cum_vol
        vwap_val = vwap_series.iloc[-1] if not vwap_series.empty else None

        recent = hist.tail(20)
        support = recent["Low"].min()

    # Trend
    trend_label, trend_class = get_trend_label(price, ma200)
    rsi_str, rsi_desc, rsi_class = get_rsi_label(rsi_val)
    adx_str, adx_desc, adx_class = get_adx_label(adx_val)

    # VWAP vs Price
    if price and vwap_val:
        vwap_label, vwap_class = ("Above", "dv-green") if price > vwap_val else ("Below", "dv-red")
    else:
        vwap_label, vwap_class = "N/A", "dv-white"

    # Volume profile
    vol_label, vol_class = "N/A", "dv-white"
    avg_vol_str = "N/A"
    if not hist.empty and len(hist) > 20:
        vol_today = hist["Volume"].iloc[-1]
        vol_avg = hist["Volume"].tail(20).mean()
        avg_vol_str = _price(vol_avg)
        if vol_today > vol_avg * 1.5:
            vol_label, vol_class = "High", "dv-green"
        elif vol_today < vol_avg * 0.5:
            vol_label, vol_class = "Low", "dv-red"
        else:
            vol_label, vol_class = "Normal", "dv-yellow"

    # Verdict
    verdict, verdict_desc, verdict_border = generate_verdict(mos, trend_label, rsi_val, points, price, fair_val)

    # Badges
    badges_html = ""
    if trend_label == "Bullish":
        badges_html += '<span class="badge badge-green">BULLISH TREND</span>'
    elif trend_label == "Bearish":
        badges_html += '<span class="badge badge-red">BEARISH TREND</span>'
    else:
        badges_html += '<span class="badge badge-yellow">SIDEWAYS</span>'
    if points >= 6:
        badges_html += '<span class="badge badge-purple">HIGH QUALITY</span>'
    if mos is not None and mos > 20:
        badges_html += '<span class="badge badge-blue">UNDERVALUED</span>'
    elif mos is not None and mos < 0:
        badges_html += '<span class="badge badge-red">OVERVALUED</span>'

    # Execution plan
    if price:
        sl_price = round(price * 0.975, 0)
        sl_pct = -2.5
        tp_price = fair_val if fair_val else round(price * 1.15, 0)
        tp_pct = ((tp_price - price) / price * 100) if tp_price else 0
        buy_price = price
        support_str = f"Support Area: {_price(support)}" if support else ""
    else:
        sl_price = tp_price = buy_price = 0
        sl_pct = tp_pct = 0
        support_str = ""

    risk = abs(buy_price - sl_price) if buy_price and sl_price else 1
    reward = abs(tp_price - buy_price) if tp_price and buy_price else 0
    rrr = f"1:{reward/risk:.1f}" if risk > 0 else "N/A"

    pbv_str = _ratio(data.get("pbv"))
    roe_str = f'{data["roe_pct"]:.1f}%' if data.get("roe_pct") is not None else "N/A"
    mos_str = f'{mos:.1f}%' if mos is not None else "N/A"
    mos_color = "dv-green" if mos and mos > 0 else "dv-red" if mos and mos < 0 else "dv-white"
    upside_sign = "+" if tp_pct > 0 else ""

    pro_tip_text = (
        "Since the major trend is UP, look to buy near Support or EMA20. Do not short this stock."
        if trend_label == "Bullish"
        else "Since the trend is DOWN or SIDEWAYS, wait for a confirmed reversal pattern before entering. Preserve capital."
        if trend_label == "Bearish"
        else "Mixed trend — use smaller position size and tighter stops. Focus on stocks with clearer directional bias."
    )

    # ── BLOCK 1: Header + Badges ──
    st.markdown(f"""<div class="detail-card">
<div class="detail-top">
<div class="detail-ticker-icon">{code[:2]}</div>
<div class="detail-ticker-info">
<h2>{code} <span class="price-tag">{_price(price)}</span> <span class="currency">IDR</span></h2>
<div class="sector-label">{sector}</div>
<div class="detail-badges">{badges_html}</div>
</div>
</div>""", unsafe_allow_html=True)

    # ── BLOCK 2: Verdict ──
    st.markdown(f"""<div class="verdict-box" style="border-left-color: {verdict_border};">
<h4>⚡ Professional Verdict: {verdict}</h4>
<p>{verdict_desc}</p>
<div class="verdict-meta">
<span>RRR: <b>{rrr}</b></span>
<span>Upside: <b>{upside_sign}{tp_pct:.1f}%</b></span>
<span>Quality Score: <b>{points}/8</b></span>
</div>
</div>""", unsafe_allow_html=True)

    # ── BLOCK 3: Three Sections ──
    st.markdown(f"""<div class="detail-sections">
<div class="detail-section sec-blue">
<h5>👥 Smart Money Flow</h5>
<div class="detail-row"><span class="dl">vs VWAP</span><span class="dv {vwap_class}">{vwap_label}</span></div>
<div class="detail-row"><span class="dl">Volume Profile</span><span class="dv {vol_class}">{vol_label}</span></div>
<div class="detail-row"><span class="dl">20D Avg Vol</span><span class="dv dv-white">{avg_vol_str}</span></div>
</div>
<div class="detail-section sec-green">
<h5>📊 Market Structure</h5>
<div class="detail-row"><span class="dl">Trend (MA200)</span><span class="dv {trend_class}">{trend_label}</span></div>
<div class="detail-row"><span class="dl">Momentum (RSI)</span><span class="dv {rsi_class}">{rsi_str} ({rsi_desc})</span></div>
<div class="detail-row"><span class="dl">Trend Strength (ADX)</span><span class="dv {adx_class}">{adx_str} ({adx_desc})</span></div>
</div>
<div class="detail-section sec-purple">
<h5>💰 Valuation Safety</h5>
<div class="detail-row"><span class="dl">Fair Value</span><span class="dv dv-white">Rp {_price(fair_val)}</span></div>
<div class="detail-row"><span class="dl">MOS (Diskon)</span><span class="dv {mos_color}">{mos_str}</span></div>
<div class="detail-row"><span class="dl">PBV / ROE</span><span class="dv dv-white">{pbv_str} / {roe_str}</span></div>
</div>
</div>""", unsafe_allow_html=True)

    # ── BLOCK 4: Execution Plan ──
    st.markdown(f"""<div class="exec-plan">
<h5>🎯 Professional Execution Plan</h5>
<div class="exec-cards">
<div class="exec-card exec-sl">
<div class="exec-label">Invalidation Level (SL)</div>
<div class="exec-price">Rp {_price(sl_price)}</div>
<div class="exec-sub">{sl_pct:.1f}% Risk</div>
</div>
<div class="exec-card exec-buy">
<div class="exec-label">Buy Zone</div>
<div class="exec-price">Rp {_price(buy_price)}</div>
<div class="exec-sub">{support_str}</div>
</div>
<div class="exec-card exec-tp">
<div class="exec-label">Primary Target (TP)</div>
<div class="exec-price">Rp {_price(tp_price)}</div>
<div class="exec-sub">+{tp_pct:.1f}% Potential</div>
</div>
</div>
</div>""", unsafe_allow_html=True)

    # ── BLOCK 5: Pro Tip + Close card ──
    st.markdown(f"""<div class="pro-tip">
<b>Pro Tip:</b> {pro_tip_text}
</div>
</div>""", unsafe_allow_html=True)


# ─── Technical Detail Card ────────────────────────────────────────────
def render_tech_detail_card(ticker: str, d: dict):
    """Render a professional technical analysis detail card."""
    score = d["score"]
    price = d["price"]

    # Build indicator rows with scoring
    indicators = [
        ("📈", "MA-200", f"Rp {_price(d['ma200'])}", "Price ≥ MA200 → Tren Naik" if d["ma200_green"] else "Price < MA200 → Tren Turun", d["ma200_green"], not d["ma200_green"]),
        ("⚔️", "Golden/Death Cross", d["cross"], "MA20 > MA50 → Momentum Beli" if d["cross_green"] else "MA20 < MA50 → Momentum Jual", d["cross_green"], not d["cross_green"]),
        ("📊", "RSI (14)", f"{d['rsi']}" if d["rsi"] else "N/A", "Oversold (< 30) → Peluang Beli" if d["rsi_green"] else ("Overbought (> 70) → Waspada" if d["rsi_red"] else "Netral (30-70)"), d["rsi_green"], d["rsi_red"]),
        ("🌊", "MACD", d["macd_sig"], "MACD > Signal & Histogram ↑" if d["macd_green"] else "MACD < Signal & Histogram ↓", d["macd_green"], not d["macd_green"] and d["macd_sig"] != "N/A"),
        ("🎯", "Volume vs VMA-20", f"{d['vol_ratio']:.0f}%", "Volume tinggi + harga naik → Institusi borong" if d["vol_green"] else ("Volume tinggi + harga turun → Distribusi" if d["vol_red"] else "Volume normal"), d["vol_green"], d["vol_red"]),
        ("📉", "Stochastic (14,3,3)", f"%K={d['k_val']} / %D={d['d_val']}" if d["k_val"] else "N/A", "Oversold & %K > %D → Sinyal Beli" if d["stoch_green"] else ("Overbought & %K < %D → Sinyal Jual" if d["stoch_red"] else "Area netral"), d["stoch_green"], d["stoch_red"]),
        ("🚀", "ADX + DMI", f"ADX={d['adx']}  +DI={d['pdi']}  -DI={d['mdi']}" if d["adx"] else "N/A", "Tren naik kuat (+DI dominan)" if d["adx_green"] else ("Tren turun kuat (-DI dominan)" if d["adx_red"] else "Tren lemah / sideways"), d["adx_green"], d["adx_red"]),
        ("🛡️", "Bollinger Bands", f"Upper={_price(d['bb_upper'])}  Lower={_price(d['bb_lower'])}", "Harga di Lower Band → Buy on Weakness" if d["bb_sig"] == "Lower" else ("Harga di Upper Band → Waspada" if d["bb_sig"] == "Upper" else "Harga di tengah band → Normal"), d["bb_sig"] == "Lower", d["bb_sig"] == "Upper"),
    ]

    # Header
    score_color = "#4ade80" if score >= 5 else ("#fde047" if score >= 3 else "#fca5a5")
    st.markdown(f"""<div class="detail-card">
<div class="detail-top">
<div class="detail-ticker-icon">{ticker[:4]}</div>
<div class="detail-ticker-info">
<h2>{ticker} <span class="price-tag">Rp {_price(price)}</span></h2>
<div class="detail-badges">
<span class="badge" style="background:rgba(139,92,246,0.3);color:#c4b5fd;border:1px solid rgba(139,92,246,0.4);">⚡ Technical Score: <b>{score}/8</b></span>
{' '.join(f'<span class="badge badge-green">✓ {ind[1]}</span>' for ind in indicators if ind[4])}
{' '.join(f'<span class="badge badge-red">✗ {ind[1]}</span>' for ind in indicators if ind[5])}
</div>
</div>
</div>
</div>""", unsafe_allow_html=True)

    # Verdict
    if score >= 6:
        tv = "STRONG BUY — AKUMULASI"
        td = "Mayoritas indikator teknikal menunjukkan sinyal beli yang kuat. Momentum, tren, dan volume mendukung kenaikan harga."
        tb = "#4ade80"
    elif score >= 4:
        tv = "MODERATE — WATCH & ENTRY"
        td = "Beberapa sinyal teknikal positif terdeteksi. Pantau konfirmasi dari volume dan momentum sebelum entry."
        tb = "#60a5fa"
    elif score >= 2:
        tv = "CAUTION — WAIT"
        td = "Sinyal campuran. Tren belum jelas, tunggu konfirmasi breakout atau reversal sebelum mengambil posisi."
        tb = "#fbbf24"
    else:
        tv = "BEARISH — AVOID"
        td = "Mayoritas indikator teknikal menunjukkan sinyal jual. Hindari entry, tunggu pemulihan tren."
        tb = "#ef4444"

    st.markdown(f"""<div class="verdict-box" style="border-left-color: {tb};">
<h4>⚡ Technical Verdict: {tv}</h4>
<p>{td}</p>
<div class="verdict-meta">
<span>Score: <b style="color:{score_color};">{score}/8</b></span>
<span>Sinyal Beli: <b>{sum(1 for i in indicators if i[4])}</b></span>
<span>Sinyal Jual: <b>{sum(1 for i in indicators if i[5])}</b></span>
</div>
</div>""", unsafe_allow_html=True)

    # Indicator rows (2 columns: 4 left + 4 right)
    left_html = ""
    right_html = ""
    for idx, (icon, name, value, desc, is_green, is_red) in enumerate(indicators):
        pt = "<span style='color:#4ade80;font-weight:800;'>+1</span>" if is_green else "<span style='color:rgba(255,255,255,0.25);'>0</span>"
        val_class = "dv-green" if is_green else ("dv-red" if is_red else "dv-yellow")
        row = f"""<div style="padding:0.7rem 0;border-bottom:1px solid rgba(255,255,255,0.04);">
<div style="display:flex;justify-content:space-between;align-items:center;">
<span style="color:rgba(255,255,255,0.75);font-size:0.82rem;">{icon} {name}</span>
<span style="font-size:0.82rem;font-weight:700;">{pt}</span>
</div>
<div style="display:flex;justify-content:space-between;align-items:center;margin-top:0.2rem;">
<span class="dv {val_class}" style="font-size:0.85rem;font-weight:700;">{value}</span>
</div>
<div style="color:rgba(255,255,255,0.45);font-size:0.72rem;margin-top:0.15rem;">{desc}</div>
</div>"""
        if idx < 4:
            left_html += row
        else:
            right_html += row

    st.markdown(f"""<div class="detail-sections" style="grid-template-columns: 1fr 1fr;">
<div class="detail-section sec-blue">
<h5>📈 Tren & Momentum</h5>
{left_html}
</div>
<div class="detail-section sec-purple">
<h5>🎯 Timing & Volatilitas</h5>
{right_html}
</div>
</div>""", unsafe_allow_html=True)

    # Score bar
    bar_items = ""
    for icon, name, _, _, is_green, is_red in indicators:
        if is_green:
            bar_items += f"<span style='color:#4ade80;font-weight:700;font-size:0.75rem;'>{icon} ✓</span>"
        elif is_red:
            bar_items += f"<span style='color:#f87171;font-weight:700;font-size:0.75rem;'>{icon} ✗</span>"
        else:
            bar_items += f"<span style='color:rgba(255,255,255,0.3);font-size:0.75rem;'>{icon} —</span>"

    st.markdown(f"""<div class="pro-tip">
<b>Score Card:</b> {bar_items} &nbsp;→&nbsp; <b style="color:{score_color};font-size:0.95rem;">{score}/8 Points</b>
</div>
</div>""", unsafe_allow_html=True)


# ─── Main UI ──────────────────────────────────────────────────────────
col_btn1, col_btn2, col_btn3, col_btn4, col_spacer = st.columns([1, 1, 1, 1.2, 1.8])
with col_btn1:
    refresh_fund = st.button("🔄  Refresh Fundamental", use_container_width=True)
with col_btn2:
    refresh_tech = st.button("📊  Refresh Technical", use_container_width=True)
with col_btn3:
    refresh_pro = st.button("⚡  Pro Technical", use_container_width=True)
with col_btn4:
    run_all = st.button("⚡  Auto Run 3 Analisa", use_container_width=True)

if run_all:
    refresh_fund = True
    refresh_tech = True
    refresh_pro = True

if "screener_v4" not in st.session_state:
    st.session_state.screener_v4 = pd.DataFrame()
    st.session_state.info_store = {}
if "tech_v1" not in st.session_state:
    st.session_state.tech_v1 = pd.DataFrame()
    st.session_state.tech_store = {}
if "pro_tech" not in st.session_state:
    st.session_state.pro_tech = pd.DataFrame()
# ── Analisa gate tracker ──
if "analisa_done" not in st.session_state:
    st.session_state.analisa_done = set()
if "fund_limit" not in st.session_state:
    st.session_state.fund_limit = 10
if "tech_limit" not in st.session_state:
    st.session_state.tech_limit = 10
if "pro_limit" not in st.session_state:
    st.session_state.pro_limit = 10

CSV_DIR = os.path.dirname(os.path.abspath(__file__))

if refresh_fund:
    st.session_state.fund_limit = 10
    with st.spinner("Fetching real-time fundamental data…"):
        st.session_state.screener_v4, st.session_state.info_store = fetch_screener_data(tickers)
    st.session_state.analisa_done.add("fundamental")
    # ── Auto-save CSV — sort by POINT desc ──
    try:
        _path = os.path.join(CSV_DIR, "fundamental.csv")
        _df_save = st.session_state.screener_v4.copy()
        _df_save["_sort"] = pd.to_numeric(_df_save["POINT"], errors="coerce")
        _df_save = _df_save.sort_values("_sort", ascending=False).drop(columns=["_sort"])
        _df_save.to_csv(_path, index=False, encoding="utf-8-sig")
        st.toast("✅ fundamental.csv tersimpan (sorted by POINT ↓)", icon="💾")
    except Exception as _e:
        st.warning(f"⚠️ Gagal simpan fundamental.csv: {_e}")

if refresh_tech:
    st.session_state.tech_limit = 10
    with st.spinner("Fetching technical analysis data…"):
        st.session_state.tech_v1, st.session_state.tech_store = fetch_technical_data(tickers)
    st.session_state.analisa_done.add("technical")
    # ── Auto-save CSV — sort by SCORE desc ──
    try:
        _path = os.path.join(CSV_DIR, "technical.csv")
        _df_save = st.session_state.tech_v1[[c for c in st.session_state.tech_v1.columns if not c.startswith("_")]].copy()
        _df_save["_sort"] = pd.to_numeric(_df_save["SCORE"], errors="coerce")
        _df_save = _df_save.sort_values("_sort", ascending=False).drop(columns=["_sort"])
        _df_save.to_csv(_path, index=False, encoding="utf-8-sig")
        st.toast("✅ technical.csv tersimpan (sorted by SCORE ↓)", icon="💾")
    except Exception as _e:
        st.warning(f"⚠️ Gagal simpan technical.csv: {_e}")

if refresh_pro:
    st.session_state.pro_limit = 10
    with st.spinner("Fetching Pro Technical Analysis…"):
        st.session_state.pro_tech = fetch_pro_technical(tickers)
    st.session_state.analisa_done.add("pro")
    # ── Auto-save CSV — sort by POINT desc ──
    try:
        _path = os.path.join(CSV_DIR, "pro_technical.csv")
        _df_save = st.session_state.pro_tech[[c for c in st.session_state.pro_tech.columns if not c.startswith("_")]].copy()
        _df_save["_sort"] = pd.to_numeric(_df_save["POINT"], errors="coerce")
        _df_save = _df_save.sort_values("_sort", ascending=False).drop(columns=["_sort"])
        _df_save.to_csv(_path, index=False, encoding="utf-8-sig")
        st.toast("✅ pro_technical.csv tersimpan (sorted by POINT ↓)", icon="💾")
    except Exception as _e:
        st.warning(f"⚠️ Gagal simpan pro_technical.csv: {_e}")



df = st.session_state.screener_v4
info_store = st.session_state.info_store
df_tech = st.session_state.tech_v1
tech_store = st.session_state.tech_store
df_pro = st.session_state.pro_tech

# ═══════════════════════════════════════════════════════════════════════
# SECTION 1: FUNDAMENTAL
# ═══════════════════════════════════════════════════════════════════════
if not df.empty:
    total_stocks = len(df)

    st.markdown("""<div class="legend-box">
<b>🏆 Fundamental Scoring (8 pts):</b>
<span><span class="legend-green">🟢 MOS</span> &gt; 20%</span>
<span><span class="legend-green">🟢 PER</span> &lt; 10x</span>
<span><span class="legend-green">🟢 PBV</span> &lt; 1.2x</span>
<span><span class="legend-green">🟢 ROE</span> &gt; 15%</span>
<span><span class="legend-green">🟢 PEG</span> &lt; 1.0x</span>
<span><span class="legend-green">🟢 DER</span> &lt; 1.0x</span>
<span><span class="legend-green">🟢 NPM</span> &gt; 10%</span>
<span><span class="legend-green">🟢 DIV YLD</span> &gt; 5%</span>
</div>""", unsafe_allow_html=True)

    
    st.markdown(f"""<div class="main-header" style="background: linear-gradient(135deg, #064e3b 0%, #065f46 50%, #0f766e 100%); padding: 1.2rem 1.5rem; margin-bottom: 0; border-radius: 12px 12px 0 0; border-left: 5px solid #10b981;">
    <h3 style="color: white; margin: 0; font-size: 1.2rem;">📈 Fundamental Screening Results</h3>
    </div>""", unsafe_allow_html=True)

    # ── Favorites Manager ──
    all_known_tickers = sorted(list(set(clean_ticker_list + df["TICKER"].tolist() + st.session_state.favorites)))
    new_favs = st.multiselect("⭐ Manage Favorite Tickers (✨)", options=all_known_tickers, default=st.session_state.favorites)
    if new_favs != st.session_state.favorites:
        st.session_state.favorites = new_favs
        save_favorites(new_favs)
        st.rerun()

    df_sorted = df.copy()
    # Add icon to Ticker column for favorites
    df_sorted["TICKER"] = df_sorted["TICKER"].apply(lambda x: f"{x} ✨" if x in st.session_state.favorites else x)
    df_sorted = df_sorted.sort_values("POINT", ascending=False).reset_index(drop=True)
    
    limit_f = st.session_state.fund_limit
    df_f_display = df_sorted.head(limit_f)
    styled = style_dataframe(df_f_display)

    # Tooltips untuk kolom Fundamental
    fund_col_config = {
        "VIBE": st.column_config.TextColumn("🎭 VIBE", help="Kategori otomatis berdasarkan profil risiko dan kualitas fundamental."),
        "POINT": st.column_config.NumberColumn("POINT", help="🏆 Skor total dari 8 indikator fundamental. Makin tinggi = makin bagus kualitasnya."),
        "TICKER": st.column_config.TextColumn("TICKER", help="Kode saham di Bursa Efek Indonesia (BEI)."),
        "PRICE": st.column_config.TextColumn("PRICE", help="💰 Harga saham terakhir (dalam Rupiah)."),
        "FAIR VAL": st.column_config.TextColumn("FAIR VAL", help="📊 Harga wajar menurut estimasi analis. Jika harga saat ini < Fair Value, artinya saham berpotensi murah."),
        "MOS (%)": st.column_config.TextColumn("MOS (%)", help="🛡️ Margin of Safety — seberapa besar diskon harga saat ini vs harga wajar. Makin besar % = makin murah. 🟢 > 20%"),
        "PBV": st.column_config.TextColumn("PBV", help="📖 Price to Book Value — perbandingan harga saham vs nilai buku perusahaan. < 1x artinya harga di bawah nilai aset. 🟢 < 1.2x"),
        "EV/EBITDA": st.column_config.TextColumn("EV/EBITDA", help="🏢 Enterprise Value / EBITDA — mengukur mahal/murahnya perusahaan secara keseluruhan. Makin kecil = makin murah."),
        "PER": st.column_config.TextColumn("PER", help="📈 Price to Earnings Ratio — berapa tahun laba dibutuhkan untuk 'balik modal'. < 10x = murah. 🟢 < 10x"),
        "PEG": st.column_config.TextColumn("PEG", help="⚡ PER dibagi pertumbuhan laba. < 1x berarti pertumbuhan laba lebih cepat dari valuasinya. 🟢 < 1.0x"),
        "ROIC (%)": st.column_config.TextColumn("ROIC (%)", help="🔄 Return on Invested Capital — seberapa efisien perusahaan menghasilkan untung dari modal yang diinvestasikan."),
        "ROE (%)": st.column_config.TextColumn("ROE (%)", help="💪 Return on Equity — kemampuan perusahaan menghasilkan laba dari modal sendiri. > 15% = sangat baik. 🟢 > 15%"),
        "DER": st.column_config.TextColumn("DER", help="⚖️ Debt to Equity Ratio — perbandingan utang vs modal. < 1x = utang terkendali. 🟢 < 1.0x"),
        "NPM (%)": st.column_config.TextColumn("NPM (%)", help="💵 Net Profit Margin — berapa persen dari pendapatan yang jadi laba bersih. > 10% = sangat sehat. 🟢 > 10%"),
        "GPM (%)": st.column_config.TextColumn("GPM (%)", help="📦 Gross Profit Margin — laba kotor dibagi pendapatan. Mengukur efisiensi produksi."),
        "DIV YIELD (%)": st.column_config.TextColumn("DIV YIELD (%)", help="🎁 Dividen Yield — persentase dividen per tahun dibanding harga saham. > 5% = pendapatan pasif yang baik. 🟢 > 5%"),
        "ICR": st.column_config.TextColumn("ICR", help="🏦 Interest Coverage Ratio — kemampuan perusahaan membayar bunga utang dari labanya."),
        "NETDEBT/EB": st.column_config.TextColumn("NETDEBT/EB", help="📉 Net Debt / EBITDA — berapa tahun dibutuhkan untuk melunasi hutang bersih dari laba operasional."),
        "PAYOUT (%)": st.column_config.TextColumn("PAYOUT (%)", help="📤 Payout Ratio — berapa persen laba yang dibagikan sebagai dividen. 30-60% = seimbang."),
    }

    st.dataframe(styled, use_container_width=True, hide_index=True, height=min(len(df_f_display) * 38 + 40, 750), column_config=fund_col_config, column_order=["VIBE", "POINT", "TICKER", "PRICE", "FAIR VAL", "MOS (%)", "PBV", "PER", "ROE (%)", "DIV YIELD (%)", "NPM (%)", "DER"], selection_mode="single-row", on_select="rerun", key="fund_table")

    if limit_f < len(df_sorted):
        if st.button("➕ Load More Fundamental", key="lm_fund", use_container_width=True):
            st.session_state.fund_limit += 10
            st.rerun()

    # 📥 Export to CSV
    today = datetime.date.today().strftime("%Y-%m-%d")
    csv_fund = df_sorted.to_csv(index=False).encode('utf-8')
    st.download_button(
        label="📥 Export Fundamental to CSV",
        data=csv_fund,
        file_name=f"fundamental_{today}.csv",
        mime="text/csv",
    )

    # ── Ticker Detail Selector
    st.markdown("---")
    ticker_list = df_sorted["TICKER"].tolist()
    col_sel, col_label = st.columns([1, 4])
    with col_sel:
        selected_raw = st.selectbox("🔍 Select Ticker for Detail Analysis", options=["— Select —"] + ticker_list, index=0)
    
    clean_selected = selected_raw.replace(" ✨", "") if selected_raw != "— Select —" else None

    if clean_selected and clean_selected in info_store:
        # Add Pin to Favorite button in detail view
        col_det_1, col_det_2 = st.columns([4, 1])
        with col_det_2:
            is_fav = clean_selected in st.session_state.favorites
            if st.button("⭐ Unpin" if is_fav else "✨ Pin", use_container_width=True):
                if is_fav:
                    st.session_state.favorites.remove(clean_selected)
                else:
                    st.session_state.favorites.append(clean_selected)
                save_favorites(st.session_state.favorites)
                st.rerun()
        
        render_detail_card(clean_selected, info_store[clean_selected])

else:
    st.markdown("""<div style="text-align:center; padding:3rem 2rem; color:rgba(255,255,255,0.4);">
<p style="font-size:2.5rem; margin-bottom:0.5rem;">📈</p>
<p style="font-size:1rem; font-weight:600;">No fundamental data yet</p>
<p style="font-size:0.82rem;">Click <b>🔄 Refresh Fundamental</b> to fetch fundamentals.</p>
</div>""", unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════════════
# SECTION 2: TECHNICAL ANALYSIS
# ═══════════════════════════════════════════════════════════════════════
st.markdown("---")
st.markdown("""<div class="main-header" style="background: linear-gradient(135deg, #1a0a2e 0%, #2d1b4e 50%, #44236b 100%); padding: 1.5rem 2rem;">
<h1 style="font-size:1.4rem;">📊 Technical Analysis & Scoring (8 Holy Grail)</h1>
</div>""", unsafe_allow_html=True)

if not df_tech.empty:
    tech_total = len(df_tech)
    
    # 🛠️ FIX MATEMATIKA RSI: Mengubah string ("71.2") kembali menjadi float untuk proses kalkulasi rata-rata (sum)
    avg_rsi_vals = [float(v) for v in df_tech["RSI"] if v != "N/A"]
    avg_rsi_str = f"{sum(avg_rsi_vals)/len(avg_rsi_vals):.1f}" if avg_rsi_vals else "N/A"
    
    bullish_count = sum(1 for v in df_tech["MACD"] if v == "Bullish")
    tech_top = df_tech["SCORE"].max()
    tech_top_tickers = df_tech[df_tech["SCORE"] == tech_top]["TICKER"].tolist()
    tech_top_str = ", ".join(tech_top_tickers[:3]) + (f" +{len(tech_top_tickers)-3}" if len(tech_top_tickers) > 3 else "")

    # (Metric row dihapus)

    st.markdown("""<div class="legend-box">
<b>📊 Technical Scoring (8 pts):</b>
<span><span class="legend-green">🟢 MA200</span> Price ≥ MA200</span>
<span><span class="legend-green">🟢 Cross</span> MA20 &gt; MA50</span>
<span><span class="legend-green">🟢 RSI</span> &lt; 30</span>
<span><span class="legend-green">🟢 MACD</span> Bullish</span>
<span><span class="legend-green">🟢 Vol</span> &gt; 1.5× VMA20 ↑</span>
<span><span class="legend-green">🟢 Stoch</span> %K &lt; 20</span>
<span><span class="legend-green">🟢 ADX</span> &gt; 25 &amp; +DI</span>
<span><span class="legend-green">🟢 BB</span> ≤ Lower Band</span>
</div>""", unsafe_allow_html=True)

    st.markdown(f"""<div class="table-header">
<h3>📊 Technical Screening Results</h3>
<span>{tech_total} stocks  •  Score Max: 8 Points</span>
</div>""", unsafe_allow_html=True)

    df_tech_sorted = df_tech.copy()
    # Add icon to Ticker column for favorites
    df_tech_sorted["TICKER"] = df_tech_sorted["TICKER"].apply(lambda x: f"{x} ✨" if x in st.session_state.favorites else x)
    df_tech_sorted = df_tech_sorted.sort_values("SCORE", ascending=False).reset_index(drop=True)
    # Select only display columns (hide internal _* columns)
    display_cols = [c for c in df_tech_sorted.columns if not c.startswith("_")]
    hidden_cols = [c for c in df_tech_sorted.columns if c.startswith("_")]
    
    limit_t = st.session_state.tech_limit
    df_t_display = df_tech_sorted.head(limit_t)
    styled_tech = style_tech_dataframe(df_t_display)

    # Tooltips untuk kolom Technical (dengan kategori profesional)
    tech_col_config = {
        "SCORE": st.column_config.NumberColumn(
            "⚡ SCORE",
            help="🏆 SKOR TEKNIKAL — Total poin dari 8 indikator teknikal (maks 8). "
                 "Makin tinggi skor, makin kuat sinyal beli. "
                 "🟢 6-8 = Strong Buy | 🟡 4-5 = Moderate | 🔴 0-3 = Weak/Bearish."
        ),
        "TICKER": st.column_config.TextColumn(
            "TICKER",
            help="📋 KODE SAHAM — Kode resmi saham di Bursa Efek Indonesia (BEI). "
                 "Contoh: BBCA = Bank Central Asia, TLKM = Telkom Indonesia."
        ),
        "PRICE": st.column_config.TextColumn(
            "💰 PRICE",
            help="💰 HARGA TERAKHIR — Harga penutupan saham terakhir dalam Rupiah. "
                 "Ini adalah harga yang Anda bayar jika membeli saham hari ini."
        ),
        "MA200": st.column_config.TextColumn(
            "📈 MA200",
            help="📈 TREN JANGKA PANJANG (Moving Average 200 Hari)\n\n"
                 "Garis rata-rata harga selama 200 hari terakhir. Ini seperti 'kompas' arah tren.\n\n"
                 "• Harga di ATAS MA200 = Tren Naik (Bullish) → saham sedang uptrend\n"
                 "• Harga di BAWAH MA200 = Tren Turun (Bearish) → hati-hati!\n\n"
                 "🟢 Dapat +1 poin jika: Harga ≥ MA200\n\n"
                 "💡 Tip: MA200 adalah indikator tren paling populer di Wall Street."
        ),
        "CROSS": st.column_config.TextColumn(
            "⚔️ CROSS",
            help="⚔️ GOLDEN / DEATH CROSS (Persilangan MA20 vs MA50)\n\n"
                 "Mengukur momentum jangka menengah lewat persilangan dua garis rata-rata.\n\n"
                 "• Golden Cross (MA20 > MA50) = Momentum BELI, harga mulai naik\n"
                 "• Death Cross (MA20 < MA50) = Momentum JUAL, harga mulai turun\n\n"
                 "🟢 Dapat +1 poin jika: Golden Cross\n\n"
                 "💡 Tip: Golden Cross sering jadi awal rally besar."
        ),
        "RSI": st.column_config.TextColumn(
            "📊 RSI",
            help="📊 MOMENTUM — RSI (Relative Strength Index, 14 Hari)\n\n"
                 "Mengukur apakah saham sudah TERLALU MAHAL atau TERLALU MURAH.\n\n"
                 "• RSI < 30 = OVERSOLD (terlalu murah, peluang beli!) 🟢\n"
                 "• RSI 30-70 = NETRAL (area normal)\n"
                 "• RSI > 70 = OVERBOUGHT (terlalu mahal, waspada!) 🔴\n\n"
                 "🟢 Dapat +1 poin jika: RSI < 30\n\n"
                 "💡 Tip: RSI < 30 seperti diskon besar di toko — harga bisa memantul naik."
        ),
        "MACD": st.column_config.TextColumn(
            "🌊 MACD",
            help="🌊 MOMENTUM — MACD (Moving Average Convergence Divergence)\n\n"
                 "Dijuluki 'Raja Indikator Momentum'. Mengukur kekuatan pergerakan harga.\n\n"
                 "• Bullish = Garis MACD di atas Signal & Histogram positif → harga akan naik\n"
                 "• Bearish = Garis MACD di bawah Signal & Histogram negatif → harga akan turun\n\n"
                 "🟢 Dapat +1 poin jika: Bullish\n\n"
                 "💡 Tip: MACD Bullish + Volume tinggi = sinyal paling kuat."
        ),
        "VOL%": st.column_config.TextColumn(
            "🎯 VOL%",
            help="🎯 VOLUME vs RATA-RATA 20 HARI (Jejak Kaki Bandar)\n\n"
                 "Membandingkan volume hari ini vs rata-rata 20 hari. Ini 'jejak kaki' big player.\n\n"
                 "• > 150% + Harga Naik = Institusi/bandar sedang BORONG saham 🟢\n"
                 "• > 150% + Harga Turun = Institusi sedang DISTRIBUSI (jual) 🔴\n"
                 "• < 150% = Volume biasa, tidak ada aktivitas besar\n\n"
                 "🟢 Dapat +1 poin jika: Volume > 150% & harga naik\n\n"
                 "💡 Tip: Volume tinggi = uang besar masuk. Ikuti arus smart money!"
        ),
        "STOCH": st.column_config.TextColumn(
            "📉 STOCH",
            help="📉 TIMING — Stochastic Oscillator (14,3,3)\n\n"
                 "Mendeteksi TITIK BALIK harga. Kapan harus beli/jual.\n\n"
                 "• %K < 20 & %K > %D = Oversold + Sinyal BELI kuat 🟢\n"
                 "• %K > 80 & %K < %D = Overbought + Sinyal JUAL 🔴\n"
                 "• %K 20-80 = Area netral\n\n"
                 "🟢 Dapat +1 poin jika: %K < 20 & %K naik di atas %D\n\n"
                 "💡 Tip: Stochastic paling akurat jika digabung dengan RSI."
        ),
        "ADX": st.column_config.TextColumn(
            "🚀 ADX",
            help="🚀 KEKUATAN TREN — ADX + DMI (Average Directional Index)\n\n"
                 "Mengukur KEKUATAN tren (bukan arah). Dikombinasi DMI untuk arah.\n\n"
                 "• ADX > 25 & +DI > -DI = Tren NAIK kuat, cocok untuk beli 🟢\n"
                 "• ADX > 25 & -DI > +DI = Tren TURUN kuat, hindari beli 🔴\n"
                 "• ADX < 25 = Tren lemah / sideways (tidak jelas arahnya)\n\n"
                 "🟢 Dapat +1 poin jika: ADX > 25 & +DI > -DI\n\n"
                 "💡 Tip: ADX tinggi + Golden Cross = resep jitu untuk momentum trade."
        ),
        "BB": st.column_config.TextColumn(
            "🛡️ BB",
            help="🛡️ RISIKO & VOLATILITAS — Bollinger Bands (20,2)\n\n"
                 "Mengukur volatilitas pasar. Seperti 'pagar' batas atas dan bawah harga.\n\n"
                 "• Lower = Harga menyentuh batas BAWAH → peluang Buy on Weakness 🟢\n"
                 "• Upper = Harga menyentuh batas ATAS → waspada koreksi/turun 🔴\n"
                 "• Mid = Harga di tengah band → kondisi normal\n\n"
                 "🟢 Dapat +1 poin jika: Harga ≤ Lower Band\n\n"
                 "💡 Tip: Harga di Lower Band + RSI < 30 = sinyal reversal terkuat."
        ),
    }

    st.dataframe(
        styled_tech,
        use_container_width=True,
        hide_index=True,
        height=min(len(df_t_display) * 38 + 40, 750),
        column_order=display_cols,
        column_config=tech_col_config,
        selection_mode="single-row",
        on_select="rerun",
        key="tech_table",
    )

    if limit_t < len(df_tech_sorted):
        if st.button("➕ Load More Technical", key="lm_tech", use_container_width=True):
            st.session_state.tech_limit += 10
            st.rerun()

    # 📥 Export to CSV
    today = datetime.date.today().strftime("%Y-%m-%d")
    csv_tech = df_tech_sorted[display_cols].to_csv(index=False).encode('utf-8')
    st.download_button(
        label="📥 Export Technical to CSV",
        data=csv_tech,
        file_name=f"teknikal_{today}.csv",
        mime="text/csv",
    )

    # ── Technical Ticker Detail Selector
    st.markdown("---")
    tech_ticker_list = df_tech_sorted["TICKER"].tolist()
    col_tsel, col_tlabel = st.columns([1, 4])
    with col_tsel:
        tech_selected_raw = st.selectbox("🔍 Select Ticker for Technical Detail", options=["— Select —"] + tech_ticker_list, index=0, key="tech_ticker_sel")
    
    clean_tech_selected = tech_selected_raw.replace(" ✨", "") if tech_selected_raw != "— Select —" else None

    if clean_tech_selected and clean_tech_selected in tech_store:
        render_tech_detail_card(clean_tech_selected, tech_store[clean_tech_selected])

else:
    st.markdown("""<div style="text-align:center; padding:3rem 2rem; color:rgba(255,255,255,0.4);">
<p style="font-size:2.5rem; margin-bottom:0.5rem;">📊</p>
<p style="font-size:1rem; font-weight:600;">No technical data yet</p>
<p style="font-size:0.82rem;">Click <b>📊 Refresh Technical</b> to analyze technicals.</p>
</div>""", unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════════════
# SECTION 3: PROFESSIONAL TECHNICAL ANALYSIS
# ═══════════════════════════════════════════════════════════════════════
st.markdown("---")
st.markdown("""<div class="main-header" style="background: linear-gradient(135deg, #0c1220 0%, #1a1040 50%, #2d0a3e 100%); padding: 1.5rem 2rem;">
<h1 style="font-size:1.4rem;">⚡ Professional Technical Analysis</h1>
</div>""", unsafe_allow_html=True)

if not df_pro.empty:
    pro_total = len(df_pro)
    ema_aligned = sum(1 for _, r in df_pro.iterrows() if r.get("_ema_aligned") == 1)
    bid_count = sum(1 for v in df_pro["VOL PROFILE"] if v == "Bid")
    pro_top = df_pro["POINT"].max()
    pro_top_tickers = df_pro[df_pro["POINT"] == pro_top]["TICKER"].tolist()
    pro_top_str = ", ".join(pro_top_tickers[:3]) + (f" +{len(pro_top_tickers)-3}" if len(pro_top_tickers) > 3 else "")

    # (Metric row dihapus)

    st.markdown("""<div class="legend-box">
<b>⚡ Pro Scoring (10 pts):</b>
<span><span class="legend-green">🟢 EMA Stack</span> 20&gt;50&gt;200 (+2)</span>
<span><span class="legend-green">🟢 VWAP</span> Price &gt; VWAP</span>
<span><span class="legend-green">🟢 Vol</span> Bid Profile</span>
<span><span class="legend-green">🟢 ADX</span> &gt;25 &amp; +DI</span>
<span><span class="legend-green">🟢 MACD</span> Hist &gt;0 &amp; ↑</span>
<span><span class="legend-green">🟢 Stoch</span> &lt;80</span>
<span><span class="legend-green">🟢 BB</span> Room to run</span>
<span><span class="legend-green">🟢 EMA20</span> Price &gt; EMA20</span>
</div>""", unsafe_allow_html=True)

    st.markdown(f"""<div class="table-header">
<h3>⚡ Professional Screening Results</h3>
<span>{pro_total} stocks  •  Score Max: 10 Points</span>
</div>""", unsafe_allow_html=True)

    df_pro_sorted = df_pro.copy()
    # Add icon to Ticker column for favorites
    df_pro_sorted["TICKER"] = df_pro_sorted["TICKER"].apply(lambda x: f"{x} ✨" if x in st.session_state.favorites else x)
    df_pro_sorted = df_pro_sorted.sort_values("POINT", ascending=False).reset_index(drop=True)
    display_cols_pro = [c for c in df_pro_sorted.columns if not c.startswith("_")]
    
    limit_p = st.session_state.pro_limit
    df_p_display = df_pro_sorted.head(limit_p)
    styled_pro = style_pro_dataframe(df_p_display)

    pro_col_config = {
        "POINT": st.column_config.NumberColumn(
            "⚡ POINT",
            help="🏆 SKOR PRO — Total poin dari 10 kriteria profesional (maks 10).\n\n"
                 "Makin tinggi = makin kuat posisi teknikal saham ini.\n"
                 "🟢 8-10 = Strong Setup | 🟡 5-7 = Moderate | 🔴 0-4 = Weak"
        ),
        "TICKER": st.column_config.TextColumn("TICKER", help="📋 Kode saham di Bursa Efek Indonesia."),
        "PRICE": st.column_config.TextColumn("💰 PRICE", help="💰 Harga penutupan terakhir dalam Rupiah."),
        "EMA 20": st.column_config.TextColumn(
            "📈 EMA 20",
            help="📈 TREN JANGKA PENDEK — Exponential Moving Average 20 Hari\n\n"
                 "Rata-rata bergerak yang lebih sensitif dari MA biasa.\n\n"
                 "• Harga > EMA20 = Tren pendek naik (momentum beli aktif)\n"
                 "• EMA20 > EMA50 > EMA200 = 'Power Alignment' → sinyal terkuat\n\n"
                 "💡 Tip: EMA lebih reaktif dari MA — cocok untuk swing trading."
        ),
        "EMA 50": st.column_config.TextColumn(
            "📊 EMA 50",
            help="📊 TREN JANGKA MENENGAH — Exponential Moving Average 50 Hari\n\n"
                 "Garis tengah yang sering jadi support/resistance dinamis.\n\n"
                 "• Harga memantul di EMA50 = Tren sehat, continuation buy\n"
                 "• Harga breakdown EMA50 = Warning, tren mulai melemah\n\n"
                 "💡 Tip: Institusi besar sering beli saat harga menyentuh EMA50."
        ),
        "EMA 200": st.column_config.TextColumn(
            "📉 EMA 200",
            help="📉 TREN JANGKA PANJANG — Exponential Moving Average 200 Hari\n\n"
                 "Garis 'batas' antara bull dan bear market.\n\n"
                 "• Harga > EMA200 = Pasar bullish (beli)\n"
                 "• Harga < EMA200 = Pasar bearish (jual/hindari)\n\n"
                 "💡 Tip: Di Wall Street, EMA200 disebut 'garis kehidupan' saham."
        ),
        "VWAP": st.column_config.TextColumn(
            "🏛️ VWAP",
            help="🏛️ INSTITUTIONAL LEVEL — Volume Weighted Average Price\n\n"
                 "Harga rata-rata tertimbang volume. Level acuan institusi besar.\n\n"
                 "• Harga > VWAP = Institusi masih untung → support kuat\n"
                 "• Harga < VWAP = Institusi rugi → bisa jual besar-besaran\n\n"
                 "💡 Tip: VWAP adalah 'harga rata-rata bandar'. Trading di atas VWAP = Anda selangkah di depan."
        ),
        "VOL PROFILE": st.column_config.TextColumn(
            "🔀 VOL PROFILE",
            help="🔀 INSTITUTIONAL FLOW — Volume Profile\n\n"
                 "Mendeteksi apakah 'smart money' sedang beli atau jual.\n\n"
                 "• Bid (🟢) = Volume tinggi + harga naik → institusi AKUMULASI\n"
                 "• Ask (🔴) = Volume tinggi + harga turun → institusi DISTRIBUSI\n"
                 "• Neutral = Volume normal, tidak ada aktivitas besar\n\n"
                 "💡 Tip: Bid = konfirmasi terkuat bahwa 'uang pintar' masuk."
        ),
        "ADX": st.column_config.TextColumn(
            "🚀 ADX",
            help="🚀 KEKUATAN TREN — Average Directional Index\n\n"
                 "Mengukur seberapa kuat tren yang sedang berjalan.\n\n"
                 "• > 25 = Tren KUAT (layak di-trade)\n"
                 "• 20-25 = Tren mulai terbentuk\n"
                 "• < 20 = SIDEWAYS (jangan trade, tunggu breakout)\n\n"
                 "💡 Tip: ADX > 30 + Bid profile = setup momentum terbaik."
        ),
        "MACD HIST": st.column_config.TextColumn(
            "🌊 MACD HIST",
            help="🌊 MOMENTUM — MACD Histogram\n\n"
                 "Mengukur percepatan/perlambatan momentum. Ini 'speedometer' harga.\n\n"
                 "• Positif (+) & Naik (↑) = Momentum AKSELERASI → harga akan lari\n"
                 "• Positif (+) & Turun (↓) = Momentum MELAMBAT → waspada\n"
                 "• Negatif (-) = Momentum bearish\n\n"
                 "💡 Tip: Histogram berubah dari negatif ke positif = sinyal reversal!"
        ),
        "STOCH K/D": st.column_config.TextColumn(
            "📉 STOCH K/D",
            help="📉 MOMENTUM — Stochastic %K / %D\n\n"
                 "Mendeteksi zona overbought (jenuh beli) dan oversold (jenuh jual).\n\n"
                 "• K < 20 = OVERSOLD → siap-siap beli\n"
                 "• K 20-80 = Area NETRAL\n"
                 "• K > 80 = OVERBOUGHT → waspada koreksi\n"
                 "• K cross di atas D = sinyal beli\n\n"
                 "💡 Tip: Oversold + Bid profile = peluang entry terbaik."
        ),
        "ATR": st.column_config.TextColumn(
            "📐 ATR",
            help="📐 RISIKO — Average True Range (14 Hari)\n\n"
                 "Mengukur volatilitas harian rata-rata. Alat penting untuk STOP LOSS.\n\n"
                 "• ATR tinggi = Pergerakan harian besar (high risk, high reward)\n"
                 "• ATR rendah = Pergerakan kecil (low risk, cocok untuk pemula)\n\n"
                 "Rumus Stop Loss Pro: Entry Price - (1.5 × ATR)\n\n"
                 "💡 Tip: Jangan pernah set stop loss lebih ketat dari 1× ATR."
        ),
        "BB SQUEEZE": st.column_config.TextColumn(
            "🎯 BB SQUEEZE",
            help="🎯 RISIKO — Bollinger Band Width (Squeeze Indicator)\n\n"
                 "Jarak antara upper dan lower Bollinger Band. Prediksi LEDAKAN harga.\n\n"
                 "• Angka KECIL = Squeeze (pita menyempit) → SIAP BREAKOUT!\n"
                 "• Angka BESAR = Expanded (pita melebar) → volatilitas tinggi\n\n"
                 "💡 Tip: Squeeze + Volume naik = harga akan meledak (ke atas atau bawah)."
        ),
    }

    st.dataframe(
        styled_pro,
        use_container_width=True,
        hide_index=True,
        height=min(len(df_p_display) * 38 + 40, 750),
        column_order=display_cols_pro,
        column_config=pro_col_config,
        selection_mode="single-row",
        on_select="rerun",
        key="pro_table",
    )

    if limit_p < len(df_pro_sorted):
        if st.button("➕ Load More Pro Technical", key="lm_pro", use_container_width=True):
            st.session_state.pro_limit += 10
            st.rerun()

    # 📥 Export to CSV
    today = datetime.date.today().strftime("%Y-%m-%d")
    csv_pro = df_pro_sorted[display_cols_pro].to_csv(index=False).encode('utf-8')
    st.download_button(
        label="📥 Export Pro Technical to CSV",
        data=csv_pro,
        file_name=f"prof_teknikal_{today}.csv",
        mime="text/csv",
    )

else:
    st.markdown("""<div style="text-align:center; padding:3rem 2rem; color:rgba(255,255,255,0.4);">
<p style="font-size:2.5rem; margin-bottom:0.5rem;">⚡</p>
<p style="font-size:1rem; font-weight:600;">No Pro Technical data yet</p>
<p style="font-size:0.82rem;">Click <b>⚡ Pro Technical</b> to run institutional-grade analysis.</p>
</div>""", unsafe_allow_html=True)

# ═══════════════════════════════════════════════════════════════════════
# SECTION 4: HIGH CONVICTION SETUPS — Conviction Trading Plan
# ═══════════════════════════════════════════════════════════════════════

def _build_conviction_plan(fund_thr=4, tech_thr=4, pro_thr=6):
    """
    Reads fundamental.csv, technical.csv, pro_technical.csv.
    Logic: FUND(POINT>=fund_thr) wajib + [TECH(SCORE>=tech_thr) OR PRO(POINT>=pro_thr)]
    Returns (rows: list[dict], error: str|None)
    """
    base     = os.path.dirname(os.path.abspath(__file__))
    f_path   = os.path.join(base, "fundamental.csv")
    t_path   = os.path.join(base, "technical.csv")
    p_path   = os.path.join(base, "pro_technical.csv")

    missing = [n for n,p in [("fundamental.csv",f_path),
                               ("technical.csv",t_path),
                               ("pro_technical.csv",p_path)] if not os.path.exists(p)]
    if missing:
        return [], f"File belum tersedia: {', '.join(missing)}. Jalankan analisa terlebih dahulu."

    try:
        df_f = pd.read_csv(f_path, encoding="utf-8-sig")
        df_t = pd.read_csv(t_path, encoding="utf-8-sig")
        df_p = pd.read_csv(p_path, encoding="utf-8-sig")
    except Exception as e:
        return [], f"Gagal baca CSV: {e}"

    # ── Helper: parse formatted string → float ──────────────────────────
    def _pn(val):
        """'9,500' / '70.8' / '+6.3%' / 'N/A' → float or None"""
        if val is None: return None
        try:
            s = str(val).replace(",","").replace("%","").replace("+","").strip()
            return None if s in ("", "N/A", "-", "—") else float(s)
        except Exception:
            return None

    # ── Clean TICKER column ──────────────────────────────────────────────
    for df in (df_f, df_t, df_p):
        df["TICKER"] = df["TICKER"].astype(str).str.replace(" ✨", "", regex=False).str.strip()

    # ── Step 1: Filter ───────────────────────────────────────────────────
    try:
        fund_f = df_f[pd.to_numeric(df_f["POINT"], errors="coerce") >= fund_thr].copy()
        fund_f["_pt"] = pd.to_numeric(fund_f["POINT"], errors="coerce")
        fund_f = fund_f.nlargest(15, "_pt")

        tech_f = df_t[pd.to_numeric(df_t["SCORE"], errors="coerce") >= tech_thr].copy()
        tech_f["_pt"] = pd.to_numeric(tech_f["SCORE"], errors="coerce")
        tech_f = tech_f.nlargest(15, "_pt")

        pro_f  = df_p[pd.to_numeric(df_p["POINT"], errors="coerce") >= pro_thr].copy()
        pro_f["_pt"] = pd.to_numeric(pro_f["POINT"], errors="coerce")
        pro_f  = pro_f.nlargest(15, "_pt")
    except Exception as e:
        return [], f"Error saat filter: {e}"

    if fund_f.empty:
        return [], "Tidak ada saham di fundamental.csv yang memenuhi kriteria."

    s_fund = set(fund_f["TICKER"])
    s_tech = set(tech_f["TICKER"])
    s_pro  = set(pro_f["TICKER"])

    # ── Step 2: FUND wajib 15 besar ∩ (TECH 15 besar ∪ PRO 15 besar) ────
    # Triple Lock : ada di Top 15 FUND + TECH + PRO
    triple = s_fund & s_tech & s_pro

    # Dual FUND+TECH : FUND ∩ TECH (bukan triple)
    dual_ft = (s_fund & s_tech) - triple

    # Dual FUND+PRO  : FUND ∩ PRO (bukan triple, bukan dual_ft)
    dual_fp = (s_fund & s_pro)  - triple - dual_ft

    # Mapping frekuensi untuk label nanti (3x atau 2x)
    freq_map = {}
    for t in triple:  freq_map[t] = 3
    for t in dual_ft: freq_map[t] = 2
    for t in dual_fp: freq_map[t] = 2

    cands = list(freq_map.keys())

    if not cands:
        return [], (
            "Tidak ada saham yang merupakan Top 15 Fundamental dan sekaligus Top 15 Technical atau Top 15 Pro."
        )

    # ── Score lookup maps — dari full CSV agar semua ticker tercover ─────
    _fm_full = dict(zip(df_f["TICKER"], pd.to_numeric(df_f["POINT"], errors="coerce").fillna(0).astype(int)))
    _tm_full = dict(zip(df_t["TICKER"], pd.to_numeric(df_t["SCORE"], errors="coerce").fillna(0).astype(int)))
    _pm_full = dict(zip(df_p["TICKER"], pd.to_numeric(df_p["POINT"], errors="coerce").fillna(0).astype(int)))
    fm = {**_fm_full, **dict(zip(fund_f["TICKER"], fund_f["_pt"].fillna(0).astype(int)))}
    tm = {**_tm_full, **dict(zip(tech_f["TICKER"], tech_f["_pt"].fillna(0).astype(int)))}
    pm = {**_pm_full, **dict(zip(pro_f["TICKER"],  pro_f["_pt"].fillna(0).astype(int)))}

    # ── Index full CSV by TICKER for data lookup ─────────────────────────
    fi = df_f.set_index("TICKER")
    ti = df_t.set_index("TICKER")
    pi = df_p.set_index("TICKER")

    rows = []
    for t in cands:
        f_pts  = fm.get(t, 0)
        t_pts  = tm.get(t, 0)
        p_pts  = pm.get(t, 0)
        master = f_pts + t_pts + p_pts
        freq   = freq_map[t]

        # ── Pull values from CSV ─────────────────────────────────────────
        fr = fi.loc[t] if t in fi.index else None
        tr = ti.loc[t] if t in ti.index else None
        pr = pi.loc[t] if t in pi.index else None

        price    = _pn(fr["PRICE"]         if fr is not None else None)
        fair_val = _pn(fr["FAIR VAL"]      if fr is not None else None)
        mos      = _pn(fr["MOS (%)"]       if fr is not None else None)
        dy       = _pn(fr["DIV YIELD (%)"] if fr is not None else None)
        rsi      = _pn(tr["RSI"]           if tr is not None else None)
        atr      = _pn(pr["ATR"]           if pr is not None else None)

        # Fallback price dari technical jika fundamental kosong
        if price is None:
            price = _pn(tr["PRICE"] if tr is not None else None)

        # ── TP: fair value jika > price+5%, else +15% ────────────────────
        if price and fair_val and fair_val > price * 1.05:
            tp_price = fair_val
        elif price:
            tp_price = price * 1.15
        else:
            tp_price = None

        # ── SL: 2×ATR below price, fallback −5% ─────────────────────────
        if price and atr and atr > 0:
            sl_price = price - 2 * atr
        elif price:
            sl_price = price * 0.95
        else:
            sl_price = None

        rows.append({
            "TICKER":      t,
            "PRICE":       price,
            "TOTAL_SCORE": master,
            "FREQ":        freq,
            "IN_FUND":     f_pts,
            "IN_PROF":     p_pts,
            "IN_TECH":     t_pts,
            "MOS":         mos,
            "DIV_YIELD":   dy,
            "RSI":         rsi,
            "TP":          tp_price,
            "SL":          sl_price,
        })

    # ── Step 3: Sort — FREQ desc → TOTAL_SCORE desc → Top 5 ─────────────
    rows.sort(key=lambda x: (x["FREQ"], x["TOTAL_SCORE"]), reverse=True)
    return rows[:5], None




def _render_conviction_table(rows):
    """Render a styled HTML table matching the reference image."""

    def _col_score(v, mx):
        pct = v/mx if mx else 0
        if pct >= 0.7: return "#4ade80"
        if pct >= 0.4: return "#fbbf24"
        return "#f87171"

    def _col_rsi(v):
        if v is None: return "#94a3b8"
        if v < 30: return "#4ade80"
        if v > 70: return "#f87171"
        return "#fbbf24"

    def _col_mos(v):
        if v is None: return "#94a3b8"
        if v > 20: return "#4ade80"
        if v > 0:  return "#fbbf24"
        return "#f87171"

    def _col_dy(v):
        if v is None: return "#94a3b8"
        if v > 4: return "#4ade80"
        if v > 1: return "#fbbf24"
        return "#94a3b8"

    def _fmt_price(v):
        return f"Rp {v:,.0f}" if v else "—"

    # Table CSS — solid dark background, maximum contrast
    th = """
<style>
.ctp-wrap {
    overflow-x: auto;
    margin: 1rem 0;
    background: #0d1117;
    border-radius: 14px;
    border: 1px solid rgba(255,255,255,0.1);
    padding: 0.5rem;
}
.ctp-table {
    width: 100%;
    border-collapse: collapse;
    font-family: 'Inter', 'Segoe UI', sans-serif;
    font-size: 0.8rem;
    background: #0d1117;
}
/* ─── HEADER ─── */
.ctp-table thead tr {
    background: #161b22;
}
.ctp-table th {
    background: #161b22;
    color: #8b949e;
    font-size: 0.63rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 1.2px;
    padding: 11px 13px;
    text-align: center;
    border-bottom: 2px solid #30363d;
    white-space: nowrap;
}
/* Column-specific header colors */
.ctp-table th:nth-child(1)  { color: #58a6ff; border-bottom-color: #58a6ff66; }  /* TICKER */
.ctp-table th:nth-child(2)  { color: #ffffff; border-bottom-color: #ffffff44; }  /* PRICE */
.ctp-table th:nth-child(11) { color: #3fb950; border-bottom-color: #3fb95066; }  /* TP */
.ctp-table th:nth-child(12) { color: #f85149; border-bottom-color: #f8514966; }  /* SL */
/* ─── CELLS ─── */
.ctp-table td {
    background: #0d1117;
    color: #c9d1d9;
    padding: 11px 13px;
    text-align: center;
    font-weight: 600;
    border-bottom: 1px solid #21262d;
    white-space: nowrap;
}
.ctp-table tbody tr:hover td {
    background: #1c2333 !important;
}
/* ─── TRIPLE-LOCK ROW (3×) ─── */
.ctp-table tr.ctp-triple td {
    background: #0f2a2a !important;
    border-bottom: 1px solid #1a3a3a !important;
}
.ctp-table tr.ctp-triple:hover td {
    background: #163535 !important;
}
/* ─── TICKER ─── */
.ctp-ticker {
    font-weight: 900 !important;
    font-size: 0.9rem !important;
    color: #58a6ff !important;
    text-shadow: 0 0 10px rgba(88,166,255,0.5);
    letter-spacing: 0.5px;
}
/* ─── PRICE ─── */
.ctp-price {
    font-weight: 800 !important;
    color: #ffffff !important;
    text-shadow: 0 0 8px rgba(255,255,255,0.25);
}
/* ─── FREQ BADGES ─── */
.ctp-freq-3 {
    display: inline-block;
    background: #0d3b2e;
    color: #3fb950;
    border: 1px solid #3fb95066;
    border-radius: 6px;
    padding: 3px 9px;
    font-size: 0.7rem;
    font-weight: 800;
}
.ctp-freq-2 {
    display: inline-block;
    background: #2d2200;
    color: #d29922;
    border: 1px solid #d2992255;
    border-radius: 6px;
    padding: 3px 9px;
    font-size: 0.7rem;
    font-weight: 800;
}
/* ─── SCORE POINTS ─── */
.ctp-pts {
    font-size: 0.8rem;
    font-weight: 700;
}
/* ─── TP (Target Price) ─── */
.ctp-tp {
    color: #3fb950 !important;
    font-weight: 800 !important;
    text-shadow: 0 0 6px rgba(63,185,80,0.4);
}
/* ─── SL (Stop Loss) ─── */
.ctp-sl {
    color: #f85149 !important;
    font-weight: 800 !important;
    text-shadow: 0 0 6px rgba(248,81,73,0.35);
}
</style>
<div class="ctp-wrap"><table class="ctp-table">
<thead><tr>
  <th>TICKER</th>
  <th>💰 PRICE</th>
  <th>⭐ TOTAL SCORE</th>
  <th>🔗 FREQ</th>
  <th>📊 IN_FUND</th>
  <th>⚡ IN_PROF</th>
  <th>📈 IN_TECH</th>
  <th>🎯 MOS</th>
  <th>💎 DIV YIELD</th>
  <th>📡 RSI</th>
  <th>🎯 Target (TP)</th>
  <th>🛡️ Stop Loss</th>
</tr></thead>
<tbody>
"""

    tbody = ""
    for row in rows:
        freq      = row["FREQ"]
        t         = row["TICKER"]
        price     = row["PRICE"]
        master    = row["TOTAL_SCORE"]
        f_pts     = row["IN_FUND"]
        p_pts     = row["IN_PROF"]
        t_pts     = row["IN_TECH"]
        mos       = row["MOS"]
        dy        = row["DIV_YIELD"]
        rsi       = row["RSI"]
        tp        = row["TP"]
        sl        = row["SL"]

        row_cls   = 'ctp-triple' if freq == 3 else ''
        freq_lbl  = f'<span class="ctp-freq-3">🎯 3×</span>' if freq == 3 else f'<span class="ctp-freq-2">⚡ 2×</span>'
        s_col     = _col_score(master, 26)
        rsi_col   = _col_rsi(rsi)
        mos_col   = _col_mos(mos)
        dy_col    = _col_dy(dy)

        f_mos  = (f"+{mos:.1f}%" if mos > 0 else f"{mos:.1f}%") if mos is not None else "—"
        f_dy   = f"{dy:.1f}%" if dy is not None else "—"
        f_rsi  = f"{rsi:.1f}" if rsi is not None else "—"
        f_tp   = _fmt_price(tp) + (f"<br><span style='font-size:0.62rem;color:#86efac;'>+{(tp-price)/price*100:.1f}%</span>" if tp and price else "") if tp else "—"
        f_sl   = _fmt_price(sl) + (f"<br><span style='font-size:0.62rem;color:#fca5a5;'>{(sl-price)/price*100:.1f}%</span>" if sl and price else "") if sl else "—"

        tbody += f"""
<tr class="{row_cls}">
  <td class="ctp-ticker">{t}</td>
  <td class="ctp-price">{_fmt_price(price)}</td>
  <td class="ctp-pts" style="color:{s_col};">{master} pt</td>
  <td>{freq_lbl}</td>
  <td class="ctp-pts" style="color:{_col_score(f_pts,8)};">{f_pts}/8</td>
  <td class="ctp-pts" style="color:{_col_score(p_pts,10)};">{p_pts}/10</td>
  <td class="ctp-pts" style="color:{_col_score(t_pts,8)};">{t_pts}/8</td>
  <td style="color:{mos_col};">{f_mos}</td>
  <td style="color:{dy_col};">{f_dy}</td>
  <td style="color:{rsi_col};">{f_rsi}</td>
  <td class="ctp-tp">{f_tp}</td>
  <td class="ctp-sl">{f_sl}</td>
</tr>"""


    closing = """</tbody></table></div>"""
    return th + tbody + closing


# ── Conviction Trading Plan — Button Trigger ──────────────────────────────
_csv_base   = os.path.dirname(os.path.abspath(__file__))
_csv_all_ok = all(os.path.exists(os.path.join(_csv_base, f))
                  for f in ["fundamental.csv", "technical.csv", "pro_technical.csv"])

# ── Section header (always visible when any CSV exists) ──
_any_csv = any(os.path.exists(os.path.join(_csv_base, f))
               for f in ["fundamental.csv","technical.csv","pro_technical.csv"])

if _any_csv:
    st.markdown("---")
    st.markdown("""
    <div class="hc-header">
        <div style="font-size:1.6rem;margin-bottom:0.3rem;">🎯</div>
        <h2>Conviction Trading Plan</h2>
       
    </div>
    """, unsafe_allow_html=True)

    # ── Status CSV ────────────────────────────────────────────────────────
    _col1, _col2, _col3 = st.columns(3)
    for _col, _fname, _label in [
        (_col1, "fundamental.csv",   "📊 Fundamental"),
        (_col2, "technical.csv",     "📈 Technical"),
        (_col3, "pro_technical.csv", "⚡ Pro Technical"),
    ]:
        _exists = os.path.exists(os.path.join(_csv_base, _fname))
        _status = "✅ Ready" if _exists else "❌ Belum ada"
        _color  = "#4ade80" if _exists else "#f87171"
        _col.markdown(
            f'<div style="text-align:center;padding:0.5rem;border-radius:8px;'
            f'background:rgba(255,255,255,0.04);border:1px solid {_color}44;">'
            f'<div style="font-size:0.7rem;color:{_color};font-weight:700;">{_label}</div>'
            f'<div style="font-size:0.62rem;color:rgba(255,255,255,0.4);">{_status}</div>'
            f'</div>',
            unsafe_allow_html=True
        )

    st.markdown("<div style='height:0.6rem'></div>", unsafe_allow_html=True)

    # ── Filter controls ───────────────────────────────────────────────────
    st.markdown(
        '<div style="font-size:0.7rem;font-weight:700;color:rgba(255,255,255,0.5);'
        'text-transform:uppercase;letter-spacing:1px;margin-bottom:0.4rem;">'
        '⚙️ Filter Threshold</div>',
        unsafe_allow_html=True
    )
    _fc1, _fc2, _fc3, _fc4 = st.columns([1.2, 1, 1, 1.8])

    with _fc1:
        st.markdown('<div style="font-size:0.68rem;color:#58a6ff;font-weight:700;margin-bottom:2px;">📊 FUND ≥ POINT</div>', unsafe_allow_html=True)
        _fund_thr = st.selectbox(
            label="fund_thr",
            options=[2, 3, 4, 5, 6],
            index=2,          # default = 4
            key="sel_fund_thr",
            label_visibility="collapsed",
        )

    with _fc2:
        st.markdown('<div style="font-size:0.68rem;color:#d29922;font-weight:700;margin-bottom:2px;">📈 TECH ≥ SCORE</div>', unsafe_allow_html=True)
        _tech_thr = st.selectbox(
            label="tech_thr",
            options=[3, 4, 5, 6],
            index=1,          # default = 4
            key="sel_tech_thr",
            label_visibility="collapsed",
        )

    with _fc3:
        st.markdown('<div style="font-size:0.68rem;color:#bc8cff;font-weight:700;margin-bottom:2px;">⚡ PRO ≥ POINT</div>', unsafe_allow_html=True)
        _pro_thr = st.selectbox(
            label="pro_thr",
            options=[4, 5, 6, 7, 8],
            index=2,          # default = 6
            key="sel_pro_thr",
            label_visibility="collapsed",
        )

    with _fc4:
        st.markdown('<div style="font-size:0.68rem;color:rgba(255,255,255,0.3);margin-bottom:2px;">&nbsp;</div>', unsafe_allow_html=True)
        _run_plan = st.button(
            "🎯 Run Conviction Plan",
            key="btn_conviction_plan",
            disabled=not _csv_all_ok,
            help="Klik untuk menghitung irisan 5 saham terbaik" if _csv_all_ok
                 else "Jalankan ketiga analisa agar semua CSV tersedia",
            use_container_width=True,
        )

    if not _csv_all_ok:
        _missing = [f for f in ["fundamental.csv","technical.csv","pro_technical.csv"]
                    if not os.path.exists(os.path.join(_csv_base, f))]
        st.info(f"⏳ CSV belum lengkap: **{', '.join(_missing)}**")

    # ── Run & cache ───────────────────────────────────────────────────────
    _thr_key    = (_fund_thr, _tech_thr, _pro_thr)
    _cached_thr = st.session_state.get("conviction_plan_thr")

    # Auto-run: tombol diklik ATAU threshold berubah (termasuk saat pertama kali)
    _need_run = _run_plan or (_csv_all_ok and _cached_thr != _thr_key)

    if _need_run and _csv_all_ok:
        with st.spinner(f"Menghitung Irisan (Top 15 Fund ∩ (Top 15 Tech ∪ Top 15 Pro))…"):
            _plan, _err = _build_conviction_plan(
                fund_thr=_fund_thr,
                tech_thr=_tech_thr,
                pro_thr=_pro_thr,
            )
        st.session_state["conviction_plan"]       = _plan
        st.session_state["conviction_plan_error"] = _err
        st.session_state["conviction_plan_thr"]   = _thr_key

    # ── Display ───────────────────────────────────────────────────────────
    _cached_plan = st.session_state.get("conviction_plan")
    _cached_err  = st.session_state.get("conviction_plan_error")
    _cached_thr  = st.session_state.get("conviction_plan_thr")

    if _cached_err:
        st.warning(f"⚠️ {_cached_err}")
    elif _cached_plan:
        # Label threshold aktif
        _ft, _tt, _pt = _cached_thr if _cached_thr else (4, 4, 6)
        st.markdown(
            f'<div style="font-size:0.68rem;color:rgba(255,255,255,0.35);margin:0.4rem 0 0.2rem;padding:0 0.3rem;">'
            f'📌 Hasil Irisan (Top 5) untuk: FUND ≥ {_ft} &nbsp;·&nbsp; TECH ≥ {_tt} &nbsp;·&nbsp; PRO ≥ {_pt}</div>',
            unsafe_allow_html=True
        )
        st.markdown(_render_conviction_table(_cached_plan), unsafe_allow_html=True)
        st.markdown(
            '<div style="font-size:0.62rem;color:rgba(255,255,255,0.3);margin-top:0.4rem;padding:0 0.5rem;">'
            '🎯 3× = (Top 15 FUND + TECH + PRO) &nbsp;·&nbsp; ⚡ 2× = (Top 15 FUND + TECH) <i>atau</i> (FUND + PRO) &nbsp;·&nbsp; '
            'TP = Fair Value / +15% &nbsp;·&nbsp; SL = 2× ATR / −5%'
            '</div>',
            unsafe_allow_html=True
        )

    elif _csv_all_ok and not _run_plan:
        st.markdown(
            '<div style="text-align:center;padding:1.5rem;color:rgba(255,255,255,0.3);'
            'border:1px dashed rgba(255,255,255,0.1);border-radius:10px;margin-top:0.5rem;">'
            '<div style="font-size:1.5rem">🎯</div>'
            '<div style="font-size:0.8rem;margin-top:0.3rem;">Set threshold lalu klik <b>Run Conviction Plan</b></div>'
            '</div>',
            unsafe_allow_html=True
        )










# ══════════════════════════════════════════════════════════════════════
# MULTI-TICKER SEARCH (paling bawah)
# ══════════════════════════════════════════════════════════════════════


# ─── Multi-Ticker Search ──────────────────────────────────────────────
with st.container():
    st.markdown('<div class="search-box">', unsafe_allow_html=True)
    st.markdown("<h4 style='margin-top:0; color:#ffffff !important; font-size:1.15rem; font-weight:800;'>🔍 Multi-Ticker Search</h4>", unsafe_allow_html=True)

    # ── Gate: hitung berapa analisa sudah dijalankan ──
    _done      = st.session_state.get("analisa_done", set())
    _has_fund  = "fundamental" in _done
    _has_tech  = "technical"   in _done
    _has_pro   = "pro"         in _done
    _total_done = sum([_has_fund, _has_tech, _has_pro])
    _unlocked   = (_total_done >= 3)

    if not _unlocked:
        # ── LOCKED STATE: tampilkan progress ──
        def _step_html(done, label, icon):
            if done:
                return (
                    f'<div style="display:flex;align-items:center;gap:0.75rem;padding:0.7rem 1rem;'
                    f'border-radius:10px;background:rgba(16,185,129,0.12);border:1px solid rgba(16,185,129,0.35);margin-bottom:0.5rem;">'
                    f'<span style="font-size:1.3rem;">✅</span>'
                    f'<div>'
                    f'<div style="font-size:0.85rem;font-weight:800;color:#4ade80;">{icon} {label}</div>'
                    f'<div style="font-size:0.7rem;color:#64748b;">Selesai — data tersedia</div>'
                    f'</div>'
                    f'</div>'
                )
            else:
                return (
                    f'<div style="display:flex;align-items:center;gap:0.75rem;padding:0.7rem 1rem;'
                    f'border-radius:10px;background:rgba(100,116,139,0.08);border:1px solid rgba(100,116,139,0.2);margin-bottom:0.5rem;">'
                    f'<span style="font-size:1.3rem;opacity:0.4;">⏳</span>'
                    f'<div>'
                    f'<div style="font-size:0.85rem;font-weight:800;color:#64748b;">{icon} {label}</div>'
                    f'<div style="font-size:0.7rem;color:#475569;">Belum dijalankan</div>'
                    f'</div>'
                    f'</div>'
                )

        _prog_pct  = int(_total_done / 3 * 100)
        _prog_col  = "#22c55e" if _total_done == 3 else ("#f59e0b" if _total_done >= 1 else "#ef4444")

        _lock_html = (
            f'<div style="text-align:center;padding:1.2rem 0 0.6rem 0;">'
            f'<div style="font-size:2.2rem;margin-bottom:0.4rem;">🔒</div>'
            f'<div style="font-size:1rem;font-weight:900;color:#ffffff;margin-bottom:0.2rem;">'
            f'Multi-Ticker Search Terkunci</div>'
            f'<div style="font-size:0.8rem;color:#64748b;margin-bottom:1.2rem;">'
            f'Jalankan <b style="color:#f59e0b;">ketiga analisa utama</b> terlebih dahulu'
            f' agar data menjadi acuan referensi yang akurat. | '
            f'<b style="color:{_prog_col};">{_total_done}/3 selesai</b></div>'
            f'</div>'
            # Progress bar
            f'<div style="background:rgba(255,255,255,0.07);border-radius:8px;height:8px;margin-bottom:1.2rem;overflow:hidden;">'
            f'<div style="height:100%;border-radius:8px;width:{_prog_pct}%;'
            f'background:linear-gradient(90deg,{_prog_col}88,{_prog_col});"></div>'
            f'</div>'
        )
        st.markdown(_lock_html, unsafe_allow_html=True)

        col_s1, col_s2, col_s3 = st.columns(3)
        with col_s1:
            st.markdown(_step_html(_has_fund, "Refresh Fundamental", "🔄"), unsafe_allow_html=True)
        with col_s2:
            st.markdown(_step_html(_has_tech, "Refresh Technical", "📊"), unsafe_allow_html=True)
        with col_s3:
            st.markdown(_step_html(_has_pro,  "Pro Technical", "⚡"), unsafe_allow_html=True)

        st.markdown(
            '<div style="text-align:center;margin-top:1rem;padding:0.6rem;border-radius:8px;'
            'background:rgba(245,158,11,0.08);border:1px solid rgba(245,158,11,0.2);'
            'font-size:0.78rem;color:#f59e0b;">'
            '↓ Scroll ke bawah, jalankan analisa, lalu kembali ke sini untuk menggunakan Multi-Ticker Search'
            '</div>',
            unsafe_allow_html=True
        )

    else:
        # ── UNLOCKED STATE: tampilkan search ──
        st.markdown(
            '<div style="display:flex;align-items:center;gap:0.6rem;margin-bottom:1rem;padding:0.5rem 0.8rem;'
            'background:rgba(16,185,129,0.1);border:1px solid rgba(16,185,129,0.3);border-radius:8px;">'
            '<span style="font-size:1rem;">✅</span>'
            '<span style="font-size:0.78rem;font-weight:700;color:#4ade80;">'
            'Semua analisa selesai — Multi-Ticker Search aktif &amp; siap digunakan sebagai acuan data</span>'
            '</div>',
            unsafe_allow_html=True
        )

        # Merge clean list with favorites to ensure all are selectable
        search_options = sorted(list(set(clean_ticker_list + st.session_state.favorites)))

        col_ms, col_btn = st.columns([5, 1])
        with col_ms:
            search_list = st.multiselect(
                "Pilih Saham (Dropdown)",
                options=search_options,
                default=st.session_state.get("last_search_list", st.session_state.favorites),
                placeholder="Cari & Pilih Saham...",
                help="Pilih satu atau lebih saham dari list untuk dianalisa fundamentalnya."
            )
        with col_btn:
            st.markdown("<br>", unsafe_allow_html=True)
            do_search = st.button("🔍 Analisa", use_container_width=True, type="primary")

        if do_search:
            st.session_state["last_search_list"] = search_list
            st.session_state["search_results_cache"] = None  # reset cache to force refresh

        # Show results from cache or fresh fetch
        active_list = st.session_state.get("last_search_list", [])

        if do_search and active_list:
            search_results = []

            with st.spinner("Menganalisa saham yang dipilih... ⏳"):
                for t in active_list:
                    data = get_stock_data(f"{t}.JK")
                    if data:
                        try:
                            tk = yf.Ticker(f"{t}.JK")
                            hist = tk.history(period="1y") # Need longer history for technicals
                            info = data["raw_info"]
                            
                            if len(hist) >= 2:
                                # ── Price & Trend Calculation ──
                                c_last = data["PRICE"] if data["PRICE"] else hist["Close"].iloc[-1]
                                c_prev = hist["Close"].iloc[-2]
                                change = c_last - c_prev
                                pct_change = (change / c_prev) * 100
                                trend_icon = "🚀 NAIK" if change > 0 else ("📉 TURUN" if change < 0 else "↔️ STAGNAN")
                                trend_class = "trend-up" if change > 0 else ("trend-down" if change < 0 else "")
                                
                                # Div Yield Fix
                                div_rate = info.get("dividendRate") or info.get("trailingAnnualDividendRate")
                                dy_raw = (div_rate / c_last) if div_rate and c_last else (info.get("dividendYield") or info.get("trailingAnnualDividendYield"))
                                
                                # ── Points & Vibe ──
                                raw_vals = {
                                    "MOS (%)": data["MOS_PCT"],
                                    "PER": data["PER"],
                                    "PBV": data["PBV"],
                                    "ROE (%)": data["ROE_PCT"],
                                    "NPM (%)": (info.get("profitMargins") * 100) if info.get("profitMargins") else None,
                                    "DIV YIELD (%)": dy_raw * 100 if dy_raw else None,
                                }
                                search_pts = _compute_points(raw_vals)
                                search_vibe = _get_vibe(data["ROE_PCT"], data["PER"], search_pts)
    
                                # ── Technical Variables (Conviction Plan) ──
                                # Wrapped in its own try/except so any error here
                                # does NOT suppress the fundamental data
                                adx_val = rsi_val = vwap_val = atr_val = None
                                sl_price = c_last * 0.95
                                tp_price_val = data["FAIR_VAL"] if (data["FAIR_VAL"] and data["FAIR_VAL"] > c_last * 1.15) else c_last * 1.15
                                rrr = 0.0
                                
                                try:
                                    close_s = hist["Close"]
                                    high_s  = hist["High"]
                                    low_s   = hist["Low"]
                                    vol_s   = hist["Volume"]
    
                                    # ADX
                                    adx_ser = calc_adx(high_s, low_s, close_s)
                                    adx_val = float(adx_ser.iloc[-1]) if not adx_ser.empty and pd.notna(adx_ser.iloc[-1]) else None
                                    
                                    # RSI
                                    rsi_ser = calc_rsi(close_s)
                                    rsi_val = float(rsi_ser.iloc[-1]) if not rsi_ser.empty and pd.notna(rsi_ser.iloc[-1]) else None
                                    
                                    # VWAP (20-day rolling)
                                    tp_s = (high_s + low_s + close_s) / 3
                                    cum_vol = vol_s.tail(20).cumsum()
                                    cum_tp_vol = (tp_s.tail(20) * vol_s.tail(20)).cumsum()
                                    if cum_vol.iloc[-1] > 0:
                                        vwap_val = float(cum_tp_vol.iloc[-1] / cum_vol.iloc[-1])
                                    
                                    # ATR (14)
                                    tr1 = high_s - low_s
                                    tr2 = (high_s - close_s.shift()).abs()
                                    tr3 = (low_s  - close_s.shift()).abs()
                                    tr  = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
                                    if len(tr) >= 14:
                                        atr_val = float(tr.rolling(14).mean().iloc[-1])
                                    
                                    # SL & TP
                                    if atr_val and atr_val > 0:
                                        sl_price = c_last - (2 * atr_val)
                                    risk   = c_last - sl_price
                                    reward = tp_price_val - c_last
                                    rrr    = reward / risk if risk > 0 else 0.0
    
                                    # ── High Conviction Checklist Signals ──
                                    # MA200
                                    n_ma = min(200, len(close_s))
                                    ma200_val = float(close_s.rolling(n_ma).mean().iloc[-1]) if n_ma >= 20 else None
                                    above_ma200 = (c_last > ma200_val) if ma200_val else False
    
                                    # MA200 Distance % (for Trend Safety)
                                    ma200_dist_pct = ((c_last - ma200_val) / ma200_val * 100) if ma200_val else None
    
                                    # Golden Cross (MA20 > MA50)
                                    ma20_val = float(close_s.rolling(20).mean().iloc[-1]) if len(close_s) >= 20 else None
                                    ma50_val = float(close_s.rolling(50).mean().iloc[-1]) if len(close_s) >= 50 else None
                                    golden_cross = (ma20_val > ma50_val) if (ma20_val and ma50_val) else False
    
                                except Exception:
                                    above_ma200    = False
                                    golden_cross   = False
                                    ma200_dist_pct = None
                                    pass  # keep the None/fallback values
    
                                # ── Sector Vibe mapping ──
                                _SECTOR_MAP = {
                                    # Perbankan
                                    "BBCA":"🏦 Banking", "BMRI":"🏦 Banking", "BBRI":"🏦 Banking",
                                    "BBNI":"🏦 Banking", "BBTN":"🏦 Banking", "BNGA":"🏦 Banking",
                                    "NISP":"🏦 Banking", "MEGA":"🏦 Banking",
                                    # Energi & Tambang
                                    "ADRO":"⚡ Energy",  "PTBA":"⚡ Energy",  "PGAS":"⚡ Energy",
                                    "BYAN":"⚡ Energy",  "HRUM":"⛏️ Mining",  "ITMG":"⛏️ Mining",
                                    "ANTM":"⛏️ Mining",  "MDKA":"⛏️ Mining",  "AMMN":"⛏️ Mining",
                                    "ESSA":"⚡ Energy",
                                    # Konsumer & Ritel
                                    "ICBP":"🛒 Consumer","UNVR":"🛒 Consumer","HMSP":"🛒 Consumer",
                                    "INDF":"🛒 Consumer","MYOR":"🛒 Consumer","SIDO":"🛒 Consumer",
                                    "ACES":"🏠 Retail",  "MAPI":"🏠 Retail",
                                    # Teknologi & Telko
                                    "TLKM":"📡 Telco",   "EXCL":"📡 Telco",   "ISAT":"📡 Telco",
                                    "TOWR":"📡 Telco",   "GOTO":"💻 Tech",
                                    # Industri & Material
                                    "ASII":"🏭 Industri","SMGR":"🏗️ Material","INKP":"🏗️ Material",
                                    "TKIM":"🏗️ Material","CPIN":"🏗️ Material",
                                    # Properti
                                    "BSDE":"🏢 Properti","SMRA":"🏢 Properti","PWON":"🏢 Properti",
                                    # Kesehatan
                                    "KLBF":"💊 Healthcare",
                                }
                                sector_vibe = _SECTOR_MAP.get(t, "📈 General")
    
                                # ── Cash Flow Health (CF > 0 = clean ROE) ──
                                try:
                                    op_cf = info.get("operatingCashflow") or info.get("totalCashFromOperatingActivities")
                                    cf_positive = bool(op_cf and op_cf > 0)
                                except Exception:
                                    cf_positive = False
    
                                # ── SL Room % ──
                                sl_room_pct = ((c_last - sl_price) / c_last * 100) if sl_price and c_last else None
    
                                search_results.append({
                                    "TICKER": t,
                                    "PRICE": c_last,
                                    "CHANGE": change,
                                    "PCT": pct_change,
                                    "TREND": trend_icon,
                                    "CLASS": trend_class,
                                    "FAIR": data["FAIR_VAL"],
                                    "MOS": data["MOS_PCT"],
                                    "PBV": data["PBV"],
                                    "PER": data["PER"],
                                    "DY": dy_raw * 100 if dy_raw else None,
                                    "ROE": data["ROE_PCT"],
                                    "VIBE": search_vibe,
                                    "POINTS": search_pts,
                                    "ADX": adx_val,
                                    "RSI": rsi_val,
                                    "VWAP": vwap_val,
                                    "ATR": atr_val,
                                    "SL": sl_price,
                                    "TP": tp_price_val,
                                    "RRR": rrr,
                                    "ABOVE_MA200": above_ma200,
                                    "GOLDEN_CROSS": golden_cross,
                                    "MA200_DIST": ma200_dist_pct,
                                    "SECTOR": sector_vibe,
                                    "CF_POSITIVE": cf_positive,
                                    "SL_ROOM": sl_room_pct,
                                })
                        except Exception:
                            continue

                if search_results:
                    for res in search_results:
                        sign    = "+" if res['CHANGE'] > 0 else ""
                        chg_dir = "up" if res['CHANGE'] > 0 else ("down" if res['CHANGE'] < 0 else "flat")
        
                        # ── Formatters ──
                        f_price = f"Rp {res['PRICE']:,.0f}"
                        f_fair  = f"Rp {res['FAIR']:,.0f}" if res['FAIR'] else "N/A"
                        f_mos   = f"{res['MOS']:.1f}%" if res['MOS'] is not None else "N/A"
                        f_pbv   = f"{res['PBV']:.2f}x" if res['PBV'] else "N/A"
                        f_per   = f"{res['PER']:.1f}x" if res['PER'] else "N/A"
                        f_dy    = f"{res['DY']:.1f}%" if res['DY'] else "N/A"
                        f_roe   = f"{res['ROE']:.1f}%" if res['ROE'] else "N/A"
                        f_adx   = f"{res['ADX']:.1f}" if res['ADX'] is not None else "N/A"
                        f_rsi   = f"{res['RSI']:.1f}" if res['RSI'] is not None else "N/A"
                        f_vwap  = f"Rp {res['VWAP']:,.0f}" if res['VWAP'] is not None else "N/A"
                        f_atr   = f"{res['ATR']:,.0f}" if res['ATR'] is not None else "N/A"
                        f_sl    = f"Rp {res['SL']:,.0f}" if res['SL'] is not None else "N/A"
                        f_tp    = f"Rp {res['TP']:,.0f}" if res['TP'] is not None else "N/A"
                        f_rrr   = f"1 : {res['RRR']:.1f}" if res['RRR'] else "N/A"
        
                        # ── Trend symbol ──
                        if res['RSI'] is not None and res['RSI'] > 55 and res.get('GOLDEN_CROSS'):
                            trend_sym = "⬆️ BREAKOUT"
                        elif res['CHANGE'] > 0:
                            trend_sym = "↗️ NAIK"
                        elif res['CHANGE'] < 0:
                            trend_sym = "↘️ TURUN"
                        else:
                            trend_sym = "↔️ STAGNAN"
        
                        # ── Vibe color ──
                        if "PROFESSIONAL" in res['VIBE']:
                            v_color = "#60a5fa"; v_bg = "rgba(96,165,250,0.12)"; v_border = "rgba(96,165,250,0.35)"
                        elif "TRAP" in res['VIBE']:
                            v_color = "#f87171"; v_bg = "rgba(248,113,113,0.12)"; v_border = "rgba(248,113,113,0.35)"
                        elif "QUALITY" in res['VIBE']:
                            v_color = "#c4b5fd"; v_bg = "rgba(196,181,253,0.12)"; v_border = "rgba(196,181,253,0.35)"
                        elif "VALUE" in res['VIBE']:
                            v_color = "#34d399"; v_bg = "rgba(52,211,153,0.12)"; v_border = "rgba(52,211,153,0.35)"
                        else:
                            v_color = "#94a3b8"; v_bg = "rgba(148,163,184,0.1)"; v_border = "rgba(148,163,184,0.25)"
        
                        # ── MOS color ──
                        mos_color = "#4ade80" if res['MOS'] and res['MOS'] > 20 else (
                            "#f87171" if res['MOS'] and res['MOS'] < 0 else "#e2e8f0")
        
                        # ── Change badge ──
                        chg_cls = f"sc2-change-{chg_dir}"
                        chg_txt = f"{trend_sym} {sign}{res['CHANGE']:,.0f} ({sign}{res['PCT']:.2f}%)"
        
                        # ── [1] CONFIDENCE LEVEL ──
                        fund_strong  = bool(res['ROE'] and res['ROE'] > 15 and res['MOS'] and res['MOS'] > 0)
                        tech_strong  = bool(res.get('ABOVE_MA200') and res.get('GOLDEN_CROSS') and res['ADX'] and res['ADX'] > 20)
                        fund_ok_only = bool(res['ROE'] and res['ROE'] > 15 and (not res.get('ABOVE_MA200')))
                        speculative  = bool((res['ROE'] is None or (res['ROE'] and res['ROE'] < 5)) and res['POINTS'] and res['POINTS'] >= 4)
                        if fund_strong and tech_strong:
                            conf_label = "✦ HIGH CONFIDENCE"
                            conf_color = "#10b981"; conf_bg = "rgba(16,185,129,0.12)"; conf_border = "rgba(16,185,129,0.5)"
                            conf_glow  = "0 0 18px rgba(16,185,129,0.25)"
                        elif fund_ok_only or (fund_strong and not tech_strong):
                            conf_label = "◈ MODERATE"
                            conf_color = "#f59e0b"; conf_bg = "rgba(245,158,11,0.12)"; conf_border = "rgba(245,158,11,0.5)"
                            conf_glow  = "0 0 14px rgba(245,158,11,0.18)"
                        elif speculative:
                            conf_label = "◉ SPECULATIVE"
                            conf_color = "#e11d48"; conf_bg = "rgba(225,29,72,0.12)"; conf_border = "rgba(225,29,72,0.5)"
                            conf_glow  = "0 0 14px rgba(225,29,72,0.18)"
                        else:
                            conf_label = "◌ WATCH ONLY"
                            conf_color = "#64748b"; conf_bg = "rgba(100,116,139,0.1)"; conf_border = "rgba(100,116,139,0.35)"
                            conf_glow  = "none"
        
                        # ── [2] MA200 TREND SAFETY ──
                        ma_dist = res.get('MA200_DIST')
                        if ma_dist is not None:
                            f_ma_dist = f"+{ma_dist:.1f}%" if ma_dist >= 0 else f"{ma_dist:.1f}%"
                            if ma_dist > 20:
                                ma_safety_lbl = "⚠️ EXTENDED"; ma_safety_col = "#f59e0b"
                                ma_safety_sub = "Rawan Profit Taking"
                            elif ma_dist > 5:
                                ma_safety_lbl = "✅ ABOVE MA200"; ma_safety_col = "#4ade80"
                                ma_safety_sub = "Trend Bullish"
                            elif -3 <= ma_dist <= 5:
                                ma_safety_lbl = "🎯 LOW RISK ENTRY"; ma_safety_col = "#60a5fa"
                                ma_safety_sub = "Bouncing di MA200"
                            elif ma_dist < -10:
                                ma_safety_lbl = "🔴 DOWNTREND"; ma_safety_col = "#f87171"
                                ma_safety_sub = "Di Bawah MA200"
                            else:
                                ma_safety_lbl = "🟡 SIDEWAYS"; ma_safety_col = "#fbbf24"
                                ma_safety_sub = "Konsolidasi"
                        else:
                            f_ma_dist = "N/A"; ma_safety_lbl = "—"; ma_safety_col = "#64748b"; ma_safety_sub = ""
        
                        # ── [3] QUALITY SCORE ──
                        dy_val     = res.get('DY') or 0
                        cf_pos     = res.get('CF_POSITIVE', False)
                        dy_ok      = bool(dy_val and dy_val > 5)
                        roe_clean  = bool(res['ROE'] and res['ROE'] > 10 and cf_pos)  # ROE bersih = CF positif
                        per_ok     = bool(res['PER'] and res['PER'] < 15)
                        q_score    = sum([dy_ok, roe_clean, per_ok, cf_pos])
                        q_bar_pct  = int((q_score / 4) * 100)
                        q_color    = "#22c55e" if q_score >= 3 else ("#f59e0b" if q_score >= 2 else "#ef4444")
                        dy_color   = "#4ade80" if dy_val > 5 else ("#fbbf24" if dy_val > 2 else "#94a3b8")
                        cf_icon    = "✓ CF+" if cf_pos else "✕ CF?"
                        cf_col     = "#4ade80" if cf_pos else "#f87171"
        
                        # ── [4] SL ROOM BAR ──
                        sl_room    = res.get('SL_ROOM')
                        if sl_room is not None:
                            sl_room_bar_w = min(sl_room * 5, 100)   # scale: 20% room = full bar
                            sl_room_txt   = f"{sl_room:.1f}%"
                            if sl_room <= 5:
                                sl_room_col = "#4ade80"; sl_room_lbl = "Risiko Minimal ✓"
                            elif sl_room <= 10:
                                sl_room_col = "#fbbf24"; sl_room_lbl = "Risiko Sedang"
                            else:
                                sl_room_col = "#f87171"; sl_room_lbl = "Risiko Lebar"
                        else:
                            sl_room_bar_w = 0; sl_room_txt = "N/A"; sl_room_col = "#64748b"; sl_room_lbl = ""
        
                        # ── [5] TRIPLE-A BUY CHECKLIST ──
                        tpl_analysis    = bool(res['POINTS'] and res['POINTS'] >= 4)
                        tpl_accuracy    = bool(res['ROE'] and res['ROE'] > 10 and cf_pos and res['PER'] and res['PER'] < 20)
                        tpl_afford      = bool(sl_room is not None and sl_room <= 8 and (ma_dist is not None and -5 <= ma_dist <= 15))
                        triple_a_score  = sum([tpl_analysis, tpl_accuracy, tpl_afford])
                        if triple_a_score == 3:
                            ta_color= "#10b981"; ta_label = "🏆 SANGAT LAYAK BELI"
                        elif triple_a_score == 2:
                            ta_color= "#f59e0b"; ta_label = "⚡ LAYAK DIPERTIMBANGKAN"
                        else:
                            ta_color= "#64748b"; ta_label = "⏳ BELUM MEMENUHI SYARAT"
        
                        # ── Conviction checklist ──
                        roe_ok    = bool(res['ROE'] and res['ROE'] > 15)
                        mos_ok    = bool(res['MOS'] is not None and res['MOS'] > 0)
                        score_ok  = bool(res['POINTS'] and res['POINTS'] >= 4)
                        ma200_ok  = bool(res.get('ABOVE_MA200', False))
                        gcross_ok = bool(res.get('GOLDEN_CROSS', False))
                        rrr_ok    = bool(res['RRR'] and res['RRR'] >= 2)
        
                        conv_score = sum([roe_ok, mos_ok, score_ok, ma200_ok, gcross_ok, rrr_ok])
                        conv_pct   = int((conv_score / 6) * 100)
                        if conv_score >= 5:
                            conv_color = "#4ade80"; conv_label = "🔥 ULTRA SETUP"
                            bar_color  = "#22c55e"
                        elif conv_score >= 3:
                            conv_color = "#fbbf24"; conv_label = "⚡ PROMISING"
                            bar_color  = "#f59e0b"
                        else:
                            conv_color = "#f87171"; conv_label = "⚠️ BELUM KUAT"
                            bar_color  = "#ef4444"
        
                        def _ci2(passed, label, detail=""):
                            cls  = "pass" if passed else "fail"
                            icon = "✓" if passed else "✕"
                            return (
                                f'<div class="sc2-ci {cls}">'
                                f'<span class="sc2-ci-icon">{icon}</span>'
                                f'<span class="sc2-ci-text">{label}</span>'
                                f'<span class="sc2-ci-detail">{detail}</span>'
                                f'</div>'
                            )
        
                        adx_lbl = ("Strong" if res['ADX'] and res['ADX'] > 25 else
                                   ("Moderate" if res['ADX'] and res['ADX'] > 20 else "Weak")) if res['ADX'] else "N/A"
                        rsi_lbl = ("Overbought" if res['RSI'] and res['RSI'] > 70 else
                                   ("Oversold" if res['RSI'] and res['RSI'] < 30 else "Neutral")) if res['RSI'] else "N/A"
                        rsi_col = ("#f87171" if res['RSI'] and res['RSI'] > 70 else
                                   ("#4ade80" if res['RSI'] and res['RSI'] < 30 else "#e2e8f0")) if res['RSI'] else "#64748b"
        
                        # ── NEWS SECTION ───────────────────────────────────
                        _news_items = _fetch_news(res["TICKER"])
                        if _news_items:
                            _news_rows = ""
                            _src_icons = {
                                "cnbcindonesia": "📺", "bloombergtechnoz": "🌐",
                                "kontan": "📰", "bisnis": "📰", "idxchannel": "🏦",
                                "stockbit": "💬", "investing": "📊", "katadata": "📋",
                            }
                            for _n in _news_items:
                                _s    = _n["source"].lower()
                                _ico  = next((v for k,v in _src_icons.items() if k in _s), "📄")
                                _src  = _n["source"] or "News"
                                _ttl  = _n["title"][:95] + "…" if len(_n["title"]) > 95 else _n["title"]
                                _age  = _n["age"]
                                _url  = _n["url"]
                                _news_rows += (
                                    f'<a href="{_url}" target="_blank" style="text-decoration:none;">'
                                    f'<div style="display:flex;align-items:flex-start;gap:0.6rem;'
                                    f'padding:0.55rem 0.7rem;border-radius:7px;margin-bottom:0.35rem;'
                                    f'background:rgba(255,255,255,0.04);'
                                    f'border:1px solid rgba(255,255,255,0.07);'
                                    f'transition:background 0.2s;cursor:pointer;">'
                                    f'<span style="font-size:1.1rem;flex-shrink:0;margin-top:1px;">{_ico}</span>'
                                    f'<div style="flex:1;min-width:0;">'
                                    f'<div style="font-size:0.74rem;font-weight:600;color:#e2e8f0;'
                                    f'line-height:1.35;word-break:break-word;">{_ttl}</div>'
                                    f'<div style="font-size:0.63rem;color:#64748b;margin-top:3px;">'
                                    f'<span style="color:#94a3b8;font-weight:600;">{_src}</span>'
                                    + (f' &nbsp;·&nbsp; {_age}' if _age else "") +
                                    f'</div></div></div></a>'
                                )
                            html_news = (
                                f'<div style="padding:0.8rem 0.9rem 0.6rem;'
                                f'border-top:1px solid rgba(255,255,255,0.07);'
                                f'background:rgba(0,0,0,0.25);">'
                                f'<div style="font-size:0.65rem;font-weight:800;text-transform:uppercase;'
                                f'letter-spacing:1.2px;color:#475569;margin-bottom:0.5rem;">'
                                f'📰 Berita Terkait &nbsp;'
                                f'<span style="font-weight:400;color:#334155;font-size:0.6rem;">'
                                f'via Google News · CNBC ID · Bloomberg · Kontan · Bisnis · IDX</span></div>'
                                + _news_rows +
                                f'</div>'
                            )
                        else:
                            html_news = ""

                        html_card = (
                            f'<div class="sc2-card" style="box-shadow:{conf_glow},0 4px 20px rgba(0,0,0,0.5);">'

                            # ── CONFIDENCE + SECTOR STRIP ──
                            f'<div class="sc2-conf-strip" style="background:{conf_bg};border-bottom:1px solid {conf_border};">'
                            f'<div class="sc2-conf-left">'
                            f'<span class="sc2-conf-badge" style="color:{conf_color};border-color:{conf_border};">{conf_label}</span>'
                            f'<span class="sc2-sector-tag">{res.get("SECTOR","📈 General")}</span>'
                            f'</div>'
                            f'<div class="sc2-triple-a" style="color:{ta_color};border-color:{ta_color}55;">{ta_label}</div>'
                            f'</div>'

                            # ── HEADER ROW ──
                            f'<div class="sc2-header">'
                            f'<span class="sc2-ticker-badge">{res["TICKER"]}</span>'
                            f'<span class="sc2-price">{f_price}</span>'
                            f'<span class="{chg_cls}">{chg_txt}</span>'
                            f'<span class="sc2-vibe" style="color:{v_color};background:{v_bg};border:1px solid {v_border};">'
                            f'{res["VIBE"]}</span>'
                            f'</div>'

                            # ── BODY: Two panels ──
                            f'<div class="sc2-body">'

                            # ── LEFT: Fundamental + Quality ──
                            f'<div class="sc2-panel sc2-panel-left">'
                            f'<div class="sc2-panel-title fund">📊 Fundamental</div>'
                            f'<div class="sc2-metrics-grid">'
                            f'<div class="sc2-metric"><div class="sc2-m-label">Fair Value</div>'
                            f'<div class="sc2-m-val blue">{f_fair}</div></div>'
                            f'<div class="sc2-metric"><div class="sc2-m-label">MOS</div>'
                            f'<div class="sc2-m-val" style="color:{mos_color};">{f_mos}</div></div>'
                            f'<div class="sc2-metric"><div class="sc2-m-label">ROE</div>'
                            f'<div class="sc2-m-val teal">{f_roe}</div></div>'
                            f'<div class="sc2-metric"><div class="sc2-m-label">PER</div>'
                            f'<div class="sc2-m-val">{f_per}</div></div>'
                            f'<div class="sc2-metric"><div class="sc2-m-label">PBV</div>'
                            f'<div class="sc2-m-val">{f_pbv}</div></div>'
                            f'<div class="sc2-metric"><div class="sc2-m-label">Div Yield</div>'
                            f'<div class="sc2-m-val" style="color:{dy_color};">{f_dy}</div></div>'
                            f'</div>'
                            # Quality Score mini-section
                            f'<div class="sc2-quality-row">'
                            f'<span class="sc2-q-label">Quality Score</span>'
                            f'<span class="sc2-q-score" style="color:{q_color};">{q_score}/4</span>'
                            f'<span class="sc2-q-cf" style="color:{cf_col};">{cf_icon}</span>'
                            f'</div>'
                            f'<div class="sc2-q-bar-wrap">'
                            f'<div style="height:100%;border-radius:4px;width:{q_bar_pct}%;background:{q_color};"></div>'
                            f'</div>'
                            f'</div>'

                            # ── RIGHT: Technical + MA200 Safety ──
                            f'<div class="sc2-panel">'
                            f'<div class="sc2-panel-title tech">📡 Teknikal &amp; Trading</div>'
                            f'<div class="sc2-metrics-grid">'
                            f'<div class="sc2-metric"><div class="sc2-m-label">RSI (14)</div>'
                            f'<div class="sc2-m-val" style="color:{rsi_col};">{f_rsi} <span style="font-size:0.72rem;font-weight:600;color:#64748b;">({rsi_lbl})</span></div></div>'
                            f'<div class="sc2-metric"><div class="sc2-m-label">ADX (14)</div>'
                            f'<div class="sc2-m-val">{f_adx} <span style="font-size:0.72rem;font-weight:600;color:#64748b;">({adx_lbl})</span></div></div>'
                            f'<div class="sc2-metric"><div class="sc2-m-label">VWAP</div>'
                            f'<div class="sc2-m-val blue">{f_vwap}</div></div>'
                            f'<div class="sc2-metric"><div class="sc2-m-label">ATR (14)</div>'
                            f'<div class="sc2-m-val">{f_atr}</div></div>'
                            f'<div class="sc2-metric"><div class="sc2-m-label">🛡 Stop Loss</div>'
                            f'<div class="sc2-m-val sl">{f_sl}</div></div>'
                            f'<div class="sc2-metric"><div class="sc2-m-label">🎯 Take Profit</div>'
                            f'<div class="sc2-m-val tp">{f_tp}</div></div>'
                            f'<div class="sc2-metric"><div class="sc2-m-label">⚖ Risk/Reward</div>'
                            f'<div class="sc2-m-val rrr">{f_rrr}</div></div>'
                            f'<div class="sc2-metric"><div class="sc2-m-label">Holy Score</div>'
                            f'<div class="sc2-m-val" style="color:#a78bfa;">{res["POINTS"]}/8 pts</div></div>'
                            f'</div>'
                            # MA200 Trend Safety
                            f'<div class="sc2-ma200-box">'
                            f'<div class="sc2-ma200-top">'
                            f'<span class="sc2-ma200-label">📏 Distance to MA200</span>'
                            f'<span style="font-size:0.88rem;font-weight:800;color:{ma_safety_col};">{f_ma_dist}</span>'
                            f'</div>'
                            f'<div class="sc2-ma200-badge" style="color:{ma_safety_col};border-color:{ma_safety_col}44;">'
                            f'{ma_safety_lbl} <span style="opacity:0.6;font-weight:500;font-size:0.68rem;">— {ma_safety_sub}</span>'
                            f'</div>'
                            f'</div>'
                            # SL Room Bar
                            f'<div class="sc2-sl-room-box">'
                            f'<div class="sc2-sl-room-top">'
                            f'<span class="sc2-ma200-label">🛡 SL Room ({sl_room_txt})</span>'
                            f'<span style="font-size:0.75rem;font-weight:700;color:{sl_room_col};">{sl_room_lbl}</span>'
                            f'</div>'
                            f'<div class="sc2-sl-bar-wrap">'
                            f'<div style="height:100%;border-radius:4px;width:{sl_room_bar_w:.0f}%;background:linear-gradient(90deg,{sl_room_col}88,{sl_room_col});"></div>'
                            f'</div>'
                            f'</div>'
                            f'</div>' # end right panel
                            f'</div>' # end sc2-body

                            # ── FOOTER: High Conviction ──
                            f'<div class="sc2-footer">'
                            f'<div class="sc2-conv-header">'
                            f'<span class="sc2-conv-title">🎯 HIGH CONVICTION SETUP</span>'
                            f'<span class="sc2-conv-badge" style="color:{conv_color};background:rgba(0,0,0,0.4);border:1px solid {conv_color}55;">'
                            f'{conv_score}/6 &nbsp;—&nbsp; {conv_label}</span>'
                            f'</div>'
                            f'<div class="sc2-progress-wrap">'
                            f'<div class="sc2-progress-bar" style="width:{conv_pct}%;background:linear-gradient(90deg,{bar_color}99,{bar_color});"></div>'
                            f'</div>'
                            f'<div class="sc2-checklist">'
                            + _ci2(roe_ok,    "ROE > 15%",       f'{res["ROE"]:.1f}%' if res["ROE"] else "—")
                            + _ci2(mos_ok,    "MOS Positif",     f'{res["MOS"]:.1f}%' if res["MOS"] is not None else "—")
                            + _ci2(score_ok,  "Score ≥ 4/8",     f'{res["POINTS"]}/8')
                            + _ci2(ma200_ok,  "Above MA200",     "✓" if ma200_ok else "—")
                            + _ci2(gcross_ok, "Golden Cross",    "MA20 > MA50")
                            + _ci2(rrr_ok,    "RRR ≥ 1:2",       f'1:{res["RRR"]:.1f}' if res["RRR"] else "—")
                            + f'</div>'
                            f'</div>' # end sc2-footer

                            # ── NEWS ──
                            + html_news +

                            f'</div>' # end sc2-card
                        )
                        st.markdown(html_card, unsafe_allow_html=True)
                else:
                    st.warning("Saham tidak ditemukan. Gunakan kode BEI (contoh: BBCA).")
                    
            st.markdown('</div>', unsafe_allow_html=True)

# ══════════════════════════════════════════════════════════════════════
# AI PROFESSIONAL BROKER ANALYSIS (paling bawah)
# ══════════════════════════════════════════════════════════════════════
st.markdown("<br><br>", unsafe_allow_html=True)
st.markdown("---")
st.markdown('<div class="header-text" style="font-size:1.8rem;text-align:center;">🤖 AI Professional Broker Analysis</div>', unsafe_allow_html=True)
st.markdown('<p style="font-size:0.9rem; color:rgba(255,255,255,0.7); text-align:center;">Dapatkan insight investasi mendalam secara obyektif dari AI, berdasarkan irisan data riil Fundamental, Technical, dan Professional Technical.</p>', unsafe_allow_html=True)

st.markdown('<div style="background:rgba(255,255,255,0.03); border:1px solid rgba(255,255,255,0.1); border-radius:12px; padding:1.5rem; margin:1rem 0;">', unsafe_allow_html=True)
ai_api_key = st.text_input("🔑 Masukkan Gemini API Key", value="", type="password", help="Kunci API Anda aman dan hanya digunakan untuk sesi peramban ini.")

if st.button("🔮 Analisa Portofolio Top 15 dengan AI", use_container_width=True):
    import requests
    import os
    import pandas as pd
    
    _csv_dir = os.path.dirname(os.path.abspath(__file__))
    _f_path = os.path.join(_csv_dir, "fundamental.csv")
    _t_path = os.path.join(_csv_dir, "technical.csv")
    _p_path = os.path.join(_csv_dir, "pro_technical.csv")
    
    _all_exist = os.path.exists(_f_path) and os.path.exists(_t_path) and os.path.exists(_p_path)
    
    if not ai_api_key:
        st.warning("⚠️ Silakan masukkan Gemini API Key terlebih dahulu.")
    elif not _all_exist:
        st.warning("⚠️ Data CSV belum lengkap. Harap jalankan Auto Run 3 Analisa terlebih dahulu.")
    else:
        with st.spinner("🧠 AI sedang membaca data pasar dan menyusun portofolio... Mohon tunggu (sekitar 10-20 detik)..."):
            try:
                df_f_ai = pd.read_csv(_f_path).head(15)
                df_t_ai = pd.read_csv(_t_path).head(15)
                df_p_ai = pd.read_csv(_p_path).head(15)
                
                # Mengambil kolom esensial saja agar muat di konteks AI API (menghemat token)
                f_cols = [c for c in ["TICKER", "POINT", "PRICE", "MOS (%)", "PER", "PBV", "ROE (%)"] if c in df_f_ai.columns]
                t_cols = [c for c in ["TICKER", "SCORE", "PRICE", "MA200", "CROSS", "RSI", "MACD"] if c in df_t_ai.columns]
                p_cols = [c for c in ["TICKER", "POINT", "EMA 200", "VWAP", "VOL PROFILE", "MACD HIST"] if c in df_p_ai.columns]
                
                f_str = df_f_ai[f_cols].to_csv(index=False)
                t_str = df_t_ai[t_cols].to_csv(index=False)
                p_str = df_p_ai[p_cols].to_csv(index=False)
               
               # Pastikan baris ini sejajar dengan fungsi atau blok kode di atasnya
                prompt = (
                    "Anda adalah seorang Senior Equity Research Analyst dan Wealth Manager dengan pengalaman lebih dari 20 tahun di firma sekuritas papan atas. "
                    "Anda memiliki spesialisasi dalam analisis fundamental kuantitatif, penilaian risiko, dan strategi momentum pasar, profesional yang sangat ahli dan sakti di Bursa Efek Indonesia (IHSG).\n\n"
                    
                    "Tujuan Utama:\n"
                    "Lakukan analisis 'Deep Dive' yang komprehensif dengan menggabungkan 3 dataset CSV di bawah ini. "
                    "Jangan hanya mencari saham yang overlap di ketiga daftar, tapi temukan 'Alpha' dengan mendeteksi saham yang memiliki fundamental superior namun teknikalnya baru mulai menunjukkan fase akumulasi.\n\n"

                    "Data yang Tersedia (Data murni dari pasar saat ini):\n"
                    "=== DATA TOP 15 FUNDAMENTAL (TICKER, POINT BESAR=BAGUS) ===\n" + f_str + "\n\n"
                    "=== DATA TOP 15 TECHNICAL (TICKER, SCORE BESAR=BAGUS) ===\n" + t_str + "\n\n"
                    "=== DATA TOP 15 PRO TECHNICAL (TICKER, POINT BESAR=BAGUS) ===\n" + p_str + "\n\n"

                    "Logika Prioritas Pialang Senior (Wajib Diikuti):\n"
                    "1. High-Quality Growth: Prioritaskan ROE > 15% dan DER < 1.0x.\n"
                    "2. Smart Money Flow: Berikan bobot tinggi pada saham dengan 'VOL PROFILE: Bid' atau harga di atas VWAP meskipun belum masuk Top 15 Technical.\n"
                    "3. Margin of Safety (MOS): Saham dengan MOS > 20% harus menjadi perhatian utama jika didukung oleh EMA Stack yang bullish.\n\n"

                    "Tugas Anda (Jangan Halu, Gunakan Angka Spesifik):\n\n"

                    "## 📊 Executive Summary\n"
                    "Berikan analisis ringkas mengenai kondisi 45 baris data ini. Apakah pasar sedang didominasi oleh saham komoditas yang 'overheated' (RSI tinggi) atau saham industri yang 'undervalued' (MOS besar)?\n\n"

                    "## 🌟 Top 5 Diamond Picks (Pilihan Utama)\n"
                    "Pilih 5 saham terbaik dengan kriteria berikut:\n"
                    "- 2 Saham 'Super' (Overlap di Fundamental & Technical/Pro).\n"
                    "- 3 Saham 'Undervalued Gems' (Fundamental Point 5, MOS > 25%, tapi Teknikal mulai rebound dengan volume tinggi).\n"
                    "Sajikan dalam tabel: Ticker | Fundamental Score | Technical Score | Pro Score | Key Catalyst.\n\n"

                    "## 🔍 Deep Correlation Analysis\n"
                    "Bedah korelasi angka untuk pilihan utama. Gunakan angka spesifik dari data ROE, MOS, dan posisi MA200.\n\n"

                    "## ⚠️ Trap & Risk Warnings\n"
                    "- Identifikasi 1 'Value Trap': Fundamental bagus tapi harga downtrend parah di bawah MA200.\n"
                    "- Identifikasi 1 'Bull Trap': Technical score tinggi tapi fundamental buruk (DER tinggi/ROE rendah).\n\n"

                    "## 🎯 Final Verdict & Trading Plan\n"
                    "Berikan rekomendasi (BUY/ACCUMULATE) lengkap dengan angka Target Price (TP) merujuk pada Fair Value, serta batasan Stop Loss (SL) merujuk pada Support VWAP atau MA.\n\n"

                    "Instruksi Tambahan:\n"
                    "Gunakan Markdown, icon profesional, nada bicara Wall Street yang tegas dan analitis. Sertakan disclaimer on."
                )

                # Fetch API via standard REQUESTS
                url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={ai_api_key}"
                headers = {'Content-Type': 'application/json'}
                data = {
                    "contents": [{"parts":[{"text": prompt}]}]
                }
                
                res = requests.post(url, headers=headers, json=data)
                
                if res.status_code == 200:
                    answer = res.json()["candidates"][0]["content"]["parts"][0]["text"]
                    st.markdown('<div style="background:rgba(16,185,129,0.05); border:1px solid rgba(16,185,129,0.3); border-radius:10px; padding:1.5rem; margin-top:1.5rem;">', unsafe_allow_html=True)
                    st.markdown(f"### 🤖 AI Market Insight\n\n{answer}")
                    st.markdown('</div>', unsafe_allow_html=True)
                else:
                    err_msg = res.json().get('error', {}).get('message', 'Unknown Error')
                    st.error(f"Gagal memanggil API Gemini: {err_msg}")
            except Exception as e:
                st.error(f"Terjadi kesalahan saat memproses data AI: {e}")

st.markdown('</div>', unsafe_allow_html=True)

# ─── Footer ───────────────────────────────────────────────────────────
st.markdown(
    '<div class="footer" style="text-align:center; padding:2rem 0; color:rgba(255,255,255,0.3); font-size:0.8rem; margin-top:3rem;">'
    'Built with Streamlit · Data from Yahoo Finance via yfinance · AI Assisted · Not financial advice'
    '</div>',
    unsafe_allow_html=True,
)
# ══════════════════════════════════════════════════════════════════════
# MULTI SEARCH 3 ANALYSA (paling bawah)
# ══════════════════════════════════════════════════════════════════════

with st.container():
    st.markdown('<div class="search-box">', unsafe_allow_html=True)
    st.markdown("""
    <div class="main-header" style="background: linear-gradient(135deg, #0a0f1e 0%, #0f1f3d 50%, #1a3a5c 100%);
         padding: 1.5rem 2rem; border-left: 5px solid #3b82f6; border-radius: 12px; margin-bottom: 0.5rem;">
     
      <h2 style="font-size:1.35rem; color:#ffffff; margin:0;">🔍Multi Search 3 Analysa</h2>
   
    </div>
    """, unsafe_allow_html=True)

    # ── CSV availability ──
    _ms3_base = os.path.dirname(os.path.abspath(__file__))
    _ms3_f_path = os.path.join(_ms3_base, "fundamental.csv")
    _ms3_t_path = os.path.join(_ms3_base, "technical.csv")
    _ms3_p_path = os.path.join(_ms3_base, "pro_technical.csv")
    _ms3_any    = any(os.path.exists(p) for p in [_ms3_f_path, _ms3_t_path, _ms3_p_path])

    if not _ms3_any:
        st.info("⏳ Jalankan minimal satu analisa agar CSV tersedia untuk pencarian ini.")
    else:
        # ── Status chips ──
        _ms3c1, _ms3c2, _ms3c3 = st.columns(3)
        for _col, _path, _label in [
            (_ms3c1, _ms3_f_path, "📊 Fundamental"),
            (_ms3c2, _ms3_t_path, "📈 Technical"),
            (_ms3c3, _ms3_p_path, "⚡ Pro Technical"),
        ]:
            _ok  = os.path.exists(_path)
            _clr = "#4ade80" if _ok else "#f87171"
            _col.markdown(
                f'<div style="text-align:center;padding:0.4rem;border-radius:8px;'
                f'background:rgba(255,255,255,0.04);border:1px solid {_clr}44;">'
                f'<div style="font-size:0.7rem;color:{_clr};font-weight:700;">{_label}</div>'
                f'<div style="font-size:0.6rem;color:rgba(255,255,255,0.4);">{"✅ Ready" if _ok else "❌ Belum ada"}</div>'
                f'</div>', unsafe_allow_html=True
            )

        st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)

        # ── Input : multiselect, default = favorites ──
        _ms3_opts = sorted(list(set(clean_ticker_list + st.session_state.favorites)))
        _ms3_col1, _ms3_col2 = st.columns([5, 1])
        with _ms3_col1:
            _ms3_sel = st.multiselect(
                "Pilih Saham untuk Multi Search 3 Analysa",
                options=_ms3_opts,
                default=st.session_state.favorites,
                placeholder="Cari & Pilih Saham...",
                key="ms3_multiselect",
            )
        with _ms3_col2:
            st.markdown("<br>", unsafe_allow_html=True)
            _ms3_run = st.button("🔍 Cari", key="ms3_run_btn", use_container_width=True, type="primary")

        if _ms3_run:
            st.session_state["ms3_last_sel"] = _ms3_sel

        _ms3_active = st.session_state.get("ms3_last_sel", [])

        if not _ms3_active:
            st.markdown(
                '<div style="text-align:center;padding:1.2rem;color:rgba(255,255,255,0.3);'
                'border:1px dashed rgba(255,255,255,0.12);border-radius:10px;margin-top:0.5rem;">'
                '<div style="font-size:1.5rem">🔍</div>'
                '<div style="font-size:0.8rem;margin-top:0.3rem;">Pilih saham lalu klik <b>Cari</b></div>'
                '</div>', unsafe_allow_html=True
            )
        else:
            # ── Read CSVs once ──
            try:
                _ms3_df_f = pd.read_csv(_ms3_f_path, encoding="utf-8-sig") if os.path.exists(_ms3_f_path) else pd.DataFrame()
            except Exception:
                _ms3_df_f = pd.DataFrame()
            try:
                _ms3_df_t = pd.read_csv(_ms3_t_path, encoding="utf-8-sig") if os.path.exists(_ms3_t_path) else pd.DataFrame()
            except Exception:
                _ms3_df_t = pd.DataFrame()
            try:
                _ms3_df_p = pd.read_csv(_ms3_p_path, encoding="utf-8-sig") if os.path.exists(_ms3_p_path) else pd.DataFrame()
            except Exception:
                _ms3_df_p = pd.DataFrame()

            # Normalize TICKER columns (strip whitespace & remove ✨)
            for _mdf in [_ms3_df_f, _ms3_df_t, _ms3_df_p]:
                if not _mdf.empty and "TICKER" in _mdf.columns:
                    _mdf["TICKER"] = _mdf["TICKER"].astype(str).str.strip().str.replace(" ✨", "", regex=False)

            st.markdown("---")

            for _ms3_ticker in _ms3_active:
                # ── Ticker Header ──
                st.markdown(
                    f'<div style="background:linear-gradient(135deg,#0f172a,#1e293b);'
                    f'border:1px solid rgba(59,130,246,0.4);border-left:5px solid #3b82f6;'
                    f'border-radius:12px;padding:0.9rem 1.2rem;margin:1rem 0 0.4rem;">'
                    f'<span style="font-size:1.4rem;font-weight:900;color:#60a5fa;letter-spacing:1px;">{_ms3_ticker}</span>'
                    f'<span style="font-size:0.78rem;color:#64748b;margin-left:0.8rem;">· Data dari 3 CSV Analisa</span>'
                    f'</div>', unsafe_allow_html=True
                )

                # ══ TABEL 1: FUNDAMENTAL ══════════════════════════════════════
                _row_f = _ms3_df_f[_ms3_df_f["TICKER"] == _ms3_ticker] if not _ms3_df_f.empty and "TICKER" in _ms3_df_f.columns else pd.DataFrame()

                st.markdown("""<div class="legend-box">
                <b>🏆 Fundamental Scoring (8 pts):</b>
                <span><span class="legend-green">🟢 MOS</span> &gt; 20%</span>
                <span><span class="legend-green">🟢 PER</span> &lt; 10x</span>
                <span><span class="legend-green">🟢 PBV</span> &lt; 1.2x</span>
                <span><span class="legend-green">🟢 ROE</span> &gt; 15%</span>
                <span><span class="legend-green">🟢 PEG</span> &lt; 1.0x</span>
                <span><span class="legend-green">🟢 DER</span> &lt; 1.0x</span>
                <span><span class="legend-green">🟢 NPM</span> &gt; 10%</span>
                <span><span class="legend-green">🟢 DIV YLD</span> &gt; 5%</span>
                </div>""", unsafe_allow_html=True)
                if _row_f.empty:
                    st.markdown(
                        f'<div style="padding:0.6rem 1rem;border-radius:0 0 8px 8px;'
                        f'background:rgba(239,68,68,0.08);border:1px solid rgba(239,68,68,0.2);'
                        f'font-size:0.78rem;color:#f87171;">⚠️ <b>{_ms3_ticker}</b> tidak ditemukan di fundamental.csv</div>',
                        unsafe_allow_html=True
                    )
                else:
                    _tmp_f = _row_f.copy()
                    if "POINT" in _tmp_f.columns:
                        _tmp_f["POINT"] = pd.to_numeric(_tmp_f["POINT"], errors="coerce")
                    _styled_f = style_dataframe(_tmp_f)
                    _fund_cc = {
                        "VIBE": st.column_config.TextColumn("🎭 VIBE"),
                        "POINT": st.column_config.NumberColumn("POINT"),
                        "TICKER": st.column_config.TextColumn("TICKER"),
                        "PRICE": st.column_config.TextColumn("PRICE"),
                        "FAIR VAL": st.column_config.TextColumn("FAIR VAL"),
                        "MOS (%)": st.column_config.TextColumn("MOS (%)"),
                        "PBV": st.column_config.TextColumn("PBV"),
                        "PER": st.column_config.TextColumn("PER"),
                        "ROE (%)": st.column_config.TextColumn("ROE (%)"),
                        "DIV YIELD (%)": st.column_config.TextColumn("DIV YIELD (%)"),
                        "NPM (%)": st.column_config.TextColumn("NPM (%)"),
                        "DER": st.column_config.TextColumn("DER"),
                    }
                    _disp_f_cols = [c for c in ["VIBE","POINT","TICKER","PRICE","FAIR VAL","MOS (%)","PBV","PER","ROE (%)","DIV YIELD (%)","NPM (%)","DER"] if c in _tmp_f.columns]
                    st.dataframe(_styled_f, use_container_width=True, hide_index=True,
                                 height=min(len(_tmp_f)*38+40, 200),
                                 column_config=_fund_cc, column_order=_disp_f_cols)

                # ══ TABEL 2: TECHNICAL ════════════════════════════════════════
                _row_t = _ms3_df_t[_ms3_df_t["TICKER"] == _ms3_ticker] if not _ms3_df_t.empty and "TICKER" in _ms3_df_t.columns else pd.DataFrame()

                st.markdown("""<div class="legend-box">
                <b>📊 Technical Scoring (8 pts):</b>
                <span><span class="legend-green">🟢 MA200</span> Price ≥ MA200</span>
                <span><span class="legend-green">🟢 Cross</span> MA20 &gt; MA50</span>
                <span><span class="legend-green">🟢 RSI</span> &lt; 30</span>
                <span><span class="legend-green">🟢 MACD</span> Bullish</span>
                <span><span class="legend-green">🟢 Vol</span> &gt; 1.5× VMA20 ↑</span>
                <span><span class="legend-green">🟢 Stoch</span> %K &lt; 20</span>
                <span><span class="legend-green">🟢 ADX</span> &gt; 25 &amp; +DI</span>
                <span><span class="legend-green">🟢 BB</span> ≤ Lower Band</span>
                </div>""", unsafe_allow_html=True)
                if _row_t.empty:
                    st.markdown(
                        f'<div style="padding:0.6rem 1rem;border-radius:0 0 8px 8px;'
                        f'background:rgba(239,68,68,0.08);border:1px solid rgba(239,68,68,0.2);'
                        f'font-size:0.78rem;color:#f87171;">⚠️ <b>{_ms3_ticker}</b> tidak ditemukan di technical.csv</div>',
                        unsafe_allow_html=True
                    )
                else:
                    _tmp_t = _row_t.copy()
                    if "SCORE" in _tmp_t.columns:
                        _tmp_t["SCORE"] = pd.to_numeric(_tmp_t["SCORE"], errors="coerce")
                    _styled_t  = _style_tech_from_csv(_tmp_t)   # CSV-aware
                    _disp_t    = list(_tmp_t.columns)
                    _tech_cc = {
                        "SCORE": st.column_config.NumberColumn("⚡ SCORE"),
                        "TICKER": st.column_config.TextColumn("TICKER"),
                        "PRICE": st.column_config.TextColumn("💰 PRICE"),
                        "MA200": st.column_config.TextColumn("📈 MA200"),
                        "CROSS": st.column_config.TextColumn("⚔️ CROSS"),
                        "RSI": st.column_config.TextColumn("📊 RSI"),
                        "MACD": st.column_config.TextColumn("🌊 MACD"),
                        "VOL%": st.column_config.TextColumn("🎯 VOL%"),
                        "STOCH": st.column_config.TextColumn("📉 STOCH"),
                        "ADX": st.column_config.TextColumn("🚀 ADX"),
                        "BB": st.column_config.TextColumn("🛡️ BB"),
                    }
                    st.dataframe(_styled_t, use_container_width=True, hide_index=True,
                                 height=min(len(_tmp_t)*38+40, 200),
                                 column_order=_disp_t, column_config=_tech_cc)

                # ══ TABEL 3: PRO TECHNICAL ════════════════════════════════════
                _row_p = _ms3_df_p[_ms3_df_p["TICKER"] == _ms3_ticker] if not _ms3_df_p.empty and "TICKER" in _ms3_df_p.columns else pd.DataFrame()
                st.markdown('<div style="font-size:0.7rem;font-weight:800;color:#f59e0b;text-transform:uppercase;letter-spacing:1px;margin:0.8rem 0 0.2rem;">⚡ Professional Technical Analysis</div>', unsafe_allow_html=True)
                if _row_p.empty:
                    st.markdown(
                        f'<div style="padding:0.6rem 1rem;border-radius:0 0 8px 8px;'
                        f'background:rgba(239,68,68,0.08);border:1px solid rgba(239,68,68,0.2);'
                        f'font-size:0.78rem;color:#f87171;">⚠️ <b>{_ms3_ticker}</b> tidak ditemukan di pro_technical.csv</div>',
                        unsafe_allow_html=True
                    )
                else:
                    _tmp_p = _row_p.copy()
                    if "POINT" in _tmp_p.columns:
                        _tmp_p["POINT"] = pd.to_numeric(_tmp_p["POINT"], errors="coerce")
                    _styled_p  = _style_pro_from_csv(_tmp_p)    # CSV-aware # Changed from style_pro_dataframe
                    _disp_p    = [c for c in _tmp_p.columns if not c.startswith("_")]
                    _pro_cc = {
                        "POINT": st.column_config.NumberColumn("⚡ POINT"),
                        "TICKER": st.column_config.TextColumn("TICKER"),
                        "PRICE": st.column_config.TextColumn("💰 PRICE"),
                        "EMA 20": st.column_config.TextColumn("📈 EMA 20"),
                        "EMA 50": st.column_config.TextColumn("📊 EMA 50"),
                        "EMA 200": st.column_config.TextColumn("📉 EMA 200"),
                        "VWAP": st.column_config.TextColumn("🏛️ VWAP"),
                        "VOL PROFILE": st.column_config.TextColumn("🔀 VOL PROFILE"),
                        "ADX": st.column_config.TextColumn("🚀 ADX"),
                        "MACD HIST": st.column_config.TextColumn("🌊 MACD HIST"),
                        "STOCH K/D": st.column_config.TextColumn("📉 STOCH K/D"),
                        "ATR": st.column_config.TextColumn("📐 ATR"),
                        "BB SQUEEZE": st.column_config.TextColumn("🛡️ BB SQUEEZE"),
                        "TP": st.column_config.TextColumn("🎯 TP"),
                        "SL": st.column_config.TextColumn("🛑 SL"),
                    }
                    st.dataframe(_styled_p, use_container_width=True, hide_index=True,
                                 height=min(len(_tmp_p)*38+40, 200),
                                 column_order=_disp_p, column_config=_pro_cc)

                st.markdown("<div style='height:0.3rem'></div>", unsafe_allow_html=True)

    st.markdown('</div>', unsafe_allow_html=True)
