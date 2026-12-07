import unittest

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import Point, box

from analysis.feedback import boundary_proximity, income_availability, matrix_sample, missing_id_rates, restrict_station_activity
from analysis.trips import clean_chunk, record_window_presence, RideDeduplicator
from test_analysis import trip


class FeedbackTests(unittest.TestCase):
    def test_midnight_events_use_endpoint_date_and_exclude_october(self):
        rows = [trip("A", started_at="2025-09-07 23:59", ended_at="2025-09-08 00:03", start_station_id="first", end_station_id="middle"),
                trip("B", started_at="2025-09-23 23:59", ended_at="2025-09-24 00:10", start_station_id="middle", end_station_id="last"),
                trip("C", started_at="2025-09-30 23:59", ended_at="2025-10-01 00:10", start_station_id="last", end_station_id="oct"),
                trip("D", start_station_id="", end_station_id="bad", ended_at="invalid")]
        dedup = RideDeduplicator()
        self.addCleanup(dedup.close)
        frame, _ = clean_chunk(pd.DataFrame(rows), dedup)
        periods = {"first": set(), "last": set()}
        for side in ["start", "end"]:
            record_window_presence(frame, side, periods)
        self.assertEqual(periods, {"first": {"first"}, "last": {"last"}})

    def test_land_edge_thresholds_are_inclusive_and_ties_count_once(self):
        land = gpd.GeoDataFrame({"GEOID": ["a", "b"], "eligible": True, "observed_stations": 0,
                                 "borough": "Queens"}, geometry=[box(0, 0, 10, 10), box(760, 0, 770, 10)], crs=32618)
        stations = gpd.GeoDataFrame({"station_id": ["2", "1", "out"], "GEOID": ["c", "d", None]},
                                    geometry=[Point(260, 4), Point(260, 5), Point(0, 0)], crs=32618)
        detail, summary = boundary_proximity(land, stations)
        self.assertEqual(detail.station_id.tolist(), ["1", "1"])
        self.assertEqual(detail.distance_m.tolist(), [250, 500])
        self.assertEqual(summary.iloc[0][["within_250m", "within_500m"]].tolist(), [1, 2])

    def test_activity_keeps_end_only_station_and_counts_all_month_departures(self):
        tracts = pd.DataFrame({"GEOID": ["a", "b"], "land_km2": 1, "population": 100})
        stations = pd.DataFrame({"station_id": ["11", "12", "13"], "GEOID": ["a", "a", "b"], "borough": "Queens"})
        daily = pd.DataFrame({"station_id": ["11", "13"], "date": "2025-09-15", "departures": [10, 70]})
        _, result = restrict_station_activity(tracts, stations, daily, {"first": ["11", "12", "13"], "last": ["11", "12"]})
        self.assertEqual(result.departures.tolist(), [10, 0])
        self.assertEqual(result.observed_stations.tolist(), [2, 0])
        self.assertEqual(result.departures_per_station.iloc[0], 5)
        self.assertTrue(np.isnan(result.departures_per_station.iloc[1]))

    def test_monthly_rates_use_trip_denominators(self):
        audit = pd.DataFrame({"date": ["1", "2"], "member_casual": "casual", "retained_starts": [10, 90],
                              "missing_start_id": [1, 0], "missing_end_id": [1, 2]})
        row = missing_id_rates(audit).iloc[-1]
        self.assertEqual((row.retained_starts, row.missing_start_pct, row.missing_end_pct), (100, 1, 3))

    def test_missing_income_and_unknown_moe_are_distinct(self):
        tracts = pd.DataFrame({"GEOID": ["a", "b", "c", "d"], "eligible": True, "borough": "Queens",
                               "income": [np.nan, 250000, 90000, 80], "income_moe": [np.nan, np.nan, 45001, 40],
                               "income_imprecise": [False, False, True, False], "no_vehicle_share": [0, 0, np.nan, .2],
                               "population": 10, "land_km2": 2, "stations_per_km2": 0, "stations_per_10000": 0})
        summary = income_availability(tracts).iloc[0]
        self.assertEqual((summary.missing_income, summary.income_available_moe_unavailable, summary.high_moe), (1, 1, 1))
        self.assertEqual(matrix_sample(tracts).GEOID.tolist(), ["b", "d"])
