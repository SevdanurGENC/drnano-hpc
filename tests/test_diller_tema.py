"""Türkçe/İngilizce metinler, açık/koyu renkler ve dil değişiminin oturumu bozmaması."""
import ast
import re

import pytest
from conftest import KOK
from test_arayuz import bagli, bitir, git, sorgu_bitir, temiz, tikla, tum_yazi, uygulama  # noqa: F401

from panel import arayuz as a, betik, dil, rehber_verisi as r, sabitler as sb
from panel.sablonlar import SABLONLAR, sablon_kodu
from panel.sayfalar.takip_paneli import RENK

TR, EN = dil.metinler("tr"), dil.metinler("en")


def test_ayni_anahtarlar_ve_yer_tutucular():
    assert set(TR) == set(EN)
    for k in TR:
        assert sorted(set(re.findall(r"\{\w*\}", TR[k]))) == sorted(set(re.findall(r"\{\w*\}", EN[k]))), k
        assert TR[k].strip() and EN[k].strip(), k


def test_ingilizcede_turkce_kalmamis():
    for k, v in EN.items():
        assert not re.search("[çğışüöÇĞŞÖİ]", v.replace("TÜBİTAK ULAKBİM", "")), (k, v)


def test_koddaki_anahtarlar_var():
    for f in [KOK / "app.py", *(KOK / "panel").rglob("*.py")]:
        for k in re.findall(r"""\bT\(['"]([\w.\-]+[\w\-])['"]""", f.read_text(encoding="utf-8")):
            assert k in TR, (f.name, k)


def test_kodda_gomulu_turkce_metin_yok():
    """Arayüz dosyalarında T() dışında Türkçe cümle bulunmamalı (açıklama ve docstring hariç)."""
    for f in (KOK / "panel" / "sayfalar").glob("*.py"):
        agac = ast.parse(f.read_text(encoding="utf-8"))
        belge = {id(x.body[0].value) for x in ast.walk(agac) if isinstance(x, (ast.Module, ast.FunctionDef, ast.ClassDef))
                 and x.body and isinstance(x.body[0], ast.Expr)}
        for x in ast.walk(agac):
            if isinstance(x, ast.Constant) and isinstance(x.value, str) and id(x) not in belge:
                assert not re.search("[çğıöşüÇĞİÖŞÜ]", x.value), (f.name, x.lineno, x.value)


@pytest.mark.parametrize("d", ["tr", "en"])
def test_her_tablo_iki_dilde_tam(d):
    dil.sec(d)
    metinler = [r.komut_metni(k, x) for k in r.KOMUTLAR for x in ("baslik", "ne", "beklenen")]
    metinler += [x for cift in r.sozluk() + r.hatalar() for x in cift]
    metinler += [dil.T(k.ozet) for k in sb.KUYRUKLAR.values()] + [dil.T(m) for m in sb.MODULLER.values()]
    metinler += [dil.T(f"sure.{s}") for s in list(sb.SURELER) + ["ozel"]]
    metinler += [x for _, x in betik.betik_satirlari(betik.IsAyari("a", "akya-cuda", 10, 1, 600, sb.GPU_MODUL, "k.py", "u"))]
    assert not [m for m in metinler if "⟦" in m]
    for s in SABLONLAR:
        ast.parse(sablon_kodu(s))


def test_sablonlar_iki_dilde_ayni_is():
    for s in SABLONLAR:
        dil.sec("tr")
        t = ast.parse(sablon_kodu(s))
        dil.sec("en")
        assert [type(x) for x in ast.walk(t) if isinstance(x, ast.stmt)] == [
            type(x) for x in ast.walk(ast.parse(sablon_kodu(s))) if isinstance(x, ast.stmt)]
        assert not re.search("[çğıöşüÇĞİÖŞÜ]", sablon_kodu(s))


@pytest.mark.parametrize("d", ["tr", "en"])
@pytest.mark.parametrize("sayfa", a.SAYFALAR)
@pytest.mark.parametrize("bagli_mi", [True, False])
def test_sayfalar_iki_dilde(request, d, sayfa, bagli_mi):
    at = request.getfixturevalue("bagli") if bagli_mi else uygulama()
    sorgu_bitir(at.radio(key="dil").set_value(d).run())
    git(at, sayfa)
    etiketler = [str(getattr(w, "label", "")) for w in [*at.button, *at.radio, *at.selectbox, *at.text_input, *at.checkbox, *at.expander]]
    hepsi = tum_yazi(at) + " ".join(etiketler) + at.title[0].value
    assert "⟦" not in hepsi and not at.exception
    assert ("What is this page for?" in hepsi) == (d == "en")
    if d == "en":
        ham = re.sub(r"TÜBİTAK ULAKBİM|Türkçe|TÜRKÇE", "", hepsi)
        assert not re.search("[ğışĞİŞ]", ham), re.findall(".{20}[ğışĞİŞ].{20}", ham)


def test_dil_hatirlanir():
    at = uygulama()
    assert at.radio(key="dil").value == "tr"
    temiz(at.radio(key="dil").set_value("en").run())
    assert "Not connected" in tum_yazi(at)
    assert uygulama().radio(key="dil").value == "en"


def test_dil_degisince_baglanti_kod_ve_is_korunur(bagli, truba):  # noqa: F811
    at = git(bagli, a.YENI)
    b = at.session_state["baglanti"]
    at.radio(key="yi_kaynak").set_value("yapistir").run()
    at.text_area(key="yi_kod").set_value("print('merhaba')").run()
    at.text_input(key="yi_ad").set_value("denemem").run()
    at.selectbox(key="yi_kuyruk").set_value("barbun-cuda").run()
    at.selectbox(key="yi_sure").set_value("2sa").run()
    for d in ("en", "tr", "en"):
        temiz(at.radio(key="dil").set_value(d).run())
        assert at.session_state["baglanti"] is b and b.acik_mi() and truba.gonderilen == []
        assert at.text_area(key="yi_kod").value == "print('merhaba')" and at.text_input(key="yi_ad").value == "denemem"
        assert at.selectbox(key="yi_kuyruk").value == "barbun-cuda" and at.selectbox(key="yi_sure").value == "2sa"
        assert at.radio(key="yi_kaynak").value == "yapistir" and at.number_input(key="yi_cekirdek_barbun-cuda").value == 20
    tikla(at, "gonder")
    assert len(truba.gonderilen) == 1 and at.title[0].value == "📋 My Jobs" and "● Queued" in tum_yazi(at)
    for d in ("tr", "en", "tr"):
        sorgu_bitir(at.radio(key="dil").set_value(d).run())
    git(at, a.YENI)
    assert len(truba.gonderilen) == 1 and "zaten gönderdiniz" in tum_yazi(at)


def test_gonderim_surerken_dil_degisse_de_tek_is(bagli, truba):  # noqa: F811
    at = git(bagli, a.YENI)
    temiz(at.button(key="gonder").click().run())
    temiz(at.radio(key="dil").set_value("en").run())
    bitir(at)
    assert len(truba.gonderilen) == 1


# ---- renkler
def _parlaklik(h):
    k = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    k = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in k]
    return .2126 * k[0] + .7152 * k[1] + .0722 * k[2]


def karsitlik(x, y):
    x, y = sorted((_parlaklik(x), _parlaklik(y)), reverse=True)
    return (x + .05) / (y + .05)


def _tema(ad):
    bolum = (KOK / ".streamlit/config.toml").read_text(encoding="utf-8").split(f"[theme.{ad}]")[1].split("\n[")[0]
    return dict(re.findall(r'(\w+) = "(#\w{6})"', bolum))


@pytest.mark.parametrize("ad", ["light", "dark"])
def test_tema_karsitligi(ad):
    t = _tema(ad)
    assert karsitlik(t["textColor"], t["backgroundColor"]) >= 7 and karsitlik(t["textColor"], t["secondaryBackgroundColor"]) >= 7
    assert karsitlik("#FFFFFF", t["primaryColor"]) >= 4.5                  # ana düğme yazısı
    assert karsitlik(t["primaryColor"], t["backgroundColor"]) >= 3         # düğme, çubuk ve çizgiler


def test_asama_kutulari_karsitligi():
    for zemin, yazi, _ in RENK.values():
        assert zemin == "transparent" and yazi == "inherit" or karsitlik(zemin, yazi) >= 4.5
