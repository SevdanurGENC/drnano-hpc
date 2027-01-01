# GPU TEST
# What it does: checks that the graphics card is visible and runs a small
# calculation. Takes a few seconds. No extra files needed.
import time

import torch

print("PyTorch version:", torch.__version__)
print("GPU visible?   :", torch.cuda.is_available())

if not torch.cuda.is_available():
    raise SystemExit("No GPU found. Check the queue, GPU count and module choices.")

for i in range(torch.cuda.device_count()):
    info = torch.cuda.get_device_properties(i)
    print(f"GPU {i}: {info.name}, {info.total_memory / 1024**3:.1f} GB memory")

a = torch.randn(4000, 4000, device="cuda")
torch.cuda.synchronize()
start = time.time()
b = a @ a
torch.cuda.synchronize()
print(f"Matrix multiplication took {time.time() - start:.3f} seconds.")
print("TEST PASSED")
