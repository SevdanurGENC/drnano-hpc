"""Bağlantı testi: küçükten büyüğe veri okuyup nerede takıldığını söyler."""
import posixpath
import time
from dataclasses import dataclass, field
from typing import List, Optional

from .dil import T
from .ayristirici import boyut_yaz
from .sabitler import MSSFIX_SATIRI, scratch
from .ssh_istemci import AktarimIptal, Baglanti, SshHatasi

KB = 1024
ADIMLAR = [1 * KB, 64 * KB, 1024 * KB]
EN_UZUN = 90


@dataclass
class Adim:
    ad: str
    tamam: bool
    sure: float = 0
    not_: str = ""


@dataclass
class TestSonucu:
    __test__ = False            # pytest bunu test sınıfı sanmasın
    adimlar: List[Adim] = field(default_factory=list)
    ozet: str = ""
    basarili: bool = False
    takildi: bool = False       # veri akışı durdu: VPN ayarı önerilir


def _ornek_dosya(bag: Baglanti):
    """Zaten var olan dosyalardan en uygununu seçer; yeni dosya oluşturmaz."""
    kok = scratch(bag.kullanici)
    adaylar = []
    bakilacak = [kok]
    while bakilacak:
        klasor = bakilacak.pop(0)
        try:
            ogeler = bag.listele(klasor)[0]
            adaylar += [(o.boyut, posixpath.join(klasor, o.ad)) for o in ogeler if o.tur == "dosya" and o.boyut]
            if any(a[0] >= ADIMLAR[-1] for a in adaylar):
                break
            if klasor == kok:          # en son değişen birkaç proje klasörü yeter
                alt = sorted((o for o in ogeler if o.tur == "klasor"), key=lambda o: o.degisim, reverse=True)
                bakilacak = [posixpath.join(kok, o.ad) for o in alt[:5]]
        except SshHatasi:
            if not bag.acik_mi():
                raise
    if not adaylar:
        return None, 0
    yeterli = [a for a in adaylar if a[0] >= ADIMLAR[-1]]
    boyut, yol = min(yeterli) if yeterli else max(adaylar)
    return yol, boyut


def calistir(bag: Baglanti, gorev=None) -> TestSonucu:
    s = TestSonucu()

    def dene(ad, f) -> Optional[object]:
        if gorev:
            gorev.asama, gorev.tamam, gorev.toplam = ad, 0, 0
        t = time.monotonic()
        try:
            r = f()
        except AktarimIptal:
            raise
        except SshHatasi as e:
            s.adimlar.append(Adim(ad, False, time.monotonic() - t, str(e)))
            return None
        s.adimlar.append(Adim(ad, True, time.monotonic() - t))
        return r if r is not None else True

    if dene(T("baglanti_testi.kucuk_komut"), lambda: bag.calistir("true", zaman_asimi=15)) is None:
        s.ozet = (T("baglanti_testi.en_kucuk_komut_bile"))
        return s
    ornek = dene(T("baglanti_testi.klasor_listesi"), lambda: _ornek_dosya(bag))
    if ornek is None:
        s.ozet = T("baglanti_testi.komutlar_calisiyor_ama_klasor")
        return s
    yol, boyut = ornek
    if yol is None:
        s.ozet = T("baglanti_testi.komutlar_ve_klasor_listesi")
        return s
    okunan = []
    for n in ADIMLAR:
        if boyut < n and okunan:
            s.ozet = T("baglanti_testi.denenen_her_sey_calisti", p1=boyut_yaz(n))
            s.basarili = True
            return s
        boy = boyut_yaz(min(n, boyut))
        ad = T("baglanti_testi.okuma", p1=boy)
        if dene(ad, lambda: bag.oku(yol, n, ilerleme=gorev.ilerle if gorev else None, iptal=gorev.iptal if gorev else None,
                                    en_cok_saniye=EN_UZUN)) is None:
            onceki = (T("baglanti_testi.sorunsuz_geldi_gelirken_takildi", p1=okunan[-1], p2=boy) if okunan
                      else T("baglanti_testi.komutlar_calisiyor_ama_en"))
            s.ozet = (T("baglanti_testi.nedeni_buradan_kesin_soylenemez", onceki=onceki, MSSFIX_SATIRI=MSSFIX_SATIRI))
            s.takildi = True
            return s
        okunan.append(boy)
    s.basarili = True
    hiz = ADIMLAR[-1] / max(s.adimlar[-1].sure, 0.001)
    s.ozet = T("baglanti_testi.baglanti_su_anda_sorunsuz", p1=boyut_yaz(int(hiz)))
    return s
