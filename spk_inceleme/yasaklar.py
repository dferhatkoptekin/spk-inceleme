"""SPK işlem yasakları listesiyle çapraz kontrol.

Kaynak: SPK Web Servisleri (https://ws.spk.gov.tr/help/index.html), uç nokta
`/IdariYaptirimlar/api/IslemYasaklari`. Kimlik doğrulama istemez. Her kayıtta: unvan, maskeli
MKK sicil no, pay, pay kodu, Kurul karar tarihi ve sayısı.

Gizlilik: `indir` listenin TAMAMINI çeker; isteğe hiçbir kişi adı yazılmaz. Süzme yerelde yapılır.
(Soyada göre arama uç noktası da var, ama isim dışarı gönderildiği için kullanılmaz.)

Kullanım amacı:
- Müvekkilin başka paylarda yasak alıp almadığı,
- Listedeki kişilerin (grup / bültendeki kişiler) başka hangi paylarda birlikte yasaklandığı,
- Bültende yayımlanan kararın Kurul karar tarihi ve sayısı (dava süresi ve 107/3 evresi için).
Ad-soyad eşleşmesi kimlik eşleşmesi değildir; maskeli sicil uyumu ayrıca gösterilir.
"""
from __future__ import annotations

import json
import re
import urllib.request
from pathlib import Path

import pandas as pd

from .kolonlar import isim_sade

URL = "https://ws.spk.gov.tr/IdariYaptirimlar/api/IslemYasaklari"


def indir(hedef: str, url: str = URL, zaman_asimi: int = 60) -> Path:
    istek = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "spk-inceleme"})
    with urllib.request.urlopen(istek, timeout=zaman_asimi) as yanit:
        veri = json.loads(yanit.read().decode("utf-8"))
    yol = Path(hedef)
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(veri, ensure_ascii=False, indent=1), encoding="utf-8")
    return yol


def yukle(yol: str) -> pd.DataFrame:
    """JSON (servis çıktısı) ya da CSV/Excel (aynı alan adlarıyla) okur ve sadeleştirir."""
    if str(yol).lower().endswith(".json"):
        t = pd.DataFrame(json.loads(Path(yol).read_text(encoding="utf-8")))
    else:
        t = pd.read_csv(yol) if str(yol).lower().endswith(".csv") else pd.read_excel(yol)
    gerekli = {"unvan", "payKodu", "kurulKararTarihi", "kurulKararNo"}
    if not gerekli <= set(t.columns):
        raise KeyError(f"Yasak listesinde eksik alan: {sorted(gerekli - set(t.columns))}")
    t = t.copy()
    t["ad"] = t["unvan"].astype(str).str.replace(r"\s*\(\d+\)\s*$", "", regex=True).str.strip()
    t["ad_sade"] = t["ad"].map(isim_sade)
    t["karar_tarihi"] = pd.to_datetime(t["kurulKararTarihi"], errors="coerce").dt.date
    t["karar"] = t["payKodu"].astype(str) + " " + t["kurulKararNo"].astype(str)
    return t


def sicil_uyumlu(maskeli: str, sicil: str) -> bool:
    """'20***999********' gibi maskeli sicil, açık sicille uyumlu mu? (yıldız = herhangi rakam)"""
    if not isinstance(maskeli, str) or not sicil:
        return False
    desen = "^" + re.escape(maskeli).replace(r"\*", r"\d") + "$"
    return re.match(desen, str(sicil).strip()) is not None


def kisileri_ara(t: pd.DataFrame, kisiler: pd.DataFrame) -> pd.DataFrame:
    """kisiler: 'kisi' (ad soyad) ve isteğe bağlı 'mkk' kolonlu tablo. Her eşleşen kayıt bir satır."""
    k = kisiler.copy()
    k["ad_sade"] = k["kisi"].map(isim_sade)
    m = k.merge(t, on="ad_sade", how="inner")
    if "mkk" in k.columns and "mkkSicilNo" in m.columns:
        m["sicil_uyumlu"] = [sicil_uyumlu(a, b) for a, b in zip(m["mkkSicilNo"], m["mkk"].astype(str))]
    else:
        m["sicil_uyumlu"] = pd.NA
    kol = ["kisi", "ad", "payKodu", "pay", "karar_tarihi", "kurulKararNo", "sicil_uyumlu"]
    return m[[c for c in kol if c in m.columns]].sort_values(["kisi", "karar_tarihi"]).reset_index(drop=True)


def birlikte_yasaklananlar(eslesme: pd.DataFrame) -> pd.DataFrame:
    """Her karar (pay + karar no) için listeden kimlerin aynı kararda yer aldığı."""
    if eslesme.empty:
        return pd.DataFrame(columns=["payKodu", "kurulKararNo", "karar_tarihi", "kisi_sayisi", "kisiler"])
    g = eslesme.groupby(["payKodu", "kurulKararNo", "karar_tarihi"])["kisi"].agg(
        kisi_sayisi="nunique", kisiler=lambda s: ", ".join(sorted(set(s))))
    return g.sort_values("kisi_sayisi", ascending=False).reset_index()


def pay_karari(t: pd.DataFrame, pay_kodu: str) -> pd.DataFrame:
    """Bir payla ilgili yasak kararları (karar tarihi/sayısı ve kişi sayısı)."""
    x = t[t["payKodu"].astype(str).str.upper() == pay_kodu.upper()]
    return x.groupby(["karar_tarihi", "kurulKararNo"]).size().rename("kisi_sayisi").reset_index()


def ozet_md(muvekkil: str | None, eslesme: pd.DataFrame, birlikte: pd.DataFrame, t: pd.DataFrame,
            pay_kodu: str | None) -> str:
    s = ["# SPK işlem yasakları çapraz kontrolü", "",
         f"Liste: {len(t)} kayıt, karar tarihleri {min(t['karar_tarihi'])} – {max(t['karar_tarihi'])}.", ""]
    if pay_kodu:
        pk = pay_karari(t, pay_kodu)
        s.append(f"- {pay_kodu}: " + ("listede henüz kayıt yok (bülten sonrası güncellenmemiş olabilir)." if pk.empty else
                 "; ".join(f"{r.karar_tarihi} tarih {r.kurulKararNo} sayılı karar ({r.kisi_sayisi} kişi)"
                           for r in pk.itertuples())))
    if muvekkil:
        m = eslesme[eslesme["kisi"] == muvekkil]
        s.append(f"- Müvekkil: " + ("listede yok." if m.empty else
                 f"{len(m)} kayıt: " + ", ".join(f"{r.payKodu} ({r.karar_tarihi})" for r in m.itertuples())))
    s.append(f"- Listeden yasaklı bulunan kişi: {eslesme['kisi'].nunique() if not eslesme.empty else 0}")
    if not birlikte.empty:
        s += ["", "| Pay | Karar | Tarih | Kişi | Kişiler |", "|---|---|---|---|---|"]
        for r in birlikte.head(20).itertuples():
            s.append(f"| {r.payKodu} | {r.kurulKararNo} | {r.karar_tarihi} | {r.kisi_sayisi} | {r.kisiler} |")
    s += ["", "Not: Eşleşme ad-soyad üzerinden; 'sicil_uyumlu' maskeli MKK sicil kontrolüdür. Kimlik teyidi belgeyle yapılmalı."]
    return "\n".join(s) + "\n"
