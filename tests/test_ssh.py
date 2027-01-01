import io
import logging
import socket

import paramiko
import pytest
from sahte_truba import KULLANICI, PAROLA

from panel import ssh_istemci as ssh
from panel.ayristirici import Is, squeue_oku
from panel.dogrulama import GecersizGirdi
from panel.gonderim import GonderimBelirsiz, Paket, SbatchReddi, cakisanlar, cikti_yolu_bul, isi_gonder

G = "/arf/scratch/kullanici/ornek-proje"


def baglan(t, parola=PAROLA, **k):
    try:
        return ssh.baglan("127.0.0.1", KULLANICI, parola, port=t.port, **k)
    except ssh.BilinmeyenSunucu as e:
        if k:
            raise
        return ssh.baglan("127.0.0.1", KULLANICI, parola, port=t.port, onayli_anahtar=e.anahtar)


@pytest.fixture
def bag(truba):
    b = baglan(truba)
    yield b
    b.kapat()


def test_bilinmeyen_sunucuya_parola_gitmez(truba, tmp_path):
    with pytest.raises(ssh.BilinmeyenSunucu) as h:
        ssh.baglan("127.0.0.1", KULLANICI, PAROLA, port=truba.port)
    assert h.value.parmak_izi == truba.anahtar.fingerprint and h.value.parmak_izi.startswith("SHA256:")
    assert truba.parola_denemeleri == [] and not (tmp_path / "veri/known_hosts").exists()
    with pytest.raises(ssh.BilinmeyenSunucu):        # başka bir anahtar için verilmiş onay geçmez
        ssh.baglan("127.0.0.1", KULLANICI, PAROLA, port=truba.port, onayli_anahtar=paramiko.ECDSAKey.generate().get_base64())
    assert truba.parola_denemeleri == []


def test_onaydan_sonra_hatirlar(truba, tmp_path):
    baglan(truba).kapat()
    b = ssh.baglan("127.0.0.1", KULLANICI, PAROLA, port=truba.port)
    assert b.acik_mi() and PAROLA not in repr(b)
    assert b._t.auth_handler is None or b._t.auth_handler.password is None
    b.kapat()
    assert not b.acik_mi()
    for f in tmp_path.rglob("*"):
        if f.is_file():
            assert PAROLA.encode() not in f.read_bytes()


@pytest.mark.parametrize("hashli", [False, True])
def test_degisen_anahtar_reddedilir(truba, tmp_path, hashli):
    ad = f"[127.0.0.1]:{truba.port}"
    eski = paramiko.ECDSAKey.generate()
    if hashli:
        ad = paramiko.HostKeys.hash_host(ad)
    (tmp_path / "known_hosts").write_text(f"bozuk satir\n{ad} {eski.get_name()} {eski.get_base64()}\n")
    for onay in (None, truba.anahtar.get_base64()):   # onay verilse bile geçilemez
        with pytest.raises(ssh.AnahtarDegisti):
            ssh.baglan("127.0.0.1", KULLANICI, PAROLA, port=truba.port, onayli_anahtar=onay)
    assert truba.parola_denemeleri == []


def test_kullanicinin_known_hosts_dosyasi_taninir(truba, tmp_path):
    a = truba.anahtar
    (tmp_path / "known_hosts").write_text(f"[127.0.0.1]:{truba.port} {a.get_name()} {a.get_base64()}\n")
    ssh.baglan("127.0.0.1", KULLANICI, PAROLA, port=truba.port).kapat()
    (tmp_path / "known_hosts").write_text(f"@revoked [127.0.0.1]:{truba.port} {a.get_name()} {a.get_base64()}\n")
    with pytest.raises(ssh.AnahtarDegisti):
        ssh.baglan("127.0.0.1", KULLANICI, PAROLA, port=truba.port)


def test_yanlis_parola_tek_deneme_ve_sizmaz(truba, caplog):
    caplog.set_level(logging.DEBUG)
    with pytest.raises(ssh.KimlikHatasi) as h:
        baglan(truba, "yanlis-GIZLI")
    assert truba.parola_denemeleri == ["yanlis-GIZLI"]
    assert "GIZLI" not in str(h.value) and "GIZLI" not in caplog.text


@pytest.mark.parametrize("kip", ["kbd", "otp", "anahtar"])
def test_diger_giris_yontemleri(truba, kip):
    truba.kip = kip
    if kip == "kbd":
        b = baglan(truba)
        assert b.acik_mi() and truba.parola_denemeleri == [PAROLA]
        b.kapat()
    else:
        with pytest.raises(ssh.KimlikHatasi):
            baglan(truba)
        assert PAROLA not in truba.parola_denemeleri     # kod sorusuna parola yazılmaz


def test_ulasilamayan_sunucu(monkeypatch):
    def zaman(*a, **k):
        raise socket.timeout()
    monkeypatch.setattr(ssh.socket, "create_connection", zaman)
    with pytest.raises(ssh.ZamanAsimi, match="VPN"):
        ssh.baglan("172.16.6.11", KULLANICI, PAROLA)
    monkeypatch.undo()
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    with pytest.raises(ssh.SshHatasi, match="reddetti"):
        ssh.baglan("127.0.0.1", KULLANICI, PAROLA, port=s.getsockname()[1])
    s.close()


def test_komut_banner_ayiklanir_ve_zaman_asimi(bag):
    assert bag.calistir("whoami").stdout == "kullanici\n"
    with pytest.raises(ssh.ZamanAsimi):
        bag.calistir("yavas", zaman_asimi=0.5)
    assert bag.calistir("whoami").stderr == ""


def test_listele(bag, truba):
    ogeler, kesik = bag.listele(G)
    assert ogeler[0].tur == "klasor" and not kesik and "egitim.py" in [o.ad for o in ogeler]
    assert len(bag.listele(G, sinir=2)[0]) == 2 and bag.listele(G, sinir=2)[1]
    assert bag.listele(G)[0]                         # sınırda kesmek bağlantıyı bozmaz


@pytest.mark.parametrize("yol", ["/arf/home", "/arf/scratch/baskasi", "/arf/scratch/kullanici/../baskasi"])
def test_disari_bakilamaz(bag, yol):
    with pytest.raises(GecersizGirdi):
        bag.listele(yol)


def test_kisayolla_disari_cikilamaz(bag, truba):
    for is_ in (lambda: bag.listele("/arf/scratch/kullanici/kacak"),
                lambda: bag.oku("/arf/scratch/kullanici/kacak.txt", 100),
                lambda: bag.yukle("/arf/scratch/kullanici/kacak", "a.txt", io.BytesIO(b"x")),
                lambda: bag.dosya_sil("/arf/scratch/kullanici/kacak", "gizli.txt"),
                lambda: bag.klasor_ac("/arf/scratch/kullanici/kacak", "yeni")):
        with pytest.raises(ssh.SshHatasi, match="dışına"):
            is_()
    bag.dosya_sil("/arf/scratch/kullanici", "kacak.txt")       # yalnızca kısayol silinir
    assert (truba.kok / "arf/scratch/baskasi/gizli.txt").read_text() == "gizli"


def test_yukle_uzerine_yazma_onayi(bag, truba):
    f = truba.kok / "arf/scratch/kullanici/ornek-proje/yeni çiçek.txt"
    bag.yukle(G, f.name, io.BytesIO(b"bir"))
    assert f.read_bytes() == b"bir"
    with pytest.raises(ssh.SshHatasi, match="zaten var"):
        bag.yukle(G, f.name, io.BytesIO(b"iki"))
    assert f.read_bytes() == b"bir"
    bag.yukle(G, f.name, io.BytesIO(b"iki"), uzerine_yaz=True)
    assert f.read_bytes() == b"iki"
    with pytest.raises(ssh.SshHatasi, match="klasör var"):
        bag.yukle(G, "flower_photos", io.BytesIO(b"x"), uzerine_yaz=True)
    with pytest.raises(GecersizGirdi):
        bag.yukle(G, "../kacak.txt", io.BytesIO(b"x"))
    assert not list(f.parent.glob(".panel-*"))


def test_yarim_yukleme_iz_birakmaz(bag, truba):
    def kes(a, b):
        raise KeyboardInterrupt
    with pytest.raises(KeyboardInterrupt):
        bag.yukle(G, "egitim.py", io.BytesIO(b"y" * 100000), uzerine_yaz=True, ilerleme=kes)
    k = truba.kok / "arf/scratch/kullanici/ornek-proje"
    assert (k / "egitim.py").read_text() == "print('merhaba')\n" and not list(k.glob(".panel-*"))


def test_indir(bag, tmp_path):
    a = bag.indir(G + "/en_iyi_model.pth", tmp_path / "ind")
    b = bag.indir(G + "/en_iyi_model.pth", tmp_path / "ind")
    assert a.stat().st_size == 9000 and b.name == "en_iyi_model (1).pth"
    with pytest.raises(ssh.SshHatasi):
        bag.indir(G + "/flower_photos", tmp_path / "ind")
    assert len(list((tmp_path / "ind").iterdir())) == 2


def test_sil_yalniz_dosya(bag, truba):
    bag.dosya_sil(G, "sonuc.png")
    assert not (truba.kok / "arf/scratch/kullanici/ornek-proje/sonuc.png").exists()
    with pytest.raises(ssh.SshHatasi, match="klasör silmez"):
        bag.dosya_sil(G, "flower_photos")
    with pytest.raises(ssh.SshHatasi, match="bulunamadı"):
        bag.dosya_sil(G, "yok.txt")


def test_is_gonderme(bag, truba):
    p = Paket("yeni-proje", True, [("kod.py", "print('ş')".encode()), ("x.slurm", b"#!/bin/bash\n")], "x.slurm")
    assert cakisanlar(bag, p) == []
    assert isi_gonder(bag, p, []).no == "1010001"
    assert truba.gonderilen[0][1:3] == ("/arf/scratch/kullanici/yeni-proje", "x.slurm")
    p.yeni_klasor = False
    assert set(cakisanlar(bag, p)) == {"kod.py", "x.slurm"}
    with pytest.raises(ssh.SshHatasi, match="zaten var"):
        isi_gonder(bag, p, [])
    assert len(truba.gonderilen) == 1
    assert isi_gonder(bag, p, ["kod.py", "x.slurm"]).no == "1010002"


def test_sbatch_reddi_ve_belirsiz(bag, truba):
    p = Paket("p", True, [("x.slurm", b"#!/bin/bash\n")], "x.slurm")
    truba.sbatch_hatasi = "sbatch: error: Invalid account"
    with pytest.raises(SbatchReddi) as h:
        isi_gonder(bag, p, [])
    assert "Invalid account" in h.value.ozgun and "hesap" in str(h.value)
    truba.sbatch_hatasi, truba.sbatch_sessiz = None, True
    with pytest.raises(GonderimBelirsiz):
        isi_gonder(bag, p, ["x.slurm"])


def test_paket_denetimi():
    with pytest.raises(GecersizGirdi):
        Paket("p", True, [("a", b""), ("a", b"")], "a").denetle()
    with pytest.raises(GecersizGirdi):
        Paket("../p", False, [], "a").denetle()


def test_cikti_yolu(bag):
    assert cikti_yolu_bul(bag, Is("1000600", "cicek", "", "RUNNING", "", "")) == G + "/egitim-1000567.out"
    assert cikti_yolu_bul(bag, Is("1000567", "egitim", "", "COMPLETED", "", "", klasor=G)) == G + "/egitim-1000567.out"
    assert cikti_yolu_bul(bag, Is("1", "yok", "", "COMPLETED", "", "", klasor=G)) is None
    assert cikti_yolu_bul(bag, Is("1", "gizli", "", "COMPLETED", "", "", klasor="/arf/scratch/baskasi")) is None


def test_kopma(bag, truba):
    truba.baglantilari_kopar()
    import time
    time.sleep(0.3)
    assert not bag.acik_mi()
    with pytest.raises(ssh.BaglantiKoptu):
        bag.calistir("whoami")
    with pytest.raises(ssh.BaglantiKoptu):
        bag.listele(G)


def test_iptal(bag, truba):
    from panel import betik
    assert bag.calistir(betik.k_iptal("1000601")).cikis == 0
    assert "1000601" not in [i.no for i in squeue_oku(bag.calistir(betik.k_kuyruk("kullanici")).stdout)]


def test_otomatik_anahtar_kabulu_yok():
    from pathlib import Path
    for f in Path(ssh.__file__).parent.rglob("*.py"):
        assert "AutoAddPolicy" not in f.read_text(encoding="utf-8")
