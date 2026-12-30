"""Backtest de l'estratègia de valor amb els % reals del públic."""
import os
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import lae
from backtest import ic, prediccions
from optim import (PREU, REPARTIMENT, columnes, encerts_columnes, encerts_public, multiple,
                   optimitza, retorn)


def comprova_encertants(J, y):
    """Compara els encertants estimats (signes independents) amb els reals."""
    print("\nValidació de l'estimació d'encertants (temporada actual):")
    print("| Encerts | Reals | Estimats | Reals/estimats |\n|---|---|---|---|")
    fact = {}
    for k in REPARTIMENT:
        real = est = 0
        for j in J:
            if j["esc"]:
                real += j["esc"]["cats"][k][0]
                est += encerts_public(j["q"], y[j["idx"]][None])[0, k] * j["esc"]["recaptacio"] / PREU
        fact[k] = real / est if est else float("nan")
        print(f"| {k} | {real} | {est:.0f} | {fact[k]:.2f} |")


def premi_real(tria, esc, yy):
    """Premi amb l'escrutini oficial: afegim les nostres columnes als encertants reals."""
    c = encerts_columnes(tria, yy[None])[0]
    return sum(esc["recaptacio"] * part * c[k] / (c[k] + esc["cats"][k][0])
               for k, part in REPARTIMENT.items() if c[k])


def _opt(a):
    p, q, pressupost, r, k = a
    return optimitza(p, q, pressupost, r, nsim=20_000, llavor=k)


def informe(df, pressupost=20, llavor=0):
    rng = np.random.default_rng(llavor)
    d, y, _, P, _ = prediccions(df)
    J, sense = lae.jornades(d)
    esc = [j["esc"]["recaptacio"] for j in J if j["esc"]]
    if not esc:
        raise SystemExit("Cap jornada amb escrutini: executa primer la descàrrega")
    rec = float(np.median(esc))
    per = {t: sum(j["temporada"] == t for j in J) for t in sorted({j["temporada"] for j in J})}
    print(f"{len(J)} jornades oficials amb els 14 partits de Primera/Segona: {per}")
    print(f"{len(esc)} amb escrutini real; a la resta, recaptació suposada de {rec:,.0f} EUR")
    print("Noms sense correspondència més freqüents:", sorted(sense, key=sense.get, reverse=True)[:12])
    comprova_encertants(J, y)

    m = int(pressupost / PREU)
    R = {n: [] for n in ("valor (mercat)", "valor (ensemble)", "més probable (mercat)", "més votat", "aleatòria")}
    ev, enc = [], {n: [] for n in R}
    feina = [(P[n][j["idx"]], j["q"], pressupost, j["esc"]["recaptacio"] if j["esc"] else rec, k)
             for n in ("mercat", "ensemble") for k, j in enumerate(J)]
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) - 1)) as ex:
        opt = list(ex.map(_opt, feina, chunksize=4))
    for k, j in enumerate(J):
        pm, q, yy = P["mercat"][j["idx"]], j["q"], y[j["idx"]]
        r = j["esc"]["recaptacio"] if j["esc"] else rec
        (tm, info), (te, _) = opt[k], opt[k + len(J)]
        ev.append(info["ev"] / info["cost"])
        atz = multiple(rng.dirichlet([1, 1, 1], 14), m)
        for n, t in zip(R, (tm, te, multiple(pm, m), multiple(q, m), atz)):
            g = premi_real(t, j["esc"], yy) if j["esc"] else retorn(t, q, yy[None], r)[0]
            R[n].append((g, columnes(t) * PREU))
            enc[n].append(sum(int(a) in s for a, s in zip(yy, t)))
    print(f"\nROI brut amb {pressupost} EUR/jornada (sense Ple al 15, pots ni impostos):")
    print("| Estratègia | Encerts | ROI | IC95% | ROI sense els 3 premis més grans | Ratxa sense premi |\n"
          "|---|---|---|---|---|---|")
    for n, v in R.items():
        g, c = np.array(v).T
        i = rng.integers(0, len(g), (4000, len(g)))
        b = g[i].sum(1) / c[i].sum(1) - 1
        s3 = (g.sum() - np.sort(g)[-3:].sum()) / c.sum() - 1
        ratxa = mx = 0
        for x in g:
            ratxa = 0 if x else ratxa + 1
            mx = max(mx, ratxa)
        print(f"| {n} | {np.mean(enc[n]):.2f} | {g.sum() / c.sum() - 1:+.0%} | {np.quantile(b, .025):+.0%} a "
              f"{np.quantile(b, .975):+.0%} | {s3:+.0%} | {mx} |")
    m_, a, b = ic(ev, rng)
    print(f"\nROI teòric que el model esperava per a 'valor (mercat)': {m_:+.0%} (IC95% {a:+.0%} a {b:+.0%})")
    print(f"Jornades amb EV teòric positiu: {np.mean(np.array(ev) > 0):.0%}")
