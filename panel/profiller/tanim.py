"""Bir kümenin panelin bilmesi gereken bilgileri. Açıklama alanları dil dosyası anahtarıdır."""
from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass(frozen=True)
class Kuyruk:
    ad: str
    ozet: str
    gpu_min: int
    gpu_max: int
    cekirdek_min: int
    cekirdek_max: int
    gpu_basina: int          # önerilen çekirdek / GPU
    cekirdek_varsayilan: int
    sure_max: int            # saniye
    dogrulanmadi: Optional[str] = None


@dataclass(frozen=True)
class Profil:
    ad: str                          # arayüzde geçen kısa ad
    giris: str                       # ssh_istemci.GIRIS_YONTEMLERI anahtarı (şimdilik yalnızca "parola")
    sunucular: Dict[str, str]        # giriş sunucusu adı -> adres
    port: int
    sunucu_araligi: str              # kimlik onayı ekranında gösterilir
    scratch_kok: str                 # kişinin klasörü: <kök>/<kullanıcı>
    home_kok: str
    scratch_gun: int                 # scratch dosyaları en çok kaç gün kalır
    kota: str
    kuyruklar: Dict[str, Kuyruk]
    gpu_aciklama: Dict[str, str]
    moduller: Dict[str, str]
    gpu_modul: str
    cpu_modul: str
    cuda_modulleri: List[str]
    destek: str
    belge: str
    resmi_degil: str
