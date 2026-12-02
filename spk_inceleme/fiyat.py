"""Pay fiyatının endeksle karşılaştırılması ve KAP açıklamaları etrafındaki fiyat/hacim hareketi.

Raporlar genellikle 'payın fiyatı endeksin genel eğilimi dışında hareket etti' tespitiyle başlar.
Savunma açısından iki soru vardır: (1) dönem seçimi değişince bu tespit hâlâ geçerli mi,
(2) fiyat hareketini açıklayabilecek şirket haberleri (KAP) var mı ve zamanlaması uyuyor mu.
İkinci soruda dürüst olmak gerekir: fiyat artışı açıklamadan önce başlamışsa bu, açıklamanın
hareketi açıkladığı savunmasını zayıflatır; araç bunu da gösterir.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .kolonlar import dosya_oku, sade, sayiya_cevir


def seri_yukle(yol: str, deger_adlari=("kapanis", "endeks", "deger", "close", "fiyat", "kapanisfiyati")
               ) -> pd.Series:
    """Tarih + değer kolonlu günlük seri (endeks ya da pay kapanışı) okur."""
    df = dosya_oku(yol)
    tarih_k = next((c for c in df.columns if sade(c) in ("tarih", "date", "gun")), df.columns[0])
    deger_k = next((c for c in df.columns if sade(c) in deger_adlari), None)
    if deger_k is None:
        deger_k = [c for c in df.columns if c != tarih_k][0]
    seri = pd.Series(sayiya_cevir(df[deger_k]).values,
                     index=pd.to_datetime(df[tarih_k], dayfirst=True).dt.normalize(), name="endeks")
    return seri.sort_index().dropna()


def endeks_karsilastir(pay_kapanis: pd.Series, endeks: pd.Series,
                       baslangic: str | None = None, bitis: str | None = None) -> tuple[pd.DataFrame, dict]:
    """Pay ve endeksin kümülatif getirilerini aynı günlerde karşılaştırır."""
    df = pd.concat([pay_kapanis.rename("pay"), endeks.rename("endeks")], axis=1).dropna()
    if baslangic:
        df = df[df.index >= pd.to_datetime(baslangic)]
    if bitis:
        df = df[df.index <= pd.to_datetime(bitis)]
    if len(df) < 2:
        raise ValueError("Ortak gün sayısı yetersiz; tarihleri kontrol edin.")
    df["pay_kumulatif_%"] = 100 * (df["pay"] / df["pay"].iloc[0] - 1)
    df["endeks_kumulatif_%"] = 100 * (df["endeks"] / df["endeks"].iloc[0] - 1)
    df["fark_puan"] = df["pay_kumulatif_%"] - df["endeks_kumulatif_%"]
    gp = df["pay"].pct_change()
    ge = df["endeks"].pct_change()
    ozet = {
        "baslangic": df.index[0].date().isoformat(), "bitis": df.index[-1].date().isoformat(),
        "pay_getirisi_%": float(df["pay_kumulatif_%"].iloc[-1]),
        "endeks_getirisi_%": float(df["endeks_kumulatif_%"].iloc[-1]),
        "fark_puan": float(df["fark_puan"].iloc[-1]),
        "gunluk_getiri_korelasyonu": float(gp.corr(ge)) if gp.notna().sum() > 2 else np.nan,
        "gun_sayisi": int(len(df)),
    }
    return df, ozet


def kap_olaylari(gunluk_tablo: pd.DataFrame, olaylar: pd.DataFrame, pencere: int = 5) -> pd.DataFrame:
    """Her KAP açıklaması için açıklamadan önceki ve sonraki `pencere` işlem gününde fiyat ve hacim.

    gunluk_tablo: islemler.gunluk(...) çıktısı (index gün, 'kapanis' ve 'hacim_adet' kolonları).
    olaylar: 'tarih' ve 'baslik' kolonları (saat varsa seans sonrası açıklamalar ertesi güne kaydırılır).
    """
    olaylar = olaylar.copy()
    olaylar.columns = [sade(c) for c in olaylar.columns]
    olaylar["tarih"] = pd.to_datetime(olaylar["tarih"], dayfirst=True)
    if "saat" in olaylar.columns:
        saat = pd.to_datetime(olaylar["saat"].astype(str), format="mixed", errors="coerce").dt.hour
        olaylar.loc[saat >= 18, "tarih"] = olaylar.loc[saat >= 18, "tarih"] + pd.Timedelta(days=1)
    gunler = gunluk_tablo.index
    satirlar = []
    for _, o in olaylar.iterrows():
        konum = gunler.searchsorted(o["tarih"].normalize())
        if konum >= len(gunler):
            continue
        once = gunluk_tablo.iloc[max(0, konum - pencere):konum]
        sonra = gunluk_tablo.iloc[konum:konum + pencere]
        onceki_kapanis = gunluk_tablo["kapanis"].iloc[konum - 1] if konum > 0 else np.nan
        taban = gunluk_tablo["kapanis"].iloc[max(0, konum - pencere - 1)]
        satirlar.append({
            "olay_tarihi": o["tarih"].date(), "etkili_gun": gunler[konum].date(),
            "baslik": o.get("baslik", ""),
            f"onceki_{pencere}_gun_getiri_%": 100 * (onceki_kapanis / taban - 1)
            if len(once) and konum > 0 else np.nan,
            f"sonraki_{pencere}_gun_getiri_%": 100 * (sonra["kapanis"].iloc[-1] / onceki_kapanis - 1)
            if len(sonra) and pd.notna(onceki_kapanis) else np.nan,
            "olay_gunu_getiri_%": 100 * (sonra["kapanis"].iloc[0] / onceki_kapanis - 1)
            if len(sonra) and pd.notna(onceki_kapanis) else np.nan,
            f"onceki_{pencere}_gun_ort_hacim": once["hacim_adet"].mean() if len(once) else np.nan,
            f"sonraki_{pencere}_gun_ort_hacim": sonra["hacim_adet"].mean() if len(sonra) else np.nan,
        })
    return pd.DataFrame(satirlar)
