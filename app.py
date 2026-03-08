import streamlit as st
import pandas as pd
import streamlit.components.v1 as components
import random

SHEET_ID = "16swkLtTDCx0hwiQyK0R_x2FMmFDD8cHg-YlpzM9B2jI"
BASE_URL = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/gviz/tq?tqx=out:csv&sheet="

st.set_page_config(page_title="MathEat Streamlit Version", page_icon="🎮", layout="wide", initial_sidebar_state="collapsed")

# Read components
matheat = components.declare_component("matheat", path="matheat_component")

@st.cache_data(ttl=60)
def fetch_sheet(sheet_name):
    try:
        url = BASE_URL + sheet_name
        df = pd.read_csv(url)
        return df
    except Exception as e:
        print(f"Error fetching {sheet_name}: {e}")
        return pd.DataFrame()

def process_quiz_df(df):
    if df.empty: return []
    result = []
    
    cols = list(df.columns)
    kunci_col = None
    for c in cols:
        if 'kunci' in str(c).lower():
            kunci_col = c
            break
    if not kunci_col:
        kunci_col = cols[-1]
        
    for _, row in df.iterrows():
        try:
            pertanyaan = str(row.iloc[1]) if pd.notna(row.iloc[1]) else ""
            if not pertanyaan or pertanyaan.strip() == "nan": continue
            
            kunci_idx = cols.index(kunci_col)
            options = []
            for i in range(2, kunci_idx):
                val = row.iloc[i]
                if pd.notna(val) and str(val).strip() != "" and str(val).strip() != "nan":
                    options.append(str(val).strip())
                    
            key_raw = str(row[kunci_col]).strip().upper()
            key_str = key_raw
            if len(key_raw) == 1 and 65 <= ord(key_raw[0]) <= 90:
                letter_idx = ord(key_raw[0]) - 65
                if letter_idx < len(options):
                    key_str = options[letter_idx]
                    
            result.append({
                'no': str(row.iloc[0]) if pd.notna(row.iloc[0]) else "",
                'pertanyaan': pertanyaan,
                'opsi': options,
                'kunci': key_str
            })
        except:
            continue
            
    final_result = []
    chunk_size = 10
    for i in range(0, len(result), chunk_size):
        chunk = result[i:i+chunk_size]
        random.shuffle(chunk)
        final_result.extend(chunk)
    return final_result

def get_top_scores():
    df = fetch_sheet("ScoreboardGame")
    if df.empty: return []
    res = []
    for _, row in df.iterrows():
        try:
            res.append({
                'nama': str(row.iloc[1]) if pd.notna(row.iloc[1]) else "Unknown",
                'level': str(row.iloc[2]) if pd.notna(row.iloc[2]) else "-",
                'skor': float(row.iloc[3]) if pd.notna(row.iloc[3]) else 0
            })
        except:
            pass
    res = sorted(res, key=lambda x: x['skor'], reverse=True)[:10]
    return res

def get_config():
    df = fetch_sheet("Config")
    if df.empty:
        return {'header': 'Taklukan Soal Mu [Nama]', 'footer': 'Emath1 -By AMR abd.Martha'}
    config = {}
    for _, row in df.iterrows():
        try:
            key = str(row.iloc[0])
            val = str(row.iloc[1]) if pd.notna(row.iloc[1]) else ""
            if key != "nan":
                config[key] = val
        except:
            pass
    return {
        'header': config.get('Header', 'Taklukan Soal Mu [Nama]'),
        'footer': config.get('Footer', 'Emath1 -By AMR abd.Martha')
    }

def main():
    st.markdown("""
        <style>
            .block-container { padding-top: 1rem; padding-bottom: 0rem; max-width: 100%; }
            header { visibility: hidden; }
        </style>
    """, unsafe_allow_html=True)
    
    # Hide Streamlit UI element for cleaner mobile feeling
    with st.spinner("Memuat Database Game..."):
        config = get_config()
        top_scores = get_top_scores()
        
        quiz_data = {}
        for tab in ['sd1', 'sd2', 'sd3', 'sd4', 'sd5', 'sd6']:
            qdf = fetch_sheet(tab)
            if not qdf.empty:
                quiz_data[tab] = process_quiz_df(qdf)
    
    # The component loads.
    action = matheat(config=config, topScores=top_scores, quizData=quiz_data, key="matheat")
    
    # Simple interaction bridge back to Streamlit
    if action:
        if action.get("action") == "saveScore":
            st.toast(f"Skor disimpan: {action.get('skor')} atas nama {action.get('nama')}!")
        elif action.get("action") == "saveHistory":
            pass

if __name__ == "__main__":
    main()
