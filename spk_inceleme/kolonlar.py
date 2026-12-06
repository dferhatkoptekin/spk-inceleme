"""Excel/CSV dosyalarındaki farklı kolon adlarını ortak adlara eşler.

SPK rapor ekleri, Borsa İstanbul dökümleri ve aracı kurum ekstreleri farklı
başlıklar kullanır. Burada her ortak kolon için bilinen yazımlar tutulur;
eşleşmeyen başlıklar için komut satırından `--kolon ortak_ad="Dosyadaki Başlık"`
verilebilir.
"""
from __future__ import annotations

import re
import unicodedata

import pandas as pd

_TR = str.maketrans("çğıöşüÇĞİÖŞÜâîû", "cgiosuCGIOSUaiu")


def sade(metin: str) -> str:
    """Başlığı karşılaştırma için sadeleştirir: küçük harf, Türkçe karakter yok, boşluk/noktalama yok."""
    metin = str(metin).translate(_TR)
    metin = unicodedata.normalize("NFKD", metin).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", metin.lower())


def tr_kucuk(seri: pd.Series) -> pd.Series:
    """Türkçe büyük harfleri doğru küçültür ('İptal' -> 'iptal', 'IŞIK' -> 'ışık')."""
    return seri.astype(str).str.strip().str.replace("İ", "i", regex=False).str.replace("I", "ı", regex=False).str.lower()


def isim_sade(metin: str) -> str:
    """Kişi adlarını karşılaştırmak için: büyük/küçük harf ve Türkçe karakter farkını yok sayar, boşlukları korur."""
    metin = str(metin).replace("İ", "i").replace("I", "ı").lower().translate(_TR)
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", metin)).strip()


ISLEM_KOLONLARI: dict[str, list[str]] = {
    "zaman": ["zaman", "islemzamani", "tarihsaat", "islemtarihsaat", "datetime", "timestamp"],
    "tarih": ["tarih", "islemtarihi", "seanstarihi", "date"],
    "saat": ["saat", "islemsaati", "gerceklesmesaati", "time"],
    "pay": ["pay", "paykodu", "menkul", "menkulkiymet", "sembol", "hisse", "hissekodu", "spa", "symbol"],
    "fiyat": ["fiyat", "islemfiyati", "gerceklesmefiyati", "gerceklesenfiyat", "price"],
    "miktar": ["miktar", "adet", "lot", "islemmiktari", "gerceklesenmiktar", "nominal", "quantity", "qty"],
    "alici": ["alici", "alicihesap", "alicihesapno", "aliciyatirimci", "alicimusteri", "alicimusterino",
              "alicisicilno", "alicikimlik", "alicitckn", "buyer", "buyeraccount"],
    "satici": ["satici", "saticihesap", "saticihesapno", "saticiyatirimci", "saticimusteri", "saticimusterino",
               "saticisicilno", "saticikimlik", "saticitckn", "seller", "selleraccount"],
    "alici_uye": ["aliciuye", "aliciaracikurum", "aliciaracikurumkodu", "buyermember"],
    "satici_uye": ["saticiuye", "saticiaracikurum", "saticiaracikurumkodu", "sellermember"],
    "aktif_taraf": ["aktiftaraf", "aktifyon", "aggressor", "aggressorside", "inisiyator", "islemibaslatan"],
    "islem_no": ["islemno", "islemnumarasi", "tradeid", "sirano"],
}

EMIR_KOLONLARI: dict[str, list[str]] = {
    "zaman": ["zaman", "emirzamani", "tarihsaat", "olayzamani", "datetime", "timestamp"],
    "tarih": ["tarih", "emirtarihi", "date"],
    "saat": ["saat", "emirsaati", "olaysaati", "time"],
    "emir_no": ["emirno", "emirnumarasi", "emirid", "orderid", "referansno"],
    "hesap": ["hesap", "hesapno", "yatirimci", "musteri", "musterino", "sicilno", "kimlik", "tckn", "account"],
    "yon": ["yon", "alissatis", "as", "taraf", "side", "buysell"],
    "fiyat": ["fiyat", "emirfiyati", "limitfiyat", "price"],
    "miktar": ["miktar", "adet", "lot", "emirmiktari", "quantity", "qty"],
    "olay": ["olay", "durum", "islemtipi", "emirdurumu", "event", "status", "action"],
    "gerceklesen_miktar": ["gerceklesenmiktar", "gerceklesen", "filledqty", "executedqty"],
}

HESAP_KOLONLARI: dict[str, list[str]] = {
    "hesap": ["hesap", "hesapno", "yatirimci", "musteri", "musterino", "sicilno", "kimlik", "account"],
    "kisi": ["kisi", "adsoyad", "adisoyadi", "unvan", "isim", "yatirimciadi", "name"],
    "grup": ["grup", "grupadi", "group"],
    "muvekkil": ["muvekkil", "client"],
    "mkk": ["mkk", "mkksicilno", "mkksicil", "mkkno"],
    "baslangic_adet": ["baslangicadet", "donembasiadet", "baslangicpozisyon", "openingqty"],
}


def kolonlari_esle(df: pd.DataFrame, sozluk: dict[str, list[str]],
                   elle: dict[str, str] | None = None) -> pd.DataFrame:
    """Kolonları ortak adlara çevirir. `elle` verilirse önce o uygulanır (ortak_ad -> dosyadaki başlık)."""
    elle = elle or {}
    yeni_adlar: dict[str, str] = {}
    for ortak, baslik in elle.items():
        if baslik not in df.columns:
            raise KeyError(f"'{baslik}' başlığı dosyada yok. Mevcut başlıklar: {list(df.columns)}")
        yeni_adlar[baslik] = ortak
    kullanilan = set(yeni_adlar.values())
    for kolon in df.columns:
        if kolon in yeni_adlar:
            continue
        s = sade(kolon)
        for ortak, yazimlar in sozluk.items():
            if ortak in kullanilan:
                continue
            if s in yazimlar:
                yeni_adlar[kolon] = ortak
                kullanilan.add(ortak)
                break
    return df.rename(columns=yeni_adlar)


def zaman_olustur(df: pd.DataFrame) -> pd.DataFrame:
    """`zaman` yoksa `tarih` + `saat` kolonlarından üretir."""
    if "zaman" in df.columns:
        df["zaman"] = pd.to_datetime(df["zaman"], dayfirst=True, errors="coerce")
    elif "tarih" in df.columns and "saat" in df.columns:
        tarih = pd.to_datetime(df["tarih"], dayfirst=True, errors="coerce").dt.strftime("%Y-%m-%d")
        df["zaman"] = pd.to_datetime(tarih + " " + df["saat"].astype(str), errors="coerce")
    elif "tarih" in df.columns:
        df["zaman"] = pd.to_datetime(df["tarih"], dayfirst=True, errors="coerce")
    else:
        raise KeyError("Zaman bilgisi bulunamadı: 'zaman' ya da 'tarih' (+ 'saat') kolonu gerekli.")
    eksik = df["zaman"].isna().sum()
    if eksik:
        raise ValueError(f"{eksik} satırda tarih/saat okunamadı; kolon eşlemesini kontrol edin.")
    return df


def sayiya_cevir(seri: pd.Series) -> pd.Series:
    """'1.234,56' gibi Türkçe yazılmış sayıları da okur."""
    if pd.api.types.is_numeric_dtype(seri):
        return seri.astype(float)
    metin = seri.astype(str).str.strip()
    turkce = metin.str.contains(",", regex=False) & metin.str.contains(r"\.", regex=True)
    metin = metin.where(~turkce, metin.str.replace(".", "", regex=False))
    metin = metin.str.replace(",", ".", regex=False)
    return pd.to_numeric(metin, errors="coerce")


def dosya_oku(yol: str) -> pd.DataFrame:
    """CSV, XLSX veya XLS okur. Excel'de birden çok sayfa varsa ilk sayfayı alır."""
    yol_kucuk = str(yol).lower()
    if yol_kucuk.endswith((".xlsx", ".xlsm", ".xls")):
        return pd.read_excel(yol)
    for kodlama in ("utf-8-sig", "cp1254", "latin-1"):
        try:
            return pd.read_csv(yol, sep=None, engine="python", encoding=kodlama)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"{yol} okunamadı.")
