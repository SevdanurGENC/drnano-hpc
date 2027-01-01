"""Testler için localhost'ta çalışan sahte TRUBA (SSH + SFTP). Gerçek TRUBA ile ilgisi yoktur.

Elle denemek için:  python tests/sahte_truba.py
"""
import os
import re
import shlex
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

import paramiko
from paramiko import (AUTH_FAILED, AUTH_SUCCESSFUL, OPEN_SUCCEEDED, InteractiveQuery, SFTPAttributes, SFTPHandle,
                      SFTPServer, SFTPServerInterface)

KULLANICI, PAROLA = "kullanici", "deneme-parolasi"


def sahte_disk(kok: Path) -> Path:
    """Gerçek klasör yapısına benzeyen küçük bir disk kurar."""
    ev, sc = kok / "arf/home/kullanici", kok / "arf/scratch/kullanici"
    g = sc / "ornek-proje"
    for k in (ev, g / "flower_photos/daisy", g / "flower_photos/roses", kok / "arf/scratch/baskasi", kok / "arf/home/baskasi"):
        k.mkdir(parents=True, exist_ok=True)
    (ev / "notlar.txt").write_text("Merhaba çğıöşü\n", encoding="utf-8")
    (g / "egitim.py").write_text("print('merhaba')\n", encoding="utf-8")
    (g / "egitim.slurm").write_text("#!/bin/bash\n", encoding="utf-8")
    (g / "egitim-1000567.out").write_text("Tur 1/2\rTur 2/2\nEn iyi doğruluk: %91.2\nBİTTİ\n", encoding="utf-8")
    (g / "resnet18-f37072fd.pth").write_bytes(b"\0" * 5000)
    (g / "en_iyi_model.pth").write_bytes(b"\0" * 9000)
    for i in range(3):
        (g / f"flower_photos/daisy/{i}.jpg").write_bytes(b"x")
    try:
        from PIL import Image, ImageDraw
        r = Image.new("RGB", (640, 360), "#F6EEE4")
        ImageDraw.Draw(r).line([(40, 300), (200, 180), (380, 120), (600, 70)], fill="#A8492B", width=6)
        r.save(g / "sonuc.png")
    except ImportError:
        pass
    (kok / "arf/scratch/baskasi/gizli.txt").write_text("gizli")
    (sc / "kacak").symlink_to(kok / "arf/scratch/baskasi")
    (sc / "kacak.txt").symlink_to(kok / "arf/scratch/baskasi/gizli.txt")
    eski = time.time() - 86400
    for f in kok.rglob("*"):
        if not f.is_symlink():
            os.utime(f, (eski, eski))
    return kok


class _Tutamac(SFTPHandle):
    sahip = None

    def read(self, yer, uzunluk):
        self.sahip.okumalar.append(uzunluk)
        # takil_bayt: bu noktadan sonrası hiç gelmez (WinSCP'de görülen durum)
        if self.sahip.takil_bayt is not None and yer + uzunluk > self.sahip.takil_bayt:
            self.sahip.serbest.wait(30)
            return paramiko.SFTP_FAILURE
        return super().read(yer, uzunluk)

    def write(self, yer, veri):
        if self.sahip.yazma_takil:
            self.sahip.serbest.wait(30)
            return paramiko.SFTP_FAILURE
        return super().write(yer, veri)

    def stat(self):
        return SFTPAttributes.from_stat(os.fstat(self.readfile.fileno()))


def _sftp_sinifi(kok: Path, sahip):
    gercek_kok = os.path.realpath(kok)

    class Sftp(SFTPServerInterface):
        def _y(self, p):
            return gercek_kok + "/" + p.lstrip("/")

        def canonicalize(self, p):
            r = os.path.realpath(self._y(p))
            return r[len(gercek_kok):] or "/" if r.startswith(gercek_kok) else "/disarisi"

        def _dene(self, f):
            try:
                r = f()
                return paramiko.SFTP_OK if r is None else r
            except OSError as e:
                return SFTPServer.convert_errno(e.errno)

        def list_folder(self, p):
            def f():
                y, c = self._y(p), []
                for ad in os.listdir(y):
                    a = SFTPAttributes.from_stat(os.lstat(os.path.join(y, ad)))
                    a.filename = ad
                    c.append(a)
                return c
            return self._dene(f)

        def stat(self, p):
            return self._dene(lambda: SFTPAttributes.from_stat(os.stat(self._y(p))))

        def lstat(self, p):
            return self._dene(lambda: SFTPAttributes.from_stat(os.lstat(self._y(p))))

        def open(self, p, bayrak, attr):
            def f():
                fd = os.open(self._y(p), bayrak, 0o644)
                kip = "r+b" if bayrak & os.O_RDWR else "wb" if bayrak & os.O_WRONLY else "rb"
                d = os.fdopen(fd, kip)
                h = _Tutamac(bayrak)
                h.sahip = sahip
                h.readfile = h.writefile = d
                return h
            return self._dene(f)

        def remove(self, p):
            return self._dene(lambda: os.remove(self._y(p)))

        def rename(self, a, b):
            if os.path.lexists(self._y(b)):
                return paramiko.SFTP_FAILURE
            return self._dene(lambda: os.rename(self._y(a), self._y(b)))

        def posix_rename(self, a, b):
            return self._dene(lambda: os.replace(self._y(a), self._y(b)))

        def mkdir(self, p, attr):
            return self._dene(lambda: os.mkdir(self._y(p)))

        def chattr(self, p, attr):
            return paramiko.SFTP_OK
    return Sftp


class SahteTruba:
    def __init__(self, kok: Path, anahtar=None, kip="password", port=0):
        self.kok, self.kip = Path(kok), kip
        self.anahtar = anahtar or paramiko.ECDSAKey.generate()
        self.parola_denemeleri, self.komutlar, self.gonderilen = [], [], []
        self.iptaller, self.sonraki_no = [], 1010001
        self.isler = {}              # iş no -> {"kuyruk": durum} ya da {"son": durum, "cikis": kod}
        self.squeue_hatasi = None
        self.sacct_var, self.sbatch_hatasi, self.sbatch_sessiz = True, None, False
        self.takil_bayt, self.yazma_takil, self.serbest, self.okumalar = None, False, threading.Event(), []
        self._s = socket.socket()
        self._s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._s.bind(("127.0.0.1", port))
        self._s.listen(20)
        self.port = self._s.getsockname()[1]
        self._t = []
        threading.Thread(target=self._dinle, daemon=True).start()

    def kapat(self):
        self.serbest.set()
        self._s.close()
        for t in self._t:
            t.close()

    def baglantilari_kopar(self):
        for t in self._t:
            t.close()

    def _dinle(self):
        while True:
            try:
                c, _ = self._s.accept()
            except OSError:
                return
            c.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            t = paramiko.Transport(c)
            t.add_server_key(self.anahtar)
            t.set_subsystem_handler("sftp", SFTPServer, _sftp_sinifi(self.kok, self))
            self._t.append(t)
            try:
                t.start_server(server=self._arayuz(), event=threading.Event())
            except Exception:
                pass

    def _arayuz(dis):
        class A(paramiko.ServerInterface):
            def get_allowed_auths(self, u):
                return {"password": "password", "kbd": "keyboard-interactive", "otp": "keyboard-interactive",
                        "anahtar": "publickey"}[dis.kip]

            def check_auth_password(self, u, p):
                dis.parola_denemeleri.append(p)
                return AUTH_SUCCESSFUL if dis.kip == "password" and (u, p) == (KULLANICI, PAROLA) else AUTH_FAILED

            def check_auth_interactive(self, u, sub):
                q = InteractiveQuery("", "")
                q.add_prompt("Doğrulama kodu: " if dis.kip == "otp" else "Password: ", False)
                return q

            def check_auth_interactive_response(self, yanit):
                dis.parola_denemeleri.append(yanit[0] if yanit else None)
                return AUTH_SUCCESSFUL if yanit and yanit[0] == PAROLA else AUTH_FAILED

            def check_channel_request(self, tur, no):
                return OPEN_SUCCEEDED

            def check_channel_exec_request(self, kanal, komut):
                threading.Thread(target=dis._calistir, args=(kanal, komut.decode()), daemon=True).start()
                return True
        return A()

    def _calistir(self, kanal, ham):
        time.sleep(0.05)          # exec onayı istemciye önce ulaşsın
        p = shlex.split(ham)
        assert p[:2] == ["bash", "-lc"] and len(p) == 3, ham
        im, _, komut = p[2].split("; ", 2)
        im = im.split()[1]
        kanal.sendall(("Hoş geldiniz banner\n" + im + "\n").encode())
        kanal.sendall_stderr((im + "\n").encode())
        self.komutlar.append(komut)
        cik, out, err = self._yanit(komut)
        if cik is None:
            time.sleep(0.2)
            kanal.close()
            return
        kanal.sendall(out.encode())
        kanal.sendall_stderr(err.encode())
        kanal.send_exit_status(cik)
        kanal.close()

    def _yanit(self, komut):
        m = re.fullmatch(r"cd -- (.+) && date \+%s && sbatch (.+)", komut)
        if m:
            k, b = (shlex.split(x)[0] for x in m.groups())
            yol = self.kok / k.lstrip("/") / b
            if not yol.is_file():
                return 1, "", "sbatch: error: Unable to open file"
            if self.sbatch_hatasi:
                return 1, "", self.sbatch_hatasi
            no, self.sonraki_no = str(self.sonraki_no), self.sonraki_no + 1
            self.gonderilen.append((no, k, b, yol.read_text(encoding="utf-8")))
            if self.sbatch_sessiz:
                return None, "", ""
            return 0, f"{int(time.time())}\nSubmitted batch job {no}\n", ""
        saat = ""
        if komut.startswith("date '+%s %Y"):
            komut = komut.split("; ", 1)[1]
            saat = time.strftime(f"{int(time.time())} %Y-%m-%d %H:%M:%S\n")
        p = shlex.split(komut)
        if p[0] == "squeue" and "-o" in p:
            if self.squeue_hatasi:
                return 1, saat, self.squeue_hatasi
            s = ["1000600|akya-cuda|RUNNING|12:31|1:00:00|2026-12-31T20:10:00|2026-12-31T20:00:00|None|akya12|/arf/scratch/kullanici/ornek-proje|cicek|renk",
                 "1000601|akya-cuda|PENDING|0:00|30:00|N/A|2026-12-31T21:00:00|Priority||/arf/scratch/kullanici/ornek-proje|deneme_2",
                 "1000602|barbun-cuda|PENDING|0:00|30:00|2027-01-02T08:00:00|2026-12-31T21:00:00|Resources||/arf/scratch/kullanici/ornek-proje|buyuk-egitim"]
            for n, k, b, _ in self.gonderilen:
                if n not in self.isler:
                    s.append(f"{n}|akya-cuda|PENDING|0:00|10:00|N/A|2026-12-31T21:00:00|Priority||{k}|{b[:-6]}")
                elif self.isler[n].get("kuyruk"):
                    i = self.isler[n]
                    s.append(f"{n}|akya-cuda|{i['kuyruk']}|{i.get('gecen', '0:00')}|10:00|{i.get('baslangic', 'N/A')}|2026-12-31T21:00:00|"
                             f"{i.get('neden', 'None')}|akya1|{k}|{b[:-6]}")
            return 0, saat + "\n".join(x for x in s if x.split("|")[0] not in self.iptaller) + "\n", ""
        if p[0] == "sacct" and "-P" in p:
            if not self.sacct_var:
                return 1, "", "Slurm accounting storage is disabled"
            w = "/arf/scratch/kullanici/ornek-proje"
            return 0, (f"1000567|akya-cuda|COMPLETED|00:04:12|00:30:00|2026-12-31T10:00:00|2026-12-31T10:04:12|0:0|2026-12-31T07:00:00|{w}|egitim\n"
                       f"1000560|akya-cuda|CANCELLED by 1234|00:00:05|00:30:00|2026-12-31T09:00:00|2026-12-31T09:00:05|0:0|2026-12-31T07:00:00|{w}|test\n"
                       f"1000559|akya-cuda|TIMEOUT|00:30:05|00:30:00|2026-12-31T08:00:00|2026-12-31T08:30:05|0:0|2026-12-31T07:00:00|{w}|test\n"
                       + "".join(f"{n}|akya-cuda|{self.isler[n]['son']}|{self.isler[n].get('gecen', '00:03:00')}|00:10:00|2026-12-31T21:05:00|2026-12-31T21:08:00|"
                                 f"{self.isler[n].get('cikis', '0:0')}|2026-12-31T21:00:00|{k}|{b[:-6]}\n"
                                 for n, k, b, _ in self.gonderilen if self.isler.get(n, {}).get("son")) +
                       f"1000600|akya-cuda|RUNNING|00:12:31|01:00:00|2026-12-31T20:10:00|Unknown|0:0|2026-12-31T07:00:00|{w}|cicek\n"), ""
        if p[0] == "scontrol" and p[1:3] == ["show", "job"]:
            if p[-1] == "1000600":
                return 0, "JobId=1000600 JobName=cicek StdErr=/x StdIn=/dev/null StdOut=/arf/scratch/kullanici/ornek-proje/egitim-1000567.out Power=\n", ""
            i = self.isler.get(p[-1], {})
            if i.get("scontrol"):
                return 0, (f"JobId={p[-1]} JobName=x JobState={i['scontrol']} Reason=None RunTime=00:03:00 TimeLimit=00:10:00 ExitCode={i.get('cikis', '0:0')} "
                           "SubmitTime=2026-12-31T21:00:00 StartTime=2026-12-31T21:05:00 EndTime=2026-12-31T21:08:00 WorkDir=/arf/scratch/kullanici/ornek-proje\n"), ""
            return 1, "", "slurm_load_jobs error: Invalid job id specified"
        if p[0] == "scancel":
            self.iptaller.append(p[1])
            return 0, "", ""
        if p[0] == "true":
            return 0, "", ""
        if p[0] in ("whoami", "hostname", "date"):
            return 0, {"whoami": "kullanici", "hostname": "arf-ui1", "date": "Fri Jan  1 12:00:00 +03 2027"}[p[0]] + "\n", ""
        if p[0] == "sinfo":
            return 0, "PARTITION    AVAIL  TIMELIMIT   NODES(A/I/O/T) NODELIST\nakya-cuda       up 3-00:00:00         20/2/2/24 akya[1-24]\n", ""
        if p[0] == "yavas":
            time.sleep(5)
            return 0, "", ""
        return 127, "", f"bash: {p[0]}: command not found"


class DonanAg:
    """Araya giren TCP köprüsü. `don()` sonrası hiçbir bayt geçmez ama bağlantı kapanmaz (VPN kopması gibi)."""

    def __init__(self, hedef_port):
        self._donuk, self._hedef = threading.Event(), hedef_port
        self._s = socket.socket()
        self._s.bind(("127.0.0.1", 0))
        self._s.listen(5)
        self.port = self._s.getsockname()[1]
        threading.Thread(target=self._dinle, daemon=True).start()

    def don(self):
        self._donuk.set()

    def _dinle(self):
        while True:
            try:
                a, _ = self._s.accept()
            except OSError:
                return
            b = socket.create_connection(("127.0.0.1", self._hedef))
            for x, y in ((a, b), (b, a)):
                threading.Thread(target=self._tasi, args=(x, y), daemon=True).start()

    def _tasi(self, x, y):
        try:
            while True:
                v = x.recv(16384)
                while self._donuk.is_set():
                    time.sleep(0.1)
                if not v:
                    break
                y.sendall(v)
        except OSError:
            pass
        for s in (x, y):
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass


if __name__ == "__main__":
    t = SahteTruba(sahte_disk(Path(sys.argv[2] if len(sys.argv) > 2 else tempfile.mkdtemp())),
                   port=int(sys.argv[1]) if len(sys.argv) > 1 else 0)
    print(f"127.0.0.1:{t.port}", flush=True)
    while True:
        time.sleep(3600)
