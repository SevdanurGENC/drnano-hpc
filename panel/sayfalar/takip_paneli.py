"""İşlerim sayfasının üstündeki görsel iş takibi."""
import io
import posixpath
import time

import streamlit as st

from ..dil import T
from .. import takip as t
from ..arayuz import (DOSYALAR, YENI, gorev_baslat, gorev_hatasi, indirme_klasoru, md, mesgul, sayfaya_git, ss)
from ..ayristirici import boyut_yaz, cikti_ipucu, neden_acikla
from ..sabitler import MB, PROFIL

RESIM = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp")
# (zemin, yazı, çizgi). Renkli kutular kendi zemin ve yazı rengini taşır; bekleyen kutu temanın rengini alır.
# Böylece açık ve koyu görünümün ikisinde de okunur (karşıtlık test_diller_tema.py içinde ölçülür).
RENK = {"tamam": ("#DDEFE2", "#1E4D33", "#7FB08C"), "simdi": ("#A8492B", "#FFFFFF", "#E09A7E"),
        "bekliyor": ("transparent", "inherit", "rgba(128,128,128,.55)"),
        "iyi": ("#1F6B43", "#FFFFFF", "#7FB08C"), "kotu": ("#A62323", "#FFFFFF", "#E08A8A"), "notr": ("#5B5650", "#FFFFFF", "#A39C94")}


def adimlar(r: t.Durum):
    """[(ad, görünüm)] : Gönderildi, Sırada, Çalışıyor, son."""
    a = r.asama
    if a == t.GONDERILDI:
        g = ("simdi", "bekliyor", "bekliyor", "bekliyor")
    elif a == t.SIRADA:
        g = ("tamam", "simdi", "bekliyor", "bekliyor")
    elif a == t.CALISIYOR:
        g = ("tamam", "tamam", "simdi", "bekliyor")
    else:
        son = {t.BITTI: "iyi", t.HATA: "kotu", t.SURE: "kotu"}.get(a, "notr")
        g = ("tamam", "tamam", "tamam" if r.basladi else "bekliyor", son)
    return list(zip((T("takip_paneli.gonderildi"), T("takip_paneli.sirada"), T("takip_paneli.calisiyor"), T(f"asama.{a}.son") if a in (t.HATA, t.IPTAL, t.SURE, t.BELIRSIZ) else T("takip_paneli.bitti")), g))


def _serit(r):
    """Yalnızca sabit metinlerden oluşur; dışarıdan gelen yazı HTML'e girmez."""
    simge = {"tamam": "✓", "simdi": "●", "bekliyor": "○", "iyi": "✓", "kotu": "✕", "notr": "■"}
    kutu = ""
    for ad, g in adimlar(r):
        zemin, yazi, cizgi = RENK[g]
        kalin = "700" if g not in ("tamam", "bekliyor") else "500"
        simdi = ' aria-current="step"' if kalin == "700" else ""
        kutu += (f'<div{simdi} style="flex:1 1 130px;text-align:center;padding:.7rem .4rem;border-radius:.6rem;background:{zemin};'
                 f'color:{yazi};border:1px solid {cizgi};font-weight:{kalin}">{simge[g]} {ad}</div>')
    st.markdown(f'<div style="display:flex;flex-wrap:wrap;gap:.5rem;margin:.3rem 0 .6rem">{kutu}</div>', unsafe_allow_html=True)


def _olcumler(r):
    a, b, c = st.columns(3)
    a.metric(T("takip_paneli.sirada_bekleme"), t.sure_anlat(r.bekleme))
    if r.asama == t.SIRADA:
        b.metric(T("takip_paneli.istenen_sure"), t.sure_anlat(t.sure_saniye(r.sinir)))
        c.metric(T("takip_paneli.tahmini_baslangic"), r.tahmini[5:16].replace("-", "/") if r.tahmini else T("takip_paneli.henuz_hesaplanmadi"),
                 help=T("takip_paneli.slurm_un_tahminidir_ay"))
    elif r.asama != t.GONDERILDI:
        b.metric(T("takip_paneli.calisma_suresi"), t.sure_anlat(r.calisma))
        c.metric(T("takip_paneli.istenen_en_uzun_sure"), t.sure_anlat(t.sure_saniye(r.sinir)))


def _onizle(bag, yol, ad):
    def bitti(g):
        if not gorev_hatasi(g):
            ss["takip_onizleme"] = (yol, g.sonuc[0])
    gorev_baslat(T("takip_paneli.aciliyor", ad=ad), lambda g: bag.oku(yol, 20 * MB, ilerleme=g.ilerle, iptal=g.iptal), bitti)
    st.rerun()


def _indir(bag, yol, ad):
    hedef = indirme_klasoru()

    def bitti(g):
        if not gorev_hatasi(g):
            ss["gorev_mesaji"] = ("iyi", T("takip_paneli.indirildi", p1=g.sonuc))
    gorev_baslat(T("takip_paneli.indiriliyor", ad=ad), lambda g: bag.indir(yol, hedef, g.ilerle, g.iptal), bitti)
    st.rerun()


def _klasore_git(yol):
    ss["dosya_yol"] = yol
    ss["dosya_kok"] = "home" if yol.startswith(PROFIL.home_kok + "/") else "scratch"
    ss["dosya_secili"] = None
    sayfaya_git(DOSYALAR)


def _dosyalar(bag, k, r):
    st.markdown(T("takip_paneli.gonderimden_sonra_olusan_veya"))
    if r.dosya_kesik:
        st.caption(T("takip_paneli.klasor_cok_kalabalik_listede"))
    if not r.dosyalar:
        st.caption(T("takip_paneli.yeni_dosya_gorunmuyor"))
    for o in r.dosyalar[:12]:
        yol = posixpath.join(k.klasor, o.ad)
        a, b, c = st.columns([4, 1, 1], vertical_alignment="center")
        a.markdown(f"{'📁' if o.tur == 'klasor' else '📄'} {md(o.ad)}  \n:gray[{boyut_yaz(o.boyut) if o.tur == 'dosya' else T('takip_paneli.klasor')}]")
        if o.tur == "klasor":
            c.button(T("takip_paneli.ac"), key=f"tk_ac_{o.ad}", on_click=_klasore_git, args=(yol,), width="stretch")
            continue
        if o.ad.lower().endswith(RESIM) and o.boyut <= 20 * MB and \
                b.button(T("takip_paneli.onizle"), key=f"tk_on_{o.ad}", disabled=mesgul(), width="stretch"):
            _onizle(bag, yol, o.ad)
        if c.button(T("takip_paneli.indir"), key=f"tk_in_{o.ad}", disabled=mesgul(), width="stretch"):
            _indir(bag, yol, o.ad)
        on = ss.get("takip_onizleme")
        if on and on[0] == yol:
            try:
                from PIL import Image
                with Image.open(io.BytesIO(on[1])) as resim:
                    resim.verify()
                st.image(on[1], width="stretch")
            except Exception:
                st.info(T("takip_paneli.resim_acilamadi_dosya_bozuk"))
    st.caption(T("takip_paneli.ayni_klasorde_calisan_baska"))
    st.button(T("takip_paneli.proje_klasorunu_ac"), key="tk_klasor", on_click=_klasore_git, args=(k.klasor,))


def _birak(no):
    t.birak(no)
    ss.pop("takip_no", None)
    ss.pop("is_verisi", None)


def secili_kayit(bag):
    """Takip edilen iş: seçilmiş olan, yoksa en son gönderilen."""
    liste = t.kayitlar(bag.kullanici)
    return next((k for k in liste if k.no == ss.get("takip_no")), liste[0] if liste else None), liste


def goster(bag, k, liste, veri):
    takip = (veri or {}).get("takip")
    r = takip[1] if takip and takip[0] == k.no else None
    ilk = r is None
    if ilk:
        r = t.Durum(t.GONDERILDI, False, max(0, int(time.time()) - k.zaman))
    with st.container(border=True):
        a, b = st.columns([3, 2], vertical_alignment="center")
        a.markdown(f"### 🔎 {md(k.ad)}")
        a.caption(T("takip_paneli.is_numarasi", p1=k.no, p2=md(k.klasor)))
        if len(liste) > 1:
            adlar = {x.no: f"{x.ad} ({x.no})" for x in liste}
            secim = b.selectbox(T("takip_paneli.takip_edilen_is"), list(adlar), index=list(adlar).index(k.no), format_func=adlar.get,
                                key=f"takip_sec_{k.no}")
            if secim != k.no:
                ss["takip_no"] = secim
                ss.pop("is_verisi", None)
                st.rerun()
        _serit(r)
        if ilk and veri is not None:
            st.warning(T("takip_paneli.kuyruk_bilgisi_alinamadigi_icin"))
        elif ilk:
            st.markdown(T("takip_paneli.su_anda_truba_dan"))
        elif r.asama == t.BELIRSIZ:
            st.warning(md(t.not_metni(r)), icon="❔")
        else:
            ne, yap = T(f"asama.{r.asama}.ne"), T(f"asama.{r.asama}.yap")
            st.markdown(T("takip_paneli.su_anda_siz_ne", ne=ne, yap=yap))
            neden = neden_acikla(r.neden) if r.asama == t.SIRADA else ""
            if neden:
                st.markdown(T("takip_paneli.neden_bekliyor", p1=md(neden)))
            if r.asama == t.HATA and r.cikis not in ("", "0:0"):
                st.caption(T("takip_paneli.slurm_cikis_kodu", p1=md(r.cikis)))
            if r.notlar:
                st.caption(md(t.not_metni(r)))
        if not ilk and r.asama != t.GONDERILDI and not (r.asama == t.BELIRSIZ and r.calisma is None):
            _olcumler(r)
        if r.asama == t.CALISIYOR:
            tur = t.tur_bul(r.cikti or "")
            if tur:
                st.progress(tur[0] / tur[1], T("takip_paneli.kodunuzun_yazdigina_gore_tur", p1=tur[0], p2=tur[1]))
            else:
                st.caption(T("takip_paneli.kodunuz_epoch_3_8"))
        if r.cikti is not None:
            st.markdown(T("takip_paneli.kodunuzun_yazdigi_son_satirlar"))
            st.code("\n".join(r.cikti.split("\n")[-15:]) or T("takip_paneli.henuz_bir_sey_yazmadi"), language=None)
            ipucu = cikti_ipucu(r.cikti) if r.asama in (t.HATA, t.SURE, t.BELIRSIZ) else ""
            if ipucu:
                st.warning(md(ipucu), icon="💡")
        elif r.asama not in (t.SIRADA, t.GONDERILDI):
            st.caption(T("takip_paneli.cikti_dosyasi_henuz_bulunamadi"))
        if r.asama not in t.SURENLER and not (r.asama == t.IPTAL and not r.basladi):
            _dosyalar(bag, k, r)
        x, y = st.columns(2)
        if r.asama in (t.HATA, t.SURE, t.IPTAL):
            x.button(T("takip_paneli.yeni_is_sayfasina_git"), key="tk_yeni", on_click=sayfaya_git, args=(YENI,), width="stretch")
        y.button(T("takip_paneli.takibi_birak"), key="tk_birak", on_click=_birak, args=(k.no,), width="stretch", help=T("takip_paneli.isi_iptal_etmez_yalnizca"))
