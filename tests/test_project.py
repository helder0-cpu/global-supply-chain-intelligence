"""Tests for parsing and the resilience index. Run from the repo root:

    python3 -m unittest discover -s tests -v
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from collect import parse_indicator_csv, parse_world_bank_payload  # noqa: E402
from resilience_index import compute_index, normalise  # noqa: E402


class TestParsing(unittest.TestCase):
    def test_extracts_sample_countries_and_keeps_missing_missing(self):
        payload = [
            {"page": 1, "total": 3},
            [
                {"countryiso3code": "BRA", "value": 17.9},
                {"countryiso3code": "USA", "value": None},
                {"countryiso3code": "FRA", "value": 30.0},  # not in sample
            ],
        ]
        self.assertEqual(parse_world_bank_payload(payload), {"BRA": 17.9})

    def test_parse_indicator_csv_wide_format(self):
        text = (
            '"Data Source","World Development Indicators"\n'
            "\n"
            '"Country Name","Country Code","Indicator Name","Indicator Code","2022","2023",\n'
            '"Brazil","BRA","Trade","NE.TRD.GNFS.ZS","33.5","35.6",\n'
            '"France","FRA","Trade","NE.TRD.GNFS.ZS","60.0","61.0",\n'
            '"United States","USA","Trade","NE.TRD.GNFS.ZS","","25.0",\n'
        )
        history = parse_indicator_csv(text)
        self.assertEqual(history[2022], {"BRA": 33.5})
        self.assertEqual(history[2023], {"BRA": 35.6, "USA": 25.0})

    def test_empty_payload(self):
        self.assertEqual(parse_world_bank_payload([{"page": 1}, None]), {})
        self.assertEqual(parse_world_bank_payload([]), {})


class TestIndex(unittest.TestCase):
    def test_normalise_min_max(self):
        self.assertEqual(normalise({"A": 0, "B": 10}), {"A": 0.0, "B": 100.0})
        self.assertEqual(normalise({"A": 5, "B": 5}), {"A": 50.0, "B": 50.0})

    def test_ranking_and_trade_cap(self):
        records = {
            "AAA": {
                "LP.LPI.OVRL.XQ": 4.0,
                "NE.TRD.GNFS.ZS": 300.0,  # capped at 120
                "TX.VAL.TECH.MF.ZS": 30.0,
                "NV.IND.MANF.ZS": 20.0,
                "IT.NET.USER.ZS": 90.0,
            },
            "BBB": {
                "LP.LPI.OVRL.XQ": 2.0,
                "NE.TRD.GNFS.ZS": 120.0,
                "TX.VAL.TECH.MF.ZS": 10.0,
                "NV.IND.MANF.ZS": 10.0,
                "IT.NET.USER.ZS": 50.0,
            },
        }
        ranking = compute_index(records)
        self.assertEqual(ranking[0]["country"], "AAA")
        # Cap means AAA (300 -> 120) ties BBB (120) on trade openness;
        # equal values normalise to 50.
        self.assertEqual(ranking[0]["components"]["trade_openness"], 50.0)
        self.assertEqual(ranking[1]["components"]["trade_openness"], 50.0)
        self.assertEqual(ranking[0]["coverage"], 1.0)

    def test_missing_component_renormalises_weights(self):
        records = {
            "AAA": {"LP.LPI.OVRL.XQ": 4.0},  # only logistics (30% weight)
            "BBB": {"LP.LPI.OVRL.XQ": 2.0},
        }
        ranking = compute_index(records)
        self.assertEqual(ranking[0]["score"], 100.0)
        self.assertEqual(ranking[0]["coverage"], 0.3)
        self.assertIsNone(ranking[0]["components"]["manufacturing"])


if __name__ == "__main__":
    unittest.main()
