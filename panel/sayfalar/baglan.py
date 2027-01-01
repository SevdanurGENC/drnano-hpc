import os
import time

import streamlit as st

from ..dil import T
from .. import ssh_istemci as ssh
from .. import ayarlar, baglanti_testi, baglantilar, kasa
from ..arayuz import (HATALAR, ILK, ISLER, YENI, baglanti, baglantiyi_birak, baslik, gorev_baslat, gorev_hatasi,
                      md, mesgul, mssfix_tarifi, sayfaya_git, sertifika_tarifi,
                      ss)
from ..sabitler import DESTEK_EPOSTA, KUME, PORT, PROFIL, SUNUCULAR

ONAY_SURESI = 300


def _secenekler():
    s = {f"{ad}  ({ip})": (ip, PORT) for ad, ip in SUNUCULAR.items()}
    deneme = os.environ.get("PANEL_TEST_SUNUCU")       # yalnızca geliştirici testleri için
    if deneme:
        ip, port = deneme.rsplit(":", 1)
        s = {"Demo": (ip, int(port)), **s}
    return s


def _kaydet(k, parola):
    """Yalnızca bağlantı başarılı olunca çağrılır; yanlış parola hiç saklanmaz. parola None: hatırlanmasın."""
    if not baglantilar.ekle(k):
        ss["bag_notu"] = ("warning", T("baglan.kaydedilemedi"))
    elif parola is None:
        kasa.sil(*k.kimlik)
        ss["bag_notu"] = ("info", T("baglan.kaydedildi"))
    elif kasa.yaz(*k.kimlik, parola):
        ss["bag_notu"] = ("info", T("baglan.parola_ile_kaydedildi"))
    else:
        ss["bag_notu"] = ("warning", T("baglan.parola_saklanamadi"))


def _baglan(sunucu, port, kullanici, parola, onayli=None, kaydet=None, kasadan=False):
    """kaydet: {"ad", "parola"(bool)} ya da None. kasadan: parola Windows kasasından okundu."""
    try:
        with st.spinner(T("baglan.truba_ya_baglaniliyor")):
            yeni = ssh.baglan(sunucu, kullanici, parola, port=port, onayli_anahtar=onayli)
    except ssh.BilinmeyenSunucu as e:
        ss["bekleyen"] = dict(sunucu=sunucu, port=port, kullanici=kullanici, parola=parola, tur=e.tur,
                              anahtar=e.anahtar, iz=e.parmak_izi, zaman=time.time(), kaydet=kaydet, kasadan=kasadan)
        st.rerun()
    except HATALAR as e:
        metin = str(e)
        if kasadan and isinstance(e, ssh.KimlikHatasi):     # yanlış parola yeniden yeniden denenip hesap kilitlenmesin
            kasa.sil(sunucu, port, kullanici)
            metin += " " + T("baglan.kayitli_parola_silindi")
        ss["baglan_hatasi"] = (isinstance(e, ssh.AnahtarDegisti), sunucu, metin)
        st.rerun()
    else:
        baglantiyi_birak()
        ss["baglanti"] = yeni
        ayarlar.yaz(kullanici=yeni.kullanici)
        if kaydet:
            _kaydet(baglantilar.Kayit(kaydet["ad"], sunucu, port, yeni.kullanici), parola if kaydet["parola"] else None)
        ss.pop("koptu", None)
        st.rerun()


def _onay_ekrani(b):
    st.warning(T("baglan.bu_sunucuya_bu_bilgisayardan"), icon="🔑")
    st.markdown(T("baglan.sunucunun_guvenlik_kimligi_parmak"))
    st.code(f"{b['sunucu']}\n{b['tur']}\n{b['iz']}", language=None)
    st.markdown(T("baglan.openvpn_iniz_bagliysa_ve", p1=T(PROFIL.sunucu_araligi), DESTEK_EPOSTA=DESTEK_EPOSTA))
    a, c = st.columns(2)
    if a.button(T("baglan.taniyorum_baglan"), type="primary", width="stretch", key="onayla"):
        ss.pop("bekleyen", None)
        _baglan(b["sunucu"], b["port"], b["kullanici"], b["parola"], onayli=b["anahtar"],
                kaydet=b["kaydet"], kasadan=b["kasadan"])
    if c.button(T("baglan.vazgec"), width="stretch", key="onaylama"):
        ss.pop("bekleyen", None)
        st.rerun()


def _forma_al(k, secenekler):
    ss["bag_kullanici"] = k.kullanici
    ss["bag_sunucu"] = next((ad for ad, hedef in secenekler.items() if hedef == (k.sunucu, k.port)), ss.get("bag_sunucu"))
    ss["bag_secilen"] = k.ad


def _kayitlilar(secenekler):
    st.subheader(T("baglan.kayitli_baglantilar"))
    liste = baglantilar.oku()
    if not liste:
        st.caption(T("baglan.kayitli_yok"))
    for n, k in enumerate(liste):
        gecerli = (k.sunucu, k.port) in secenekler.values()
        sakli = gecerli and kasa.oku(*k.kimlik) is not None
        with st.container(border=True):
            sol, orta, sag = st.columns([3, 2, 1])
            sunucu = next((ad for ad, hedef in secenekler.items() if hedef == (k.sunucu, k.port)), k.sunucu)
            sol.markdown(f"**{md(k.ad)}**  \n{md(k.kullanici)}  ·  {md(sunucu)}")
            sol.caption(T("baglan.parola_hatirlaniyor") if sakli else T("baglan.parola_sorulur"))
            if sakli:
                if orta.button(T("baglan.baglan"), key=f"kayitli_{n}", type="primary", width="stretch"):
                    _baglan(*k.kimlik, kasa.oku(*k.kimlik) or "", kasadan=True)
                if orta.button(T("baglan.parolayi_unut"), key=f"unut_{n}", width="stretch"):
                    if not kasa.sil(*k.kimlik):
                        ss["bag_notu"] = ("warning", T("baglan.parola_silinemedi"))
                    st.rerun()
            else:
                orta.button(T("baglan.sec"), key=f"kayitli_{n}", width="stretch", disabled=not gecerli,
                            on_click=_forma_al, args=(k, secenekler))
            if sag.button(T("baglan.sil"), key=f"sil_{n}", width="stretch"):
                if kasa.sil(*k.kimlik):
                    baglantilar.sil(k)
                else:
                    ss["bag_notu"] = ("warning", T("baglan.parola_silinemedi"))
                st.rerun()


def _not_goster():
    n = ss.pop("bag_notu", None)
    if n:
        (st.warning if n[0] == "warning" else st.info)(n[1])


def _test_bitti(g):
    if not gorev_hatasi(g):
        ss["test_sonucu"] = g.sonuc


def kucuk_parca_ayari(bag, anahtar):
    bag.kucuk_parca = st.toggle(
        T("baglan.kucuk_parcalarla_aktar"), value=bag.kucuk_parca, key=anahtar, disabled=mesgul(),
        help=T("baglan.dosyalari_1_kb_lik"))


def _test_bolumu(bag):
    st.subheader(T("baglan.baglanti_testi"))
    st.caption(T("baglan.dosya_indirirken_takiliyorsa_calistirin"))
    if bag is not None:
        kucuk_parca_ayari(bag, "kucuk_baglan")
        if st.button(T("baglan.baglantiyi_test_et"), key="test", disabled=mesgul()):
            ss.pop("test_sonucu", None)
            gorev_baslat(T("baglan.baglanti_testi"), lambda g: baglanti_testi.calistir(bag, g), _test_bitti)
            st.rerun()
    sonuc = ss.get("test_sonucu")
    if sonuc:
        with st.container(border=True):
            for adim in sonuc.adimlar:
                sure = T("birim.saniye", n=f"{adim.sure:.1f}".replace(".", T("bicim.ondalik")))
                st.markdown(f"{'✅' if adim.tamam else '❌'} **{md(adim.ad)}**  ·  {sure}"
                            + (f"  \n{md(adim.not_)}" if adim.not_ else ""))
            (st.success if sonuc.basarili else st.warning)(md(sonuc.ozet))
            if sonuc.takildi:
                mssfix_tarifi()


def goster():
    baslik(T("baglan.baglan_2"), T("baglan.bilgisayarinizi_truba_ya_baglar"))
    b = baglanti()
    if b is not None:
        st.success(T("baglan.baglisiniz", p1=md(b.kullanici), p2=md(b.sunucu)), icon="✅")
        _not_goster()
        a, c, e = st.columns(3)
        a.button(T("baglan.yeni_is_gonder"), on_click=sayfaya_git, args=(YENI,), type="primary", width="stretch")
        c.button(T("baglan.islerime_bak"), on_click=sayfaya_git, args=(ISLER,), width="stretch")
        if e.button(T("baglan.baglantiyi_kes"), width="stretch", key="kes"):
            baglantiyi_birak()
            st.rerun()
        st.caption(T("baglan.baglantiyi_kesmeniz_ya_da"))
        st.divider()
        _test_bolumu(b)
        return

    if ss.pop("koptu", None):
        st.warning(T("baglan.truba_baglantisi_kapanmis_vpn"), icon="🔌")

    bekleyen = ss.get("bekleyen")
    if bekleyen and time.time() - bekleyen["zaman"] > ONAY_SURESI:
        ss.pop("bekleyen")
        st.info(T("baglan.onay_suresi_doldu_lutfen"))
    elif bekleyen:
        _onay_ekrani(bekleyen)
        return

    hata = ss.pop("baglan_hatasi", None)
    if hata:
        degisti, sunucu, metin = hata
        st.error((T("baglan.baglanti_durduruldu") if degisti else "") + md(metin), icon="🛑" if degisti else "⚠️")
        if degisti:
            st.markdown(T("baglan.devam_etmeyin_adresine_sunu", DESTEK_EPOSTA=DESTEK_EPOSTA, sunucu=sunucu))
    st.info(T("baglan.once_vpn_openvpn_i"), icon="🔒")
    _not_goster()
    secenekler = _secenekler()
    _kayitlilar(secenekler)
    st.subheader(T("baglan.yeni_baglanti"))
    if ss.get("bag_secilen"):
        st.info(T("baglan.secildi", p1=md(ss["bag_secilen"])))
    hatirlanan = ayarlar.oku()
    adlar = list(secenekler)
    if ss.get("bag_sunucu") not in adlar:
        ss["bag_sunucu"] = hatirlanan["sunucu"] if hatirlanan.get("sunucu") in adlar else adlar[0]
    ss.setdefault("bag_kullanici", hatirlanan.get("kullanici", ""))
    sol, sag = st.columns(2)
    secim = sol.selectbox(T("baglan.giris_sunucusu"), adlar, key="bag_sunucu",
                          help=T("baglan.hepsi_ayni_isi_gorur"))
    kullanici = sag.text_input(T("baglan.kullanici_adi"), key="bag_kullanici",
                                placeholder=T("baglan.kume_kullanici_adiniz"))
    with st.form("baglan_formu", clear_on_submit=True):
        parola = st.text_input(T("baglan.parolasi", KUME=KUME), type="password", key="bag_parola", autocomplete="off")
        st.caption(T("baglan.parolaniz_yalnizca_baglanmak_icin"))
        sakla = st.checkbox(T("baglan.baglantiyi_kaydet"), value=True, key="bag_kaydet")
        ad = st.text_input(T("baglan.baglanti_adi"), key="bag_ad", placeholder=T("baglan.baglanti_adi_ornek"),
                           max_chars=baglantilar.EN_COK_AD)
        hatirla = kasa.var() and st.checkbox(T("baglan.parolami_hatirla"), value=False, key="bag_hatirla",
                                             help=T("baglan.parolami_hatirla_yardim"))
        tikla = st.form_submit_button(T("baglan.baglan"), type="primary", width="stretch")
    if tikla:
        if not kullanici.strip() or not parola:
            st.warning(T("baglan.kullanici_adinizi_ve_parolanizi"))
        else:
            ayarlar.yaz(sunucu=secim)
            ss.pop("bag_secilen", None)
            _baglan(*secenekler[secim], kullanici, parola,
                    kaydet={"ad": ad, "parola": bool(hatirla)} if sakla or hatirla else None)
    if ss.get("test_sonucu"):
        _test_bolumu(None)        # test sırasında bağlantı koptuysa sonuç yine görünsün
    sertifika_tarifi()
    st.button(T("baglan.ilk_kez_mi_kullaniyorsunuz"), type="tertiary", on_click=sayfaya_git, args=(ILK,))
