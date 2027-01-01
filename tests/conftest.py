import sys
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(KOK), str(KOK / "tests")]
sys.dont_write_bytecode = True


@pytest.fixture
def truba(tmp_path):
    from sahte_truba import SahteTruba, sahte_disk
    t = SahteTruba(sahte_disk(tmp_path / "disk"))
    yield t
    t.kapat()


@pytest.fixture(autouse=True)
def yalitim(tmp_path, monkeypatch):
    """Testler gerçek known_hosts ve İndirilenler klasörüne dokunmaz."""
    from panel import dil
    dil.sec("tr")
    monkeypatch.setenv("PANEL_VERI", str(tmp_path / "veri"))
    monkeypatch.setenv("PANEL_KNOWN_HOSTS", str(tmp_path / "known_hosts"))
    monkeypatch.setenv("PANEL_INDIRME", str(tmp_path / "indirilen"))


@pytest.fixture(autouse=True)
def ekrandan_kalkan_bilesenler(monkeypatch):
    """AppTest, st.rerun() öncesinden kalan bileşenleri ağaçta tutar (tarayıcı siler). Artık durumu olmayanları atlar."""
    from streamlit.testing.v1 import element_tree as e
    asil = e.get_widget_state

    def sec(dugum):
        try:
            return asil(dugum)
        except KeyError:
            return None

    monkeypatch.setattr(e, "get_widget_state", sec)
