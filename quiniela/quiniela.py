"""Ús:
  python quiniela.py dades
  python quiniela.py backtest
  python quiniela.py lae --fins 32      (% del públic i escrutinis; 32 = última jornada escrutada)
  python quiniela.py valor
  python quiniela.py adaptatiu
  python quiniela.py petit              (compara maneres de gastar 10-20 EUR)
  python quiniela.py jornada jornada.csv --pressupost 20
"""
import argparse

import numpy as np
import pandas as pd

import adaptatiu
import backtest
import dades
import lae
import petit
import valor
from cobertura import cobreix
from model import DixonColes, sense_marge
from optim import PREU

S = "1X2"
MINIM, MAXIM = 10, 20  # EUR per jornada
LLINDAR_FACIL = 0.46  # mediana de P(10+) amb 26 columnes en 111 jornades oficials


def valida(j, equips):
    if len(j) not in (14, 15):
        raise SystemExit(f"Calen 14 o 15 partits; n'hi ha {len(j)}")
    q = j.loc[:13, ["q1", "qX", "q2"]]
    if q.isna().any().any() or (q <= 1).any().any():
        raise SystemExit("Els 14 primers partits necessiten quotes vàlides (q1, qX, q2)")
    nous = sorted((set(j.casa) | set(j.fora)) - equips)
    if nous:
        print("AVÍS, equips sense històric (nom diferent?):", ", ".join(nous))


def jornada(fitxer, pressupost, encerts):
    df = dades.carrega()
    j = pd.read_csv(fitxer)
    valida(j, set(df.casa) | set(df.fora))
    j14 = j.iloc[:14]
    # Només mercat: el model propi no hi ha afegit cap avantatge demostrable.
    p = sense_marge(j14[["q1", "qX", "q2"]])
    print("| # | Partit | P(1) | P(X) | P(2) | Favorit |\n|---|---|---|---|---|---|")
    for i, m in enumerate(j14.itertuples()):
        print(f"| {i + 1} | {m.casa} - {m.fora} | {p[i, 0]:.0%} | {p[i, 1]:.0%} | {p[i, 2]:.0%} | {S[p[i].argmax()]} |")
    if len(j) == 15:
        avui = pd.Timestamp.today().normalize()
        dc = DixonColes().fit(df[df.data >= avui - pd.Timedelta(days=1100)], avui)
        m = dc.ple15(j.iloc[14:])[0]
        a, b = np.unravel_index(m.argmax(), m.shape)
        print(f"\nPle al 15: {j.casa[14]} {'012M'[a]} - {'012M'[b]} {j.fora[14]} ({m.max():.1%})")

    cols = cobreix(p, int(pressupost / PREU), encerts)
    print(f"\n{len(cols)} columnes, {len(cols) * PREU:.2f} EUR. Probabilitat prevista: "
          + ", ".join(f"{k}+: {petit.probabilitat(cols, p, k):.0%}" for k in (10, 11, 12)))
    if encerts == 10 and len(cols) == 26:
        facil = petit.probabilitat(cols, p, 10) >= LLINDAR_FACIL
        print("Jornada " + ("FÀCIL (meitat superior de l'històric)." if facil else "DIFÍCIL: millor no jugar-la."))
    f = dades.DIR / "columnes.txt"
    f.write_text("\n".join("".join(S[k] for k in c) for c in cols) + "\n")
    print(f"Columnes desades a {f}")
    print("AVÍS: al backtest aquest sistema perd diners si es descompten els pocs premis grossos. És oci.")


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("ordre", choices=["dades", "backtest", "lae", "valor", "adaptatiu", "petit", "jornada"])
    a.add_argument("fitxer", nargs="?")
    a.add_argument("--pressupost", type=float, default=20)
    a.add_argument("--encerts", type=int, choices=[10, 11, 12], default=10)
    a.add_argument("--fins", type=int)
    x = a.parse_args()
    if x.ordre == "dades":
        dades.descarrega()
        print(len(dades.carrega()), "partits")
    elif x.ordre == "backtest":
        backtest.informe(dades.carrega())
    elif x.ordre == "lae":
        if not x.fins:
            a.error("falta --fins")
        lae.descarrega([2000 + int(t[2:]) for t in dades.temporades()], x.fins)
    elif x.ordre == "valor":
        valor.informe(dades.carrega(), x.pressupost)
    elif x.ordre == "adaptatiu":
        adaptatiu.informe(dades.carrega())
    elif x.ordre == "petit":
        petit.informe(dades.carrega())
    elif x.fitxer:
        if not MINIM <= x.pressupost <= MAXIM:
            a.error(f"el pressupost ha de ser entre {MINIM} i {MAXIM} EUR")
        jornada(x.fitxer, x.pressupost, x.encerts)
    else:
        a.error("falta el fitxer de la jornada")
