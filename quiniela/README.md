# Quiniela

Probabilitats 1X2, cobertura de columnes i backtest walk-forward. **No és un sistema guanyador**: compleix
objectius d'encerts, però perd diners.

    pip install -r requirements.txt
    python quiniela.py dades              # resultats i quotes
    python quiniela.py lae --fins 32      # % del públic i escrutinis
    python quiniela.py backtest           # model contra mercat
    python quiniela.py valor              # jugar contra el públic
    python quiniela.py adaptatiu          # cost d'arribar a 11+ i 12+ el 75% de les vegades
    python quiniela.py petit                # compara maneres de gastar 10-20 EUR
    python quiniela.py jornada j.csv --pressupost 20

`j.csv`: 14 o 15 files amb `casa,fora,q1,qX,q2` (noms de football-data.co.uk; el Ple al 15 no necessita quotes).

## Amb 10-20 EUR per jornada (ús per defecte)

Màxim 20 EUR, 26 columnes que busquen 10+ encerts, i només a les jornades fàcils. 111 jornades oficials:

| Estratègia | 10+ | 11+ | 12+ | ROI brut | ROI sense el premi més gran |
|---|---|---|---|---|---|
| Totes les jornades | 50% | 26% | 7% | -16% | -49% |
| Meitat més fàcil (56) | 50% | 34% | 12% | +20% | -44% |

El +20% surt d'un sol premi de 704 EUR i no demostra cap avantatge. El model preveia 19% i 23% d'11+: part del
resultat és sort. La tria de 10+ i de les jornades fàcils s'ha fet mirant aquestes mateixes jornades.

## Resultats sense límit de despesa (111 jornades oficials de Primera/Segona, 2022-2026)

| Objectiu | Aconseguit (IC95%) | Cost mitjà | Premi mitjà | ROI brut |
|---|---|---|---|---|
| 11+ el 75% | 79% (72-86%) | 541 EUR | 166 EUR | -69% |
| 12+ el 75% (límit 4.500 EUR) | 72% (64-80%) | 4.288 EUR | 2.016 EUR | -53% |

- El model propi no millora les quotes de manera demostrable.
- L'optimitzador de valor preveia +100% i va fer -70%: el seu EV no és fiable.
- Només 5 jornades tenen escrutini real; a la resta els encertants s'estimen i la recaptació se suposa. L'estimació
  es queda curta (els reals són entre 1,08 i 1,35 vegades més), o sigui que el ROI real probablement és pitjor.
- ROI sense Ple al 15, pots ni impostos.

Fonts: football-data.co.uk i eduardolosilla.es. Les dades baixades no es publiquen.
