import json

import pandas as pd
import pytest

from spk_inceleme import eszamanlilik, islemler, ortak_kanal, pismanlik, yasaklar
from spk_inceleme.kolonlar import ISLEM_KOLONLARI, kolonlari_esle


# ------------------------------------------------------------------ 107/3
def test_odeme_asgari_ve_iki_kat():
    assert pismanlik.odeme_tutari(100_000) == 500_000
    assert pismanlik.odeme_tutari(1_400_000) == 2_800_000
    assert pismanlik.odeme_tutari(1_400_000, 5_000_000) == 12_800_000
    assert pismanlik.odeme_tutari(-50_000) == 500_000


def test_ceza_evreleri_alt_sinir():
    yok = pismanlik.ceza_hesapla("yok")
    assert yok.sonuc_ay == pytest.approx(30) and yok.erteleme_hagb_mumkun is False
    assert pismanlik.ceza_hesapla("sorusturma_oncesi").sonuc_ay == 0
    sor = pismanlik.ceza_hesapla("sorusturma")
    assert sor.sonuc_ay == pytest.approx(15) and sor.erteleme_hagb_mumkun
    kov = pismanlik.ceza_hesapla("kovusturma")
    assert kov.sonuc_ay == pytest.approx(20) and kov.erteleme_hagb_mumkun
    # zincirleme 1/4: 45 ay -> 2/3 = 30 -> 5/6 = 25 ay (2 yılın üstünde)
    assert pismanlik.ceza_hesapla("kovusturma", zincirleme_orani=0.25).erteleme_hagb_mumkun is False


def test_ceza_gecersiz_girdi():
    with pytest.raises(ValueError):
        pismanlik.ceza_hesapla("yok", temel_ay=20)
    with pytest.raises(ValueError):
        pismanlik.ceza_hesapla("yok", zincirleme_orani=0.1)


# ------------------------------------------------------------------ eşgüdüm
@pytest.fixture
def dokum():
    ham = pd.DataFrame({
        "Tarih": ["02.03.2026"] * 5 + ["03.03.2026"] * 2,
        "Saat": ["10:00:00", "10:00:30", "11:00:00", "12:00:00", "12:00:20", "10:00:00", "10:05:00"],
        "Fiyat": ["10", "10", "11", "12", "12", "13", "13"],
        "Adet": [100, 50, 200, 80, 40, 60, 60],
        "Alıcı": ["M", "G1", "M", "M", "G2", "G1", "M"],
        "Satıcı": ["X", "Y", "G1", "Z", "W", "M", "Q"],
    })
    df = islemler.islemleri_hazirla(kolonlari_esle(ham, ISLEM_KOLONLARI))
    hazir, _ = islemler.hazirla(df, None)
    return hazir


def test_karsi_taraf_eslesmesi(dokum):
    t = eszamanlilik.karsi_taraf_eslesmesi(dokum, "M", ["G1", "G2"])
    top = t[t["gun"] == "TOPLAM"].iloc[0]
    # M toplam: 100+200+80+60+60 = 500; listeyle: 200 (G1 satıcı) + 60 (G1 alıcı) = 260
    assert top["muvekkil_adet"] == 500 and top["listeyle_adet"] == 260


def test_es_zamanli(dokum):
    ayr, oz = eszamanlilik.es_zamanli_islemler(dokum, "M", ["G1", "G2"], saniye=60)
    assert set(oz["diger_kisi"]) == {"G1", "G2"}
    # fiyat toleransı sıfırken farklı fiyatlı eşleşme olmaz
    assert (ayr["muvekkil_fiyat"] == ayr["diger_fiyat"]).all()
    ayr2, _ = eszamanlilik.es_zamanli_islemler(dokum, "M", ["G1", "G2"], saniye=10)
    assert ayr2.empty


def test_rol_paylasimi(dokum):
    r = eszamanlilik.rol_paylasimi(dokum, "M", ["G1", "G2"]).set_index("gun")
    # 03.03: M net 0 (60 sattı, 60 aldı), G1 net +60 -> tek taraflı
    assert r.iloc[-1]["iliski"] == "tek_tarafli"
    # 02.03: M net +380, liste net: G1 +50-200, G2 +40 -> -110 -> karşıt
    assert r.iloc[0]["iliski"] == "karsit"


def test_liste_yoksa_hata(dokum):
    with pytest.raises(ValueError):
        eszamanlilik.karsi_taraf_eslesmesi(dokum, "M")


# ------------------------------------------------------------------ bağlantı
def test_ortak_degerler(tmp_path):
    p = tmp_path / "b.csv"
    pd.DataFrame({"Ad Soyad": ["Müvekkil", "A", "B"], "IP Adresi": ["1.1.1.1", "1.1.1.1", "2.2.2.2"],
                  "IBAN": ["TR11 0000", "TR22", "TR11 0000 "], "Temsilci": ["T1", "T2", "T3"]}).to_csv(p, index=False)
    t = ortak_kanal.baglanti_yukle(str(p))
    ortak, ozet = ortak_kanal.ortak_degerler(t, "Müvekkil")
    assert set(ortak["kolon"]) == {"ip", "iban"}
    assert ozet.set_index("kolon").loc["temsilci", "ortak_deger_sayisi"] == 0


# ------------------------------------------------------------------ yasaklar
def test_yasak_eslesme_ve_sicil(tmp_path):
    kayit = [
        {"unvan": "AYŞE YILMAZ (2)", "mkkSicilNo": "12***678", "pay": "P AŞ", "payKodu": "PPP",
         "kurulKararTarihi": "2026-01-02T00:00:00", "kurulKararNo": "1/10"},
        {"unvan": "Ali Veli (1)", "mkkSicilNo": "99***999", "pay": "P AŞ", "payKodu": "PPP",
         "kurulKararTarihi": "2026-01-02T00:00:00", "kurulKararNo": "1/10"},
        {"unvan": "ALİ VELİ (1)", "mkkSicilNo": "99***999", "pay": "R AŞ", "payKodu": "RRR",
         "kurulKararTarihi": "2025-05-05T00:00:00", "kurulKararNo": "2/20"},
    ]
    p = tmp_path / "y.json"
    p.write_text(json.dumps(kayit, ensure_ascii=False), encoding="utf-8")
    t = yasaklar.yukle(str(p))
    kisiler = pd.DataFrame({"kisi": ["Ayşe Yılmaz", "Ali Veli", "Yok Kişi"], "mkk": ["12345678", "11111111", ""]})
    e = yasaklar.kisileri_ara(t, kisiler)
    assert set(e["kisi"]) == {"Ayşe Yılmaz", "Ali Veli"}
    assert e.loc[e["kisi"] == "Ayşe Yılmaz", "sicil_uyumlu"].iloc[0]
    assert not e.loc[e["kisi"] == "Ali Veli", "sicil_uyumlu"].any()
    b = yasaklar.birlikte_yasaklananlar(e)
    assert b.iloc[0]["kisi_sayisi"] == 2
    assert yasaklar.pay_karari(t, "rrr").iloc[0]["kurulKararNo"] == "2/20"
    assert yasaklar.pay_karari(t, "YOK").empty
