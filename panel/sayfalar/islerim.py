import time

import streamlit as st

from ..dil import T
from .. import betik, takip
from ..arayuz import HATALAR, baglanti, baglanti_gerek, baslik, gorev_baslat, gorev_hatasi, hata_goster, md, mesgul, ss
from ..ayristirici import Is, cikti_ipucu, durum_bilgisi, neden_acikla, son_satirlar
from ..gonderim import cikti_yolu_bul
from ..gorev import Gorev
from . import takip_paneli

EN_AZ_ARA = 10         # düğmeye art arda basılsa da sorgular arası saniye
OTOMATIK = 60


def _sorgu_baslat(bag):
    """Sorgu arka planda yürür; TRUBA yavaş yanıt verse de sayfa donmaz."""
    k, _ = takip_paneli.secili_kayit(bag)
    onceki = (ss.get("is_verisi") or ss.get("is_eski") or {}).get("takip")
    eski = onceki[1] if onceki and k and onceki[0] == k.no else None
    ss["is_sorgu"] = Gorev(T("islerim.is_durumu"), lambda g: takip.sorgula(bag, k, eski))


def _sorgu_bitti(g):
    ss.pop("is_sorgu", None)
    ss["is_sorgu_hatasi"] = g.hata
    if g.hata is None:
        ss["is_verisi"] = ss["is_eski"] = g.sonuc
        tk = g.sonuc["takip"]
        if tk and tk[1] is not None and tk[1].asama not in takip.SURENLER:
            if ss.get("oto_kapandi") != tk[0]:      # iş bitti: otomatik yenilemeyi bir kez kapat
                ss["oto_kapandi"], ss["oto_istek"] = tk[0], False
        elif tk and tk[1] is not None and ss.get("oto_acildi") != tk[0]:
            ss["oto_acildi"], ss["oto_istek"] = tk[0], True
    else:
        ss["is_verisi"] = ss.get("is_eski") or {"zaman": time.time(), "suren": [], "gecmis": None, "takip": None,
                                                "kuyruk_hatasi": str(g.hata)}


def _ciktiyi_al(bag, i):
    def calis(g):
        g.asama = T("islerim.cikti_dosyasi_araniyor")
        yol = cikti_yolu_bul(bag, i)
        if not yol:
            return None, None
        g.asama = T("islerim.son_satirlar_okunuyor")
        veri, _ = bag.oku(yol, 48 * 1024, sondan=True, ilerleme=g.ilerle, iptal=g.iptal)
        return yol, son_satirlar(veri.decode("utf-8", "replace"))

    def bitti(g):
        if not gorev_hatasi(g):
            ss["cikti"] = {"no": i.no, "yol": g.sonuc[0], "metin": g.sonuc[1]}

    gorev_baslat(T("islerim.ciktisi_aciliyor", p1=i.ad), calis, bitti)
    st.rerun()


def _cikti_goster():
    c = ss["cikti"]
    if c["yol"] is None:
        st.info(T("islerim.cikti_dosyasi_bulunamadi_is"))
        return
    st.caption(T("islerim.son_satirlar", p1=md(c['yol'])))
    st.code(c["metin"] or T("islerim.dosya_henuz_bos"), language=None, height=300 if (c["metin"] or "").count("\n") > 12 else "content")
    ipucu = cikti_ipucu(c["metin"] or "")
    if ipucu:
        st.warning(md(ipucu), icon="💡")


def _kart(bag, i: Is, suren: bool):
    simge, ad, renk, aciklama = durum_bilgisi(i.durum)
    with st.container(border=True):
        sol, sag = st.columns([3, 1])
        with sol:
            st.markdown(f"**{md(i.ad)}**  ·  {simge} :{renk}[**{md(ad)}**]")
            parca = [T("islerim.no", no=md(i.no))]
            if i.kuyruk:
                parca.append(md(i.kuyruk))
            if i.gecen and i.durum != "PENDING":
                parca.append(T("islerim.gecen_sure", p1=md(i.gecen)) + (f" / {md(i.sinir)}" if i.sinir else ""))
            if i.bitis:
                parca.append(T("islerim.bitis", p1=md(i.bitis)))
            st.caption("  ·  ".join(parca))
            if i.gonderim:
                st.caption(T("islerim.gonderildi", p1=md(i.gonderim)))
            neden = neden_acikla(i.neden) if i.durum.startswith("PENDING") else ""
            st.markdown(md(neden or aciklama))
            if i.durum.startswith("PENDING") and i.baslangic:
                st.caption(T("islerim.tahmini_baslangic_degisebilir", p1=md(i.baslangic)))
        with sag:
            if not i.durum.startswith("PENDING"):
                if st.button(T("islerim.ciktiyi_gor"), key=f"cikti_{i.no}", width="stretch", disabled=mesgul()):
                    _ciktiyi_al(bag, i)
            izlenen = (ss["is_verisi"].get("takip") or ("",))[0]
            aday = takip.istanden(i, ss["is_verisi"]) if i.no != izlenen else None
            if aday and st.button(T("islerim.takip_et"), key=f"takip_{i.no}", width="stretch"):
                takip.ekle(aday)
                ss["takip_no"] = i.no
                ss.pop("is_verisi", None)
                st.rerun()
            if suren and st.button(T("islerim.iptal_et"), key=f"iptal_{i.no}", width="stretch"):
                ss["iptal_sor"] = i.no
        if suren and ss.get("iptal_sor") == i.no:
            _iptal_onayi(bag, i)
        if (ss.get("cikti") or {}).get("no") == i.no:
            _cikti_goster()
            if st.button(T("islerim.ciktiyi_kapat"), key=f"kapat_{i.no}", type="tertiary"):
                ss.pop("cikti", None)
                st.rerun()


def _iptal_onayi(bag, i):
    no = i.no.split("_")[0]
    dizi = T("islerim.bu_bir_is_dizisi") if "_" in i.no else ""
    st.warning(T("islerim.isi_durdurulsun_mu_geri", p1=md(i.ad), no=no, dizi=dizi))
    a, b = st.columns(2)
    if a.button(T("islerim.evet_iptal_et"), type="primary", key=f"iptal_evet_{i.no}", width="stretch"):
        ss.pop("iptal_sor", None)
        try:
            s = bag.calistir(betik.k_iptal(no))
            if s.cikis == 0:
                ss["is_mesaji"] = T("islerim.numarali_is_icin_iptal", no=no)
                ss.pop("is_verisi", None)
                st.rerun()
            st.error(T("islerim.is_iptal_edilemedi") + md(s.stderr.strip()[:300]))
        except HATALAR as e:
            hata_goster(e)
    if b.button(T("islerim.hayir_kalsin"), key=f"iptal_hayir_{i.no}", width="stretch"):
        ss.pop("iptal_sor", None)
        st.rerun()


def _liste():
    bag = baglanti()
    if bag is None:
        st.warning(T("islerim.baglanti_kapandi_baglan_sayfasindan"))
        return
    sorgu = ss.get("is_sorgu")
    if sorgu is not None and sorgu.bitti:
        _sorgu_bitti(sorgu)
        st.rerun()
    veri = ss.get("is_verisi")
    yas = time.time() - veri["zaman"] if veri else None
    a, b = st.columns([1, 3], vertical_alignment="center")
    tikla = a.button(T("islerim.yenile"), key="yenile", width="stretch", disabled=sorgu is not None)
    if sorgu is None and ((ss.get("is_otomatik") and yas is not None and yas >= OTOMATIK) or (tikla and yas >= EN_AZ_ARA)):
        _sorgu_baslat(bag)
        st.rerun()
    if sorgu is None and tikla:
        st.caption(T("islerim.az_once_yenilendi_kuyruk"))
    son = T("islerim.son_kontrol") + time.strftime("%H:%M:%S", time.localtime(veri["zaman"])) if veri else ""
    b.caption("  ·  ".join(x for x in (son, T("islerim.truba_ya_soruluyor") if sorgu is not None else "") if x))
    if ss.get("is_sorgu_hatasi") is not None and sorgu is None:
        st.error(T("islerim.son_yenileme_basarisiz_asagidaki") + md(ss["is_sorgu_hatasi"]))

    k, liste = takip_paneli.secili_kayit(bag)
    if k is not None:
        takip_paneli.goster(bag, k, liste, veri)
    if veri is None:
        return
    mesaj = ss.pop("is_mesaji", None)
    if mesaj:
        st.success(mesaj)
    st.subheader(T("islerim.bekleyen_ve_calisan_isler"))
    if veri["kuyruk_hatasi"]:
        st.error(T("islerim.kuyruk_bilgisi_alinamadi_birkac"))
        st.code(veri["kuyruk_hatasi"], language=None)
    elif not veri["suren"]:
        st.info(T("islerim.su_anda_bekleyen_ya"), icon="☕")
    for i in veri["suren"]:
        _kart(bag, i, True)

    st.subheader(T("islerim.son_7_gunde_bitenler"))
    if veri["gecmis"] is None:
        st.info(T("islerim.truba_gecmis_is_listesini"))
        suren = {i.no for i in veri["suren"]}
        for g in liste:
            if g.no not in suren and g.no != k.no:
                _kart(bag, Is(g.no, g.ad, "", T("islerim.sonucu_bilinmiyor"), "", "", klasor=g.klasor), False)
    elif not veri["gecmis"]:
        st.caption(T("islerim.bu_surede_biten_is"))
    else:
        for i in veri["gecmis"][:8]:
            _kart(bag, i, False)
        kalan = veri["gecmis"][8:40]
        if kalan:
            with st.expander(T("islerim.daha_eskiler", p1=len(kalan))):
                for i in kalan:
                    _kart(bag, i, False)


def goster():
    baslik(T("islerim.islerim"), T("islerim.gonderdiginiz_islerin_durumunu_ve"))
    if not baglanti_gerek():
        return
    bag = baglanti()
    if "oto_istek" in ss:
        ss["is_otomatik"] = ss.pop("oto_istek")
    if "is_verisi" not in ss and "is_sorgu" not in ss:
        _sorgu_baslat(bag)
    acik = st.toggle(T("islerim.dakikada_bir_kendiliginden_yenile"), key="is_otomatik",
                     help=T("islerim.takip_ettiginiz_is_surerken"))
    st.fragment(_liste, run_every=1 if "is_sorgu" in ss else OTOMATIK if acik else None)()
