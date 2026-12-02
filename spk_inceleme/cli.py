"""Komut satırı: python -m spk_inceleme <komut> [seçenekler]

Komutlar:
  islem   İşlem dökümünden yatırımcı göstergeleri, müvekkil kıyası, karşı taraflar, menfaat
  emir    Emir dökümünden emir payı, iptal, dönüşüm oranı, iptal sonrası işlemler
  fiyat   Endeks karşılaştırması ve KAP açıklamaları etrafında fiyat/hacim
  pdf     Rapor PDF'inden metin/tablo çıkarma, müvekkilin geçtiği yerler, kavram taraması
  bulten  SPK bülteninden suç duyurusu bölümünü ayıklama, isim arama
  ornek   Sentetik örnek veri üretme (test ve deneme için)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

from . import bulten, emirler, fiyat, islemler, rapor, rapor_pdf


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

    o = alt.add_parser("ornek", help="sentetik örnek veri üret")
    o.add_argument("--klasor", default="ornek_veri")
    o.add_argument("--tohum", type=int, default=7)
    o.set_defaults(f=komut_ornek)

    a = p.parse_args(argv)
    try:
        a.f(a)
    except (KeyError, ValueError) as hata:
        print(f"HATA: {hata}", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    ana()
