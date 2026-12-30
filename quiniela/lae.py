"""% apostats oficials (LAE) i escrutinis, publicats per eduardolosilla.es.

Una petició cada vegada, amb pausa, i s'atura al primer rebuig del servidor.
"""
import csv
import html
import re
import subprocess
import time

import numpy as np
import pandas as pd

from dades import DIR

API = "https://api.eduardolosilla.es/servicios/v1/porcentajes_lae?jornada={j}&temporada={t}&csv=true"
WEB = "https://www.eduardolosilla.es/quiniela/ayudas/escrutinio/jornada_{j}"

# Nom a La Quiniela -> nom a football-data.co.uk
NOMS = {
    "ALAVÉS": "Alaves", "ALBACETE": "Albacete", "ALCORCÓN": "Alcorcon", "ALMERÍA": "Almeria",
    "AMOREBIETA": "Amorebieta", "ANDORRA FC": "Andorra", "ATH.CLUB": "Ath Bilbao", "AT.MADRID": "Ath Madrid",
    "BARCELONA": "Barcelona", "BETIS": "Betis", "BURGOS": "Burgos", "CÁDIZ": "Cadiz", "CARTAGENA": "Cartagena",
    "CASTELLÓN": "Castellon", "CELTA": "Celta", "CELTA B": "Celta B", "CEUTA": "Ceuta", "CÓRDOBA": "Cordoba",
    "CULTURAL": "Cultural Leonesa", "EIBAR": "Eibar", "ELCHE": "Elche", "ELDENSE": "Eldense",
    "ESPANYOL": "Espanol", "R.FERROL": "Ferrol", "FUENLABRADA": "Fuenlabrada", "GETAFE": "Getafe",
    "GIRONA": "Girona", "GRANADA": "Granada", "HUESCA": "Huesca", "IBIZA": "Ibiza", "DEPORTIVO": "La Coruna",
    "LAS PALMAS": "Las Palmas", "LEGANÉS": "Leganes", "LEVANTE": "Levante", "LUGO": "Lugo", "MÁLAGA": "Malaga",
    "MALLORCA": "Mallorca", "MIRANDÉS": "Mirandes", "OSASUNA": "Osasuna", "R.OVIEDO": "Oviedo",
    "PONFERRADINA": "Ponferradina", "R.MADRID": "Real Madrid", "SABADELL": "Sabadell", "RACING S.": "Santander",
    "SEVILLA": "Sevilla", "R.SOCIEDAD": "Sociedad", "R.SOCIEDAD B": "Sociedad B", "SPORTING": "Sp Gijon",
    "TENERIFE": "Tenerife", "VALENCIA": "Valencia", "VALLADOLID": "Valladolid", "RAYO": "Vallecano",
    "VILLARREAL": "Villarreal", "VILLARREAL B": "Villarreal B", "R.ZARAGOZA": "Zaragoza"}


def _curl(url):
    r = subprocess.run(["curl", "-sL", "--proto", "=https", "--proto-redir", "=https",
                        "--max-filesize", "5000000", "-m", "40", "-w", "\n%{http_code}", url], capture_output=True, text=True)
    cos, _, codi = r.stdout.rpartition("\n")
    return int(codi or 0), cos


def descarrega(temporades, ultima_jornada):
    """temporades: anys finals (2027 = 26/27). ultima_jornada: l'última ja escrutada de l'actual."""
    (DIR / "lae").mkdir(parents=True, exist_ok=True)
    actual = max(temporades)
    feina = [(DIR / "lae" / f"{t}_{j:02d}.csv", API.format(j=j, t=t))
             for t in temporades for j in range(1, 76 if t < actual else ultima_jornada + 1)]
    feina += [(DIR / "lae" / f"{actual}_{j:02d}.html", WEB.format(j=j)) for j in range(1, ultima_jornada + 1)]
    for f, url in feina:
        if f.exists():
            continue
        codi, cos = _curl(url)
        if codi in (401, 403, 429):
            raise SystemExit(f"El servidor refusa la petició ({codi}); m'aturo a {f.name}")
        if codi == 200:
            f.write_text(cos, encoding="utf-8")
        time.sleep(0.4)


def num(s):
    return float(s.replace(".", "").replace(",", "."))


def llegeix_escrutini(text):
    b = re.sub(r"(?s)<(script|style).*?</\1>", " ", text)
    b = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", b)))
    r = re.search(r"Recaudación ([\d.,]+) €", b)
    cats = {int(k): (int(num(n)), num(e))
            for k, n, e in re.findall(r"\b(1[0-4]) Aciertos ([\d.]+) ([\d.,]+) €", b)}
    return {"recaptacio": num(r[1]), "cats": cats} if r and len(cats) == 5 else None


def jornades(partits):
    """Jornades amb els 14 partits de Primera/Segona trobats a `partits`.

    Cada una: files de `partits`, q (14x3) i escrutini (o None).
    """
    clau = {}
    for i, m in enumerate(partits.itertuples()):
        clau[(m.data.year + (m.data.month >= 7), m.casa, m.fora)] = i
    out, sense_nom = [], {}
    for f in sorted((DIR / "lae").glob("*.csv")):
        t, j = map(int, f.stem.split("_"))
        fil = [x for x in csv.reader(f.read_text(encoding="utf-8").splitlines(), delimiter=";") if len(x) >= 5][:14]
        idx, q = [], []
        for x in fil:
            eq = [e.strip() for e in x[1].split("-")]
            for e in eq:
                if e not in NOMS:
                    sense_nom[e] = sense_nom.get(e, 0) + 1
            idx.append(clau.get((t, *(NOMS.get(e) for e in eq))) if len(eq) == 2 else None)
            q.append([float(v or 0) for v in x[2:5]])
        if len(idx) < 14 or None in idx or min(map(sum, q)) < 90:
            continue
        dies = partits.data.iloc[idx]
        if (dies.max() - dies.min()).days > 5:
            continue  # p. ex. un partit de Copa amb els mateixos equips
        q = np.clip(np.array(q), 0.5, None)
        h = f.with_suffix(".html")
        out.append({"temporada": t, "jornada": j, "idx": np.array(idx), "q": q / q.sum(1, keepdims=True),
                    "esc": llegeix_escrutini(h.read_text(encoding="utf-8")) if h.exists() else None})
    return out, sense_nom
