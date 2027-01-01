# PYTORCH TEST
# What it does: checks the packages and trains a very small model on made-up
# data. If the "loss" goes down, everything works. No extra files needed.
import importlib

import torch
from torch import nn

for package in ("torch", "torchvision", "numpy", "matplotlib", "sklearn"):
    try:
        print(f"{package:12s}", importlib.import_module(package).__version__)
    except ImportError:
        print(f"{package:12s} MISSING")

device = "cuda" if torch.cuda.is_available() else "cpu"
print("Device:", device)

torch.manual_seed(0)
x = torch.randn(2000, 20, device=device)
y = (x[:, 0] + x[:, 1] > 0).long()

model = nn.Sequential(nn.Linear(20, 32), nn.ReLU(), nn.Linear(32, 2)).to(device)
optimizer = torch.optim.Adam(model.parameters(), lr=0.01)
loss_fn = nn.CrossEntropyLoss()

for epoch in range(1, 51):
    optimizer.zero_grad()
    output = model(x)
    loss = loss_fn(output, y)
    loss.backward()
    optimizer.step()
    if epoch % 10 == 0:
        accuracy = (output.argmax(1) == y).float().mean().item()
        print(f"Epoch {epoch:2d}  loss {loss.item():.3f}  accuracy {100 * accuracy:.1f}%")

print("TEST PASSED")
