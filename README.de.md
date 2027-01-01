![DrNano HPC: Supercomputer einfach nutzen](docs/ekran/en-kapak.png)

# DrNano HPC

*Supercomputer einfach nutzen*

[Türkçe](README.md) · [English](README.en.md) · **Deutsch**

![Version](https://img.shields.io/badge/Version-0.1.0-A8492B) ![Windows](https://img.shields.io/badge/Windows-10-2E6DA4) ![Python](https://img.shields.io/badge/Python-3.13_empfohlen-3776AB) ![Oberfläche](https://img.shields.io/badge/Oberfl%C3%A4che-T%C3%BCrk%C3%A7e_%7C_English-1D6A44)

**DrNano HPC** ist eine Oberfläche für alle, die zum ersten Mal einen Supercomputer nutzen. Sie läuft auf Ihrem eigenen Computer. Sie fügen Ihren Code ein, schicken ihn in die Warteschlange, sehen, in welcher Phase Ihr Job ist, und laden die Ergebnisse herunter. **Sie müssen keine Befehle eingeben.**

Die erste Version ist für den Cluster TRUBA ARF in der Türkei gedacht.

> **Kein offizielles Produkt.** Dies ist ein persönliches Projekt und steht in keiner Verbindung zu TÜBİTAK ULAKBİM.

Die Oberfläche gibt es auf Türkisch und Englisch. Die Bilder auf dieser Seite zeigen die englische Oberfläche.

![Job-Verfolgung: wartet, läuft, fertig](docs/ekran/en-takip.gif)

## Wie funktioniert es?

```mermaid
flowchart LR
    A["💻 Ihr Computer"] -->|"🔒 VPN + SSH"| B["🚪 Login-Server"]
    B -->|sbatch| C["⏳ Warteschlange (Slurm)"]
    C --> D["⚡ GPU-Knoten"]
    D -->|"Ergebnisse"| A
```

Die Oberfläche läuft auf Ihrem Computer. Ihr Code geht durch die Warteschlange und läuft auf einem Rechenknoten, nicht auf dem Login-Server.

## DrNano HPC Bild für Bild

### 1. 🔌 Verbinden (Connect)

Wählen Sie eine gespeicherte Verbindung oder legen Sie eine neue an. Ob das Passwort auf diesem Computer gespeichert wird, entscheiden Sie; voreingestellt ist es aus.

![Verbinden (Connect)](docs/ekran/en-baglan.png)

### 2. 🔑 Server erkennen

Bei der ersten Verbindung sehen Sie den Fingerabdruck des Servers. Ohne Ihre Bestätigung wird kein Passwort gesendet.

![Server erkennen](docs/ekran/en-onay.png)

### 3. 🩺 Verbindung testen

Wenn ein Download hängt, hilft dieser Test, die Ursache zu finden.

![Verbindung testen](docs/ekran/en-baglanti-testi.png)

### 4. 🚀 Neuen Job senden (New Job)

Wählen Sie eine Vorlage, fügen Sie Code ein oder laden Sie eine `.py`-Datei hoch. Das Slurm-Skript wird für Sie geschrieben und **jede Zeile erklärt**.

![Neuen Job senden (New Job)](docs/ekran/en-yeni-is.png)

### 5. 📋 Job verfolgen (My Jobs)

Wo ist der Job, was ist zu tun, was hat der Code ausgegeben? Alles auf einem Bildschirm.

![Job verfolgen (My Jobs)](docs/ekran/en-is-takibi.png)

### 6. 🎉 Ergebnis ansehen

Neue Dateien werden aufgelistet; Diagramme können Sie ohne Download ansehen.

![Ergebnis ansehen](docs/ekran/en-sonuc.png)

### 7. 🗂️ Alle Jobs

Sendezeit, voraussichtlicher Start und Grund für das Warten. Doppelte Jobs brechen Sie hier ab.

![Alle Jobs](docs/ekran/en-isler.png)

### 8. 📁 Ihre Dateien (My Files)

Durchsuchen, ansehen, hochladen und herunterladen. Ein unterbrochener Download wird fortgesetzt.

![Ihre Dateien (My Files)](docs/ekran/en-dosyalarim.png)

### 9. 📖 Befehlshilfe (Command Guide)

Für Neugierige: was die Befehle tun, mit Suche.

![Befehlshilfe (Command Guide)](docs/ekran/en-rehber.png)

### 10. 🆘 Häufige Fehler

Was eine Fehlermeldung bedeutet und was Sie tun können.

![Häufige Fehler](docs/ekran/en-sik-hatalar.png)

### 11. 👋 Zum ersten Mal hier? (First time?)

Der erste Job von Anfang bis Ende, Schritt für Schritt.

![Zum ersten Mal hier? (First time?)](docs/ekran/en-ilk-kez.png)

### 12. 🌙 Dunkle Ansicht

Hell oder dunkel wählen Sie oben rechts im Menü **⋮**, die Sprache im linken Menü.

![Dunkle Ansicht](docs/ekran/en-koyu.png)

*Die Bilder wurden mit einem simulierten Server und erfundenen Daten aufgenommen.*

## Installation (Windows)

1. Installieren Sie **Python 3.13 (64-bit)** von [python.org](https://www.python.org/downloads/windows/). Aktivieren Sie im ersten Fenster **Add python.exe to PATH**.
2. Laden Sie das Projekt auf dieser Seite mit **Code → Download ZIP** herunter und entpacken Sie es in einen kurzen Ordner, zum Beispiel `C:\drnano-hpc`.
3. Doppelklicken Sie auf `baslat.bat`. Beim ersten Start werden die nötigen Pakete geladen; das kann einige Minuten dauern.
4. Die Oberfläche öffnet sich im Browser. Lassen Sie das schwarze Fenster offen; darin läuft das Programm.

Zeigt Windows „Der Computer wurde durch Windows geschützt“, prüfen Sie, ob die Datei von dieser Seite stammt, und wählen Sie dann **Weitere Informationen → Trotzdem ausführen**. Die Meldungen im schwarzen Fenster sind auf Türkisch.

<details>
<summary><b>Linux und macOS</b> (nicht getestet)</summary>

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py
```

</details>

## Den ersten Job senden

| | Schritt | Wo? |
|---|---|---|
| 1 | Mit dem VPN des Clusters verbinden | OpenVPN |
| 2 | Anmelden | 🔌 Connect |
| 3 | Vorlage **GPU test** wählen und **Submit to the queue** drücken | 🚀 New Job |
| 4 | Bis zum Ende verfolgen; der Job läuft weiter, auch wenn Sie das Programm schließen | 📋 My Jobs |
| 5 | Ergebnis herunterladen | 📁 My Files |

Dieselben Schritte mit Befehlen und einem Blumen-Klassifikator: [hpc-first-step](https://github.com/SevdanurGENC/hpc-first-step)

## Sicherheit

- **Passwort:** Wird nur zum Verbinden verwendet und nie in die Dateien oder Protokolle des Programms geschrieben. Auf Wunsch merkt es sich die Windows-Anmeldeinformationsverwaltung; ein Klick löscht es wieder. Nutzen Sie diese Option nicht auf gemeinsam genutzten Computern.
- **Server-Identität:** Ohne Ihre Bestätigung wird kein Passwort gesendet. Ändert sich die Identität später, wird die Verbindung abgelehnt.
- **Nur Ihr Computer:** Das Programm öffnet sich auf `127.0.0.1`. Die Nutzungsstatistik von Streamlit ist aus.
- **Begrenzter Zugriff:** Es arbeitet nur in Ihren eigenen Ordnern `home` und `scratch` und löscht keine Ordner. Die **Run**-Schaltflächen der Befehlshilfe stammen aus einer festen Liste.
- **Persönliche Daten:** Benutzername, Verbindungen ohne Passwort, letzter Ordner, bestätigte Server und verfolgte Jobs liegen im Ordner `veri/`. `.gitignore` schließt ihn aus. Wenn Sie das Programm als ZIP weitergeben, entfernen Sie `veri/` selbst.
- **Vor dem Entfernen:** Löschen Sie Ihre gespeicherte Verbindung auf der Seite Connect; das gespeicherte Passwort wird mitgelöscht.

## Bekannte Grenzen

- Verbinden, Jobliste und Abbrechen wurden unter Windows 10 auf dem echten TRUBA ausprobiert. Die übrigen Teile wurden bisher mit einem simulierten SSH/Slurm-Server getestet.
- Anmeldung nur mit Passwort; keine SSH-Schlüssel und kein zweiter Faktor.
- Das Neuladen der Browserseite trennt die Verbindung. Wartende Jobs sind nicht betroffen.
- Dateien werden einzeln übertragen; Ordner können nicht heruntergeladen werden. Unterbrochene Uploads beginnen von vorn.
- Eine deutsche Oberfläche gibt es noch nicht.

## Ordnerstruktur

```text
baslat.bat      Zum Starten doppelklicken
app.py          Einstiegspunkt
panel/          Code
  sayfalar/     Bildschirme
  diller/       Türkische und englische Texte
  profiller/    Angaben zum Cluster
  sablonlar/    Fertige Job-Vorlagen
tests/          Tests mit simuliertem Server
```

## Einen anderen Cluster hinzufügen

Server, Warteschlangen, Grenzen und Module stehen in `panel/profiller/truba_arf.py`. Kopieren und bearbeiten Sie die Datei und ändern Sie dann die Zeile `ETKIN` in `panel/profiller/__init__.py`. Die Texte der Oberfläche sind für TRUBA geschrieben; prüfen Sie deshalb auch die Texte in `panel/diller/`.

## Entwicklung

```bash
pip install pytest
python -m pytest tests
```

Änderungen: [CHANGELOG.md](CHANGELOG.md)

Erstellt von **Dr Nano** · [sevdanurgenc.com](https://www.sevdanurgenc.com)
