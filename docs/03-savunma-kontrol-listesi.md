# Savunma kontrol listesi (şüpheli/sanık müdafii)

Her dosyada sırayla ilerle; her madde için sonucu ve dayanağını (belge, sayfa, tablo) yaz.

## A. Usul
- [ ] SPK'nın yazılı başvurusu (SPKn 115/1) dosyada mı? Kurul Karar Organı kararının tarihi ve sayısı
- [ ] Başvurunun kapsamı (kişiler, pay, inceleme dönemi) ile iddianamenin kapsamı örtüşüyor mu?
- [ ] Denetleme raporunun tamamı ve **elektronik ekleri** (işlem ve emir dökümleri, Excel/CSV) dosyada mı? Yoksa talep et: araçların çalışması bu verilere bağlı
- [ ] Soruşturmada kısıtlama kararı var mı (CMK 153)? Hangi belgelere erişilemiyor?
- [ ] Zamanaşımı: suç tarihi, kesen işlemler, 8/12 yıllık süreler
- [ ] Kurul personelinin ifade sırasında hazır bulunması (115/3) ve bunun tutanağa geçişi
- [ ] Bilirkişi: heyetin uzmanlık alanları; raporun SPK raporunu tekrar edip etmediği; müvekkile özgü değerlendirme yapılıp yapılmadığı

## B. İnceleme dönemi ve piyasa
- [ ] Dönem başlangıç ve bitiş tarihleri neye göre seçilmiş?
- [ ] Endeks ve sektör endeksiyle karşılaştırma (`fiyat --endeks`)
- [ ] KAP açıklamaları ve zamanlaması (`fiyat --kap`)
- [ ] Dönem kaydırıldığında tespitler değişiyor mu? (`islem --baslangic/--bitis`, `donem_duyarliligi`)

## C. Müvekkilin işlemleri (veri)
- [ ] Rapordaki her sayısal tespiti listele: sayfa, ifade, rakam (`pdf --isim`)
- [ ] Aynı rakamı dökümden yeniden hesapla (`islem`, `emir`); farkları tabloya yaz
- [ ] Müvekkilin tek başına payları ve sıralaması; grup toplamından müvekkil çıkarılınca kalan
- [ ] Müvekkilin göstergelerinin piyasadaki diğer aktif yatırımcılarla kıyası (`muvekkil_kiyas`)
- [ ] Karşı taraf dağılımı: grup üyeleriyle işlem oranı (`karsi_taraf`)
- [ ] KKİ var mı; varsa nedeni (farklı kurumlardaki hesaplar, otomatik emirler vb.)
- [ ] Emir iptali: oran, emir ömrü, iptal sonrası işlemler
- [ ] Pozisyon davranışı: net alıcı mı, gün içi al-sat mı, pay elde tutulmuş mu, dönem sonrasında ne olmuş?
- [ ] Menfaat: iki yöntemle hesapla, rapordaki rakam ve yöntemle karşılaştır

## D. Grup bağı (belge)
- [ ] Rapordaki her bağ iddiası için ayrı satır: akrabalık, vekalet, para transferi, IP, adres, müşteri temsilcisi
- [ ] Para transferlerinin tarihi ve tutarı işlemlerle ilişkili mi? Açıklaması ne (borç, aile içi ödeme vb.)?
- [ ] Eş zamanlı emir iddiası varsa emir dökümünden zaman farklarını çıkar
- [ ] Karşı taraf eşleşmesi, eşzamanlı işlem ve rol paylaşımı (`eszaman`; bültendeki kişilerle `--diger-dosya`)
- [ ] Ortak temsilci / IP / cihaz / IBAN / adres (`kanal`); sıfır ortaklık da nota lehe tespit olarak yazılır
- [ ] Müvekkil ve listedeki kişiler başka paylarda SPK işlem yasağı almış mı, kimlerle birlikte? (`yasak`)
- [ ] Müvekkilin grup üyeleriyle iletişimine dair delil (yazışma, HTS) var mı, yok mu?

## E. Amaç (yanıltıcı izlenim)
- [ ] Müvekkilin yatırım geçmişi: bu payda ve diğer paylarda önceki işlemleri, tipik işlem büyüklüğü
- [ ] Finansal kapasite ve fonların kaynağı
- [ ] Yatırım gerekçesi: şirket hakkında bilgi, analist raporları, KAP, sektör haberleri
- [ ] İşlem kalıbının olağan yatırımcı davranışıyla açıklanabilirliği (kademeli limit emirler, maliyet ortalaması vb.)

## F. Strateji notları
- [ ] Etkin pişmanlık (107/3) hesabı: menfaatin iki katı, asgari 500.000 TL; evreye göre indirim. Müvekkille karar verilmeden önce menfaat rakamı netleştirilmeli. `pismanlik` komutu ödeme senaryolarını ("elde edilmesine sebep olunan menfaat" dahil) ve evrelere göre sonuç cezayı, erteleme/HAGB eşiğiyle birlikte gösterir
- [ ] Kurul karar tarihi ve sayısı (`yasak --pay KOD`): idari dava süresi ve 107/3 evresi için
- [ ] İdari tedbirler (işlem yasağı, lisans iptali) ve bunlara karşı idari yargı süreleri ayrıca takip edilmeli
