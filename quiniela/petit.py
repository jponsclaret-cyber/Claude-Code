"""Què en surt de 10-20 EUR: compara objectius (10+, 11+, 12+) i mides, amb tots els resultats a la vista."""
import os
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import lae
from backtest import ic, prediccions
from cobertura import cobreix
from optim import PREU, REPARTIMENT, encerts_public, simula

MIDES = (14, 20, 26)  # 10,50, 15,00 i 19,50 EUR
OBJECTIUS = (10, 11, 12)


def probabilitat(cols, p, K, nsim=20_000, llavor=99):
    """P(alguna columna fa K o més), amb simulacions que no s'han fet servir per triar-les."""
    un = lambda r: np.eye(3, dtype=np.float32)[r].reshape(len(r), -1)
    res = simula(p, nsim, np.random.default_rng(llavor))
    return float(((un(res) @ un(cols).T).max(1) > K - 0.5).mean())


def _feina(a):
    p, yy, k = a
    out = {}
    for K in OBJECTIUS:
        c = cobreix(p, max(MIDES), K, llavor=k)
        out[K] = (c == yy).sum(1), probabilitat(c, p, K, llavor=k + 10_000)
    return out


def informe(df, llavor=0):
    rng = np.random.default_rng(llavor)
    d, y, s, P, _ = prediccions(df)
    J, _ = lae.jornades(d)
    rec = float(np.median([j["esc"]["recaptacio"] for j in J if j["esc"]]))
    sim = [g.sort_values(["div", "data"], kind="stable").index[:14].to_numpy() for _, g in d.groupby(s)]
    grups = {"oficials": [(j["idx"], j["q"], j["esc"]) for j in J],
             "simulades": [(i, None, None) for i in sim if len(i) == 14]}
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) - 1)) as ex:
        for nom, G in grups.items():
            H = list(ex.map(_feina, [(P["mercat"][i], y[i], k) for k, (i, _, _) in enumerate(G)], chunksize=4))
            print(f"\n{len(G)} jornades {nom}")
            print("| Maximitza | Cost | Millor columna | 10+ | 11+ (IC95%) | 12+ | ROI brut (IC95%) |\n"
                  "|---|---|---|---|---|---|---|")

            def fila(etiqueta, K, n, quines):
                b = np.array([H[t][K][0][:n].max() for t in quines])
                m, lo, hi = ic(b >= 11, rng)
                roi = "-"
                if nom == "oficials":
                    g = []
                    for t in quines:
                        i, q, e = G[t]
                        r = e["recaptacio"] if e else rec
                        c, alt = np.bincount(H[t][K][0][:n], minlength=15), encerts_public(q, y[i][None])[0] * r / PREU
                        g.append(sum(r * part * c[k] / (c[k] + (e["cats"][k][0] if e else alt[k]))
                                     for k, part in REPARTIMENT.items() if c[k]) / (n * PREU) - 1)
                    roi = "{:+.0%} ({:+.0%} a {:+.0%})".format(*ic(g, rng))
                print(f"| {etiqueta} | {n * PREU:.2f} EUR | {b.mean():.2f} | {(b >= 10).mean():.0%} | "
                      f"{m:.0%} ({lo:.0%}-{hi:.0%}) | {(b >= 12).mean():.0%} | {roi} |")

            tot = range(len(G))
            for K in OBJECTIUS:
                for n in MIDES:
                    fila(f"{K}+", K, n, tot)
            for K in OBJECTIUS:
                pr = np.array([h[K][1] for h in H])
                fila(f"{K}+, meitat més fàcil", K, 26, np.flatnonzero(pr >= np.median(pr)))
                print(f"|  ↳ prob. {K}+ prevista: {pr.mean():.0%} (totes), {pr[pr >= np.median(pr)].mean():.0%} (fàcils) |")


if __name__ == "__main__":
    import dades
    informe(dades.carrega())
