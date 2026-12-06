"""Sentetik örnek veri: araçları denemek ve test etmek için. Gerçek kişi ya da pay içermez.

Senaryo: 'ORNEK' payında 30 işlem günü. Dört kişilik bir grup (G1) 10-25. günler arasında
kendinden kendine, karşılıklı ve fiyat yükseltici işlemlerle fiyatı yukarı taşır, sık emir iptal eder.
SPK'nın gruba dahil ettiği 'Müvekkil' ise dönem boyunca ağırlıkla pasif alım yapan, payı elde tutan
orta hacimli bir yatırımcıdır. Endeks yatay seyreder; 20. gün bir KAP açıklaması vardır.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

GRUP = {"Grup Üyesi 1": ["H901", "H902"], "Grup Üyesi 2": ["H903"], "Grup Üyesi 3": ["H904"],
        "Grup Üyesi 4": ["H905"]}
MUVEKKIL = ("Müvekkil", "H900")


def _adim(fiyat: float) -> float:
    return 0.01 if fiyat < 20 else 0.02


def uret(klasor: str = "ornek_veri", tohum: int = 7) -> list[str]:
    rng = np.random.default_rng(tohum)
    hedef = Path(klasor)
    hedef.mkdir(parents=True, exist_ok=True)
    normaller = [f"H{i:03d}" for i in range(1, 151)]
    grup_hesaplari = [h for hs in GRUP.values() for h in hs]
    gunler = pd.bdate_range("2026-03-02", periods=30)
    fiyat = 10.0
    islem_satirlari, emir_satirlari = [], []
    emir_say = 0

    def emir(zaman, hesap, yon, f, m, olay, no=None):
        nonlocal emir_say
        if no is None:
            emir_say += 1
            no = f"E{emir_say:07d}"
        emir_satirlari.append({"Emir Zamanı": zaman, "Emir No": no, "Hesap No": hesap,
                               "Alış/Satış": "Alış" if yon == "A" else "Satış", "Fiyat": round(f, 2),
                               "Miktar": int(m), "Olay": olay})
        return no

    for gi, gun in enumerate(gunler):
        manip = 9 <= gi <= 24
        n = int(rng.integers(160, 240))
        saniyeler = np.sort(rng.integers(0, 8 * 3600, n))
        for sn in saniyeler:
            zaman = gun + pd.Timedelta(hours=10) + pd.Timedelta(seconds=int(sn))
            r = rng.random()
            tur = "grup" if (manip and r < 0.30) or (not manip and r < 0.04) else ("muv" if r > 0.955 else "normal")
            adim = _adim(fiyat)
            if tur == "normal":
                alici, satici = rng.choice(normaller, 2, replace=False)
                hareket = rng.choice([-1, 0, 1], p=[0.36, 0.30, 0.34])
                miktar = int(rng.integers(1, 40) * 100)
            elif tur == "grup":
                alici = rng.choice(grup_hesaplari)
                q = rng.random()
                if q < 0.12:
                    satici = "H902" if alici == "H901" else ("H901" if alici == "H902" else rng.choice(grup_hesaplari))
                elif q < 0.50:
                    satici = rng.choice([h for h in grup_hesaplari if h != alici])
                else:
                    satici = rng.choice(normaller)
                hareket = rng.choice([0, 1], p=[0.35, 0.65]) if manip else rng.choice([-1, 0, 1])
                miktar = int(rng.integers(20, 150) * 100)
            else:
                if rng.random() < 0.75:
                    alici, satici = MUVEKKIL[1], rng.choice(normaller)
                    hareket = rng.choice([-1, 0, 1], p=[0.45, 0.45, 0.10])
                else:
                    alici, satici = rng.choice(normaller), MUVEKKIL[1]
                    hareket = rng.choice([-1, 0, 1], p=[0.15, 0.45, 0.40])
                miktar = int(rng.integers(5, 40) * 100)
            yeni_fiyat = max(1.0, round(fiyat + hareket * adim, 2))
            if hareket > 0:
                aktif = "A"
            elif hareket < 0:
                aktif = "S"
            else:
                aktif = rng.choice(["A", "S"])
            islem_satirlari.append({"İşlem Tarihi": zaman.strftime("%d.%m.%Y"), "Saat": zaman.strftime("%H:%M:%S"),
                                    "Pay Kodu": "ORNEK", "Fiyat": f"{yeni_fiyat:.2f}".replace(".", ","),
                                    "Miktar": miktar, "Alıcı Hesap": alici, "Satıcı Hesap": satici,
                                    "Aktif Taraf": "Alıcı" if aktif == "A" else "Satıcı"})
            baslatan, yon = (alici, "A") if aktif == "A" else (satici, "S")
            no = emir(zaman - pd.Timedelta(seconds=1), baslatan, yon, yeni_fiyat, miktar, "Yeni")
            emir(zaman, baslatan, yon, yeni_fiyat, miktar, "Gerçekleşme", no)
            fiyat = yeni_fiyat
            if tur == "grup" and manip and rng.random() < 0.6:
                for _ in range(int(rng.integers(1, 4))):
                    gecikme = int(rng.integers(2, 25))
                    h = rng.choice(grup_hesaplari)
                    no = emir(zaman + pd.Timedelta(seconds=gecikme), h, "A", fiyat - adim * rng.integers(1, 4),
                              int(rng.integers(100, 600) * 100), "Yeni")
                    emir(zaman + pd.Timedelta(seconds=gecikme + int(rng.integers(3, 40))), h, "A", fiyat, 0, "İptal", no)
            elif tur == "normal" and rng.random() < 0.08:
                h = rng.choice(normaller)
                y = rng.choice(["A", "S"])
                no = emir(zaman, h, y, fiyat, int(rng.integers(1, 30) * 100), "Yeni")
                emir(zaman + pd.Timedelta(minutes=int(rng.integers(5, 120))), h, y, fiyat, 0, "İptal", no)
        if manip and rng.random() < 0.7:
            zaman = gun + pd.Timedelta(hours=18, minutes=5)
            fiyat = round(fiyat + 2 * _adim(fiyat), 2)
            islem_satirlari.append({"İşlem Tarihi": zaman.strftime("%d.%m.%Y"), "Saat": zaman.strftime("%H:%M:%S"),
                                    "Pay Kodu": "ORNEK", "Fiyat": f"{fiyat:.2f}".replace(".", ","),
                                    "Miktar": int(rng.integers(50, 200) * 100), "Alıcı Hesap": rng.choice(grup_hesaplari),
                                    "Satıcı Hesap": rng.choice(normaller), "Aktif Taraf": "Alıcı"})

    islem = pd.DataFrame(islem_satirlari)
    em = pd.DataFrame(emir_satirlari)
    em["Emir Zamanı"] = pd.to_datetime(em["Emir Zamanı"]).dt.strftime("%d.%m.%Y %H:%M:%S")

    hesaplar = [{"hesap": h, "kisi": h, "grup": "", "muvekkil": 0, "baslangic_adet": 0} for h in normaller]
    for kisi, hs in GRUP.items():
        hesaplar += [{"hesap": h, "kisi": kisi, "grup": "G1", "muvekkil": 0, "baslangic_adet": 0} for h in hs]
    hesaplar.append({"hesap": MUVEKKIL[1], "kisi": MUVEKKIL[0], "grup": "G1", "muvekkil": 1,
                     "baslangic_adet": 50000})

    endeks_deger = 10000 * np.cumprod(1 + rng.normal(0, 0.006, len(gunler)))
    endeks = pd.DataFrame({"tarih": gunler.strftime("%d.%m.%Y"), "kapanis": endeks_deger.round(2)})
    kap = pd.DataFrame([{"tarih": gunler[19].strftime("%d.%m.%Y"), "saat": "18:45",
                         "baslik": "Finansal rapor (örnek)"}])

    # Bağlantı bilgileri: Grup Üyesi 1 ve 2 aynı IP'yi, grup üyeleri ortak temsilciyi paylaşır;
    # müvekkilin temsilcisi ve IP'si farklıdır, yalnız aracı kurumu ortaktır (zayıf bağ).
    bilgiler = pd.DataFrame([
        {"hesap": "H901", "temsilci": "T1", "ip": "10.0.0.5", "iban": "TR000000000000000000000901", "uye": "ORNEKAK"},
        {"hesap": "H902", "temsilci": "T1", "ip": "10.0.0.5", "iban": "TR000000000000000000000902", "uye": "ORNEKAK"},
        {"hesap": "H903", "temsilci": "T1", "ip": "10.0.0.5", "iban": "TR000000000000000000000903", "uye": "ORNEKAK"},
        {"hesap": "H904", "temsilci": "T1", "ip": "10.0.0.9", "iban": "TR000000000000000000000904", "uye": "ORNEKAK"},
        {"hesap": "H905", "temsilci": "T1", "ip": "10.0.0.9", "iban": "TR000000000000000000000905", "uye": "ORNEKAK"},
        {"hesap": MUVEKKIL[1], "temsilci": "T7", "ip": "192.168.1.20", "iban": "TR000000000000000000000900",
         "uye": "ORNEKAK"},
    ])
    # Yasak listesi (servis biçiminde, sentetik): grup üyeleri iki ayrı payda birlikte yasaklı, müvekkil yok.
    yasak = []
    for i, kisi in enumerate(GRUP):
        for pay, karar, tarih in (("ORNEK", "10/100", "2026-06-01T00:00:00"), ("BASKA", "20/200", "2025-11-03T00:00:00")):
            if pay == "BASKA" and i > 1:
                continue
            yasak.append({"unvan": f"{kisi.upper()} (1)", "mkkSicilNo": f"9{i}***{i}********", "pay": f"{pay} AŞ",
                          "payKodu": pay, "kurulKararTarihi": tarih, "kurulKararNo": karar})
    (hedef / "yasaklar.json").write_text(json.dumps(yasak, ensure_ascii=False, indent=1), encoding="utf-8")

    yollar = {
        "bilgiler.csv": bilgiler,
        "islemler.xlsx": islem, "emirler.csv": em, "hesaplar.csv": pd.DataFrame(hesaplar),
        "endeks.csv": endeks, "kap.csv": kap,
    }
    sonuc = []
    for ad, df in yollar.items():
        yol = hedef / ad
        if ad.endswith(".xlsx"):
            df.to_excel(yol, index=False)
        else:
            df.to_csv(yol, index=False, encoding="utf-8-sig")
        sonuc.append(str(yol))
    sonuc.append(str(hedef / "yasaklar.json"))
    return sonuc
