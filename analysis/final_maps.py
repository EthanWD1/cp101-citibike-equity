"""Build two self-contained vector maps from the verified September tables."""
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely import clip_by_rect, get_parts

from .config import CRS, FIGURES, PROCESSED, SCOPES
from .visualize import load_display_geography, quartile_labels

# Map coordinates use the same projected metres as the spatial join, north up.
def project(x, y):
    return round((x - 562000) / 80, 2), round((4531000 - y) / 80, 2)


def path_data(geometry):
    commands = []
    for polygon in get_parts(geometry):
        if polygon.geom_type != "Polygon" or polygon.is_empty:
            continue
        for ring in [polygon.exterior, *polygon.interiors]:
            coords = [project(x, y) for x, y in ring.coords]
            commands.append("M" + " ".join(f"{x},{y}" for x, y in coords[:-1]) + "Z")
    return "".join(commands)


def daily_counts(daily, key, ids):
    dates = pd.date_range("2025-09-01", periods=30).strftime("%Y-%m-%d")
    counts = daily.groupby([key, "date"]).departures.sum().unstack(fill_value=0)
    counts = counts.reindex(index=ids, columns=dates, fill_value=0)
    if counts.to_numpy().sum() != daily.departures.sum():
        raise ValueError("Map counts do not reconcile with the station ledger")
    return counts.to_numpy().tolist()


def class_index(value, cuts):
    if pd.isna(value):
        return -1
    return int(np.searchsorted(cuts, value, side="left"))


GRID_CUTS = [0, 100, 500, 1500, 3000]


def activity_grid(points, boroughs, counts, totals):
    """Aggregate stations into UTM kilometer squares, keeping cross-border cells separable."""
    matrix = np.asarray(counts, dtype=int)
    membership = pd.DataFrame({"east": np.floor(points.x / 1000).astype(int),
                               "north": np.floor(points.y / 1000).astype(int),
                               "borough": list(boroughs)})
    grids = {}
    for scope in SCOPES:
        subset = membership if scope == "NYC" else membership[membership.borough == scope]
        cells = []
        summed = np.zeros(matrix.shape[1], dtype=int)
        for (east, north), indices in subset.groupby(["east", "north"]).groups.items():
            days = matrix[indices].sum(axis=0)
            summed += days
            cells.append(dict(xy=project(east * 1000, (north + 1) * 1000),
                              stations=len(indices), days=days.tolist(),
                              bands=np.searchsorted(GRID_CUTS, days, side="left").tolist()))
        if not np.array_equal(summed, totals[scope]) or sum(c["stations"] for c in cells) != len(subset):
            raise ValueError(f"Grid mismatch for {scope}")
        grids[scope] = cells
    return grids


def add_grid_shorelines(grids, shorelines):
    """Clip only the drawing, keeping one total and click target per original cell."""
    city = {tuple(cell["xy"]): cell for cell in grids["NYC"]}
    for cell in city.values():
        cell["path"] = ""
        cell["boroughs"] = []
    for borough, land in shorelines.items():
        for cell in grids[borough]:
            # A cell origin is the NW corner, in exact multiples of 12.5 SVG units.
            x, y = cell["xy"]
            west, north = 562000 + 80*x, 4531000 - 80*y
            shape = clip_by_rect(land, west, north - 1000, west + 1000, north)
            cell["path"] = path_data(shape)
            if not cell["path"]:
                raise ValueError(f"Station cell without visible land in {borough} at {west}, {north}")
            # Avoid coloring the opposite bank if only this borough has stations.
            combined = city[(x, y)]
            combined["path"] += cell["path"]
            combined["boroughs"].append(borough)


def build_maps():
    tracts = gpd.read_file(PROCESSED / "tract_metrics.gpkg").to_crs(CRS)
    land, _ = load_display_geography(tracts)
    stations = pd.read_csv(PROCESSED / "observed_stations.csv", dtype={"station_id": str, "GEOID": str}).dropna(subset=["GEOID"])
    daily = pd.read_csv(PROCESSED / "station_daily_departures.csv", dtype={"station_id": str, "GEOID": str}).dropna(subset=["GEOID"])
    points = gpd.GeoSeries(gpd.points_from_xy(stations.longitude, stations.latitude), crs=4326).to_crs(CRS)
    density = tracts.loc[tracts.eligible & tracts.observed_stations.gt(0), "stations_per_km2"]
    thresholds = json.loads((PROCESSED / "validation.json").read_text(encoding="utf-8"))["quartile_thresholds"]
    cuts = [[0, *density.quantile([.25, .5, .75])], thresholds["income"], thresholds["no_vehicle_share"]]
    # Use the exact breaks for classification and round only the legend text.
    a, b, c = cuts[0][1:]
    legends = [["0", f">0 to {a:.1f}", f"{a:.1f}–{b:.1f}", f"{b:.1f}–{c:.1f}", f"Over {c:.1f}"]]
    for field in ("income", "no_vehicle_share"):
        legends.append([label.split("  ")[1] for label in quartile_labels(field, thresholds)])
    legends.append(["0", "1–50", "51–200", "201–500", ">500"])
    totals = dict(zip(SCOPES[1:], daily_counts(daily, "borough", SCOPES[1:]), strict=True))
    totals["NYC"] = np.sum(list(totals.values()), axis=0).tolist()
    outlines = []
    shorelines = {}
    bounds = {}
    for name in SCOPES:
        area = land if name == "NYC" else land[land.borough == name]
        west, south, east, north = area.total_bounds
        bounds[name] = [*project(west, north), round((east-west)/80, 2), round((north-south)/80, 2)]
        if name != "NYC":
            boundary = area.geometry.union_all()
            shorelines[name] = boundary.simplify(18)
            outlines.append(f'<path d="{path_data(boundary.simplify(35))}"/>')
    fields = ["stations_per_km2", "income", "no_vehicle_share"]
    shapes, details = [], []
    for i, row in enumerate(land.itertuples()):
        path = path_data(row.geometry.simplify(18))
        if row.eligible and not path:
            raise ValueError(f"Missing tract shape {row.GEOID}")
        shapes.append(f'<path data-i="{i}" d="{path}"/>')
        classes = [class_index(getattr(row, field), breaks) if row.eligible else -1
                   for field, breaks in zip(fields, cuts)]
        details.append(dict(name=f"{row.borough} · Tract {row.NAME}", borough=row.borough,
                            geoid=row.GEOID, eligible=bool(row.eligible), classes=classes,
                            count=row.observed_stations, density=f"{row.stations_per_km2:.1f}" if row.eligible else "N/A",
                            income="Unavailable" if pd.isna(row.income) else f"${row.income:,.0f}" + ("+" if row.income_censored else ""),
                            vehicle=f"{row.no_vehicle_share:.1%}" if row.eligible else "N/A"))
    place = tracts.set_index("GEOID").NAME
    station_rows = [dict(name=f"{r.borough} · Station {r.station_id}", borough=r.borough,
                         tract=place[r.GEOID], xy=project(point.x, point.y))
                    for r, point in zip(stations.itertuples(), points)]
    template = Path("analysis/map_template.html").read_text(encoding="utf-8")
    for kind, rows, key, ids in [("coverage", details, "GEOID", land.GEOID),
                                 ("activity", station_rows, "station_id", stations.station_id)]:
        counts = daily_counts(daily, key, ids)
        config = dict(kind=kind, rows=rows, bounds=bounds, legends=legends, totals=totals)
        if kind == "activity":
            config["grid"] = activity_grid(points, stations.borough, counts, totals)
            add_grid_shorelines(config["grid"], shorelines)
            config["gridLabels"] = ["0 starts", "1–100", "101–500", "501–1,500", "1,501–3,000", "Over 3,000"]
            # Circle areas are proportional to departures at every zoom level.
            max_count = max(1000, np.max(counts))
            config["radii"] = (np.sqrt(np.arange(max_count + 1)) * .18).round(5).tolist()
        else:
            daily_classes = np.searchsorted([0, 50, 200, 500], counts, side="left")
        for i, (row, values) in enumerate(zip(rows, counts, strict=True)):
            row["days"] = values
            if kind == "coverage":
                row["bands"] = daily_classes[i].tolist()
        borders = outlines
        if kind == "activity":
            borders = [f'<path d="{path_data(shape)}"/>' for shape in shorelines.values()]
        content = template.replace("%%LAND%%", "".join(shapes)).replace("%%OUTLINES%%", "".join(borders))
        content = content.replace("%%CONFIG%%", json.dumps(config, separators=(",", ":"), allow_nan=False))
        (FIGURES / f"{kind}.html").write_text(content, encoding="utf-8", newline="\n")
    print(f"Built maps for {len(details):,} tracts and {len(station_rows):,} stations over 30 days.")


if __name__ == "__main__":
    build_maps()
