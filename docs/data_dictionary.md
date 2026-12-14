# Data definitions and interpretation

## Keys, geography, and provenance

- `station_id`: original string ID; leading zeros and decimal punctuation are preserved. No station is inferred from an ID-free coordinate.
- `GEOID`: eleven-character Census tract identifier: state (2) + county (3) + tract (6). NYC state is 36; county codes are 005 (Bronx), 047 (Brooklyn/Kings), 061 (Manhattan/New York), 081 (Queens), and 085 (Staten Island/Richmond).
- Station source coordinates are longitude/latitude in EPSG:4326. Spatial joins use **EPSG:32618**; distances are meters. The tract GeoPackage retains that projected CRS.
- The data manifest preserves the provider URLs and SHA-256 checksums. Raw data are unchanged. The trip archive contains six CSVs, read in lexicographic filename order.
- `tl_2024_36{county}_areawater.zip`: official 2024 Census Area Hydrography for county codes 005, 047, 061, 081, and 085. These polygons are projected to EPSG:32618 and subtracted from a copy of tract geometry for the map and the separate boundary-distance sensitivity check. No station assignments, tract IDs, stored geometries, or analytical attributes change; density still uses original TIGER ALAND. The mask must retain every eligible tract and produce valid geometries.

## ACS fields

| Output | Summary-file estimate / MOE | Meaning / units |
|---|---|---|
| `income`, `income_moe` | B19013_E001 / B19013_M001 | Median household income, 2024 inflation-adjusted dollars; 90% margin of error |
| `households`, `households_moe` | B08201_E001 / B08201_M001 | Total households; 90% margin of error, households |
| `no_vehicle_households`, `no_vehicle_households_moe` | B08201_E002 / B08201_M002 | Households with no vehicle available; 90% margin of error, households |
| `population`, `population_moe` | B01003_E001 / B01003_M001 | Total population; 90% margin of error, people |
| `no_vehicle_share` | B08201_E002 / B08201_E001 | Fraction from 0 to 1; figures express it as a percentage |

Every estimate and MOE has a `_raw` string and `_annotation` field. Negative ACS sentinel values and nonnumeric suppression tokens are unavailable, not zero. Upper/lower income category codes (250001/2499, or explicit +/- labels) are represented at $250,000/$2,500 and flagged as censored; they are not treated as exact medians. `income_imprecise` flags a reported MOE greater than 50% of the estimate, an analyst-selected screening rule used only in the restricted income comparison. Missing MOEs do not imply precision. No error bars or significance claims are derived from the retained MOEs.

Official definitions: [ACS table shells](https://www2.census.gov/programs-surveys/acs/summary_file/2024/table-based-SF/documentation/ACS20245YR_Table_Shells.txt), [B19013](https://api.census.gov/data/2024/acs/acs5/groups/B19013.html), [B08201](https://api.census.gov/data/2024/acs/acs5/groups/B08201.html), [B01003](https://api.census.gov/data/2024/acs/acs5/groups/B01003.html), and [ACS technical documentation](https://www.census.gov/programs-surveys/acs/technical-documentation/code-lists.html).

## Tract metrics

| Field | Definition |
|---|---|
| `eligible` | Positive, available households, population, and land area |
| `land_km2` | TIGER ALAND (square meters) / 1,000,000 |
| `observed_stations` | Distinct station IDs observed at either endpoint of retained September-start trips and spatially assigned to this tract |
| `departures` | Retained September starts with a valid station ID whose canonical location maps to this tract |
| `stations_per_km2` | Observed stations / land km² |
| `stations_per_10000` | 10,000 × observed stations / ACS population |
| `departures_per_station` | September departures / observed stations; missing when station count is zero |
| `income_quartile`, `no_vehicle_quartile` | Q1 ≤ citywide p25; Q2 ≤ p50; Q3 ≤ p75; Q4 > p75; computed on eligible tracts with the relevant variable |

The thresholds in `validation.json` are numerical; no borough-specific recutting occurs. Ties can yield unequal or empty quartiles. Censored income values remain tied at the reported boundary in quartile and Spearman calculations. All comparisons are descriptive and unweighted across tracts.

## Audit outputs

- `trip_file_audit.csv`: input counts and disjoint trip exclusions per original CSV.
- `raw_date_category_audit.csv`: all input rows, missing ride IDs, invalid start times, and out-of-September starts by parsed date and rider category, before deduplication. Unparseable dates get their own category.
- `cleaning_ledger.csv`: before/affected/after counts, action, and reason at each stage. Endpoint flags overlap; they are not extra discarded trips.
- `missingness_by_date_category.csv`: missing IDs, unusable coordinates, and invalid end times among retained September starts, by date and member/casual/unknown category.
- `station_coordinate_audit.csv`: every observed valid station/coordinate pair, endpoint count, and distance to its ID's modal coordinate.
- `station_location_flags.csv`: IDs with a maximum displacement greater than 100 m. The flag is a review threshold, not a relocation rule.
- `unmatched_stations.csv`: observed station points that do not intersect an NYC tract. This includes out-of-area points and possible coordinate/boundary problems; it is not automatically labeled New Jersey.
- `unassigned_station_departures.csv`: starts with station IDs but no NYC tract assignment, including IDs for which no usable coordinates are available anywhere in the retained endpoint observations.
- `coordinate_only_starts.csv`: starts without a station ID but with usable coordinates, aggregated by coordinate/day/category and spatially labeled separately. These do not enter station counts or per-station usage.
- `station_daily_departures.csv`: start station × date × rider category counts with tract/borough assignment where available.
- `borough_summary.csv`: coverage and usage summaries, distinguishing all NYC tracts from eligible residential tracts.
- `quartile_comparisons.csv`: group sizes, served-tract counts, zero-station percentages, and distributions of all three metrics.
- `spearman_correlations.csv`: citywide and within-borough rank associations, sample sizes, and explicit undefined cases. No inferential p-values are reported.
- `validation.json`: reconciliation checks, headline counts, thresholds, software versions, and runtime.
- `visualizations/figure_data.json`: figure summaries and populations, unrounded grouping thresholds, positive-density map checks, scatterplot counts (including zero and censored observations), and calendar-based daily averages. Density intervals are the 25th and 75th percentiles across tracts. Usage cells count eligible tracts with a demographic estimate and at least one observed station, not stations or trips. The fewer-than-five flag is a presentation caution, not an exclusion or formal statistical threshold.
- `visualizations/verification.json`: reconciliation of all 48 density rows and 48 usage cells against both underlying tract observations and comparison tables, plus map, scatterplot, and daily-total checks.

## Limits

No observed station is not proof of no service, and low within-tract density is not a walking-access measure. Stations across tract boundaries may be nearby. One month does not measure annual demand or continuous operation. A missing destination does not invalidate a departure; a missing start coordinate can be recovered through a valid station ID's other observations. The station inventory is therefore an observation-based reconstruction, not an official operating inventory or dock-capacity measure.

ACS describes 2020–2024 households, not September 2025 riders. Visitors and commuters can use stations. Income, vehicle access, jobs, land use, transit, and cycling infrastructure can be related to station placement and activity; within-borough comparisons do not control for these factors. The December checks quantify boundary effects, high income MOEs, and partial-month activity. Street routing, actual station uptime, and the uncertainty of estimates without numeric MOEs remain open.

## Feedback analysis outputs

All tables below are generated from the baseline. The land mask is also used for proximity. Original station assignments and TIGER land-area denominators remain the basis of the baseline analysis.

| Processed CSV | Unit and interpretation |
|---|---|
| `endpoint_missing_rates` | Start date × category, plus pooled monthly rows. Each percentage divides missing IDs by all retained trips in that row, including starts with missing IDs. |
| `income_availability` | Eligible tracts by borough and NYC. Unavailable MOE includes cases without income. The separate available-income/unavailable-MOE count identifies estimates retained in both income comparisons. |
| `correlation_sample`, `correlation_matrix` | One row per complete eligible GEOID and one row per matrix variable, respectively. Residents/km² uses ACS population divided by TIGER land km². Spearman ranks use average ranks for ties, including observed zeros and capped incomes. |
| `boundary_nearest_station`, `boundary_proximity` | One row per eligible zero-station tract with nearest assigned NYC station ID and shortest metric distance from any tract land point. Equal-distance ties use ascending station ID. Borough counts use the tract’s borough, allow stations across borough lines, and divide by all its eligible zero-station tracts. Both radii are inclusive and nested. |
| `income_sensitivity_groups`, `income_sensitivity_correlations` | Baseline and excluding numeric income MOE above half the estimate. Original citywide quartile labels and censored-income coding persist. Coverage includes zero-station tracts. Usage includes served tracts only. Correlations show their own valid-pair counts. |
| `window_station_activity`, `window_tract_usage` | First/last-week presence and all-month departures for every assigned NYC station. On retained September-start trips, any identified start or end in September 1–7 or 24–30 counts on its own local event date. A missing/unparseable endpoint time supplies no window evidence. A station seen only at arrivals can qualify with zero departures. Each tract’s restricted usage divides qualifying stations’ monthly departures by their count, leaving zero denominators undefined. |
| `window_summary`, `window_usage_groups`, `window_usage_correlations` | Compare baseline and two-window stations by geography and original demographic groups. The summary separates all NYC tracts from eligible residential tracts. The group table distinguishes eligible tracts from those with defined usage. |
| `feedback_verification.json` | Reconciliation of the feedback tables against tract and station observations, including direct buffer predicates and independent pairwise rank checks. |

## Final website figures

The two maps use separate units. Figure 1 assigns daily starts to census tracts. Figure 4 sums them within square kilometers or displays individual stations. Both include nonresidential tracts for daily departures. The survey layers and bar charts use only eligible tracts. Group cutoffs come from the unrounded citywide thresholds in `validation.json`. Displayed ranges are rounded and exact cutoff ties belong to the lower group.

For Figure 4, `activity_grid` uses the full projected station coordinates in EPSG:32618 before display rounding. Dividing easting and northing by 1,000 and taking the floor fixes the same grid on all dates. A boundary point belongs to the square on its east or north side. Each square includes every matched station in that cell for the selected borough, even if that station had no departures that day. A square can span boroughs or water. The display clips the square to Census land in each borough with a station in the cell, so rivers remain visible. Shaded pieces of the same square share one total. The tooltip names the contributing boroughs. Filtering uses each station’s original tract assignment. Squares do not determine residential eligibility or station density.

The geographic overview separates zero starts from areas with no observed station. The positive daily bands end at 100, 500, 1,500 and 3,000 starts, followed by an open upper band. Fixed breaks keep days comparable and distinguish the busiest areas. Values measure total departures per cell, without adjustment for land, population or station count. At station scale, positive circle radii are proportional to the square root of daily starts. A zero has no circle. The total always covers the selected geography even when panning or zooming.

Figure 5 uses the same matched departures as the citywide maps. Each date's two series sum to the city total. Weekend and weekday averages divide category totals by eight and 22 days respectively. The 30 local dates use the trip start date.

The supporting scatterplots show positive-coverage tracts as points and count zero-station tracts in ten aligned bins. The last interval includes the maximum. Rank correlations still use all original valid pairs. The lower triangle in PNG 07 represents all ten unique pairs on the same 2,199 tracts. The full matrix remains in `correlation_matrix.csv`.
