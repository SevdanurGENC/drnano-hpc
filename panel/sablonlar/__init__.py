"""Hazır başlangıç kodları. Başlık ve açıklama: sablon.<ad>.ad / .aciklama"""
from pathlib import Path

from ..dil import etkin

_K = Path(__file__).parent
# ad: (dosya, önerilen iş adı, süre)
SABLONLAR = {
    "gpu": ("gpu_testi.py", "gpu-testi", "10dk"),
    "pytorch": ("pytorch_testi.py", "pytorch-testi", "10dk"),
    "resim": ("resim_siniflandirma.py", "resim-egitimi", "1sa"),
}


def sablon_kodu(ad: str) -> str:
    """Açıklamaları etkin dilde olan şablon kodu (kodun kendisi iki dilde aynıdır)."""
    return (_K / etkin() / SABLONLAR[ad][0]).read_text(encoding="utf-8")
