import io
import os
import posixpath
import time

import streamlit as st

from ..dil import T
from .. import dogrulama as d
from ..arayuz import (HATALAR, baglanti, baglanti_gerek, baslik, gorev_baslat, gorev_hatasi, hata_goster, indirme_klasoru,
                      md, mesgul, ss)
from ..ayristirici import boyut_yaz, son_satirlar
from .baglan import kucuk_parca_ayari
from ..sabitler import BUYUK_DOSYA, KLASOR_SINIRI, MB, kokler

SAYFA_BOYU = 20
METIN_SINIRI = 200 * 1024
RESIM_SINIRI = 20 * MB
RESIM = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp")
IKILI = (".pth", ".pt", ".ckpt", ".zip", ".gz", ".tar", ".npy", ".npz", ".h5", ".pkl", ".pdf", ".xlsx", ".whl", ".safetensors")


def _git(yol):
    ss["dosya_yol"] = yol
    ss["dosya_sayfa"] = 0
    ss["dosya_ara"] = ""
    _sec(None)


def _sec(ad):
    ss["dosya_secili"] = ad
    ss.pop("goruntulenen", None)
    ss.pop("dosya_mesaj", None)


def _kok_degisti():
    _git(kokler(baglanti().kullanici)[ss["dosya_kok"]] if baglanti() else None)


def _sayfa(fark):
    ss["dosya_sayfa"] = ss.get("dosya_sayfa", 0) + fark


def _liste_al(bag, yol):
    onbellek = ss.get("dosya_liste")
    if not onbellek or onbellek["yol"] != yol:
        with st.spinner(T("dosyalarim.klasor_okunuyor")):
            ogeler, kesildi = bag.listele(yol)
        ss["dosya_liste"] = onbellek = {"yol": yol, "ogeler": ogeler, "kesildi": kesildi}
    return onbellek["ogeler"], onbellek["kesildi"]


def _tarih(zaman):
    return time.strftime("%d.%m.%Y %H:%M", time.localtime(zaman)) if zaman else ""


def _gezgin(bag, yol, kok):
    a, b = st.columns(2)
    a.button(T("dosyalarim.ust_klasor"), disabled=yol == kok, on_click=_git, args=(posixpath.dirname(yol),), width="stretch", key="ust")
    if b.button(T("dosyalarim.yenile"), width="stretch", key="dosya_yenile"):
        ss.pop("dosya_liste", None)
    ogeler, kesildi = _liste_al(bag, yol)
    if kesildi:
        st.warning(T("dosyalarim.bu_klasor_cok_kalabalik", KLASOR_SINIRI=KLASOR_SINIRI))
    if len(ogeler) > SAYFA_BOYU or ss.get("dosya_ara"):
        ara = st.text_input(T("dosyalarim.bu_klasorde_ara"), key="dosya_ara", placeholder=T("dosyalarim.dosya_adi"))
        if ara:
            ogeler = [o for o in ogeler if d.sadelestir(ara) in d.sadelestir(o.ad)]
    if not ogeler:
        st.info(T("dosyalarim.burada_gosterilecek_bir_sey"))
        return ogeler
    son = (len(ogeler) - 1) // SAYFA_BOYU
    no = ss["dosya_sayfa"] = min(max(ss.get("dosya_sayfa", 0), 0), son)
    for o in ogeler[no * SAYFA_BOYU:(no + 1) * SAYFA_BOYU]:
        x, y, z = st.columns([5, 2, 3], vertical_alignment="center")
        simge = {"klasor": "📁", "dosya": "📄", "kisayol": "🔗"}.get(o.tur, "❔")
        secili = o.ad == ss.get("dosya_secili")
        if o.tur == "klasor":
            x.button(f"{simge} {md(o.ad)}", key=f"oge_{o.ad}", type="tertiary", on_click=_git, args=(posixpath.join(yol, o.ad),))
        else:
            x.button(f"{simge} {'**' + md(o.ad) + '**' if secili else md(o.ad)}", key=f"oge_{o.ad}", type="tertiary",
                     on_click=_sec, args=(o.ad,))
            y.caption(boyut_yaz(o.boyut))
        z.caption(_tarih(o.degisim))
    if son:
        p, q, r = st.columns([1, 2, 1], vertical_alignment="center")
        p.button(T("dosyalarim.onceki"), disabled=no == 0, on_click=_sayfa, args=(-1,), width="stretch", key="onceki")
        q.caption(T("dosyalarim.sayfa_oge", p1=no + 1, p2=son + 1, p3=len(ogeler)))
        r.button(T("dosyalarim.sonraki"), disabled=no == son, on_click=_sayfa, args=(1,), width="stretch", key="sonraki")
    return ogeler


def _goster(bag, yol, o):
    uzanti = posixpath.splitext(o.ad)[1].lower()
    gunluk = uzanti in (".out", ".err", ".log")
    resim = uzanti in RESIM
    if resim and o.boyut > RESIM_SINIRI:
        st.info(T("dosyalarim.bu_resim_panelde_gostermek"))
        return
    if uzanti in IKILI:
        st.info(T("dosyalarim.bu_dosya_metin_degil"))
        return

    def bitti(g):
        if gorev_hatasi(g):
            return
        veri, toplam = g.sonuc
        if resim:
            ss["goruntulenen"] = {"ad": o.ad, "resim": veri}
        elif b"\x00" in veri[:8000]:
            ss["gorev_mesaji"] = ("bilgi", T("dosyalarim.bu_dosya_metin_degil"))
        else:
            metin = veri.decode("utf-8", "replace")
            ss["goruntulenen"] = {
                "ad": o.ad, "metin": son_satirlar(metin, 1000) if gunluk else metin, "kismi": toplam > len(veri),
                "dil": {".py": "python", ".slurm": "bash", ".sh": "bash", ".json": "json"}.get(uzanti)}

    gorev_baslat(T("dosyalarim.aciliyor", p1=o.ad), lambda g: bag.oku(yol, RESIM_SINIRI if resim else METIN_SINIRI, sondan=gunluk,
                                                       ilerleme=g.ilerle, iptal=g.iptal), bitti)
    st.rerun()


def _icerik():
    g = ss.get("goruntulenen")
    if not g or g["ad"] != ss.get("dosya_secili"):
        return
    if "resim" in g:
        try:
            from PIL import Image
            with Image.open(io.BytesIO(g["resim"])) as r:
                r.verify()
            st.image(g["resim"], width="stretch")
        except Exception:
            st.info(T("dosyalarim.resim_acilamadi_dosya_bozuk"))
    else:
        if g["kismi"]:
            st.caption(T("dosyalarim.dosya_uzun_yalnizca_bir"))
        st.code(g["metin"] or T("dosyalarim.bos_dosya"), language=g["dil"], line_numbers=True, height=420 if g["metin"].count("\n") > 16 else "content")


def _indir(bag, yol, ad):
    def bitti(g):
        if not gorev_hatasi(g):
            ss["dosya_mesaj"] = T("dosyalarim.indirildi", p1=g.sonuc)

    hedef = indirme_klasoru()
    gorev_baslat(T("dosyalarim.indiriliyor", ad=ad), lambda g: bag.indir(yol, hedef, g.ilerle, g.iptal), bitti)
    st.rerun()


def _dosya_paneli(bag, yol, ogeler):
    o = next((x for x in ogeler if x.ad == ss.get("dosya_secili") and x.tur != "klasor"), None)
    if o is None:
        st.info(T("dosyalarim.gormek_indirmek_ya_da"), icon="👈")
        return
    tam = posixpath.join(yol, o.ad)
    with st.container(border=True):
        st.markdown(f"**{md(o.ad)}**")
        st.caption(f"{boyut_yaz(o.boyut)}  ·  {_tarih(o.degisim)}")
        buyuk = o.boyut > BUYUK_DOSYA
        onay = True
        if buyuk:
            st.warning(T("dosyalarim.bu_dosya_buyuk_indirmesi", p1=boyut_yaz(o.boyut)))
            onay = st.checkbox(T("dosyalarim.yine_de_indir"), key=f"buyuk_{o.ad}")
        a, b = st.columns(2)
        if a.button(T("dosyalarim.goster"), width="stretch", key="goster", disabled=mesgul()):
            _goster(bag, tam, o)
        if b.button(T("dosyalarim.indir"), width="stretch", key="indir", disabled=not onay or mesgul()):
            _indir(bag, tam, o.ad)
        mesaj = ss.get("dosya_mesaj")
        if mesaj:
            st.success(md(mesaj), icon="✅")
            if hasattr(os, "startfile") and st.button(T("dosyalarim.klasoru_ac"), key="klasor_ac"):
                os.startfile(str(indirme_klasoru()))
        _icerik()
        with st.expander(T("dosyalarim.bu_dosyayi_sil")):
            st.markdown(T("dosyalarim.silinen_dosya_geri_getirilemez"))
            emin = st.checkbox(T("dosyalarim.dosyasini_kalici_olarak_silmek", p1=md(o.ad)), key=f"sil_onay_{yol}_{o.ad}")
            if st.button(T("dosyalarim.kalici_olarak_sil"), disabled=not emin, key="sil") and emin:
                bag.dosya_sil(yol, o.ad)
                ss.pop("dosya_liste", None)
                _sec(None)
                ss["dosya_bilgi"] = T("dosyalarim.silindi", p1=o.ad)
                st.rerun()


def _yukle(bag, yol, dosyalar, cakisan):
    def calis(g):
        for no, (ad, veri) in enumerate(dosyalar, 1):
            g.asama = f"{no}/{len(dosyalar)}: {ad}"
            bag.yukle(yol, ad, io.BytesIO(veri), uzerine_yaz=ad in cakisan, ilerleme=g.ilerle, iptal=g.iptal)
        return len(dosyalar)

    def bitti(g):
        ss.pop("dosya_liste", None)
        if not gorev_hatasi(g):
            ss["yukle_no"] = ss.get("yukle_no", 0) + 1
            ss["dosya_bilgi"] = T("dosyalarim.dosya_yuklendi", p1=g.sonuc)

    gorev_baslat(T("dosyalarim.dosya_yukleniyor"), calis, bitti)
    st.rerun()


def _yukleme(bag, yol):
    with st.expander(T("dosyalarim.bilgisayarimdan_dosya_yukle")):
        st.caption(T("dosyalarim.yuklenecek_yer", p1=md(yol)))
        # Anahtar her başarılı yüklemeden sonra değişir: seçim temizlenir, aynı dosya iki kez gitmez.
        dosyalar = st.file_uploader("dosya", accept_multiple_files=True, key=f"yukle_{ss.get('yukle_no', 0)}",
                                    label_visibility="collapsed") or []
        if any(f.name.lower().endswith(".zip") for f in dosyalar):
            st.caption(T("dosyalarim.zip_dosyalari_oldugu_gibi"))
        toplam = sum(f.size for f in dosyalar)
        onay = True
        if toplam > BUYUK_DOSYA:
            st.warning(T("dosyalarim.toplam_yukleme_uzun_surebilir", p1=boyut_yaz(toplam)))
            onay = st.checkbox(T("dosyalarim.yine_de_yukle"), key="buyuk_yukle")
        mevcut = {o.ad for o in (ss.get("dosya_liste") or {}).get("ogeler", [])}
        cakisan = [f.name for f in dosyalar if f.name in mevcut]
        uzerine = False
        if cakisan:
            st.warning(T("dosyalarim.zaten_var") + ", ".join(md(c) for c in cakisan) + T("dosyalarim.eski_halleri_geri_getirilemez"))
            uzerine = st.checkbox(T("dosyalarim.bu_dosyalarin_uzerine_yaz"), key="uzerine_" + "_".join(sorted(cakisan)))
            onay = onay and uzerine
        if st.button(T("dosyalarim.yukle"), type="primary", disabled=not dosyalar or not onay or mesgul(), key="yukle_dugme"):
            if len({f.name for f in dosyalar}) != len(dosyalar):
                raise d.GecersizGirdi(T("dosyalarim.ayni_adda_iki_dosya"))
            _yukle(bag, yol, [(f.name, f.getvalue()) for f in dosyalar], set(cakisan))
    with st.expander(T("dosyalarim.yeni_klasor")):
        with st.form("klasor_formu", clear_on_submit=True):
            ad = st.text_input(T("dosyalarim.klasor_adi"), placeholder="yeni-proje", key="yeni_klasor_adi")
            if st.form_submit_button(T("dosyalarim.olustur")):
                bag.klasor_ac(yol, ad)
                for k in ("dosya_liste", "klasor_listesi"):
                    ss.pop(k, None)
                ss["dosya_bilgi"] = T("dosyalarim.klasoru_olusturuldu", p1=ad.strip())
                st.rerun()


def goster():
    baslik(T("dosyalarim.dosyalarim"), T("dosyalarim.truba_daki_dosyalarinizi_gosterir"))
    if not baglanti_gerek():
        return
    bag = baglanti()
    k = kokler(bag.kullanici)
    secim = st.radio(T("dosyalarim.nerede"), list(k), horizontal=True, key="dosya_kok", format_func=lambda x: T(f"kok.{x}"), on_change=_kok_degisti)
    kok = k[secim]
    yol = ss.get("dosya_yol")
    if not yol or not d.icinde_mi(yol, kok):
        yol = ss["dosya_yol"] = kok
    if "scratch" in kok:
        st.caption(T("dosyalarim.buradaki_dosyalar_en_fazla"))
    else:
        st.caption(T("dosyalarim.buradaki_dosyalar_kendiliginden_silinmez"))
    st.markdown(f"📍 **{md(yol)}**")
    bilgi = ss.pop("dosya_bilgi", None)
    if bilgi:
        st.success(md(bilgi))
    sol, sag = st.columns([3, 2], gap="large")
    ogeler = []
    with sol:
        try:
            ogeler = _gezgin(bag, yol, kok)
        except HATALAR as e:
            hata_goster(e)
            st.button(T("dosyalarim.basa_don"), on_click=_git, args=(kok,), key="basa_don")
            return
    with sag:
        try:
            _dosya_paneli(bag, yol, ogeler)
            _yukleme(bag, yol)
            kucuk_parca_ayari(bag, "kucuk_dosya")
            st.caption(T("dosyalarim.indirme_takilirsa_baglan_sayfasindaki"))
        except HATALAR as e:
            hata_goster(e)
