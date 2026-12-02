import json
from datetime import date
from pathlib import Path

import joblib
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent

st.set_page_config(page_title="AutoPrice Predictor", page_icon="🚗", layout="wide")


@st.cache_resource
def load_model():
    return joblib.load(ROOT / "model.joblib")


@st.cache_data
def load_data():
    df = pd.read_csv(ROOT / "temiz_zengin_veri.csv")
    metrics = json.loads((ROOT / "reports" / "metrics.json").read_text(encoding="utf-8"))
    return df, metrics


model = load_model()
df, metrics = load_data()
best = metrics["secilen_model"]
mape = metrics["sonuclar"][best]["MAPE"]["mean"]

st.title("🚗 AutoPrice: İkinci El Fiyat Tahminleyicisi")
st.markdown(
    f"Model: **{best}**. Tekrarlı 5-fold çapraz doğrulamada ortalama yüzde hata **%{mape * 100:.1f}**. "
    f"{len(df)} ilandan öğrenildiği için sonuç kaba bir piyasa tahminidir."
)
st.divider()

col1, col2, col3 = st.columns(3)

with col1:
    marka = st.selectbox("Marka", df["Marka"].dropna().sort_values().unique())
with col2:
    filtrelenmis_seri = df[df["Marka"] == marka]["Seri"].dropna().sort_values().unique()
    seri = st.selectbox("Seri", filtrelenmis_seri)
with col3:
    filtrelenmis_model = df[(df["Marka"] == marka) & (df["Seri"] == seri)]["Model"].dropna().sort_values().unique()
    model_secim = st.selectbox("Model / Donanım", filtrelenmis_model)

col4, col5, col6, col7 = st.columns(4)

with col4:
    yil = st.number_input("Üretim Yılı", min_value=1990, max_value=date.today().year, value=2015, step=1)
with col5:
    km = st.number_input("Kilometre", min_value=0, max_value=400000, value=100000, step=5000)
with col6:
    vites = st.selectbox("Vites Tipi", df["Vites"].dropna().unique())
with col7:
    yakit = st.selectbox("Yakıt Tipi", df["Yakit"].dropna().unique())

st.divider()

if st.button("Piyasa Değerini Hesapla", type="primary", use_container_width=True):
    # Pipeline ham veriyi alır: kodlama (one-hot, nadir değerler) modelin içinde yapılıyor.
    girdi = pd.DataFrame([{
        "Marka": marka, "Seri": seri, "Model": model_secim, "Vites": vites,
        "Yakit": yakit, "Yil": yil, "Kilometre": km,
    }])
    tahmin = float(model.predict(girdi)[0])
    alt, ust = tahmin * (1 - mape), tahmin * (1 + mape)

    st.success(f"Tahmini Piyasa Değeri: **{tahmin:,.0f} TL**")
    st.caption(f"Modelin tipik hata payıyla aralık: {alt:,.0f} TL – {ust:,.0f} TL")

    benzer = df[df["Seri"] == seri]
    if len(benzer) >= 3:
        st.caption(f"Veride bu seriden {len(benzer)} ilan var, medyan fiyatları {benzer['Fiyat'].median():,.0f} TL.")
    else:
        st.caption("Veride bu seriden çok az ilan var, tahmin daha belirsiz.")
