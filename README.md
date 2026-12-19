# global-supply-chain-intelligence

Global Supply Chain & Economic Intelligence Platform for analysing economic
competitiveness and supply chain resilience using World Bank data.

**MVP status:** working end-to-end with real data — a Python collector
(standard library only), a transparent resilience index, generated
CSV/JSON datasets, automated tests, and a static dashboard that opens
straight from `index.html` with no build step and no server.

## What it does

- Collects real indicators from the **World Bank API v2**
  (`api.worldbank.org`, World Development Indicators, no API key) for
  10 countries: Brazil, United States, China, Germany, Mexico, India,
  Vietnam, Chile, Argentina and South Africa.
- Builds a **Supply Chain Resilience Index** (0–100) and ranks the
  countries, with Brazil highlighted in the dashboard.
- Shows ranking bars, per-component contributions and the raw
  indicator table in a dependency-free HTML/CSS/JS dashboard.

### Current ranking (data collected 2026-12-19)

| Rank | Country | Score |
|-----:|---------|------:|
| 1 | Vietnam | 76.4 |
| 2 | Germany | 71.0 |
| 3 | China | 62.6 |
| 4 | United States | 49.7 |
| 5 | Mexico | 44.5 |
| 6 | South Africa | 35.6 |
| 7 | India | 31.0 |
| 8 | Chile | 30.8 |
| 9 | **Brazil** | **26.5** |
| 10 | Argentina | 16.9 |

Brazil's raw values behind that score: Logistics Performance Index
**3.2/5** (2022), trade **35.3% of GDP** (2025), exports **17.8%** and
imports **17.5% of GDP** (2025), high-technology exports **11.2%** of
manufactured exports (2025), manufacturing **11.8% of GDP** (2025),
internet users **84.9%** of the population (2025), GDP **US$ 2.28
trillion** (2025).

## Data and indicators

| Indicator | World Bank code | Years used | In index |
|-----------|-----------------|------------|----------|
| Logistics performance index: Overall (1–5) | `LP.LPI.OVRL.XQ` | 2022 | ✅ 30% |
| Trade (% of GDP) | `NE.TRD.GNFS.ZS` | 2024–2025 | ✅ 20% |
| High-technology exports (% of manufactured exports) | `TX.VAL.TECH.MF.ZS` | 2023–2025 | ✅ 20% |
| Manufacturing, value added (% of GDP) | `NV.IND.MANF.ZS` | 2024–2025 | ✅ 15% |
| Individuals using the Internet (% of population) | `IT.NET.USER.ZS` | 2024–2025 | ✅ 15% |
| Exports of goods and services (% of GDP) | `NE.EXP.GNFS.ZS` | 2024–2025 | context |
| Imports of goods and services (% of GDP) | `NE.IMP.GNFS.ZS` | 2024–2025 | context |
| GDP (current US$) | `NY.GDP.MKTP.CD` | 2025 | context |

The Logistics Performance Index **is** available through the API, but
it is published only every few years — 2022 is the most recent edition
with values for all 10 countries, so that is what the index uses, and
the dashboard labels it as such.

Countries report annual indicators at different speeds (for example,
the USA had no 2025 trade/manufacturing value yet when this data was
collected), so the collector takes **the most recent value per
country inside a recent window** and records the year of every cell
in `data/indicators.csv`. Nothing is estimated or imputed; a missing
value stays missing.

## Index methodology

1. Each of the five components is **min-max normalised to 0–100**
   across the 10-country sample (higher raw value = higher score).
2. **Trade openness is capped at 120% of GDP** before normalisation,
   so one entrepôt-style outlier (Vietnam, ~174% in 2024) does not
   compress every other country's score.
3. Weighted sum: logistics **30%**, trade openness **20%**,
   high-technology exports **20%**, manufacturing **15%**,
   internet users **15%**.
4. If a country were missing a component, the remaining weights would
   be renormalised and the coverage reported (in the current dataset
   every country has full coverage).

## How to run

```bash
# 1. Collect / refresh the data (Python 3, standard library only)
python3 src/collect.py            # uses data/raw_cache.json when present
python3 src/collect.py --refresh  # forces new World Bank requests

# 2. Open the dashboard (no server needed)
#    just open index.html in a browser

# 3. Run the tests
python3 -m unittest discover -s tests -v
```

The collector uses the API's official CSV download
(`downloadformat=csv`, one zip per indicator) because the JSON
endpoints intermittently returned HTTP 502/timeouts during
development; requests are retried and results are cached in
`data/raw_cache.json`, so re-runs work offline.

## Project structure

```
index.html            dashboard (open directly in a browser)
assets/style.css      dashboard styles
assets/app.js         dashboard logic (no CDN, works offline)
assets/data.js        generated dataset embedded for file:// use
src/collect.py        World Bank collector (stdlib only)
src/resilience_index.py  index methodology in code
data/dataset.json     full generated dataset
data/indicators.csv   raw values with the year of every cell
data/ranking.csv      ranking with per-component scores
data/raw_cache.json   cached API responses (offline re-runs)
tests/test_project.py parsing + index tests
```

## Limitations (honest ones)

- **Small, hand-picked sample:** min-max scores are relative to these
  10 countries only; adding countries would change every score.
- **Mixed vintages:** LPI is from 2022 and a few annual cells are
  2024 (or 2023 for Vietnam's high-tech exports) because that is the
  most recent real value; years are always shown.
- **Trade openness is a double-edged proxy:** high trade/GDP means
  deep integration, but also exposure to external shocks. The cap
  softens, but does not remove, that ambiguity.
- **Weights are a judgement call**, declared above so anyone can
  change them in `src/resilience_index.py` and re-run.
- This is an MVP for exploration, not an official statistic.

## Em português (resumo)

Plataforma de inteligência de supply chain com dados reais do Banco
Mundial: coleta automática em Python (sem instalar nada), um índice
de resiliência transparente com ranking de 10 países — o Brasil ficou
em **9º, com 26,5 pontos** nos dados coletados em 19/12/2026 — e um
painel que abre direto no navegador pelo `index.html`. Para atualizar
os dados: `python3 src/collect.py --refresh`. Para rodar os testes:
`python3 -m unittest discover -s tests -v`.

## License

MIT — see [LICENSE](LICENSE).
