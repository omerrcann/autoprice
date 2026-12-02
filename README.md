# 🚗 AutoPrice Predictor

**AutoPrice Predictor**, Türkiye ikinci el otomobil piyasasındaki araç fiyatlarını tahmin etmek amacıyla geliştirilmiş, uçtan uca (**end-to-end**) bir veri mühendisliği ve makine öğrenmesi projesidir.

Proje; **veri toplama, veri temizleme, özellik mühendisliği, model eğitimi ve interaktif web arayüzü** aşamalarının tamamını kapsar.

[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://autoprice-vzatmdcncah4utunhcto5u.streamlit.app/)

---

## 🏗️ Proje Mimarisi

Proje temel olarak dört ana aşamadan oluşmaktadır:

### 1. Dinamik Web Scraping — Selenium

İlan sitelerindeki dinamik HTML yapıları, tutarsız CSS sınıfları ve iç içe geçmiş özellik tabloları veri toplama sürecinde çeşitli zorluklar oluşturmuştur.

Bu problemleri aşmak için:

* **Selenium** ve **WebDriver Manager** kullanıldı.
* Dinamik DOM yapıları için **XPath** ve **CSS Selectors** kullanıldı.
* İlan sayfaları arasında gezinmek için otomatik tarama sistemi geliştirildi.
* Bağlantı kopmaları ve olası bellek problemlerine karşı **Auto-Save** mekanizması oluşturuldu.
* Toplanan her ilan, veri kaybını önlemek amacıyla CSV dosyasına **append** modunda kaydedildi.

---

### 2. Veri Temizleme ve Feature Engineering — Pandas & Regex

Toplanan ham veriler, doğrudan makine öğrenmesi modelinde kullanılabilecek durumda değildi.

Karşılaşılan temel problemler:

* Birleşik veya indirimli fiyat etiketleri
* String formatındaki kilometre değerleri
* Eksik veya tutarsız veriler
* Piyasa dışı aykırı değerler (outliers)
* Kategorik değişkenlerin metin formatında bulunması

Bu problemleri çözmek için:

* **Pandas** ile veri temizleme ve filtreleme işlemleri gerçekleştirildi.
* **Regex** kullanılarak metin içerisindeki sayısal veriler ayrıştırıldı.
* Piyasa dışı değerler filtrelenerek veri setinden çıkarıldı.
* Model için gerekli kategorik ve sayısal değişkenler hazırlandı.

---

### 3. Makine Öğrenmesi — Random Forest Regressor

Model geliştirme süreci iki temel aşamada gerçekleştirildi.

#### İlk Model

İlk aşamada yalnızca temel araç özellikleri kullanıldı:

* Model
* Yıl
* Kilometre

İlk modelin sonuçları:

| Metrik |      Sonuç |
| ------ | ---------: |
| RMSE   | 796.620 TL |
| R²     |      0.126 |

Bu sonuçlar, yalnızca temel araç özelliklerinin fiyat değişkenliğini yeterince açıklayamadığını gösterdi.

#### Feature Engineering ve Optimizasyon

Model performansını artırmak amacıyla scraper genişletildi ve aşağıdaki değişkenler veri setine dahil edildi:

* Marka
* Seri
* Model
* Donanım Paketi
* Vites Tipi
* Yakıt Tipi
* Yıl
* Kilometre

Kategorik değişkenler için **One-Hot Encoding** uygulanarak modelin kullanımına uygun hale getirildi.

#### Final Model

Feature Engineering sonrasında model performansında önemli bir iyileşme elde edildi:

| Metrik |  İlk Model |    Final Model |
| ------ | ---------: | -------------: |
| RMSE   | 796.620 TL | **323.025 TL** |
| R²     |      0.126 |      **0.737** |

Bu sonuçlarla modelin fiyat değişkenliğini açıklama kapasitesi önemli ölçüde artırılmıştır.

#### Çapraz Doğrulama ile Yeniden Değerlendirme

Yukarıdaki sonuçlar tek bir rastgele train/test bölmesinden (190 test ilanı) geliyordu. 949 ilanlık küçük bir veride bu tek sayı şansa çok bağlı. Bu yüzden modelleri **tekrarlı 5-fold çapraz doğrulama** ile (5 kat × 3 tekrar = 15 farklı test seti) yeniden karşılaştırdım ve bir **baseline** ekledim:

| Model | R² | MAE | RMSE | Yüzde hata (MAPE) |
| --- | ---: | ---: | ---: | ---: |
| Baseline: medyan fiyat | -0.053 ± 0.020 | 434,269 TL | 650,821 TL | %47.6 |
| Ridge (log fiyat) ✅ | 0.840 ± 0.051 | 140,101 TL | 252,465 TL | %13.4 |
| Random Forest (ilk versiyon) | 0.817 ± 0.052 | 159,017 TL | 269,682 TL | %15.5 |
| Random Forest (log fiyat + nadir gruplama) | 0.766 ± 0.062 | 170,294 TL | 305,675 TL | %16.0 |
| HistGradientBoosting (log fiyat) | 0.830 ± 0.045 | 145,120 TL | 259,848 TL | %13.9 |

Bu karşılaştırmadan çıkanlar:

* **Baseline şart:** Herkese medyan fiyatı söyleyen model ~%48 hata yapıyor. Diğer modellerin gerçekten bir şey öğrendiği ancak bununla kıyaslanınca görülüyor.
* **Tek bölme yanıltıcıydı:** İlk Random Forest, tek bölmede R² 0.737 almıştı. 15 test setinin ortalamasında **0.817** alıyor.
* **Basit model kazandı:** Fiyatın logaritması üzerinde kurulan **Ridge regresyon** en düşük hatayı verdi (R² **0.840**, ortalama **%13.4** hata). Araç fiyatı yaşla ve kilometreyle *yüzdesel* düştüğü için log ölçekte ilişki neredeyse doğrusal. Model dosyası da 9.6 MB'tan birkaç KB'a indi.
* **Nadir donanımlar:** 502 farklı donanımın 328'i veride tek bir kez geçiyor. 5'ten az görülen değerler tek bir "nadir" kategoride toplandı, böylece model tek ilanları ezberlemiyor ve uygulamada görülmemiş bir değer gelince hata vermiyor.

Not: Model seçimi aynı CV sonuçlarına bakarak yapıldığı için tablodaki skor hafif iyimser olabilir. Daha sağlam bir değerlendirme için ayrı bir test seti ya da iç içe (nested) CV gerekir.

---

### 4. İnteraktif Web Arayüzü — Streamlit

Seçilen model, kodlama adımlarıyla birlikte tek bir **scikit-learn Pipeline** olarak `model.joblib` dosyasına kaydedildi ve **Streamlit** tabanlı bir web uygulamasına entegre edildi. Uygulama ham girdiyi doğrudan modele veriyor; tahminin yanında modelin tipik hata payıyla bir aralık da gösteriliyor.

Uygulamada:

* Araç marka seçimi
* Seriye göre dinamik filtreleme
* Donanım paketine göre filtreleme
* Araç özelliklerinin girilmesi
* Tahmini araç fiyatının hesaplanması

gibi işlemler gerçekleştirilebilmektedir.

Arayüzdeki filtreler, seçilen markaya bağlı olarak ilgili seri ve donanım seçeneklerini dinamik olarak günceller.

---

## 🧰 Kullanılan Teknolojiler

| Alan             | Teknolojiler                          |
| ---------------- | ------------------------------------- |
| Veri Toplama     | Python, Selenium, WebDriver Manager   |
| Veri İşleme      | Pandas, NumPy, Regex                  |
| Makine Öğrenmesi | Scikit-Learn, Random Forest Regressor |
| Model Kaydetme   | Joblib                                |
| Web Arayüzü      | Streamlit                             |
| Veri Formatı     | CSV                                   |

---

## 📂 Proje Akışı

```text
Web Scraping
     │
     ▼
Raw Data (CSV)
     │
     ▼
Data Cleaning
     │
     ▼
Feature Engineering
     │
     ▼
One-Hot Encoding
     │
     ▼
Tekrarlı 5-fold CV ile model seçimi
     │
     ▼
Pipeline (model.joblib)
     │
     ▼
Streamlit Web Application
     │
     ▼
Estimated Vehicle Price
```

---

## 🚀 Kurulum

### 1. Repoyu Klonlayın

```bash
git clone https://github.com/omerrcann/autoprice.git
cd autoprice
```

### 2. Gerekli Kütüphaneleri Yükleyin

```bash
pip install -r requirements.txt

# Modeli yeniden eğitmek ve CV sonuçlarını üretmek için:
python model_training.py

# Veriyi yeniden toplamak için (ayrıca): pip install selenium webdriver-manager
```

### 3. Web Uygulamasını Başlatın

```bash
streamlit run app.py
```

Uygulama başlatıldıktan sonra Streamlit tarafından sağlanan lokal adres üzerinden web arayüzüne erişebilirsiniz.

---

## 📊 Model Performansı

Seçilen model: **Ridge (log fiyat)** (tekrarlı 5-fold CV, 15 test seti ortalaması)

**R² Score:** `0.840 ± 0.051`

**MAE:** `140,101 TL` · **Ortalama yüzde hata:** `%13.4`

Tüm modellerin sonuçları `reports/metrics.json` dosyasında.

## ⚖️ Veri Toplama Notu

Veriler eğitim amaçlı, düşük hızda (sayfa başına birkaç saniye bekleyerek) toplandı. Scraper'ı yeniden çalıştırmadan önce sitenin kullanım koşullarını ve `robots.txt` dosyasını kontrol etmek gerekir.

---

## 📌 Proje Özeti

AutoPrice Predictor; gerçek dünyadan veri toplama, ham veriyi temizleme, özellik mühendisliği, makine öğrenmesi modeli geliştirme ve modeli kullanıcıların erişebileceği bir web uygulamasına dönüştürme süreçlerini tek bir proje içerisinde birleştirmektedir.

Projenin temel amacı, Türkiye ikinci el otomobil piyasasındaki araç özelliklerinden yararlanarak **tahmini araç fiyatı** üretmektir.
