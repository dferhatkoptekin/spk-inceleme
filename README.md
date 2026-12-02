# spk-inceleme

SPK'nın piyasa dolandırıcılığı (SPKn 107/1) gerekçesiyle suç duyurusunda bulunduğu dosyalarda, **müdafi tarafından** denetleme raporunu ve işlem/emir verilerini incelemek için araçlar ve çalışma talimatları.

Repo kod ve yöntem içerir. **Dosya belgeleri repoya konmaz.**

## Ne yapar?
- **Rapor taraması:** Denetleme raporu, iddianame ya da bilirkişi raporu PDF'inden müvekkilin geçtiği cümleleri, sayısal tespitleri ve "virman, IP adresi, vekalet, fiyat yükseltici" gibi kavramları listeler; tabloları CSV'ye çıkarır.
- **İşlem analizi:** İşlem dökümünden yatırımcı bazında alış/satış payı, fiyat yükseltici işlem, fiyata katkı, kendinden kendine ve grup içi işlem, kapanışa yakın işlem, karşı taraf dağılımı, menfaat (iki yöntem) ve müvekkilin diğer aktif yatırımcılarla kıyası.
- **Emir analizi:** Emir payı, iptal oranı, iptal edilen emirlerin ömrü, işleme dönüşme oranı, iptalden sonraki 60 saniyede yapılan işlemler.
- **Fiyat analizi:** Endeksle karşılaştırma, KAP açıklamaları etrafındaki fiyat ve hacim hareketi.
- **Bülten:** SPK bülteninin "Suç Duyuruları" bölümünden karar tarihi/sayısı, dayanak madde, pay kodu ve isim ayıklama.

## Hızlı başlangıç
```
pip install -r requirements.txt
python -m spk_inceleme ornek
python -m spk_inceleme islem --islemler ornek_veri/islemler.xlsx --hesaplar ornek_veri/hesaplar.csv --cikti cikti
```

## Klasörler
```
spk_inceleme/   Python paketi (komutlar: islem, emir, fiyat, pdf, bulten, ornek)
docs/           Hukuki çerçeve, gösterge sözlüğü, savunma kontrol listesi, veri biçimleri
tests/          Testler
dosyalar/       (git dışı) Gerçek dosya belgeleri ve çıktılar burada tutulur
ornek_veri/     (git dışı) `ornek` komutuyla üretilen sentetik veri
```

Claude ile çalışırken talimatlar `CLAUDE.md` dosyasında.
