"""İş gönderme ve çıktı bulma adımları (arayüzsüz)."""
import io
import posixpath
import re
import time
from dataclasses import dataclass
from typing import List, NamedTuple, Optional, Tuple

from .dil import T
from . import betik, dogrulama as d
from .ayristirici import Is, is_no_bul, sbatch_hatasi, stdout_yolu
from .sabitler import scratch
from .ssh_istemci import Baglanti, SshHatasi


class SbatchReddi(SshHatasi):
    def __init__(self, ozgun: str):
        super().__init__(sbatch_hatasi(ozgun))
        self.ozgun = ozgun.strip()[:2000]


class GonderimBelirsiz(SshHatasi):
    """sbatch çağrıldı ama yanıtı alınamadı: iş kuyruğa girmiş OLABİLİR."""


class Gonderilen(NamedTuple):
    no: str
    zaman: int          # sunucu saati


@dataclass
class Paket:
    klasor: str                          # scratch altındaki klasör adı
    yeni_klasor: bool
    dosyalar: List[Tuple[str, bytes]]
    betik_adi: str

    def adlar(self) -> List[str]:
        return [a for a, _ in self.dosyalar]

    def denetle(self) -> None:
        d.uzak_ad_dogrula(self.klasor)
        if self.yeni_klasor:
            d.klasor_adi_dogrula(self.klasor)
        for a in self.adlar():
            d.uzak_ad_dogrula(a)
        if len(set(self.adlar())) != len(self.dosyalar):
            raise d.GecersizGirdi(T("gonderim.ayni_adda_iki_dosya"))

    def iz(self) -> str:
        return betik.gonderim_izi(self.klasor, self.dosyalar)


def cakisanlar(bag: Baglanti, p: Paket) -> List[str]:
    p.denetle()
    return bag.var_olanlar(posixpath.join(scratch(bag.kullanici), p.klasor), p.adlar())


def isi_gonder(bag: Baglanti, p: Paket, uzerine_onayli: List[str], gorev=None) -> Gonderilen:
    """Dosyaları yükler, sbatch çalıştırır, iş numarasını ve gönderim anını döndürür. `gorev` ilerleme ve iptal içindir."""
    p.denetle()
    kok = scratch(bag.kullanici)
    klasor = posixpath.join(kok, p.klasor)
    if p.yeni_klasor:
        bag.klasor_ac(kok, p.klasor, varsa_sorun_degil=True)
    for no, (ad, veri) in enumerate(p.dosyalar, 1):
        if gorev:
            gorev.asama = T("gonderim.dosya_yukleniyor", no=no, p2=len(p.dosyalar), ad=ad)
        bag.yukle(klasor, ad, io.BytesIO(veri), uzerine_yaz=ad in uzerine_onayli,
                  ilerleme=gorev.ilerle if gorev else None, iptal=gorev.iptal if gorev else None)
    if gorev:
        gorev.geri_donulmez(T("gonderim.is_kuyruga_veriliyor"))
    komut = betik.k_gonder(klasor, p.betik_adi)
    try:
        s = bag.calistir(komut, zaman_asimi=60)
    except SshHatasi:
        raise GonderimBelirsiz(T("gonderim.is_gonderildi_ama_truba")) from None
    no = is_no_bul(s.stdout + "\n" + s.stderr)
    if no:
        an = re.search(r"(?m)^(\d{9,11})$", s.stdout)
        return Gonderilen(no, int(an.group(1)) if an else int(time.time()))
    if s.cikis == 0 or s.cikis == -1:
        raise GonderimBelirsiz(T("gonderim.truba_nin_yanitinda_is"))
    raise SbatchReddi(s.stderr or s.stdout)


def cikti_yolu_bul(bag: Baglanti, i: Is) -> Optional[str]:
    adaylar = []
    if "[" not in i.no:
        s = bag.calistir(betik.k_ayrinti(i.no), zaman_asimi=20)
        yol = stdout_yolu(s.stdout) if s.cikis == 0 else None
        if yol and "%" not in yol:
            adaylar.append(yol)
    if i.klasor:
        adaylar += [posixpath.join(i.klasor, f"{i.ad}-{i.no}.out"), posixpath.join(i.klasor, f"slurm-{i.no}.out")]
    for yol in adaylar:
        try:
            klasor, ad = posixpath.split(d.yol_dogrula(yol, bag.kullanici))
            if bag.var_olanlar(klasor, [ad]):
                return posixpath.join(klasor, ad)
        except (d.GecersizGirdi, SshHatasi):
            continue
    return None
