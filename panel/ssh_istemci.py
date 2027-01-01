"""SSH/SFTP katmanı. Arayüzden bağımsızdır.

Güvenlik ilkeleri
- Sunucunun kimliği (host key) doğrulanmadan parola GÖNDERİLMEZ.
- Parola hiçbir yere yazılmaz; bağlantı kurulunca bellekten bırakılır.
- Dosya işleri SFTP ile yapılır ve yol, sunucuda gerçek haline çözülüp denetlenir.
"""
import base64
import contextlib
import hashlib
import logging
import os
import posixpath
import secrets
import shlex
import socket
import stat
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List, Optional

import paramiko
from paramiko.hostkeys import HostKeyEntry, HostKeys

from .dil import T
from . import dogrulama as d
from .sabitler import KLASOR_SINIRI, MSSFIX_SATIRI, PORT, PROFIL, kokler

logging.getLogger("paramiko").setLevel(logging.CRITICAL)
CIKTI_SINIRI = 1024 * 1024
DURMA_SURESI = 30            # bu kadar saniye hiç veri gelmezse aktarım durdurulur
AKTARIM_BEKLE = 4            # saniye; kısa bir okuma bitsin diye
PARCA = 32 * 1024            # her seferinde tek istek; bir sonraki, yanıt gelince gönderilir
KUCUK_PARCA = 1024           # "küçük parçalar" ayarı


class SshHatasi(Exception):
    """Türkçe ve kullanıcıya gösterilebilir mesaj taşır."""


class BaglantiKoptu(SshHatasi):
    pass


class KimlikHatasi(SshHatasi):
    pass


class AnahtarDegisti(SshHatasi):
    pass


class ZamanAsimi(SshHatasi):
    pass


class AktarimTakildi(ZamanAsimi):
    """Veri akışı durdu. Nedeni bilinmiyor; mesaj bunu kesinmiş gibi söylemez."""


class AktarimIptal(SshHatasi):
    pass


class BilinmeyenSunucu(SshHatasi):
    def __init__(self, adres: str, tur: str, anahtar: str, parmak_izi: str):
        super().__init__(T("ssh_istemci.bu_sunucuya_bu_bilgisayardan"))
        self.adres, self.tur, self.anahtar, self.parmak_izi = adres, tur, anahtar, parmak_izi


def veri_klasoru() -> Path:
    return Path(os.environ.get("PANEL_VERI") or Path(__file__).resolve().parent.parent / "veri")


def parmak_izi(anahtar: paramiko.PKey) -> str:
    return "SHA256:" + base64.b64encode(hashlib.sha256(anahtar.asbytes()).digest()).decode().rstrip("=")


class AnahtarDeposu:
    """Kullanıcının known_hosts dosyası (salt okunur) + panelin kendi dosyası."""

    def __init__(self, uygulama: Optional[Path] = None, kullanici: Optional[Path] = None):
        self.uygulama = uygulama or veri_klasoru() / "known_hosts"
        self.kullanici = kullanici or Path(os.environ.get("PANEL_KNOWN_HOSTS") or
                                           Path.home() / ".ssh" / "known_hosts")

    @staticmethod
    def _ad(sunucu: str, port: int) -> str:
        return sunucu if port == 22 else f"[{sunucu}]:{port}"

    def _kayitlar(self, sunucu: str, port: int):
        """(anahtar, iptal_mi) çiftleri."""
        ad = self._ad(sunucu, port)
        for dosya in (self.kullanici, self.uygulama):
            try:
                satirlar = dosya.read_text(encoding="utf-8-sig", errors="replace").splitlines()
            except FileNotFoundError:
                continue
            except OSError:
                raise SshHatasi(T("ssh_istemci.kayitli_sunucu_listesi_okunamadi", dosya=dosya))
            for satir in satirlar:
                satir = satir.strip()
                iptal = satir.startswith("@revoked ")
                if iptal:
                    satir = satir.split(None, 1)[1]
                if not satir or satir[0] in "#@":
                    continue
                try:
                    kayit = HostKeyEntry.from_line(satir)
                except Exception:
                    continue
                if kayit is None or kayit.key is None:
                    continue
                for h in kayit.hostnames:
                    with contextlib.suppress(Exception):
                        if h == ad or (h.startswith("|1|") and HostKeys.hash_host(ad, h) == h):
                            yield kayit.key, iptal

    def turler(self, sunucu: str, port: int) -> List[str]:
        return [a.get_name() for a, iptal in self._kayitlar(sunucu, port) if not iptal]

    def durum(self, sunucu: str, port: int, anahtar: paramiko.PKey) -> str:
        """'biliniyor' | 'bilinmiyor' | 'degisti'"""
        kayitlar = list(self._kayitlar(sunucu, port))
        ayni = [iptal for a, iptal in kayitlar if a.asbytes() == anahtar.asbytes()]
        if any(ayni):
            return "degisti"            # iptal edilmiş anahtar
        if ayni:
            return "biliniyor"
        return "degisti" if kayitlar else "bilinmiyor"

    def ekle(self, sunucu: str, port: int, anahtar: paramiko.PKey) -> None:
        self.uygulama.parent.mkdir(parents=True, exist_ok=True)
        with open(self.uygulama, "a", encoding="utf-8", newline="\n") as f:
            f.write(f"{self._ad(sunucu, port)} {anahtar.get_name()} {anahtar.get_base64()}\n")


@dataclass
class Sonuc:
    cikis: int
    stdout: str
    stderr: str


@dataclass
class Oge:
    ad: str
    tur: str          # klasor | dosya | kisayol | diger
    boyut: int
    degisim: float


_PAROLA_IPUCU = ("password", "parola", "şifre", "sifre")


def _kimlik_dogrula(t: paramiko.Transport, kullanici: str, parola: str) -> None:
    """Parolayı bir kez dener. Yanlışsa ikinci bir yöntemle TEKRAR DENEMEZ."""
    taninmayan = []

    def yanitla(baslik, aciklama, alanlar):
        yanit = []
        for soru, _gorunur in alanlar:
            if any(i in soru.lower() for i in _PAROLA_IPUCU) and not yanit:
                yanit.append(parola)
            else:
                taninmayan.append(soru)
                raise paramiko.SSHException("beklenmeyen soru")
        return yanit

    try:
        # Önce sunucunun hangi yöntemleri kabul ettiği sorulur (ssh programı da böyle yapar).
        try:
            t.auth_none(kullanici)
            yontemler = []
        except paramiko.BadAuthenticationType as e:
            yontemler = e.allowed_types
        if t.is_authenticated():
            return
        if "password" in yontemler:
            kalan = t.auth_password(kullanici, parola, fallback=False)
        elif "keyboard-interactive" in yontemler:
            kalan = t.auth_interactive(kullanici, yanitla)
        else:
            raise KimlikHatasi(T("ssh_istemci.sunucu_parola_ile_girisi"))
    except KimlikHatasi:
        raise
    except paramiko.AuthenticationException:
        if taninmayan:
            raise KimlikHatasi(T("ssh_istemci.sunucu_paroladan_baska_bir")) from None
        raise KimlikHatasi(T("ssh_istemci.kullanici_adi_veya_parola")) from None
    except (paramiko.SSHException, EOFError, OSError):
        if taninmayan:
            raise KimlikHatasi(T("ssh_istemci.sunucu_paroladan_baska_bir")) from None
        raise BaglantiKoptu(T("ssh_istemci.giris_sirasinda_baglanti_kesildi")) from None
    finally:
        if getattr(t, "auth_handler", None) is not None:
            t.auth_handler.password = None
    if kalan or not t.is_authenticated():
        raise KimlikHatasi(T("ssh_istemci.sunucu_ikinci_bir_dogrulama"))


# Giriş yöntemi küme profilinden gelir (Profil.giris). Yeni yöntem eklemek için buraya bir fonksiyon yazılır;
# sunucu kimliği denetimi ve bağlantının geri kalanı değişmez.
GIRIS_YONTEMLERI = {"parola": _kimlik_dogrula}


def baglan(sunucu: str, kullanici: str, parola: str, port: int = PORT, depo: Optional[AnahtarDeposu] = None,
           onayli_anahtar: Optional[str] = None, zaman_asimi: float = 12) -> "Baglanti":
    """Bağlanır. Sunucu tanınmıyorsa parola göndermeden BilinmeyenSunucu atar."""
    sunucu, kullanici = d.sunucu_dogrula(sunucu), d.kullanici_dogrula(kullanici)
    depo = depo or AnahtarDeposu()
    try:
        soket = socket.create_connection((sunucu, port), zaman_asimi)
    except (socket.timeout, TimeoutError):
        raise ZamanAsimi(T("ssh_istemci.truba_yanit_vermedi_buyuk")) from None
    except ConnectionRefusedError:
        raise SshHatasi(T("ssh_istemci.sunucu_baglantiyi_reddetti_listeden")) from None
    except socket.gaierror:
        raise SshHatasi(T("ssh_istemci.sunucu_adresi_bulunamadi_adresi")) from None
    except OSError:
        raise SshHatasi(T("ssh_istemci.truba_agina_ulasilamadi_internetinizi")) from None

    t = None
    try:
        soket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)     # küçük istekler bekletilmeden gitsin
        t = paramiko.Transport(soket)
        t.daemon = True
        t.banner_timeout = t.auth_timeout = zaman_asimi + 8
        # Tanıdığımız anahtar türünü öne al; yoksa sunucu başka tür sunup "değişti" sanılabilir.
        bilinen = depo.turler(sunucu, port)
        secenek = t.get_security_options()
        tanidik = lambda k: k in bilinen or (k.startswith("rsa-sha2") and "ssh-rsa" in bilinen)  # noqa: E731
        secenek.key_types = sorted(secenek.key_types, key=lambda k: not tanidik(k))
        t.start_client(timeout=zaman_asimi + 8)
        anahtar = t.get_remote_server_key()
        durum = depo.durum(sunucu, port, anahtar)
        if durum == "degisti":
            raise AnahtarDegisti(
                T("ssh_istemci.sunucunun_guvenlik_kimligi_daha"))
        if durum == "bilinmiyor":
            if onayli_anahtar != anahtar.get_base64():
                raise BilinmeyenSunucu(f"{sunucu}:{port}", anahtar.get_name(), anahtar.get_base64(), parmak_izi(anahtar))
            try:
                depo.ekle(sunucu, port, anahtar)
            except OSError:
                raise SshHatasi(T("ssh_istemci.sunucu_kimligi_kaydedilemedi_panel")) from None
        GIRIS_YONTEMLERI[PROFIL.giris](t, kullanici, parola)
        t.set_keepalive(30)
        return Baglanti(t, sunucu, kullanici)
    except SshHatasi:
        (t or soket).close()
        raise
    except (paramiko.SSHException, EOFError, OSError):
        (t or soket).close()
        raise SshHatasi(T("ssh_istemci.sunucuyla_guvenli_baglanti_kurulamadi")) from None
    except BaseException:
        (t or soket).close()
        raise


class Baglanti:
    """Tek bir tarayıcı oturumuna ait bağlantı."""

    def __init__(self, tasima: paramiko.Transport, sunucu: str, kullanici: str):
        self._t, self.sunucu, self.kullanici = tasima, sunucu, kullanici
        self._gercek_kokler: Optional[List[str]] = None
        self._aktarim_kilidi = threading.Lock()      # aynı anda tek aktarım
        self.kucuk_parca = False

    def __repr__(self):
        return f"<Baglanti {self.kullanici}@{self.sunucu}>"

    def __del__(self):
        with contextlib.suppress(Exception):
            self._t.close()

    def acik_mi(self) -> bool:
        return self._t.is_active() and self._t.is_authenticated()

    def kapat(self) -> None:
        self._t.close()

    # ---- komut ----
    def calistir(self, komut: str, zaman_asimi: float = 30) -> Sonuc:
        """Yalnızca panelin ürettiği komutlar için. Kullanıcı metni asla doğrudan gelmez."""
        im = "PANEL_" + secrets.token_hex(8)   # oturum açılış yazılarını ayıklamak için
        tam = "bash -lc " + shlex.quote(f"echo {im}; echo {im} >&2; {komut}")
        try:
            kanal = self._t.open_session(timeout=15)
        except (paramiko.SSHException, EOFError, OSError):
            raise self._koptu() from None
        try:
            kanal.settimeout(15)
            kanal.exec_command(tam)
            cikti, hata, son = bytearray(), bytearray(), time.monotonic() + zaman_asimi
            while True:
                veri = False
                while kanal.recv_ready():
                    cikti += kanal.recv(65536)
                    veri = True
                    if len(cikti) > CIKTI_SINIRI:
                        break
                while kanal.recv_stderr_ready():
                    hata += kanal.recv_stderr(65536)
                    veri = True
                    if len(hata) > CIKTI_SINIRI:
                        break
                if len(cikti) > CIKTI_SINIRI or len(hata) > CIKTI_SINIRI:
                    break
                if kanal.exit_status_ready() and not veri and not kanal.recv_ready() and not kanal.recv_stderr_ready():
                    break
                if kanal.closed and not veri:
                    break
                if time.monotonic() > son:
                    raise ZamanAsimi(T("ssh_istemci.truba_bu_komuta_zamaninda"))
                if not veri:
                    time.sleep(0.03)
            cikis = kanal.recv_exit_status() if kanal.exit_status_ready() else -1
        except (paramiko.SSHException, EOFError, socket.timeout, OSError):
            raise self._koptu() from None
        finally:
            kanal.close()

        def ayikla(b: bytearray) -> str:
            m = b.decode("utf-8", "replace")
            return m.split(im + "\n", 1)[1] if im + "\n" in m else m

        return Sonuc(cikis, ayikla(cikti), ayikla(hata))

    def _koptu(self) -> SshHatasi:
        if not self._t.is_active():
            return BaglantiKoptu(T("ssh_istemci.truba_baglantisi_kesildi_vpn"))
        return SshHatasi(T("ssh_istemci.truba_istegi_tamamlayamadi_biraz"))

    # ---- SFTP ----
    @contextlib.contextmanager
    def _sftp(self, sure: Optional[float] = None):
        s = None
        try:
            kanal = self._t.open_session(timeout=15)
            kanal.settimeout(sure or 20)
            kanal.invoke_subsystem("sftp")
            s = paramiko.SFTPClient(kanal)
            yield s
        except FileNotFoundError:
            raise SshHatasi(T("ssh_istemci.dosya_ya_da_klasor")) from None
        except PermissionError:
            raise SshHatasi(T("ssh_istemci.bu_dosya_icin_izniniz")) from None
        except socket.timeout:
            raise ZamanAsimi(T("ssh_istemci.truba_zamaninda_yanit_vermedi")) from None
        except (paramiko.SSHException, EOFError, OSError):
            raise self._koptu() from None
        finally:
            if s is not None:
                self._kapat_zorla(s)

    @staticmethod
    def _sessiz_kapat(s) -> None:
        with contextlib.suppress(Exception):
            s.close()

    def _kapat_zorla(self, s) -> None:
        """Kanalı kapatır; takılı ağ yüzünden bu da takılırsa bağlantının tamamını kapatır."""
        k = threading.Thread(target=self._sessiz_kapat, args=(s,), daemon=True)
        k.start()
        k.join(2)
        if k.is_alive():
            self._t.close()

    @contextlib.contextmanager
    def _aktarim(self, iptal: Optional[threading.Event] = None):
        """Tek aktarımlık SFTP kanalı + bekçi.

        Kanal zaman aşımı okumaları korur. Ağ tamamen donunca yazma çağrısı zaman aşımına uymaz;
        bekçi ayrı bir iş parçacığından kanalı (gerekirse bağlantıyı) kapatıp onu da çözer.
        """
        if not self._aktarim_kilidi.acquire(timeout=AKTARIM_BEKLE):
            raise SshHatasi(T("ssh_istemci.su_anda_baska_bir"))
        nabiz = Nabiz()
        bitti = threading.Event()
        try:
            with self._sftp(DURMA_SURESI) as s:
                def bekci():
                    while not bitti.wait(0.25):
                        vazgec = iptal is not None and iptal.is_set() and nabiz.yas() > 1
                        if vazgec or nabiz.yas() > DURMA_SURESI + 2:
                            self._kapat_zorla(s)
                            return
                threading.Thread(target=bekci, daemon=True, name="panel-bekci").start()
                try:
                    yield s, nabiz
                except (socket.timeout, paramiko.SSHException, EOFError, OSError) as e:
                    if iptal is not None and iptal.is_set():
                        raise AktarimIptal(T("ssh_istemci.siz_durdurdunuz")) from None
                    if isinstance(e, socket.timeout) or nabiz.yas() >= DURMA_SURESI:
                        raise AktarimTakildi(
                            T("ssh_istemci.aktarim_durdu_saniyedir_hic", DURMA_SURESI=f"{DURMA_SURESI:.0f}")) from None
                    raise
                finally:
                    bitti.set()
        except AktarimTakildi as e:
            raise AktarimTakildi(T("ssh_istemci.ilk_denenecek_cozum_vpn", e=e, p2=self._takilma_sonrasi(), MSSFIX_SATIRI=MSSFIX_SATIRI)) from None
        finally:
            bitti.set()
            self._aktarim_kilidi.release()

    def _takilma_sonrasi(self) -> str:
        """Bağlantı hala yaşıyor mu? Yaşamıyorsa kapatır ki sayfalar da takılmasın."""
        yanit = []

        def sor():
            with contextlib.suppress(Exception):
                yanit.append(self.calistir("true", zaman_asimi=8).cikis)

        if self._t.is_active():
            k = threading.Thread(target=sor, daemon=True)      # donmuş ağda yazma da takılabilir
            k.start()
            k.join(12)
            if yanit == [0]:
                return (T("ssh_istemci.kucuk_komutlar_hala_yanit"))
        self._t.close()
        return (T("ssh_istemci.baglanti_da_yanit_vermedigi"))

    def _parca(self) -> int:
        return KUCUK_PARCA if self.kucuk_parca else PARCA

    def _kokler(self, s) -> List[str]:
        if self._gercek_kokler is None:
            bulunan = []
            for k in kokler(self.kullanici).values():
                with contextlib.suppress(OSError):
                    bulunan.append(posixpath.normpath(s.normalize(k)))
            # Kök, kişiye özel bir klasör değilse (ör. "/") güvenme.
            self._gercek_kokler = [k for k in bulunan if k.count("/") >= 2]
        return self._gercek_kokler

    def _coz(self, s, yol: str) -> str:
        """Var olan yolu sunucuda çözer (.. ve kısayollar dahil) ve sınırı denetler."""
        gercek = posixpath.normpath(s.normalize(d.yol_dogrula(yol, self.kullanici)))
        if not any(d.icinde_mi(gercek, k) for k in self._kokler(s)):
            raise SshHatasi(T("ssh_istemci.bu_kisayol_kendi_klasorlerinizin"))
        return gercek

    def _hedef(self, s, klasor: str, ad: str) -> str:
        """Yazma/silme hedefi: üst klasör çözülür, son ad eklenir (kısayol izlenmez)."""
        d.uzak_ad_dogrula(ad)
        ust = self._coz(s, klasor)
        if not stat.S_ISDIR(s.stat(ust).st_mode):
            raise SshHatasi(T("ssh_istemci.hedef_bir_klasor_degil"))
        return posixpath.join(ust, ad)

    @staticmethod
    def _bilgi(s, yol: str):
        try:
            return s.lstat(yol)
        except FileNotFoundError:
            return None

    def listele(self, klasor: str, sinir: int = KLASOR_SINIRI):
        """(öğeler, kesildi_mi)"""
        ogeler, kesildi = [], False
        with self._sftp() as s:
            for a in s.listdir_iter(self._coz(s, klasor), read_aheads=4):
                if len(ogeler) >= sinir:
                    kesildi = True
                    break
                m = a.st_mode or 0
                tur = ("klasor" if stat.S_ISDIR(m) else "kisayol" if stat.S_ISLNK(m)
                       else "dosya" if stat.S_ISREG(m) else "diger")
                try:
                    d.uzak_ad_dogrula(a.filename)
                except d.GecersizGirdi:
                    continue
                ogeler.append(Oge(a.filename, tur, a.st_size or 0, a.st_mtime or 0))
        ogeler.sort(key=lambda o: (o.tur != "klasor", o.ad.lower()))
        return ogeler, kesildi

    def var_olanlar(self, klasor: str, adlar) -> List[str]:
        """Verilen adlardan klasörde zaten bulunanlar. Klasör yoksa boş liste."""
        with self._sftp() as s:
            try:
                ust = self._coz(s, klasor)
            except FileNotFoundError:
                return []
            return [a for a in adlar if self._bilgi(s, posixpath.join(ust, d.uzak_ad_dogrula(a))) is not None]

    def klasor_ac(self, ust: str, ad: str, varsa_sorun_degil: bool = False) -> str:
        d.klasor_adi_dogrula(ad)
        with self._sftp() as s:
            hedef = self._hedef(s, ust, ad)
            b = self._bilgi(s, hedef)
            if b is None:
                s.mkdir(hedef)
            elif not varsa_sorun_degil:
                raise SshHatasi(T("ssh_istemci.bu_adda_bir_dosya"))
            elif not stat.S_ISDIR(s.stat(self._coz(s, hedef)).st_mode):
                raise SshHatasi(T("ssh_istemci.bu_adda_bir_dosya_2"))
        return posixpath.join(ust, ad)

    def yukle(self, klasor: str, ad: str, kaynak, uzerine_yaz: bool = False,
              ilerleme: Optional[Callable[[int, int], None]] = None, iptal: Optional[threading.Event] = None) -> str:
        """Önce geçici ada yükler, tamamlanınca yerine koyar; yarım dosya asıl adla görünmez."""
        kaynak.seek(0, os.SEEK_END)
        toplam = kaynak.tell()
        kaynak.seek(0)
        with self._aktarim(iptal) as (s, nabiz):
            hedef = self._hedef(s, klasor, ad)
            b = self._bilgi(s, hedef)
            if b is not None and stat.S_ISDIR(b.st_mode):
                raise SshHatasi(T("ssh_istemci.adinda_bir_klasor_var", ad=ad))
            if b is not None and not uzerine_yaz:
                raise SshHatasi(T("ssh_istemci.zaten_var_uzerine_yazmak", ad=ad))
            gecici = posixpath.join(posixpath.dirname(hedef), f".panel-{secrets.token_hex(6)}.yukleniyor")
            try:
                with s.open(gecici, "wb") as f:
                    tamam = 0
                    while True:
                        if iptal is not None and iptal.is_set():
                            raise AktarimIptal(T("ssh_istemci.siz_durdurdunuz_dosya_yuklenmedi"))
                        parca = kaynak.read(self._parca())
                        if not parca:
                            break
                        f.write(parca)            # sunucu onaylayınca döner
                        nabiz.at()
                        tamam += len(parca)
                        if ilerleme:
                            ilerleme(tamam, toplam)
                if s.stat(gecici).st_size != toplam:
                    raise SshHatasi(T("ssh_istemci.eksik_yuklendi_yeniden_deneyin", ad=ad))
                if uzerine_yaz:
                    s.posix_rename(gecici, hedef)
                else:
                    s.rename(gecici, hedef)      # hedef bu arada oluştuysa sunucu reddeder
            except (socket.timeout, EOFError, paramiko.SSHException):
                raise                            # kanal ölü; temizlik de takılırdı
            except BaseException:
                with contextlib.suppress(Exception):
                    s.remove(gecici)
                raise
        return hedef

    def oku(self, yol: str, sinir: int, sondan: bool = False, ilerleme=None,
            iptal: Optional[threading.Event] = None, en_cok_saniye: Optional[float] = None):
        """(veri, toplam boyut). En çok `sinir` bayt, parça parça okur."""
        son = time.monotonic() + en_cok_saniye if en_cok_saniye else None
        with self._aktarim(iptal) as (s, nabiz):
            gercek = self._coz(s, yol)
            b = s.stat(gercek)
            if not stat.S_ISREG(b.st_mode):
                raise SshHatasi(T("ssh_istemci.bu_bir_dosya_degil"))
            veri, hedef = bytearray(), min(sinir, b.st_size)
            with s.open(gercek, "rb") as f:
                if sondan and b.st_size > sinir:
                    f.seek(b.st_size - sinir)
                while len(veri) < hedef:
                    if iptal is not None and iptal.is_set():
                        raise AktarimIptal(T("ssh_istemci.siz_durdurdunuz"))
                    if son and time.monotonic() > son:
                        raise ZamanAsimi(T("ssh_istemci.okuma_cok_yavas_ilerledigi"))
                    parca = f.read(min(self._parca(), hedef - len(veri)))
                    if not parca:
                        break
                    nabiz.at()
                    veri += parca
                    if ilerleme:
                        ilerleme(len(veri), hedef)
            return bytes(veri), b.st_size

    def indir(self, yol: str, hedef_klasor: Path, ilerleme=None, iptal: Optional[threading.Event] = None) -> Path:
        """Bilgisayara indirir. Yarım kalırsa .part dosyasını saklar ve sonraki denemede oradan sürdürür."""
        with _yerel():
            hedef_klasor.mkdir(parents=True, exist_ok=True)
        ad = d.windows_adi(posixpath.basename(yol))
        kisa = hashlib.sha256(f"{self.kullanici}:{yol}".encode("utf-8", "replace")).hexdigest()[:8]
        yarim = hedef_klasor / f"{ad}.{kisa}.part"
        kunye = hedef_klasor / f"{ad}.{kisa}.part.bilgi"
        try:
            with self._aktarim(iptal) as (s, nabiz):
                gercek = self._coz(s, yol)
                b = s.stat(gercek)
                if not stat.S_ISREG(b.st_mode):
                    raise SshHatasi(T("ssh_istemci.yalnizca_dosyalar_indirilebilir"))
                kimlik = f"{b.st_size}:{b.st_mtime}"
                eski = kunye.read_text(encoding="utf-8") if kunye.exists() else None
                bas = yarim.stat().st_size if yarim.exists() and eski == kimlik else 0
                if bas > b.st_size:
                    bas = 0
                if disk_bos(hedef_klasor) < b.st_size - bas + 50 * 1024 * 1024:
                    raise SshHatasi(T("ssh_istemci.bilgisayarinizda_bu_dosya_icin"))
                with _yerel():
                    kunye.write_text(kimlik, encoding="utf-8")
                    yerel = open(yarim, "ab" if bas else "wb")
                tamam = bas
                if ilerleme:
                    ilerleme(tamam, b.st_size)
                with yerel, s.open(gercek, "rb") as f:
                    f.seek(bas)
                    while tamam < b.st_size:
                        if iptal is not None and iptal.is_set():
                            raise AktarimIptal(T("ssh_istemci.siz_durdurdunuz"))
                        parca = f.read(min(self._parca(), b.st_size - tamam))
                        if not parca:
                            break
                        nabiz.at()
                        with _yerel():
                            yerel.write(parca)
                        tamam += len(parca)
                        if ilerleme:
                            ilerleme(tamam, b.st_size)
                simdi = s.stat(gercek)
                # Çıktı dosyaları yalnızca uzar; baştan okunan bölüm geçerli kalır.
                uzadi = simdi.st_size >= b.st_size and posixpath.splitext(yol)[1].lower() in (".out", ".err", ".log")
                if yarim.stat().st_size != b.st_size or (f"{simdi.st_size}:{simdi.st_mtime}" != kimlik and not uzadi):
                    yarim.unlink()
                    raise SshHatasi(T("ssh_istemci.dosya_indirilirken_degisti_is"))
        except (AktarimTakildi, AktarimIptal, BaglantiKoptu) as e:
            alinan = yarim.stat().st_size if yarim.exists() else 0
            if alinan:
                raise type(e)(T("ssh_istemci.kb_alinmisti_ve_saklandi", e=e, p2=f"{alinan / 1024:.0f}")) from None
            raise
        with _yerel():
            hedef, i = hedef_klasor / ad, 1
            while hedef.exists():
                hedef = hedef_klasor / f"{Path(ad).stem} ({i}){Path(ad).suffix}"
                i += 1
            os.rename(yarim, hedef)
        with contextlib.suppress(OSError):
            kunye.unlink()
        return hedef

    def dosya_sil(self, klasor: str, ad: str) -> None:
        """Tek dosya siler. Klasör silmez."""
        with self._sftp() as s:
            hedef = self._hedef(s, klasor, ad)
            b = s.lstat(hedef)
            if not (stat.S_ISREG(b.st_mode) or stat.S_ISLNK(b.st_mode)):
                raise SshHatasi(T("ssh_istemci.panel_yalnizca_tek_tek"))
            s.remove(hedef)


@contextlib.contextmanager
def _yerel():
    try:
        yield
    except OSError:
        raise SshHatasi(T("ssh_istemci.bilgisayarinizdaki_indirme_klasorune_yazilam")) from None


class Nabiz:
    """Son ilerlemenin zamanı."""

    def __init__(self):
        self.at()

    def at(self) -> None:
        self._an = time.monotonic()

    def yas(self) -> float:
        return time.monotonic() - self._an


def disk_bos(klasor: Path) -> int:
    import shutil
    return shutil.disk_usage(klasor).free
