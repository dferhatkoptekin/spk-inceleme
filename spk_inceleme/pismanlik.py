"""SPKn 107/3 etkin pişmanlık ödemesi ve ceza senaryoları.

Kanun metni (6362 s. SPKn m.107/3, mevzuat.gov.tr, son kontrol 06.12.2026):
  Birinci fıkradaki suçu işleyen kişi pişmanlık göstererek, beş yüz bin TL'den az olmamak
  üzere, elde ettiği veya elde edilmesine sebep olduğu menfaatin iki katı kadar parayı Hazineye;
  a) soruşturma başlamadan önce öderse cezaya hükmolunmaz,
  b) soruşturma evresinde öderse ceza yarı oranında indirilir,
  c) kovuşturma evresinde hüküm verilinceye kadar öderse ceza üçte bir oranında indirilir.

107/1 cezası: 3–5 yıl hapis ve 5.000–10.000 gün adli para cezası (APC menfaatten az olamaz).

Ceza hesabında sıra TCK 61/5'e göre: temel ceza -> zincirleme suç artırımı (TCK 43, 1/4–3/4)
-> şahsi indirim (burada 107/3) -> takdiri indirim (TCK 62, 1/6'ya kadar).
Erteleme (TCK 51/1) ve HAGB (CMK 231/5, 7589 s. Kanunla 16.07.2026'da değişik) için sınır
2 yıl veya daha az hapis. HAGB ayrıca zararın giderilmesini arar (CMK 231/6-c).

Bu modül bir hesap yardımcısıdır; hukuki değerlendirmenin yerini tutmaz.
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

ASGARI_ODEME = 500_000.0
ALT_AY, UST_AY = 36, 60
EVRELER = {
    "yok": (None, "Ödeme yapılmadı"),
    "sorusturma_oncesi": (0.0, "Soruşturma başlamadan önce ödeme: cezaya hükmolunmaz (107/3-a)"),
    "sorusturma": (0.5, "Soruşturma evresinde ödeme: ceza 1/2 indirilir (107/3-b)"),
    "kovusturma": (2 / 3, "Kovuşturmada hükümden önce ödeme: ceza 1/3 indirilir (107/3-c)"),
}
ERTELEME_HAGB_SINIR_AY = 24


def odeme_tutari(kendi_menfaat: float, sebep_olunan_menfaat: float = 0.0) -> float:
    """107/3 ödemesi: (kendi + sebep olunan) menfaatin iki katı, en az 500.000 TL.

    'Elde ettiği veya elde edilmesine sebep olduğu' ibaresinin grup dosyalarında başkalarının
    menfaatini kapsayıp kapsamadığına dair yerleşik bir karar repo hazırlanırken bulunamadı;
    bu yüzden iki tutarı ayrı girdi olarak alıp senaryo halinde gösteriyoruz.
    """
    toplam = max(float(kendi_menfaat), 0.0) + max(float(sebep_olunan_menfaat), 0.0)
    return max(ASGARI_ODEME, 2 * toplam)


def odeme_senaryolari(kendi_menfaat: float, sebep_olunan: list[float] | None = None) -> pd.DataFrame:
    satirlar = [{"senaryo": "Yalnız kişinin kendi menfaati", "kendi_menfaat": kendi_menfaat,
                 "sebep_olunan_menfaat": 0.0, "odeme_TL": odeme_tutari(kendi_menfaat)}]
    for s in sebep_olunan or []:
        satirlar.append({"senaryo": "Kendi + elde edilmesine sebep olunan", "kendi_menfaat": kendi_menfaat,
                         "sebep_olunan_menfaat": s, "odeme_TL": odeme_tutari(kendi_menfaat, s)})
    t = pd.DataFrame(satirlar)
    t["asgari_tutar_uygulandi"] = t["odeme_TL"] == ASGARI_ODEME
    return t


@dataclass
class CezaSonucu:
    evre: str
    temel_ay: float
    zincirleme_sonrasi_ay: float
    pismanlik_sonrasi_ay: float | None
    sonuc_ay: float | None
    erteleme_hagb_mumkun: bool | None
    aciklama: str


def ceza_hesapla(evre: str = "yok", temel_ay: float = ALT_AY, zincirleme_orani: float = 0.0,
                 takdiri: bool = True) -> CezaSonucu:
    """Hapis cezası (ay) hesabı. zincirleme_orani 0 ya da 0.25–0.75 (TCK 43)."""
    if evre not in EVRELER:
        raise ValueError(f"evre şunlardan biri olmalı: {', '.join(EVRELER)}")
    if not ALT_AY <= temel_ay <= UST_AY:
        raise ValueError("107/1 temel cezası 36–60 ay arasında olmalı.")
    if zincirleme_orani and not 0.25 <= zincirleme_orani <= 0.75:
        raise ValueError("Zincirleme suç artırımı 1/4 ile 3/4 arasında olmalı.")
    carpan, aciklama = EVRELER[evre]
    z = temel_ay * (1 + zincirleme_orani)
    if carpan == 0.0:
        return CezaSonucu(evre, temel_ay, z, 0.0, 0.0, None, aciklama)
    p = z * carpan if carpan is not None else z
    sonuc = p * (5 / 6) if takdiri else p
    return CezaSonucu(evre, temel_ay, round(z, 2), round(p, 2) if carpan is not None else None,
                      round(sonuc, 2), sonuc <= ERTELEME_HAGB_SINIR_AY, aciklama)


def ceza_tablosu(temel_ay: float = ALT_AY, zincirleme_oranlari: tuple[float, ...] = (0.0, 0.25),
                 takdiri: bool = True) -> pd.DataFrame:
    """Her evre ve zincirleme seçeneği için sonuç ceza ve erteleme/HAGB eşiği."""
    satirlar = []
    for z in zincirleme_oranlari:
        for e in EVRELER:
            r = ceza_hesapla(e, temel_ay, z, takdiri)
            satirlar.append({
                "evre": e, "zincirleme_artirim": z, "temel_ay": r.temel_ay,
                "zincirleme_sonrasi_ay": r.zincirleme_sonrasi_ay, "pismanlik_sonrasi_ay": r.pismanlik_sonrasi_ay,
                "sonuc_ay": r.sonuc_ay, "sonuc": ay_yazi(r.sonuc_ay),
                "erteleme_HAGB_esigi_altinda": r.erteleme_hagb_mumkun, "aciklama": r.aciklama})
    return pd.DataFrame(satirlar)


def ay_yazi(ay: float | None) -> str:
    if ay is None:
        return "-"
    if ay == 0:
        return "ceza yok"
    gun_toplam = round(ay * 30)
    y, kalan = divmod(gun_toplam, 360)
    a, g = divmod(kalan, 30)
    parca = [f"{y} yıl" if y else "", f"{a} ay" if a else "", f"{g} gün" if g else ""]
    return " ".join(p for p in parca if p)


def ozet_md(kendi_menfaat: float, sebep_olunan: list[float], tablo_odeme: pd.DataFrame,
            tablo_ceza: pd.DataFrame) -> str:
    def tl(x: float) -> str:
        return f"{x:,.0f} TL".replace(",", ".")
    s = ["# SPKn 107/3 etkin pişmanlık ve ceza senaryoları", "",
         "> Hesap yardımcısıdır. Menfaat tutarı SPK raporundaki tespitle değiştirilmeli; "
         "'sebep olunan menfaat' yorumuna dair yerleşik içtihat bulunamadı.", "",
         "## Ödeme tutarı", "", "| Senaryo | Kendi menfaat | Sebep olunan | Ödeme |", "|---|---|---|---|"]
    for _, r in tablo_odeme.iterrows():
        s.append(f"| {r['senaryo']} | {tl(r['kendi_menfaat'])} | {tl(r['sebep_olunan_menfaat'])} | "
                 f"{tl(r['odeme_TL'])}{' (asgari)' if r['asgari_tutar_uygulandi'] else ''} |")
    s += ["", "## Hapis cezası (alt sınırdan, TCK 62 indirimi dahil)", "",
          "| Evre | Zincirleme | Sonuç | Erteleme/HAGB eşiği (≤ 2 yıl) |", "|---|---|---|---|"]
    for _, r in tablo_ceza.iterrows():
        esik = {True: "altında", False: "üstünde", None: "-"}[r["erteleme_HAGB_esigi_altinda"]]
        s.append(f"| {r['aciklama']} | {int(r['zincirleme_artirim'] * 100)}% | {r['sonuc']} | {esik} |")
    s += ["", "Notlar:",
          "- HAGB için ayrıca zararın giderilmesi (CMK 231/6-c) ve diğer koşullar aranır; eşiğin altında olmak yeterli değildir.",
          "- Ödemenin 'pişmanlık göstererek' yapılması gerekir; savunma stratejisiyle birlikte değerlendirilmelidir.",
          "- APC (5.000–10.000 gün) bu tabloda yok; 107/1'e göre APC menfaatten az olamaz."]
    return "\n".join(s) + "\n"
