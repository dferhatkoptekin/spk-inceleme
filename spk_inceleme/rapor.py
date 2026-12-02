"""Analiz sonuçlarını Excel'e ve müvekkil için kısa bir Markdown özetine yazar."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


def tr_sayi(x, ondalik: int = 0) -> str:
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "-"
    metin = f"{x:,.{ondalik}f}"
    return metin.replace(",", "§").replace(".", ",").replace("§", ".")


def excel_yaz(yol: str | Path, sayfalar: dict[str, pd.DataFrame]) -> None:
    yol = Path(yol)
    yol.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(yol, engine="openpyxl") as w:
        for ad, df in sayfalar.items():
            if df is None or (hasattr(df, "empty") and df.empty):
                continue
            df.to_excel(w, sheet_name=ad[:31], index=not isinstance(df.index, pd.RangeIndex))


def muvekkil_ozeti_md(kisi: str, df: pd.DataFrame, ozet: pd.DataFrame, fy_yontemi: str,
                      kiyas_tablo: pd.DataFrame, karsi: pd.DataFrame, menfaat_sonuc: dict | None,
                      grup_tablo: pd.DataFrame | None = None) -> str:
    r = ozet.loc[kisi]
    ilk, son = df["fiyat"].iloc[0], df["fiyat"].iloc[-1]
    satirlar = [
        f"# İşlem analizi: {kisi}",
        "",
        "> Bu özet, verilen döküm üzerinden yeniden hesaplanmıştır. Rapordaki rakamlarla karşılaştırın; "
        "fark varsa kaynağını (tanım, dönem, veri) ayrıca not edin.",
        "",
        "## Dönem ve piyasa",
        f"- Dönem: {df['zaman'].iloc[0]:%d.%m.%Y} – {df['zaman'].iloc[-1]:%d.%m.%Y} "
        f"({df['gun'].nunique()} işlem günü, {tr_sayi(len(df))} işlem)",
        f"- Fiyat: {tr_sayi(ilk, 2)} → {tr_sayi(son, 2)} (%{tr_sayi(100 * (son / ilk - 1), 2)})",
        f"- Toplam hacim: {tr_sayi(df['miktar'].sum())} adet; işlem yapan kişi sayısı: {len(ozet)}",
        "",
        "## Müvekkilin payları",
        f"- Hacim sırası: {int(r['sira'])} / {len(ozet)}",
        f"- Alış payı: %{tr_sayi(r['alis_payi_%'], 2)} — satış payı: %{tr_sayi(r['satis_payi_%'], 2)}",
        f"- Alış: {tr_sayi(r['alis_adet'])} adet / {tr_sayi(r['alis_tutar'])} TL; "
        f"satış: {tr_sayi(r['satis_adet'])} adet / {tr_sayi(r['satis_tutar'])} TL; net: {tr_sayi(r['net_adet'])} adet",
        f"- İşlem yaptığı gün: {int(r['islem_yaptigi_gun'])}; aynı gün hem alıp hem sattığı gün: "
        f"{int(r['ayni_gun_alim_satim_gun'])}",
        "",
        "## Fiyat yükseltici işlemler",
        f"- Yöntem: {fy_yontemi}",
        f"- Piyasadaki toplam FY adedi içinde müvekkilin payı: %{tr_sayi(r['fy_payi_piyasa_%'], 2)} "
        f"({tr_sayi(r['fy_islem_sayisi'])} işlem, {tr_sayi(r['fy_adet'])} adet)",
        f"- Müvekkilin kendi alışları içinde FY oranı: %{tr_sayi(r['fy_orani_kendi_alislari_%'], 2)}",
        f"- Dönem içindeki yukarı yönlü fiyat adımlarının toplamında müvekkilin FY işlemlerinin payı: "
        f"%{tr_sayi(r['yukselis_katki_payi_%'], 2)}",
        "",
        "## Kendinden kendine ve grup içi işlemler",
        f"- Kendinden kendine (KKİ): {tr_sayi(r['kki_islem_sayisi'])} işlem, {tr_sayi(r['kki_adet'])} adet "
        f"(KKİ adedinin alışlarına oranı: %{tr_sayi(r['kki_orani_kendi_hacmi_%'], 2)})",
        f"- Grup içi alış oranı: %{tr_sayi(r['grup_ici_alis_orani_%'], 2)}; grup içi satış oranı: "
        f"%{tr_sayi(r['grup_ici_satis_orani_%'], 2)}",
    ]
    if pd.notna(r.get("grup")) and grup_tablo is not None and r["grup"] in grup_tablo.index:
        g = grup_tablo.loc[r["grup"]]
        satirlar += [
            "",
            f"## Grup ({r['grup']}) içinde müvekkilin ağırlığı",
            f"- Grubun alış payı %{tr_sayi(g['alis_payi_%'], 2)}; müvekkil hariç "
            f"%{tr_sayi(g['alis_payi_%'] - r['alis_payi_%'], 2)}",
            f"- Grubun FY payı %{tr_sayi(g['fy_payi_piyasa_%'], 2)}; müvekkil hariç "
            f"%{tr_sayi(g['fy_payi_piyasa_%'] - r['fy_payi_piyasa_%'], 2)}",
            f"- Grubun alışları içinde müvekkilin payı: %{tr_sayi(100 * r['alis_adet'] / g['alis_adet'], 2)}; "
            f"grubun FY adedi içinde müvekkilin payı: %{tr_sayi(100 * r['fy_adet'] / g['fy_adet'], 2) if g['fy_adet'] else '-'}"
            if g["alis_adet"] else "- Grubun alışı yok",
        ]
    if karsi is not None and not karsi.empty:
        grup_payi = karsi.loc[karsi["karsi_grup"].astype(str) == str(r.get("grup")), "pay_%"].sum() \
            if pd.notna(r.get("grup")) else 0.0
        satirlar += ["", "## Karşı taraflar",
                     f"- Müvekkilin işlem hacmi içinde karşı tarafın aynı gruptan olduğu kısım: %{tr_sayi(grup_payi, 2)}",
                     "- En büyük karşı taraflar: " + "; ".join(
                         f"{k} (%{tr_sayi(p, 1)})" for k, p in zip(karsi["karsi"].head(5), karsi["pay_%"].head(5)))]
    if kiyas_tablo is not None and not kiyas_tablo.empty:
        satirlar += ["", "## Diğer aktif yatırımcılarla kıyas (yüzdelik sıra)",
                     "| Gösterge | Müvekkil | Küme medyanı | Yüzdelik |", "|---|---|---|---|"]
        for _, k in kiyas_tablo.iterrows():
            satirlar.append(f"| {k['gosterge']} | {tr_sayi(k['muvekkil'], 2)} | {tr_sayi(k['kume_medyan'], 2)} | "
                            f"{tr_sayi(k['yuzdelik_sira'], 0)} |")
    if menfaat_sonuc:
        m = menfaat_sonuc
        satirlar += ["", "## Menfaat (iki yöntem)",
                     f"- Dönemsel portföy yöntemi: {tr_sayi(m['donemsel_yontem_menfaat'])} TL",
                     f"- FIFO: gerçekleşen {tr_sayi(m['fifo_gerceklesen'])} TL + gerçekleşmemiş "
                     f"{tr_sayi(m['fifo_gerceklesmemis'])} TL = {tr_sayi(m['fifo_toplam'])} TL",
                     f"- Dönem başı/sonu fiyatı: {tr_sayi(m['donem_basi_fiyat'], 2)} / {tr_sayi(m['donem_sonu_fiyat'], 2)}; "
                     f"dönem başı adet: {tr_sayi(m['donem_basi_adet'])}; dönem sonu adet: {tr_sayi(m['donem_sonu_adet'])}"]
        satirlar += [f"- Not: {n}" for n in m["notlar"]]
    return "\n".join(satirlar) + "\n"
