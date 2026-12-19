"""Transparent supply-chain resilience / competitiveness index.

Methodology (also documented in README.md):
- Five components, each min-max normalised to 0-100 across the sample
  of countries in the dataset (higher raw value = higher score).
- Trade openness is capped at 120% of GDP before normalisation, so a
  single entrepot-style outlier cannot compress every other score.
- Weights: logistics 30%, trade openness 20%, high-technology exports
  20%, manufacturing value added 15%, internet users 15%.
- If a country is missing a component, the remaining weights are
  renormalised to sum to 1 and the coverage is reported. No values
  are invented or imputed.
"""

COMPONENTS = [
    # key, indicator code, weight, cap (or None)
    ("logistics", "LP.LPI.OVRL.XQ", 0.30, None),
    ("trade_openness", "NE.TRD.GNFS.ZS", 0.20, 120.0),
    ("high_tech_exports", "TX.VAL.TECH.MF.ZS", 0.20, None),
    ("manufacturing", "NV.IND.MANF.ZS", 0.15, None),
    ("internet_users", "IT.NET.USER.ZS", 0.15, None),
]


def normalise(values):
    """Min-max normalise {country: value} to 0-100. Equal values -> 50."""
    if not values:
        return {}
    lo, hi = min(values.values()), max(values.values())
    if hi == lo:
        return {country: 50.0 for country in values}
    return {
        country: (value - lo) / (hi - lo) * 100.0
        for country, value in values.items()
    }


def compute_index(records):
    """records: {country_code: {indicator_code: value or None}}.

    Returns a list of dicts sorted by score (desc), each with the
    country code, score (0-100), per-component scores and coverage
    (fraction of total weight backed by real data).
    """
    component_scores = {}
    for key, code, _weight, cap in COMPONENTS:
        raw = {}
        for country, indicators in records.items():
            value = indicators.get(code)
            if value is None:
                continue
            raw[country] = min(value, cap) if cap is not None else value
        component_scores[key] = normalise(raw)

    results = []
    for country in records:
        weighted_sum = 0.0
        weight_used = 0.0
        scores = {}
        for key, _code, weight, _cap in COMPONENTS:
            score = component_scores[key].get(country)
            scores[key] = round(score, 1) if score is not None else None
            if score is not None:
                weighted_sum += score * weight
                weight_used += weight
        final = weighted_sum / weight_used if weight_used else None
        results.append(
            {
                "country": country,
                "score": round(final, 1) if final is not None else None,
                "components": scores,
                "coverage": round(weight_used, 2),
            }
        )
    results.sort(key=lambda r: (r["score"] is None, -(r["score"] or 0)))
    for position, row in enumerate(results, start=1):
        row["rank"] = position
    return results
