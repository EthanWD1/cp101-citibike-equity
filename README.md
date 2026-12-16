# Where does Citi Bike reach? Station density and neighborhood mobility in New York City

**Group 29 (PAIR) · Track B · Timothy Phan and Ethan Deng · UC Berkeley CYPLAN 101**

**[Read the final report on GitHub Pages](https://ethanwd1.github.io/cp101-citibike-equity/)** · [Tract explorer](https://ethanwd1.github.io/cp101-citibike-equity/coverage.html) · [Station departures](https://ethanwd1.github.io/cp101-citibike-equity/activity.html)

How did observed Citi Bike station density and usage vary with median household income and the share of households without a vehicle across New York City census tracts in September 2025, citywide and within each borough?

The study covers all five boroughs and all six files in the September archive. Of 2,231 residential tracts, 1,335 had no observed station. The share of households without a vehicle was more closely associated with station density than income was. Among tracts with stations and income estimates, median monthly departures per station ranged from 496 in the lowest income group to 4,068 in the highest. These are neighborhood associations. We cannot identify rider incomes or explain why any specific individual rode.

## Run the final project

From the extracted submission root or repository root, use Python 3.13 (tested on 3.13.12).

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

On Windows use `.venv\Scripts\activate`. Allow about 5 GB of free space. The submission ZIP contains all ten original inputs. After installing dependencies the analysis runs offline. A GitHub clone uses `curl` to fetch the two large missing files, the September trip ZIP and national B08201 vehicle table. [Source URLs and SHA-256 hashes](data/raw/sources.json) are included. No API key is needed.

Open **[docs/index.html](docs/index.html)** in a browser. Both maps work locally without an external tile service. Select **Daily departures** on the tract map to play the month. On either map, filter by borough, zoom, drag and select a feature. Daily map totals include all matched stations in the selected geography. The other tract layers and both bar charts use residential comparisons. The website numbers figures 1–5 independently of the supporting midterm figures.

- `main.py` verifies inputs and runs `analysis/pipeline.py` to regenerate the cleaning ledger, spatial join, tract analysis, robustness checks, 29 CSVs, one GeoPackage and seven supporting PNGs. Allow a few minutes for this step.
- `analysis/final_maps.py` projects and simplifies the display geometries, generates the SVG paths, daily counts, circle sizes, classes and legends in Python. The inline browser controls in `analysis/map_template.html` display the precomputed values. Display simplification uses 18 m for tracts and Figure 4 shorelines and 35 m for Figure 1 borough outlines. Station assignments and land areas stay unchanged.
- `analysis/website.py` generates two bar charts from `quartile_comparisons.csv` and the daily line chart from `station_daily_departures.csv`, then assembles the report from `analysis/report_template.html`. The self-contained HTML figures are also in `visualizations/`. After a text-only edit run `python -m analysis.website`. GitHub Pages publishes `main` from `/docs`.
- To check the work, install `requirements-dev.txt` and run `python -m unittest discover -s tests -v`. To rebuild the submission after running the analysis use `python -m analysis.package_submission --final`. This creates **Group_29_TrackB_final.zip** with the README, root entry point, all inputs, generated outputs, website, tests, earlier work and a SHA-256 manifest. Credentials, environments and caches are excluded.

## Reading the final figures

1. **Tract explorer**. Select station density, household income, vehicle availability or daily departures. The legend and geographic totals follow the selection. Positive densities use citywide quartiles. The time slider uses the same count bands on every date.
2. **Vehicle availability**. Each bar shows the fraction of residential tracts in a citywide vehicle group with no observed station. Expand the table for counts and household share ranges.
3. **Monthly usage**. The blue bars show medians across served tracts with income estimates. The table reports the number of contributing tracts in each income group.
4. **Daily activity**. The citywide view uses 1 km squares to avoid hiding stations behind one another. Shading stops at the shoreline. If a square crosses a river, its visible pieces share one total. Light gray marks a cell with stations but no starts on the chosen day. Dark land has no observed station in the selection. Select a cell to zoom into the stations. Auto switches at 36 screen pixels per kilometer. Grid and Stations override the automatic view. Circle area represents departures, and the symbol legend adjusts with zoom. Compare dates at a fixed zoom. The map's bracket keys inspect features, Enter opens a selected square, arrow keys pan, + and − zoom, and Escape resets the extent.
5. **Daily trends**. Hover, tap or use the left and right arrows on the line chart for daily totals by rider type. This chart always shows the full city. Shading identifies weekends.

All five exports in `visualizations/` open offline. See [methods and denominators](docs/data_dictionary.md#final-website-figures) and [final project checks](docs/final_checks.md).

## Supporting analysis and earlier deliverables

- [Midterm report](Group_PAIR_midterm.pdf)
- [Executed analysis notebook](notebooks/midterm_analysis.ipynb)
- [Early findings](docs/early_results.md)
- [Reviewer feedback, measured results, and verification](docs/feedback_review.md)
- [Cleaning counts and validation](docs/cleaning_audit.md)
- [Historical midterm verification](docs/verification.md)
- [Data definitions and methodological decisions](docs/data_dictionary.md)
- [Figures and captions](visualizations/)
- [Original team proposal](docs/Group_PAIR_proposal.pdf)

## Optional midterm commands

Tested with **Python 3.13.12**. Create an isolated environment from the project root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

On Windows, activate with `.venv\Scripts\activate` instead. The download command needs `curl` on PATH. No Census API key is needed.

```bash
python -m analysis.download_data
python -m analysis.pipeline
```

The first command downloads the original trip ZIP (1,032,411,368 bytes), New York tract ZIP, three national ACS table files, and five small NYC county water ZIPs. It records URLs, UTC retrieval timestamps, sizes, and SHA-256 checksums in `data/raw/sources.json`. Rerunning verifies existing sources instead of downloading them again. A changed checksum is an error that must be investigated.

The second command verifies inputs, processes all trips in chunks, regenerates processed data, makes all seven figures, and builds the PDF from the editable Markdown report. **It does not need internet access.** The Gradescope ZIP already includes all raw inputs, so skip acquisition when running that copy. Allow about 5 GB free disk space for inputs, the SQLite deduplication index, outputs, and packaging. Download time depends on the connection; analysis timing for the tested machine is recorded in `data/processed/validation.json`. Chunk size defaults to 200,000; lower it with `--chunk-size 50000` if necessary.

For an interactive notebook, select this environment's Python kernel and run **Kernel → Restart & Run All**. The notebook works from the root or `notebooks/`, calls the same reusable functions, and regenerates the analysis rather than depending on stale outputs. To execute it automatically in a new kernel with external network connections disabled:

```bash
python -m analysis.execute_notebook
```

For numerical, spatial, and Markdown-to-PDF checks (including PDF inspection dependencies):

```bash
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

To revise figures without reprocessing trips, regenerate them from existing processed tables and reconcile all plotted summaries:

```bash
python -m analysis.visualize
python -m analysis.verify_figures
python -m analysis.report
```

The full pipeline and notebook perform the same figure checks automatically. Run the full notebook after finalizing figure changes so its embedded images remain current.

The repository uses relative project paths. The original proposal is preserved. The notebook and PDF document the earlier midterm stage. Use the root entry point above to regenerate the final website.

## Editing the historical midterm PDF

Edit **`docs/report_source.md`**, save it, then run from the project root:

```bash
.venv/bin/python -m analysis.report
```

This compiles `Group_PAIR_midterm.pdf` without rerunning trip processing or overwriting your Markdown. The pipeline also reads this same Markdown file and preserves your edits. Keep the three `#` page titles and the `<!-- table: ... -->` markers; the latter insert the current cleaning and borough tables. Image paths are relative to the Markdown file. You can use paragraphs, `##` headings, bold, italics, links, and simple bullet/numbered lists. The short editing comment at the top is omitted from the PDF.

The compiler checks the three-page limit. If a page is too long, it identifies that page and keeps the previous PDF so you can shorten the text and try again. Tables load the latest processed data, but numbers you write in the narrative remain editable text: check them against the results if you change the data or analysis. `docs/early_results.md` remains a separately generated notebook summary; editing the report does not rewrite notebook commentary.

For the historical midterm archive only, run

```bash
.venv/bin/python -m analysis.package_submission
```

## Source data

| Dataset | Coverage / granularity | Type and format | Official source / terms |
|---|---|---|---|
| Citi Bike trip histories | September 2025 starts; individual trips; stations assigned spatially to NYC | Tabular CSVs in original ZIP | [System data](https://citibikenyc.com/system-data), [archive](https://s3.amazonaws.com/tripdata/202509-citibike-tripdata.zip), [NYCBS data policy](https://citibikenyc.com/data-sharing-policy) |
| ACS five-year detailed tables | 2020–2024; NYC census tracts selected from national files | Pipe-delimited text, estimates and margins of error | [Summary file documentation](https://www.census.gov/programs-surveys/acs/data/summary-file.2024.html), [official files](https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/data/5YRData/) |
| TIGER/Line tracts | 2024 New York, filtered to Bronx, Kings, New York, Queens, Richmond counties | Polygon shapefile in ZIP | [Original tract ZIP](https://www2.census.gov/geo/tiger/TIGER2024/TRACT/tl_2024_36_tract.zip) |
| TIGER/Line Area Hydrography | 2024 water polygons for the five NYC counties; shoreline map and land-to-station distances | Five polygon shapefile ZIPs, 355 KB total | [Official Area Hydrography directory](https://www2.census.gov/geo/tiger/TIGER2024/AREAWATER/) |

Census-produced data are generally not copyrighted in the United States; see the [Census data policy](https://www2.census.gov/foia/ds_policies/ds027.pdf). Citi Bike data retain their source terms. The original trip archive is included as source material in the noncommercial course submission, not published here as a standalone dataset. Download it from the provider to reproduce a GitHub clone. No rider identification is attempted.

## Analysis decisions

1. Deduplicate ride IDs across chunks and files with a disk-backed SQLite index. Keep the first row in sorted CSV-name and original row order, then filter start timestamps to September. Missing/invalid start times and missing ride IDs are excluded with counts. Missing destinations do not remove valid departures.
2. Identify stations from valid start and end endpoint coordinates, preserving IDs as strings. Choose each ID's most frequent exact coordinate pair; break ties by ascending latitude, then longitude. Flag IDs whose coordinates extend more than 100 m from that location. The raw observations and flags remain available for review.
3. Project to WGS 84 / UTM zone 18N (**EPSG:32618**, meters). Spatially intersect station points with NYC tracts. Exact shared-boundary ties go to the first GEOID and are flagged; unmatched points are not snapped. Departures inherit the start station's assigned tract, counting interborough trips once.
4. Merge ACS using eleven-digit GEOIDs. Use B19013_001E for median income, B08201_002E / B08201_001E for no-vehicle household share, and B01003_001E for population. Summary-file names use E001/M001 rather than the API's 001E/001M ordering. Retain raw tokens, estimate/MOE annotations, and censored-income flags.
5. Compare all eligible residential tracts with positive households, population, and land area. Count zero observed stations as zero coverage; usage stays undefined without stations. Keep ineligible tracts in the spatial output and map with a separate symbol. Tracts missing one grouping variable remain in other comparisons.
6. Use fixed citywide 25th/50th/75th percentile cutpoints within every borough. Equal values are not split to force equal-sized groups. Report tract counts, zero-station percentages, density distributions, usage medians, and descriptive Spearman correlations. Each tract receives equal weight. Empty/constant groups have undefined correlations.

Area normalization uses **TIGER ALAND / 1,000,000**, not polygon area including water. Population normalization is stations per 10,000 ACS residents. September usage is departures per observed station, not trips per station-day. Daily totals include NYC stations in both eligible and ineligible tracts; the audit explicitly reconciles that difference.

## December feedback analyses

The pipeline exports daily and monthly missing-ID rates, missing incomes by borough, the common correlation sample, and the three sensitivity checks to `data/processed/`. The [data dictionary](docs/data_dictionary.md) identifies the files and denominators. The [review record](docs/feedback_review.md) connects each comment to its result. A fresh notebook run also verifies these outputs against the baseline tracts, daily departures, and land geometry.

To follow one trip through the code, start with `clean_chunk` in `analysis/trips.py`. It retains a valid September departure even if the destination ID is missing. `locate_stations` in `analysis/geography.py` assigns the start station’s most frequently observed location to one tract. `calculate_metrics` in `analysis/metrics.py` credits that tract with a departure. `analysis/feedback.py` then asks how the comparison changes under each restriction. For example, restricting station activity changes both the departure numerator and the station denominator. The original quartile assignments stay fixed.

## Reading the supporting PNG figures

The December 7 revision keeps the baseline and adds a common-sample correlation matrix.

- **01 — Coverage map:** a shoreline mask removes water from a copy of the tracts. Density colors remain visible without a station-dot overlay; zero stations and ineligible tracts have distinct symbols. Original geometries, station assignments, and land-area denominators remain unchanged. The same positive-density quartile breaks are retained.
- **02–03 — Density comparisons:** dots show medians and lines show the middle 50% of tracts on a common 0–25 stations/km² scale (largest plotted upper quartile 21.05). Each row gives its no-station percentage and eligible-tract count with the relevant demographic estimate. Intervals describe tract distributions, not confidence intervals. Boroughs use the same exact citywide grouping thresholds; labels round those thresholds for readability.
- **04 — Usage comparisons:** two heatmaps show median monthly departures per station and contributing-tract counts. Usage is defined only for tracts with stations. Empty groups stay gray; orange outlines and daggers flag fewer than five tracts as a descriptive caution, without excluding those observations.
- **05 — Demographic associations:** linear scatterplots show served tracts. Aligned bars count every zero-station tract in $25,000 or 10 percentage point intervals. The last income interval includes censored values. Spearman rho describes rank association; it does not establish causation.
- **06 — Daily departures:** direct labels identify member/casual lines, shaded bands identify weekends, and the annotation compares observed casual daily averages.

- **07 — Correlation matrix:** the lower triangle displays each pair once. Every coefficient uses the same 2,199 eligible tracts with all five measures. Both density measures use TIGER land area. The alternate station rate uses ACS residents.

`visualizations/figure_data.json` records all plotted group summaries, exact cutpoints, sample sizes, daily means, and display-mask checks. `visualizations/verification.json` reconciles these against tract-level observations and published tables. Each PNG includes a takeaway, units, source dates, and a caption; full population definitions also appear in `captions.json`.
