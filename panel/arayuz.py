"""Sayfaların ortak yardımcıları."""
import os
import re
import time
from pathlib import Path

import streamlit as st

from . import marka
from .dil import T
from .dogrulama import GecersizGirdi
from .ayristirici import boyut_yaz
from .gorev import Gorev
from .sabitler import BELGE_ADRESI, DESTEK_EPOSTA, KUME, MSSFIX_SATIRI
from .ssh_istemci import AktarimIptal, AktarimTakildi, BaglantiKoptu, SshHatasi

BAGLAN, YENI, ISLER, DOSYALAR, REHBER, ILK = "baglan", "yeni", "isler", "dosyalar", "rehber", "ilk"   # adları: sayfa.<ad>
SAYFALAR = [BAGLAN, YENI, ISLER, DOSYALAR, REHBER, ILK]
ss = st.session_state


def md(metin) -> str:
    """Dosya adı gibi dış metinleri markdown'da olduğu gibi gösterir."""
    return re.sub(r"([\\`*_\[\]$~<>:#|])", r"\\\1", str(metin))


def sayfa_adi(sayfa: str) -> str:
    return T(f"sayfa.{sayfa}")


def baslik(ad: str, aciklama: str) -> None:
    st.title(ad)
    st.caption(T("arayuz.bu_sayfa_ne_ise") + aciklama)


def sayfaya_git(ad: str) -> None:
    """Düğmelerin on_click'inde kullanılır."""
    ss["sayfa"] = ad


def baglanti():
    b = ss.get("baglanti")
    if b is not None and not b.acik_mi():
        baglantiyi_birak()
        ss["koptu"] = True
        return None
    return b


def baglantiyi_birak() -> None:
    g = ss.get("gorev")
    if g is not None:
        g.iptal.set()
    b = ss.pop("baglanti", None)
    if b is not None:
        b.kapat()
    for k in ("is_verisi", "is_sorgu", "takip_no", "takip_onizleme", "dosya_liste", "klasor_listesi", "goruntulenen", "cikti", "iptal_sor",
              "rehber_sonuc", "kucuk_parca", "dosya_yol", "dosya_secili", "cakisma"):
        ss.pop(k, None)


def baglanti_gerek() -> bool:
    if baglanti() is not None:
        return True
    st.info(T("arayuz.bu_sayfa_icin_once"), icon="🔌")
    st.button(T("arayuz.baglan_sayfasina_git"), type="primary", on_click=sayfaya_git, args=(BAGLAN,), key="git_baglan")
    return False


def hata_goster(e: Exception) -> None:
    st.error(md(e), icon="⚠️")
    if isinstance(e, BaglantiKoptu):
        baglantiyi_birak()
        st.button(T("arayuz.yeniden_baglan"), on_click=sayfaya_git, args=(BAGLAN,), key="git_yeniden")


HATALAR = (SshHatasi, GecersizGirdi)


def indirme_klasoru() -> Path:
    return Path(os.environ.get("PANEL_INDIRME") or Path.home() / "Downloads" / marka.AD)


def mssfix_tarifi(acik: bool = True) -> None:
    """Aktarım takıldığında ilk denenecek çözüm."""
    with st.expander(T("arayuz.ilk_denenecek_cozum_vpn", MSSFIX_SATIRI=MSSFIX_SATIRI), expanded=acik):
        st.caption(T("mssfix.not"))
        st.markdown("\n".join(f"{n}. " + T(f"mssfix.adim{n}", kume=KUME) for n in range(1, 5)))
        st.code(MSSFIX_SATIRI, language=None)
        st.markdown(T("mssfix.geri"))
        st.caption(T("arayuz.satir_zaten_varsa_bu"))


def sertifika_tarifi() -> None:
    with st.expander(T("arayuz.vpn_baglanmiyorsa_sertifikanin_tarihini")):
        st.markdown(T("sertifika.not"))
        st.markdown("\n".join(f"{n}. " + T(f"sertifika.adim{n}", kume=KUME, belge=BELGE_ADRESI, destek=DESTEK_EPOSTA) for n in range(1, 6)))
        st.caption(T("arayuz.ovpn_dosyanizi_kimseyle_paylasmayin", MSSFIX_SATIRI=MSSFIX_SATIRI))


# ---- arka plan görevi: aynı anda en çok bir tane -------------------------

def mesgul() -> bool:
    return ss.get("gorev") is not None


def gorev_baslat(baslik_: str, calis, bitince) -> None:
    if not mesgul():
        ss.pop("gorev_mesaji", None)
        ss["gorev"] = Gorev(baslik_, calis, bitince)


def _gorev_kutusu() -> None:
    g = ss.get("gorev")
    if g is None:
        return
    if g.bitti:
        ss.pop("gorev", None)
        g.bitince(g)
        st.rerun()
    with st.container(border=True):
        a, b = st.columns([4, 1], vertical_alignment="center")
        gecen = int(time.monotonic() - g.basladi)
        a.markdown(f"**⏳ {md(g.baslik)}**  \n{md(g.asama or T('arayuz.basliyor'))}")
        oran = min(1.0, g.tamam / g.toplam) if g.toplam else 0.0
        bilgi = f"{boyut_yaz(g.tamam)} / {boyut_yaz(g.toplam)}  ·  " if g.toplam else ""
        a.progress(oran, bilgi + T("birim.saniye", n=gecen))
        if g.iptal.is_set():
            b.caption(T("arayuz.durduruluyor"))
        elif g.iptal_edilebilir and b.button(T("arayuz.durdur"), key="gorev_durdur", width="stretch"):
            g.iptal.set()
            st.rerun()
        st.caption(T("arayuz.baska_sayfalara_gecebilirsiniz_paneli"))


def gorev_paneli() -> None:
    """Her sayfanın üstünde görünür; saniyede bir yalnızca kendini yeniler."""
    if mesgul():
        st.fragment(_gorev_kutusu, run_every=1)()
    mesaj = ss.get("gorev_mesaji")
    if mesaj:
        tur, metin = mesaj
        with st.container():
            {"iyi": st.success, "hata": st.error, "bilgi": st.info}[tur if tur != "takildi" else "hata"](md(metin))
            if tur == "takildi":
                mssfix_tarifi()
            if st.button(T("arayuz.bu_mesaji_kapat"), key="gorev_mesaj_kapat"):
                ss.pop("gorev_mesaji", None)
                st.rerun()


def gorev_hatasi(g: Gorev) -> bool:
    """Görev hatayla bittiyse mesajını hazırlar ve True döndürür."""
    if g.hata is None:
        return False
    tur = "bilgi" if isinstance(g.hata, AktarimIptal) else "takildi" if isinstance(g.hata, AktarimTakildi) else "hata"
    ss["gorev_mesaji"] = (tur, str(g.hata))
    return True
