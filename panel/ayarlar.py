"""Bu bilgisayarda hatırlanan küçük ayarlar (veri/ayarlar.json). Parola ASLA buraya yazılmaz."""
import json
import os

from .ssh_istemci import veri_klasoru

IZINLI_AYARLAR = ("kullanici", "sunucu", "son_klasor", "dil")


def oku() -> dict:
    try:
        ham = json.loads((veri_klasoru() / "ayarlar.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in ham.items() if k in IZINLI_AYARLAR and isinstance(v, str)} if isinstance(ham, dict) else {}


def yaz(**yeni: str) -> None:
    if set(yeni) - set(IZINLI_AYARLAR):
        raise ValueError("izin verilmeyen ayar")
    f = veri_klasoru() / "ayarlar.json"
    gecici = f.with_suffix(".tmp")
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        gecici.write_text(json.dumps({**oku(), **yeni}, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(gecici, f)
    except OSError:
        pass             # yazılamazsa yalnızca hatırlanmaz
