# Veri biçimleri

Araçlar Excel (.xlsx/.xls) ve CSV okur. Başlıklar otomatik eşlenir (Türkçe karakter, boşluk ve büyük/küçük harf farkı önemsizdir). Eşleşmeyen başlık için:

```
--kolon fiyat="Gerçekleşme Fiyatı (TL)" --kolon alici="Alıcı Yatırımcı Kodu"
```

Tanınan yazımların listesi `spk_inceleme/kolonlar.py` içinde. Yeni bir döküm biçimiyle karşılaşınca oraya ekle.

## İşlem dökümü (`--islemler`)
| Ortak ad | Zorunlu | Açıklama |
|---|---|---|
| zaman **ya da** tarih + saat | evet | `02.03.2026 10:15:03` gibi |
| fiyat | evet | `12,34` ya da `12.34` |
| miktar | evet | adet/lot |
| alici, satici | evet | hesap no, yatırımcı kodu ya da kimlik |
| pay | hayır | birden çok pay varsa `--pay KOD` ile seç |
| aktif_taraf | hayır | "Alıcı"/"Satıcı" ya da A/S. Varsa FY hesabı kesinleşir |
| alici_uye, satici_uye | hayır | aracı kurum |
| islem_no | hayır | aynı saniyedeki işlemlerin sırası için |

## Emir dökümü (`--emirler`)
Her satır bir olay: yeni emir, değişiklik, iptal, gerçekleşme.
| Ortak ad | Zorunlu | Açıklama |
|---|---|---|
| zaman ya da tarih + saat | evet | |
| hesap | evet | |
| yon | evet | Alış/Satış, A/S, Buy/Sell |
| miktar | evet | İptal satırında 0 ya da boşsa ilk emrin miktarı kullanılır |
| emir_no | önerilir | Emir ömrü ve iptal miktarı için gerekli |
| olay | önerilir | Yeni / İptal / Değişiklik / Gerçekleşme. Yoksa her satır yeni emir sayılır |
| fiyat, gerceklesen_miktar | hayır | |

## Hesap eşleme (`--hesaplar`)
Raporun "grup" tablosundan hazırlanır. Bir kişinin birden çok hesabı varsa her hesap ayrı satır, `kisi` aynı.
```
hesap,kisi,grup,muvekkil,baslangic_adet
12345,Müvekkil Adı,G1,1,50000
67890,Grup Üyesi A,G1,0,0
```
- `muvekkil`: 1/evet/x ise o kişi müvekkil kabul edilir (`--muvekkil` vermeye gerek kalmaz)
- `baslangic_adet`: dönem başında elde tutulan pay (menfaat hesabı için)
- `mkk` (isteğe bağlı): MKK sicil no. `yasak` komutunda maskeli sicille uyum kontrolü için kullanılır
- Rapordaki grup tespiti olduğu gibi girilir. Müvekkilin gruba dahil edilmesine itiraz ediliyorsa da önce raporun kabulüyle çalıştır, sonra `grup` boş bırakılarak ikinci bir çalıştırma yap ve iki sonucu karşılaştır.

## Endeks (`--endeks`) ve KAP (`--kap`)
```
tarih,kapanis
02.03.2026,10123.45
```
```
tarih,saat,baslik
27.03.2026,18:45,Finansal rapor
```
Saat 18:00 ve sonrası olan açıklamalar ertesi işlem gününe sayılır.

## Karşılaştırılacak kişiler (`--diger-dosya`, `--kisi-dosya`)
`kisi` kolonlu CSV/Excel (yoksa ilk kolon alınır). Örneğin SPK bültenindeki suç duyurusu tablosundaki adlar. Adlar dökümdeki/hesaplar dosyasındaki `kisi` değerleriyle aynı yazılmalı.

## Bağlantı bilgileri (`kanal --bilgiler`)
Hesap ya da kişi başına bir veya birden çok satır. `hesap` veya `kisi` zorunlu; diğerleri hangisi varsa:
```
hesap,temsilci,ip,cihaz,iban,telefon,eposta,adres,uye
12345,T1,10.0.0.5,,TR00...,5550000000,,,ABC Menkul
```
Emir dökümünde IP kolonu varsa o dosya da doğrudan verilebilir (her emir bir satır). IBAN boşluksuz, telefon son 10 haneyle, adres/temsilci Türkçe karakter farkı gözetmeden karşılaştırılır.

## SPK işlem yasakları listesi (`yasak --liste`)
SPK Web Servisleri `IdariYaptirimlar/api/IslemYasaklari` çıktısı (JSON). `--indir` ile listenin tamamı indirilir; isteğe isim yazılmaz. Aynı alan adlarıyla (`unvan, mkkSicilNo, pay, payKodu, kurulKararTarihi, kurulKararNo`) CSV/Excel de olur. Bu çalışma ortamı ws.spk.gov.tr'ye erişemiyorsa liste tarayıcıdan indirilip dosya olarak verilir.
