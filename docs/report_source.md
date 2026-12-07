<!-- Edit this file, then run: .venv/bin/python -m analysis.report
Use # for a new page title, ## for section headings, and blank lines between paragraphs.
Keep the three page titles and generated-table markers to preserve the report layout.
Tables and images load existing analysis outputs; prose and numbers in prose are yours to edit.
-->
# Citi Bike coverage and neighborhood mobility

**Timothy Phan and Ethan Deng · Group PAIR · Midterm progress report**
https://github.com/EthanWD1/cp101-citibike-equity

## Research question and current state

How did observed Citi Bike station density and usage vary with median household income and the share of households without a vehicle across New York City census tracts in September 2025, citywide and within each borough? The geography, month, demographic variables, and descriptive approach remain as proposed. For a rider without a car, the nearest practical pickup may be across a tract line. Community groups and transportation planners can use the map to identify places where a walking-route or station-availability check would be worthwhile.

We completed the full-month spatial analysis, one map, six charts, and checks of nearby stations, income uncertainty, and partial-month activity. The notebook rebuilds these results from the raw data.

## Data and documented cleaning

All six original trip CSVs contain 5,287,447 rows. We have additionally utilized ACS 2020–2024 five-year tables B19013 for income, B08201 for households and vehicle availability, and B01003 for population to contextualize each tract, as well as 2024 TIGER/Line data for boundaries and land area. ACS data were obtained from official table-based text files without an API key. Raw files, download dates, URLs, and SHA-256 checksums are retained.

The six files yielded 5,286,516 September starts after the filters below. Of these, 2,118 lack both a start station ID and usable start coordinates. By rider category, 668 of 1,001,319 casual starts (0.067%) and 1,450 of 4,285,197 member starts (0.034%) lack start IDs. They remain in the cleaning audit but cannot be assigned to station usage.

<!-- table: cleaning -->

Destination IDs are missing for 5,323 casual trips (0.532%) and 7,542 member trips (0.176%), using the same denominators. The casual rate was higher on all 30 days. A usable start still counts as a departure. An arrivals comparison would miss proportionally more casual trips. We could also miss a station if all its identifying endpoints were missing.

The spatial join assigns 2,212 of 2,269 located station IDs to NYC. There are 57 unmatched IDs and no boundary ties. The 32 eligible tracts missing income stay in coverage totals. Missing income affects 5/344 Bronx, 8/777 Brooklyn, 3/301 Manhattan, 12/687 Queens, and 4/122 Staten Island tracts. Income comparisons describe the remaining 2,199.

## Methods and validation

1. Deduplicate ride IDs across files with a disk-backed index, parse local start times, and retain September starts.

2. Use the most frequent coordinate pair across both endpoints to locate each station. Preserve string IDs.

3. Project to **EPSG:32618 (meters)**, intersect stations with tracts, and join ACS data by eleven-digit GEOID.

4. Credit a departure to its start station’s tract. Coverage is observed stations per land km² (TIGER ALAND / 1,000,000) or per 10,000 residents. Usage is departures per observed station and is defined only for served tracts.

5. Apply the same citywide income and no-vehicle-share quartiles within every borough. Each eligible tract receives equal weight. Spearman correlations describe how the measures rank together.

All 15 reconciliation checks pass. The 5,284,398 assigned NYC departures reconcile across stations, tracts, boroughs, and dates; 196,150 are in ineligible residential-comparison tracts. The notebook regenerates outputs from raw inputs using relative paths.

# Early results: coverage across all five boroughs

Observed coverage is uneven: 1,335 of 2,231 eligible tracts (59.8%) have no observed station. The share is 11.6% in Manhattan, 72.9% in Queens, and 100% in Staten Island. Measuring from each zero-station tract’s nearest land edge, 181/1,335 (13.6%) are within 250 m of an observed NYC station and 225/1,335 (16.9%) within 500 m. At 250 m the counts are 35/35 in Manhattan and 33/501 in Queens. A water crossing or street layout can make the walk longer.

![Observed station density](../visualizations/01_station_density_map.png)

<!-- table: boroughs -->

*The two distance columns count zero-station tracts within each radius. The 500 m count includes the 250 m count. Density medians use eligible tracts. Departures include all assigned NYC stations. Distances use tract land after subtracting Census water polygons. Station assignments and density use the original tracts and TIGER land area.*

# What changes when we measure coverage differently?

Across 2,199 tracts with all five measures, the share of households without a vehicle rises with population density (Spearman ρ = 0.71). Its association with stations per land km² is 0.59 and with stations per 10,000 residents is 0.55. Income has little citywide association with either measure (0.05 and 0.07). Income and stations per km² move in different directions within the Bronx (−0.53) and Brooklyn (0.30). Figure 07 prints every coefficient. The lowest no-vehicle group has 95.5% zero-station tracts, compared with 21.9% in the highest.

Residents per km² and stations per km² share a land-area denominator. A small land area can raise both rates. Switching to stations per resident weakens the population-density association from 0.46 to 0.33. These comparisons alone cannot tell us whether population density explains station placement.

## Do the results depend on uncertain incomes or partial-month stations?

Dropping the 272 tracts whose income margin of error exceeds half the estimate leaves 1,927 tracts and the original income cutoffs. The income–density correlation changes from 0.05 to 0.08. Among served tracts, median departures per station still rise across income groups, from 466 to 3,905 after filtering, compared with 496 to 4,068 before. The income–usage correlation in the Bronx weakens from −0.27 to −0.17. The 13 top-coded estimates with unavailable margins remain in both comparisons.

Of 2,212 NYC stations, 2,123 appeared in both September 1–7 and 24–30, spanning 919 tracts and accounting for 5,244,809 monthly departures. Among eligible tracts, 886 still have a station, down from 896. Across served eligible tracts, the median moves from 1,130.5 to 1,161 departures per station. Usage still rises across both sets of citywide quartiles. Two observations weeks apart cannot establish continuous operation.

![Daily departures](../visualizations/06_daily_departures.png)

## Interpretation and next steps

Casual departures averaged 41,897 a day on weekends and 30,249 on weekdays. Daily counts can include trips by visitors and commuters. They cannot tell us who lives near a station, whether bikes were available when needed, or how many trips people would have taken in unserved areas. Planners could check pedestrian routes in tracts near stations, then ask residents farther from the network what limits their travel. Figures 02–05 show the borough comparisons, sample sizes, and individual tracts behind the citywide results.

The comparison checks assigned to **Ethan** are complete. **Tim’s** final-project scope includes interactive maps and the webpage. **Both** review the interpretation for December 15. We would welcome feedback on which pedestrian routes to check first and what local evidence would help explain the borough differences.

**Sources and code:** [Citi Bike trip histories](https://citibikenyc.com/system-data), [ACS 2024 five-year Summary File](https://www.census.gov/programs-surveys/acs/data/summary-file.2024.html), [TIGER/Line 2024 tracts and water](https://www2.census.gov/geo/tiger/TIGER2024/), and [project repository](https://github.com/EthanWD1/cp101-citibike-equity).
