"""Publish the verified maps and citywide quartile charts as a static report."""
from pathlib import Path
import json
import shutil

import pandas as pd

from .config import FIGURES, PROCESSED
from .final_maps import build_maps

SITE = Path("docs")


def bar_chart(groups, variable, cuts):
    income = variable == "income"
    field = "departures_per_station_median" if income else "zero_station_pct"
    size = "served_tracts" if income else "tracts"
    limit = 4500 if income else 100
    axis = "Median departures per station" if income else "Tracts without an observed station"
    label = "Median household income (2024 dollars)" if income else "Households without a vehicle"
    breaks = [f"${v/1000:.1f}k" if income else f"{100*v:.1f}%" for v in cuts]
    ranges = ["≤ " + breaks[0], breaks[0] + "–" + breaks[1], breaks[1] + "–" + breaks[2], "> " + breaks[2]]
    subset = groups.loc[(groups.scope == "NYC") & (groups.variable == variable)].sort_values("quartile")
    rows = []
    for group, (_, record) in zip(ranges, subset.iterrows(), strict=True):
        value = record[field]
        if not 0 <= value <= limit:
            raise ValueError("Chart exceeds the fixed scale")
        number = f"{value:,.0f}" if income else f"{value:.1f}%"
        rows.append(f'<div class="row"><div>{group}<small>{record[size]:,} tracts</small></div>'
                    f'<div class="track"><div style="width:{100*value/limit:.4f}%"></div></div><b>{number}</b></div>')
    ticks = ["0", "1,500", "3,000", "4,500"] if income else ["0%", "25%", "50%", "75%", "100%"]
    scale = "".join(f"<span>{tick}</span>" for tick in ticks)
    return (f'<div class="plot"><h3>{axis}</h3><div class="sub">{label}</div>'
            + "".join(rows) + f'<div class="row"><div></div><div class="ticks">{scale}</div></div></div>')


def build_website():
    build_maps()
    SITE.mkdir(exist_ok=True)
    for name in ["coverage.html", "activity.html"]:
        shutil.copyfile(FIGURES / name, SITE / name)
    groups = pd.read_csv(PROCESSED / "quartile_comparisons.csv")
    cuts = json.loads((PROCESSED / "validation.json").read_text())["quartile_thresholds"]
    page = Path("analysis/report_template.html").read_text()
    for field in ["no_vehicle_share", "income"]:
        page = page.replace("%%" + field + "%%", bar_chart(groups, field, cuts[field]))
    # Keep the two charts available alongside the standalone maps offline.
    for name, label in [("coverage_by_vehicle", "Figure 2"), ("usage_by_income", "Figure 3")]:
        start = page.rindex("<figure", 0, page.index(label + " ·"))
        figure = page[start:page.index("</figure>", start) + len("</figure>")]
        head = page.split("</head>")[0]
        (FIGURES / f"{name}.html").write_text(
            head + '</head><body><main style="max-width:700px;padding:30px 0">'
            + figure + "</main></body></html>\n")
    (SITE / "index.html").write_text(page)
    (SITE / ".nojekyll").touch()
    print("Published local report to docs/index.html")


if __name__ == "__main__":
    build_website()
