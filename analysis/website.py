"""Publish the verified maps and citywide quartile charts as a static report."""
from pathlib import Path
import json
import shutil

import pandas as pd

from .config import FIGURES, PROCESSED
from .final_maps import build_maps

SITE = Path("docs")


def vehicle_chart(subset, cuts):
    """Show one percentage per bar. Keep group cutoffs and denominators in a table."""
    low, middle, high = [f"{cut:.1%}" for cut in cuts]
    ranges = [f"≤ {low}", f">{low}–{middle}", f">{middle}–{high}", f"> {high}"]
    labels = ["Lowest share", "Lower middle", "Upper middle", "Highest share"]
    rows, table = [], []
    for label, interval, group in zip(labels, ranges, subset.itertuples(), strict=True):
        missing = group.tracts - group.served_tracts
        percent = group.zero_station_pct
        if not 0 <= percent <= 100 or abs(100 * missing / group.tracts - percent) > 1e-6:
            raise ValueError("Station coverage does not match the tract counts")
        rows.append(f'<div class="vrow"><span>{label}</span>'
                    f'<div class="track" aria-hidden="true"><div style="width:{percent:.4f}%"></div></div>'
                    f'<b>{percent:.1f}%</b></div>')
        table.append(f'<tr><th scope="row">{label}</th><td>{interval}</td>'
                     f'<td>{missing} of {group.tracts}</td></tr>')
    return (
        '<div class="plot vehicle"><h3>Citi Bike coverage by vehicle availability</h3>'
        '<div class="vrow vhead"><span>Share of car&#8209;free households</span>'
        '<span>Tracts without a station (%)</span></div>'
        + "".join(rows)
        + '<div class="vrow vaxis" aria-hidden="true"><div class="ticks">'
        '<span>0%</span><span>50%</span><span>100%</span></div></div>'
        '<details><summary>Group ranges and tract counts</summary>'
        '<table><thead><tr><th scope="col">Group</th><th scope="col">Households without a vehicle</th>'
        '<th scope="col">Tracts with no station</th></tr></thead>'
        '<tbody>' + "".join(table) + '</tbody></table></details></div>'
    )


def bar_chart(groups, variable, cuts):
    subset = groups.loc[(groups.scope == "NYC") & (groups.variable == variable)].sort_values("quartile")
    if variable == "no_vehicle_share":
        return vehicle_chart(subset, cuts)
    limit = 4500
    axis = "Median departures per station"
    label = "Median household income (2024 dollars)"
    breaks = [f"${v/1000:.1f}k" for v in cuts]
    ranges = ["≤ " + breaks[0], breaks[0] + "–" + breaks[1], breaks[1] + "–" + breaks[2], "> " + breaks[2]]
    rows = []
    for group, (_, record) in zip(ranges, subset.iterrows(), strict=True):
        value = record.departures_per_station_median
        if not 0 <= value <= limit:
            raise ValueError("Chart exceeds the fixed scale")
        number = f"{value:,.0f}"
        rows.append(f'<div class="row"><div>{group}<small>{record.served_tracts:,} tracts</small></div>'
                    f'<div class="track"><div style="width:{100*value/limit:.4f}%"></div></div><b>{number}</b></div>')
    ticks = ["0", "1,500", "3,000", "4,500"]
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
