"""Her sayfa, bağlıyken ve değilken, Streamlit AppTest ile çalıştırılır."""
import time

import pytest
from conftest import KOK
from sahte_truba import PAROLA
from streamlit.testing.v1 import AppTest
from test_ssh import baglan

from panel import arayuz as a
from panel import ssh_istemci as ssh


def uygulama():
    return AppTest.from_file(str(KOK / "app.py"), default_timeout=40).run()


def temiz(at):
    assert not at.exception, [e.value for e in at.exception]
    assert not [e.value for e in at.error if "Beklenmeyen" in e.value]
    return at


def bitir(at, sure=20):
    """Arka plan görevi bitene kadar sayfayı yeniden çalıştırır."""
    son = time.monotonic() + sure
    while "gorev" in at.session_state and time.monotonic() < son:
        at.session_state["gorev"].bekle(0.5)
        at.run()
    assert "gorev" not in at.session_state
    return sorgu_bitir(temiz(at))


def giris(at, parola):
    at.text_input(key="bag_kullanici").set_value("kullanici")
    at.text_input(key="bag_parola").set_value(parola)
    return temiz(next(b for b in at.button if b.label == "Bağlan").click().run())


def tikla(at, key):
    return bitir(temiz(at.button(key=key).click().run()))


def git(at, sayfa):
    at.sidebar.radio(key="sayfa").set_value(sayfa).run()
    return sorgu_bitir(temiz(at))


def sorgu_bitir(at):
    son = time.monotonic() + 20
    while "is_sorgu" in at.session_state and time.monotonic() < son:
        at.session_state["is_sorgu"].bekle(0.5)
        at.run()
    assert "is_sorgu" not in at.session_state
    return temiz(at)


def tum_yazi(at):
    return " ".join(str(x.value) for t in ("markdown", "caption", "info", "warning", "error", "success", "code") for x in at.get(t))


@pytest.fixture
def bagli(truba):
    b = baglan(truba)
    at = AppTest.from_file(str(KOK / "app.py"), default_timeout=40)
    at.session_state["baglanti"] = b
    temiz(at.run())
    yield at
    b.kapat()


@pytest.mark.parametrize("sayfa", a.SAYFALAR)
def test_bagli_degilken(sayfa):
    at = git(temiz(uygulama()), sayfa)
    assert at.title and "ne işe yarar" in tum_yazi(at) and "Bağlı değil" in tum_yazi(at)


@pytest.mark.parametrize("sayfa", a.SAYFALAR)
def test_bagliyken(bagli, sayfa):
    at = git(bagli, sayfa)
    assert at.title and "Bağlı:" in tum_yazi(at) and not at.error


def test_baglanma_akisi(truba, monkeypatch):
    monkeypatch.setenv("PANEL_TEST_SUNUCU", f"127.0.0.1:{truba.port}")
    at = uygulama()
    giris(at, PAROLA)
    assert truba.parola_denemeleri == [] and truba.anahtar.fingerprint in tum_yazi(at)
    assert PAROLA not in tum_yazi(at)
    temiz(at.button(key="onayla").click().run())
    assert "Bağlısınız" in tum_yazi(at) and truba.parola_denemeleri == [PAROLA]
    # Parola oturum belleğinde de kalmaz.
    assert PAROLA not in repr(at.session_state)
    temiz(at.button(key="kes").click().run())
    assert "Bağlı değil" in tum_yazi(at)


def test_onay_beklerken_sayfadan_cikinca_parola_silinir(truba, monkeypatch):
    monkeypatch.setenv("PANEL_TEST_SUNUCU", f"127.0.0.1:{truba.port}")
    at = uygulama()
    giris(at, PAROLA)
    assert "bekleyen" in at.session_state
    git(at, a.REHBER)
    assert "bekleyen" not in at.session_state


def test_yanlis_parola_mesaji(truba, monkeypatch):
    monkeypatch.setenv("PANEL_TEST_SUNUCU", f"127.0.0.1:{truba.port}")
    at = uygulama()
    giris(at, "yanlis-GIZLI")
    temiz(at.button(key="onayla").click().run())
    assert "Art arda denemeyin" in at.error[0].value and "GIZLI" not in tum_yazi(at)
    assert at.text_input(key="bag_parola").value == ""


def test_degisen_anahtar_ekrani(truba, monkeypatch, tmp_path):
    import paramiko
    monkeypatch.setenv("PANEL_TEST_SUNUCU", f"127.0.0.1:{truba.port}")
    k = paramiko.ECDSAKey.generate()
    (tmp_path / "known_hosts").write_text(f"[127.0.0.1]:{truba.port} {k.get_name()} {k.get_base64()}\n")
    at = uygulama()
    giris(at, PAROLA)
    assert "FARKLI" in at.error[0].value and "onayla" not in [b.key for b in at.button] and truba.parola_denemeleri == []


def test_is_gonder_ve_iki_kez_gonderme(bagli, truba):
    at = git(bagli, a.YENI)
    assert at.selectbox(key="yi_klasor").value == "ornek-proje" and "#SBATCH --gres=gpu:1" in tum_yazi(at)
    tikla(at, "gonder")
    assert [g[0] for g in truba.gonderilen] == ["1010001"] and "1010001" in tum_yazi(at)
    assert at.title[0].value == "📋 İşlerim"                    # takip ekranı kendiliğinden açıldı
    temiz(at.run())
    assert len(truba.gonderilen) == 1
    git(at, a.YENI)
    assert at.button(key="gonder").disabled and "zaten gönderdiniz" in tum_yazi(at)
    # Bilerek tekrar: önce kutu, sonra üzerine yazma onayı gerekir.
    next(c for c in at.checkbox if "bir kez daha" in c.label).check().run()
    tikla(at, "gonder")
    assert len(truba.gonderilen) == 1 and "üzerine yazılacak" in tum_yazi(at)
    tikla(at, "uzerine_gonder")
    assert len(truba.gonderilen) == 2


def test_gonderilirken_dugme_kapali(bagli, truba):
    truba.yazma_takil = True
    at = git(bagli, a.YENI)
    temiz(at.button(key="gonder").click().run())
    assert at.button(key="gonder").disabled and "gönderiliyor" in tum_yazi(at)
    temiz(at.button(key="gorev_durdur").click().run())
    bitir(at)
    assert truba.gonderilen == [] and "Siz durdurdunuz" in tum_yazi(at) and not at.button(key="gonder").disabled


def test_kuyruk_degisince_varsayilanlar(bagli):
    at = git(bagli, a.YENI)
    at.selectbox(key="yi_kuyruk").set_value("barbun-cuda").run()
    assert "#SBATCH -c 20" in tum_yazi(temiz(at))
    at.number_input(key="yi_gpu_barbun-cuda").set_value(2).run()
    assert "#SBATCH -c 40" in tum_yazi(temiz(at))
    at.selectbox(key="yi_sure").set_value("3gun").run()
    at.selectbox(key="yi_kuyruk").set_value("debug").run()
    assert "#SBATCH --time=00:30:00" in tum_yazi(temiz(at)) and "doğrulanmadı" in tum_yazi(at)
    at.selectbox(key="yi_kuyruk").set_value("orfoz").run()
    y = tum_yazi(temiz(at))
    assert "gres" not in y and "#SBATCH -c 112" in y and "cpu-2024.0" in y


def test_yapistirilan_kod_sayfa_degisince_kaybolmaz(bagli, truba):
    at = git(bagli, a.YENI)
    at.radio(key="yi_kaynak").set_value("yapistir").run()
    assert at.button(key="gonder").disabled
    at.text_area(key="yi_kod").set_value("import torch\nplt.show()").run()
    at.text_input(key="yi_ad").set_value("torch").run()
    assert "savefig" in tum_yazi(at) and "python -u torch_kod.py" in tum_yazi(at)
    git(at, a.REHBER)
    git(at, a.YENI)
    assert at.text_area(key="yi_kod").value.startswith("import torch") and at.text_input(key="yi_ad").value == "torch"
    at.text_input(key="yi_ad").set_value("kötü ad").run()
    assert at.button(key="gonder").disabled and "İş adında" in at.error[0].value


def test_sbatch_reddi(bagli, truba):
    truba.sbatch_hatasi = "sbatch: error: Batch job submission failed: Invalid account or account/partition combination specified"
    at = git(bagli, a.YENI)
    tikla(at, "gonder")
    assert "hesap adını" in at.error[0].value and "Invalid account" in tum_yazi(at)


def test_isler_gonderilme_saati(bagli):
    at = bagli
    git(at, "isler")
    sorgu_bitir(at)
    yazi = tum_yazi(at)
    assert "Gönderildi: 2026-12-31 21:00:00" in yazi.replace("\\", "")       # bekleyen
    assert "Gönderildi: 2026-12-31 07:00:00" in yazi.replace("\\", "")       # biten


def test_isler_cikti_ve_iptal(bagli, truba):
    at = git(bagli, a.ISLER)
    y = tum_yazi(at)
    assert all(x in y for x in ("Çalışıyor", "Sırada", "Bitti", "Süresi doldu", "İptal edildi"))
    tikla(at, "cikti_1000567")
    assert "En iyi doğruluk" in tum_yazi(at)
    temiz(at.button(key="iptal_1000601").click().run())
    assert truba.iptaller == []
    temiz(at.button(key="iptal_hayir_1000601").click().run())
    temiz(at.button(key="iptal_1000601").click().run())
    tikla(at, "iptal_evet_1000601")
    assert truba.iptaller == ["1000601"] and "iptal_1000601" not in [b.key for b in at.button]


def test_isler_sik_sorgulanmaz(bagli, truba):
    at = git(bagli, a.ISLER)
    n = len(truba.komutlar)
    at.button(key="yenile").click().run()
    assert len(truba.komutlar) == n and "Az önce" in tum_yazi(at)
    temiz(at.toggle(key="is_otomatik").set_value(True).run())
    assert len(truba.komutlar) == n


def test_sacct_yoksa(bagli, truba):
    truba.sacct_var = False
    at = git(bagli, a.ISLER)
    assert "geçmiş iş listesini vermedi" in tum_yazi(at) and "Çalışıyor" in tum_yazi(at)


def test_dosyalar(bagli, truba, tmp_path):
    at = git(bagli, a.DOSYALAR)
    assert at.button(key="ust").disabled
    temiz(at.button(key="oge_ornek-proje").click().run())
    temiz(at.button(key="oge_egitim.py").click().run())
    tikla(at, "goster")
    assert "print('merhaba')" in tum_yazi(at)
    tikla(at, "indir")
    assert (tmp_path / "indirilen/egitim.py").exists() and "İndirildi" in tum_yazi(at)
    temiz(at.button(key="oge_sonuc.png").click().run())
    tikla(at, "goster")
    assert at.session_state["goruntulenen"]["resim"].startswith(b"\x89PNG")
    assert at.button(key="sil").disabled
    next(c for c in at.checkbox if "kalıcı" in c.label).check().run()
    temiz(at.button(key="sil").click().run())
    assert not (truba.kok / "arf/scratch/kullanici/ornek-proje/sonuc.png").exists() and "silindi" in tum_yazi(at)
    temiz(at.button(key="ust").click().run())
    at.button(key="oge_kacak").click().run()
    tikla(at, "goster")
    assert "dışına çıkıyor" in at.error[0].value


def test_takilan_indirme_ekrani_kilitlemez(bagli, truba, monkeypatch):
    monkeypatch.setattr(ssh, "DURMA_SURESI", 2.0)
    at = git(bagli, a.DOSYALAR)
    at.button(key="oge_ornek-proje").click().run()
    at.button(key="oge_en_iyi_model.pth").click().run()
    truba.takil_bayt = 0
    t = time.monotonic()
    temiz(at.button(key="indir").click().run())
    git(at, a.REHBER)                                     # indirme takılıyken gezinmek mümkün
    assert time.monotonic() - t < 2 and "indiriliyor" in tum_yazi(at)
    bitir(at)
    assert "hiç veri gelmedi" in at.error[0].value and "mssfix 1200" in [c.value for c in at.code]
    temiz(at.button(key="gorev_mesaj_kapat").click().run())
    assert not at.error


def test_baglanti_testi_dugmesi(bagli, truba, monkeypatch):
    (truba.kok / "arf/scratch/kullanici/ornek-proje/buyuk.bin").write_bytes(b"x" * 2_000_000)
    tikla(bagli, "test")
    assert "1,0 KB okuma" in tum_yazi(bagli) and "küçük komut" in tum_yazi(bagli).lower()
    monkeypatch.setattr(ssh, "DURMA_SURESI", 1.0)
    truba.takil_bayt = 2048
    tikla(bagli, "test")
    assert "kesin söylenemez" in tum_yazi(bagli) and "mssfix 1200" in [c.value for c in bagli.code]


def test_kullanici_adi_bos_baslar_ve_hatirlanir(truba, monkeypatch, tmp_path):
    monkeypatch.setenv("PANEL_TEST_SUNUCU", f"127.0.0.1:{truba.port}")
    at = uygulama()
    assert at.text_input(key="bag_kullanici").value == "" and "VPN bağlanmıyorsa" in " ".join(e.label for e in at.expander)
    at.text_input(key="bag_parola").set_value(PAROLA)
    temiz(next(b for b in at.button if b.label == "Bağlan").click().run())
    assert "Kullanıcı adınızı" in tum_yazi(at) and truba.parola_denemeleri == []
    giris(at, PAROLA)
    temiz(at.button(key="onayla").click().run())
    ham = (tmp_path / "veri/ayarlar.json").read_text(encoding="utf-8")
    assert "kullanici" in ham and PAROLA not in ham
    assert uygulama().text_input(key="bag_kullanici").value == "kullanici"


def test_rehber_ara_ve_calistir(bagli, truba):
    at = git(bagli, a.REHBER)
    at.text_input(key="rehber_ara").set_value("ben kimim").run()
    temiz(at.button(key="cal_whoami").click().run())
    assert truba.komutlar[-1] == "whoami" and "kullanici" in [c.value for c in at.code]


def test_baglanti_kopunca(bagli, truba):
    truba.baglantilari_kopar()
    time.sleep(0.3)
    at = git(bagli, a.ISLER)
    assert "Bağlı değil" in tum_yazi(at) and "önce TRUBA'ya bağlanın" in tum_yazi(at)


def test_hazirlanan_sablon_duzenlenebilir():
    at = git(uygulama(), a.YENI)
    temiz(at.button(key="sablon_kopyala").click().run())
    assert "GPU TESTİ" in at.text_area(key="yi_kod").value
