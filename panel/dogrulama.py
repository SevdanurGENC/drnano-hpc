"""Girdi denetimleri. Arayüzden bağımsız, saf fonksiyonlar."""
import ast
import posixpath
import re
import sys
import unicodedata
from typing import List, Tuple

from .dil import T
from .sabitler import CPU_MODUL, CUDA_MODULLERI, GPU_MODUL, KUYRUKLAR, MODULLER, kokler


class GecersizGirdi(ValueError):
    """Kullanıcıya olduğu gibi gösterilebilecek Türkçe mesaj taşır."""


_KULLANICI = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,31}")
_IS_ADI = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,39}")
_IS_NO = re.compile(r"[0-9]{1,12}(_[0-9]{1,7})?")
_KLASOR = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
_SUNUCU = re.compile(r"[A-Za-z0-9]([A-Za-z0-9.-]{0,251}[A-Za-z0-9])?")
_TR = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


def sadelestir(metin: str) -> str:
    """Aramada büyük/küçük ve Türkçe harf farkını yok sayar."""
    return metin.translate(_TR).lower()


def _tam(desen, metin) -> bool:
    return isinstance(metin, str) and desen.fullmatch(metin) is not None


def kullanici_dogrula(ad: str) -> str:
    ad = (ad or "").strip()
    if not _tam(_KULLANICI, ad) or ".." in ad:
        raise GecersizGirdi(T("dogrulama.kullanici_adi_yalnizca_ingilizce"))
    return ad


def sunucu_dogrula(adres: str) -> str:
    adres = (adres or "").strip()
    if not _tam(_SUNUCU, adres):
        raise GecersizGirdi(T("dogrulama.sunucu_adresi_gecerli_gorunmuyor"))
    return adres


def is_adi_dogrula(ad: str) -> str:
    ad = (ad or "").strip()
    if not ad:
        raise GecersizGirdi(T("dogrulama.isinize_kisa_bir_ad"))
    if not _tam(_IS_ADI, ad):
        raise GecersizGirdi(T("dogrulama.is_adinda_yalnizca_ingilizce"))
    return ad


def is_no_dogrula(no: str) -> str:
    no = str(no).strip()
    if not _tam(_IS_NO, no):
        raise GecersizGirdi(T("dogrulama.is_numarasi_gecerli_degil"))
    return no


def klasor_adi_dogrula(ad: str) -> str:
    ad = (ad or "").strip()
    if not ad:
        raise GecersizGirdi(T("dogrulama.klasor_adi_bos_olamaz"))
    if not _tam(_KLASOR, ad) or ".." in ad:
        raise GecersizGirdi(T("dogrulama.klasor_adinda_yalnizca_ingilizce"))
    return ad


def uzak_ad_dogrula(ad: str) -> str:
    """Sunucudaki tek bir dosya/klasör adı: eğik çizgi ve gizli karakter yasak."""
    if not isinstance(ad, str) or ad in ("", ".", "..") or "/" in ad or "\\" in ad:
        raise GecersizGirdi(T("dogrulama.dosya_adi_gecerli_degil"))
    if any(unicodedata.category(c).startswith("C") for c in ad) or len(ad.encode("utf-8", "replace")) > 200:
        raise GecersizGirdi(T("dogrulama.dosya_adi_cok_uzun"))
    return ad


# ---- yollar -------------------------------------------------------------

def icinde_mi(yol: str, kok: str) -> bool:
    yol, kok = posixpath.normpath(yol), posixpath.normpath(kok)
    return yol == kok or yol.startswith(kok.rstrip("/") + "/")


def yol_dogrula(yol: str, kullanici: str) -> str:
    """Yolu sadeleştirir; kişinin kendi iki klasörünün dışındaysa reddeder.

    Bu yalnızca metin denetimidir. Kısayollar (symlink) ayrıca sunucuda çözülür.
    """
    if not isinstance(yol, str) or not yol.startswith("/") or "\x00" in yol or "\n" in yol:
        raise GecersizGirdi(T("dogrulama.dosya_yolu_gecerli_degil"))
    temiz = posixpath.normpath("/" + yol.lstrip("/"))
    if not any(icinde_mi(temiz, k) for k in kokler(kullanici).values()):
        raise GecersizGirdi(T("dogrulama.panel_yalnizca_size_ait", p1=', '.join(kokler(kullanici).values())))
    return temiz


# ---- dosya adları -------------------------------------------------------

_MODUL_ADLARI = {"torch", "torchvision", "numpy", "matplotlib", "sklearn", "pandas", "scipy",
                 "pil", "cv2", "tqdm", "tensorflow", "keras"} | {
                     m.lower() for m in getattr(sys, "stdlib_module_names", (
                         "random", "json", "time", "math", "os", "sys", "re", "copy", "types", "test",
                         "code", "string", "queue", "select", "signal", "platform", "statistics",
                         "logging", "io", "csv", "token", "calendar", "email", "socket", "pathlib"))}


def kod_dosya_adi(ad: str) -> str:
    """Python dosyası için sunucuda sorun çıkarmayacak bir ad üretir."""
    govde = re.sub(r"\.py$", "", (ad or "").strip(), flags=re.I).translate(_TR)
    govde = re.sub(r"[^A-Za-z0-9_-]+", "_", govde).strip("_-")[:60] or "kodum"
    if govde.lower() in _MODUL_ADLARI:
        govde += "_kod"     # torch.py adlı dosya, gerçek torch paketini gölgeler
    return govde + ".py"


_WIN_AYRILMIS = {"CON", "PRN", "AUX", "NUL"} | {f"{a}{i}" for a in ("COM", "LPT") for i in range(1, 10)}


def windows_adi(ad: str) -> str:
    """Sunucudaki adı Windows'ta kaydedilebilir hale getirir."""
    temiz = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", ad).rstrip(" .") or "dosya"
    if temiz.split(".")[0].upper() in _WIN_AYRILMIS:
        temiz = "_" + temiz
    return temiz[:150]


# ---- süre ve kaynaklar --------------------------------------------------

def sure_yaz(saniye: int) -> str:
    gun, kalan = divmod(int(saniye), 86400)
    s = f"{kalan // 3600:02d}:{kalan % 3600 // 60:02d}:{kalan % 60:02d}"
    return f"{gun}-{s}" if gun else s


def sure_oku(metin: str) -> int:
    m = re.fullmatch(r"(?:(\d{1,2})-)?(\d{1,3}):([0-5]\d):([0-5]\d)", (metin or "").strip())
    if not m:
        raise GecersizGirdi(T("dogrulama.sureyi_saat_dakika_saniye"))
    gun, sa, dk, sn = (int(x or 0) for x in m.groups())
    return gun * 86400 + sa * 3600 + dk * 60 + sn


def kaynak_denetle(kuyruk: str, cekirdek: int, gpu: int, saniye: int, modul: str) -> Tuple[List[str], List[str]]:
    """(hatalar, uyarılar) döndürür. Hata varsa iş gönderilmez."""
    hata, uyari = [], []
    k = KUYRUKLAR.get(kuyruk)
    if k is None:
        return [T("dogrulama.bu_kuyruk_panelde_desteklenmiyor")], []
    if gpu < k.gpu_min:
        hata.append(T("dogrulama.kuyrugunda_en_az_gpu", kuyruk=kuyruk, p2=k.gpu_min))
    if gpu > k.gpu_max:
        hata.append(T("dogrulama.kuyrugunda_gpu_yok_gpu", kuyruk=kuyruk) if k.gpu_max == 0
                    else T("dogrulama.kuyrugunda_en_cok_gpu", kuyruk=kuyruk, p2=k.gpu_max))
    if cekirdek < k.cekirdek_min:
        hata.append(T("dogrulama.kuyrugunda_en_az_cekirdek", kuyruk=kuyruk, p2=k.cekirdek_min))
    if cekirdek > k.cekirdek_max:
        hata.append(T("dogrulama.kuyrugu_icin_en_cok", kuyruk=kuyruk, p2=k.cekirdek_max))
    if saniye < 60:
        hata.append(T("dogrulama.sure_en_az_1"))
    if saniye > k.sure_max:
        sinir = T("birim.gun", n=k.sure_max // 86400) if k.sure_max >= 86400 else T("birim.saat", n=k.sure_max // 3600)
        hata.append(T("dogrulama.sure_siniri", kuyruk=kuyruk, sinir=sinir))
    if modul not in MODULLER:
        hata.append(T("dogrulama.secilen_modul_listede_yok"))
    if gpu and modul == CPU_MODUL:
        uyari.append(T("dogrulama.gpu_istediniz_ama_cpu"))
    if not gpu and modul == GPU_MODUL:
        uyari.append(T("dogrulama.gpu_istemediniz_kodunuz_ekran"))
    if gpu and k.gpu_basina and cekirdek < gpu * k.gpu_basina:
        uyari.append(T("dogrulama.gpu_icin_cekirdek_secmek", gpu=gpu, p2=gpu * k.gpu_basina))
    if k.dogrulanmadi:
        uyari.append(T(k.dogrulanmadi))
    return hata, uyari


def ek_modul_dogrula(moduller) -> List[str]:
    for m in moduller:
        if m not in CUDA_MODULLERI:
            raise GecersizGirdi(T("dogrulama.ek_modul_listede_yok"))
    return list(moduller)


# ---- kod denetimi -------------------------------------------------------

def kod_oku(veri: bytes) -> str:
    try:
        metin = veri.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise GecersizGirdi(T("dogrulama.dosya_utf_8_degil"))
    if "\x00" in metin:
        raise GecersizGirdi(T("dogrulama.bu_dosya_duz_metin"))
    return satir_sonu_duzelt(metin)


def satir_sonu_duzelt(metin: str) -> str:
    return metin.replace("\r\n", "\n").replace("\r", "\n")


def kod_kontrol(kod: str, gpu: int = 0) -> List[str]:
    """Sık görülen sorunlar için uyarılar. Hiçbiri göndermeyi engellemez."""
    u = []
    defter = re.search(r"(?m)^\s*[!%][A-Za-z]", kod)
    if defter:
        u.append(T("dogrulama.veya_ile_baslayan_satirlar"))
    else:
        try:
            ast.parse(kod)
        except (SyntaxError, ValueError, RecursionError, MemoryError) as e:
            satir = getattr(e, "lineno", None)
            u.append(T("dogrulama.kodda_yazim_hatasi_olabilir") + (T("dogrulama.satir_civari", satir=satir) if satir else ".") +
                     T("dogrulama.girintileri_ve_parantezleri_kontrol"))
    if "google.colab" in kod or "/content/" in kod:
        u.append(T("dogrulama.kodda_google_colab_a"))
    if re.search(r"""["'][A-Za-z]:[\\/]""", kod):
        u.append(T("dogrulama.kodda_windows_yolu_var"))
    if re.search(r"(?m)^[^#\n]*\bplt\.show\(", kod):
        u.append(T("dogrulama.plt_show_ekranda_pencere"))
    if re.search(r"(?m)^[^#\n]*(?<![\w.])input\(", kod):
        u.append(T("dogrulama.input_klavyeden_yanit_bekler"))
    if re.search(r"pretrained\s*=\s*True|weights\s*=\s*(?!None)[\"'A-Z]|download\s*=\s*True|load_state_dict_from_url|urlretrieve|"
                 r"requests\.get|from_pretrained\(", kod):
        u.append(T("dogrulama.kod_internetten_dosya_indirmeye"))
    if gpu and re.search(r"\bimport torch|\bfrom torch", kod) and "cuda" not in kod:
        u.append(T("dogrulama.gpu_istediniz_ama_kodda"))
    return u
