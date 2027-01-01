![DrNano HPC: Supercomputing made friendly](docs/ekran/en-kapak.png)

# DrNano HPC

*Supercomputing made friendly*

[Türkçe](README.md) · **English** · [Deutsch](README.de.md)

![version](https://img.shields.io/badge/version-0.1.0-A8492B) ![Windows](https://img.shields.io/badge/Windows-10-2E6DA4) ![Python](https://img.shields.io/badge/Python-3.13_recommended-3776AB) ![interface](https://img.shields.io/badge/interface-T%C3%BCrk%C3%A7e_%7C_English-1D6A44)

**DrNano HPC** is a panel for people using a supercomputer for the first time. It runs on your own computer. Paste your code, send it to the queue, see which stage your job is at and download the results. **No commands to type.**

The first version is made for the TRUBA ARF cluster in Türkiye.

> **Unofficial.** This is a personal project and is not affiliated with TÜBİTAK ULAKBİM.

![Job tracking: queued, running, finished](docs/ekran/en-takip.gif)

## How does it work?

```mermaid
flowchart LR
    A["💻 Your computer"] -->|"🔒 VPN + SSH"| B["🚪 Login server"]
    B -->|sbatch| C["⏳ Queue (Slurm)"]
    C --> D["⚡ GPU node"]
    D -->|"results"| A
```

The panel runs on your computer. Your code goes through the queue and runs on a compute node, not on the login server.

## DrNano HPC, screen by screen

### 1. 🔌 Connect

Pick a saved connection or add a new one. Remembering the password on this computer is your choice and is off by default.

![Connect](docs/ekran/en-baglan.png)

### 2. 🔑 Recognise the server

On the first connection you see the server's security fingerprint. No password is sent until you approve it.

![Recognise the server](docs/ekran/en-onay.png)

### 3. 🩺 Test the connection

If a download gets stuck, this helps you find out where the problem is.

![Test the connection](docs/ekran/en-baglanti-testi.png)

### 4. 🚀 Send a new job

Choose a template, paste your code or upload a `.py` file. The panel writes the Slurm script and **explains every line**.

![Send a new job](docs/ekran/en-yeni-is.png)

### 5. 📋 Track your job

Where is the job, what should you do, what did the code print? All on one screen.

![Track your job](docs/ekran/en-is-takibi.png)

### 6. 🎉 See the result

New files are listed, and you can preview charts without downloading them.

![See the result](docs/ekran/en-sonuc.png)

### 7. 🗂️ All your jobs

Submission time, estimated start and the reason for waiting. Cancel a duplicate job here.

![All your jobs](docs/ekran/en-isler.png)

### 8. 📁 Your files

Browse, preview, upload and download. An interrupted download continues where it stopped.

![Your files](docs/ekran/en-dosyalarim.png)

### 9. 📖 Command guide

For the curious: what the commands do, with search.

![Command guide](docs/ekran/en-rehber.png)

### 10. 🆘 Common errors

What an error message means and what to do about it.

![Common errors](docs/ekran/en-sik-hatalar.png)

### 11. 👋 First time?

Sending the first job from start to finish, step by step.

![First time?](docs/ekran/en-ilk-kez.png)

### 12. 🌙 Dark view

Choose light or dark in the **⋮** menu at the top right. Change the language in the left menu.

![Dark view](docs/ekran/en-koyu.png)

*The screenshots were taken with a fake server and made-up data.*

## Installation (Windows)

1. Install **Python 3.13 (64-bit)** from [python.org](https://www.python.org/downloads/windows/). Tick **Add python.exe to PATH** on the first screen.
2. Download the project with **Code → Download ZIP** on this page and extract it to a short folder such as `C:\drnano-hpc`.
3. Double-click `baslat.bat`. The first start downloads the required packages and can take a few minutes.
4. The panel opens in your browser. Keep the black window open; the panel runs in it.

If Windows shows "Windows protected your PC", make sure you downloaded the file from this page, then choose **More info → Run anyway**. The black window's messages are in Turkish; the panel itself can be switched to English.

<details>
<summary><b>Linux and macOS</b> (not tested)</summary>

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py
```

</details>

## Send your first job

| | Step | Where? |
|---|---|---|
| 1 | Connect to the cluster's VPN | OpenVPN |
| 2 | Log in | 🔌 Connect |
| 3 | Select the **GPU test** template and press **Submit to the queue** | 🚀 New Job |
| 4 | Track it until it finishes; the job continues even if you close the panel | 📋 My Jobs |
| 5 | Download the result | 📁 My Files |

To see the same steps with commands and a flower classifier: [hpc-first-step](https://github.com/SevdanurGENC/hpc-first-step)

## Security

- **Password:** Used only to connect; never written to the panel's files or logs. If you choose, Windows Credential Manager remembers it, and one click forgets it. Do not use this option on a shared computer.
- **Server identity:** No password is sent until you approve it. If the identity later changes, the connection is refused.
- **Your computer only:** The panel opens on `127.0.0.1`. Streamlit usage statistics are off.
- **Limited reach:** It works only in your own `home` and `scratch` folders and never deletes folders. The **Run** buttons in the guide come from a fixed list.
- **Personal data:** Username, saved connections without passwords, last folder, approved server identities and tracked jobs are kept in `veri/`. `.gitignore` leaves this folder out. If you share the panel as a ZIP, remove `veri/` yourself.
- **Before uninstalling:** Delete your saved connection on the Connect page; the stored password is deleted with it.

## Known limits

- Connecting, listing jobs and cancelling were tried on the real TRUBA from Windows 10. The other parts have so far been tried with a fake SSH/Slurm server.
- Password login only; no SSH keys and no second factor.
- Reloading the browser page closes the connection. Queued jobs are not affected.
- Files are transferred one at a time; folders cannot be downloaded. Interrupted uploads start over.
- The start-up window speaks Turkish only.

## Folder structure

```text
baslat.bat      Double-click to start
app.py          Entry point
panel/          Code
  sayfalar/     Screens
  diller/       Turkish and English texts
  profiller/    Cluster details
  sablonlar/    Ready-made job templates
tests/          Tests with a fake server
```

## Adding another cluster

Servers, queues, limits and modules are in `panel/profiller/truba_arf.py`. Copy and edit it, then change the `ETKIN` line in `panel/profiller/__init__.py`. The interface texts were written for TRUBA, so review those in `panel/diller/` as well.

## Development

```bash
pip install pytest
python -m pytest tests
```

Changes: [CHANGELOG.md](CHANGELOG.md)

Made by **Dr Nano** · [sevdanurgenc.com](https://www.sevdanurgenc.com)
