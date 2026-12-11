"""Renser Danhostels historiske forespørgselsdata til Tableau (FR-024, Constitution V, analysis/historical-data.md).

Kilde:  danhostelbookingdata/Danhostel resultater total 2023.xlsx (dækker 2015–2026)
Output: analysis/tableau/historisk/historisk-forespoergsler.csv  (år × arktype × antal steder)
        analysis/tableau/historisk/historisk-steder.csv          (år × arktype × vandrerhjem)

Rensning (historical-data.md »Rensning før brug i Tableau«):
- Kun de seks forespørgselsark (Lejrskole, Gruppe/Grupper, Kursus, Træningsophold, Udenlandske, Lej et vandrerhjem).
- Navnekolonnen (skole-/gruppenavn) læses kun for at afgøre, om rækken er en forespørgsel. Den skrives ALDRIG ud.
- Sumrækker (tal i navnekolonnen) og totalrækker (en værdi over 20 i en stedkolonne) udelades, ligesom tomme rækker.
- Én række = én forespørgsel. Kun værdien 1 betyder »sendt til stedet«. 0, 2, 3, »E« og andre værdier har ingen
  dokumenteret betydning og tælles som »ukendte markeringer« uden at blive tolket.
- Output er kun aggregerede tællinger. Der findes ingen række pr. skole eller gruppe.

Datasættet har ingen datoer (kun årstal i arknavnet) og intet bookingudfald, så konvertering kan IKKE beregnes
(contracts/analytics.md). Kør: python analysis/scripts/rens_historisk.py   (kræver openpyxl)
"""

from __future__ import annotations

import csv
import re
import sys
from collections import Counter
from pathlib import Path

import openpyxl

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "danhostelbookingdata" / "Danhostel resultater total 2023.xlsx"
OUT = ROOT / "analysis" / "tableau" / "historisk"
KILDE = "historisk_danhostel"

# Arknavnenes stavemåder samles; typerne holdes som i Excel (mapping til formularens fire typer er ikke besluttet, T068).
ARKTYPER = {
    "Lejrskole": "Lejrskole", "Grupper": "Gruppe", "Gruppe": "Gruppe", "Kursus": "Kursus",
    "Træningsophold": "Træningsophold", "Udenlanske": "Udenlandske", "Udenlandske": "Udenlandske",
    "Lej et vandrerhjem": "Lej et vandrerhjem",
}
# Kun rene stavevarianter af samme sted rettes; andre navneskift (fx sammenlagte steder) bevares som i kilden.
STEDNAVNE = {"Århus": "Aarhus", "Fåborg": "Faaborg"}
TOTAL_GRAENSE = 20  # ingen forespørgsel sendes 20 gange til samme sted; større tal er sum-/totalrækker
HEADER_ROW = 1      # stednavnene står i anden række i alle forespørgselsark


ORDEN = {"0": 0, "1": 1, "2": 2, "3": 3, "4–9": 4, "10+": 5}  # sorteringsnøgle til Tableau


def antal_steder_gruppe(n: int) -> str:
    return "0" if n == 0 else str(n) if n <= 3 else "4–9" if n <= 9 else "10+"


def rens(source: Path = SOURCE) -> tuple[list[dict], list[dict], dict]:
    wb = openpyxl.load_workbook(source, read_only=True, data_only=True)
    pr_antal: Counter = Counter()      # (år, arktype, antal_steder) -> forespørgsler
    markeringer: Counter = Counter()   # (år, arktype, antal_steder) -> markeringer med 1
    ukendte: Counter = Counter()       # (år, arktype, antal_steder) -> ukendte markeringer
    pr_sted: Counter = Counter()       # (år, arktype, sted) -> forespørgsler sendt til stedet
    ukendt_sted: Counter = Counter()   # (år, arktype, sted) -> ukendte markeringer
    udeladt = Counter()

    for ws in wb.worksheets:
        m = re.fullmatch(r"(.+?) (\d{4})", ws.title.strip())
        if not m or m.group(1) not in ARKTYPER:
            continue
        aar, arktype = int(m.group(2)), ARKTYPER[m.group(1)]
        rows = list(ws.iter_rows(values_only=True))
        steder = [STEDNAVNE.get(str(c).strip(), str(c).strip()) if c is not None else None for c in rows[HEADER_ROW][1:]]
        for r in rows[HEADER_ROW + 1:]:
            navn, celler = r[0], r[1:]
            vaerdier = [(steder[i], v) for i, v in enumerate(celler)
                        if i < len(steder) and steder[i] and v is not None and str(v).strip() != ""]
            if navn is None or (isinstance(navn, str) and not navn.strip()):
                udeladt["tom navnecelle"] += 1 if vaerdier else 0
                continue
            if isinstance(navn, (int, float)):
                udeladt["sumrække"] += 1
                continue
            if any(isinstance(v, (int, float)) and v > TOTAL_GRAENSE for _, v in vaerdier):
                udeladt["totalrække"] += 1
                continue
            sendt = [s for s, v in vaerdier if v == 1]
            andre = [s for s, v in vaerdier if v != 1]
            key = (aar, arktype, antal_steder_gruppe(len(sendt)))
            pr_antal[key] += 1
            markeringer[key] += len(sendt)
            ukendte[key] += len(andre)
            for s in sendt:
                pr_sted[(aar, arktype, s)] += 1
            for s in andre:
                ukendt_sted[(aar, arktype, s)] += 1

    forespoergsler = [
        {"aar": a, "arktype": t, "antal_steder": n, "antal_steder_orden": ORDEN[n], "forespoergsler": pr_antal[(a, t, n)],
         "markeringer": markeringer[(a, t, n)], "ukendte_markeringer": ukendte[(a, t, n)], "kilde": KILDE}
        for (a, t, n) in sorted(pr_antal)
    ]
    # Rang pr. år på tværs af typer, så Tableau kan vise de største steder uden tabelberegning.
    total_pr_sted = Counter()
    for (a, _t, s), n in pr_sted.items():
        total_pr_sted[(a, s)] += n
    rang = {}
    for a in {a for a, _ in total_pr_sted}:
        ordnet = sorted((s for aa, s in total_pr_sted if aa == a), key=lambda s: (-total_pr_sted[(a, s)], s))
        rang.update({(a, s): i for i, s in enumerate(ordnet, start=1)})
    samlet = Counter()
    for (_a, s), n in total_pr_sted.items():
        samlet[s] += n
    rang_samlet = {s: i for i, s in enumerate(sorted(samlet, key=lambda s: (-samlet[s], s)), start=1)}
    steder = [
        {"aar": a, "arktype": t, "sted": s, "forespoergsler": pr_sted[(a, t, s)],
         "ukendte_markeringer": ukendt_sted[(a, t, s)], "rang_i_aaret": rang.get((a, s), ""),
         "rang_samlet": rang_samlet.get(s, ""), "kilde": KILDE}
        for (a, t, s) in sorted(set(pr_sted) | set(ukendt_sted))
    ]
    return forespoergsler, steder, dict(udeladt)


def skriv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    forespoergsler, steder, udeladt = rens()
    # Sikkerhedsnet: ingen tekstfelter ud over de kendte kategorier må forekomme i output.
    tilladte = {"arktype", "antal_steder", "sted", "kilde"}
    for row in forespoergsler + steder:
        assert all(k in tilladte or not isinstance(v, str) or v == "" for k, v in row.items()), row
    skriv(OUT / "historisk-forespoergsler.csv", forespoergsler)
    skriv(OUT / "historisk-steder.csv", steder)
    total = sum(r["forespoergsler"] for r in forespoergsler)
    print(f"{total} forespørgsler, {len(forespoergsler)} + {len(steder)} aggregerede rækker; udeladt: {udeladt}",
          file=sys.stderr)


if __name__ == "__main__":
    main()
