"""Kayıtlı bağlantılar (veri/baglantilar.json): ad, sunucu, port, kullanıcı adı. Parola ASLA buraya yazılmaz."""
import json
import os
from typing import List, NamedTuple

from . import dogrulama as d
from .ssh_istemci import veri_klasoru

EN_COK_AD = 40


class Kayit(NamedTuple):
    ad: str
    sunucu: str
    port: int
    kullanici: str

    @property
    def kimlik(self):
        return self.sunucu, self.port, self.kullanici


def oku() -> List[Kayit]:
    try:
        ham = json.loads((veri_klasoru() / "baglantilar.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    sonuc = []
    for x in ham if isinstance(ham, list) else []:
        try:
            k = Kayit(str(x["ad"])[:EN_COK_AD], str(x["sunucu"]), int(x["port"]), d.kullanici_dogrula(str(x["kullanici"])))
        except (KeyError, TypeError, ValueError, d.GecersizGirdi):
            continue
        if k.kimlik not in [s.kimlik for s in sonuc]:
            sonuc.append(k)
    return sonuc


def _yaz(liste: List[Kayit]) -> bool:
    f = veri_klasoru() / "baglantilar.json"
    gecici = f.with_suffix(".tmp")
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        gecici.write_text(json.dumps([k._asdict() for k in liste], ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(gecici, f)
        return True
    except OSError:
        return False


def ekle(yeni: Kayit) -> bool:
    """Aynı sunucu ve kullanıcı varsa onu günceller; ad boşsa eski adı korur."""
    liste = oku()
    eski = next((k for k in liste if k.kimlik == yeni.kimlik), None)
    ad = " ".join(yeni.ad.split())[:EN_COK_AD] or (eski.ad if eski else f"{yeni.kullanici} @ {yeni.sunucu}"[:EN_COK_AD])
    yeni = yeni._replace(ad=ad)
    return _yaz([yeni if k.kimlik == yeni.kimlik else k for k in liste] if eski else liste + [yeni])


def sil(k: Kayit) -> bool:
    return _yaz([x for x in oku() if x.kimlik != k.kimlik])
