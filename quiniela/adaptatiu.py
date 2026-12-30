"""Mida de l'aposta variable: les columnes justes per arribar a l'objectiu de probabilitat."""
import os
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import lae
from backtest import ic, prediccions
from cobertura import cobreix
from optim import PREU, REPARTIMENT, encerts_public, simula

MAX_COL = 6000


def columnes_necessaries(p, objectiu=0.75, K=11, llavor=0, max_col=MAX_COL):
    """Retorna (columnes, probabilitat estimada). La mida es decideix amb simulacions noves."""
    cols = cobreix(p, max_col, K, ncand=max(4000, 2 * max_col if K > 11 else 0), llavor=llavor)
    res = simula(p, 8000, np.random.default_rng(llavor + 10_000))
    un = lambda r: np.eye(3, dtype=np.float32)[r].reshape(len(r), -1)
    ok = (un(res) @ un(cols).T) > K - 0.5
    primera = np.sort(np.where(ok.any(1), ok.argmax(1), len(cols)))
    n = int(primera[int(np.ceil(objectiu * len(res))) - 1]) + 1
    n = min(n, len(cols))
    return cols[:n], float((primera < n).mean())


def _feina(a):
    p, yy, K, k = a
    cols, prob = columnes_necessaries(p, K=K, llavor=k)
    return (cols == yy).sum(1), prob


def informe(df, llavor=0):
    rng = np.random.default_rng(llavor)
    d, y, _, P, _ = prediccions(df)
    J, _ = lae.jornades(d)
    rec = float(np.median([j["esc"]["recaptacio"] for j in J if j["esc"]]))
    with ProcessPoolExecutor(2) as ex:
        for K in (11, 12):
            H = list(ex.map(_feina, [(P["mercat"][j["idx"]], y[j["idx"]], K, k) for k, j in enumerate(J)]))
            n = np.array([len(h) for h, _ in H])
            ok = np.array([h.max() >= K for h, _ in H])
            g = []
            for j, (h, _) in zip(J, H):
                e, r = j["esc"], j["esc"]["recaptacio"] if j["esc"] else rec
                c, alt = np.bincount(h, minlength=15), encerts_public(j["q"], y[j["idx"]][None])[0] * r / PREU
                g.append(sum(r * part * c[k] / (c[k] + (e["cats"][k][0] if e else alt[k]))
                             for k, part in REPARTIMENT.items() if c[k]))
            g = np.array(g)
            print(f"\nObjectiu {K}+ el 75% de les vegades; {len(J)} jornades oficials; "
                  f"prob. estimada mitjana {np.mean([p for _, p in H]):.0%}")
            print("| Juguem si costa com a molt | Jornades | Aconseguit (IC95%) | Cost mitjà | Premi mitjà | ROI brut |"
                  "\n|---|---|---|---|---|---|")
            for q in (.25, .5, 1):
                lim = np.quantile(n, q)
                m = n <= lim
                a = ic(ok[m], rng)
                print(f"| {lim * PREU:.0f} EUR | {m.sum()} | {a[0]:.0%} ({a[1]:.0%}-{a[2]:.0%}) | {n[m].mean() * PREU:.0f} EUR "
                      f"| {g[m].mean():.0f} EUR | {g[m].sum() / (n[m].sum() * PREU) - 1:+.0%} |")


if __name__ == "__main__":
    import dades
    informe(dades.carrega())
