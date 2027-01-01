"""Kişisel, yerel bir Slurm yardımcı arayüzü. Başlatmak için baslat.bat'a çift tıklayın."""
import logging

import streamlit as st

from panel import marka  # noqa: E402

st.set_page_config(page_title=marka.AD, page_icon=marka.SIMGE, layout="wide", initial_sidebar_state="expanded")

from panel import arayuz as a  # noqa: E402
from panel import ayarlar, dil  # noqa: E402
from panel.dil import T  # noqa: E402
from panel.sabitler import PROFIL  # noqa: E402
from panel.sayfalar import baglan, dosyalarim, ilk_kez, islerim, rehber, yeni_is  # noqa: E402

ss = st.session_state
# Dil her çalıştırmanın başında seçilir; yalnızca yazılar değişir, oturumun geri kalanına dokunulmaz.
if "dil" not in ss:
    ss["dil"] = ayarlar.oku().get("dil", dil.VARSAYILAN)
elif ss["dil"] != dil.etkin() and ss["dil"] in dil.DILLER:
    ayarlar.yaz(dil=ss["dil"])
dil.sec(ss["dil"])
if "sonraki_sayfa" in ss:
    ss["sayfa"] = ss.pop("sonraki_sayfa")
# Streamlit, ekranda olmayan alanların değerini siler. Yarım kalan iş taslağı ve onay listesi korunur.
KORUNAN = ("is_otomatik", "dil", "sayfa", "bag_sunucu", "bag_kullanici", "dosya_kok", "dosya_ara", "rehber_ara", "rehber_kategori")
for anahtar in list(ss.keys()):
    if isinstance(anahtar, str) and (anahtar.startswith(("yi_", "ik_")) or anahtar in KORUNAN):
        ss[anahtar] = ss[anahtar]

st.markdown("""<style>
.block-container {padding-top: 3rem; max-width: 1180px;}
code {overflow-wrap: anywhere;}
</style>""", unsafe_allow_html=True)

with st.sidebar:
    st.markdown(f"## {marka.SIMGE} {marka.AD}")
    st.caption(marka.SLOGAN[dil.etkin()])
    bag = a.baglanti()
    if bag:
        st.markdown(T("app.bagli", p1=a.md(bag.kullanici)))
    else:
        st.markdown(T("app.bagli_degil"))
    sayfa = st.radio("Sayfalar / Pages", a.SAYFALAR, key="sayfa", format_func=a.sayfa_adi, label_visibility="collapsed")
    st.divider()
    st.radio("Dil / Language", list(dil.DILLER), format_func=dil.DILLER.get, horizontal=True, key="dil")
    st.caption(T("gorunum.ipucu"))
    st.divider()
    st.caption(T(PROFIL.resmi_degil))
    st.caption(T("app.surum_kume", p1=marka.SURUM, p2=PROFIL.ad))

if sayfa != a.BAGLAN:
    ss.pop("bekleyen", None)      # onay bekleyen parolayı bellekte tutma

GOSTER = {a.BAGLAN: baglan.goster, a.YENI: yeni_is.goster, a.ISLER: islerim.goster,
          a.DOSYALAR: dosyalarim.goster, a.REHBER: rehber.goster, a.ILK: ilk_kez.goster}
try:
    a.gorev_paneli()
    GOSTER[sayfa]()
except a.HATALAR as e:
    a.hata_goster(e)
except Exception as e:  # Beklenmeyen hata: teknik döküm yerine sade mesaj. (Streamlit'in rerun sinyali buna girmez.)
    logging.getLogger("panel").error("Beklenmeyen hata: %s", type(e).__name__, exc_info=True)
    st.error(T("app.beklenmeyen_bir_sorun_oldu", p1=type(e).__name__))
