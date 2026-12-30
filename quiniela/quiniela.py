"""Ús:
  python quiniela.py dades
  python quiniela.py backtest
  python quiniela.py lae --fins 32      (% del públic i escrutinis; 32 = última jornada escrutada)
  python quiniela.py valor
  python quiniela.py jornada jornada.csv --pressupost 20 --recaptacio 2000000
"""
import argparse

import numpy as np
import pandas as pd

import backtest
import dades
import lae
import valor
from model import DixonColes, Ensemble, sense_marge
from optim import multiple, optimitza, resum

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


def jornada(fitxer, pressupost, recaptacio):
    df = dades.carrega()
    j = pd.read_csv(fitxer)
    valida(j, set(df.casa) | set(df.fora))
    d, y, _, P, pesos = backtest.prediccions(df)
    avui = pd.Timestamp.today().normalize()
    dc = DixonColes().fit(df[df.data >= avui - pd.Timedelta(days=1100)], avui)
    ens = Ensemble().fit(P["mercat"], P["dixon_coles"], y)
    j14 = j.iloc[:14]
    p = ens.predict(sense_marge(j14[["q1", "qX", "q2"]]), dc.p1x2(j14))

    cols = ["pub1", "pubX", "pub2"]
    te_public = set(cols) <= set(j.columns) and j14[cols].notna().all().all()
    if te_public and recaptacio:
        q = np.clip(j14[cols].to_numpy(float), 0.5, None)
        q /= q.sum(1, keepdims=True)
        tria, r = optimitza(p, q, pressupost, recaptacio)
    else:
        q, tria = None, multiple(p, int(pressupost / 0.75))
        r = resum(tria, p)
        print("Sense % del públic o recaptació: es maximitza l'encert, no l'EV.\n")

    print("| # | Partit | P(1) | P(X) | P(2) | Ràtio | Signe |\n|---|---|---|---|---|---|---|")
    for i, (m, t) in enumerate(zip(j14.itertuples(), tria)):
        ratio = "-" if q is None else "/".join(f"{p[i, k] / q[i, k]:.2f}" for k in t)
        print(f"| {i + 1} | {m.casa} - {m.fora} | {p[i, 0]:.0%} | {p[i, 1]:.0%} | {p[i, 2]:.0%} "
              f"| {ratio} | {''.join(S[k] for k in t)} |")
    if len(j) == 15:
        m = dc.ple15(j.iloc[14:])[0]
        a, b = np.unravel_index(m.argmax(), m.shape)
        print(f"\nPle al 15: {j.casa[14]} {'012M'[a]} - {'012M'[b]} {j.fora[14]} ({m.max():.1%})")
    print(f"\n{r['columnes']} columnes, {r['cost']:.2f} EUR")
    print("Probabilitat: " + ", ".join(f"{k}+: {v:.3%}" for k, v in r["p_minim"].items()))
    if "ev" in r:
        print(f"EV net: {r['ev']:+.2f} EUR (error de simulació ±{1.96 * r['err']:.2f}); "
              "no inclou Ple al 15, pots ni impostos")


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("ordre", choices=["dades", "backtest", "lae", "valor", "jornada"])
    a.add_argument("fitxer", nargs="?")
    a.add_argument("--pressupost", type=float, default=20)
    a.add_argument("--recaptacio", type=float)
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
    elif x.fitxer:
        jornada(x.fitxer, x.pressupost, x.recaptacio)
    else:
        a.error("falta el fitxer de la jornada")
