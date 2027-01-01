"""Takılan, yavaşlayan ve yarıda kesilen aktarımlar."""
import io
import threading
import time

import pytest
from sahte_truba import DonanAg
from test_ssh import G, baglan

from panel import baglanti_testi, ssh_istemci as ssh
from panel.gonderim import Paket, isi_gonder
from panel.gorev import Gorev

BUYUK = bytes(range(256)) * 8192        # 2 MB


@pytest.fixture(autouse=True)
def kisa_bekleme(monkeypatch):
    monkeypatch.setattr(ssh, "DURMA_SURESI", 1.0)
    monkeypatch.setattr(ssh, "AKTARIM_BEKLE", 0.3)


@pytest.fixture
def bag(truba):
    (truba.kok / "arf/scratch/kullanici/ornek-proje/buyuk.bin").write_bytes(BUYUK)
    b = baglan(truba)
    yield b
    truba.serbest.set()
    b.kapat()


def test_sifir_baytta_takilan_indirme_bekletmez(bag, truba, tmp_path):
    truba.takil_bayt = 0
    t = time.monotonic()
    with pytest.raises(ssh.AktarimTakildi, match="hiç veri gelmedi.*kesin"):
        bag.indir(G + "/buyuk.bin", tmp_path / "i")
    assert time.monotonic() - t < 8
    assert bag.acik_mi() and bag.calistir("whoami").stdout == "kullanici\n"      # bağlantı hala kullanılabilir


def test_kaldigi_yerden_surer(bag, truba, tmp_path):
    truba.takil_bayt = 500_000
    with pytest.raises(ssh.AktarimTakildi, match="kaldığı yerden"):
        bag.indir(G + "/buyuk.bin", tmp_path / "i")
    yarim = next((tmp_path / "i").glob("*.part"))
    n = yarim.stat().st_size
    assert 400_000 < n <= 500_000
    truba.takil_bayt = None
    ilk = []
    hedef = bag.indir(G + "/buyuk.bin", tmp_path / "i", lambda a, b: ilk.append(a))
    assert ilk[0] == n and hedef.read_bytes() == BUYUK
    assert [f.name for f in (tmp_path / "i").iterdir()] == ["buyuk.bin"]


def test_dosya_degistiyse_bastan_baslar(bag, truba, tmp_path):
    truba.takil_bayt = 500_000
    with pytest.raises(ssh.AktarimTakildi):
        bag.indir(G + "/buyuk.bin", tmp_path / "i")
    truba.takil_bayt = None
    yeni = BUYUK[::-1] + b"x"
    (truba.kok / "arf/scratch/kullanici/ornek-proje/buyuk.bin").write_bytes(yeni)
    assert bag.indir(G + "/buyuk.bin", tmp_path / "i").read_bytes() == yeni


def test_iptal_takilma_suresini_beklemez(bag, truba, tmp_path, monkeypatch):
    monkeypatch.setattr(ssh, "DURMA_SURESI", 20.0)
    truba.takil_bayt = 100_000
    iptal = threading.Event()
    threading.Timer(0.5, iptal.set).start()
    t = time.monotonic()
    with pytest.raises(ssh.AktarimIptal, match="Siz durdurdunuz"):
        bag.indir(G + "/buyuk.bin", tmp_path / "i", iptal=iptal)
    assert time.monotonic() - t < 6 and bag.acik_mi()


def test_yukleme_takilirsa(bag, truba):
    truba.yazma_takil = True
    t = time.monotonic()
    with pytest.raises(ssh.AktarimTakildi):
        bag.yukle(G, "yeni.bin", io.BytesIO(BUYUK))
    assert time.monotonic() - t < 10
    assert not (truba.kok / "arf/scratch/kullanici/ornek-proje/yeni.bin").exists()


@pytest.mark.parametrize("yon", ["indir", "yukle"])
def test_ag_tamamen_donarsa(truba, tmp_path, yon):
    """TCP açık ama hiçbir şey geçmiyor: çağrı yine de sınırlı sürede döner, bağlantı kapatılır."""
    (truba.kok / "arf/scratch/kullanici/ornek-proje/buyuk.bin").write_bytes(BUYUK)
    ag = DonanAg(truba.port)
    try:
        truba.port, asil = ag.port, truba.port
        b = baglan(truba)
    finally:
        truba.port = asil

    def don(a, _):
        if a > 300_000:
            ag.don()
    t = time.monotonic()
    with pytest.raises((ssh.AktarimTakildi, ssh.BaglantiKoptu)):
        if yon == "indir":
            b.indir(G + "/buyuk.bin", tmp_path / "i", don)
        else:
            b.yukle(G, "yeni.bin", io.BytesIO(BUYUK), ilerleme=don)
    assert time.monotonic() - t < 25 and not b.acik_mi()


def test_tek_aktarim(bag, truba, tmp_path):
    truba.takil_bayt = 0
    g = Gorev("x", lambda g: bag.indir(G + "/buyuk.bin", tmp_path / "i", g.ilerle, g.iptal))
    time.sleep(0.4)
    with pytest.raises(ssh.SshHatasi, match="başka bir aktarım"):
        bag.oku(G + "/egitim.py", 10)
    assert bag.listele(G)[0]                  # listeleme aktarımı beklemez
    g.iptal.set()
    assert g.bekle(8) and isinstance(g.hata, ssh.AktarimIptal)
    truba.takil_bayt = None
    assert bag.oku(G + "/egitim.py", 5)[0] == b"print"


def test_parca_boyu(bag, truba, tmp_path):
    bag.oku(G + "/buyuk.bin", 100_000)
    assert max(truba.okumalar) <= 32768
    truba.okumalar.clear()
    bag.kucuk_parca = True
    assert bag.oku(G + "/buyuk.bin", 10_000)[0] == BUYUK[:10_000] and max(truba.okumalar) <= 1024


def test_gonderim_iptal_edilirse_sbatch_calismaz(bag, truba):
    truba.yazma_takil = True
    p = Paket("p", True, [("x.slurm", b"#!/bin/bash\n" * 9000)], "x.slurm")
    g = Gorev("x", lambda g: isi_gonder(bag, p, [], g))
    time.sleep(0.3)
    g.iptal.set()
    assert g.bekle(10) and isinstance(g.hata, ssh.AktarimIptal) and truba.gonderilen == []


def test_baglanti_testi(bag, truba):
    s = baglanti_testi.calistir(bag)
    assert s.basarili and [a.ad for a in s.adimlar] == ["Küçük komut", "Klasör listesi", "1,0 KB okuma", "64,0 KB okuma", "1,0 MB okuma"]
    truba.takil_bayt = 2048
    s = baglanti_testi.calistir(bag)
    assert not s.basarili and not s.adimlar[-1].tamam and s.adimlar[-1].ad == "64,0 KB okuma"
    assert "1,0 KB sorunsuz geldi, 64,0 KB gelirken takıldı" in s.ozet and "kesin söylenemez" in s.ozet
    truba.takil_bayt = 0
    assert "en küçük dosya okuması bile" in baglanti_testi.calistir(bag).ozet


def test_baglanti_testi_dosya_kucukse(bag, truba):
    (truba.kok / "arf/scratch/kullanici/ornek-proje/buyuk.bin").unlink()
    s = baglanti_testi.calistir(bag)
    assert s.basarili and "küçük" in s.ozet
