import pandas as pd
import pytest

from spk_inceleme import bulten, emirler, islemler
from spk_inceleme.kolonlar import ISLEM_KOLONLARI, kolonlari_esle, sayiya_cevir


@pytest.fixture
def kucuk_dokum():
    ham = pd.DataFrame({
        "İşlem Tarihi": ["02.03.2026"] * 4,
        "Saat": ["10:00:00", "10:01:00", "10:02:00", "17:58:00"],
        "Fiyat": ["10,00", "12,00", "15,00", "15,00"],
        "Adet": [100, 100, 150, 50],
        "Alıcı Hesap": ["X", "X", "Z", "X"],
        "Satıcı Hesap": ["Y", "Y", "X", "X"],
        "Aktif Taraf": ["Alıcı", "Alıcı", "Satıcı", "Alıcı"],
    })
    df = islemler.islemleri_hazirla(kolonlari_esle(ham, ISLEM_KOLONLARI))
    hazir, yontem = islemler.hazirla(df, None)
    return hazir, yontem


def test_kolon_esleme_ve_sayi():
    ham = pd.DataFrame({"Gerçekleşme Fiyatı": ["1.234,50"], "Alıcı Müşteri No": ["1"], "Satıcı Müşteri No": ["2"],
                        "Lot": [3], "Tarih": ["01.01.2026"]})
    df = kolonlari_esle(ham, ISLEM_KOLONLARI)
    assert {"fiyat", "alici", "satici", "miktar", "tarih"} <= set(df.columns)
    assert sayiya_cevir(df["fiyat"]).iloc[0] == pytest.approx(1234.5)


def test_ozet_kki_fy(kucuk_dokum):
    df, yontem = kucuk_dokum
    assert "Aktif taraf" in yontem
    oz = islemler.yatirimci_ozeti(df)
    x = oz.loc["X"]
    assert x["alis_adet"] == 250 and x["satis_adet"] == 200
    assert x["alis_payi_%"] == pytest.approx(62.5)
    assert x["kki_adet"] == 50
    assert x["fy_adet"] == 100          # yalnız 12,00'lik işlem (alıcı aktif, fiyat yükseldi)
    assert x["kapanisa_yakin_alis_adet"] == 50
    assert oz["alis_payi_%"].sum() == pytest.approx(100)


def test_menfaat_iki_yontem_ayni(kucuk_dokum):
    df, _ = kucuk_dokum
    m = islemler.menfaat(df, "X")
    assert m["donemsel_yontem_menfaat"] == pytest.approx(800)
    assert m["fifo_gerceklesen"] == pytest.approx(650)
    assert m["fifo_gerceklesmemis"] == pytest.approx(150)
    assert m["fifo_toplam"] == pytest.approx(800)


def test_grup_ici(kucuk_dokum):
    df, _ = kucuk_dokum
    hesaplar = pd.DataFrame({"hesap": ["X", "Y", "Z"], "kisi": ["X", "Y", "Z"], "grup": ["G", "G", None],
                             "muvekkil": [False] * 3, "baslangic_adet": [0.0] * 3})
    df2 = islemler.kimlik_ekle(df, hesaplar)
    assert df2["grup_ici"].sum() == 2     # X-Y arasındaki iki işlem; X-X KKİ sayılır, grup içi değil


def test_kiyas_orta_sira(kucuk_dokum):
    df, _ = kucuk_dokum
    oz = islemler.yatirimci_ozeti(df)
    k = islemler.kiyas(oz, "X", islemler.Ayarlar(kiyas_asgari_pay=0))
    satir = k.set_index("gosterge").loc["islem_payi_%"]
    assert satir["yuzdelik_sira"] == pytest.approx(100 * 2.5 / 3)   # 3 kişi içinde en yüksek, orta sıra


def test_emir_iptal_turkce():
    em = pd.DataFrame({
        "zaman": ["02.03.2026 10:00:00", "02.03.2026 10:00:10", "02.03.2026 10:01:00"],
        "emir_no": ["1", "1", "2"], "hesap": ["X", "X", "X"], "yon": ["Alış", "Alış", "Satış"],
        "fiyat": [10, 10, 11], "miktar": [500, 0, 100], "olay": ["Yeni", "İPTAL", "Yeni"],
    })
    em = emirler.kisi_ekle(emirler.emirleri_hazirla(em), None)
    oz = emirler.emir_ozeti(em).set_index("yon")
    assert oz.loc["A", "iptal_sayisi"] == 1
    assert oz.loc["A", "iptal_miktari"] == 500
    assert oz.loc["A", "iptal_edilen_emir_medyan_omur_sn"] == 10


def test_bulten():
    metin = ("1. Suç Duyuruları\nÖrnek A.Ş. (ORNEK) payında yapılan inceleme sonucunda, Kurul Karar Organı'nın "
             "28.11.2026 tarih ve 60/1500 sayılı Kararı ile; SPKn'nun 107 nci maddesinin birinci fıkrası "
             "kapsamında\nAyşe Deneme\nhakkında suç duyurusunda bulunulmasına karar verilmiştir.\n"
             "2. İdari Para Cezaları\nX\n")
    t = bulten.suc_duyurularini_ayikla(metin)
    assert len(t) == 1
    assert t.iloc[0]["karar_sayisi"] == "60/1500"
    assert "ORNEK" in t.iloc[0]["pay_kodlari"]
    assert "Ayşe Deneme" in t.iloc[0]["aday_kisi_adlari"]
