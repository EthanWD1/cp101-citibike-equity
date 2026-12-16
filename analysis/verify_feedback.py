"""Cross-check the published sensitivity tables against independent tract and station records."""
import json

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from .config import PROCESSED, FIGURES, CRS
from .feedback import MATRIX_FIELDS
from .metrics import GROUPING


def verify_feedback(land):
    def read(name):
        return pd.read_csv(PROCESSED / (name + ".csv"), dtype={"station_id": str, "GEOID": str})

    def close(left, right):
        return np.allclose(left, right, equal_nan=True, rtol=1e-8, atol=1e-8)

    tracts = gpd.read_file(PROCESSED / "tract_metrics.gpkg").set_index("GEOID")
    eligible = tracts.loc[tracts.eligible].copy()
    stations = read("observed_stations").dropna(subset=["GEOID"]).set_index("station_id")
    daily = read("station_daily_departures")
    checks = {}
    checks["published_baseline_totals"] = (len(eligible), eligible.observed_stations.eq(0).sum(), tracts.departures.sum()) == (2231, 1335, 5284398)
    audit = read("missingness_by_date_category").set_index(["date", "member_casual"])
    rates = read("endpoint_missing_rates").set_index(["date", "member_casual"])
    counts = ["retained_starts", "missing_start_id", "missing_end_id"]
    checks["missing_counts_and_rate_denominators"] = (
        rates.loc[audit.index, counts].equals(audit[counts])
        and rates.loc["month", counts].drop(index="all").equals(audit[counts].groupby(level="member_casual").sum())
        and close(rates.loc[("month", "all"), counts], audit[counts].sum())
        and all(close(rates[f"missing_{end}_pct"], 100 * rates[f"missing_{end}_id"] / rates.retained_starts)
                for end in ["start", "end"]))
    missing_ok = []
    for row in read("income_availability").itertuples():
        area = eligible if row.scope == "NYC" else eligible[eligible.borough == row.scope]
        missing_ok.append((len(area), area.income.isna().sum(), area.income_moe.isna().sum(),
                           (area.income.notna() & area.income_moe.isna()).sum(),
                           (area.income_moe > area.income / 2).sum()) ==
                          (row.eligible, row.missing_income, row.unavailable_moe,
                           row.income_available_moe_unavailable, row.high_moe))
    checks["income_exclusions_by_borough"] = all(missing_ok)
    eligible["residents_per_km2"] = eligible.population / eligible.land_km2
    complete = eligible[MATRIX_FIELDS].dropna()
    sample = read("correlation_sample").set_index("GEOID")
    matrix = read("correlation_matrix").set_index("variable")
    figure = json.loads((FIGURES / "figure_data.json").read_text(encoding="utf-8"))["matrix"]
    expected = spearmanr(complete).statistic
    checks["matrix_common_sample_and_every_printed_coefficient"] = (
        sample.index.equals(complete.index) and close(sample, complete) and matrix.tracts.eq(len(complete)).all()
        and figure["variables"] == MATRIX_FIELDS and figure["tracts"] == len(complete)
        and close(matrix.loc[MATRIX_FIELDS, MATRIX_FIELDS], expected) and close(figure["rho"], expected))
    zero = land.loc[land.eligible & land.observed_stations.eq(0)].set_index("GEOID")
    points = gpd.GeoSeries(gpd.points_from_xy(stations.longitude, stations.latitude), index=stations.index, crs=4326).to_crs(CRS)
    dist = read("boundary_nearest_station").set_index("GEOID").loc[zero.index]
    boundary_ok = []
    for meters in [250, 500]:
        tract_positions, _ = points.sindex.query(zero.geometry, predicate="dwithin", distance=meters)
        hits = zero.index.isin(zero.index[tract_positions])
        boundary_ok.append(np.array_equal(dist[f"within_{meters}m"], hits))
        for row in read("boundary_proximity").to_dict("records"):
            area = dist if row["scope"] == "NYC" else dist.loc[dist.borough == row["scope"]]
            boundary_ok.append(len(area) == row["zero_station_tracts"] and area[f"within_{meters}m"].sum() == row[f"within_{meters}m"]
                               and close(row[f"within_{meters}m_pct"], 100 * area[f"within_{meters}m"].mean()))
    measured = zero.geometry.distance(points.loc[dist.station_id].set_axis(zero.index), align=False)
    # Longitude and latitude in the original station CSV have ten significant digits.
    # Reprojecting those rounded coordinates can shift a distance by less than 1 mm.
    # The inclusive radius flags above must still agree exactly for every tract.
    checks["land_distances_and_nested_radius_counts"] = (all(boundary_ok)
        and np.allclose(measured, dist.distance_m, atol=.001, rtol=0))
    activity = read("window_station_activity").set_index("station_id")
    selected = activity.index[activity["first"] & activity["last"]]
    counts_by_id = daily.groupby("station_id").departures.sum().reindex(activity.index, fill_value=0)
    subset = read("window_tract_usage").set_index("GEOID").loc[tracts.index]
    starts = daily[daily.station_id.isin(selected)].groupby("GEOID").departures.sum().reindex(tracts.index, fill_value=0)
    observed = stations.loc[selected].groupby("GEOID").size().reindex(tracts.index, fill_value=0)
    checks["both_windows_matched_stations_and_monthly_departures"] = (
        set(activity.index) == set(stations.index) and activity.index.is_unique
        and np.array_equal(activity.both_windows, activity.index.isin(selected))
        and close(activity.monthly_departures, counts_by_id)
        and close(subset.observed_stations, observed) and close(subset.departures, starts)
        and close(subset.departures_per_station, starts / observed.where(observed > 0)))
    scope_ok = []
    for row in read("window_summary").itertuples():
        area = tracts if row.sample == "baseline" else subset
        if row.scope != "NYC":
            area = area[area.borough == row.scope]
        res = area[area.eligible]
        scope_ok.append((len(area), len(res), area.observed_stations.sum(), res.observed_stations.sum(),
                         area.departures.sum(), res.departures.sum(), area.observed_stations.gt(0).sum(),
                         res.observed_stations.gt(0).sum()) ==
                        (row.all_tracts, row.eligible_tracts, row.observed_stations_all_tracts, row.observed_stations_eligible,
                         row.departures_all_tracts, row.departures_eligible, row.served_all_tracts, row.served_eligible_tracts))
    checks["both_windows_all_and_eligible_scope_totals"] = all(scope_ok)
    group_ok, corr_ok = [], []
    for prefix in ["income_sensitivity", "window_usage"]:
        for row in read(prefix + "_groups").itertuples():
            area = eligible if row.scope == "NYC" else eligible[eligible.borough == row.scope]
            if row.sample == "exclude_high_moe":
                area = area[~(area.income_moe > area.income / 2)]
            group = area[area[GROUPING[row.variable]] == row.quartile]
            usage = subset.loc[group.index, "departures_per_station"] if row.sample == "both_windows" else group.departures_per_station
            group_ok.append(len(group) == row.tracts and usage.count() == row.served_tracts
                            and close(usage.median(), row.departures_per_station_median))
            if prefix == "income_sensitivity":
                group_ok.append(close(row.zero_station_pct, 100 * group.observed_stations.eq(0).mean())
                                and close(row.stations_per_km2_median, group.stations_per_km2.median()))
        for row in read(prefix + "_correlations").itertuples():
            area = eligible if row.scope == "NYC" else eligible[eligible.borough == row.scope]
            if row.sample == "exclude_high_moe":
                area = area[~(area.income_moe > area.income / 2)]
            metric = subset.loc[area.index, row.metric] if row.sample == "both_windows" else area[row.metric]
            pair = pd.concat([area[row.variable], metric], axis=1).dropna()
            rho = pair.rank().corr().iloc[0, 1] if len(pair) >= 3 else np.nan
            corr_ok.append(len(pair) == row.tracts and close(rho, row.spearman_rho))
    checks["fixed_groups_counts_zero_shares_and_medians"] = all(group_ok)
    checks["sensitivity_correlations_and_sample_sizes"] = all(corr_ok)
    checks = {key: bool(value) for key, value in checks.items()}
    if not all(checks.values()):
        raise AssertionError([key for key in checks if not checks[key]])
    (PROCESSED / "feedback_verification.json").write_text(json.dumps(checks, indent=2) + "\n", encoding="utf-8")
    return checks
