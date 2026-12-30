import sys
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
import backtest, dades, optim  # noqa: E401,E402
from model import DixonColes, sense_marge  # noqa: E402


def lliga(n=20, voltes=4, llavor=1):
    """Lliga sintètica amb forces conegudes i quotes derivades de la probabilitat real."""
    rng = np.random.default_rng(llavor)
    at, de = rng.normal(0, .3, n), rng.normal(0, .3, n)
    files, dia = [], pd.Timestamp("2022-08-06")
    for _ in range(voltes):
        ordre = list(rng.permutation(n))
        for r in range(n - 1):
            for i in range(n // 2):
                h, a = ordre[i], ordre[-1 - i]
                if r % 2:
                    h, a = a, h
                lh, la = np.exp(.1 + .25 + at[h] - de[a]), np.exp(.1 + at[a] - de[h])
                x, y = rng.poisson(lh, 4000), rng.poisson(la, 4000)
                p = np.array([(x > y).mean(), (x == y).mean(), (x < y).mean()])
                files.append((dia, "SP1", f"E{h}", f"E{a}", rng.poisson(lh), rng.poisson(la), *(1 / (p * 1.05))))
            ordre = [ordre[0], ordre[-1], *ordre[1:-1]]
            dia += pd.Timedelta(days=7)
    return pd.DataFrame(files, columns="data div casa fora gc gf q1 qX q2".split()), at


def test_sense_marge():
    p = sense_marge([[1.5, 4.2, 7.0], [2.6, 3.2, 2.8]])
    assert np.allclose(p.sum(1), 1)


def test_dixon_coles_recupera_forces():
    df, at = lliga()
    m = DixonColes(vida_mitjana=2000).fit(df, df.data.max())
    est = [m.t[m.idx[f"E{i}"]] for i in range(20)]
    assert np.corrcoef(est, at)[0, 1] > .85
    assert .1 < m.t[-1] < .4
    assert np.allclose(m.p1x2(df[:5]).sum(1), 1)
    assert np.allclose(m.ple15(df[:5]).sum((1, 2)), 1)


def test_multiple_es_optima():
    p = np.random.default_rng(0).dirichlet([3, 2, 2], 4)
    subs = [(0,), (1,), (2,), (0, 1), (0, 2), (1, 2), (0, 1, 2)]
    val = lambda t: np.prod([p[i, list(s)].sum() for i, s in enumerate(t)])
    millor = max(val(t) for t in product(subs, repeat=4) if optim.columnes(t) <= 8)
    t = optim.multiple(p, 8)
    assert optim.columnes(t) <= 8 and np.isclose(val(t), millor)


def test_recompte_columnes_per_forca_bruta():
    rng = np.random.default_rng(3)
    tria = ((0, 1), (2,), (0, 1, 2), (1, 2))
    res = rng.integers(0, 3, (50, 4))
    d = optim.encerts_columnes(tria, res)
    for r, fila in zip(res, d):
        h = [int((np.array(c) == r).sum()) for c in product(*tria)]
        assert np.array_equal(np.bincount(h, minlength=5), fila)


def test_ev_del_public_es_el_retorn_del_joc():
    """Qui juga com el públic, amb p = q, ha de recuperar la part destinada a premis."""
    rng = np.random.default_rng(5)
    q = np.tile([.5, .28, .22], (14, 1))
    rets = []
    res = optim.simula(q, 4000, rng)
    for _ in range(60):
        col = tuple((int(rng.choice(3, p=q[0])),) for _ in range(14))
        rets.append(optim.retorn(col, q, res, 5e7).mean() / .75)
    assert .25 < np.mean(rets) < .65


def test_optimitza_respecta_pressupost():
    p = np.random.default_rng(1).dirichlet([5, 3, 3], 14)
    t, r = optim.optimitza(p, np.full((14, 3), 1 / 3), 20, 2e6, nsim=4000)
    assert r["cost"] <= 20 and len(t) == 14
    with pytest.raises(ValueError):
        optim.optimitza(p, p, 1, 2e6)


def test_backtest_no_mira_el_futur():
    df, _ = lliga(voltes=5)
    d1, _, _, P1, _ = backtest.prediccions(df, min_ens=50)
    tall = d1.data.iloc[len(d1) // 2]
    df2 = df.copy()
    k = df2.data > tall
    df2.loc[k, ["gc", "gf"]] = df2.loc[k, ["gf", "gc"]].to_numpy() + 3
    d2, _, _, P2, _ = backtest.prediccions(df2, min_ens=50)
    k = (d1.data <= tall).to_numpy()
    assert k.sum() > 50 and np.allclose(P1["ensemble"][k], P2["ensemble"][k])


def test_normalitza_quotes_i_dates():
    c = pd.DataFrame({"Div": ["SP1"] * 2, "Date": ["01/02/2025", "13/02/25"], "HomeTeam": ["A", "B"],
                      "AwayTeam": ["B", "A"], "FTHG": [1, 0], "FTAG": [0, 0], "AvgH": [2, None],
                      "AvgD": [3, 3.1], "AvgA": [4, 4], "B365H": [9, 2.2], "B365D": [9, 3.3], "B365A": [9, 3.4]})
    d = dades.normalitza(c)
    assert d.data[0].month == 2 and d.q1.tolist() == [2, 2.2] and d.qX[1] == 3.3


def test_llegeix_escrutini():
    import lae
    t = ("<p>Recaudación 994.693,50 €</p> 15 Aciertos 0 0,00 € 14 Aciertos 2 71.660,38 € 13 Aciertos 15 4.973,47 € "
         "12 Aciertos 214 348,61 € 11 Aciertos 2.244 33,25 € 10 Aciertos 17.171 5,21 €")
    e = lae.llegeix_escrutini(t)
    assert e["recaptacio"] == 994693.5 and e["cats"][10] == (17171, 5.21)
    # El repartiment suposat quadra amb un escrutini oficial real.
    for k in (13, 12, 11, 10):
        n, eur = e["cats"][k]
        assert abs(n * eur / e["recaptacio"] - optim.REPARTIMENT[k]) < .001


def test_descarrega_rebutja_respostes_estranyes(monkeypatch, tmp_path):
    import io
    monkeypatch.setattr(dades, "DIR", tmp_path)
    for cos in (b"<html>error</html>", b"Div,HomeTeam\n" + b"x" * dades.MAX):
        monkeypatch.setattr(dades.urllib.request, "urlopen", lambda *a, cos=cos, **k: io.BytesIO(cos))
        with pytest.raises(RuntimeError):
            dades.descarrega(1)
        assert not list(tmp_path.iterdir())


def test_curl_nomes_https():
    import lae
    assert lae._curl("file:///etc/hostname") == (0, "")


def test_cobertura_supera_la_multiple():
    from cobertura import cobreix
    rng = np.random.default_rng(2)
    p = rng.dirichlet([4, 2, 2], 14)
    c = cobreix(p, 26, 11, nsim=5000, ncand=1500)
    assert len(np.unique(c, axis=0)) == 26
    res = optim.simula(p, 5000, rng)
    lliure = ((c[None] == res[:, None]).sum(2).max(1) >= 11).mean()
    t = optim.multiple(p, 26)
    mult = (sum(np.isin(res[:, i], s).astype(int) for i, s in enumerate(t)) >= 11).mean()
    assert lliure > mult


@pytest.mark.parametrize("eur", ["9", "21", "500"])
def test_jornada_no_deixa_sortir_del_limit(eur):
    import subprocess
    r = subprocess.run([sys.executable, str(Path(__file__).parents[1] / "quiniela.py"), "jornada", "x.csv",
                        "--pressupost", eur], capture_output=True, text=True)
    assert r.returncode == 2 and "entre 10 i 20" in r.stderr
