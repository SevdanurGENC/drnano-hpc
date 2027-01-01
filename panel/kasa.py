"""Parolayı yalnızca kullanıcı isterse Windows Kimlik Bilgisi Yöneticisi'nde saklar.

Parola hiçbir zaman panelin dosyalarına yazılmaz. Windows dışında kasa kapalıdır ve seçenek gösterilmez.
"""
import ctypes
import sys
from typing import Optional

from .marka import AD

_GENEL, _BU_BILGISAYAR, _EN_COK = 1, 2, 2560


def var() -> bool:
    return sys.platform == "win32"


def hedef(sunucu: str, port: int, kullanici: str) -> str:
    """Adres anahtarın parçasıdır: kayıt dosyası değiştirilse de parola başka bir sunucuya gitmez."""
    return f"{AD}:{kullanici}@{sunucu}:{port}"


def _api():
    from ctypes import wintypes as w

    class Kimlik(ctypes.Structure):
        _fields_ = [("Flags", w.DWORD), ("Type", w.DWORD), ("TargetName", w.LPWSTR), ("Comment", w.LPWSTR),
                    ("LastWritten", w.FILETIME), ("BlobSize", w.DWORD), ("Blob", ctypes.POINTER(ctypes.c_ubyte)),
                    ("Persist", w.DWORD), ("AttributeCount", w.DWORD), ("Attributes", ctypes.c_void_p),
                    ("TargetAlias", w.LPWSTR), ("UserName", w.LPWSTR)]

    k = ctypes.WinDLL("advapi32", use_last_error=True)
    k.CredWriteW.argtypes, k.CredWriteW.restype = [ctypes.POINTER(Kimlik), w.DWORD], w.BOOL
    k.CredReadW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, ctypes.POINTER(ctypes.POINTER(Kimlik))]
    k.CredReadW.restype = w.BOOL
    k.CredDeleteW.argtypes, k.CredDeleteW.restype = [w.LPCWSTR, w.DWORD, w.DWORD], w.BOOL
    k.CredFree.argtypes, k.CredFree.restype = [ctypes.c_void_p], None
    return k, Kimlik


def yaz(sunucu: str, port: int, kullanici: str, parola: str) -> bool:
    if not var():
        return False
    ham = parola.encode("utf-16-le")
    if not ham or len(ham) > _EN_COK:
        return False
    try:
        k, Kimlik = _api()
        tampon = (ctypes.c_ubyte * len(ham)).from_buffer_copy(ham)
        c = Kimlik(Type=_GENEL, TargetName=hedef(sunucu, port, kullanici), BlobSize=len(ham),
                   Blob=ctypes.cast(tampon, ctypes.POINTER(ctypes.c_ubyte)), Persist=_BU_BILGISAYAR, UserName=kullanici)
        return bool(k.CredWriteW(ctypes.byref(c), 0))
    except (OSError, AttributeError):
        return False


def oku(sunucu: str, port: int, kullanici: str) -> Optional[str]:
    if not var():
        return None
    try:
        k, Kimlik = _api()
        p = ctypes.POINTER(Kimlik)()
        if not k.CredReadW(hedef(sunucu, port, kullanici), _GENEL, 0, ctypes.byref(p)):
            return None
        try:
            return ctypes.string_at(p.contents.Blob, p.contents.BlobSize).decode("utf-16-le") or None
        finally:
            k.CredFree(p)
    except (OSError, AttributeError, UnicodeDecodeError):
        return None


def sil(sunucu: str, port: int, kullanici: str) -> bool:
    """Kayıt silindiyse ya da zaten yoksa True."""
    if not var():
        return True
    try:
        k, _ = _api()
        return bool(k.CredDeleteW(hedef(sunucu, port, kullanici), _GENEL, 0)) or ctypes.get_last_error() == 1168
    except (OSError, AttributeError):
        return False
