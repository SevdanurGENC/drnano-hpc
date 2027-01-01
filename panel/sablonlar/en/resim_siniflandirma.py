# IMAGE CLASSIFICATION
# What it does: trains a model on images where each class has its own folder.
#
#   flower_photos/
#       daisy/  image1.jpg, image2.jpg ...
#       roses/  ...
#
# The data folder must be in the same project folder as this code.
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")          # no screen on the cluster; the plot goes to a file
import matplotlib.pyplot as plt
import torch
from torch import nn
from torch.utils.data import DataLoader, Subset
from torchvision import datasets, models, transforms

# ------- SETTINGS YOU CAN CHANGE -------
DATA_FOLDER = "flower_photos"            # folder with the images
EPOCHS = 5                            # epochs: how many times all images are seen
BATCH = 32                                # use 16 if the GPU runs out of memory
LEARNING_RATE = 0.001
PRETRAINED = "resnet18-f37072fd.pth"     # used if the file exists; no internet needed
# --------------------------------------------

JOB_ID = os.environ.get("SLURM_JOB_ID", "test")
MODEL_FILE = f"model-{JOB_ID}.pth"      # each job writes its own file
PLOT_FILE = f"result-{JOB_ID}.png"

if not Path(DATA_FOLDER).is_dir():
    raise SystemExit(f"'{DATA_FOLDER}' folder not found. It must be next to the code.")

torch.manual_seed(0)
device = "cuda" if torch.cuda.is_available() else "cpu"
print("Device:", device)

normal = transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])
train_transform = transforms.Compose([
    transforms.RandomResizedCrop(224, scale=(0.6, 1.0)),
    transforms.RandomHorizontalFlip(),
    transforms.ToTensor(), normal])
test_transform = transforms.Compose([
    transforms.Resize(256), transforms.CenterCrop(224), transforms.ToTensor(), normal])

train_all = datasets.ImageFolder(DATA_FOLDER, train_transform)
test_all = datasets.ImageFolder(DATA_FOLDER, test_transform)
classes = train_all.classes
print(f"{len(train_all)} images, {len(classes)} classes: {', '.join(classes)}")

# 80% of the images are for training, 20% for testing.
order = torch.randperm(len(train_all)).tolist()
cut = int(0.8 * len(order))
workers = min(8, int(os.environ.get("SLURM_CPUS_PER_TASK", "2")))
train = DataLoader(Subset(train_all, order[:cut]), BATCH, shuffle=True, num_workers=workers)
test = DataLoader(Subset(test_all, order[cut:]), BATCH, num_workers=workers)

model = models.resnet18(weights=None)
if Path(PRETRAINED).is_file():
    model.load_state_dict(torch.load(PRETRAINED, map_location="cpu"))
    print("Pretrained weights loaded.")
else:
    print("No pretrained file; the model learns from scratch (lower accuracy).")
model.fc = nn.Linear(model.fc.in_features, len(classes))
model = model.to(device)

optimizer = torch.optim.Adam(model.parameters(), lr=LEARNING_RATE)
loss_fn = nn.CrossEntropyLoss()
losses, accuracies, best = [], [], -1.0

for epoch in range(1, EPOCHS + 1):
    model.train()
    total = 0.0
    for image, label in train:
        image, label = image.to(device), label.to(device)
        optimizer.zero_grad()
        loss = loss_fn(model(image), label)
        loss.backward()
        optimizer.step()
        total += loss.item() * len(label)

    model.eval()
    correct = count = 0
    with torch.no_grad():
        for image, label in test:
            prediction = model(image.to(device)).argmax(1).cpu()
            correct += (prediction == label).sum().item()
            count += len(label)

    losses.append(total / cut)
    accuracies.append(100 * correct / count)
    print(f"Epoch {epoch}/{EPOCHS}  loss {losses[-1]:.3f}  test accuracy {accuracies[-1]:.1f}%")
    if accuracies[-1] > best:
        best = accuracies[-1]
        torch.save({"model": model.state_dict(), "classes": classes}, MODEL_FILE)

fig, (sol, sag) = plt.subplots(1, 2, figsize=(10, 4))
epochs = range(1, EPOCHS + 1)
sol.plot(epochs, losses, marker="o")
sol.set(title="Training loss (should fall)", xlabel="Epoch")
sag.plot(epochs, accuracies, marker="o")
sag.set(title="Test accuracy % (should rise)", xlabel="Epoch")
fig.tight_layout()
fig.savefig(PLOT_FILE, dpi=150)

print(f"Best accuracy: {best:.1f}%")
print("Saved files:", MODEL_FILE, PLOT_FILE)
print("DONE")
