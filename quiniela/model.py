"""Probabilitats 1X2: mercat sense marge, Dixon-Coles i combinació calibrada."""
import numpy as np
from scipy.optimize import brentq, minimize, minimize_scalar
from scipy.stats import poisson

MAXG = 10


def sense_marge(quotes):
    """Mètode power: troba k tal que sum((1/quota)^k) = 1."""
    inv = 1 / np.asarray(quotes, float)
    out = np.empty_like(inv)
    for i, r in enumerate(inv):
        k = brentq(lambda k: (r ** k).sum() - 1, 0.2, 5)
        out[i] = r ** k
    return out


class DixonColes:
    """Poisson amb decaïment temporal i regularització; rho s'estima en un segon pas.

    Les dues divisions s'ajusten juntes: els ascensos i descensos les connecten.
    """

    def __init__(self, vida_mitjana=270, ridge=2.0):
        self.xi, self.ridge = np.log(2) / vida_mitjana, ridge

    def fit(self, df, avui, x0=None):
        eq = sorted(set(df.casa) | set(df.fora))
        self.idx = {e: i for i, e in enumerate(eq)}
        n = len(eq)
        h, a = df.casa.map(self.idx).to_numpy(), df.fora.map(self.idx).to_numpy()
        x, y = df.gc.to_numpy(float), df.gf.to_numpy(float)
        w = np.exp(-self.xi * (avui - df.data).dt.days.to_numpy())

        def f(t):
            at, de, mu, c = t[:n], t[n:2 * n], t[-2], t[-1]
            lh, la = np.exp(mu + c + at[h] - de[a]), np.exp(mu + at[a] - de[h])
            ll = (w * (x * np.log(lh) - lh + y * np.log(la) - la)).sum()
            rh, ra = w * (x - lh), w * (y - la)
            g = np.zeros_like(t)
            g[:n] = np.bincount(h, rh, n) + np.bincount(a, ra, n)
            g[n:2 * n] = -np.bincount(a, rh, n) - np.bincount(h, ra, n)
            g[-2], g[-1] = rh.sum() + ra.sum(), rh.sum()
            pen = np.r_[t[:2 * n], 0, 0] * self.ridge
            return -ll + (pen * t).sum() / 2, -g + pen

        ini = np.zeros(2 * n + 2)
        self.t = minimize(f, ini, jac=True, method="L-BFGS-B").x
        self.n = n
        lh, la = self._lambdes(df)

        def neg(rho):
            tau = np.ones(len(x))
            for i, j, v in ((0, 0, 1 - lh * la * rho), (0, 1, 1 + lh * rho),
                            (1, 0, 1 + la * rho), (1, 1, np.full(len(x), 1 - rho))):
                tau = np.where((x == i) & (y == j), v, tau)
            return -(w * np.log(np.clip(tau, 1e-9, None))).sum()

        self.rho = minimize_scalar(neg, bounds=(-0.2, 0.1), method="bounded").x
        return self

    def _lambdes(self, df):
        # Un equip mai vist rep força 0 (mitjana): la regularització ja hi tendeix.
        t = np.r_[self.t[:self.n], 0], np.r_[self.t[self.n:2 * self.n], 0]
        h = df.casa.map(self.idx).fillna(self.n).astype(int).to_numpy()
        a = df.fora.map(self.idx).fillna(self.n).astype(int).to_numpy()
        mu, c = self.t[-2:]
        return np.exp(mu + c + t[0][h] - t[1][a]), np.exp(mu + t[0][a] - t[1][h])

    def matrius(self, df):
        lh, la = self._lambdes(df)
        g = np.arange(MAXG + 1)
        m = poisson.pmf(g, lh[:, None])[:, :, None] * poisson.pmf(g, la[:, None])[:, None, :]
        r = self.rho
        m[:, 0, 0] *= 1 - lh * la * r
        m[:, 0, 1] *= 1 + lh * r
        m[:, 1, 0] *= 1 + la * r
        m[:, 1, 1] *= 1 - r
        return m / m.sum((1, 2), keepdims=True)

    def p1x2(self, df):
        m = self.matrius(df)
        u = np.tril(np.ones((MAXG + 1,) * 2), -1)
        return np.c_[(m * u).sum((1, 2)), np.trace(m, axis1=1, axis2=2), (m * u.T).sum((1, 2))]

    def ple15(self, df):
        """Probabilitat de 0, 1, 2 o M (3+) gols: matriu 4x4 per partit."""
        m = self.matrius(df)
        S = np.zeros((4, MAXG + 1))
        S[np.minimum(np.arange(MAXG + 1), 3), np.arange(MAXG + 1)] = 1
        return S @ m @ S.T


class Ensemble:
    """p ∝ mercat^a · model^b, amb biaix d'empat. Parteix de 'només mercat'."""

    def __init__(self, ridge=5.0):
        self.t, self.ridge = np.array([1.0, 0.0, 0.0]), ridge

    @staticmethod
    def _p(t, pm, pd):
        z = t[0] * np.log(pm) + t[1] * np.log(pd) + t[2] * np.array([0, 1, 0])
        z = np.exp(z - z.max(1, keepdims=True))
        return z / z.sum(1, keepdims=True)

    def fit(self, pm, pd, y):
        base = np.array([1.0, 0.0, 0.0])
        f = lambda t: (-np.log(self._p(t, pm, pd)[np.arange(len(y)), y]).sum()
                       + self.ridge * ((t - base) ** 2).sum())
        self.t = minimize(f, base, method="L-BFGS-B").x
        return self

    def predict(self, pm, pd):
        return self._p(self.t, pm, pd)


def signe(gc, gf):
    return np.where(gc > gf, 0, np.where(gc == gf, 1, 2))


def logloss(p, y):
    return -np.log(p[np.arange(len(y)), y])


def rps(p, y):
    o = np.eye(3)[y]
    return ((np.cumsum(p, 1) - np.cumsum(o, 1))[:, :2] ** 2).sum(1) / 2
