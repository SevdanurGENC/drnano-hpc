"""Gönderilen işin aşama aşama takibi.

Diske yalnızca iş numarası, adı, klasörü ve gönderilme zamanı yazılır; kullanıcı adı ve parola yazılmaz.
"""
import json
import os
import re
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import List, Optional, Tuple

from .dil import T
from . import betik, dogrulama as d
from .ayristirici import Is, sacct_oku, scontrol_oku, son_satirlar, squeue_oku
from .gonderim import cikti_yolu_bul
from .sabitler import PROFIL, scratch
from .ssh_istemci import Baglanti, Oge, SshHatasi, veri_klasoru

EN_COK_KAYIT = 20
YENI_SURE = 120          # bu kadar saniye boyunca listede görünmemek normal sayılır

GONDERILDI, SIRADA, CALISIYOR, BITTI, HATA, IPTAL, SURE, BELIRSIZ = (
    "gonderildi", "sirada", "calisiyor", "bitti", "hata", "iptal", "sure", "belirsiz")
SURENLER = (GONDERILDI, SIRADA, CALISIYOR)
# Metinler: asama.<ad>.ne / .yap / .son


@dataclass(frozen=True)
class Kayit:
    no: str
    ad: str
    klasor: str
    zaman: int           # gönderilme anı (sunucu saati, epoch)


# ---- kalıcı kayıt ---------------------------------------------------------

def _dosya():
    return veri_klasoru() / "takip.json"


def _gecerli(x) -> Optional[Kayit]:
    try:
        no, ad, klasor, zaman = d.is_no_dogrula(x["no"]), str(x["ad"]), str(x["klasor"]), int(x["zaman"])
    except (KeyError, TypeError, ValueError):
        return None
    if not any(d.icinde_mi(klasor, k) for k in (PROFIL.scratch_kok, PROFIL.home_kok)) or not ad.isprintable() or len(ad) > 200 or zaman < 0:
        return None
    return Kayit(no, ad, klasor, zaman)


def kayitlar(kullanici: Optional[str] = None) -> List[Kayit]:
    """En yeni başta. Dosya bozuksa boş liste döner; panel çalışmaya devam eder."""
    try:
        ham = json.loads(_dosya().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    hepsi = [k for k in map(_gecerli, ham if isinstance(ham, list) else []) if k]
    if kullanici is not None:
        def benim(k):
            try:
                return bool(d.yol_dogrula(k.klasor, kullanici))
            except d.GecersizGirdi:
                return False
        hepsi = [k for k in hepsi if benim(k)]
    return hepsi


def _yaz(liste: List[Kayit]) -> None:
    f = _dosya()
    gecici = f.with_suffix(".tmp")
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        gecici.write_text(json.dumps([asdict(k) for k in liste[:EN_COK_KAYIT]], ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(gecici, f)
    except OSError:
        pass             # kaydedilemezse takip yalnızca açık oturumda İşlerim listesinden sürer


def ekle(k: Kayit) -> None:
    _yaz([k] + [x for x in kayitlar() if x.no != k.no])


def birak(no: str) -> None:
    _yaz([x for x in kayitlar() if x.no != no])


# ---- saf mantık -----------------------------------------------------------

@dataclass
class Durum:
    asama: str
    basladi: bool = False                 # kod hiç çalışmaya başladı mı
    bekleme: Optional[int] = None         # saniye
    calisma: Optional[int] = None
    sinir: str = ""
    neden: str = ""
    tahmini: str = ""
    cikis: str = ""
    kaynak: str = ""                      # sonucun nereden öğrenildiği
    notlar: List[Tuple[str, str]] = field(default_factory=list)    # (dil anahtarı, ayrıntı)
    cikti_yolu: Optional[str] = None
    cikti: Optional[str] = None
    dosyalar: List[Oge] = field(default_factory=list)
    dosya_kesik: bool = False


def sure_saniye(metin: str) -> Optional[int]:
    """Slurm süreleri: 12:31, 1:02:03, 1-02:03:04"""
    m = re.fullmatch(r"(?:(\d+)-)?(?:(\d+):)?(\d+):(\d+)(?:\.\d+)?", (metin or "").strip())
    if not m:
        return None
    g, sa, dk, sn = (int(x or 0) for x in m.groups())
    return g * 86400 + sa * 3600 + dk * 60 + sn


def sure_anlat(s: Optional[int]) -> str:
    if s is None:
        return T("birim.bilinmiyor")
    s = max(0, int(s))
    if s < 60:
        return T("birim.saniye", n=s)
    parcalar = (("gun", s // 86400), ("saat", s % 86400 // 3600), ("dakika", s % 3600 // 60))
    return " ".join(T(f"birim.{b}", n=n) for b, n in parcalar if n)


def _fark(a: str, b: str) -> Optional[int]:
    """İki Slurm tarihi arasındaki saniye (b - a)."""
    try:
        return int((datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds())
    except ValueError:
        return None


def epoka_cevir(tarih: str, sunucu_epok: int, sunucu_yerel: str) -> Optional[int]:
    """Slurm'ün yerel tarihini, sunucunun aynı andaki iki saatini kullanarak epoch'a çevirir."""
    f = _fark(tarih, sunucu_yerel)
    return None if f is None else sunucu_epok - f


def saat_oku(metin: str) -> Tuple[Optional[int], str]:
    m = re.search(r"(?m)^(\d{9,11}) (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)$", metin)
    return (int(m.group(1)), m.group(2)) if m else (None, "")


def tur_bul(metin: str) -> Optional[Tuple[int, int]]:
    """Çıktıdaki son "Epoch 3/8" ya da "Tur 3/8" bilgisini bulur. Yoksa None; yüzde uydurulmaz."""
    son = None
    for m in re.finditer(r"(?i)\b(?:epochs?|tur|dönem)\b\s*[:#]?\s*\[?\s*(\d{1,6})\s*/\s*(\d{1,6})\b", metin or ""):
        a, b = int(m.group(1)), int(m.group(2))
        if 0 < b and a <= b:
            son = (a, b)
    return son


_IPTAL, _SURE = ("CANCELLED", "PREEMPTED"), ("TIMEOUT", "DEADLINE")


def durum_belirle(k: Kayit, simdi: int, kuyrukta: Optional[Is], gecmis: Optional[Is], sacct_var: bool,
                  kaynak: str = "sacct") -> Durum:
    """Aşamayı yalnızca Slurm'ün söylediklerinden çıkarır. Bilgi yoksa başarı VARSAYILMAZ."""
    gecen = max(0, simdi - k.zaman)
    if kuyrukta is not None:
        calisma = sure_saniye(kuyrukta.gecen) or 0
        if kuyrukta.durum in ("RUNNING", "COMPLETING", "SUSPENDED"):
            return Durum(CALISIYOR, True, max(0, gecen - calisma), calisma, kuyrukta.sinir)
        if kuyrukta.durum in ("PENDING", "CONFIGURING", "REQUEUED"):
            return Durum(SIRADA, False, gecen, None, kuyrukta.sinir, kuyrukta.neden, kuyrukta.baslangic)
    if gecmis is not None:
        ad = gecmis.durum.split(" ")[0].rstrip("+").upper()
        calisma = sure_saniye(gecmis.gecen)
        basladi = bool(gecmis.baslangic) and bool(calisma)
        r = Durum(BELIRSIZ, basladi, _fark(gecmis.gonderim, gecmis.baslangic), calisma, gecmis.sinir,
                  cikis=gecmis.cikis, kaynak=kaynak)
        if ad == "COMPLETED":
            r.asama = BITTI if gecmis.cikis in ("", "0:0") else HATA
        elif ad in _IPTAL:
            r.asama = IPTAL
        elif ad in _SURE:
            r.asama = SURE
        elif ad in ("PENDING", "RUNNING", "COMPLETING", "CONFIGURING", "REQUEUED", "SUSPENDED"):
            r.notlar.append(("takip.sonuc_bekleniyor", ""))
        elif ad:
            r.asama = HATA
        return r
    if gecen < YENI_SURE:
        return Durum(GONDERILDI, False, gecen)
    return Durum(BELIRSIZ, False, notlar=[("takip.kayit_yok" if sacct_var else "takip.sacct_yok", ""), ("takip.belirsiz", "")])


def not_metni(r: Durum) -> str:
    return " ".join(T(k, ayrinti=x) for k, x in r.notlar)


def yeni_dosyalar(ogeler: List[Oge], zaman: int) -> List[Oge]:
    """Gönderimden sonra oluşan veya değişenler; panelin yüklediği kod ve betik hariç. En yeni başta."""
    return sorted((o for o in ogeler if o.degisim > zaman and not o.ad.startswith(".panel-")
                   and not o.ad.endswith((".slurm", ".py")) and o.tur in ("dosya", "klasor")),
                  key=lambda o: o.degisim, reverse=True)


# ---- sorgu (arka planda çalışır) -----------------------------------------

def sorgula(bag: Baglanti, secili: Optional[Kayit], eski: Optional[Durum] = None) -> dict:
    """Kuyruğu, geçmişi ve takip edilen işi tek seferde okur."""
    basladi = time.time()
    s = bag.calistir(betik.k_kuyruk(bag.kullanici))
    epok, yerel = saat_oku(s.stdout)
    suren = squeue_oku(s.stdout)
    veri = {"zaman": basladi, "epok": epok or int(basladi), "yerel": yerel, "suren": suren, "gecmis": None, "takip": None,
            "kuyruk_hatasi": "" if s.cikis == 0 else (s.stderr.strip() or T("takip.bilinmeyen_hata"))[:500]}
    try:
        g = bag.calistir(betik.k_gecmis(bag.kullanici))
        if g.cikis == 0:
            veri["gecmis"] = sacct_oku(g.stdout, hepsi=True)
    except SshHatasi:
        if not bag.acik_mi():
            raise
    if secili is not None:
        if veri["kuyruk_hatasi"]:
            veri["takip"] = (secili.no, eski)       # kuyruk okunamadı: "bitti" sanma, son bilineni koru
        else:
            veri["takip"] = (secili.no, _takip(bag, secili, veri, eski))
    if veri["gecmis"] is not None:
        nolar = {i.no for i in suren}
        veri["gecmis"] = [i for i in veri["gecmis"] if i.no not in nolar and not i.suruyor()]
    return veri


def _takip(bag: Baglanti, k: Kayit, veri: dict, eski: Optional[Durum]) -> Durum:
    kuyrukta = next((i for i in veri["suren"] if i.no == k.no), None)
    gecmis, kaynak = None, "sacct"
    if kuyrukta is None:
        gecmis = next((i for i in veri["gecmis"] or [] if i.no == k.no), None)
        if gecmis is None and veri["gecmis"] is not None:       # 7 günden eski olabilir
            s = bag.calistir(betik.k_gecmis_tek(k.no))
            gecmis = next((i for i in sacct_oku(s.stdout, hepsi=True) if i.no == k.no), None) if s.cikis == 0 else None
        if gecmis is None or gecmis.suruyor():
            s = bag.calistir(betik.k_ayrinti(k.no))            # yeni biten işi Slurm kısa süre daha hatırlar
            yeni = scontrol_oku(s.stdout) if s.cikis == 0 else None
            if yeni is not None and yeni.no == k.no:
                if yeni.suruyor():
                    kuyrukta = yeni
                else:
                    gecmis, kaynak = yeni, "scontrol"
    r = durum_belirle(k, veri["epok"], kuyrukta, gecmis, veri["gecmis"] is not None, kaynak)
    if r.asama in (SIRADA, GONDERILDI):
        return r
    try:
        r.cikti_yolu = cikti_yolu_bul(bag, Is(k.no, k.ad, "", "", "", "", klasor=k.klasor))
        if r.cikti_yolu:
            ham, _ = bag.oku(r.cikti_yolu, 48 * 1024, sondan=True, en_cok_saniye=40)
            r.cikti = son_satirlar(ham.decode("utf-8", "replace"), 40)
        if r.asama != CALISIYOR:
            ogeler, r.dosya_kesik = bag.listele(k.klasor, sinir=2000)
            r.dosyalar = yeni_dosyalar(ogeler, k.zaman)
    except (SshHatasi, d.GecersizGirdi) as e:
        if not bag.acik_mi():
            raise
        r.notlar.append(("takip.okunamadi", str(e)))
        if eski is not None and r.cikti is None:
            r.cikti, r.cikti_yolu = eski.cikti, eski.cikti_yolu
    return r


def istanden(i: Is, veri: dict) -> Optional[Kayit]:
    """Panel dışından gönderilmiş bir işi de takibe almak için kayıt üretir."""
    if not i.klasor or not veri.get("yerel"):
        return None
    zaman = epoka_cevir(i.gonderim, veri["epok"], veri["yerel"])
    return None if zaman is None else _gecerli({"no": i.no, "ad": i.ad, "klasor": i.klasor, "zaman": zaman})


def kayit_yap(no: str, ad: str, kullanici: str, klasor: str, zaman: int) -> Kayit:
    return Kayit(no, ad, f"{scratch(kullanici)}/{klasor}", zaman)
