# GPU TESTİ
# Ne yapar: Ekran kartının görünüp görünmediğini kontrol eder ve küçük bir
# hesap yapar. Birkaç saniye sürer. Ek dosya gerekmez.
import time

import torch

print("PyTorch sürümü :", torch.__version__)
print("GPU görünüyor mu:", torch.cuda.is_available())

if not torch.cuda.is_available():
    raise SystemExit("GPU bulunamadı. Kuyruk, GPU sayısı ve modül seçimini kontrol edin.")

for i in range(torch.cuda.device_count()):
    bilgi = torch.cuda.get_device_properties(i)
    print(f"GPU {i}: {bilgi.name}, {bilgi.total_memory / 1024**3:.1f} GB bellek")

a = torch.randn(4000, 4000, device="cuda")
torch.cuda.synchronize()
basla = time.time()
b = a @ a
torch.cuda.synchronize()
print(f"Matris çarpımı {time.time() - basla:.3f} saniye sürdü.")
print("TEST BAŞARILI")
