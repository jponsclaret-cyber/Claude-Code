"""Columnes lliures que maximitzen P(almenys una columna amb K encerts o més).

Cobertura màxima voraç sobre resultats simulats. L'ordre és incremental: les n
primeres columnes són la solució per a un pressupost de n columnes.
"""
import os
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import lae
from backtest import ic, prediccions
from optim import PREU, REPARTIMENT, encerts_public, simula

MIDES = (1, 26, 100, 300, 1000, 2000)


def cobreix(p, n, K=11, nsim=20_000, ncand=4000, llavor=0):
    rng = np.random.default_rng(llavor)
    un = lambda r: np.eye(3, dtype=np.float32)[r].reshape(len(r), -1)
    res = simula(p, nsim, rng)
    # Candidates: el favorit i resultats simulats amb les probabilitats més concentrades.
    conc = p ** 1.5 / (p ** 1.5).sum(1, keepdims=True)
    cand = np.unique(np.r_[p.argmax(1)[None], simula(conc, ncand, rng)], axis=0)
    B = (un(cand) @ un(res).T) > K - 0.5
    guany, viu, tria = B.sum(1), np.ones(nsim, bool), []
    for _ in range(min(n, len(cand))):
        i = int(guany.argmax())
        if guany[i] <= 0:
            # Tot cobert a la mostra: completem amb les columnes més probables.
            lp = np.log(p[np.arange(len(p)), cand]).sum(1)
            lp[tria] = -np.inf
            tria += list(np.argsort(-lp)[:n - len(tria)])
            break
        tria.append(i)
        nous = np.flatnonzero(B[i] & viu)
        viu[nous] = False
        guany = guany - B[:, nous].sum(1)
        guany[i] = -1
    return cand[tria[:n]]


def _feina(a):
    p, yy, K, k = a
    cols = cobreix(p, max(MIDES), K, llavor=k)
    return (cols == yy).sum(1)


def informe(df, llavor=0):
    rng = np.random.default_rng(llavor)
    d, y, s, P, _ = prediccions(df)
    grups = {}
    sim = [g.sort_values(["div", "data"], kind="stable").index[:14].to_numpy() for _, g in d.groupby(s)]
    grups["simulades"] = [(i, None, None) for i in sim if len(i) == 14]
    J, _ = lae.jornades(d)
    esc = [j["esc"]["recaptacio"] for j in J if j["esc"]]
    rec = float(np.median(esc)) if esc else 2e6
    grups["oficials"] = [(j["idx"], j["q"], j["esc"]) for j in J]
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) - 1)) as ex:
        for nom, G in grups.items():
            if len(G) < 10:
                continue
            for K in (11, 12):
                H = list(ex.map(_feina, [(P["mercat"][i], y[i], K, k) for k, (i, _, _) in enumerate(G)], chunksize=4))
                print(f"\n{len(G)} jornades {nom}, objectiu {K}+ (recaptació si no hi ha escrutini: {rec:,.0f} EUR)")
                print("| Columnes | Cost | Aconseguit (IC95%) | Premi mitjà | ROI brut |\n|---|---|---|---|---|")
                for n in MIDES:
                    m, a, b = ic([h[:n].max() >= K for h in H], rng)
                    g = []
                    for h, (i, q, e) in zip(H, G):
                        if q is None:
                            continue
                        r = e["recaptacio"] if e else rec
                        c = np.bincount(h[:n], minlength=15)
                        alt = encerts_public(q, y[i][None])[0] * r / PREU
                        g.append(sum(r * part * c[k] / (c[k] + (e["cats"][k][0] if e else alt[k]))
                                     for k, part in REPARTIMENT.items() if c[k]))
                    roi = (f"{np.mean(g):.2f} EUR | {np.mean(g) / (n * PREU) - 1:+.0%}" if g else "- | -")
                    print(f"| {n} | {n * PREU:.2f} EUR | {m:.0%} ({a:.0%}-{b:.0%}) | {roi} |")


if __name__ == "__main__":
    import dades
    informe(dades.carrega())
