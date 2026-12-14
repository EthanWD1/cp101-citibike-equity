"""Compare the published map frames and the report charts with the project tables."""
import json
from pathlib import Path
import re
import unittest

import numpy as np
import pandas as pd

from analysis.config import FIGURES, PROCESSED, SCOPES


def read_map(name):
    source = (FIGURES / name).read_text()
    assert source == (Path("docs") / name).read_text()
    return json.loads(source.split("const data=", 1)[1].split(";\n", 1)[0])


class FinalSiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tracts = read_map("coverage.html")
        cls.points = read_map("activity.html")
        cls.daily = pd.read_csv(PROCESSED / "station_daily_departures.csv",
                                dtype={"station_id": str, "GEOID": str}).dropna(subset=["GEOID"])

    def test_frames_by_station_and_tract(self):
        for config, key in [(self.tracts, "GEOID"), (self.points, "station_id")]:
            pivot = self.daily.pivot_table(index=key, columns="date", values="departures",
                                           aggfunc="sum", fill_value=0)
            rows = config["rows"]
            ids = [row.get("geoid") or row["name"].split("Station ")[1] for row in rows]
            self.assertEqual(len(ids), len(set(ids)))
            self.assertTrue(set(pivot.index).issubset(ids))
            expected = pivot.reindex(ids, fill_value=0).to_numpy()
            np.testing.assert_array_equal([r["days"] for r in rows], expected)
            self.assertEqual(expected.shape[1], 30)
            if key == "GEOID":
                bands = sum((expected > cut).astype(int) for cut in (0, 50, 200, 500))
                np.testing.assert_array_equal([r["bands"] for r in rows], bands)
            else:
                np.testing.assert_allclose(config["radii"], .18 * np.sqrt(np.arange(len(config["radii"]))),
                                           atol=.00001)

    def test_geography_and_totals(self):
        for scope in SCOPES:
            monthly = self.daily if scope == "NYC" else self.daily[self.daily.borough == scope]
            days = monthly.groupby("date").departures.sum().reindex(sorted(self.daily.date.unique()), fill_value=0)
            for config in (self.tracts, self.points):
                self.assertEqual(config["totals"][scope], days.tolist())
                self.assertEqual(sum(sum(r["days"]) for r in config["rows"]
                                     if scope == "NYC" or r["borough"] == scope), days.sum())

    def test_tract_classification(self):
        rows = self.tracts["rows"]
        table = pd.read_csv(PROCESSED / "tract_metrics.csv", dtype={"GEOID": str}).set_index("GEOID")
        self.assertEqual(set(table.index), {r["geoid"] for r in rows})
        for row in rows:
            tract = table.loc[row["geoid"]]
            self.assertEqual(row["eligible"], tract.eligible)
            self.assertEqual(row["count"], tract.observed_stations)
            if not row["eligible"]:
                self.assertEqual(row["classes"], [-1] * 3)
                continue
            self.assertEqual(row["classes"][0] == 0, tract.observed_stations == 0)
            for i, field in enumerate(["income_quartile", "no_vehicle_quartile"], 1):
                group = tract[field]
                self.assertEqual(row["classes"][i], -1 if pd.isna(group) else int(group[1:]) - 1)

    def test_report_bars(self):
        page = Path("docs/index.html").read_text()
        groups = pd.read_csv(PROCESSED / "quartile_comparisons.csv")
        self.assertEqual(page.count("<figure"), 4)
        for variable, file, value, count, limit, fmt in [
            ("income", "usage_by_income", "departures_per_station_median", "served_tracts", 4500, ",.0f"),
            ("no_vehicle_share", "coverage_by_vehicle", "zero_station_pct", "tracts", 100, ".1f"),
        ]:
            chart = (FIGURES / (file + ".html")).read_text()
            self.assertIn(re.search(r"<figure.*?</figure>", chart, re.S)[0], page)
            subset = groups[(groups.scope == "NYC") & (groups.variable == variable)].sort_values("quartile")
            expected = [(str(r[count]), f"{100*r[value]/limit:.4f}", format(r[value], fmt))
                        for _, r in subset.iterrows()]
            if variable == "no_vehicle_share":
                bars = re.findall(r'width:([\d.]+)%"></div></div><b>([\d.]+)%</b>', chart)
                counts = re.findall(r'<td>(\d+) of (\d+)</td>', chart)
                actual = [(n, w, pct) for (_, n), (w, pct) in zip(counts, bars, strict=True)]
                self.assertEqual([int(missing) for missing, _ in counts],
                                 (subset.tracts - subset.served_tracts).tolist())
                self.assertEqual(chart.count('class="vrow"'), 4)
                self.assertIn('<details><summary>Group ranges and tract counts</summary>', chart)
                thresholds = json.loads((PROCESSED / "validation.json").read_text())["quartile_thresholds"]
                for cut in thresholds[variable]:
                    self.assertEqual(chart.count(f"{cut:.1%}"), 2)
            else:
                actual = re.findall(r'<small>(\d+) tracts.*?width:([\d.]+)%.*?<b>([\d.,]+)', chart)
            self.assertEqual(actual, expected)
