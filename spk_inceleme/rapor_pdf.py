"""SPK denetleme raporu, suç duyurusu, iddianame, bilirkişi raporu gibi PDF'lerden metin ve tablo çıkarır,
müvekkilin geçtiği yerleri ve müvekkile ilişkin sayısal tespitleri (yüzde, adet, TL) listeler.

Taranmış (resim) PDF'lerde metin yoksa OCR denenir (tesseract; Türkçe paket yoksa İngilizce).
OCR çıktısında rakamlar hatalı okunabilir: alıntılanacak her rakam PDF'in kendisinden kontrol edilmelidir.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pandas as pd

from .kolonlar import isim_sade

SAYI_DESENI = re.compile(
    r"(%\s?\d+(?:[.,]\d+)?|\d+(?:[.,]\d+)?\s?%|\d{1,3}(?:\.\d{3})+(?:,\d+)?\s?(?:TL|adet|lot)?|\d+(?:,\d+)?\s?(?:TL|adet|lot))"
)


def _ocr_sayfa(pdf: Path, sayfa_no: int) -> str:
    if not shutil.which("pdftoppm") or not shutil.which("tesseract"):
        return ""
    with tempfile.TemporaryDirectory() as td:
        onek = Path(td) / "s"
        subprocess.run(["pdftoppm", "-r", "300", "-f", str(sayfa_no), "-l", str(sayfa_no), "-png", str(pdf),
                        str(onek)], check=True, capture_output=True)
        resimler = sorted(Path(td).glob("s*.png"))
        if not resimler:
            return ""
        diller = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True).stdout
        dil = "tur" if "\ntur" in diller else "eng"
        sonuc = subprocess.run(["tesseract", str(resimler[0]), "-", "-l", dil], capture_output=True, text=True)
        return sonuc.stdout


def metin_cikar(pdf_yolu: str, ocr: bool = True) -> list[str]:
    """Sayfa sayfa metin döndürür (liste indeksi + 1 = sayfa numarası)."""
    import pdfplumber

    pdf = Path(pdf_yolu)
    sayfalar: list[str] = []
    with pdfplumber.open(pdf) as belge:
        for i, sayfa in enumerate(belge.pages, start=1):
            metin = sayfa.extract_text() or ""
            if ocr and len(metin.strip()) < 30:
                metin = _ocr_sayfa(pdf, i) or metin
            sayfalar.append(metin)
    return sayfalar


def tablolari_cikar(pdf_yolu: str, hedef_klasor: str) -> list[str]:
    """PDF'deki tabloları sayfa bazında CSV olarak kaydeder; kaydedilen dosya yollarını döndürür."""
    import pdfplumber

    hedef = Path(hedef_klasor)
    hedef.mkdir(parents=True, exist_ok=True)
    yollar = []
    with pdfplumber.open(pdf_yolu) as belge:
        for i, sayfa in enumerate(belge.pages, start=1):
            for j, tablo in enumerate(sayfa.extract_tables() or [], start=1):
                if not tablo or len(tablo) < 2:
                    continue
                df = pd.DataFrame(tablo[1:], columns=[str(c) for c in tablo[0]])
                yol = hedef / f"sayfa{i:03d}_tablo{j}.csv"
                df.to_csv(yol, index=False, encoding="utf-8-sig")
                yollar.append(str(yol))
    return yollar


def _cumleler(metin: str) -> list[str]:
    duz = re.sub(r"\s+", " ", metin)
    return [c.strip() for c in re.split(r"(?<=[.;:])\s+(?=[A-ZÇĞİÖŞÜ0-9(•\-])", duz) if c.strip()]


def isim_gecen_yerler(sayfalar: list[str], isimler: list[str], baglam: int = 1) -> pd.DataFrame:
    """Her ismin geçtiği sayfa ve cümleler. Büyük/küçük harf ve Türkçe karakter farkı yok sayılır.

    baglam: eşleşen cümlenin önünden ve arkasından kaç cümle daha alınacağı.
    """
    hedefler: dict[str, str] = {}
    for isim in isimler:
        if isim_sade(isim) not in hedefler.values():
            hedefler[isim] = isim_sade(isim)
    satirlar = []
    for no, metin in enumerate(sayfalar, start=1):
        cumleler = _cumleler(metin)
        sade_cumleler = [isim_sade(c) for c in cumleler]
        for isim, hedef in hedefler.items():
            for i, sc in enumerate(sade_cumleler):
                if hedef and hedef in sc:
                    parca = " ".join(cumleler[max(0, i - baglam): i + baglam + 1])
                    satirlar.append({"isim": isim, "sayfa": no, "cumle": cumleler[i], "baglam": parca,
                                     "sayisal_ifadeler": "; ".join(m.strip() for m in SAYI_DESENI.findall(cumleler[i]))})
    return pd.DataFrame(satirlar)


def anahtar_kelime_ara(sayfalar: list[str], kelimeler: list[str]) -> pd.DataFrame:
    """Raporda belirli kavramların (ör. 'IP', 'virman', 'vekalet', 'fiyat yükseltici') geçtiği cümleler."""
    satirlar = []
    for no, metin in enumerate(sayfalar, start=1):
        for c in _cumleler(metin):
            sc = isim_sade(c)
            for k in kelimeler:
                if re.search(r"(?<![a-z0-9])" + re.escape(isim_sade(k)), sc):
                    satirlar.append({"kelime": k, "sayfa": no, "cumle": c})
    return pd.DataFrame(satirlar)


VARSAYILAN_KAVRAMLAR = [
    "fiyat yükseltici", "kendinden kendine", "karşılıklı işlem", "emir iptal", "iptal edilen",
    "piyasa hakimiyeti", "birlikte hareket", "grup", "virman", "havale", "EFT", "IP adresi", "ortak IP",
    "vekalet", "vekaletname", "akraba", "kardeşi", "telefon", "adres", "müşteri temsilcisi",
    "menfaat", "kapanış seansı", "açılış seansı", "en iyi alış", "en iyi satış", "pasif emir", "aktif emir",
    "özel durum açıklaması", "KAP", "endeks", "inceleme dönemi",
]
