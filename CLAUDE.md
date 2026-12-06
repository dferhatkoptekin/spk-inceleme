# CLAUDE.md — SPK piyasa dolandırıcılığı dosyalarında çalışma talimatı

Bu repo, Av. Derviş Ferhat Koptekin'in SPKn 107/1 (işlem bazlı piyasa dolandırıcılığı) dosyalarında **şüpheli/sanık müdafii** olarak yürüttüğü incelemeler için hazırlandı. Amaç, SPK denetleme raporundaki tespitleri müvekkil özelinde veriyle sınamak ve savunmayı somut rakamlara dayandırmaktır.

## Gizlilik (her şeyden önce)
- Dosya belgeleri (denetleme raporu, iddianame, işlem/emir dökümleri, ifadeler) **yalnızca** `dosyalar/<dosya-kisa-adi>/` altına konur. Bu klasör `.gitignore`'da; **asla commit edilmez, push edilmez**.
- Analiz çıktıları `dosyalar/<dosya>/cikti/` altına yazılır (`--cikti` ile).
- Web araması, içtihat araması ya da başka bir harici servise **müvekkil ya da üçüncü kişi adı, TCKN, hesap no yazma**. Hukuki kavramla ara.
- Repoya eklenecek her yeni örnek veri sentetik olmalı.
- SPK işlem yasakları listesi yalnız `yasak --indir` ile **tamamı** indirilerek kullanılır; soyada göre arama uç noktası (isim dışarı gider) kullanılmaz. İndirilen liste de `dosyalar/` altında tutulur.

## İş akışı
1. **Belge envanteri.** Dosyada ne var, ne eksik: Kurul kararı ve yazılı başvuru, denetleme raporu ve ekleri, iddianame, bilirkişi raporları, işlem/emir dökümleri, banka/MASAK kayıtları, ifadeler. Eksik elektronik ekler varsa önce bunların talep edilmesini öner.
2. **Rapor taraması.**
   `python -m spk_inceleme pdf --pdf dosyalar/X/rapor.pdf --isim "Müvekkil Adı" --tablolar --cikti dosyalar/X/cikti`
   Müvekkilin geçtiği her cümleyi ve kavram taramasını oku. Raporun müvekkile yüklediği her tespiti tabloya dök: sayfa | tespit | rakam | dayanak (veri/belge) | doğrulanabilir mi.
3. **Hesap eşleme dosyası.** Raporun grup tablosundan `hesaplar.csv` hazırla (biçim: `docs/04-veri-formatlari.md`). Müvekkili `muvekkil=1` ile işaretle.
4. **Veri analizi.**
   - `python -m spk_inceleme islem --islemler ... --hesaplar ... --cikti ...`
   - `python -m spk_inceleme emir --emirler ... --hesaplar ... --islemler ... --cikti ...`
   - `python -m spk_inceleme fiyat --islemler ... --endeks ... --kap ... --cikti ...`
   - `python -m spk_inceleme eszaman --islemler ... --hesaplar ... [--diger-dosya bultendeki_kisiler.csv] --cikti ...`
   - `python -m spk_inceleme kanal --bilgiler ... --hesaplar ... --cikti ...` (temsilci/IP/cihaz/IBAN varsa)
   - `python -m spk_inceleme yasak --liste dosyalar/X/yasaklar.json [--indir] --hesaplar ... --pay KOD --cikti ...`
   - `python -m spk_inceleme pismanlik --menfaat <rapordaki menfaat> [--sebep-olunan <grup payı>] --cikti ...`
   Çıkan `muvekkil_ozeti.md` dosyasını ve Excel sayfalarını oku. Başlık eşleşmezse `--kolon` kullan; yeni yazımı `kolonlar.py`'ye ekle.
5. **Karşılaştırma.** Rapordaki her rakamı yeniden hesaplanan rakamla yan yana koy. Fark varsa nedenini yaz (tanım farkı, dönem farkı, veri farkı, FY hesabının yaklaşık olması). Fark yoksa bunu da söyle: rapordaki rakam doğruysa savunma yorum üzerinden kurulur.
6. **Savunma kontrol listesi.** `docs/03-savunma-kontrol-listesi.md` maddelerini tek tek doldur.
7. **Ön inceleme notu** (aşağıdaki yapı).

## Ön inceleme notu yapısı
1. Dosya künyesi ve inceleme dönemi (2–3 satır)
2. Raporun müvekkile yüklediği tespitler (tablo: sayfa, tespit, rakam)
3. Veriyle yeniden hesaplama ve farklar (tablo)
4. Müvekkili gruptan ve piyasadan ayıran bulgular (kıyas, karşı taraf, pozisyon davranışı)
5. Müvekkil aleyhine kalan bulgular (açıkça yaz; savunma stratejisi bunlara göre kurulur)
6. Grup bağına ilişkin iddialar ve her birine karşı durum
7. Menfaat hesabı (iki yöntem, rapordaki yöntem, fark) ve 107/3 açısından anlamı
8. Talep edilecek belge/veri ve bilirkişi incelemesi için somut sorular
9. Riskler ve açık noktalar

## Hukuki değerlendirme ve atıf kuralları
- Önce `docs/01-hukuki-cerceve.md`'yi oku. Oradaki Yargıtay kararları **aleyhe** işaretli; iddia makamının göstergelerini anlamak için var, dilekçede müvekkil lehine atıf olarak kullanılmaz.
- Sonucu ya da bağlamı müvekkil aleyhine çıkabilecek (iki yönlü) karar atfı yapma. Kararın söylediğinden fazlasını kararın ağzından yazma.
- Pasajın kararın kendi gerekçesi mi, yoksa temyiz/itiraz dilekçesi ya da bilirkişi raporundan alıntı mı olduğunu kontrol et; **sonuç kısmını mutlaka oku** (bkz. CGK 2022/90 örneği).
- Künyeleri atıftan önce doğrula (De Jure `lookup_decisions` ya da Yargı PRO). Doğrulanamayanı "araçla doğrulanamadı" diye belirt.
- Mevzuatın güncel metnini her dosyada yeniden kontrol et.

## Dilekçe yazılacaksa
Kullanıcının şablonu: ortalanmış mahkeme/makam başlığı; DOSYA NO / taraflar / VEKİLİ (müdafi) / KONU künye bloğu; AÇIKLAMALAR; HUKUKİ NEDENLER; SONUÇ VE İSTEM; "(e-imzalıdır)" ibareli imza bloğu. Sade ve kısa anlatım; başlıklı-bölümlü akademik yapı yok. Türkçe metinde çeviri kokan yapıları ve yapay zeka kalıplarını temizle, ama hukuki register'ı ve sabit kalıp ibareleri koru.

## Araç sınırları
- **FY hesabı:** Dökümde aktif taraf bilgisi yoksa fiyat yükseltici işlemler yaklaşık hesaplanır (önceki işlemden yüksek her işlem alıcıya yazılır). Çıktıdaki yöntem notunu nota aktar.
- **Emir defteri:** En iyi alış/satış kademesi, pasif emirlerin kademe payı gibi defter durumuna bağlı göstergeler hesaplanmıyor (defterin her an yeniden kurulmasını gerektirir). Bunlar raporda varsa yalnız belge üzerinden değerlendirilir ya da bilirkişiden istenir.
- **Menfaat:** İki yöntem verilir; raporun yöntemi farklı olabilir. Vergiler ve saklama ücretleri hesaba katılmaz.
- **Eşgüdüm ve bağlantı:** Dolaylı göstergelerdir; tek başına iştirak iradesini göstermez, yokluğu ise lehe tespit olarak nota yazılır. Ad eşleşmesi kimlik eşleşmesi değildir.
- **Etkin pişmanlık hesabı:** Alt sınır ve TCK 62 varsayımıyla örnek hesaptır; "sebep olunan menfaat" yorumu yerleşik değildir (docs/01, 2.1).
- **PDF:** Taranmış sayfalarda OCR kullanılır; rakamlar PDF'in kendisinden teyit edilmeden alıntılanmaz.
- **Bülten ayrıştırma:** Sezgiseldir; kişi adları bültenin kendisinden kontrol edilir. Bültenleri indirme internete bağlı; bu çalışma ortamı spk.gov.tr'ye erişemeyebilir (Yargı PRO `kurum_karari_ara` kurum=spk karar_tipi=bulten ve `spk_icinde_ara` alternatiftir).

## Kurulum ve test
```
pip install -r requirements.txt
python -m spk_inceleme ornek          # ornek_veri/ altına sentetik veri üretir
python -m spk_inceleme islem --islemler ornek_veri/islemler.xlsx --hesaplar ornek_veri/hesaplar.csv --cikti /tmp/cikti
python -m pytest -q
```
