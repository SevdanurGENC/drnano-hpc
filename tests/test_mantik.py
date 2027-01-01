import ast
import shlex

import pytest

from panel import ayristirici as ay, betik, dogrulama as d, rehber_verisi as r, sabitler as sb
from panel.sablonlar import SABLONLAR, sablon_kodu


def ayar(**k):
    v = dict(ad="deneme", kuyruk="akya-cuda", cekirdek=10, gpu=1, saniye=1800, modul=sb.GPU_MODUL,
             kod_dosyasi="kod.py", hesap="kullanici")
    v.update(k)
    return betik.IsAyari(**v)


def test_betik_calisan_ornekle_ayni_baslik():
    m = betik.betik_uret(ayar())
    for s in ("#SBATCH -p akya-cuda", "#SBATCH -A kullanici", "#SBATCH -J deneme", "#SBATCH -N 1", "#SBATCH -n 1", "#SBATCH -c 10",
              "#SBATCH --gres=gpu:1", "#SBATCH --time=00:30:00", "#SBATCH -o deneme-%j.out", "module purge",
              "module load apps/truba-ai/gpu-2024.0", "python -u kod.py"):
        assert s in m.split("\n")
    assert m.startswith("#!/bin/bash\n") and "\r" not in m


def test_her_satirin_aciklamasi_var():
    assert all(a for s, a in betik.betik_satirlari(ayar()) if s)


def test_orfoz_gpu_istemez():
    m = betik.betik_uret(ayar(kuyruk="orfoz", gpu=0, cekirdek=112, modul=sb.CPU_MODUL))
    assert "gres" not in m and "-c 112" in m


@pytest.mark.parametrize("k", [
    dict(gpu=0), dict(cekirdek=9), dict(gpu=5), dict(saniye=sb.UC_GUN + 1), dict(kuyruk="barbun-cuda"),
    dict(kuyruk="barbun-cuda", cekirdek=20, gpu=3), dict(kuyruk="debug", saniye=4 * 3600 + 1),
    dict(kuyruk="orfoz", gpu=1, cekirdek=112), dict(kuyruk="orfoz", gpu=0, cekirdek=55), dict(kuyruk="palamut-cuda"),
    dict(modul="kotu; rm -rf /"), dict(ad="a\n#SBATCH -p x"), dict(ad="a b"), dict(hesap="x\ny"), dict(hesap=""),
    dict(kod_dosyasi="a;b.py"), dict(ek_moduller=["x"]), dict(saniye=0)])
def test_gecersiz_ayarlar_reddedilir(k):
    with pytest.raises(d.GecersizGirdi):
        betik.betik_uret(ayar(**k))


def test_varsayilanlar_gecerli():
    for ad, k in sb.KUYRUKLAR.items():
        h, _ = d.kaynak_denetle(ad, k.cekirdek_varsayilan, max(k.gpu_min, 1 if k.gpu_max else 0), 600, sb.GPU_MODUL)
        assert not h


@pytest.mark.parametrize("ad", ["", "-x", "a b", "çiçek", "a;b", "a\n", "a/b", "x" * 41, "$(id)"])
def test_is_adi(ad):
    if ad == "a\n":
        assert d.is_adi_dogrula(ad) == "a"      # boşluk kırpılır
    else:
        with pytest.raises(d.GecersizGirdi):
            d.is_adi_dogrula(ad)


@pytest.mark.parametrize("no,ok", [("123", 1), ("123_4", 1), ("1;id", 0), ("-u x", 0), ("", 0), ("123_[1-5]", 0), ("١٢٣", 0)])
def test_is_no(no, ok):
    if ok:
        assert d.is_no_dogrula(no) == no
    else:
        with pytest.raises(d.GecersizGirdi):
            d.is_no_dogrula(no)


@pytest.mark.parametrize("yol", ["/arf/home", "/arf/home/", "/arf/scratch/baskasi", "/arf/scratch/kullanici/../baskasi", "/etc/passwd",
                                 "ornek-proje", "/arf/scratch/kullanici2", "/arf/home/kullanici/../../..", "", "/arf/scratch/kullanici\x00"])
def test_yol_disari_cikamaz(yol):
    with pytest.raises(d.GecersizGirdi):
        d.yol_dogrula(yol, "kullanici")


def test_yol_icerde():
    assert d.yol_dogrula("/arf/scratch/kullanici/a/../b/", "kullanici") == "/arf/scratch/kullanici/b"
    assert d.yol_dogrula("//arf/home/kullanici", "kullanici") == "/arf/home/kullanici"


@pytest.mark.parametrize("u", ["..", "", "a/b", "a b", "-x", ".", "a;b"])
def test_kullanici(u):
    with pytest.raises(d.GecersizGirdi):
        d.kullanici_dogrula(u)


@pytest.mark.parametrize("ad,beklenen", [("torch.py", "torch_kod.py"), ("Çiçek Eğitimi.py", "Cicek_Egitimi.py"), ("egitim", "egitim.py"),
                                         ("../../x.py", "x.py"), ("", "kodum.py"), ("random", "random_kod.py"), ("a;rm -rf.PY", "a_rm_-rf.py")])
def test_kod_adi(ad, beklenen):
    assert d.kod_dosya_adi(ad) == beklenen
    assert d.kod_dosya_adi(beklenen) == beklenen


@pytest.mark.parametrize("ad,beklenen", [("a:b?.txt", "a_b_.txt"), ("CON.txt", "_CON.txt"), ("x. ", "x"), ("..", "dosya"), ("iş.png", "iş.png")])
def test_windows_adi(ad, beklenen):
    assert d.windows_adi(ad) == beklenen


def test_sure():
    assert d.sure_yaz(1800) == "00:30:00" and d.sure_yaz(sb.UC_GUN) == "3-00:00:00"
    for s in (600, 86399, 86400, 90061):
        assert d.sure_oku(d.sure_yaz(s)) == s
    for k in ("30", "1:70:00", "-1:00:00", "abc", ""):
        with pytest.raises(d.GecersizGirdi):
            d.sure_oku(k)


def test_kod_kontrol():
    def var(kod, parca, gpu=0):
        return any(parca in u for u in d.kod_kontrol(kod, gpu))
    assert var("!pip install x\nprint(1)", "Colab/Jupyter")
    assert var("def f(:\n  pass", "1. satır")
    assert var("plt.show()", "savefig") and not var("# plt.show()", "savefig")
    assert var("open('C:\\\\x\\\\a.csv')", "Windows yolu")
    assert var("x = input('?')", "klavyeden") and not var("model.input(x)", "klavyeden")
    assert var("resnet18(weights='DEFAULT')", "internet") and not var("resnet18(weights=None)", "internet")
    assert var("import torch", "cuda", 1)
    assert d.kod_kontrol("print('merhaba')") == []


def test_kod_oku():
    assert d.kod_oku("\ufeffa=1\r\nb=2".encode("utf-8")) == "a=1\nb=2"
    for kotu in ("ş".encode("cp1254"), b"a\x00b"):
        with pytest.raises(d.GecersizGirdi):
            d.kod_oku(kotu)


def test_komutlar_kacisli():
    k = betik.k_gonder("/arf/scratch/kullanici/a b'; rm -rf ~", "x.slurm")
    assert shlex.split(k)[:4] == ["cd", "--", "/arf/scratch/kullanici/a b'; rm -rf ~", "&&"]
    for f in (betik.k_iptal, betik.k_ayrinti):
        with pytest.raises(d.GecersizGirdi):
            f("1; id")


def test_sablonlar():
    for a in SABLONLAR:
        kod = sablon_kodu(a)
        ast.parse(kod)
        assert d.kod_kontrol(kod, 1) == []
        d.is_adi_dogrula(SABLONLAR[a][1])
        assert SABLONLAR[a][2] in sb.SURELER


def test_squeue():
    i = ay.squeue_oku("çöp\n1|akya-cuda|RUNNING|1:00|30:00|2026-12-31T20:10:00|2026-12-31T20:00:00|None|akya1|/w|a|b\n2_[1-3]|q|PENDING|0:00|1:00|N/A|N/A|(Priority)||/w|x\n")
    assert [x.no for x in i] == ["1", "2_[1-3]"]
    assert i[0].ad == "a|b" and i[0].baslangic == "2026-12-31 20:10:00" and i[0].neden == ""
    assert "sırada bekleyen" in ay.neden_acikla(i[1].neden)
    assert ay.squeue_oku("") == []


def test_sacct():
    i = ay.sacct_oku("5|q|COMPLETED|1|2|a|b|0:0|s|/w|ad\n9|q|CANCELLED by 12|1|2|a|b|0:0|s|/w|ad\n7|q|RUNNING|1|2|a|b|0:0|s|/w|ad\n5.batch|q|COMPLETED|1|2|a|b|0:0|s|/w|ad")
    assert [x.no for x in i] == ["9", "5"]
    assert ay.durum_bilgisi(i[0].durum)[1] == "İptal edildi"


def test_durum():
    assert ay.durum_bilgisi("OUT_OF_ME+")[1] == "Bellek yetmedi"
    assert ay.durum_bilgisi("BILINMEZ")[1] == "BILINMEZ"


def test_metinler():
    assert ay.is_no_bul("uyarı\nSubmitted batch job 123\n") == "123" and ay.is_no_bul("hata") is None
    assert ay.stdout_yolu("JobId=1 StdIn=/dev/null StdOut=/a/b c.out Power=") == "/a/b c.out"
    assert ay.stdout_yolu("JobId=1") is None
    assert ay.son_satirlar("a\n10%\r50%\r100%\n\x1b[31mson\x1b[0m\n\n") == "a\n100%\nson"
    assert ay.son_satirlar("\n".join(map(str, range(100))), 2) == "98\n99"
    assert "hesap" in ay.sbatch_hatasi("sbatch: error: Invalid account or account/partition combination specified")
    assert "BATCH" in ay.cikti_ipucu("torch.cuda.OutOfMemoryError: CUDA out of memory.")
    assert "pandas" in ay.cikti_ipucu("ModuleNotFoundError: No module named 'pandas'") and ay.cikti_ipucu("BİTTİ") == ""
    assert ay.boyut_yaz(1536) == "1,5 KB" and ay.boyut_yaz(0) == "0 B" and ay.boyut_yaz(200 * sb.MB) == "200 MB"


def test_rehber():
    for k in r.KOMUTLAR:
        assert k.kategori in r.KATEGORILER and k.seviye in r.SIMGE
        if k.calistir:
            assert k.seviye == r.GUVENLI
            assert r.doldur(k.komut, "kullanici") == r.izinli_komut(k.calistir, "kullanici").replace(" 2>&1", "")
    assert {k.calistir for k in r.KOMUTLAR if k.calistir} == set(r.IZINLI)
    for k in r.IZINLI.values():
        assert not any(x in k for x in (";", "|", "$", "`", "rm ", "scancel", "sbatch"))
    with pytest.raises(d.GecersizGirdi):
        r.izinli_komut("ls_home", "x;id")
    with pytest.raises(KeyError):
        r.izinli_komut("rm -rf", "kullanici")
    assert any("scancel" in k.komut for k in r.ara("IPTAL")) and r.ara("iptal") == r.ara("İPTAL")
    assert r.ara("zzz") == [] and r.ara_metin("epoch", r.sozluk())
    assert not any("scontrol update" in k.komut for k in r.KOMUTLAR)


def test_vpn_ipuclari():
    h = dict(r.ara_metin("stalled", r.hatalar()))
    assert h and all("mssfix 1200" in v and "garanti değildir" in v and "Geri almak" in v for v in h.values())


def test_rehberde_doldurulmamis_yer_yok():
    for k in r.KOMUTLAR:
        for m in [k.komut] + [r.komut_metni(k, x) for x in ("baslik", "ne", "beklenen")]:
            assert "{" not in r.doldur(m, "u")
    for _, m in r.sozluk() + r.hatalar():
        assert "{" not in r.doldur(m, "u")


def test_ayarlar(tmp_path):
    from panel import ayarlar
    assert ayarlar.oku() == {}
    ayarlar.yaz(kullanici="a")
    ayarlar.yaz(son_klasor="p")
    assert ayarlar.oku() == {"kullanici": "a", "son_klasor": "p"}
    with pytest.raises(ValueError):
        ayarlar.yaz(parola="x")
    (tmp_path / "veri/ayarlar.json").write_text("[1]")
    assert ayarlar.oku() == {}


def test_marka_tek_yerde():
    from conftest import KOK
    from panel import marka
    for f in [KOK / "app.py", *(KOK / "panel").rglob("*.py")]:
        if f.name != "marka.py":
            assert marka.AD not in f.read_text(encoding="utf-8"), f
