# Rapor göstergeleri: tanım, repodaki hesap, savunmada sorulacaklar

SPK denetleme raporları ve bilirkişi raporları aşağıdaki göstergeleri kullanır. Raporun kendi tanımı farklı olabilir. Her dosyada önce raporun tanımını bul, sonra repodaki hesapla karşılaştır. Fark varsa nedenini (tanım, dönem, veri) not et.

| Gösterge | Repodaki hesap (komut / kolon) | Savunmada sorulacak |
|---|---|---|
| **İşlem payı / alış-satış payı** | `islem` → `alis_payi_%`, `satis_payi_%` (adet bazında, toplam hacme oran) | Pay adet mi, tutar mı, işlem sayısı mı? Müvekkilin tek başına payı ne, grubun payından müvekkil çıkarılınca ne kalıyor? |
| **Sıralama ("en fazla işlem yapan")** | `sira`, `muvekkil_kiyas` | Bir sonraki yatırımcıyla fark ne? Müvekkil, grup dışındaki büyük yatırımcılardan ayrışıyor mu? |
| **Fiyat yükseltici işlem (FY)** | `fy_adet`, `fy_payi_piyasa_%`, `fy_orani_kendi_alislari_%`; aktif taraf verisi yoksa yaklaşık hesap | Rapor FY'yi aktif taraf verisiyle mi tanımlamış? Müvekkilin alışları içinde FY oranı piyasa medyanından yüksek mi? (`kiyas` tablosu) |
| **Fiyata katkı** | `fiyata_yukari_katki_TL`, `yukselis_katki_payi_%` | Fiyattaki toplam yükselişin ne kadarı müvekkilin işlemlerinden geliyor? |
| **Kendinden kendine işlem (KKİ)** | `kki_adet`: alıcı ve satıcı aynı kişi (aynı kişinin farklı hesapları dahil) | KKİ farklı aracı kurumlardaki hesaplar arasında mı, aynı hesapta mı? Bilinçli mi, algoritmik/teknik bir sonuç mu? |
| **Karşılıklı (grup içi) işlem** | `grup_ici_alis_orani_%`, `karsi_taraf` sayfası | Müvekkilin karşı tarafları kimler? Grup üyeleriyle işlemi var mı, yoksa karşı tarafları dağınık piyasa katılımcıları mı? |
| **Kapanışa yakın işlem** | `kapanisa_yakin_*` (eşik `--kapanis`, varsayılan 17:55) | Kapanış seansında müvekkilin emirleri kapanış fiyatını belirlemiş mi? |
| **Emir payı** | `emir` → `emir_payi_%` | Emirler toplamı içinde müvekkilin payı; grup dışındaki büyük yatırımcılarla karşılaştırma |
| **Emir iptali** | `iptal_orani_kendi_%`, `iptal_payi_piyasa_%`, `iptal_edilen_emir_medyan_omur_sn` | İptal edilen emirler ne kadar süre bekledi? Saniyeler içinde iptal mi, saatler sonra mı? Piyasa genelinde iptal oranı ne? |
| **İşleme dönüşme oranı** | `isleme_donusme_orani_%` | Düşük oran tek başına manipülasyon göstermez; kademeli limit emir veren her yatırımcıda düşük olabilir. Kıyas yap. |
| **İptal sonrası 1 dakika** | `emir --islemler ... --saniye 60` | İptalden sonra ters yönde işlem var mı? Kaç iptalde? |
| **Endeks dışı hareket** | `fiyat --endeks` | Dönem seçimi değişince fark kapanıyor mu? Sektör endeksiyle de karşılaştır. |
| **KAP açıklamaları** | `fiyat --kap` | Fiyat artışı açıklamadan önce mi başlamış? Önceyse KAP savunması zayıflar; dürüst değerlendir. |
| **Menfaat** | `islem` → `menfaat` sayfası (dönemsel portföy yöntemi ve FIFO) | Rapordaki yöntem hangisi? Dönem sonu değerlemesi hangi fiyatla yapılmış? Komisyon düşülmüş mü? Menfaat grup için mi, kişi için mi hesaplanmış? |
| **Dönem duyarlılığı** | `donem_duyarliligi` sayfası (haftalık) | Müvekkilin ağırlığı tüm dönemde mi var, yoksa fiyat artışının yaşanmadığı haftalarda mı yoğunlaşıyor? |

## Grup bağına ilişkin tespitler (veriyle değil belgeyle karşılanır)

Raporlarda grup üyeliği genellikle şu bağlara dayandırılır. Her biri için müvekkil özelinde ayrı satır aç:
- Akrabalık, arkadaşlık, aynı işyerinde çalışma
- Vekaletname ile hesap kullandırma
- Hesaplar arası para transferi (virman, havale, EFT): tutar, tarih, açıklama, işlemlerle zaman ilişkisi
- Aynı IP adresinden ya da aynı cihazdan emir iletimi: hangi gün, kaç emir, IP'nin niteliği (ev, işyeri, mobil operatörün ortak IP'si)
- Aynı aracı kurum ya da aynı müşteri temsilcisi
- Eş zamanlı emirler: `emir` dökümünde müvekkilin emirleri ile grup emirlerinin zaman yakınlığı

`pdf` komutu rapordaki bu kavramların geçtiği cümleleri listeler (`kavramlar` sayfası).
