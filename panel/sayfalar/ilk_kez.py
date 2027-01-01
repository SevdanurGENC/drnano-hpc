import streamlit as st

from .. import takip
from ..arayuz import BAGLAN, DOSYALAR, ISLER, REHBER, YENI, baglanti, baslik, sayfa_adi, sayfaya_git, ss
from ..dil import T

# (ad, gidilecek sayfa). Metinler: ilk.<ad>.ad / .metin
ADIMLAR = [("vpn", None), ("bag", BAGLAN), ("is", YENI), ("izle", ISLER), ("cikti", ISLER), ("indir", DOSYALAR)]


def _otomatik():
    """Panelin kendisinin bildiği adımları işaretler; kişi isterse değiştirebilir."""
    bilinen = {"vpn": baglanti() is not None, "bag": baglanti() is not None, "is": bool(takip.kayitlar())}
    isaretlenen = ss.setdefault("ik_otomatik", set())
    for ad, oldu in bilinen.items():
        if oldu and ad not in isaretlenen:
            ss[f"ik_{ad}"] = True
            isaretlenen.add(ad)


def goster():
    baslik(T("ilk_kez.ilk_kez_mi_kullaniyorsunuz"), T("ilk_kez.ilk_isinizi_bastan_sona"))
    st.markdown(T("ilk_kez.truba_nedir_uzakta_cok"))
    _otomatik()
    tamam = sum(bool(ss.get(f"ik_{a[0]}")) for a in ADIMLAR)
    st.progress(tamam / len(ADIMLAR), T("ilk_kez.adim_tamam", tamam=tamam, p2=len(ADIMLAR)))
    for no, (anahtar, hedef) in enumerate(ADIMLAR, 1):
        with st.container(border=True):
            a, b = st.columns([3, 1], vertical_alignment="center")
            with a:
                st.checkbox(f"**{no}. {T('ilk.' + anahtar + '.ad')}**", key=f"ik_{anahtar}")
                st.markdown(T(f"ilk.{anahtar}.metin"))
            if hedef:
                b.button(f"{sayfa_adi(hedef)} →", on_click=sayfaya_git, args=(hedef,), key=f"ikb_{anahtar}", width="stretch")
    if tamam == len(ADIMLAR):
        st.success(T("ilk_kez.hepsi_bu_kadar_artik"), icon="🎉")
    st.button(T("ilk_kez.bilmediginiz_bir_kelime_mi"), type="tertiary", on_click=sayfaya_git, args=(REHBER,))
