"""Genel sabitler ve etkin küme profilinin kısa adları. Kümeye özgü bilgiler `profiller/` altındadır."""
from .profiller import ETKIN as PROFIL
from .profiller.tanim import Kuyruk  # noqa: F401

KUME = PROFIL.ad
SUNUCULAR, PORT = PROFIL.sunucular, PROFIL.port
KUYRUKLAR, GPU_ACIKLAMA = PROFIL.kuyruklar, PROFIL.gpu_aciklama
MODULLER, GPU_MODUL, CPU_MODUL = PROFIL.moduller, PROFIL.gpu_modul, PROFIL.cpu_modul
CUDA_MODULLERI = PROFIL.cuda_modulleri
DESTEK_EPOSTA, BELGE_ADRESI, SCRATCH_GUN = PROFIL.destek, PROFIL.belge, PROFIL.scratch_gun

ORNEK_KULLANICI = "kullanici"          # örneklerde, bağlantı yokken
UC_GUN = 3 * 86400
MB = 1024 * 1024
BUYUK_DOSYA = 200 * MB
KLASOR_SINIRI = 500                    # bir klasörde en çok bu kadar öğe okunur

# Görünen adları: sure.<ad>
SURELER = {
    "10dk": 600,
    "30dk": 1800,
    "1sa": 3600,
    "2sa": 7200,
    "4sa": 14400,
    "8sa": 28800,
    "12sa": 43200,
    "1gun": 86400,
    "2gun": 172800,
    "3gun": 259200,
}


def scratch(kullanici: str) -> str:
    return f"{PROFIL.scratch_kok}/{kullanici}"


def kokler(kullanici: str) -> dict:
    """Panelin dolaşmasına izin verilen iki klasör. Üstlerine asla çıkılmaz."""
    return {"scratch": scratch(kullanici), "home": f"{PROFIL.home_kok}/{kullanici}"}


# ---- VPN ipuçları ----------------------------------------------------------

MSSFIX_SATIRI = "mssfix 1200"
