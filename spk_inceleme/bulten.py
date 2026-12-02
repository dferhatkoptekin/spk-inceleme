"""SPK haftalık bülteni metninden 'Suç Duyuruları' bölümünü ayıklar.

Bülten PDF'leri spk.gov.tr'de yayımlanır (ör. .../2026-37.pdf). Bu modül internetten indirmez;
PDF'i ya da metnini siz verirsiniz. Ayrıştırma sezgiseldir: karar tarihi/sayısı, SPKn madde ve
fıkrası, pay kodları ve aday kişi adları çıkarılır. Kişi adları mutlaka bültenin kendisinden
kontrol edilmelidir.
"""
from __future__ import annotations

import re

import pandas as pd

from .kolonlar import isim_sade

_BOLUM_BASI = re.compile(r"\d+\.\s*Suç\s+Duyuruları", re.IGNORECASE)
_BOLUM_SONU = re.compile(r"\n\s*(?:\d+\.\s*(?!Suç)[A-ZÇĞİÖŞÜ][^\n]{3,90}\n|[B-Z]\.\s+[A-ZÇĞİÖŞÜ]{3,}[^\n]*\n)")
_KARAR = re.compile(r"(\d{2}[./]\d{2}[./]\d{4})\s*tarih(?:li)?\s*ve\s*(\d+\s*/\s*\d+)\s*sayılı", re.IGNORECASE)
_MADDE = re.compile(r"(\d{2,3})\s*(?:'?[ıiuü]?n?[ıiuü]?nc[ıiuü]|nci|inci|ncı|ıncı|üncü|uncu)?\s*maddesinin\s*"
                    r"(birinci|ikinci|üçüncü|dördüncü)\s*fıkras", re.IGNORECASE)
_PAY_KODU = re.compile(r"\(([A-ZÇĞİÖŞÜ]{4,6})\)|\b([A-ZÇĞİÖŞÜ]{4,6})\s+pay(?:ı|ında|larında|ları)?\b")
_ISIM = re.compile(r"\b([A-ZÇĞİÖŞÜ][a-zçğıöşü]+(?:[ \t]+[A-ZÇĞİÖŞÜ][a-zçğıöşü]+){1,3})\b")
_SIRKET_EKI = re.compile(r"[ \t]*(?:A\.?\s?Ş|AŞ|Ltd|Limited|Holding|Sanayi|Ticaret|Yatırım|Menkul)", re.IGNORECASE)
_ISIM_DISI_HAM = {"kurul", "karar", "organı", "sermaye", "piyasası", "piyasa", "dolandırıcılığı", "kanunu", "suç",
              "duyurusu", "tebliğ", "tebliği", "anonim", "şirketi", "sanayi", "ticaret", "holding", "yatırım",
              "bilgi", "suistimali", "cumhuriyet", "başsavcılığı", "türkiye", "borsa", "istanbul", "madde",
              "fıkra", "tedbirler", "incelemelerinde", "uygulanacak", "kurulumuz", "kurulumuzun", "internet"}
_ISIM_DISI = {isim_sade(k) for k in _ISIM_DISI_HAM}


def suc_duyurusu_bolumu(metin: str) -> str:
    bas = _BOLUM_BASI.search(metin)
    if not bas:
        return ""
    kalan = metin[bas.end():]
    son = _BOLUM_SONU.search(kalan)
    return kalan[: son.start()] if son else kalan


def suc_duyurularini_ayikla(metin: str, bulten_no: str = "") -> pd.DataFrame:
    bolum = suc_duyurusu_bolumu(metin)
    if not bolum.strip():
        return pd.DataFrame()
    parcalar = re.split(r"(?<=karar verilmiştir\.)|(?<=karar verilmiştir)\n", bolum)
    satirlar = []
    for p in parcalar:
        if not p.strip() or not re.search(r"suç\s+duyuru", p, re.IGNORECASE):
            continue
        karar = _KARAR.search(p)
        maddeler = sorted({f"SPKn {m.group(1)}/{m.group(2).lower()} fıkra" for m in _MADDE.finditer(p)})
        paylar = sorted({(m.group(1) or m.group(2)) for m in _PAY_KODU.finditer(p)} - {None})
        adaylar = []
        for m in _ISIM.finditer(p):
            if _SIRKET_EKI.match(p, m.end()):
                continue
            kelimeler = isim_sade(m.group(1)).split()
            if not any(k in _ISIM_DISI for k in kelimeler):
                adaylar.append(m.group(1))
        satirlar.append({
            "bulten": bulten_no,
            "karar_tarihi": karar.group(1) if karar else "",
            "karar_sayisi": re.sub(r"\s", "", karar.group(2)) if karar else "",
            "dayanak": "; ".join(maddeler),
            "pay_kodlari": ", ".join(paylar),
            "aday_kisi_adlari": ", ".join(dict.fromkeys(adaylar)),
            "metin": re.sub(r"\s+", " ", p).strip()[:2000],
        })
    return pd.DataFrame(satirlar)


def isim_bultende_var_mi(metin: str, isim: str) -> list[str]:
    """İsim bültende geçiyorsa geçtiği satırları döndürür (Türkçe karakter ve harf büyüklüğü farkı yok sayılır)."""
    hedef = isim_sade(isim)
    return [satir.strip() for satir in metin.splitlines() if hedef in isim_sade(satir)]
