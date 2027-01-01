"""TRUBA ARF profili.

Kaynak: docs.truba.gov.tr (ARF kuyruk ve depolama sayfaları) ve gerçek bir ARF oturumunda görülen modüller.
Metin alanları dil dosyalarındaki anahtarlardır (diller/tr.json, en.json).
Doğrulanmamış bilgiler `dogrulanmadi` alanında ya da açıklamada belirtilir ve arayüzde de öyle gösterilir.
"""
from .tanim import Kuyruk, Profil

UC_GUN = 3 * 24 * 3600

KUYRUKLAR = {
    "akya-cuda": Kuyruk(
        "akya-cuda", "truba_arf.kuyruk.akya-cuda",
        1, 4, 10, 40, 10, 10, UC_GUN),
    "barbun-cuda": Kuyruk(
        "barbun-cuda", "truba_arf.kuyruk.barbun-cuda",
        1, 2, 20, 40, 20, 20, UC_GUN),
    "debug": Kuyruk(
        "debug", "truba_arf.kuyruk.debug",
        0, 4, 1, 40, 10, 10, 4 * 3600,
        "truba_arf.debug_uyari"),
    "orfoz": Kuyruk(
        "orfoz", "truba_arf.kuyruk.orfoz",
        0, 0, 56, 112, 0, 112, UC_GUN),
}

GPU_MODUL = "apps/truba-ai/gpu-2024.0"
CPU_MODUL = "apps/truba-ai/cpu-2024.0"
MODULLER = {
    GPU_MODUL: "truba_arf.modul.gpu_2024_0",
    CPU_MODUL: "truba_arf.modul.cpu_2024_0",
    "comp/python/miniconda3": "truba_arf.modul.miniconda3",
    "comp/python/3.12.0": "truba_arf.modul.3_12_0",
}
CUDA_MODULLERI = ["lib/cuda/11.8", "lib/cuda/12.4", "lib/cuda/12.6", "lib/cuda/13.0"]

PROFIL = Profil(
    ad="TRUBA",
    giris="parola",
    sunucular={f"arf-ui{i}": f"172.16.6.1{i}" for i in range(1, 6)},
    port=22,
    sunucu_araligi="truba_arf.sunucu_araligi",
    scratch_kok="/arf/scratch",
    home_kok="/arf/home",
    scratch_gun=30,
    kota="truba_arf.kota",
    kuyruklar=KUYRUKLAR,
    gpu_aciklama={
        "akya-cuda": "truba_arf.gpu.akya-cuda",
        "barbun-cuda": "truba_arf.gpu.barbun-cuda",
    },
    moduller=MODULLER,
    gpu_modul=GPU_MODUL,
    cpu_modul=CPU_MODUL,
    cuda_modulleri=CUDA_MODULLERI,
    destek="grid-teknik@ulakbim.gov.tr",
    belge="https://docs.truba.gov.tr",
    resmi_degil="truba_arf.resmi_degil",
)
