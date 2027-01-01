# RESİM SINIFLANDIRMA
# Ne yapar: Her sınıfın ayrı klasörde olduğu resimlerle bir model eğitir.
#
#   flower_photos/
#       daisy/  resim1.jpg, resim2.jpg ...
#       roses/  ...
#
# Veri klasörü, bu kodun bulunduğu proje klasöründe olmalıdır.
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")          # Kümede ekran yok; grafik dosyaya çizilir
import matplotlib.pyplot as plt
import torch
from torch import nn
from torch.utils.data import DataLoader, Subset
from torchvision import datasets, models, transforms

# ------- DEĞİŞTİREBİLECEĞİNİZ AYARLAR -------
VERI_KLASORU = "flower_photos"            # resimlerin olduğu klasör
TUR_SAYISI = 5                            # epoch: tüm resimlerin kaç kez görüleceği
BATCH = 32                                # GPU belleği yetmezse 16 yapın
OGRENME_HIZI = 0.001
ON_EGITIMLI = "resnet18-f37072fd.pth"     # dosya varsa kullanılır, internet gerekmez
# --------------------------------------------

IS_NO = os.environ.get("SLURM_JOB_ID", "deneme")
MODEL_DOSYASI = f"model-{IS_NO}.pth"      # her iş kendi dosyasına yazar
GRAFIK_DOSYASI = f"sonuc-{IS_NO}.png"

if not Path(VERI_KLASORU).is_dir():
    raise SystemExit(f"'{VERI_KLASORU}' klasörü bulunamadı. Kodla aynı klasörde olmalı.")

torch.manual_seed(0)
cihaz = "cuda" if torch.cuda.is_available() else "cpu"
print("Kullanılan cihaz:", cihaz)

normal = transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])
egitim_donusum = transforms.Compose([
    transforms.RandomResizedCrop(224, scale=(0.6, 1.0)),
    transforms.RandomHorizontalFlip(),
    transforms.ToTensor(), normal])
test_donusum = transforms.Compose([
    transforms.Resize(256), transforms.CenterCrop(224), transforms.ToTensor(), normal])

egitim_hepsi = datasets.ImageFolder(VERI_KLASORU, egitim_donusum)
test_hepsi = datasets.ImageFolder(VERI_KLASORU, test_donusum)
siniflar = egitim_hepsi.classes
print(f"{len(egitim_hepsi)} resim, {len(siniflar)} sınıf: {', '.join(siniflar)}")

# Resimlerin %80'i eğitim, %20'si sınama için ayrılır.
sira = torch.randperm(len(egitim_hepsi)).tolist()
kesim = int(0.8 * len(sira))
isci = min(8, int(os.environ.get("SLURM_CPUS_PER_TASK", "2")))
egitim = DataLoader(Subset(egitim_hepsi, sira[:kesim]), BATCH, shuffle=True, num_workers=isci)
sinama = DataLoader(Subset(test_hepsi, sira[kesim:]), BATCH, num_workers=isci)

model = models.resnet18(weights=None)
if Path(ON_EGITIMLI).is_file():
    model.load_state_dict(torch.load(ON_EGITIMLI, map_location="cpu"))
    print("Ön eğitimli ağırlıklar yüklendi.")
else:
    print("Ön eğitimli dosya yok; model sıfırdan öğrenecek (sonuç daha düşük olur).")
model.fc = nn.Linear(model.fc.in_features, len(siniflar))
model = model.to(cihaz)

iyilestirici = torch.optim.Adam(model.parameters(), lr=OGRENME_HIZI)
kayip_fonk = nn.CrossEntropyLoss()
kayiplar, dogruluklar, en_iyi = [], [], -1.0

for tur in range(1, TUR_SAYISI + 1):
    model.train()
    toplam = 0.0
    for resim, etiket in egitim:
        resim, etiket = resim.to(cihaz), etiket.to(cihaz)
        iyilestirici.zero_grad()
        kayip = kayip_fonk(model(resim), etiket)
        kayip.backward()
        iyilestirici.step()
        toplam += kayip.item() * len(etiket)

    model.eval()
    dogru = adet = 0
    with torch.no_grad():
        for resim, etiket in sinama:
            tahmin = model(resim.to(cihaz)).argmax(1).cpu()
            dogru += (tahmin == etiket).sum().item()
            adet += len(etiket)

    kayiplar.append(toplam / kesim)
    dogruluklar.append(100 * dogru / adet)
    print(f"Tur {tur}/{TUR_SAYISI}  kayıp {kayiplar[-1]:.3f}  sınama doğruluğu %{dogruluklar[-1]:.1f}")
    if dogruluklar[-1] > en_iyi:
        en_iyi = dogruluklar[-1]
        torch.save({"model": model.state_dict(), "siniflar": siniflar}, MODEL_DOSYASI)

fig, (sol, sag) = plt.subplots(1, 2, figsize=(10, 4))
turlar = range(1, TUR_SAYISI + 1)
sol.plot(turlar, kayiplar, marker="o")
sol.set(title="Eğitim kaybı (küçülmeli)", xlabel="Tur")
sag.plot(turlar, dogruluklar, marker="o")
sag.set(title="Sınama doğruluğu % (büyümeli)", xlabel="Tur")
fig.tight_layout()
fig.savefig(GRAFIK_DOSYASI, dpi=150)

print(f"En iyi doğruluk: %{en_iyi:.1f}")
print("Kaydedilen dosyalar:", MODEL_DOSYASI, GRAFIK_DOSYASI)
print("BİTTİ")
