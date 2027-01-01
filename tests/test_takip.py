import json
import os
import time

import pytest
from conftest import KOK
from streamlit.testing.v1 import AppTest
from test_arayuz import bagli, bitir, git, sorgu_bitir, temiz, tikla, tum_yazi  # noqa: F401
from test_ssh import G, baglan

from panel import arayuz as a, takip as t
from panel.ayristirici import Is
from panel.sayfalar.takip_paneli import adimlar
from panel.ssh_istemci import Oge

K = t.Kayit("7", "x", G, 1000)


def is_(durum, gecen="0:00", **k):
    return Is("7", "x", "q", durum, gecen, "10:00", **k)


# ---- saf mantık
def test_asamalar():
    d = t.durum_belirle
    assert d(K, 1030, None, None, True).asama == t.GONDERILDI
    r = d(K, 1300, is_("PENDING", neden="Priority"), None, True)
    assert (r.asama, r.bekleme, r.tahmini, r.neden) == (t.SIRADA, 300, "", "Priority")
    r = d(K, 1300, is_("RUNNING", "2:00"), None, True)
    assert (r.asama, r.bekleme, r.calisma) == (t.CALISIYOR, 180, 120)
    g = dict(gecen="00:03:00", baslangic="2026-12-31 21:05:00", gonderim="2026-12-31 21:00:00")
    for durum, cikis, beklenen in (("COMPLETED", "0:0", t.BITTI), ("COMPLETED", "1:0", t.HATA), ("FAILED", "1:0", t.HATA),
                                   ("OUT_OF_MEMORY", "0:125", t.HATA), ("NODE_FAIL", "0:0", t.HATA), ("CANCELLED by 5", "0:0", t.IPTAL),
                                   ("TIMEOUT", "0:0", t.SURE), ("RUNNING", "0:0", t.BELIRSIZ)):
        r = d(K, 9999, None, is_(durum, cikis=cikis, **g), True)
        assert (r.asama, r.bekleme, r.calisma) == (beklenen, 300, 180)
    for var in (True, False):                # kayıt yoksa başarı varsayılmaz
        r = d(K, 9999, None, None, var)
        assert r.asama == t.BELIRSIZ and "söylenemez" in t.not_metni(r) and ("sacct" in t.not_metni(r)) != var


def test_serit():
    assert [x[1] for x in adimlar(t.Durum(t.SIRADA))] == ["tamam", "simdi", "bekliyor", "bekliyor"]
    assert adimlar(t.Durum(t.BITTI, True))[3] == ("Bitti", "iyi")
    assert adimlar(t.Durum(t.SURE, True))[3] == ("Süre doldu", "kotu")
    assert adimlar(t.Durum(t.IPTAL, False))[2:] == [("Çalışıyor", "bekliyor"), ("İptal edildi", "notr")]


def test_tur_bul():
    assert t.tur_bul("Epoch 1/8\nEpoch 3/8 loss 0.2") == (3, 8)
    assert t.tur_bul("Tur 2/5  kayıp") == (2, 5) and t.tur_bul("epoch: [4/10]") == (4, 10)
    for m in ("", "loss 3/8", "Epoch 3", "Epoch 9/8", "Tur 10  kayıp 0.4", "Epoch 1/0"):
        assert t.tur_bul(m) is None


def test_sureler():
    assert t.sure_saniye("12:31") == 751 and t.sure_saniye("1-02:03:04") == 93784 and t.sure_saniye("UNLIMITED") is None
    assert t.sure_anlat(45) == "45 saniye" and t.sure_anlat(3900) == "1 saat 5 dakika" and t.sure_anlat(None) == "bilinmiyor"
    assert t.epoka_cevir("2027-01-01 10:00:00", 5000, "2027-01-01 10:10:00") == 4400
    assert t.epoka_cevir("", 5000, "2027-01-01 10:10:00") is None


def test_yeni_dosyalar():
    o = [Oge("eski.png", "dosya", 1, 999), Oge("a.png", "dosya", 1, 1001), Oge("x-7.out", "dosya", 1, 1005), Oge("kod.py", "dosya", 1, 1001),
         Oge("x.slurm", "dosya", 1, 1001), Oge("sonuclar", "klasor", 0, 1002)]
    assert [x.ad for x in t.yeni_dosyalar(o, 1000)] == ["x-7.out", "sonuclar", "a.png"]


def test_kayit_dosyasi(tmp_path):
    assert t.kayitlar() == []
    t.ekle(K)
    t.ekle(t.Kayit("8", "y", "/arf/scratch/baskasi/p", 5))
    ham = json.loads((tmp_path / "veri/takip.json").read_text(encoding="utf-8"))
    assert all(set(x) == {"no", "ad", "klasor", "zaman"} for x in ham)
    assert [k.no for k in t.kayitlar()] == ["8", "7"] and [k.no for k in t.kayitlar("kullanici")] == ["7"]
    t.birak("8")
    assert t.kayitlar() == [K]
    (tmp_path / "veri/takip.json").write_text('[{"no":"1; rm","ad":"x","klasor":"/arf/x","zaman":1}, 5, {"no":"9","ad":"z","klasor":"/etc","zaman":1}]')
    assert t.kayitlar() == []
    (tmp_path / "veri/takip.json").write_text("{bozuk")
    assert t.kayitlar() == []


# ---- arayüz + sahte sunucu
NO = "1010001"


@pytest.fixture
def gonderilmis(bagli, truba):  # noqa: F811
    at = git(bagli, a.YENI)
    tikla(at, "gonder")
    assert at.title[0].value == "📋 İşlerim"
    return at


def yenile(at):
    """10 saniyelik koruma beklenmeden yeniden sorgular."""
    at.session_state["is_verisi"]["zaman"] -= 60
    temiz(at.button(key="yenile").click().run())
    return sorgu_bitir(at)


def cikti_yaz(truba, metin, ek=None):
    k = truba.kok / "arf/scratch/kullanici/ornek-proje"
    (k / f"gpu-testi-{NO}.out").write_text(metin, encoding="utf-8")
    for ad, veri in (ek or {}).items():
        (k / ad).write_bytes(veri)
        os.utime(k / ad, (time.time() + 1, time.time() + 1))


def metrikler(at):
    return {m.label: m.value for m in at.metric}


def test_tum_asamalar_basarili(gonderilmis, truba, tmp_path):
    at = gonderilmis
    y = tum_yazi(at)
    assert "● Sırada" in y and "sırada bekliyor" in y and "Sizden önce sırada bekleyen" in y and "Son kontrol" in y
    assert metrikler(at)["Tahmini başlangıç"] == "henüz hesaplanmadı" and at.toggle(key="is_otomatik").value is True
    truba.isler[NO] = {"kuyruk": "PENDING", "neden": "Resources", "baslangic": "2027-01-02T08:30:00"}
    yenile(at)
    assert metrikler(at)["Tahmini başlangıç"] == "01/02 08:30" and "boşalması bekleniyor" in tum_yazi(at)
    truba.isler[NO] = {"kuyruk": "RUNNING", "gecen": "2:00"}
    cikti_yaz(truba, "basladi\n")
    yenile(at)
    y = tum_yazi(at)
    assert "● Çalışıyor" in y and "yüzde gösterilemiyor" in y and "basladi" in y and metrikler(at)["Çalışma süresi"] == "2 dakika"
    cikti_yaz(truba, "Epoch 3/8 loss 0.4\n")
    yenile(at)
    assert "yüzde gösterilemiyor" not in tum_yazi(at) and "Epoch 3/8" in tum_yazi(at)
    png = (truba.kok / "arf/scratch/kullanici/ornek-proje/sonuc.png").read_bytes()
    cikti_yaz(truba, "TEST BAŞARILI\n", {"sonuc-yeni.png": png})
    truba.isler[NO] = {"son": "COMPLETED"}
    yenile(at)
    y = tum_yazi(at)
    assert "✓ Bitti" in y and "hatasız tamamlandı" in y and "sonuc-yeni.png" in y and at.toggle(key="is_otomatik").value is False
    assert "tk_in_resnet18-f37072fd.pth" not in [b.key for b in at.button]        # eski dosya listelenmez
    tikla(at, "tk_on_sonuc-yeni.png")
    assert at.session_state["takip_onizleme"][1] == png
    tikla(at, "tk_in_sonuc-yeni.png")
    assert (tmp_path / "indirilen/sonuc-yeni.png").read_bytes() == png and "İndirildi" in tum_yazi(at)


@pytest.mark.parametrize("son,cikis,serit,metin", [
    ("FAILED", "1:0", "✕ Hata verdi", "hata vererek durdu"), ("TIMEOUT", "0:0", "✕ Süre doldu", "süre doldu"),
    ("CANCELLED by 1", "0:0", "■ İptal edildi", "iptal edildi")])
def test_basarisiz_sonlar(gonderilmis, truba, son, cikis, serit, metin):
    cikti_yaz(truba, "Traceback\nModuleNotFoundError: No module named 'pandas'\n")
    truba.isler[NO] = {"son": son, "cikis": cikis}
    y = tum_yazi(yenile(gonderilmis))
    assert serit in y and metin in y and "hatasız tamamlandı.  " not in y and "✓ Bitti" not in y
    if son == "FAILED":
        assert "pandas" in y and "çıkış kodu: 1" in y


def gec(at):
    """İş iki dakikadan önce gönderilmiş gibi yapar."""
    k = t.kayitlar()[0]
    t.ekle(t.Kayit(k.no, k.ad, k.klasor, k.zaman - 600))
    return yenile(at)


def test_sacct_yoksa_basari_varsayilmaz(gonderilmis, truba):
    truba.sacct_var = False
    truba.isler[NO] = {"yok": 1}
    cikti_yaz(truba, "TEST BAŞARILI\n")
    y = tum_yazi(gec(gonderilmis))
    assert "■ Sonuç bilinmiyor" in y and "sacct" in y and "söylenemez" in y and "✓ Bitti" not in y and "TEST BAŞARILI" in y


def test_sacct_yok_ama_slurm_hatirliyor(gonderilmis, truba):
    truba.sacct_var = False
    truba.isler[NO] = {"scontrol": "FAILED", "cikis": "1:0"}
    assert "✕ Hata verdi" in tum_yazi(gec(gonderilmis))


def test_kuyruk_okunamazsa_bitti_sanilmaz(gonderilmis, truba):
    truba.squeue_hatasi = "slurm_load_jobs error: Unable to contact slurm controller"
    y = tum_yazi(yenile(gonderilmis))
    assert "● Sırada" in y and "Kuyruk bilgisi alınamadı" in y and "✓ Bitti" not in y


def test_yeniden_baslatinca_surer(gonderilmis, truba):
    b = baglan(truba)
    at = AppTest.from_file(str(KOK / "app.py"), default_timeout=40)       # yeni oturum, eski bellek yok
    at.session_state["baglanti"] = b
    temiz(at.run())
    git(at, a.ISLER)
    assert NO in tum_yazi(at) and "● Sırada" in tum_yazi(at) and at.toggle(key="is_otomatik").value is True
    temiz(at.button(key="tk_birak").click().run())
    sorgu_bitir(at)
    assert t.kayitlar() == [] and "● Sırada" not in tum_yazi(at) and truba.iptaller == []
    b.kapat()


def test_disaridan_gonderilen_is_takip_edilebilir(bagli, truba):  # noqa: F811
    at = git(bagli, a.ISLER)
    temiz(at.button(key="takip_1000600").click().run())
    sorgu_bitir(at)
    assert "● Çalışıyor" in tum_yazi(at) and t.kayitlar()[0].no == "1000600" and t.kayitlar()[0].klasor == G
    beklenen = time.mktime(time.strptime("2026-12-31 20:00:00", "%Y-%m-%d %H:%M:%S"))
    assert abs(t.kayitlar()[0].zaman - beklenen) < 3


def test_otomatik_yenileme_60_saniyeden_sik_degil(gonderilmis, truba):
    at = gonderilmis
    n = len(truba.komutlar)
    for yas in (0, 30, 50):
        at.session_state["is_verisi"]["zaman"] = time.time() - yas
        sorgu_bitir(at.run())
    assert len(truba.komutlar) == n
    at.session_state["is_verisi"]["zaman"] = time.time() - 61
    sorgu_bitir(at.run())
    assert len(truba.komutlar) > n
