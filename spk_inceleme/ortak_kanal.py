"""Ortak temsilci, IP, cihaz, IBAN, adres, telefon gibi bağlantı noktalarının kontrolü.

SPK raporlarında grup bağı çoğu zaman bu ortaklıklarla kurulur (aynı IP'den emir, ortak
temsilci, aynı adres). Girdi, hesap ya da emir bazında bu bilgileri içeren bir tablodur
(biçim: docs/04-veri-formatlari.md, 'Bağlantı bilgileri'). Emir dökümünde IP kolonu varsa
o da doğrudan verilebilir.

Çıktı iki yönlüdür: müvekkilin hangi değerleri listedeki kimlerle paylaştığı (aleyhe) ve
hangi kolonlarda hiçbir ortaklık olmadığı (lehe).
"""
from __future__ import annotations

import pandas as pd

from .kolonlar import dosya_oku, isim_sade, kolonlari_esle

BAGLANTI_KOLONLARI: dict[str, list[str]] = {
    "hesap": ["hesap", "hesapno", "hesapnumarasi", "musterino", "yatirimcikodu", "account"],
    "kisi": ["kisi", "adsoyad", "adisoyadi", "unvan", "yatirimci", "musteri", "isim", "name"],
    "temsilci": ["temsilci", "temsilcikodu", "musteritemsilcisi", "portfoyyoneticisi", "yatirimdanismani"],
    "ip": ["ip", "ipadresi", "ipadres", "ipaddress", "emirip"],
    "cihaz": ["cihaz", "cihazid", "deviceid", "imei", "macadresi", "mac"],
    "iban": ["iban", "bankahesabi", "karsiiban"],
    "telefon": ["telefon", "tel", "gsm", "ceptelefonu", "phone"],
    "eposta": ["eposta", "email", "mail"],
    "adres": ["adres", "ikametadresi", "address"],
    "uye": ["uye", "uyekodu", "aracikurum", "araci"],
}
KONTROL = ["temsilci", "ip", "cihaz", "iban", "telefon", "eposta", "adres", "uye"]
ZAYIF = {"uye"}  # aynı aracı kurum tek başına zayıf bir bağdır


def baglanti_yukle(yol: str, hesaplar: pd.DataFrame | None = None, elle: dict[str, str] | None = None) -> pd.DataFrame:
    t = kolonlari_esle(dosya_oku(yol), BAGLANTI_KOLONLARI, elle)
    if "kisi" not in t.columns:
        if "hesap" not in t.columns:
            raise KeyError("Bağlantı dosyasında 'kisi' ya da 'hesap' kolonu olmalı.")
        t["hesap"] = t["hesap"].astype(str).str.strip()
        esle = dict(zip(hesaplar["hesap"], hesaplar["kisi"])) if hesaplar is not None else {}
        t["kisi"] = t["hesap"].map(esle).fillna(t["hesap"])
    return t


def _norm(kolon: str, seri: pd.Series) -> pd.Series:
    s = seri.astype(str).str.strip()
    if kolon == "iban":
        return s.str.replace(r"\s", "", regex=True).str.upper()
    if kolon == "telefon":
        return s.str.replace(r"\D", "", regex=True).str[-10:]
    if kolon in ("adres", "temsilci", "eposta"):
        return s.map(isim_sade)
    return s.str.lower()


def ortak_degerler(t: pd.DataFrame, kisi: str, digerleri: list[str] | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Döner: (ortaklıklar, kolon özeti). digerleri verilmezse tablodaki herkes karşılaştırılır."""
    if kisi not in set(t["kisi"]):
        raise KeyError(f"'{kisi}' bağlantı tablosunda yok.")
    satirlar, ozet = [], []
    for k in [c for c in KONTROL if c in t.columns]:
        x = t[["kisi", k]].dropna()
        x = x[x[k].astype(str).str.strip().ne("") & x[k].astype(str).str.lower().ne("nan")]
        x = x.assign(deger=_norm(k, x[k]))
        mv = set(x.loc[x["kisi"] == kisi, "deger"])
        diger = x[(x["kisi"] != kisi) & x["deger"].isin(mv)]
        if digerleri:
            diger = diger[diger["kisi"].isin(digerleri)]
        for deger, g in diger.groupby("deger"):
            satirlar.append({"kolon": k, "deger": deger, "paylasan_kisiler": ", ".join(sorted(set(g["kisi"]))),
                             "kisi_sayisi": g["kisi"].nunique(), "zayif_bag": k in ZAYIF})
        ozet.append({"kolon": k, "muvekkil_deger_sayisi": len(mv), "ortak_deger_sayisi": diger["deger"].nunique(),
                     "paylasan_kisi_sayisi": diger["kisi"].nunique()})
    return pd.DataFrame(satirlar), pd.DataFrame(ozet)


def ozet_md(kisi: str, ortak: pd.DataFrame, ozet: pd.DataFrame) -> str:
    s = [f"# Ortak bağlantı kontrolü: {kisi}", "", "| Kolon | Müvekkilin değer sayısı | Ortak değer | Paylaşan kişi |",
         "|---|---|---|---|"]
    for _, r in ozet.iterrows():
        s.append(f"| {r['kolon']} | {r['muvekkil_deger_sayisi']} | {r['ortak_deger_sayisi']} | {r['paylasan_kisi_sayisi']} |")
    if ortak.empty:
        s += ["", "Kontrol edilen kolonların hiçbirinde ortaklık yok. Bu, grup bağı iddiasına karşı lehe bir tespittir "
              "(yalnız verilen veri kapsamında)."]
    else:
        s += ["", "Ortaklıklar (ayrıntı Excel'de). 'uye' (aynı aracı kurum) tek başına zayıf bir bağdır; IP, cihaz ve IBAN "
              "ortaklığı en ağır göstergelerdir. Ortak IP'de NAT/kurumsal ağ, ortak temsilcide kurumun müşteri dağılımı sorulmalı."]
    return "\n".join(s) + "\n"
