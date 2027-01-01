"""Arayüz dili. Kullanıcıya görünen bütün metinler diller/tr.json ve diller/en.json içindedir.

Panel tek kişilik, yerel bir uygulama olduğu için dil süreç genelinde tektir; böylece arka plan
görevleri de aynı dilde mesaj üretir.
"""
import json
from functools import lru_cache
from pathlib import Path

DILLER = {"tr": "Türkçe", "en": "English"}
VARSAYILAN = "tr"
_etkin = VARSAYILAN


@lru_cache(maxsize=None)
def metinler(dil: str) -> dict:
    return json.loads((Path(__file__).parent / "diller" / f"{dil}.json").read_text(encoding="utf-8"))


def sec(dil: str) -> None:
    global _etkin
    _etkin = dil if dil in DILLER else VARSAYILAN


def etkin() -> str:
    return _etkin


def T(anahtar: str, **deger) -> str:
    """Anahtarın etkin dildeki metni. Eksik anahtar ⟦anahtar⟧ olarak görünür (test bunu yakalar)."""
    metin = metinler(_etkin).get(anahtar)
    if metin is None:
        return f"⟦{anahtar}⟧"
    return metin.format(**deger) if deger else metin
