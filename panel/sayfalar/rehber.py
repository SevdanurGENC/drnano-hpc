import time

import streamlit as st

from ..dil import T
from .. import rehber_verisi as r
from ..arayuz import HATALAR, baglanti, baslik, hata_goster, md, ss
from ..sabitler import BELGE_ADRESI, DESTEK_EPOSTA, ORNEK_KULLANICI, PROFIL, SCRATCH_GUN

HEPSI = "hepsi"


def _komut(k, kullanici, bag):
    with st.container(border=True):
        a, b = st.columns([4, 1], vertical_alignment="center")
        a.markdown(f"**{r.komut_metni(k, 'baslik')}**  \n{md(r.doldur(r.komut_metni(k, 'ne'), kullanici))}")
        b.markdown(f"{r.SIMGE[k.seviye]} {T('rehber.seviye.' + k.seviye)}")
        st.code(r.doldur(k.komut, kullanici), language="bash", wrap_lines=True)
        st.caption(T("rehber.ne_gormeliyim") + md(r.doldur(r.komut_metni(k, 'beklenen'), kullanici)))
        if k.calistir:
            if st.button(T("rehber.calistir"), key=f"cal_{k.calistir}", disabled=bag is None,
                         help=None if bag else T("rehber.once_baglan_sayfasindan_baglanin")):
                onceki = ss.setdefault("rehber_sonuc", {}).get(k.calistir)
                if not onceki or time.time() - onceki[0] > 10:
                    try:
                        with st.spinner(T("rehber.calistiriliyor")):
                            s = bag.calistir(r.izinli_komut(k.calistir, bag.kullanici))
                        metin = (s.stdout + ("\n" + s.stderr if s.stderr.strip() else "")).strip()
                        ss["rehber_sonuc"][k.calistir] = (time.time(), metin[:20000], s.cikis)
                    except HATALAR as e:
                        hata_goster(e)
            sonuc = ss.get("rehber_sonuc", {}).get(k.calistir)
            if sonuc:
                if sonuc[2] != 0:
                    st.warning(T("rehber.komut_hata_bildirdi_truba"))
                st.code(sonuc[1] or T("rehber.komut_calisti_bir_sey"), language=None,
                        height=300 if sonuc[1].count("\n") > 12 else "content")


def goster():
    baslik(T("rehber.komut_rehberi"), T("rehber.truba_da_isinize_yarayacak"))
    bag = baglanti()
    kullanici = bag.kullanici if bag else ORNEK_KULLANICI
    ara = st.text_input(T("rehber.ara"), placeholder=T("rehber.ornek_iptal_kota_dosya"), key="rehber_ara")
    komutlar, sozluk, hatalar, kurallar = st.tabs([T("rehber.komutlar"), T("rehber.sozluk"), T("rehber.sik_hatalar"), T("rehber.onemli_kurallar")])
    with komutlar:
        st.caption(T("rehber.hicbirini_ezberlemeniz_gerekmez_yalnizca"))
        kat = st.selectbox(T("rehber.konu"), [HEPSI] + r.KATEGORILER, key="rehber_kategori",
                           format_func=lambda x: T("rehber.hepsi") if x == HEPSI else T(f"rehber.kategori.{x}"))
        bulunan = r.ara(ara, None if kat == HEPSI else kat)
        if not bulunan:
            st.info(T("rehber.eslesen_komut_yok_diger"))
        for kategori in r.KATEGORILER:
            grup = [k for k in bulunan if k.kategori == kategori]
            if not grup:
                continue
            with st.expander(f"**{T('rehber.kategori.' + kategori)}** ({len(grup)})", expanded=bool(ara) or kat != HEPSI):
                for k in grup:
                    _komut(k, kullanici, bag)
    with sozluk:
        bulunan = r.ara_metin(ara, r.sozluk())
        for ad, anlam in ((x, r.doldur(y, kullanici)) for x, y in bulunan):
            st.markdown(f"**{md(ad)}**  \n{md(anlam)}")
        if not bulunan:
            st.info(T("rehber.sozlukte_eslesme_yok"))
    with hatalar:
        bulunan = r.ara_metin(ara, r.hatalar())
        for hata, cozum in bulunan:
            with st.container(border=True):
                st.markdown(f"**{md(hata)}**  \n{md(r.doldur(cozum, kullanici))}")
        if not bulunan:
            st.info(T("rehber.eslesen_hata_yok"))
    with kurallar:
        st.markdown(T("rehber.1_giris_sunucusunda_hesap", SCRATCH_GUN=SCRATCH_GUN, p2=T(PROFIL.kota), p3=PROFIL.home_kok, DESTEK_EPOSTA=DESTEK_EPOSTA, BELGE_ADRESI=BELGE_ADRESI))
