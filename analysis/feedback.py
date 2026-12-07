"""Missingness, common-sample ranks and three tract-level sensitivity checks."""
import geopandas as gpd
import pandas as pd

from .config import CRS, SCOPES
from .metrics import summarize_tracts

MATRIX_FIELDS = ["income", "no_vehicle_share", "residents_per_km2",
                 "stations_per_km2", "stations_per_10000"]


def scopes(frame):
    for scope in SCOPES:
        yield scope, frame if scope == "NYC" else frame.loc[frame.borough.eq(scope)]


def missing_id_rates(audit):
    cols = ["retained_starts", "missing_start_id", "missing_end_id"]
    monthly = audit.groupby("member_casual", as_index=False)[cols].sum().assign(date="month")
    total = monthly[cols].sum().to_frame().T.assign(date="month", member_casual="all")
    result = pd.concat([audit[["date", "member_casual", *cols]], monthly, total], ignore_index=True)
    for side in ["start", "end"]:
        result[f"missing_{side}_pct"] = 100 * result[f"missing_{side}_id"] / result.retained_starts
    return result


def income_availability(tracts):
    rows = []
    for scope, area in scopes(tracts.loc[tracts.eligible]):
        missing = area.income.isna()
        rows.append(dict(scope=scope, eligible=len(area), missing_income=missing.sum(),
                         missing_income_pct=100 * missing.mean(), income_available=(~missing).sum(),
                         high_moe=area.income_imprecise.sum(), unavailable_moe=area.income_moe.isna().sum(),
                         income_available_moe_unavailable=(~missing & area.income_moe.isna()).sum()))
    return pd.DataFrame(rows)


def matrix_sample(tracts):
    eligible = tracts.loc[tracts.eligible].copy()
    eligible["residents_per_km2"] = eligible.population / eligible.land_km2
    return eligible[["GEOID", *MATRIX_FIELDS]].dropna()


def boundary_proximity(land, stations):
    zero = land.loc[land.eligible & land.observed_stations.eq(0), ["GEOID", "borough", "geometry"]].to_crs(CRS)
    points = stations.loc[stations.GEOID.notna(), ["station_id", "geometry"]].to_crs(CRS)
    joined = gpd.sjoin_nearest(zero, points, how="left", distance_col="distance_m")
    nearest = joined.sort_values(["GEOID", "station_id"]).drop_duplicates("GEOID")
    distances = pd.DataFrame(nearest[["GEOID", "borough", "station_id", "distance_m"]]).copy()
    if distances.distance_m.isna().any() or len(distances) != len(zero):
        raise ValueError("Every eligible zero-station tract needs a nearest assigned NYC station")
    for meters in [250, 500]:
        distances[f"within_{meters}m"] = distances.distance_m.le(meters)
    rows = []
    for scope, subset in scopes(distances):
        row = dict(scope=scope, zero_station_tracts=len(subset))
        for meters in [250, 500]:
            within = subset[f"within_{meters}m"]
            row.update({f"within_{meters}m": within.sum(), f"within_{meters}m_pct": 100 * within.mean()})
        rows.append(row)
    return distances, pd.DataFrame(rows)


def restrict_station_activity(tracts, stations, daily, presence):
    assigned = stations.loc[stations.GEOID.notna(), ["station_id", "GEOID", "borough"]].copy()
    for period in ["first", "last"]:
        assigned[period] = assigned.station_id.isin(presence[period])
    assigned["both_windows"] = assigned["first"] & assigned["last"]
    assigned["monthly_departures"] = assigned.station_id.map(daily.groupby("station_id").departures.sum()).fillna(0).astype(int)
    both = assigned.loc[assigned.both_windows].groupby("GEOID")
    subset = tracts.copy()
    subset["observed_stations"] = subset.GEOID.map(both.size()).fillna(0).astype(int)
    subset["departures"] = subset.GEOID.map(both.monthly_departures.sum()).fillna(0).astype(int)
    subset["departures_per_station"] = subset.departures / subset.observed_stations.where(subset.observed_stations.gt(0))
    subset["stations_per_km2"] = subset.observed_stations / subset.land_km2.where(subset.land_km2.gt(0))
    subset["stations_per_10000"] = 10000 * subset.observed_stations / subset.population.where(subset.population.gt(0))
    return assigned, subset


def feedback_tables(tracts, land, stations, daily, missingness, presence, comparisons, correlations, boroughs):
    sample = matrix_sample(tracts)
    matrix = sample[MATRIX_FIELDS].corr(method="spearman").rename_axis("variable").reset_index()
    distances, proximity = boundary_proximity(land, stations)
    restricted = tracts.assign(eligible=tracts.eligible & ~tracts.income_imprecise)
    moe_groups, moe_corr, _ = summarize_tracts(restricted)
    assigned, active = restrict_station_activity(tracts, stations, daily, presence)
    active_groups, active_corr, active_boroughs = summarize_tracts(active)

    def scenarios(baseline, filtered, name):
        return pd.concat([baseline.assign(sample="baseline"), filtered.assign(sample=name)], ignore_index=True)

    income_group = scenarios(comparisons, moe_groups, "exclude_high_moe").query("variable == 'income'")
    income_corr = scenarios(correlations, moe_corr, "exclude_high_moe").query("variable == 'income'")
    activity = scenarios(comparisons, active_groups, "both_windows")
    by_scope = scenarios(boroughs, active_boroughs, "both_windows").copy()
    by_scope["served_eligible_tracts"] = by_scope.eligible_tracts - by_scope.zero_station_tracts
    by_scope["served_all_tracts"] = [int((area.observed_stations > 0).sum())
                                      for frame in (tracts, active) for _, area in scopes(frame)]
    active_fields = ["GEOID", "borough", "eligible", "observed_stations", "departures", "departures_per_station"]
    return {"endpoint_missing_rates": missing_id_rates(missingness), "income_availability": income_availability(tracts),
            "correlation_sample": sample, "correlation_matrix": matrix.assign(tracts=len(sample)),
            "boundary_nearest_station": distances, "boundary_proximity": proximity,
            "income_sensitivity_groups": income_group, "income_sensitivity_correlations": income_corr,
            "window_station_activity": assigned, "window_tract_usage": active[active_fields],
            "window_summary": by_scope, "window_usage_groups": activity[["sample", "scope", "variable", "quartile",
                   "tracts", "served_tracts", "departures_per_station_median"]],
            "window_usage_correlations": scenarios(correlations, active_corr, "both_windows").query("metric == 'departures_per_station'")}
