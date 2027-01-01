"""Komut rehberi, sözlük ve sık hatalar. Yalnızca veri + arama."""
import shlex
from dataclasses import dataclass
from typing import Dict, List, Optional

from .dil import T
from .dogrulama import kullanici_dogrula, sadelestir
from .sabitler import GPU_MODUL, PROFIL, SUNUCULAR

GUVENLI, DIKKAT, TEHLIKE = "guvenli", "dikkat", "tehlikeli"
SIMGE = {GUVENLI: "🟢", DIKKAT: "🟠", TEHLIKE: "🔴"}


@dataclass(frozen=True)
class Komut:
    kategori: str
    ad: str
    komut: str                     # {u} kullanıcı, {S} scratch, {H} home, {UI} sunucu, {M} modül
    seviye: str = GUVENLI
    calistir: Optional[str] = None  # IZINLI sözlüğündeki anahtar


def _yer() -> Dict[str, str]:
    return {"{S}": PROFIL.scratch_kok, "{H}": PROFIL.home_kok, "{UI}": next(iter(SUNUCULAR.values())), "{M}": GPU_MODUL,
            "{K}": T(PROFIL.kota)}


def doldur(metin: str, kullanici: str) -> str:
    for a, b in _yer().items():
        metin = metin.replace(a, b)
    return metin.replace("{u}", kullanici)


# "Çalıştır" düğmesi YALNIZCA bu sabit listeyi kullanır; serbest metin kabul edilmez.
IZINLI: Dict[str, str] = {
    "whoami": "whoami",
    "hostname": "hostname",
    "date": "date",
    "ls_scratch": "ls -lh {S}/{u}",
    "ls_home": "ls -lh {H}/{u}",
    "squeue": "squeue -u {u}",
    "squeue_start": "squeue -u {u} --start",
    "sacct": "sacct -X -S now-7days -u {u} -o JobID,JobName,Partition,State,Elapsed,ExitCode",
    "sinfo": "sinfo -s",
    "sinfo_akya": "sinfo -p akya-cuda",
    "scontrol_akya": "scontrol show partition akya-cuda",
    "module_avail": "module avail apps/truba-ai 2>&1",
    "module_show": "module show {M} 2>&1",
}


def izinli_komut(anahtar: str, kullanici: str) -> str:
    return doldur(IZINLI[anahtar], shlex.quote(kullanici_dogrula(kullanici)))


KATEGORILER = ["baglanti", "dosya", "slurm", "modul", "python", "kota", "aktarma"]

# Metinler: rehber.komut.<ad>.baslik / .ne / .beklenen
KOMUTLAR: List[Komut] = [
    Komut("baglanti", "truba_ya_baglan", 'ssh {u}@{UI}'),
    Komut("baglanti", "baglantiyi_kapat", 'exit'),
    Komut("baglanti", "ben_kimim", 'whoami', calistir="whoami"),
    Komut("baglanti", "hangi_bilgisayardayim", 'hostname', calistir="hostname"),
    Komut("baglanti", "sunucunun_saati", 'date', calistir="date"),
    Komut("dosya", "neredeyim", 'pwd'),
    Komut("dosya", "calisma_alanima_git", 'cd {S}/{u}'),
    Komut("dosya", "scratch_klasorumu_listele", 'ls -lh {S}/{u}', calistir="ls_scratch"),
    Komut("dosya", "bir_proje_klasorunu", 'ls -lh {S}/{u}/proje-klasoru'),
    Komut("dosya", "ev_klasorumu_listele", 'ls -lh {H}/{u}', calistir="ls_home"),
    Komut("dosya", "yeni_klasor_ac", 'mkdir -p {S}/{u}/yeni-proje'),
    Komut("dosya", "dosyanin_icine_bak", 'less dosya.py'),
    Komut("dosya", "son_satirlari_gor", 'tail -n 50 cikti.out'),
    Komut("dosya", "ciktiyi_canli_izle", 'tail -f cikti.out'),
    Komut("dosya", "dosya_kopyala", 'cp kaynak.py kopya.py', DIKKAT),
    Komut("dosya", "tasi_veya_adini", 'mv -i eski.py yeni.py', DIKKAT),
    Komut("dosya", "tek_dosya_sil", 'rm -i dosya.out', TEHLIKE),
    Komut("dosya", "klasoru_icindekilerle_sil", 'rm -rI eski-klasor', TEHLIKE),
    Komut("slurm", "isi_kuyruga_gonder", 'sbatch egitim.slurm', DIKKAT),
    Komut("slurm", "islerim_ne_durumda", 'squeue -u {u}', calistir="squeue"),
    Komut("slurm", "isim_ne_zaman", 'squeue -u {u} --start', calistir="squeue_start"),
    Komut("slurm", "biten_islerim", 'sacct -X -S now-7days -u {u} -o JobID,JobName,Partition,State,Elapsed,ExitCode', calistir="sacct"),
    Komut("slurm", "bir_isin_ayrintisi", 'scontrol show job 1234567'),
    Komut("slurm", "isi_iptal_et", 'scancel 1234567', DIKKAT),
    Komut("slurm", "kuyruklarin_genel_durumu", 'sinfo -s', calistir="sinfo"),
    Komut("slurm", "akya_cuda_ne", 'sinfo -p akya-cuda', calistir="sinfo_akya"),
    Komut("slurm", "akya_cuda_kurallari", 'scontrol show partition akya-cuda', calistir="scontrol_akya"),
    Komut("slurm", "kisa_etkilesimli_oturum", 'srun -p debug -N 1 -n 1 -c 110 -A {u} -J test --time=0:30:00 --pty /usr/bin/bash -i', DIKKAT),
    Komut("modul", "yapay_zeka_modullerini", 'module avail apps/truba-ai', calistir="module_avail"),
    Komut("modul", "modulu_yukle", 'module load {M}'),
    Komut("modul", "yuklu_moduller", 'module list'),
    Komut("modul", "hepsini_temizle", 'module purge'),
    Komut("modul", "modulde_ne_var", 'module show {M}', calistir="module_show"),
    Komut("python", "kodu_calistir_yalnizca", 'python -u egitim.py', TEHLIKE),
    Komut("python", "paket_var_mi", 'python -c "import torch; print(torch.__version__)"', DIKKAT),
    Komut("python", "zip_dosyasini_python", 'python -c "import zipfile; zipfile.ZipFile(\'veri.zip\').extractall()"', DIKKAT),
    Komut("python", "paket_kurma_uyarisi", 'pip install paket-adi', TEHLIKE),
    Komut("kota", "kotam_ne_kadar", 'ssh {u}@{UI}'),
    Komut("kota", "klasorum_ne_kadar", 'du -sh {S}/{u}/proje-klasoru', DIKKAT),
    Komut("kota", "kac_dosyam_var", 'find {S}/{u}/proje-klasoru -type f | wc -l', DIKKAT),
    Komut("kota", "30_gundur_acilmayan", 'find {S}/{u} -type f -atime +30 -ls', DIKKAT),
    Komut("aktarma", "bilgisayardan_truba_ya", 'scp egitim.py {u}@{UI}:{S}/{u}/proje-klasoru/', DIKKAT),
    Komut("aktarma", "truba_dan_bilgisayara", 'scp {u}@{UI}:{S}/{u}/proje-klasoru/sonuc.png .', DIKKAT),
    Komut("aktarma", "klasoru_tek_dosya", 'tar -czf sonuclar.tar.gz sonuclar/', DIKKAT),
]

# Metinler: sozluk.<ad>.ad / .anlam
SOZLUK = ["batch_yigin", "betik", "cekirdek_cpu", "dugum_node", "epoch_tur", "giris_sunucusu", "gpu", "home", "is_job", "kota", "kuyruk_partition", "modul", "palamut_cuda", "scratch", "sftp", "slurm", "ssh", "vpn"]

# Metinler: hata.<ad>.ad / .cozum
HATALAR = ["connection_timed_out", "indirme_0_da", "vpn_baglanmiyor_certificate", "permission_denied_please", "remote_host_identification", "cuda_out_of", "due_to_time", "no_module_named", "filenotfounderror_no_such", "urlerror_name_or", "is_uzun_suredir", "cikti_dosyasi_bos", "disk_quota_exceeded", "dosyalarim_kaybolmus", "python_command_not"]


def komut_metni(k: Komut, alan: str) -> str:
    return T(f"rehber.komut.{k.ad}.{alan}")


def ara(metin: str, kategori: Optional[str] = None) -> List[Komut]:
    kelimeler = sadelestir(metin or "").split()
    sonuc = []
    for k in KOMUTLAR:
        if kategori and k.kategori != kategori:
            continue
        govde = sadelestir(doldur(" ".join([T(f"rehber.kategori.{k.kategori}"), k.komut] + [
            komut_metni(k, x) for x in ("baslik", "ne", "beklenen")]), "kullanici"))
        if all(w in govde for w in kelimeler):
            sonuc.append(k)
    return sonuc


def sozluk():
    return [(T(f"sozluk.{i}.ad"), T(f"sozluk.{i}.anlam")) for i in SOZLUK]


def hatalar():
    return [(T(f"hata.{i}.ad"), T(f"hata.{i}.cozum")) for i in HATALAR]


def ara_metin(metin: str, ciftler):
    kelimeler = sadelestir(metin or "").split()
    return [(a, b) for a, b in ciftler if all(w in sadelestir(a + " " + b) for w in kelimeler)]
