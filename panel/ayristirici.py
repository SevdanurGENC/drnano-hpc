"""Slurm çıktılarını ve hatalarını okuyan, sade Türkçeye çeviren saf fonksiyonlar."""
import re
from dataclasses import dataclass
from typing import List, Optional, Tuple

from .dil import T

# durum -> (simge, renk). Ad ve açıklama: durum.<DURUM>.ad / .aciklama
DURUMLAR = {
    "PENDING": ("🟡", "orange"),
    "CONFIGURING": ("🟡", "orange"),
    "RUNNING": ("🔵", "blue"),
    "COMPLETING": ("🔵", "blue"),
    "SUSPENDED": ("🟡", "orange"),
    "REQUEUED": ("🟡", "orange"),
    "COMPLETED": ("🟢", "green"),
    "FAILED": ("🔴", "red"),
    "CANCELLED": ("⚪", "gray"),
    "TIMEOUT": ("🔴", "red"),
    "OUT_OF_MEMORY": ("🔴", "red"),
    "NODE_FAIL": ("🔴", "red"),
    "PREEMPTED": ("⚪", "gray"),
    "BOOT_FAIL": ("🔴", "red"),
    "DEADLINE": ("🔴", "red"),
}

# Slurm nedeni bu sözcükle başlıyorsa açıklaması: neden.<sözcük>
NEDENLER = ["Priority", "Resources", "Dependency", "BeginTime", "ReqNodeNotAvail", "PartitionTimeLimit", "PartitionNodeLimit", "PartitionDown", "PartitionInactive", "JobHeldUser", "JobHeldAdmin", "InvalidAccount", "QOS", "Assoc", "Reservation"]


def durum_bilgisi(durum: str) -> Tuple[str, str, str, str]:
    d = (durum or "").strip().split(" ")[0].rstrip("+").upper()
    for ad, (simge, renk) in DURUMLAR.items():
        if d == ad or (len(d) >= 6 and ad.startswith(d)):
            return simge, T(f"durum.{ad}.ad"), renk, T(f"durum.{ad}.aciklama")
    return ("⚪", durum or T("ayristirici.bilinmiyor"), "gray", T("ayristirici.panel_bu_durumu_tanimiyor"))


def neden_acikla(neden: str) -> str:
    n = (neden or "").strip("() ")
    if n in ("", "None"):
        return ""
    for anahtar in NEDENLER:
        if n.startswith(anahtar):
            return T(f"neden.{anahtar}")
    return T("ayristirici.bekleme_nedeni", n=n)


@dataclass
class Is:
    no: str
    ad: str
    kuyruk: str
    durum: str
    gecen: str
    sinir: str
    baslangic: str = ""
    bitis: str = ""
    neden: str = ""
    bilgisayar: str = ""
    cikis: str = ""
    klasor: str = ""
    gonderim: str = ""

    def suruyor(self) -> bool:
        return self.durum.split(" ")[0] in _DEVAM


_NO = re.compile(r"\d+(_(\d+|\[[^\]]*\]))?")


def _temiz(x: str) -> str:
    x = x.strip()
    return "" if x in ("N/A", "Unknown", "None", "(null)", "None assigned") else x.replace("T", " ") \
        if re.match(r"\d{4}-\d\d-\d\dT", x) else x


def squeue_oku(metin: str) -> List[Is]:
    isler = []
    for satir in metin.splitlines():
        p = satir.strip().split("|", 10)
        if len(p) != 11 or not _NO.fullmatch(p[0]):
            continue
        no, kuyruk, durum, gecen, sinir, bas, gonderim, neden, dugum, klasor, ad = p
        isler.append(Is(no, ad, kuyruk, durum, gecen, sinir, _temiz(bas), "", _temiz(neden), _temiz(dugum),
                        klasor=klasor, gonderim=_temiz(gonderim)))
    return isler


_DEVAM = ("PENDING", "RUNNING", "CONFIGURING", "COMPLETING", "SUSPENDED", "REQUEUED")


def sacct_oku(metin: str, hepsi: bool = False) -> List[Is]:
    """Biten işler; en yeni başta. `hepsi` ise sürenler de döner."""
    isler = []
    for satir in metin.splitlines():
        p = satir.strip().split("|", 10)
        if len(p) != 11 or not _NO.fullmatch(p[0]):
            continue
        no, kuyruk, durum, gecen, sinir, bas, bit, cikis, gonderim, klasor, ad = p
        if not hepsi and durum.split(" ")[0] in _DEVAM:
            continue
        isler.append(Is(no, ad, kuyruk, durum, gecen, sinir, _temiz(bas), _temiz(bit), "", "", cikis, klasor,
                        _temiz(gonderim)))
    return sorted(isler, key=lambda i: int(re.match(r"\d+", i.no).group()), reverse=True)


def is_no_bul(metin: str) -> Optional[str]:
    m = re.search(r"Submitted batch job (\d+)", metin)
    return m.group(1) if m else None


def stdout_yolu(metin: str) -> Optional[str]:
    """`scontrol show job -o` çıktısından StdOut yolunu alır."""
    m = re.search(r"(?:^|\s)StdOut=(.+?)(?=\s+[A-Za-z]+=|\s*$)", metin)
    return m.group(1).strip() if m and m.group(1).startswith("/") else None


def scontrol_oku(metin: str) -> Optional[Is]:
    """`scontrol show job -o`: kuyruktaki ya da birkaç dakika önce bitmiş tek iş."""
    def al(ad):
        m = re.search(rf"(?:^|\s){ad}=(\S*)", metin)
        return m.group(1) if m else ""
    if not al("JobId"):
        return None
    return Is(al("JobId"), al("JobName"), al("Partition"), al("JobState"), al("RunTime"), al("TimeLimit"),
              _temiz(al("StartTime")), _temiz(al("EndTime")), _temiz(al("Reason")), "", al("ExitCode"),
              al("WorkDir"), _temiz(al("SubmitTime")))


def son_satirlar(metin: str, adet: int = 60) -> str:
    """İlerleme çubuklarının (\\r) yalnızca son halini bırakıp son satırları verir."""
    satirlar = []
    for s in metin.replace("\r\n", "\n").split("\n"):
        parcalar = [p for p in s.split("\r") if p.strip()]
        satirlar.append(re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", parcalar[-1] if parcalar else ""))
    while satirlar and not satirlar[-1].strip():
        satirlar.pop()
    return "\n".join(satirlar[-adet:])


_SBATCH = [
    ('invalid account|account/partition|InvalidAccount', "sbatch.truba_bu_hesap_adini"),
    ('invalid partition|partition.*not (available|found)', "sbatch.bu_kuyruk_su_an"),
    ('time limit', "sbatch.istenen_sure_bu_kuyruk"),
    ('QOS|MaxSubmit|job submit limit', "sbatch.ayni_anda_gonderebileceginiz_is"),
    ('gres|gpu', "sbatch.gpu_istegi_kabul_edilmedi"),
    ('node configuration|cpu count|cores?|cpus?', "sbatch.cekirdek_sayisi_bu_kuyruk"),
    ('Unable to contact|connection refused|timed out', "sbatch.kuyruk_sistemi_su_an"),
    ('command not found', "sbatch.sunucuda_slurm_komutu_bulunamadi"),
    ('No space|quota', "sbatch.disk_kotaniz_dolmus_olabilir"),
]


def sbatch_hatasi(metin: str) -> str:
    for desen, aciklama in _SBATCH:
        if re.search(desen, metin or "", re.I):
            return T(aciklama)
    return T("ayristirici.truba_isi_kabul_etmedi")


_CIKTI = [
    ('CUDA out of memory|OutOfMemoryError', "cikti.gpu_bellegi_yetmedi_koddaki"),
    ('No module named [\'\\"]?([\\w.]+)', "cikti.kodun_istedigi_bir_paket"),
    ('(?:FileNotFoundError|No such file or directory)[^\\n]*', "cikti.kod_bir_dosyayi_ya"),
    ('DUE TO TIME LIMIT', "cikti.isin_suresi_doldu_daha"),
    ('oom[-_ ]kill|Out Of Memory', "cikti.ana_bellek_yetmedi_cekirdek"),
    ('URLError|Name or service not known|Temporary failure in name resolution|Network is unreachable', "cikti.kod_internete_baglanamadi_gereken"),
    ('(?:SyntaxError|IndentationError)[^\\n]*', "cikti.kodda_yazim_ya_da"),
    ('Disk quota exceeded|No space left', "cikti.disk_kotaniz_dolmus_gereksiz"),
    ('Unable to locate a modulefile', "cikti.secilen_modul_bulunamadi_yeni"),
    ('Torch not compiled with CUDA|No CUDA GPUs are available', "cikti.kod_ekran_kartini_goremedi"),
    ('KeyError|ValueError|TypeError|RuntimeError|IndexError', "cikti.kod_calisirken_hata_verdi"),
]


def cikti_ipucu(metin: str) -> str:
    for desen, aciklama in _CIKTI:
        m = re.search(desen, metin or "")
        if m:
            return T(aciklama, ad=m.group(1) if m.groups() else "")
    return ""


def boyut_yaz(b: Optional[int]) -> str:
    if b is None:
        return ""
    x = float(b)
    for birim in ("B", "KB", "MB", "GB", "TB"):
        if x < 1024 or birim == "TB":
            return f"{x:.0f} {birim}" if birim == "B" or x >= 100 else f"{x:.1f} {birim}".replace(".", T("bicim.ondalik"))
        x /= 1024
