"""Komut satırı: python -m spk_inceleme <komut> [seçenekler]

Komutlar:
  islem   İşlem dökümünden yatırımcı göstergeleri, müvekkil kıyası, karşı taraflar, menfaat
  emir    Emir dökümünden emir payı, iptal, dönüşüm oranı, iptal sonrası işlemler
  fiyat   Endeks karşılaştırması ve KAP açıklamaları etrafında fiyat/hacim
  pdf     Rapor PDF'inden metin/tablo çıkarma, müvekkilin geçtiği yerler, kavram taraması
  bulten  SPK bülteninden suç duyurusu bölümünü ayıklama, isim arama
  eszaman Müvekkil ile listedeki kişiler: karşı taraf eşleşmesi, eşzamanlı işlem, rol paylaşımı
  kanal   Ortak temsilci / IP / cihaz / IBAN / adres kontrolü
  pismanlik SPKn 107/3 ödeme tutarı ve evrelere göre ceza senaryoları
  yasak   SPK işlem yasakları listesi: indirme ve kişi/pay çapraz kontrolü
  ornek   Sentetik örnek veri üretme (test ve deneme için)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

from . import bulten, emirler, eszamanlilik, fiyat, islemler, ortak_kanal, pismanlik, rapor, rapor_pdf, yasaklar


def _kolon_esle(degerler: list[str] | None) -> dict[str, str]:
    esle = {}
    for d in degerler or []:
        if "=" not in d:
            raise SystemExit(f"--kolon biçimi ortak_ad=Başlık olmalı: {d}")
        k, v = d.split("=", 1)
        esle[k.strip()] = v.strip()
    return esle


def _muvekkil_bul(arg: str | None, hesaplar: pd.DataFrame | None) -> str | None:
    if arg:
        if hesaplar is not None and arg in set(hesaplar["hesap"]):
            return hesaplar.loc[hesaplar["hesap"] == arg, "kisi"].iloc[0]
        return arg
    if hesaplar is not None and hesaplar["muvekkil"].any():
        return hesaplar.loc[hesaplar["muvekkil"], "kisi"].iloc[0]
    return None


def komut_islem(a: argparse.Namespace) -> None:
    ayar = islemler.Ayarlar(kapanis_baslangic=a.kapanis, kiyas_asgari_pay=a.kiyas_asgari_pay)
    hesaplar = islemler.hesaplari_yukle(a.hesaplar)
    ham = islemler.islemleri_yukle(a.islemler, _kolon_esle(a.kolon))
    if a.pay:
        ham = ham[ham["pay"] == a.pay]
    onceki = ham.iloc[0:0]
    if a.baslangic:
        bas = pd.to_datetime(a.baslangic, dayfirst=True)
        onceki = ham[ham["zaman"] < bas]
        ham = ham[ham["zaman"] >= bas]
    if a.bitis:
        ham = ham[ham["zaman"] < pd.to_datetime(a.bitis, dayfirst=True) + pd.Timedelta(days=1)]
    df, yontem = islemler.hazirla(ham, hesaplar, ayar)
    ozet = islemler.yatirimci_ozeti(df, ayar)
    grup = islemler.grup_ozeti(ozet)
    sayfalar = {"yatirimci_ozeti": ozet, "grup_ozeti": grup, "gunluk": islemler.gunluk(df)}
    kisi = _muvekkil_bul(a.muvekkil, hesaplar)
    md = ""
    if kisi:
        if kisi not in ozet.index:
            raise SystemExit(f"Müvekkil '{kisi}' dökümde bulunamadı. Hesap/kişi adını kontrol edin.")
        kiyas = islemler.kiyas(ozet, kisi, ayar)
        karsi = islemler.karsi_taraf(df, kisi)
        bas_adet = 0.0
        if hesaplar is not None:
            bas_adet = float(hesaplar.loc[hesaplar["kisi"] == kisi, "baslangic_adet"].sum())
        bas_fiyat = a.baslangic_fiyat
        if not onceki.empty:
            # Dönem kısaltıldıysa: dönem başı pozisyonu = dosyadaki başlangıç adedi + önceki günlerdeki net alım;
            # dönem başı fiyatı = dönemden önceki son işlem fiyatı (ayrıca verilmediyse).
            ob = islemler.bacaklar(islemler.kimlik_ekle(onceki, hesaplar))
            ob = ob[(ob["kisi"] == kisi) & ~ob["kki"]]
            bas_adet += ob.loc[ob["yon"] == "A", "miktar"].sum() - ob.loc[ob["yon"] == "S", "miktar"].sum()
            if bas_fiyat is None:
                bas_fiyat = float(onceki["fiyat"].iloc[-1])
        menf = islemler.menfaat(df, kisi, baslangic_adet=bas_adet, baslangic_fiyat=bas_fiyat,
                                bitis_fiyat=a.bitis_fiyat, komisyon_orani=a.komisyon)
        izlenecek = [kisi] + [k for k in ozet.index[:5] if k != kisi]
        sayfalar.update({
            "muvekkil_kiyas": kiyas, "karsi_taraf": karsi,
            "gunluk_paylar": islemler.gunluk_paylar(df, izlenecek),
            "donem_duyarliligi": islemler.donem_duyarliligi(df, kisi, a.donem),
            "menfaat": pd.DataFrame([{k: v for k, v in menf.items() if k != "notlar"}]),
            "muvekkil_islemleri": islemler.bacaklar(df).query("kisi == @kisi"),
        })
        md = rapor.muvekkil_ozeti_md(kisi, df, ozet, yontem, kiyas, karsi, menf, grup)
    sayfalar["notlar"] = pd.DataFrame({"not": [yontem, f"Kapanışa yakın eşik: {a.kapanis}"]})
    cikti = Path(a.cikti)
    rapor.excel_yaz(cikti / "islem_analizi.xlsx", sayfalar)
    if md:
        (cikti / "muvekkil_ozeti.md").write_text(md, encoding="utf-8")
        print(md)
    else:
        print(ozet.head(15).to_string())
    print(f"\nKaydedildi: {cikti / 'islem_analizi.xlsx'}")


def komut_emir(a: argparse.Namespace) -> None:
    hesaplar = islemler.hesaplari_yukle(a.hesaplar)
    em = emirler.kisi_ekle(emirler.emirleri_yukle(a.emirler, _kolon_esle(a.kolon)), hesaplar)
    oz = emirler.emir_ozeti(em)
    sayfalar = {"emir_ozeti": oz}
    kisi = _muvekkil_bul(a.muvekkil, hesaplar)
    if kisi and a.islemler:
        df, _ = islemler.hazirla(islemler.islemleri_yukle(a.islemler, _kolon_esle(a.islem_kolon)), hesaplar)
        ayrinti, ozet_ip = emirler.iptal_sonrasi_islemler(em, islemler.bacaklar(df), kisi, a.saniye)
        sayfalar.update({"iptal_sonrasi_ozet": ozet_ip, "iptal_sonrasi_ayrinti": ayrinti})
        print(ozet_ip.to_string(index=False) if not ozet_ip.empty else f"'{kisi}' adına iptal edilmiş emir yok.")
    cikti = Path(a.cikti)
    rapor.excel_yaz(cikti / "emir_analizi.xlsx", sayfalar)
    goster = oz[oz["kisi"] == kisi] if kisi else oz.head(20)
    print(goster.to_string(index=False))
    print(f"\nKaydedildi: {cikti / 'emir_analizi.xlsx'}")


def komut_fiyat(a: argparse.Namespace) -> None:
    sayfalar = {}
    df = islemler.islemleri_yukle(a.islemler, _kolon_esle(a.kolon))
    gunluk = islemler.gunluk(df)
    sayfalar["gunluk"] = gunluk
    if a.endeks:
        endeks = fiyat.seri_yukle(a.endeks)
        tablo, ozet = fiyat.endeks_karsilastir(gunluk["kapanis"], endeks, a.baslangic, a.bitis)
        sayfalar["endeks_karsilastirma"] = tablo
        sayfalar["endeks_ozet"] = pd.DataFrame([ozet])
        print(json.dumps(ozet, ensure_ascii=False, indent=2))
    if a.kap:
        olaylar = pd.read_csv(a.kap) if a.kap.lower().endswith(".csv") else pd.read_excel(a.kap)
        kap = fiyat.kap_olaylari(gunluk, olaylar, a.pencere)
        sayfalar["kap_olaylari"] = kap
        print(kap.to_string(index=False))
    cikti = Path(a.cikti)
    rapor.excel_yaz(cikti / "fiyat_analizi.xlsx", sayfalar)
    print(f"\nKaydedildi: {cikti / 'fiyat_analizi.xlsx'}")


def komut_pdf(a: argparse.Namespace) -> None:
    cikti = Path(a.cikti)
    cikti.mkdir(parents=True, exist_ok=True)
    sayfalar = rapor_pdf.metin_cikar(a.pdf, ocr=not a.ocr_yok)
    ad = Path(a.pdf).stem
    (cikti / f"{ad}.txt").write_text(
        "\n".join(f"\n===== SAYFA {i} =====\n{m}" for i, m in enumerate(sayfalar, start=1)), encoding="utf-8")
    sonuc = {}
    if a.isim:
        gecen = rapor_pdf.isim_gecen_yerler(sayfalar, a.isim)
        sonuc["isim_gecen_yerler"] = gecen
        print(f"İsimlerin geçtiği cümle sayısı: {len(gecen)}")
        if not gecen.empty:
            print(gecen.groupby("isim")["sayfa"].apply(lambda s: sorted(set(s))).to_string())
    kavram = rapor_pdf.anahtar_kelime_ara(sayfalar, a.kavram or rapor_pdf.VARSAYILAN_KAVRAMLAR)
    sonuc["kavramlar"] = kavram
    if a.tablolar:
        yollar = rapor_pdf.tablolari_cikar(a.pdf, str(cikti / f"{ad}_tablolar"))
        print(f"{len(yollar)} tablo CSV olarak kaydedildi.")
    rapor.excel_yaz(cikti / f"{ad}_tarama.xlsx", sonuc)
    print(f"Metin: {cikti / (ad + '.txt')}\nTarama: {cikti / (ad + '_tarama.xlsx')}")


def komut_bulten(a: argparse.Namespace) -> None:
    if a.pdf:
        metin = "\n".join(rapor_pdf.metin_cikar(a.pdf, ocr=False))
        no = Path(a.pdf).stem
    else:
        metin = Path(a.metin).read_text(encoding="utf-8")
        no = Path(a.metin).stem
    tablo = bulten.suc_duyurularini_ayikla(metin, no)
    print(tablo.drop(columns=["metin"], errors="ignore").to_string(index=False) if not tablo.empty
          else "Suç duyurusu bölümü bulunamadı.")
    for isim in a.isim or []:
        satirlar = bulten.isim_bultende_var_mi(metin, isim)
        print(f"\n'{isim}': {len(satirlar)} satırda geçiyor")
        for s in satirlar[:10]:
            print("  ", s)
    if a.cikti and not tablo.empty:
        rapor.excel_yaz(Path(a.cikti) / f"{no}_suc_duyurulari.xlsx", {"suc_duyurulari": tablo})


def _liste_oku(degerler: list[str] | None, dosya: str | None) -> list[str] | None:
    liste = list(degerler or [])
    if dosya:
        t = pd.read_csv(dosya) if dosya.lower().endswith(".csv") else pd.read_excel(dosya)
        kol = "kisi" if "kisi" in t.columns else t.columns[0]
        liste += t[kol].dropna().astype(str).str.strip().tolist()
    return liste or None


def _md_yaz(cikti: Path, ad: str, md: str) -> None:
    cikti.mkdir(parents=True, exist_ok=True)
    (cikti / ad).write_text(md, encoding="utf-8")
    print(md)


def komut_eszaman(a: argparse.Namespace) -> None:
    hesaplar = islemler.hesaplari_yukle(a.hesaplar)
    ham = islemler.islemleri_yukle(a.islemler, _kolon_esle(a.kolon))
    if a.pay:
        ham = ham[ham["pay"] == a.pay]
    df, _ = islemler.hazirla(ham, hesaplar)
    kisi = _muvekkil_bul(a.muvekkil, hesaplar)
    if not kisi:
        raise SystemExit("Müvekkil belirtilmeli (--muvekkil ya da hesaplar dosyasında muvekkil=1).")
    diger = _liste_oku(a.diger, a.diger_dosya)
    karsi = eszamanlilik.karsi_taraf_eslesmesi(df, kisi, diger)
    ayr, es_oz = eszamanlilik.es_zamanli_islemler(df, kisi, diger, a.saniye, a.fiyat_tolerans)
    rol = eszamanlilik.rol_paylasimi(df, kisi, diger)
    cikti = Path(a.cikti)
    rapor.excel_yaz(cikti / "esgudum_analizi.xlsx", {"karsi_taraf_gunluk": karsi, "eszamanli_ozet": es_oz,
                                                     "eszamanli_ayrinti": ayr, "rol_paylasimi": rol})
    _md_yaz(cikti, "esgudum_ozeti.md", eszamanlilik.ozet_md(kisi, karsi, es_oz, rol, a.saniye))


def komut_kanal(a: argparse.Namespace) -> None:
    hesaplar = islemler.hesaplari_yukle(a.hesaplar)
    t = ortak_kanal.baglanti_yukle(a.bilgiler, hesaplar, _kolon_esle(a.kolon))
    kisi = _muvekkil_bul(a.muvekkil, hesaplar)
    if not kisi:
        raise SystemExit("Müvekkil belirtilmeli.")
    ortak, ozet = ortak_kanal.ortak_degerler(t, kisi, _liste_oku(a.diger, a.diger_dosya))
    cikti = Path(a.cikti)
    rapor.excel_yaz(cikti / "baglanti_kontrolu.xlsx", {"ozet": ozet, "ortakliklar": ortak})
    _md_yaz(cikti, "baglanti_ozeti.md", ortak_kanal.ozet_md(kisi, ortak, ozet))


def komut_pismanlik(a: argparse.Namespace) -> None:
    odeme = pismanlik.odeme_senaryolari(a.menfaat, a.sebep_olunan)
    ceza = pismanlik.ceza_tablosu(a.temel_ay, tuple(a.zincirleme), not a.takdiri_yok)
    cikti = Path(a.cikti)
    rapor.excel_yaz(cikti / "pismanlik.xlsx", {"odeme": odeme, "ceza": ceza})
    _md_yaz(cikti, "pismanlik_ozeti.md", pismanlik.ozet_md(a.menfaat, a.sebep_olunan or [], odeme, ceza))


def komut_yasak(a: argparse.Namespace) -> None:
    yol = a.liste
    if a.indir:
        yol = str(yasaklar.indir(a.liste))
        print(f"Liste indirildi: {yol}")
    t = yasaklar.yukle(yol)
    kisiler = pd.DataFrame(columns=["kisi"])
    if a.hesaplar:
        h = islemler.hesaplari_yukle(a.hesaplar)
        kisiler = h.drop_duplicates("kisi")[["kisi"] + (["mkk"] if "mkk" in h.columns else [])]
    ek = _liste_oku(a.kisi, a.kisi_dosya)
    if ek:
        kisiler = pd.concat([kisiler, pd.DataFrame({"kisi": ek})]).drop_duplicates("kisi")
    eslesme = yasaklar.kisileri_ara(t, kisiler) if not kisiler.empty else pd.DataFrame(columns=["kisi"])
    birlikte = yasaklar.birlikte_yasaklananlar(eslesme)
    muv = _muvekkil_bul(a.muvekkil, islemler.hesaplari_yukle(a.hesaplar)) if (a.muvekkil or a.hesaplar) else None
    cikti = Path(a.cikti)
    sayfalar = {"eslesmeler": eslesme, "birlikte_yasaklananlar": birlikte}
    if a.pay:
        sayfalar["pay_karari"] = yasaklar.pay_karari(t, a.pay)
    rapor.excel_yaz(cikti / "yasak_kontrolu.xlsx", sayfalar)
    _md_yaz(cikti, "yasak_ozeti.md", yasaklar.ozet_md(muv, eslesme, birlikte, t, a.pay))


def komut_ornek(a: argparse.Namespace) -> None:
    from . import ornek
    yollar = ornek.uret(a.klasor, tohum=a.tohum)
    for y in yollar:
        print(y)


def ana(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="spk_inceleme", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = p.add_subparsers(dest="komut", required=True)

    i = alt.add_parser("islem", help="işlem dökümü analizi")
    i.add_argument("--islemler", required=True)
    i.add_argument("--hesaplar", help="hesap,kisi,grup,muvekkil,baslangic_adet kolonlu eşleme dosyası")
    i.add_argument("--muvekkil", help="müvekkilin kişi adı ya da hesap no (hesaplar dosyasında işaretliyse gerekmez)")
    i.add_argument("--kolon", action="append", help="ortak_ad=Dosyadaki Başlık (birden çok verilebilir)")
    i.add_argument("--pay", help="dökümde birden çok pay varsa analiz edilecek pay kodu")
    i.add_argument("--baslangic", help="dönem başlangıcı (GG.AA.YYYY)")
    i.add_argument("--bitis", help="dönem bitişi (GG.AA.YYYY, dahil)")
    i.add_argument("--kapanis", default="17:55", help="kapanışa yakın sayılacak saat (varsayılan 17:55)")
    i.add_argument("--kiyas-asgari-pay", type=float, default=0.001, help="kıyas kümesi için asgari hacim payı")
    i.add_argument("--baslangic-fiyat", type=float)
    i.add_argument("--bitis-fiyat", type=float)
    i.add_argument("--komisyon", type=float, default=0.0, help="ör. 0.0002 = binde 0,2")
    i.add_argument("--donem", default="W", help="duyarlılık için alt dönem sıklığı: D, W, M")
    i.add_argument("--cikti", default="cikti")
    i.set_defaults(f=komut_islem)

    e = alt.add_parser("emir", help="emir dökümü analizi")
    e.add_argument("--emirler", required=True)
    e.add_argument("--hesaplar")
    e.add_argument("--muvekkil")
    e.add_argument("--islemler", help="iptal sonrası işlemler için işlem dökümü")
    e.add_argument("--saniye", type=int, default=60)
    e.add_argument("--kolon", action="append")
    e.add_argument("--islem-kolon", action="append")
    e.add_argument("--cikti", default="cikti")
    e.set_defaults(f=komut_emir)

    f = alt.add_parser("fiyat", help="endeks ve KAP karşılaştırması")
    f.add_argument("--islemler", required=True)
    f.add_argument("--endeks", help="tarih,kapanis kolonlu endeks serisi")
    f.add_argument("--kap", help="tarih,saat,baslik kolonlu KAP açıklamaları listesi")
    f.add_argument("--baslangic")
    f.add_argument("--bitis")
    f.add_argument("--pencere", type=int, default=5)
    f.add_argument("--kolon", action="append")
    f.add_argument("--cikti", default="cikti")
    f.set_defaults(f=komut_fiyat)

    d = alt.add_parser("pdf", help="rapor PDF taraması")
    d.add_argument("--pdf", required=True)
    d.add_argument("--isim", action="append", help="aranacak kişi adı (birden çok verilebilir)")
    d.add_argument("--kavram", action="append", help="aranacak kavram (verilmezse varsayılan liste)")
    d.add_argument("--tablolar", action="store_true", help="tabloları CSV olarak çıkar")
    d.add_argument("--ocr-yok", action="store_true")
    d.add_argument("--cikti", default="cikti")
    d.set_defaults(f=komut_pdf)

    b = alt.add_parser("bulten", help="SPK bülteni suç duyurusu ayıklama")
    kaynak = b.add_mutually_exclusive_group(required=True)
    kaynak.add_argument("--pdf")
    kaynak.add_argument("--metin")
    b.add_argument("--isim", action="append")
    b.add_argument("--cikti")
    b.set_defaults(f=komut_bulten)

    z = alt.add_parser("eszaman", help="karşı taraf / eşzamanlı işlem / rol paylaşımı")
    z.add_argument("--islemler", required=True)
    z.add_argument("--hesaplar")
    z.add_argument("--muvekkil")
    z.add_argument("--diger", action="append", help="karşılaştırılacak kişi (birden çok verilebilir)")
    z.add_argument("--diger-dosya", help="karşılaştırılacak kişiler (kisi kolonlu CSV/Excel), ör. bültendeki kişiler")
    z.add_argument("--pay")
    z.add_argument("--saniye", type=int, default=60)
    z.add_argument("--fiyat-tolerans", type=float, default=0.0, help="ör. 0.005 = %%0,5 fiyat farkına izin")
    z.add_argument("--kolon", action="append")
    z.add_argument("--cikti", default="cikti")
    z.set_defaults(f=komut_eszaman)

    k = alt.add_parser("kanal", help="ortak temsilci/IP/cihaz/IBAN kontrolü")
    k.add_argument("--bilgiler", required=True, help="hesap/kisi + temsilci, ip, cihaz, iban, telefon, adres kolonları")
    k.add_argument("--hesaplar")
    k.add_argument("--muvekkil")
    k.add_argument("--diger", action="append")
    k.add_argument("--diger-dosya")
    k.add_argument("--kolon", action="append")
    k.add_argument("--cikti", default="cikti")
    k.set_defaults(f=komut_kanal)

    m = alt.add_parser("pismanlik", help="SPKn 107/3 ödeme ve ceza senaryoları")
    m.add_argument("--menfaat", type=float, required=True, help="kişinin kendi menfaati (TL)")
    m.add_argument("--sebep-olunan", type=float, action="append",
                   help="elde edilmesine sebep olunan menfaat senaryosu (TL, birden çok verilebilir)")
    m.add_argument("--temel-ay", type=float, default=36, help="temel hapis cezası, ay (36–60)")
    m.add_argument("--zincirleme", type=float, action="append", default=None,
                   help="zincirleme artırım oranı (0, 0.25–0.75); varsayılan 0 ve 0.25")
    m.add_argument("--takdiri-yok", action="store_true", help="TCK 62 indirimini uygulama")
    m.add_argument("--cikti", default="cikti")
    m.set_defaults(f=komut_pismanlik)

    y = alt.add_parser("yasak", help="SPK işlem yasakları çapraz kontrolü")
    y.add_argument("--liste", required=True, help="yasak listesi dosyası (.json/.csv/.xlsx); --indir ile buraya indirilir")
    y.add_argument("--indir", action="store_true", help="listenin tamamını ws.spk.gov.tr'den indir (isim gönderilmez)")
    y.add_argument("--hesaplar", help="kişiler (ve varsa mkk kolonu) buradan alınır")
    y.add_argument("--kisi", action="append")
    y.add_argument("--kisi-dosya")
    y.add_argument("--muvekkil")
    y.add_argument("--pay", help="ör. IZFAS: bu payın yasak kararının tarih/sayısı")
    y.add_argument("--cikti", default="cikti")
    y.set_defaults(f=komut_yasak)

    o = alt.add_parser("ornek", help="sentetik örnek veri üret")
    o.add_argument("--klasor", default="ornek_veri")
    o.add_argument("--tohum", type=int, default=7)
    o.set_defaults(f=komut_ornek)

    a = p.parse_args(argv)
    if getattr(a, "komut", None) == "pismanlik" and not a.zincirleme:
        a.zincirleme = [0.0, 0.25]
    try:
        a.f(a)
    except (KeyError, ValueError) as hata:
        print(f"HATA: {hata}", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    ana()
