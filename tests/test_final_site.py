"""Compare the published map frames and the report charts with the project tables."""
from hashlib import sha256
import json
from pathlib import Path
import re
import unittest

import numpy as np
import pandas as pd
from pyproj import Transformer
from shapely.geometry import box

from analysis.final_maps import activity_grid, add_grid_shorelines

from analysis.config import FIGURES, PROCESSED, SCOPES


def read_map(name):
    source = (FIGURES / name).read_text(encoding="utf-8")
    assert source == (Path("docs") / name).read_text(encoding="utf-8")
    return json.loads(source.split("const data=", 1)[1].split(";\n", 1)[0])


class FinalSiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tracts = read_map("coverage.html")
        cls.points = read_map("activity.html")
        cls.daily = pd.read_csv(PROCESSED / "station_daily_departures.csv",
                                dtype={"station_id": str, "GEOID": str}).dropna(subset=["GEOID"])

    def test_map_links_track_published_files(self):
        report = Path("docs/index.html").read_text(encoding="utf-8")
        for name in ("coverage.html", "activity.html"):
            version = sha256((Path("docs") / name).read_bytes()).hexdigest()[:12]
            url = f"{name}?v={version}"
            self.assertIn(f'<iframe src="{url}"', report)
            self.assertIn(f'<a href="{url}"', report)

    def test_report_references_and_evidence(self):
        report = Path("docs/index.html").read_text(encoding="utf-8")
        self.assertNotIn("%%", report)
        for number in range(1, 6):
            self.assertEqual(report.count(f'id="figure-{number}"'), 1)
            self.assertIn(f"Figure {number}", report.split(f'id="figure-{number}"')[0])
        for anchor in re.findall(r'href="#([^"]+)"', report):
            self.assertIn(f'id="{anchor}"', report)
        repo = "https://github.com/EthanWD1/cp101-citibike-equity/"
        for link in re.findall(r'href="([^"]+)"', report):
            if link.startswith((repo + "blob/main/", repo + "tree/main/")):
                target = link.split("/main/", 1)[1].split("#", 1)[0]
                self.assertTrue(Path(target).exists(), link)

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
        positive = table.loc[table.eligible & (table.observed_stations > 0), "stations_per_km2"]
        # Recreate the map's four positive density classes independently of the SVG.
        groups = pd.qcut(positive, 4, labels=False) + 1
        for row in rows:
            tract = table.loc[row["geoid"]]
            self.assertEqual(row["eligible"], tract.eligible)
            self.assertEqual(row["count"], tract.observed_stations)
            if not row["eligible"]:
                self.assertEqual(row["classes"], [-1] * 3)
                continue
            self.assertEqual(row["classes"][0], groups.get(row["geoid"], 0))
            for i, field in enumerate(["income_quartile", "no_vehicle_quartile"], 1):
                group = tract[field]
                self.assertEqual(row["classes"][i], -1 if pd.isna(group) else int(group[1:]) - 1)

    def test_report_bars(self):
        page = Path("docs/index.html").read_text(encoding="utf-8")
        groups = pd.read_csv(PROCESSED / "quartile_comparisons.csv")
        self.assertEqual(page.count("<figure"), 5)
        for variable, file, value, count, limit, fmt in [
            ("income", "usage_by_income", "departures_per_station_median", "served_tracts", 4500, ",.0f"),
            ("no_vehicle_share", "coverage_by_vehicle", "zero_station_pct", "tracts", 100, ".1f"),
        ]:
            chart = (FIGURES / (file + ".html")).read_text(encoding="utf-8")
            self.assertIn(re.search(r"<figure.*?</figure>", chart, re.S)[0], page)
            subset = groups[(groups.scope == "NYC") & (groups.variable == variable)].sort_values("quartile")
            expected = [(str(r[count]), f"{100*r[value]/limit:.4f}", format(r[value], fmt))
                        for _, r in subset.iterrows()]
            bars = re.findall(r'width:([\d.]+)%"></div></div><b>([\d.,]+)%?</b>', chart)
            if variable == "no_vehicle_share":
                counts = re.findall(r'<td>(\d+) of (\d+)</td>', chart)
                actual = [(n, w, pct) for (_, n), (w, pct) in zip(counts, bars, strict=True)]
                self.assertEqual([int(missing) for missing, _ in counts],
                                 (subset.tracts - subset.served_tracts).tolist())
                self.assertEqual(chart.count('class="vrow"'), 4)
                self.assertIn('<details><summary>Group ranges and tract counts</summary>', chart)
                thresholds = json.loads((PROCESSED / "validation.json").read_text(encoding="utf-8"))["quartile_thresholds"]
                for cut in thresholds[variable]:
                    self.assertEqual(chart.count(f"{cut:.1%}"), 2)
            else:
                counts = re.findall(r'<td>(\d+)</td>', chart)
                actual = [(n, w, pct) for n, (w, pct) in zip(counts, bars, strict=True)]
                ticks = re.findall(r'<span style="left:([\d.]+)%">', chart)
                np.testing.assert_allclose(np.array(ticks, float), np.linspace(0, 100, 4), atol=1e-5)
            self.assertEqual(actual, expected)

    def test_daily_lines_reconcile_to_both_maps(self):
        chart = (FIGURES / "daily_departures.html").read_text(encoding="utf-8")
        page = Path("docs/index.html").read_text(encoding="utf-8")
        self.assertIn(re.search(r"<figure.*?</figure>", chart, re.S)[0], page)
        records = json.loads(chart.split("const days=", 1)[1].split(";", 1)[0])
        expected = self.daily.groupby(["date", "member_casual"]).departures.sum().unstack()
        self.assertEqual(len(records), 30)
        for category in ("member", "casual"):
            self.assertEqual([r[category] for r in records], expected[category].tolist())
            path = re.search(f'<polyline class="{category}" points="([^"]+)"', chart)[1]
            self.assertEqual([180000-int(v.split(",")[1]) for v in path.split()], expected[category].tolist())
        for data in (self.tracts, self.points):
            self.assertEqual([r["member"]+r["casual"] for r in records], data["totals"]["NYC"])
            self.assertEqual([r["total"] for r in records], data["totals"]["NYC"])
        self.assertEqual(chart.count("<rect "), 8)
        self.assertIn("41.9k", chart)
        self.assertIn("30.2k", chart)

    def test_grid_by_station_membership(self):
        stations = pd.read_csv(PROCESSED / "observed_stations.csv", dtype={"station_id": str}).dropna(subset=["GEOID"])
        x, y = Transformer.from_crs(4326, 32618, always_xy=True).transform(stations.longitude, stations.latitude)
        stations["east"], stations["north"] = x // 1000, y // 1000
        daily = self.daily.groupby(["station_id", "date"]).departures.sum().unstack(fill_value=0)
        for scope in SCOPES:
            cells = self.points["grid"][scope]
            subset = stations if scope == "NYC" else stations[stations.borough == scope]
            grouped = subset.groupby(["east", "north"])
            self.assertEqual(len(cells), len(grouped))
            seen = set()
            for cell in cells:
                u, v = cell["xy"]
                key = (562 + u/12.5, 4530 - v/12.5)
                self.assertNotIn(key, seen)
                seen.add(key)
                ids = grouped.get_group(key).station_id
                self.assertEqual(cell["stations"], len(ids))
                counts = daily.reindex(ids, fill_value=0).sum().to_numpy()
                self.assertEqual(cell["days"], counts.tolist())
                bins = sum((counts > cut).astype(int) for cut in (0, 100, 500, 1500, 3000))
                self.assertEqual(cell["bands"], bins.tolist())
            self.assertEqual(sum(c["stations"] for c in cells), len(subset))
        self.assertEqual(self.points["grid"]["Staten Island"], [])

    def test_cross_border_grid_and_inclusive_thresholds(self):
        points = pd.DataFrame({"x": [562000,562999,563000], "y": [4500000]*3})
        days = [[0, 100, 500, 1500, 3000, 3001], [1]*6, [0]*6]
        totals = {scope:[0]*6 for scope in SCOPES}
        totals.update(Bronx=days[0], Manhattan=days[1], NYC=[n+1 for n in days[0]])
        grids = activity_grid(points, ["Bronx","Manhattan","Bronx"], days, totals)
        self.assertEqual(grids["Bronx"][0]["bands"], list(range(6)))
        self.assertEqual(grids["NYC"][0]["bands"], [1,2,3,4,5,5])
        self.assertEqual(grids["NYC"][0]["stations"], 2)
        self.assertEqual(grids["NYC"][1]["bands"], [0]*6)
        self.assertEqual(grids["Manhattan"][0]["days"], [1]*6)

    def test_grid_excludes_river_and_unserved_bank(self):
        points = pd.DataFrame({"x": [562120, 562840, 562130], "y": [4500200, 4500200, 4501100]})
        counts = [[10, 0], [15, 0], [4, 1]]
        totals = {scope: [0, 0] for scope in SCOPES}
        totals.update(NYC=[29, 1], Manhattan=[14, 1], Queens=[15, 0])
        grid = activity_grid(points, ["Manhattan", "Queens", "Manhattan"], counts, totals)
        # A 200 m channel runs through both cells. Only one cell has stations on both banks.
        banks = {"Manhattan": box(562000, 4500000, 562400, 4502000),
                 "Queens": box(562600, 4500000, 563000, 4502000)}
        add_grid_shorelines(grid, banks)
        shared, single = grid["NYC"]
        self.assertEqual(shared["days"], [25, 0])
        self.assertEqual(shared["boroughs"], ["Manhattan", "Queens"])
        self.assertEqual(shared["path"], grid["Manhattan"][0]["path"] + grid["Queens"][0]["path"])
        self.assertEqual(shared["path"].count("M"), 2)
        self.assertEqual(single["path"], grid["Manhattan"][1]["path"])
        self.assertEqual(single["boroughs"], ["Manhattan"])
        for part in shared["path"].split("M")[1:]:
            xs = [float(pair.split(",")[0]) for pair in part.rstrip("Z").split()]
            self.assertTrue(max(xs) <= 5 or min(xs) >= 7.5)

    def test_published_grid_has_visible_land_in_every_cell(self):
        grids = self.points["grid"]
        pieces = {}
        for borough in SCOPES[1:]:
            for cell in grids[borough]:
                self.assertTrue(cell["path"].startswith("M"))
                pieces.setdefault(tuple(cell["xy"]), {})[borough] = cell["path"]
        for cell in grids["NYC"]:
            parts = pieces[tuple(cell["xy"])]
            self.assertEqual(cell["boroughs"], list(parts))
            self.assertEqual(cell["path"], "".join(parts.values()))

    def test_density_strips_count_all_unserved_tracts(self):
        records = json.loads((FIGURES / "figure_data.json").read_text(encoding="utf-8"))["scatter_panels"]
        for row in records:
            self.assertEqual(row["point_tracts"] + sum(row["zero_bins"]), row["correlation_tracts"])
            if row["metric"] == "stations_per_km2":
                self.assertEqual(sum(row["zero_bins"]), 1315 if row["variable"] == "income" else 1335)
