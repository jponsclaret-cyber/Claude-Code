"""Descàrrega i normalització de resultats i quotes (football-data.co.uk)."""
import datetime as dt
import urllib.request
from pathlib import Path

import pandas as pd

DIR = Path(__file__).parent / "dades"
URL = "https://football-data.co.uk/mmz4281/{t}/{d}.csv"
MAX = 5_000_000  # bytes; un CSV normal en fa uns 200.000
# Quotes PRE-tancament, per ordre de preferència. Les de tancament (sufix C)
# no serveixen: quan es valida la quiniela encara no existeixen.
QUOTES = [("AvgH", "AvgD", "AvgA"), ("B365H", "B365D", "B365A"), ("PSH", "PSD", "PSA")]


def temporades(n=6, avui=None):
    """Codis de les n últimes temporades, l'actual inclosa: ['2122', ..., '2627']."""
    avui = avui or dt.date.today()
    any0 = avui.year if avui.month >= 7 else avui.year - 1
    return [f"{a % 100:02d}{(a + 1) % 100:02d}" for a in range(any0 - n + 1, any0 + 1)]


def descarrega(n=6):
    DIR.mkdir(exist_ok=True)
    codis = temporades(n)
    for t in codis:
        for d in ("SP1", "SP2"):
            f = DIR / f"{t}_{d}.csv"
            if f.exists() and t != codis[-1]:
                continue  # les temporades acabades no canvien
            with urllib.request.urlopen(URL.format(t=t, d=d), timeout=60) as r:
                cos = r.read(MAX + 1)
            if len(cos) > MAX or b"HomeTeam" not in cos[:400]:
                raise RuntimeError(f"Resposta inesperada per a {t} {d}")
            f.write_bytes(cos)


def normalitza(df):
    df = df.dropna(subset=["HomeTeam", "AwayTeam", "FTHG", "FTAG"])
    out = pd.DataFrame({
        "data": pd.to_datetime(df["Date"], dayfirst=True, format="mixed"),
        "div": df["Div"], "casa": df["HomeTeam"].str.strip(), "fora": df["AwayTeam"].str.strip(),
        "gc": df["FTHG"].astype(int), "gf": df["FTAG"].astype(int)})
    q = pd.DataFrame(float("nan"), index=df.index, columns=["q1", "qX", "q2"])
    for trio in QUOTES:
        if set(trio) <= set(df.columns):
            alt = df[list(trio)].apply(pd.to_numeric, errors="coerce").set_axis(q.columns, axis=1)
            alt = alt.where((alt > 1).all(axis=1))
            q = q.where(q.notna().all(axis=1), alt)  # sempre el trio sencer
    return out.join(q)


def carrega():
    fitxers = sorted(DIR.glob("*_SP[12].csv"))
    if not fitxers:
        raise SystemExit("No hi ha dades. Executa: python quiniela.py dades")
    parts = [normalitza(pd.read_csv(f, encoding="utf-8-sig", encoding_errors="replace")) for f in fitxers]
    return pd.concat(parts).sort_values(["data", "div", "casa"], kind="stable").reset_index(drop=True)
