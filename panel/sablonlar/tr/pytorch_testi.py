# PYTORCH TESTİ
# Ne yapar: Paketleri kontrol eder ve çok küçük bir modeli uydurma veriyle
# eğitir. "Kayıp" sayısı küçülüyorsa her şey yolundadır. Ek dosya gerekmez.
import importlib

import torch
from torch import nn

for paket in ("torch", "torchvision", "numpy", "matplotlib", "sklearn"):
    try:
        print(f"{paket:12s}", importlib.import_module(paket).__version__)
    except ImportError:
        print(f"{paket:12s} YOK")

cihaz = "cuda" if torch.cuda.is_available() else "cpu"
print("Kullanılan cihaz:", cihaz)

torch.manual_seed(0)
x = torch.randn(2000, 20, device=cihaz)
y = (x[:, 0] + x[:, 1] > 0).long()

model = nn.Sequential(nn.Linear(20, 32), nn.ReLU(), nn.Linear(32, 2)).to(cihaz)
iyilestirici = torch.optim.Adam(model.parameters(), lr=0.01)
kayip_fonk = nn.CrossEntropyLoss()

for tur in range(1, 51):
    iyilestirici.zero_grad()
    cikti = model(x)
    kayip = kayip_fonk(cikti, y)
    kayip.backward()
    iyilestirici.step()
    if tur % 10 == 0:
        dogruluk = (cikti.argmax(1) == y).float().mean().item()
        print(f"Tur {tur:2d}  kayıp {kayip.item():.3f}  doğruluk %{100 * dogruluk:.1f}")

print("TEST BAŞARILI")
