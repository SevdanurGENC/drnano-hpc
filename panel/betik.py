"""Slurm betiği ve uzak komut üretimi. Saf fonksiyonlar."""
import hashlib
import shlex
from dataclasses import dataclass, field
from typing import List, Tuple

from .dil import T
from . import dogrulama as d
from .sabitler import GPU_ACIKLAMA


@dataclass(frozen=True)
class IsAyari:
    ad: str
    kuyruk: str
    cekirdek: int
    gpu: int
    saniye: int
    modul: str
    kod_dosyasi: str
    hesap: str
    ek_moduller: List[str] = field(default_factory=list)


def betik_satirlari(a: IsAyari) -> List[Tuple[str, str]]:
    """(satır, Türkçe açıklama) listesi. Geçersiz ayarda GecersizGirdi atar."""
    ad = d.is_adi_dogrula(a.ad)
    hesap = d.kullanici_dogrula(a.hesap)
    hatalar, _ = d.kaynak_denetle(a.kuyruk, a.cekirdek, a.gpu, a.saniye, a.modul)
    if hatalar:
        raise d.GecersizGirdi(" ".join(hatalar))
    if d.kod_dosya_adi(a.kod_dosyasi) != a.kod_dosyasi:
        raise d.GecersizGirdi(T("betik.kod_dosyasinin_adi_uygun"))
    ek = d.ek_modul_dogrula(a.ek_moduller)
    s = [
        ("#!/bin/bash", T("betik.bu_dosyanin_bir_komut")),
        (f"#SBATCH -p {a.kuyruk}", T("betik.isin_girecegi_kuyruk") + (T(GPU_ACIKLAMA[a.kuyruk]) if a.kuyruk in GPU_ACIKLAMA else "")),
        (f"#SBATCH -A {hesap}", T("betik.isin_yazilacagi_truba_hesabi")),
        (f"#SBATCH -J {ad}", T("betik.listede_goreceginiz_is_adi")),
        ("#SBATCH -N 1", T("betik.bir_bilgisayar_dugum_istiyoruz")),
        ("#SBATCH -n 1", T("betik.program_bir_kez_calissin")),
        (f"#SBATCH -c {int(a.cekirdek)}", T("betik.islemci_cekirdegi_ayrilsin", p1=int(a.cekirdek))),
    ]
    if a.gpu:
        s.append((f"#SBATCH --gres=gpu:{int(a.gpu)}", T("betik.ekran_karti_gpu_ayrilsin", p1=int(a.gpu))))
    s += [
        (f"#SBATCH --time={d.sure_yaz(a.saniye)}", T("betik.en_uzun_calisma_suresi")),
        (f"#SBATCH -o {ad}-%j.out", T("betik.ekrana_yazilacak_her_sey")),
        ("", ""),
        ("module purge", T("betik.onceden_yuklu_programlari_temizler")),
        (f"module load {a.modul}", T("betik.python_ve_gerekli_paketleri")),
    ]
    s += [(f"module load {m}", T("betik.ek_cuda_kutuphanesi")) for m in ek]
    s += [
        ("export PYTHONIOENCODING=utf-8", T("betik.ciktida_turkce_harfler_duzgun")),
        ("", ""),
        (f"python -u {shlex.quote(a.kod_dosyasi)}", T("betik.sizin_kodunuzu_calistirir_u")),
    ]
    return s


def betik_uret(a: IsAyari) -> str:
    return "\n".join(satir for satir, _ in betik_satirlari(a)) + "\n"


def gonderim_izi(klasor: str, dosyalar) -> str:
    """Aynı işin iki kez gönderilmesini yakalamak için içerik özeti."""
    h = hashlib.sha256(klasor.encode())
    for ad, veri in sorted(dosyalar, key=lambda x: x[0]):
        h.update(b"\0" + ad.encode("utf-8", "replace") + b"\0" + hashlib.sha256(veri).digest())
    return h.hexdigest()


# ---- uzak komutlar: her değişken parça shlex.quote'tan geçer -------------

def k_gonder(klasor: str, betik: str) -> str:
    # date: gönderim anı sunucu saatiyle alınır (bilgisayarın saati farklı olabilir)
    return f"cd -- {shlex.quote(klasor)} && date +%s && sbatch {shlex.quote(betik)}"


def k_kuyruk(kullanici: str) -> str:
    return ("date '+%s %Y-%m-%d %H:%M:%S'; "
            f"squeue -h -u {shlex.quote(d.kullanici_dogrula(kullanici))} -o " + shlex.quote("%i|%P|%T|%M|%l|%S|%V|%r|%N|%Z|%j"))


def k_gecmis(kullanici: str) -> str:
    return (f"sacct -X -n -P -S now-7days -u {shlex.quote(d.kullanici_dogrula(kullanici))} "
            + _ALANLAR)


_ALANLAR = "-o JobID,Partition,State,Elapsed,Timelimit,Start,End,ExitCode,Submit,WorkDir,JobName"


def k_gecmis_tek(no: str) -> str:
    return f"sacct -X -n -P -j {shlex.quote(d.is_no_dogrula(no))} " + _ALANLAR


def k_ayrinti(no: str) -> str:
    return f"scontrol show job -o {shlex.quote(d.is_no_dogrula(no))}"


def k_iptal(no: str) -> str:
    return f"scancel {shlex.quote(d.is_no_dogrula(no))}"
