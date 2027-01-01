"""Uzun süren işleri (aktarım, gönderme, test) ekranı dondurmadan arka planda yürütür."""
import logging
import threading
import time
from typing import Any, Callable, Optional

from .dil import T
from .dogrulama import GecersizGirdi
from .ssh_istemci import AktarimIptal, SshHatasi


class Gorev:
    """Streamlit'e dokunmaz; arayüz bu nesneyi saniyede bir okur."""

    def __init__(self, baslik: str, calis: Callable[["Gorev"], Any], bitince: Optional[Callable[["Gorev"], None]] = None):
        self.baslik, self.asama = baslik, ""
        self.tamam = self.toplam = 0
        self.iptal = threading.Event()
        self.iptal_edilebilir = True
        self.sonuc: Any = None
        self.hata: Optional[Exception] = None
        self.bitince = bitince
        self.basladi = time.monotonic()
        self._bitti = threading.Event()
        self._calis = calis
        threading.Thread(target=self._yurut, daemon=True, name="panel-gorev").start()

    def _yurut(self):
        try:
            self.sonuc = self._calis(self)
        except (SshHatasi, GecersizGirdi) as e:
            self.hata = e
        except Exception as e:
            logging.getLogger("panel").error("Görev hatası: %s", type(e).__name__, exc_info=True)
            self.hata = SshHatasi(T("gorev.beklenmeyen_bir_sorun_oldu", p1=type(e).__name__))
        finally:
            self._bitti.set()

    def ilerle(self, tamam: int, toplam: int) -> None:
        self.tamam, self.toplam = tamam, toplam
        if not self.asama:
            self.asama = T("gorev.veri_aktariliyor")

    def geri_donulmez(self, asama: str) -> None:
        """Bundan sonra iptal edilemez (ör. iş kuyruğa veriliyor)."""
        self.iptal_edilebilir = False
        self.asama = asama
        if self.iptal.is_set():
            raise AktarimIptal(T("gorev.siz_durdurdunuz_is_kuyruga"))

    @property
    def bitti(self) -> bool:
        return self._bitti.is_set()

    def bekle(self, saniye: float) -> bool:
        return self._bitti.wait(saniye)
