import streamlit as st

from ..dil import T
from .. import ayarlar, betik, dogrulama as d, takip
from ..arayuz import (BAGLAN, HATALAR, ISLER, baglanti, baslik, gorev_baslat, gorev_hatasi, hata_goster, md, mesgul,
                      sayfaya_git, ss)
from ..ayristirici import boyut_yaz
from ..gonderim import GonderimBelirsiz, Paket, SbatchReddi, cakisanlar, isi_gonder
from ..sabitler import (BUYUK_DOSYA, CUDA_MODULLERI, GPU_ACIKLAMA, GPU_MODUL, CPU_MODUL, KUYRUKLAR, MODULLER,
                        ORNEK_KULLANICI, SURELER, scratch)
from ..sablonlar import SABLONLAR, sablon_kodu

SABLON, YAPISTIR, YUKLE = "sablon", "yapistir", "yukle"
YENI_KLASOR = "/yeni"          # "/" klasör adında olamaz; gerçek klasörle karışmaz
KENDIM = "ozel"


def _sablonu_kopyala():
    ss["yi_kod"] = sablon_kodu(ss["yi_sablon"])
    ss["yi_kaynak"] = YAPISTIR


def _sablon_degisti():
    s = SABLONLAR[ss["yi_sablon"]]
    ss["yi_ad"], ss["yi_sure"] = s[1], s[2]


def _kaynak_degisti():
    if ss["yi_kaynak"] == SABLON:
        _sablon_degisti()


def _gpu_degisti(kuyruk):
    k = KUYRUKLAR[kuyruk]
    ss[f"yi_cekirdek_{kuyruk}"] = min(k.cekirdek_max, max(k.cekirdek_min, ss[f"yi_gpu_{kuyruk}"] * k.gpu_basina or k.cekirdek_varsayilan))


def _kuyruk_degisti():
    k = KUYRUKLAR[ss["yi_kuyruk"]]
    ss["yi_modul"] = GPU_MODUL if k.gpu_max else CPU_MODUL
    if SURELER.get(ss.get("yi_sure"), 0) > k.sure_max:
        ss["yi_sure"] = "30dk"


def _klasorler(bag):
    """Scratch altındaki klasörler; oturumda bir kez okunur."""
    if "klasor_listesi" not in ss:
        ogeler, _ = bag.listele(scratch(bag.kullanici))
        ss["klasor_listesi"] = [o.ad for o in ogeler if o.tur == "klasor" and not o.ad.startswith(".")]
    return ss["klasor_listesi"]


def _kod_bolumu():
    """(kod metni ya da None, önerilen dosya adı)"""
    st.subheader(T("yeni_is.1_kodunuz"))
    kaynak = st.radio(T("yeni_is.kodu_nasil_vereceksiniz"), [SABLON, YAPISTIR, YUKLE], format_func=lambda x: T(f"yeni_is.kaynak.{x}"), horizontal=True, key="yi_kaynak",
                      on_change=_kaynak_degisti)
    if kaynak == SABLON:
        anahtar = st.selectbox(T("yeni_is.sablon"), list(SABLONLAR), format_func=lambda a: T(f"sablon.{a}.ad"), key="yi_sablon",
                               on_change=_sablon_degisti)
        st.caption(T(f"sablon.{anahtar}.aciklama"))
        kod = sablon_kodu(anahtar)
        with st.expander(T("yeni_is.kodu_gor")):
            st.code(kod, language="python", height=320)
        st.button(T("yeni_is.bu_kodu_degistirmek_istiyorum"), on_click=_sablonu_kopyala, key="sablon_kopyala")
        return kod, SABLONLAR[anahtar][0]
    if kaynak == YAPISTIR:
        kod = st.text_area(T("yeni_is.python_kodunuzu_buraya_yapistirin"), height=300, key="yi_kod",
                           placeholder="import torch\n…")
        return d.satir_sonu_duzelt(kod) if kod.strip() else None, None
    st.markdown(T("yeni_is.python_dosyanizi_secin_py"))
    # Etiket sabittir: dil değişince Streamlit bunu yeni bir alan sanıp seçili dosyayı düşürmesin.
    dosya = st.file_uploader("py", type=["py"], key="yukle_py", label_visibility="collapsed")
    if dosya is None:
        return None, None
    try:
        kod = d.kod_oku(dosya.getvalue())
    except d.GecersizGirdi as e:
        hata_goster(e)
        return None, None
    if not kod.strip():
        st.warning(T("yeni_is.bu_dosya_bos"))
        return None, None
    with st.expander(T("yeni_is.dosyanin_icini_gor")):
        st.code(kod, language="python", height=320)
    return kod, dosya.name


def _ek_dosyalar():
    st.markdown(T("yeni_is.kodun_kullandigi_ek_dosyalar"))
    st.caption(T("yeni_is.csv_resim_pth_zip"))
    ekler = st.file_uploader("ek", accept_multiple_files=True, key="yukle_ek", label_visibility="collapsed") or []
    if any(e.name.lower().endswith(".zip") for e in ekler):
        st.info(T("yeni_is.zip_dosyasi_oldugu_gibi"), icon="🗜️")
        zip_adi = next(e.name for e in ekler if e.name.lower().endswith(".zip"))
        st.code(f"import zipfile\nzipfile.ZipFile({zip_adi!r}).extractall()", language="python")
        st.caption(T("yeni_is.acilan_her_dosya_500"))
    toplam = sum(e.size for e in ekler)
    if toplam > BUYUK_DOSYA:
        st.warning(T("yeni_is.toplam_yukleme_uzun_surebilir", p1=boyut_yaz(toplam)))
    return ekler


def _klasor_bolumu(bag):
    """(klasör adı, yeni mi)"""
    st.subheader(T("yeni_is.2_proje_klasoru"))
    mevcut = []
    if bag is not None:
        try:
            mevcut = _klasorler(bag)
        except HATALAR as e:
            hata_goster(e)
    if mevcut:
        secenekler = mevcut + [YENI_KLASOR]
        if ss.get("yi_klasor") not in secenekler:
            ss["yi_klasor"] = son if (son := ayarlar.oku().get("son_klasor")) in mevcut else secenekler[0]
        secim = st.selectbox(T("yeni_is.dosyalar_nereye_konsun"), secenekler, key="yi_klasor",
                             format_func=lambda x: T("yeni_is.yeni_klasor") if x == YENI_KLASOR else x)
        if secim != YENI_KLASOR:
            st.caption(md(f"{scratch(bag.kullanici)}/{secim}"))
            return secim, False
    ad = st.text_input(T("yeni_is.yeni_klasorun_adi"), key="yi_yeni_klasor", placeholder="cicek-projesi").strip()
    if not mevcut and bag is None:
        st.caption(T("yeni_is.baglandiginizda_var_olan_klasorleriniz"))
    if ad in mevcut:
        return ad, False
    return ad, True


def _ayar_bolumu():
    st.subheader(T("yeni_is.3_ayarlar"))
    ad = st.text_input(T("yeni_is.is_adi"), key="yi_ad", help=T("yeni_is.ingilizce_harf_rakam_tire"))
    kuyruk = st.selectbox(T("yeni_is.kuyruk"), list(KUYRUKLAR), key="yi_kuyruk", on_change=_kuyruk_degisti,
                          format_func=lambda k: f"{k}: {T(KUYRUKLAR[k].ozet)}")
    k = KUYRUKLAR[kuyruk]
    if kuyruk in GPU_ACIKLAMA:
        st.caption(T(GPU_ACIKLAMA[kuyruk]) + T("yeni_is.is_basina_en_az", p1=k.cekirdek_min))
    a, b, c = st.columns(3)
    if k.gpu_max:
        ss.setdefault(f"yi_gpu_{kuyruk}", 1)
        gpu = a.number_input("GPU", k.gpu_min, k.gpu_max, key=f"yi_gpu_{kuyruk}", on_change=_gpu_degisti, args=(kuyruk,),
                             help=T("yeni_is.sablonlar_tek_gpu_kullanir"))
    else:
        gpu = 0
        a.text_input("GPU", T("yeni_is.yok"), disabled=True, key="gpu_yok")
    ss.setdefault(f"yi_cekirdek_{kuyruk}", k.cekirdek_varsayilan)
    cekirdek = b.number_input(T("yeni_is.cekirdek"), k.cekirdek_min, k.cekirdek_max, key=f"yi_cekirdek_{kuyruk}")
    sureler = [s for s, sn in SURELER.items() if sn <= k.sure_max] + [KENDIM]
    if ss.get("yi_sure") not in sureler:
        ss["yi_sure"] = "30dk"
    sure = c.selectbox(T("yeni_is.en_uzun_sure"), sureler, key="yi_sure", format_func=lambda x: T(f"sure.{x}"), help=T("yeni_is.is_erken_biterse_kalan"))
    saniye, hatalar = 0, []
    if sure == KENDIM:
        metin = st.text_input(T("yeni_is.sure_saat_dakika_saniye"), key="yi_sure_metin", placeholder="01:30:00")
        try:
            saniye = d.sure_oku(metin)
        except d.GecersizGirdi as e:
            hatalar.append(str(e))
    else:
        saniye = SURELER[sure]
    st.caption(T("yeni_is.sure_dolunca_is_durdurulur"))
    modul = st.selectbox(T("yeni_is.modul_hazir_program_paketi"), list(MODULLER), key="yi_modul",
                         format_func=lambda m: m + (T("yeni_is.onerilen") if m == GPU_MODUL and k.gpu_max else ""))
    st.caption(T(MODULLER[modul]))
    with st.expander(T("yeni_is.gelismis_ayarlar_genellikle_gerekmez")):
        hesap = st.text_input(T("yeni_is.hesap_a"), key="yi_hesap", placeholder=T("yeni_is.bossa_kullanici_adiniz"),
                              help=T("yeni_is.genellikle_kullanici_adinizla_aynidir"))
        ek = st.multiselect(T("yeni_is.ek_cuda_modulu"), CUDA_MODULLERI, key="yi_ek_modul",
                            help=T("yeni_is.yapay_zeka_moduluyle_birlikte"))
    return ad, kuyruk, int(cekirdek), int(gpu), saniye, modul, hesap, ek, hatalar


def goster():
    baslik(T("yeni_is.yeni_is"), T("yeni_is.python_kodunuzu_truba_nin"))
    bag = baglanti()
    ss.setdefault("yi_kaynak", SABLON)
    ss.setdefault("yi_sablon", "gpu")
    ss.setdefault("yi_ad", "gpu-testi")
    ss.setdefault("yi_sure", "10dk")
    ss.setdefault("yi_kuyruk", "akya-cuda")
    ss.setdefault("yi_modul", GPU_MODUL)
    ss.setdefault("yi_hesap", "")
    ss.setdefault("yi_kod", "")

    red = ss.get("son_red")
    if red:
        st.caption(T("yeni_is.dosyalar_yuklendi_ama_is"))
        with st.expander(T("yeni_is.truba_nin_ozgun_mesaji")):
            st.code(red or T("yeni_is.bos"), language=None)

    sol, sag = st.columns([3, 2], gap="large")
    with sol:
        kod, oneri = _kod_bolumu()
        ekler = _ek_dosyalar()
        klasor, yeni = _klasor_bolumu(bag)
        ad, kuyruk, cekirdek, gpu, saniye, modul, hesap, ek, hatalar = _ayar_bolumu()

    kod_adi = d.kod_dosya_adi(oneri or ad)
    metin = None
    h, uyarilar = d.kaynak_denetle(kuyruk, cekirdek, gpu, saniye or 1800, modul)
    hatalar += h
    try:
        ayar = betik.IsAyari(ad.strip(), kuyruk, cekirdek, gpu, saniye, modul, kod_adi,
                             hesap.strip() or (bag.kullanici if bag else ORNEK_KULLANICI), ek)
        if not hatalar:
            satirlar = betik.betik_satirlari(ayar)
            metin = betik.betik_uret(ayar)
    except d.GecersizGirdi as e:
        hatalar.append(str(e))

    with sag:
        st.subheader(T("yeni_is.slurm_betigi"))
        st.caption(T("yeni_is.panel_bunu_sizin_icin"))
        if metin:
            st.code(metin, language=None)      # renklendirme #SBATCH satırlarını soluk yorum gibi gösterirdi
            with st.expander(T("yeni_is.her_satir_ne_demek"), expanded=True):
                st.markdown("\n\n".join(f"`{s}`  \n{a}" for s, a in satirlar if s))
        else:
            st.info(T("yeni_is.ayarlardaki_eksikler_tamamlaninca_betik"))

    with sol:
        st.subheader(T("yeni_is.4_gonder"))
        if kod:
            uyarilar += d.kod_kontrol(kod, gpu)
            if oneri and kod_adi != oneri:
                st.caption(T("yeni_is.kod_dosyasi_sunucuya_adiyla", p1=md(kod_adi)))
        else:
            hatalar.append(T("yeni_is.kodunuzu_ekleyin"))
        paket = None
        if kod and metin:
            try:
                d.uzak_ad_dogrula(klasor) if klasor else d.klasor_adi_dogrula(klasor)
                paket = Paket(klasor, yeni, [(e.name, e.getvalue()) for e in ekler] +
                              [(kod_adi, kod.encode("utf-8")), (f"{ad.strip()}.slurm", metin.encode("utf-8"))],
                              f"{ad.strip()}.slurm")
                paket.denetle()
            except d.GecersizGirdi as e:
                hatalar.append(str(e))
                paket = None
        for u in dict.fromkeys(uyarilar):
            st.warning(md(u), icon="💡")
        for x in dict.fromkeys(hatalar):
            st.error(md(x), icon="✏️")
        if bag is None:
            st.info(T("yeni_is.gondermek_icin_once_baglanin"), icon="🔌")
            st.button(T("yeni_is.baglan_sayfasina_git"), on_click=sayfaya_git, args=(BAGLAN,), key="git_baglan")
        _gonder_bolumu(bag, paket if not hatalar else None, ad.strip())


def _gonderim_bitti(g, iz, paket, ad, kullanici):
    """Arka plan gönderimi bitince arayüz tarafında bir kez çalışır."""
    gonderilenler = ss.setdefault("gonderilenler", {})
    for k in ("is_verisi", "klasor_listesi", "dosya_liste"):
        ss.pop(k, None)
    if gorev_hatasi(g):
        if isinstance(g.hata, GonderimBelirsiz):
            gonderilenler[iz] = T("yeni_is.sonucu_belirsiz")
        else:
            gonderilenler.pop(iz, None)
        if isinstance(g.hata, SbatchReddi):
            ss["son_red"] = g.hata.ozgun or T("yeni_is.bos")
        return
    no, zaman = g.sonuc
    gonderilenler[iz] = T("yeni_is.is_numarasi", no=no)
    ss["gonderim_sayisi"] = ss.get("gonderim_sayisi", 0) + 1
    takip.ekle(takip.kayit_yap(no, ad, kullanici, paket.klasor, zaman))
    ayarlar.yaz(son_klasor=paket.klasor)
    ss["takip_no"] = no
    ss["oto_istek"] = True
    ss["sonraki_sayfa"] = ISLER          # takip ekranı kendiliğinden açılır


def _gonder_bolumu(bag, paket, ad):
    """Streamlit her tıklamada sayfayı baştan çalıştırır; `gonderilenler` aynı paketin iki kez gitmesini önler."""
    if mesgul():
        st.button(T("yeni_is.kuyruga_gonder"), disabled=True, width="stretch", key="gonder",
                  help=T("yeni_is.suren_islem_bitince_yeniden"))
        return
    gonderilenler = ss.setdefault("gonderilenler", {})
    hazir = bag is not None and paket is not None
    iz = paket.iz() if paket else None
    if iz in gonderilenler:
        st.info(T("yeni_is.bu_isin_aynisini_bu", p1=gonderilenler[iz]), icon="🔁")
        tekrar = st.checkbox(T("yeni_is.aynisini_bir_kez_daha"), key=f"tekrar_{iz[:12]}_{ss.get('gonderim_sayisi', 0)}")
        hazir = hazir and tekrar

    cakisma = ss.get("cakisma")
    if cakisma and (cakisma["iz"] != iz or not hazir):
        ss.pop("cakisma", None)
        cakisma = None
    onayli = []
    if cakisma:
        st.warning(T("yeni_is.klasorde_bu_adlarda_dosyalar") +
                   ", ".join(f"**{md(a)}**" for a in cakisma["adlar"]) +
                   T("yeni_is.eski_halleri_geri_getirilemez"), icon="⚠️")
        a, b = st.columns(2)
        tikla = a.button(T("yeni_is.uzerine_yaz_ve_gonder"), type="primary", width="stretch", key="uzerine_gonder")
        if b.button(T("yeni_is.vazgec"), width="stretch", key="gonder_vazgec"):
            ss.pop("cakisma", None)
            st.rerun()
        onayli = cakisma["adlar"]
    else:
        tikla = st.button(T("yeni_is.kuyruga_gonder"), type="primary", disabled=not hazir, width="stretch", key="gonder")
    if not (tikla and hazir):
        return
    ss.pop("son_red", None)
    try:
        with st.spinner(T("yeni_is.klasor_kontrol_ediliyor")):
            var = cakisanlar(bag, paket)
    except HATALAR as e:
        hata_goster(e)
        return
    if set(var) - set(onayli):
        ss["cakisma"] = {"iz": iz, "adlar": var}
    else:
        ss.pop("cakisma", None)
        gonderilenler[iz] = T("yeni_is.gonderiliyor")
        kullanici = bag.kullanici
        gorev_baslat(T("yeni_is.gonderiliyor_2", ad=ad), lambda g: isi_gonder(bag, paket, var, g),
                     lambda g: _gonderim_bitti(g, iz, paket, ad, kullanici))
    st.rerun()
