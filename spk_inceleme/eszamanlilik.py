"""Müvekkil ile listelenen kişiler (grup / bültendeki kişiler) arasındaki eşgüdüm göstergeleri.

İddia makamının grup bağını kurarken baktığı dolaylı göstergeleri müvekkil özelinde hesaplar:
- karşı taraf eşleşmesi: müvekkilin işlemlerinin karşısında listedeki kişilerin olması,
- eşzamanlı işlem: aynı yönde, kısa zaman aralığında ve yakın fiyatta işlem,
- rol paylaşımı: müvekkilin net alıcı olduğu günlerde listenin net satıcı olması (ve tersi).

Çıktılar hem aleyhe riski hem de lehe tabloyu gösterir: eşleşme yoksa bu da raporlanır.
Girdi, islemler.hazirla(...) çıktısıdır (kimlik eklenmiş işlem dökümü).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import islemler


def _liste(df: pd.DataFrame, kisi: str, digerleri: list[str] | None) -> list[str]:
    if digerleri:
        return [d for d in digerleri if d != kisi]
    b = islemler.bacaklar(df)
    grup = b.loc[b["kisi"] == kisi, "grup"].dropna()
    if grup.empty:
        raise ValueError("Karşılaştırılacak kişi listesi yok: --diger verin ya da hesaplar dosyasında grup doldurun.")
    return sorted(set(b.loc[(b["grup"] == grup.iloc[0]) & (b["kisi"] != kisi), "kisi"]))


def karsi_taraf_eslesmesi(df: pd.DataFrame, kisi: str, digerleri: list[str] | None = None) -> pd.DataFrame:
    """Gün bazında: müvekkilin işlem adedi, bunun ne kadarının karşısında listedeki kişilerin olduğu."""
    liste = _liste(df, kisi, digerleri)
    b = islemler.bacaklar(df)
    k = b[b["kisi"] == kisi].copy()
    if k.empty:
        raise KeyError(f"'{kisi}' dökümde yok.")
    k["listede"] = k["karsi"].isin(liste)
    t = k.groupby("gun").agg(muvekkil_adet=("miktar", "sum"),
                             listeyle_adet=("miktar", lambda s: s[k.loc[s.index, "listede"]].sum()))
    t["listeyle_%"] = 100 * t["listeyle_adet"] / t["muvekkil_adet"]
    toplam = pd.DataFrame({"muvekkil_adet": [t["muvekkil_adet"].sum()], "listeyle_adet": [t["listeyle_adet"].sum()]},
                          index=["TOPLAM"])
    toplam["listeyle_%"] = 100 * toplam["listeyle_adet"] / toplam["muvekkil_adet"]
    return pd.concat([t, toplam]).reset_index(names="gun")


def es_zamanli_islemler(df: pd.DataFrame, kisi: str, digerleri: list[str] | None = None,
                        saniye: int = 60, fiyat_tolerans_orani: float = 0.0) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Müvekkilin her bacağı için ±saniye içinde, aynı yönde ve (toleransla) aynı fiyatta listeden bacak var mı.

    Döner: (ayrıntı, kişi bazında özet). Karşı tarafı müvekkil olan bacaklar sayılmaz (onlar karşı taraf eşleşmesidir).
    """
    liste = _liste(df, kisi, digerleri)
    b = islemler.bacaklar(df)
    k = b[b["kisi"] == kisi].reset_index(drop=True)
    d = b[b["kisi"].isin(liste) & (b["karsi"] != kisi)].reset_index(drop=True)
    pencere = pd.Timedelta(seconds=saniye)
    satirlar = []
    for yon in ("A", "S"):
        kk = k[k["yon"] == yon].sort_values("zaman")
        dd = d[d["yon"] == yon].sort_values("zaman")
        if kk.empty or dd.empty:
            continue
        dz = dd["zaman"].values
        for _, r in kk.iterrows():
            i0 = np.searchsorted(dz, (r["zaman"] - pencere).to_datetime64(), "left")
            i1 = np.searchsorted(dz, (r["zaman"] + pencere).to_datetime64(), "right")
            aday = dd.iloc[i0:i1]
            if fiyat_tolerans_orani is not None:
                aday = aday[(aday["fiyat"] - r["fiyat"]).abs() <= abs(r["fiyat"]) * fiyat_tolerans_orani + 1e-9]
            for _, x in aday.iterrows():
                satirlar.append({"gun": r["gun"], "muvekkil_zaman": r["zaman"], "yon": yon, "muvekkil_fiyat": r["fiyat"],
                                 "muvekkil_adet": r["miktar"], "diger_kisi": x["kisi"], "diger_zaman": x["zaman"],
                                 "diger_fiyat": x["fiyat"], "diger_adet": x["miktar"],
                                 "fark_sn": (x["zaman"] - r["zaman"]).total_seconds()})
    ayrinti = pd.DataFrame(satirlar)
    if ayrinti.empty:
        return ayrinti, pd.DataFrame(columns=["diger_kisi", "eszamanli_bacak", "gun_sayisi", "muvekkil_adet_kapsami"])
    ozet = ayrinti.groupby("diger_kisi").agg(eszamanli_bacak=("muvekkil_zaman", "size"), gun_sayisi=("gun", "nunique"))
    kapsam = ayrinti.drop_duplicates(["muvekkil_zaman", "yon", "muvekkil_fiyat", "muvekkil_adet", "diger_kisi"])
    ozet["muvekkil_adet_kapsami"] = kapsam.groupby("diger_kisi")["muvekkil_adet"].sum()
    return ayrinti, ozet.sort_values("eszamanli_bacak", ascending=False).reset_index()


def rol_paylasimi(df: pd.DataFrame, kisi: str, digerleri: list[str] | None = None) -> pd.DataFrame:
    """Gün bazında müvekkilin ve listenin net pozisyon değişimi ile ilişki türü.

    'karsit': müvekkil net alıcıyken liste net satıcı (veya tersi). İddia makamı bunu 'fiyat destekleme /
    çıkışa alıcı sağlama' diye okuyabilir; savunma ise bağımsız hareketin göstergesi olarak kullanabilir.
    'ayni_yon': ikisi de aynı yönde net. Bağlam (fiyat seyri, karşı taraf) olmadan tek başına delil değildir.
    """
    liste = _liste(df, kisi, digerleri)
    b = islemler.bacaklar(df)
    b = b.assign(net=np.where(b["yon"] == "A", b["miktar"], -b["miktar"]))
    m = b[b["kisi"] == kisi].groupby("gun")["net"].sum().rename("muvekkil_net")
    l = b[b["kisi"].isin(liste)].groupby("gun")["net"].sum().rename("liste_net")
    kapanis = df.groupby("gun")["fiyat"].last().rename("kapanis")
    t = pd.concat([m, l, kapanis], axis=1).fillna({"muvekkil_net": 0, "liste_net": 0})
    t = t[(t["muvekkil_net"] != 0) | (t["liste_net"] != 0)]
    isaret = np.sign(t["muvekkil_net"]) * np.sign(t["liste_net"])
    t["iliski"] = np.select([isaret < 0, isaret > 0], ["karsit", "ayni_yon"], "tek_tarafli")
    return t.reset_index(names="gun")


def ozet_md(kisi: str, karsi: pd.DataFrame, es_ozet: pd.DataFrame, rol: pd.DataFrame, saniye: int) -> str:
    top = karsi[karsi["gun"] == "TOPLAM"].iloc[0]

    def sayi(x: float) -> str:
        return f"{x:,.0f}".replace(",", ".")

    oran = f"{top['listeyle_%']:.2f}".replace(".", ",")

    s = [f"# Eşgüdüm göstergeleri: {kisi}", "",
         f"- Karşı taraf eşleşmesi: müvekkilin {sayi(top['muvekkil_adet'])} adetlik işleminin "
         f"{sayi(top['listeyle_adet'])} adedi (%{oran}) listedeki kişilerle.",
         f"- Eşzamanlı işlem (±{saniye} sn, aynı yön): "
         + ("yok." if es_ozet.empty else f"{int(es_ozet['eszamanli_bacak'].sum())} eşleşme, "
            f"{es_ozet['diger_kisi'].nunique()} kişi."),
         f"- Rol paylaşımı: {int((rol['iliski'] == 'karsit').sum())} gün karşıt, "
         f"{int((rol['iliski'] == 'ayni_yon').sum())} gün aynı yönde net işlem.", "",
         "Okuma notu: Yüksek karşı taraf payı en ağır aleyhe göstergedir. Eşzamanlılık ve rol paylaşımı dolaylıdır; "
         "fiyat seyri, emir kanalı ve kişisel bağ ile birlikte değerlendirilir. Sıfır ya da düşük değerler lehe delil olarak "
         "nota yazılır."]
    return "\n".join(s) + "\n"
