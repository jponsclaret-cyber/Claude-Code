"""Walk-forward: cada setmana es prediu només amb partits anteriors."""
import numpy as np
import pandas as pd

from model import DixonColes, Ensemble, logloss, rps, sense_marge, signe
from optim import multiple

NOMS = ["mercat", "dixon_coles", "ensemble"]


def prediccions(df, dies_inicials=365, min_ens=300):
    """Afegeix probabilitats fora de mostra. Reajusta tot cada setmana."""
    df = df.dropna(subset=["q1", "qX", "q2"]).reset_index(drop=True)
    y = signe(df.gc, df.gf)
    pm = sense_marge(df[["q1", "qX", "q2"]])
    # Setmanes de dimarts a dilluns: una jornada de cap de setmana queda sencera.
    set_ = df.data.dt.to_period("W-MON").dt.start_time
    pdc, pen = np.full((len(df), 3), np.nan), np.full((len(df), 3), np.nan)
    inici = df.data.min() + pd.Timedelta(days=dies_inicials)
    pesos = []
    for s in sorted(set_[set_ >= inici].unique()):
        ara, abans = np.flatnonzero(set_ == s), (df.data < s).to_numpy()
        hist = df[abans & (df.data >= s - pd.Timedelta(days=1100)).to_numpy()]
        pdc[ara] = DixonColes().fit(hist, s).p1x2(df.iloc[ara])
        ok = abans & ~np.isnan(pdc[:, 0])
        ens = Ensemble()
        if ok.sum() >= min_ens:
            ens.fit(pm[ok], pdc[ok], y[ok])
            pen[ara] = ens.predict(pm[ara], pdc[ara])
            pesos.append(ens.t)
    ok = ~np.isnan(pen[:, 0])
    return (df[ok].reset_index(drop=True), y[ok], set_[ok].reset_index(drop=True),
            dict(zip(NOMS, (pm[ok], pdc[ok], pen[ok]))), pesos[-1] if pesos else None)


def ic(x, rng, B=2000):
    x = np.asarray(x, float)
    m = x[rng.integers(0, len(x), (B, len(x)))].mean(1)
    return x.mean(), *np.quantile(m, [0.025, 0.975])


def informe(df, max_col=26, llavor=0):
    rng = np.random.default_rng(llavor)
    d, y, s, P, pesos = prediccions(df)
    print(f"{len(d)} partits fora de mostra, {d.data.min():%d/%m/%Y} - {d.data.max():%d/%m/%Y}\n")
    print("| Predictor | Log-loss | RPS | Encert favorit |\n|---|---|---|---|")
    for n, p in P.items():
        print(f"| {n} | {logloss(p, y).mean():.4f} | {rps(p, y).mean():.4f} | {(p.argmax(1) == y).mean():.1%} |")
    dif = pd.Series(logloss(P["mercat"], y) - logloss(P["ensemble"], y)).groupby(s).mean()
    m, a, b = ic(dif, rng)
    print(f"\nMillora de log-loss de l'ensemble sobre el mercat: {m:+.5f} (IC95% {a:+.5f} a {b:+.5f})")
    print("=> " + ("avantatge demostrable" if a > 0 else "cap avantatge demostrable sobre el mercat"))
    print(f"Pesos finals: mercat {pesos[0]:.2f}, model {pesos[1]:.2f}, biaix empat {pesos[2]:+.2f}")

    print("\nCalibratge de l'ensemble:\n| Prob. predita | Freqüència real | n |\n|---|---|---|")
    pl, o = P["ensemble"].ravel(), np.eye(3)[y].ravel()
    for i in range(1, 9):
        k = (pl >= i / 10) & (pl < (i + 1) / 10)
        if k.sum() > 30:
            print(f"| {pl[k].mean():.1%} | {o[k].mean():.1%} | {k.sum()} |")

    # Jornades simulades: 14 partits de la setmana, amb Primera davant.
    H = {k: [] for k in ("favorit mercat", "favorit ensemble", "aleatori",
                         f"multiple mercat ({max_col} col.)", f"multiple ensemble ({max_col} col.)")}
    for _, g in d.groupby(s):
        i = g.sort_values(["div", "data"], kind="stable").index[:14].to_numpy()
        if len(i) < 14:
            continue
        pm, pe, yy = P["mercat"][i], P["ensemble"][i], y[i]
        dins = lambda p: sum(int(r) in t for r, t in zip(yy, multiple(p, max_col)))
        for k, v in zip(H, ((pm.argmax(1) == yy).sum(), (pe.argmax(1) == yy).sum(),
                            (rng.integers(0, 3, 14) == yy).sum(), dins(pm), dins(pe))):
            H[k].append(v)
    n = len(H["aleatori"])
    print(f"\n{n} jornades simulades de 14 partits (no són les composicions oficials):")
    print("| Estratègia | Encerts mitjans (IC95%) | 10+ | 12+ | 14 |\n|---|---|---|---|---|")
    for k, v in H.items():
        v = np.array(v)
        m, a, b = ic(v, rng)
        print(f"| {k} | {m:.2f} ({a:.2f}-{b:.2f}) | {(v >= 10).sum()} | {(v >= 12).sum()} | {(v == 14).sum()} |")
    print("\nROI: NO calculat. Calen premis i % apostats històrics de La Quiniela.")
