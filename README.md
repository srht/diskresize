## Disk Analyzer (Windows Disk Usage Aracı)

Bu proje, Windows üzerinde belirli bir sürücü veya klasörde en çok yer kaplayan klasör ve dosyaları bulmak için yazılmış Python tabanlı bir komut satırı aracıdır.

### Kurulum

- Bilgisayarında Python 3 kurulu olmalı.
- Proje klasörüne (`disk_analyzer.py` dosyasının olduğu yere) gel:

```bash
cd d:\CustomDocs\Projects\diskresize
```

### Temel Kullanım

- Belirli bir sürücü veya klasörü tara:

```bash
# Örnek: D: sürücüsünde en büyük 50 dosya + klasör
python disk_analyzer.py --path D:\ --top 50 --type both

# Örnek: Belirli klasörde sadece klasörleri göster
python disk_analyzer.py --path D:\Oyunlar --top 20 --type folders
```

- `--path` parametresini vermezsen:
  - Mevcut sürücüleri listeler (C:\, D:\ vb.) ve numara seçebilirsin.
  - İstersen manuel klasör yolu da yazabilirsin.

### Önemli Parametreler

- **`--top N`**: En büyük N öğeyi gösterir (varsayılan: 30).
- **`--type folders|files|both`**: Sadece klasörler, sadece dosyalar veya ikisi birden.
- **`--depth`**: Maksimum klasör derinliği (0 = sadece kök, 1 = kök + 1 seviye altı, vb.).
- **`--min-size-mb`**: Bu boyuttan (MB) küçük klasör/dosyaları listede gösterme.

### Raporu Dosyaya Yazma

Sonuçları CSV veya JSON olarak dışa aktarabilirsin:

```bash
# CSV çıktı
python disk_analyzer.py --path D:\ --top 50 --output report.csv

# JSON çıktı
python disk_analyzer.py --path D:\ --top 50 --output report.json
```

`--output-format` ile formatı zorunlu da belirtebilirsin (`csv` veya `json`).

### Silme (Güvenli Mod)

Varsayılan davranış **sadece rapor üretmektir**. Hiçbir şey silinmez.

Listeledikten sonra seçim yaparak silmek için:

```bash
python disk_analyzer.py --path D:\ --top 30 --delete --confirm-each
```

- Önce tabloyu gösterir (Tür, Boyut, %, Yol).
- Ardından senden **indeks** girmeni ister: `1,3,5` gibi.
- `--confirm-each` varsa her öğe için ekstra onay sorar (`E/h`).
- Klasörleri `shutil.rmtree`, dosyaları `os.remove` ile siler; hata durumlarını (izin vb.) yakalar ve ekrana yazar.

### Uyarılar ve Erişim Hataları

Tarama sırasında bazı sistem dosyalarının boyutu okunamayabilir (örneğin `C:\ProgramData\Microsoft\Windows\Containers\...` altında yer alanlar). Bu durumda program şu tarz bir uyarı yazar:

```text
Uyarı: Boyut okunamadı: C:\ProgramData\Microsoft\Windows\Containers\BaseImages\...\splwow64.exe
```

Bu bir **hata değildir**; sadece ilgili dosyanın boyutu okunamadığı için atlandığı anlamına gelir. Tarama normal şekilde devam eder.

Bu tür konumları hiç taramamak istersen, `--extra-ignore` ile komple klasörleri hariç tutabilirsin:

```bash
python disk_analyzer.py --path C:\ --extra-ignore "C:\ProgramData\Microsoft\Windows\Containers"
```

Birden fazla klasör ekleyebilirsin:

```bash
python disk_analyzer.py --path C:\ --extra-ignore "C:\ProgramData\Microsoft\Windows\Containers" "C:\Temp"
```

### Varsayılan Ignore Klasörleri

Windows sistem klasörlerini yanlışlıkla silmemek ve gereksiz yere taramamak için bazı klasörler varsayılan olarak yok sayılır:

- `C:\Windows`
- `C:\Program Files`
- `C:\Program Files (x86)`
- `C:\$Recycle.Bin`

Bu davranışı kapatmak istersen:

```bash
python disk_analyzer.py --path C:\ --no-default-ignore
```

### Örnek Senaryolar

- **D: sürücüsündeki büyük oyun klasörlerini bulmak:**

```bash
python disk_analyzer.py --path D:\ --top 50 --type folders
```

- **Sadece gerçekten büyük öğeleri görmek (örneğin 1 GB üzeri):**

```bash
python disk_analyzer.py --path D:\ --min-size-mb 1024 --top 100
```

- **C: sürücüsünde, sistem klasörleri hariç, en büyük 30 dosya+klasör:**

```bash
python disk_analyzer.py --path C:\ --top 30 --type both
```

