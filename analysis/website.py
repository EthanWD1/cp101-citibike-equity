"""Build the offline charts and publish them beside the interactive maps."""
from hashlib import sha256
from pathlib import Path
import json
import shutil

import pandas as pd

from .config import FIGURES, PROCESSED
from .final_maps import build_maps
from .visualize import daily_summary

SITE = Path("docs")


def bar_chart(groups, variable, cuts):
    """Separate the outcome from each group's demographic thresholds and sample size."""
    income = variable == "income"
    subset = groups.loc[(groups.scope == "NYC") & (groups.variable == variable)].sort_values("quartile")
    if income:
        low, middle, high = [f"${cut/1000:.1f}k" for cut in cuts]
        title = "Median monthly departures per station"
        category, result = "Household income", "September departures per station"
        limits, ticks = 4500, [0, 1500, 3000, 4500]
        headers = ("Income (2024 dollars)", "Served tracts")
        labels = ["Lowest income", "Lower middle", "Upper middle", "Highest income"]
    else:
        low, middle, high = [f"{cut:.1%}" for cut in cuts]
        title = "Tracts without a Citi Bike station"
        category, result = "Share of car&#8209;free households", "Tracts without a station (%)"
        limits, ticks = 100, [0, 50, 100]
        headers = ("Households without a vehicle", "Tracts with no station")
        labels = ["Lowest share", "Lower middle", "Upper middle", "Highest share"]
    ranges = [f"≤ {low}", f">{low}–{middle}", f">{middle}–{high}", f"> {high}"]
    rows, table = [], []
    for label, interval, group in zip(labels, ranges, subset.itertuples(), strict=True):
        if income:
            value = group.departures_per_station_median
            display, sample = f"{value:,.0f}", str(group.served_tracts)
        else:
            value = group.zero_station_pct
            missing = group.tracts - group.served_tracts
            if abs(100 * missing / group.tracts - value) > 1e-6:
                raise ValueError("Station coverage does not match the tract counts")
            display, sample = f"{value:.1f}%", f"{missing} of {group.tracts}"
        if not 0 <= value <= limits:
            raise ValueError("Bar exceeds the fixed scale")
        rows.append(f'<div class="vrow"><span>{label}</span>'
                    f'<div class="track" aria-hidden="true"><div style="width:{100*value/limits:.4f}%"></div></div>'
                    f'<b>{display}</b></div>')
        table.append(f'<tr><th scope="row">{label}</th><td>{interval}</td><td>{sample}</td></tr>')
    scale = "".join(f'<span style="left:{100*t/limits:.6f}%">{t:,}{"" if income else "%"}</span>' for t in ticks)
    return (
        f'<div class="plot comparison"><h3>{title}</h3>'
        f'<div class="vrow vhead"><span>{category}</span><span>{result}</span></div>'
        + "".join(rows)
        + f'<div class="vrow vaxis" aria-hidden="true"><div class="ticks">{scale}</div></div>'
        '<details><summary>Group ranges and tract counts</summary>'
        f'<table><thead><tr><th scope="col">Group</th><th scope="col">{headers[0]}</th>'
        f'<th scope="col">{headers[1]}</th></tr></thead>'
        '<tbody>' + "".join(table) + '</tbody></table></details></div>'
    )


def line_chart(daily):
    """Precompute the time series, SVG geometry and text for every date in Python."""
    pivot, summary = daily_summary(daily)
    if pivot.max().max() > 180000:
        raise ValueError("Daily count exceeds the fixed scale")
    parts = []
    for day in pivot.index[pivot.index.day_of_week >= 5].day:
        parts.append(f'<rect x="{day-1}" width="1" height="180000" fill="#e9eff3"/>')
    labels = []
    for y in range(0, 180000, 40000):
        parts.append(f'<path d="M0 {180000-y}h30" stroke="#ccd6db"/>')
        tick = f"{y//1000}k" if y else "0"
        labels.append(f'<span class="yt" style="bottom:{y/1800}%">{tick}</span>')
    for day in (1, 8, 15, 22, 29):
        labels.append(f'<span class="xt" style="left:{(day-.5)/.3}%">{day}</span>')
    for rider in ["member", "casual"]:
        values = pivot[rider].tolist()
        coords = " ".join(f"{i+.5},{180000-n}" for i, n in enumerate(values))
        parts.append(f'<polyline class="{rider}" points="{coords}"/>')
        labels.append(f'<b class="direct {rider}" style="bottom:{values[-1]/1800}%">{rider.title()}</b>')
    records = []
    for date, row in pivot.iterrows():
        records.append(dict(date=date.strftime("%a, Sep %d"), member=int(row.member),
                            casual=int(row.casual), total=int(row.sum())))
    casual = summary["categories"]["casual"]
    template = Path("analysis/daily_template.html").read_text(encoding="utf-8")
    return (template.replace("%%PLOT%%", "".join(parts)).replace("%%LABELS%%", "".join(labels))
            .replace("%%DAYS%%", json.dumps(records, separators=(",", ":")))
            .replace("%%WEEKEND%%", f'{casual["weekend_daily_mean"]/1000:.1f}k')
            .replace("%%WEEKDAY%%", f'{casual["weekday_daily_mean"]/1000:.1f}k'))


def build_website():
    build_maps()
    SITE.mkdir(exist_ok=True)
    page = Path("analysis/report_template.html").read_text(encoding="utf-8")
    for name in ["coverage.html", "activity.html"]:
        shutil.copyfile(FIGURES / name, SITE / name)
        # Refresh both the embed and the standalone link when the map changes.
        version = sha256((SITE / name).read_bytes()).hexdigest()[:12]
        page = page.replace(f'"{name}"', f'"{name}?v={version}"')
    groups = pd.read_csv(PROCESSED / "quartile_comparisons.csv")
    cuts = json.loads((PROCESSED / "validation.json").read_text(encoding="utf-8"))["quartile_thresholds"]
    daily = pd.read_csv(PROCESSED / "station_daily_departures.csv", dtype={"GEOID": str})
    for field in ["no_vehicle_share", "income"]:
        page = page.replace("%%" + field + "%%", bar_chart(groups, field, cuts[field]))
    page = page.replace("%%daily%%", line_chart(daily))
    for name, label in [("coverage_by_vehicle", "Figure 2"), ("usage_by_income", "Figure 3"),
                        ("daily_departures", "Figure 5")]:
        start = page.rindex("<figure", 0, page.index(label + " ·"))
        figure = page[start:page.index("</figure>", start) + len("</figure>")]
        head = page.split("</head>")[0]
        (FIGURES / f"{name}.html").write_text(
            head + '</head><body><main style="max-width:850px;padding:30px 0">'
            + figure + "</main></body></html>\n", encoding="utf-8", newline="\n")
    (SITE / "index.html").write_text(page, encoding="utf-8", newline="\n")
    (SITE / ".nojekyll").touch()
    print("Published local report to docs/index.html")


if __name__ == "__main__":
    build_website()
