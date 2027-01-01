"""Kayıtlı bağlantılar ve isteğe bağlı parola kasası."""
import pytest
from sahte_truba import PAROLA
from test_arayuz import giris, temiz, tum_yazi, uygulama

from panel import baglantilar as b, kasa


@pytest.fixture
def sahte_kasa(monkeypatch):
    d = {}
    monkeypatch.setattr(kasa, "var", lambda: True)
    monkeypatch.setattr(kasa, "yaz", lambda s, p, k, x: d.__setitem__((s, p, k), x) or True)
    monkeypatch.setattr(kasa, "oku", lambda s, p, k: d.get((s, p, k)))
    monkeypatch.setattr(kasa, "sil", lambda s, p, k: d.pop((s, p, k), None) is None or True)
    return d


@pytest.fixture
def demo(truba, monkeypatch):
    monkeypatch.setenv("PANEL_TEST_SUNUCU", f"127.0.0.1:{truba.port}")
    return truba


def dosyalarda_yok(tmp_path, parola):
    for f in (tmp_path / "veri").rglob("*"):
        assert not f.is_file() or parola.encode() not in f.read_bytes(), f


def ilk_baglanti(hatirla, parola=PAROLA):
    at = uygulama()
    if hatirla:
        at.checkbox(key="bag_hatirla").set_value(True)
    at.text_input(key="bag_ad").set_value("Okul")
    giris(at, parola)
    return temiz(at.button(key="onayla").click().run())


def test_parolasiz_kayit_secilir(demo, tmp_path, sahte_kasa):
    at = ilk_baglanti(False)
    assert "Parola saklanmadı" in tum_yazi(at) and not sahte_kasa
    assert [k.ad for k in b.oku()] == ["Okul"]
    dosyalarda_yok(tmp_path, PAROLA)
    at = uygulama()
    at.text_input(key="bag_kullanici").set_value("baska").run()
    temiz(at.button(key="kayitli_0").click().run())
    assert at.text_input(key="bag_kullanici").value == "kullanici" and "seçildi" in tum_yazi(at)


def test_parola_ile_tek_tik_unut_sil(demo, tmp_path, sahte_kasa):
    at = ilk_baglanti(True)
    assert list(sahte_kasa.values()) == [PAROLA]
    assert PAROLA not in repr(at.session_state)
    dosyalarda_yok(tmp_path, PAROLA)
    at = uygulama()
    assert PAROLA not in tum_yazi(at)
    temiz(at.button(key="kayitli_0").click().run())
    assert "Bağlısınız" in tum_yazi(at) and PAROLA not in repr(at.session_state)
    temiz(at.button(key="kes").click().run())
    temiz(at.button(key="unut_0").click().run())
    assert not sahte_kasa and len(b.oku()) == 1
    temiz(at.button(key="sil_0").click().run())
    assert b.oku() == []


def test_yanlis_parola_kaydedilmez(demo, sahte_kasa):
    ilk_baglanti(True, "yanlis")
    assert not sahte_kasa and b.oku() == []


def test_kayitli_parola_reddedilirse_silinir(demo, sahte_kasa):
    ilk_baglanti(True)
    for k in sahte_kasa:
        sahte_kasa[k] = "eski-parola"
    n = len(demo.parola_denemeleri)
    at = uygulama()
    temiz(at.button(key="kayitli_0").click().run())
    assert len(demo.parola_denemeleri) == n + 1 and not sahte_kasa
    assert "Kayıtlı parola silindi" in at.error[0].value and len(b.oku()) == 1


def test_kayit_istenmezse(demo, sahte_kasa):
    at = uygulama()
    at.checkbox(key="bag_kaydet").set_value(False)
    giris(at, PAROLA)
    temiz(at.button(key="onayla").click().run())
    assert b.oku() == [] and not sahte_kasa


def test_dosya_bozuksa_ve_ayni_kayit(tmp_path):
    assert b.ekle(b.Kayit("A", "s", 22, "u")) and b.ekle(b.Kayit("", "s", 22, "u")) and b.ekle(b.Kayit("B", "t", 22, "u"))
    assert [k.ad for k in b.oku()] == ["A", "B"]
    (tmp_path / "veri/baglantilar.json").write_text('[1, {"ad": "x"}]')
    assert b.oku() == []


def test_windows_disinda_kasa_kapali(demo, monkeypatch):
    monkeypatch.setattr(kasa.sys, "platform", "linux")
    assert not kasa.yaz("s", 22, "u", "x") and kasa.oku("s", 22, "u") is None
    assert "bag_hatirla" not in [c.key for c in uygulama().checkbox]
