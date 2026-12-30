"""Ús:
  python quiniela.py dades
  python quiniela.py backtest
  python quiniela.py lae --fins 32      (% del públic i escrutinis; 32 = última jornada escrutada)
  python quiniela.py valor
  python quiniela.py adaptatiu
  python quiniela.py jornada jornada.csv --pressupost 20 --encerts 11 --objectiu 0.75
"""
import argparse

import numpy as np
import pandas as pd

import adaptatiu
import backtest
import dades
import lae
import valor
from model import DixonColes, sense_marge
from optim import PREU, simula

S = "1X2"


def valida(j, equips):
    if len(j) not in (14, 15):
        raise SystemExit(f"Calen 14 o 15 partits; n'hi ha {len(j)}")
    q = j.loc[:13, ["q1", "qX", "q2"]]
    if q.isna().any().any() or (q <= 1).any().any():
        raise SystemExit("Els 14 primers partits necessiten quotes vàlides (q1, qX, q2)")
    nous = sorted((set(j.casa) | set(j.fora)) - equips)
    if nous:
        print("AVÍS, equips sense històric (nom diferent?):", ", ".join(nous))


def jornada(fitxer, pressupost, encerts, objectiu):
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

    cols, prob = adaptatiu.columnes_necessaries(p, objectiu, encerts)
    print(f"\nPer fer {encerts}+ amb probabilitat {prob:.0%} calen {len(cols)} columnes ({len(cols) * PREU:.2f} EUR).")
    maxim = int(pressupost / PREU)
    if maxim < 2:
        raise SystemExit("El pressupost mínim és de 2 columnes (1,50 EUR)")
    if len(cols) > maxim:
        cols = cols[:maxim]
        res = simula(p, 20_000, np.random.default_rng(99))
        prob = np.mean([(cols == r).sum(1).max() >= encerts for r in res])
        print(f"Amb el teu pressupost: {len(cols)} columnes ({len(cols) * PREU:.2f} EUR), probabilitat {prob:.0%}.")
    f = dades.DIR / "columnes.txt"
    f.write_text("\n".join("".join(S[k] for k in c) for c in cols) + "\n")
    print(f"Columnes desades a {f}")
    print("AVÍS: al backtest aquest sistema perd uns 2/3 del que s'aposta, encara que compleixi l'objectiu d'encerts.")


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("ordre", choices=["dades", "backtest", "lae", "valor", "adaptatiu", "jornada"])
    a.add_argument("fitxer", nargs="?")
    a.add_argument("--pressupost", type=float, default=20)
    a.add_argument("--encerts", type=int, choices=[11, 12], default=11)
    a.add_argument("--objectiu", type=float, default=0.75)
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
    elif x.fitxer:
        jornada(x.fitxer, x.pressupost, x.encerts, x.objectiu)
    else:
        a.error("falta el fitxer de la jornada")
