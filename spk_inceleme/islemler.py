"""İşlem (gerçekleşen alım-satım) dökümü üzerinden yatırımcı bazında göstergeler.

SPK denetleme raporlarında ve bilirkişi raporlarında sıkça kullanılan göstergeleri
yeniden hesaplar: işlem payı, fiyat yükseltici işlem, kendinden kendine işlem,
grup içi (karşılıklı) işlem, kapanışa yakın işlem, menfaat. Amaç, rapordaki
rakamları bağımsız olarak doğrulamak ve müvekkilin işlemlerini grubun geri
kalanından ve piyasadaki diğer yatırımcılardan ayrıştırmaktır.

Varsayımlar ve yaklaşımlar her fonksiyonun açıklamasında yazılıdır; rapordaki
tanımla farklıysa sonuçlar da farklı çıkar. Farkın kaynağı ayrıca not edilmelidir.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .kolonlar import (HESAP_KOLONLARI, ISLEM_KOLONLARI, dosya_oku, kolonlari_esle,
                       sayiya_cevir, tr_kucuk, zaman_olustur)


@dataclass
class Ayarlar:
    kapanis_baslangic: str = "17:55"
    """Bu saatten sonraki işlemler 'kapanışa yakın' sayılır (kapanış seansı dahil)."""
    kiyas_asgari_pay: float = 0.001
    """Yüzdelik kıyasında yalnız toplam hacimdeki payı bu orandan büyük yatırımcılar alınır."""
    notlar: list[str] = field(default_factory=list)


# ----------------------------------------------------------------------------- yükleme

def islemleri_yukle(yol: str, elle: dict[str, str] | None = None) -> pd.DataFrame:
    df = kolonlari_esle(dosya_oku(yol), ISLEM_KOLONLARI, elle)
    return islemleri_hazirla(df)


def islemleri_hazirla(df: pd.DataFrame) -> pd.DataFrame:
    df = zaman_olustur(df.copy())
    eksik = [k for k in ("fiyat", "miktar", "alici", "satici") if k not in df.columns]
    if eksik:
        raise KeyError(f"İşlem dökümünde eksik kolon(lar): {eksik}. Mevcut: {list(df.columns)}. "
                       "Eşleşmeyen başlık için --kolon ortak_ad='Başlık' kullanın.")
    df["fiyat"] = sayiya_cevir(df["fiyat"])
    df["miktar"] = sayiya_cevir(df["miktar"])
    df = df.dropna(subset=["fiyat", "miktar"])
    for k in ("alici", "satici"):
        df[k] = df[k].astype(str).str.strip()
    if "pay" not in df.columns:
        df["pay"] = "PAY"
    siralama = ["zaman", "islem_no"] if "islem_no" in df.columns else ["zaman"]
    df = df.sort_values(siralama, kind="stable").reset_index(drop=True)
    df["tutar"] = df["fiyat"] * df["miktar"]
    df["gun"] = df["zaman"].dt.normalize()
    return df


def hesaplari_yukle(yol: str | None) -> pd.DataFrame | None:
    """hesap -> kişi -> grup eşlemesi. Kolonlar: hesap, kisi, grup, muvekkil, baslangic_adet (yalnız hesap zorunlu)."""
    if not yol:
        return None
    h = kolonlari_esle(dosya_oku(yol), HESAP_KOLONLARI)
    if "hesap" not in h.columns:
        raise KeyError(f"Hesap eşleme dosyasında 'hesap' kolonu yok. Mevcut: {list(h.columns)}")
    h["hesap"] = h["hesap"].astype(str).str.strip()
    if "kisi" not in h.columns:
        h["kisi"] = h["hesap"]
    h["kisi"] = h["kisi"].fillna(h["hesap"]).astype(str).str.strip()
    if "grup" not in h.columns:
        h["grup"] = np.nan
    if "muvekkil" in h.columns:
        h["muvekkil"] = h["muvekkil"].astype(str).str.lower().isin(["1", "true", "evet", "e", "x"])
    else:
        h["muvekkil"] = False
    if "baslangic_adet" in h.columns:
        h["baslangic_adet"] = sayiya_cevir(h["baslangic_adet"]).fillna(0)
    else:
        h["baslangic_adet"] = 0.0
    return h


def kimlik_ekle(df: pd.DataFrame, hesaplar: pd.DataFrame | None) -> pd.DataFrame:
    """Hesapları kişiye ve gruba bağlar; kendinden kendine (KKİ) ve grup içi işlemleri işaretler.

    - KKİ: alıcı ve satıcı aynı kişi (aynı kişinin farklı hesapları dahil).
    - Grup içi: alıcı ve satıcı farklı kişi ama aynı grup (raporlarda 'karşılıklı işlem').
    Eşleme dosyası yoksa her hesap ayrı kişi sayılır ve grup içi işlem hesaplanmaz.
    """
    df = df.copy()
    if hesaplar is None:
        hesap_kisi: dict = {}
        kisi_grup: dict = {}
    else:
        hesap_kisi = dict(zip(hesaplar["hesap"], hesaplar["kisi"]))
        kisi_grup = hesaplar.dropna(subset=["grup"]).drop_duplicates("kisi").set_index("kisi")["grup"].to_dict()
    for taraf in ("alici", "satici"):
        df[f"{taraf}_kisi"] = df[taraf].map(hesap_kisi).fillna(df[taraf])
        df[f"{taraf}_grup"] = df[f"{taraf}_kisi"].map(kisi_grup)
    df["kki"] = df["alici_kisi"] == df["satici_kisi"]
    df["grup_ici"] = (df["alici_grup"].notna() & (df["alici_grup"] == df["satici_grup"]) & ~df["kki"])
    return df


# ----------------------------------------------------------------------------- fiyat hareketi

def _aktif_taraf_sade(seri: pd.Series) -> pd.Series:
    s = tr_kucuk(seri)
    sonuc = pd.Series(np.nan, index=seri.index, dtype=object)
    sonuc[s.str.startswith(("a", "b", "alı", "ali", "buy"))] = "A"
    sonuc[s.str.startswith(("s", "sat", "sell"))] = "S"
    return sonuc


def fiyat_hareketi_isaretle(df: pd.DataFrame) -> tuple[pd.DataFrame, str]:
    """Her işlemi bir önceki işlem fiyatıyla karşılaştırır.

    Fiyat yükseltici (FY): fiyatı bir önceki işlem fiyatından yüksek olan işlem.
    FY, aktif taraf verisi varsa yalnız alıcı aktifse alıcıya; yoksa alıcıya yazılır.
    Fiyat düşürücü (FD) aynı mantıkla satıcıya yazılır.
    Döndürülen metin hangi yöntemin kullanıldığını söyler; bunu rapordaki tanımla karşılaştırın.
    """
    df = df.copy()
    df["onceki_fiyat"] = df.groupby("pay")["fiyat"].shift(1)
    df["fark"] = df["fiyat"] - df["onceki_fiyat"]
    yukari = df["fark"] > 0
    asagi = df["fark"] < 0
    if "aktif_taraf" in df.columns and df["aktif_taraf"].notna().any():
        aktif = _aktif_taraf_sade(df["aktif_taraf"])
        df["fy"] = yukari & (aktif == "A")
        df["fd"] = asagi & (aktif == "S")
        yontem = ("Aktif taraf verisi kullanıldı: FY = önceki işlemden yüksek fiyatlı ve alıcının aktif olduğu işlem; "
                  "FD = önceki işlemden düşük fiyatlı ve satıcının aktif olduğu işlem.")
    else:
        df["fy"] = yukari
        df["fd"] = asagi
        yontem = ("YAKLAŞIK: Dökümde aktif taraf bilgisi yok. Önceki işlemden yüksek fiyatlı her işlem alıcıya FY, "
                  "düşük fiyatlı her işlem satıcıya FD olarak yazıldı. Gerçekte pasif kalan tarafa da işlem yazılmış "
                  "olabilir; rapordaki FY sayıları aktif taraf verisine dayanıyorsa farklılık bu yüzden olabilir.")
    return df, yontem


def kapanis_isaretle(df: pd.DataFrame, ayar: Ayarlar) -> pd.DataFrame:
    df = df.copy()
    esik = pd.to_datetime(ayar.kapanis_baslangic).time()
    df["kapanisa_yakin"] = df["zaman"].dt.time >= esik
    return df


# ----------------------------------------------------------------------------- bacaklar

def bacaklar(df: pd.DataFrame) -> pd.DataFrame:
    """Her işlemi iki satıra ayırır: alıcının alım bacağı ve satıcının satım bacağı."""
    ortak = [c for c in ("zaman", "gun", "pay", "fiyat", "miktar", "tutar", "kki", "grup_ici", "fy", "fd",
                         "fark", "kapanisa_yakin", "islem_no") if c in df.columns]
    alim = df[ortak].copy()
    alim["kisi"], alim["grup"] = df["alici_kisi"], df["alici_grup"]
    alim["hesap"] = df["alici"]
    alim["karsi"], alim["karsi_grup"] = df["satici_kisi"], df["satici_grup"]
    alim["yon"] = "A"
    satim = df[ortak].copy()
    satim["kisi"], satim["grup"] = df["satici_kisi"], df["satici_grup"]
    satim["hesap"] = df["satici"]
    satim["karsi"], satim["karsi_grup"] = df["alici_kisi"], df["alici_grup"]
    satim["yon"] = "S"
    b = pd.concat([alim, satim], ignore_index=True)
    b["sira"] = np.r_[np.arange(len(df)), np.arange(len(df))]
    return b.sort_values(["zaman", "sira", "yon"], kind="stable").reset_index(drop=True)


# ----------------------------------------------------------------------------- özet

def yatirimci_ozeti(df: pd.DataFrame, ayar: Ayarlar | None = None) -> pd.DataFrame:
    """Kişi bazında gösterge tablosu. df: kimlik_ekle + fiyat_hareketi_isaretle + kapanis_isaretle uygulanmış döküm."""
    ayar = ayar or Ayarlar()
    b = bacaklar(df)
    toplam_adet = df["miktar"].sum()
    toplam_fy_adet = df.loc[df["fy"], "miktar"].sum()
    toplam_fd_adet = df.loc[df["fd"], "miktar"].sum()
    toplam_yukselis = df.loc[df["fy"], "fark"].sum()
    toplam_dusus = -df.loc[df["fd"], "fark"].sum()

    a = b[b["yon"] == "A"]
    s = b[b["yon"] == "S"]
    g = pd.DataFrame(index=pd.Index(sorted(set(b["kisi"])), name="kisi"))
    g["grup"] = b.drop_duplicates("kisi").set_index("kisi")["grup"]
    g["alis_adet"] = a.groupby("kisi")["miktar"].sum()
    g["satis_adet"] = s.groupby("kisi")["miktar"].sum()
    g["alis_tutar"] = a.groupby("kisi")["tutar"].sum()
    g["satis_tutar"] = s.groupby("kisi")["tutar"].sum()
    g["alis_islem_sayisi"] = a.groupby("kisi").size()
    g["satis_islem_sayisi"] = s.groupby("kisi").size()
    g = g.fillna({c: 0 for c in g.columns if c != "grup"})
    g["alis_payi_%"] = 100 * g["alis_adet"] / toplam_adet
    g["satis_payi_%"] = 100 * g["satis_adet"] / toplam_adet
    g["islem_payi_%"] = (g["alis_payi_%"] + g["satis_payi_%"]) / 2
    g["ort_alis_fiyati"] = g["alis_tutar"] / g["alis_adet"].replace(0, np.nan)
    g["ort_satis_fiyati"] = g["satis_tutar"] / g["satis_adet"].replace(0, np.nan)
    g["net_adet"] = g["alis_adet"] - g["satis_adet"]

    fy = a[a["fy"]]
    g["fy_islem_sayisi"] = fy.groupby("kisi").size()
    g["fy_adet"] = fy.groupby("kisi")["miktar"].sum()
    g["fiyata_yukari_katki_TL"] = fy.groupby("kisi")["fark"].sum()
    fd = s[s["fd"]]
    g["fd_islem_sayisi"] = fd.groupby("kisi").size()
    g["fd_adet"] = fd.groupby("kisi")["miktar"].sum()
    g["fiyata_asagi_katki_TL"] = -fd.groupby("kisi")["fark"].sum()
    g = g.fillna({c: 0 for c in ("fy_islem_sayisi", "fy_adet", "fiyata_yukari_katki_TL",
                                  "fd_islem_sayisi", "fd_adet", "fiyata_asagi_katki_TL")})
    g["fy_payi_piyasa_%"] = 100 * g["fy_adet"] / (toplam_fy_adet or np.nan)
    g["fy_orani_kendi_alislari_%"] = 100 * g["fy_adet"] / g["alis_adet"].replace(0, np.nan)
    g["yukselis_katki_payi_%"] = 100 * g["fiyata_yukari_katki_TL"] / (toplam_yukselis or np.nan)
    g["fd_payi_piyasa_%"] = 100 * g["fd_adet"] / (toplam_fd_adet or np.nan)
    g["dusus_katki_payi_%"] = 100 * g["fiyata_asagi_katki_TL"] / (toplam_dusus or np.nan)

    kki = df[df["kki"]]
    g["kki_islem_sayisi"] = kki.groupby("alici_kisi").size()
    g["kki_adet"] = kki.groupby("alici_kisi")["miktar"].sum()
    g["grup_ici_alis_adet"] = a[a["grup_ici"]].groupby("kisi")["miktar"].sum()
    g["grup_ici_satis_adet"] = s[s["grup_ici"]].groupby("kisi")["miktar"].sum()
    g = g.fillna({c: 0 for c in ("kki_islem_sayisi", "kki_adet", "grup_ici_alis_adet", "grup_ici_satis_adet")})
    g["kki_orani_kendi_hacmi_%"] = 100 * g["kki_adet"] / g["alis_adet"].replace(0, np.nan)
    g["grup_ici_alis_orani_%"] = 100 * g["grup_ici_alis_adet"] / g["alis_adet"].replace(0, np.nan)
    g["grup_ici_satis_orani_%"] = 100 * g["grup_ici_satis_adet"] / g["satis_adet"].replace(0, np.nan)

    if "kapanisa_yakin" in b.columns:
        g["kapanisa_yakin_alis_adet"] = a[a["kapanisa_yakin"]].groupby("kisi")["miktar"].sum()
        g["kapanisa_yakin_fy_adet"] = fy[fy["kapanisa_yakin"]].groupby("kisi")["miktar"].sum()
        g = g.fillna({"kapanisa_yakin_alis_adet": 0, "kapanisa_yakin_fy_adet": 0})

    gunler = b.groupby("kisi")["gun"].nunique()
    g["islem_yaptigi_gun"] = gunler
    iki_yonlu = b.groupby(["kisi", "gun"])["yon"].nunique()
    g["ayni_gun_alim_satim_gun"] = (iki_yonlu == 2).groupby("kisi").sum()

    g["toplam_adet"] = g["alis_adet"] + g["satis_adet"]
    g = g.sort_values("toplam_adet", ascending=False)
    g.insert(0, "sira", np.arange(1, len(g) + 1))
    return g


def grup_ozeti(ozet: pd.DataFrame) -> pd.DataFrame:
    """Grup bazında toplam paylar (her grup için)."""
    kolonlar = ["alis_adet", "satis_adet", "fy_adet", "fiyata_yukari_katki_TL", "kki_adet",
                "grup_ici_alis_adet", "alis_payi_%", "satis_payi_%", "fy_payi_piyasa_%", "yukselis_katki_payi_%"]
    gr = ozet.dropna(subset=["grup"]).groupby("grup")[kolonlar].sum()
    gr["kisi_sayisi"] = ozet.dropna(subset=["grup"]).groupby("grup").size()
    return gr


def kiyas(ozet: pd.DataFrame, kisi: str, ayar: Ayarlar | None = None) -> pd.DataFrame:
    """Kişinin her göstergede, belirli bir hacmin üzerindeki yatırımcılar arasındaki yüzdelik sırası.

    Örn. 'fy_orani_kendi_alislari_%' için 60 çıkarsa: kıyas kümesindeki yatırımcıların
    %60'ının oranı müvekkilinkinden düşük ya da ona eşittir. Bu, 'müvekkilin davranışı
    piyasadaki diğer aktif yatırımcılardan ayrışıyor mu?' sorusuna cevap verir.
    """
    ayar = ayar or Ayarlar()
    if kisi not in ozet.index:
        raise KeyError(f"'{kisi}' özet tablosunda yok.")
    kume = ozet[ozet["islem_payi_%"] >= 100 * ayar.kiyas_asgari_pay]
    metrikler = ["islem_payi_%", "fy_orani_kendi_alislari_%", "fy_payi_piyasa_%", "yukselis_katki_payi_%",
                 "kki_orani_kendi_hacmi_%", "grup_ici_alis_orani_%", "ayni_gun_alim_satim_gun"]
    satirlar = []
    for m in metrikler:
        if m not in kume.columns:
            continue
        deger = ozet.at[kisi, m]
        seri = kume[m].dropna()
        # orta sıra yüzdeliği: eşit değerlerin yarısı alta sayılır (çoğu yatırımcı 0 ise 0 değeri ~%50 çıkar)
        yuzdelik = (float(((seri < deger).sum() + 0.5 * (seri == deger).sum()) / len(seri) * 100)
                    if len(seri) and pd.notna(deger) else np.nan)
        satirlar.append({"gosterge": m, "muvekkil": deger, "kume_medyan": seri.median() if len(seri) else np.nan,
                         "kume_ust_ceyrek": seri.quantile(0.75) if len(seri) else np.nan,
                         "yuzdelik_sira": yuzdelik, "kume_buyuklugu": len(seri)})
    return pd.DataFrame(satirlar)


def karsi_taraf(df: pd.DataFrame, kisi: str, ilk: int | None = None) -> pd.DataFrame:
    """Kişinin işlemlerinde karşı tarafta kimlerin olduğu (adet ve pay). ilk=None: tamamı."""
    b = bacaklar(df)
    k = b[b["kisi"] == kisi]
    if k.empty:
        raise KeyError(f"'{kisi}' işlem dökümünde yok.")
    k = k.assign(karsi_grup=k["karsi_grup"].fillna("-"))
    tablo = k.pivot_table(index=["karsi", "karsi_grup"], columns="yon", values="miktar",
                          aggfunc="sum", fill_value=0)
    tablo = tablo.reindex(columns=["A", "S"], fill_value=0).rename(
        columns={"A": "muvekkil_alis_adet", "S": "muvekkil_satis_adet"})
    tablo["toplam"] = tablo.sum(axis=1)
    tablo = tablo[tablo["toplam"] > 0]
    tablo["pay_%"] = 100 * tablo["toplam"] / tablo["toplam"].sum()
    tablo = tablo.sort_values("toplam", ascending=False).reset_index()
    return tablo.head(ilk) if ilk else tablo


def gunluk(df: pd.DataFrame) -> pd.DataFrame:
    g = df.groupby("gun").agg(acilis=("fiyat", "first"), en_yuksek=("fiyat", "max"), en_dusuk=("fiyat", "min"),
                              kapanis=("fiyat", "last"), hacim_adet=("miktar", "sum"), hacim_tutar=("tutar", "sum"),
                              islem_sayisi=("fiyat", "size"))
    g["agirlikli_ort_fiyat"] = g["hacim_tutar"] / g["hacim_adet"]
    g["getiri_%"] = 100 * g["kapanis"].pct_change()
    return g


def gunluk_paylar(df: pd.DataFrame, kisiler: list[str]) -> pd.DataFrame:
    """Seçilen kişilerin gün bazında alış/satış payları (%)."""
    b = bacaklar(df)
    toplam = df.groupby("gun")["miktar"].sum()
    sonuc = {}
    for kisi in kisiler:
        k = b[b["kisi"] == kisi]
        for yon, ad in (("A", "alis"), ("S", "satis")):
            sonuc[f"{kisi}_{ad}_%"] = 100 * k[k["yon"] == yon].groupby("gun")["miktar"].sum() / toplam
    return pd.DataFrame(sonuc).reindex(toplam.index).fillna(0)


def donem_duyarliligi(df: pd.DataFrame, kisi: str, siklik: str = "W") -> pd.DataFrame:
    """İnceleme dönemini alt dönemlere bölüp müvekkilin paylarının dönem içinde nasıl değiştiğini gösterir.

    Rapordaki tespitler dönemin tamamı için verilmişse, müvekkilin ağırlığının yalnız belli
    alt dönemlerde mi yoğunlaştığı burada görülür.
    """
    df = df.copy()
    df["donem"] = df["zaman"].dt.to_period(siklik).astype(str)
    satirlar = []
    for donem, parca in df.groupby("donem"):
        oz = yatirimci_ozeti(parca)
        satir = {"donem": donem, "ilk_fiyat": parca["fiyat"].iloc[0], "son_fiyat": parca["fiyat"].iloc[-1],
                 "hacim_adet": parca["miktar"].sum()}
        if kisi in oz.index:
            for m in ("sira", "alis_payi_%", "satis_payi_%", "fy_payi_piyasa_%", "yukselis_katki_payi_%"):
                satir[m] = oz.at[kisi, m]
        satirlar.append(satir)
    return pd.DataFrame(satirlar)


# ----------------------------------------------------------------------------- menfaat

def menfaat(df: pd.DataFrame, kisi: str, baslangic_adet: float = 0.0, baslangic_fiyat: float | None = None,
            bitis_fiyat: float | None = None, komisyon_orani: float = 0.0) -> dict:
    """Kişinin dönem içi menfaatini iki yöntemle hesaplar.

    1) Dönemsel portföy yöntemi:
       (satış tutarı + dönem sonu adet × dönem sonu fiyat) − (alış tutarı + dönem başı adet × dönem başı fiyat)
    2) FIFO: satışlar en eski alışlarla eşleştirilir; gerçekleşen kâr + dönem sonunda elde kalanın
       değerleme farkı (gerçekleşmemiş kâr) ayrı gösterilir.

    KKİ işlemleri (alıcı ve satıcı aynı kişi) mülkiyeti değiştirmediği için FIFO'dan çıkarılır; dönemsel
    yöntemde zaten birbirini götürür. Komisyon oranı verilirse her bacağın tutarından düşülür.
    Dönem başı / sonu fiyatı verilmezse ilk / son işlem fiyatı kullanılır. Rapordaki yöntem farklıysa
    (ör. dönem sonu değerlemesinde başka bir fiyat) sonuç değişir; farkı ayrıca gösterin.
    """
    b = bacaklar(df)
    k = b[b["kisi"] == kisi]
    if k.empty:
        raise KeyError(f"'{kisi}' işlem dökümünde yok.")
    bas_f = float(df["fiyat"].iloc[0]) if baslangic_fiyat is None else float(baslangic_fiyat)
    bit_f = float(df["fiyat"].iloc[-1]) if bitis_fiyat is None else float(bitis_fiyat)
    alis_t = k.loc[k["yon"] == "A", "tutar"].sum()
    satis_t = k.loc[k["yon"] == "S", "tutar"].sum()
    alis_a = k.loc[k["yon"] == "A", "miktar"].sum()
    satis_a = k.loc[k["yon"] == "S", "miktar"].sum()
    bitis_adet = baslangic_adet + alis_a - satis_a
    komisyon = komisyon_orani * (alis_t + satis_t)
    donemsel = (satis_t + bitis_adet * bit_f) - (alis_t + baslangic_adet * bas_f) - komisyon

    kuyruk: deque[list[float]] = deque()
    if baslangic_adet > 0:
        kuyruk.append([float(baslangic_adet), bas_f])
    gerceklesen = 0.0
    karsiliksiz_satis = 0.0
    for _, r in k[~k["kki"]].iterrows():
        if r["yon"] == "A":
            kuyruk.append([float(r["miktar"]), float(r["fiyat"])])
            continue
        kalan = float(r["miktar"])
        while kalan > 1e-9 and kuyruk:
            lot = kuyruk[0]
            al = min(kalan, lot[0])
            gerceklesen += al * (float(r["fiyat"]) - lot[1])
            lot[0] -= al
            kalan -= al
            if lot[0] <= 1e-9:
                kuyruk.popleft()
        if kalan > 1e-9:
            karsiliksiz_satis += kalan
    eldeki = sum(l[0] for l in kuyruk)
    maliyet = sum(l[0] * l[1] for l in kuyruk)
    gerceklesmemis = eldeki * bit_f - maliyet
    notlar = []
    if karsiliksiz_satis > 0:
        notlar.append(f"{karsiliksiz_satis:,.0f} adet satışın karşılığında alış yok: dönem başı pozisyonu "
                      "girilmemiş olabilir. Bu kısım FIFO'da kâr/zarara katılmadı.")
    if bitis_adet < 0:
        notlar.append("Dönem sonu adedi negatif çıktı; dönem başı pozisyonu eksik girilmiş olabilir.")
    return {
        "kisi": kisi,
        "donem_basi_fiyat": bas_f, "donem_sonu_fiyat": bit_f,
        "donem_basi_adet": baslangic_adet, "alis_adet": alis_a, "satis_adet": satis_a, "donem_sonu_adet": bitis_adet,
        "alis_tutar": alis_t, "satis_tutar": satis_t, "komisyon": komisyon,
        "donemsel_yontem_menfaat": donemsel,
        "fifo_gerceklesen": gerceklesen - komisyon,
        "fifo_gerceklesmemis": gerceklesmemis,
        "fifo_toplam": gerceklesen + gerceklesmemis - komisyon,
        "notlar": notlar,
    }


def hazirla(df_ham: pd.DataFrame, hesaplar: pd.DataFrame | None, ayar: Ayarlar | None = None
            ) -> tuple[pd.DataFrame, str]:
    """Kimlik, fiyat hareketi ve kapanış işaretlerini tek seferde ekler."""
    ayar = ayar or Ayarlar()
    df = kimlik_ekle(df_ham, hesaplar)
    df, yontem = fiyat_hareketi_isaretle(df)
    df = kapanis_isaretle(df, ayar)
    return df, yontem
