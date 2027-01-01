![DrNano HPC: Süper bilgisayarları kolayca kullanın](docs/ekran/tr-kapak.png)

# DrNano HPC

*Süper bilgisayarları kolayca kullanın*

**Türkçe** · [English](README.en.md) · [Deutsch](README.de.md)

![sürüm](https://img.shields.io/badge/s%C3%BCr%C3%BCm-0.1.0-A8492B) ![Windows](https://img.shields.io/badge/Windows-10-2E6DA4) ![Python](https://img.shields.io/badge/Python-3.13_%C3%B6nerilir-3776AB) ![arayüz](https://img.shields.io/badge/aray%C3%BCz-T%C3%BCrk%C3%A7e_%7C_English-1D6A44)

**DrNano HPC**, süper bilgisayarlara ilk kez bağlananlar için kendi bilgisayarınızda çalışan bir panel. Kodunuzu yapıştırırsınız, kuyruğa gönderirsiniz, işinizin hangi aşamada olduğunu görürsünüz ve sonuçları indirirsiniz. **Komut yazmanız gerekmez.**

İlk sürüm TRUBA ARF kümesi için hazırlandı.

> **Resmi bir ürün değildir.** Bu kişisel bir projedir; TÜBİTAK ULAKBİM ile bağlantısı yoktur.

![İş takibi: sırada, çalışıyor, bitti](docs/ekran/tr-takip.gif)

## Nasıl çalışır?

```mermaid
flowchart LR
    A["💻 Bilgisayarınız"] -->|"🔒 VPN + SSH"| B["🚪 Giriş sunucusu"]
    B -->|sbatch| C["⏳ Kuyruk (Slurm)"]
    C --> D["⚡ GPU'lu bilgisayar"]
    D -->|"sonuçlar"| A
```

Panel sizin bilgisayarınızda çalışır. Kodunuz giriş sunucusunda değil, kuyruktan geçip hesaplama bilgisayarında çalışır.

## Ekran ekran DrNano HPC

### 1. 🔌 Bağlan

Kayıtlı bağlantınızı seçin ya da yenisini ekleyin. Parolanın bu bilgisayarda hatırlanması size bağlıdır ve kapalı gelir.

![Bağlan](docs/ekran/tr-baglan.png)

### 2. 🔑 Sunucuyu tanıyın

İlk bağlantıda sunucunun güvenlik kimliği gösterilir. Siz onaylamadan parola gönderilmez.

![Sunucuyu tanıyın](docs/ekran/tr-onay.png)

### 3. 🩺 Bağlantıyı test edin

İndirme takılıyorsa sorunun nerede olduğunu anlamanıza yardım eder.

![Bağlantıyı test edin](docs/ekran/tr-baglanti-testi.png)

### 4. 🚀 Yeni iş gönderin

Hazır şablon seçin, kodunuzu yapıştırın ya da `.py` dosyanızı yükleyin. Slurm betiğini panel yazar ve **her satırı açıklar**.

![Yeni iş gönderin](docs/ekran/tr-yeni-is.png)

### 5. 📋 İşinizi takip edin

İşiniz şu anda nerede, ne yapmalısınız, kod ne yazdı? Hepsi tek ekranda.

![İşinizi takip edin](docs/ekran/tr-is-takibi.png)

### 6. 🎉 Sonucu görün

Oluşan dosyalar listelenir; grafikleri indirmeden önizleyebilirsiniz.

![Sonucu görün](docs/ekran/tr-sonuc.png)

### 7. 🗂️ Bütün işleriniz

Gönderilme saati, tahmini başlangıç ve bekleme nedeni. Fazladan gönderdiğiniz işi buradan iptal edebilirsiniz.

![Bütün işleriniz](docs/ekran/tr-isler.png)

### 8. 📁 Dosyalarınız

Gezinin, önizleyin, yükleyin, indirin. Yarım kalan indirme kaldığı yerden sürer.

![Dosyalarınız](docs/ekran/tr-dosyalarim.png)

### 9. 📖 Komut rehberi

Merak edenler için komutların ne yaptığı, aranabilir biçimde.

![Komut rehberi](docs/ekran/tr-rehber.png)

### 10. 🆘 Sık hatalar

Hata iletisinin ne anlama geldiği ve ne yapmanız gerektiği.

![Sık hatalar](docs/ekran/tr-sik-hatalar.png)

### 11. 👋 İlk kez mi?

İlk işi baştan sona, adım adım gönderme.

![İlk kez mi?](docs/ekran/tr-ilk-kez.png)

### 12. 🌙 Koyu görünüm

Sağ üstteki **⋮** menüsünden açık ya da koyu görünümü seçin. Dil sol menüden değişir.

![Koyu görünüm](docs/ekran/tr-koyu.png)

*Ekran görüntüleri sahte bir sunucuyla ve uydurma verilerle alınmıştır.*

## Kurulum (Windows)

1. [python.org](https://www.python.org/downloads/windows/) adresinden **Python 3.13 (64-bit)** kurun. İlk ekranda **Add python.exe to PATH** kutusunu işaretleyin.
2. Bu sayfada **Code → Download ZIP** ile projeyi indirin ve kısa bir klasöre çıkarın, örneğin `C:\drnano-hpc`.
3. `baslat.bat` dosyasına çift tıklayın. İlk açılışta gerekli paketler indirilir; birkaç dakika sürebilir.
4. Panel tarayıcınızda açılır. Siyah pencereyi kapatmayın; panel onunla çalışır.

Windows "bilgisayarınızı korudu" uyarısı gösterirse dosyayı bu sayfadan indirdiğinizden emin olun, sonra **Ek bilgi → Yine de çalıştır** seçeneğini kullanın.

<details>
<summary><b>Linux ve macOS</b> (denenmedi)</summary>

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py
```

</details>

## İlk işinizi gönderin

| | Adım | Nerede? |
|---|---|---|
| 1 | Kümenin VPN'ine bağlanın | OpenVPN |
| 2 | Giriş yapın | 🔌 Bağlan |
| 3 | **GPU testi** şablonunu seçip **Kuyruğa gönder**'e basın | 🚀 Yeni İş |
| 4 | İşiniz bitene kadar takip edin; panel kapansa da iş sürer | 📋 İşlerim |
| 5 | Sonucu indirin | 📁 Dosyalarım |

Aynı adımları komutlarla ve bir çiçek sınıflandırma modeliyle görmek için: [hpc-first-step](https://github.com/SevdanurGENC/hpc-first-step)

## Güvenlik

- **Parola:** Yalnızca bağlanırken kullanılır; panelin dosyalarına ya da günlüğe yazılmaz. İsterseniz Windows Kimlik Bilgisi Yöneticisi'nde hatırlanır ve tek tıkla unutulur. Ortak bilgisayarda bu seçeneği kullanmayın.
- **Sunucu kimliği:** Siz onaylamadan parola gönderilmez. Kimlik sonradan değişirse bağlantı reddedilir.
- **Yalnızca sizin bilgisayarınız:** Panel `127.0.0.1` üzerinde açılır. Streamlit kullanım istatistikleri kapalıdır.
- **Sınırlı yetki:** Yalnızca kendi `home` ve `scratch` klasörlerinizde çalışır; klasör silmez. Rehberdeki **Çalıştır** düğmeleri sabit bir listeden gelir.
- **Kişisel veriler:** Kullanıcı adı, parolasız bağlantı kayıtları, son klasör, onaylı sunucu kimlikleri ve takip edilen işler `veri/` klasöründe tutulur. `.gitignore` bu klasörü dışarıda bırakır. Paneli ZIP yapıp paylaşacaksanız `veri/` klasörünü siz çıkarın.
- **Kaldırmadan önce:** Bağlan sayfasında kayıtlı bağlantınızı silin; kasadaki parola da silinir.

## Bilinen sınırlar

- Windows 10 ile gerçek TRUBA üzerinde bağlanma, iş listesi ve iptal denendi. Öteki bölümler şimdilik sahte bir SSH/Slurm sunucusuyla denendi.
- Yalnızca parola ile giriş vardır; SSH anahtarı ve ikinci doğrulama adımı desteklenmez.
- Tarayıcı sayfasını yenilemek bağlantıyı kapatır. Kuyruktaki işler etkilenmez.
- Dosyalar tek tek aktarılır; klasör indirme yoktur. Kesilen yüklemeler baştan başlar.
- Görünüm menüsündeki adlar (Light, Dark, System) İngilizcedir; menü Streamlit'e aittir.

## Klasör yapısı

```text
baslat.bat      Çift tıklayıp başlatın
app.py          Uygulamanın girişi
panel/          Kod
  sayfalar/     Ekranlar
  diller/       Türkçe ve İngilizce metinler
  profiller/    Küme bilgileri
  sablonlar/    Hazır iş şablonları
tests/          Sahte sunucuyla testler
```

## Başka bir küme eklemek

Sunucular, kuyruklar, sınırlar ve modüller `panel/profiller/truba_arf.py` dosyasındadır. Bunu kopyalayıp düzenleyin, sonra `panel/profiller/__init__.py` içindeki `ETKIN` satırını değiştirin. Arayüz metinleri TRUBA için yazıldığından `panel/diller/` altındaki metinleri de gözden geçirin.

## Geliştirme

```bash
pip install pytest
python -m pytest tests
```

Değişiklikler: [CHANGELOG.md](CHANGELOG.md)

Hazırlayan: **Dr Nano** · [sevdanurgenc.com](https://www.sevdanurgenc.com)
