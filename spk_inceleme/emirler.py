"""Emir (order) dökümü üzerinden göstergeler: emir payı, iptal oranı, emirlerin işleme
dönüşme oranı, iptal edilen emirlerin ömrü ve iptalden sonraki kısa sürede yapılan işlemler.

Emir dökümleri kaynağa göre çok farklı gelir. Beklenen en sade biçim: her satır bir olay
(yeni emir, değişiklik, iptal, gerçekleşme), kolonlar: zaman, emir_no, hesap, yon, fiyat,
miktar, olay. 'olay' kolonu yoksa her satır yeni emir sayılır.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .kolonlar import EMIR_KOLONLARI, dosya_oku, kolonlari_esle, sayiya_cevir, tr_kucuk, zaman_olustur


def _yon_sade(seri: pd.Series) -> pd.Series:
    s = tr_kucuk(seri)
    sonuc = pd.Series(np.nan, index=seri.index, dtype=object)
    sonuc[s.str.startswith(("a", "b", "alı", "ali", "buy"))] = "A"
    sonuc[s.str.startswith(("s", "sat", "sell"))] = "S"
    return sonuc


def _olay_sade(seri: pd.Series) -> pd.Series:
    s = tr_kucuk(seri)
    sonuc = pd.Series("diger", index=seri.index, dtype=object)
    kurallar = [
        ("yeni", ("yeni", "new", "giris", "giriş", "ilet", "kayit", "kayıt")),
        ("degisiklik", ("deg", "değ", "modif", "amend", "replace", "iyilestir", "iyileştir")),
        ("gerceklesme", ("gerc", "gerç", "fill", "exec", "islem", "işlem", "eşleş", "esles")),
        ("iptal", ("iptal", "cancel", "silin", "sil")),
    ]
    for ad, anahtarlar in kurallar:
        maske = pd.Series(False, index=seri.index)
        for anahtar in anahtarlar:
            maske |= s.str.contains(anahtar, regex=False)
        sonuc[maske] = ad
    return sonuc


def emirleri_yukle(yol: str, elle: dict[str, str] | None = None) -> pd.DataFrame:
    em = kolonlari_esle(dosya_oku(yol), EMIR_KOLONLARI, elle)
    return emirleri_hazirla(em)


def emirleri_hazirla(em: pd.DataFrame) -> pd.DataFrame:
    em = zaman_olustur(em.copy())
    eksik = [k for k in ("hesap", "yon", "miktar") if k not in em.columns]
    if eksik:
        raise KeyError(f"Emir dökümünde eksik kolon(lar): {eksik}. Mevcut: {list(em.columns)}")
    em["hesap"] = em["hesap"].astype(str).str.strip()
    em["yon"] = _yon_sade(em["yon"])
    em["miktar"] = sayiya_cevir(em["miktar"])
    if "fiyat" in em.columns:
        em["fiyat"] = sayiya_cevir(em["fiyat"])
    em["olay"] = _olay_sade(em["olay"]) if "olay" in em.columns else "yeni"
    if "emir_no" not in em.columns:
        em["emir_no"] = np.arange(len(em)).astype(str)
    em["emir_no"] = em["emir_no"].astype(str)
    if "gerceklesen_miktar" in em.columns:
        em["gerceklesen_miktar"] = sayiya_cevir(em["gerceklesen_miktar"])
    return em.sort_values("zaman", kind="stable").reset_index(drop=True)


def kisi_ekle(em: pd.DataFrame, hesaplar: pd.DataFrame | None) -> pd.DataFrame:
    em = em.copy()
    hesap_kisi = dict(zip(hesaplar["hesap"], hesaplar["kisi"])) if hesaplar is not None else {}
    em["kisi"] = em["hesap"].map(hesap_kisi).fillna(em["hesap"])
    return em


def emir_ozeti(em: pd.DataFrame) -> pd.DataFrame:
    """Kişi ve yön bazında emir göstergeleri. em: kisi_ekle uygulanmış emir dökümü."""
    yeni = em[em["olay"] == "yeni"]
    iptal = em[em["olay"] == "iptal"]
    ilk_miktar = yeni.drop_duplicates("emir_no").set_index("emir_no")["miktar"]
    iptal = iptal.copy()
    iptal["iptal_miktar"] = iptal["miktar"].where(iptal["miktar"] > 0, iptal["emir_no"].map(ilk_miktar))

    satirlar = []
    for yon in ("A", "S"):
        y_yeni = yeni[yeni["yon"] == yon]
        y_iptal = iptal[iptal["yon"] == yon]
        toplam_emir = len(y_yeni)
        toplam_iptal = len(y_iptal)
        for kisi, parca in y_yeni.groupby("kisi"):
            kip = y_iptal[y_iptal["kisi"] == kisi]
            satir = {
                "kisi": kisi, "yon": yon,
                "emir_sayisi": len(parca), "emir_miktari": parca["miktar"].sum(),
                "emir_payi_%": 100 * len(parca) / toplam_emir if toplam_emir else np.nan,
                "iptal_sayisi": len(kip), "iptal_miktari": kip["iptal_miktar"].sum(),
                "iptal_orani_kendi_%": 100 * len(kip) / len(parca) if len(parca) else np.nan,
                "iptal_payi_piyasa_%": 100 * len(kip) / toplam_iptal if toplam_iptal else np.nan,
            }
            satirlar.append(satir)
    oz = pd.DataFrame(satirlar)
    if oz.empty:
        return oz

    if (em["olay"] == "gerceklesme").any():
        gerc = em[em["olay"] == "gerceklesme"]
        miktar_kolonu = "gerceklesen_miktar" if "gerceklesen_miktar" in gerc.columns else "miktar"
        gm = gerc.groupby(["kisi", "yon"])[miktar_kolonu].sum()
        oz["gerceklesen_miktar"] = [gm.get((k, y), 0.0) for k, y in zip(oz["kisi"], oz["yon"])]
        oz["isleme_donusme_orani_%"] = 100 * oz["gerceklesen_miktar"] / oz["emir_miktari"].replace(0, np.nan)
    elif "gerceklesen_miktar" in em.columns:
        gm = yeni.groupby(["kisi", "yon"])["gerceklesen_miktar"].sum()
        oz["gerceklesen_miktar"] = [gm.get((k, y), 0.0) for k, y in zip(oz["kisi"], oz["yon"])]
        oz["isleme_donusme_orani_%"] = 100 * oz["gerceklesen_miktar"] / oz["emir_miktari"].replace(0, np.nan)

    ilk_zaman = yeni.drop_duplicates("emir_no").set_index("emir_no")["zaman"]
    iptal["omur_sn"] = (iptal["zaman"] - iptal["emir_no"].map(ilk_zaman)).dt.total_seconds()
    omur = iptal.groupby(["kisi", "yon"])["omur_sn"].median()
    oz["iptal_edilen_emir_medyan_omur_sn"] = [omur.get((k, y), np.nan) for k, y in zip(oz["kisi"], oz["yon"])]
    return oz.sort_values(["yon", "emir_sayisi"], ascending=[True, False]).reset_index(drop=True)


def iptal_sonrasi_islemler(em: pd.DataFrame, islem_bacaklari: pd.DataFrame, kisi: str,
                           saniye: int = 60) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Kişinin her emir iptalinden sonraki `saniye` içinde aynı kişinin yaptığı işlemler.

    Raporlarda 'iptalden sonraki 1 dakikalık süreçte yapılan işlemler' şeklinde geçen tespiti
    yeniden üretir. Döndürür: (iptal bazında ayrıntı, özet).
    islem_bacaklari: islemler.bacaklar(...) çıktısı.
    """
    ip = em[(em["olay"] == "iptal") & (em["kisi"] == kisi)]
    k = islem_bacaklari[islem_bacaklari["kisi"] == kisi]
    satirlar = []
    for _, r in ip.iterrows():
        pencere = k[(k["zaman"] > r["zaman"]) & (k["zaman"] <= r["zaman"] + pd.Timedelta(seconds=saniye))]
        ayni = pencere[pencere["yon"] == r["yon"]]
        ters = pencere[pencere["yon"] != r["yon"]]
        satirlar.append({"iptal_zamani": r["zaman"], "emir_no": r["emir_no"], "iptal_yonu": r["yon"],
                         "ayni_yon_islem_adet": ayni["miktar"].sum(), "ters_yon_islem_adet": ters["miktar"].sum()})
    ayrinti = pd.DataFrame(satirlar)
    if ayrinti.empty:
        return ayrinti, pd.DataFrame()
    ozet = pd.DataFrame([{
        "iptal_sayisi": len(ayrinti),
        "sonrasinda_ayni_yonde_islem_olan_iptal": int((ayrinti["ayni_yon_islem_adet"] > 0).sum()),
        "sonrasinda_ters_yonde_islem_olan_iptal": int((ayrinti["ters_yon_islem_adet"] > 0).sum()),
        "pencere_sn": saniye,
    }])
    return ayrinti, ozet
