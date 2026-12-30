"""Selecció de la múltiple (fixos, dobles i triples) i valor esperat."""
import numpy as np

PREU = 0.75
# Part de la recaptació per a cada categoria d'encerts (sense el Ple al 15).
REPARTIMENT = {14: 0.16, 13: 0.075, 12: 0.075, 11: 0.075, 10: 0.09}


def multiple(valor, max_col):
    """Maximitza prod(sum valor dels signes triats) amb prod(mides) <= max_col.

    Programació dinàmica exacta sobre el nombre de columnes.
    """
    estats = {1: (0.0, ())}
    for v in valor:
        ordre = np.argsort(-v)
        nou = {}
        for col, (s, tria) in estats.items():
            for k in (1, 2, 3):
                c = col * k
                if c > max_col:
                    break
                t = s + np.log(v[ordre[:k]].sum())
                if c not in nou or t > nou[c][0]:
                    nou[c] = (t, tria + (tuple(sorted(int(i) for i in ordre[:k])),))
        estats = nou
    return max(estats.values(), key=lambda e: e[0])[1]


def columnes(tria):
    return int(np.prod([len(s) for s in tria]))


def simula(p, n, rng):
    return (rng.random((n, len(p), 1)) > np.cumsum(p, 1)[None, :, :2]).sum(2)


def encerts_columnes(tria, res):
    """Per a cada resultat simulat, nombre de columnes de la múltiple amb k encerts."""
    N, m = res.shape
    d = np.zeros((N, m + 1))
    d[:, 0] = 1
    for j, s in enumerate(tria):
        dins = np.isin(res[:, j], s).astype(float)[:, None]
        nou = d * (len(s) - dins)
        nou[:, 1:] += d[:, :-1] * dins
        d = nou
    return d


def encerts_public(q, res):
    """Distribució d'encerts d'una columna del públic, suposant signes independents."""
    N, m = res.shape
    d = np.zeros((N, m + 1))
    d[:, 0] = 1
    for j in range(m):
        e = q[j][res[:, j]][:, None]
        nou = d * (1 - e)
        nou[:, 1:] += d[:, :-1] * e
        d = nou
    return d


def retorn(tria, q, res, recaptacio, preu=PREU):
    """Premi (EUR) per a cada resultat simulat. Exclou Ple al 15, pot acumulat i impostos."""
    meves, altres = encerts_columnes(tria, res), encerts_public(q, res) * recaptacio / preu
    total = np.zeros(len(res))
    for k, part in REPARTIMENT.items():
        c = meves[:, k]
        # E[1/(c+Poisson(L))] ~ 1/(c+L)
        total += np.where(c > 0, recaptacio * part * c / np.maximum(c + altres[:, k], 1e-12), 0)
    return total


def optimitza(p, q, pressupost, recaptacio, nsim=100_000, llavor=0):
    """Prova diversos equilibris encert/valor i tria el de més EV.

    NO fiable per apostar: al backtest prometia +100% i el resultat real va ser -70%.

    L'EV final es recalcula amb simulacions noves perquè la tria no l'infli.
    """
    rng = np.random.default_rng(llavor)
    max_col = int(pressupost / PREU)
    if max_col < 2:
        raise ValueError("El pressupost mínim és de 2 columnes (1,50 EUR)")
    cand = {multiple(p * (p / q) ** a, max_col) for a in np.linspace(0, 1.5, 13)}
    res = simula(p, nsim // 4, rng)
    ev = lambda t: retorn(t, q, res, recaptacio).mean() - PREU * columnes(t)
    millor = max(sorted(cand), key=ev)
    r = retorn(millor, q, simula(p, nsim, rng), recaptacio)
    return millor, resum(millor, p, r.mean(), r.std() / np.sqrt(nsim))


def resum(tria, p, premi=None, err=None):
    dist = np.array([1.0])
    for s, pi in zip(tria, p):
        e = pi[list(s)].sum()
        dist = np.convolve(dist, [1 - e, e])
    out = {"columnes": columnes(tria), "cost": columnes(tria) * PREU,
           "p_minim": {k: dist[k:].sum() for k in range(10, len(p) + 1)}}
    if premi is not None:
        out.update(ev=premi - out["cost"], err=err)
    return out
