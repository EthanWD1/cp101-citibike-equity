# Group 29 · Track B final checks

The [final report](https://ethanwd1.github.io/cp101-citibike-equity/) follows the [Track B instructions](https://ucb-cp101.github.io/fa26/docs/final_project/submission/) and [visualization guidance](https://ucb-cp101.github.io/fa26/docs/final_project/success/). Website figure numbers and supporting PNG numbers are separate.

## Evidence by requirement

| Requirement | Where to check |
|---|---|
| Motivation, question, audience, and geographic scale | Opening and planning question. The Manhattan and Queens comparison explains how boundaries affect observed coverage. |
| Original data and cleaning decisions | Methods, source manifest, data dictionary, cleaning ledger and missing endpoint rates. Six files contain 5,287,447 records. Of these, 931 started outside September and 2,118 September starts lacked usable station information. |
| Spatial join and projection | Station locations intersect tract polygons in EPSG:32618. Of 2,269 station IDs with coordinates, 2,212 match NYC. The 57 unmatched locations are audited separately. |
| Coverage and demographics | Figure 1 and the borough summary. Of 2,231 eligible tracts, 1,335 had no observed station. Figure 2 shows 533 of 558 tracts in the lowest no-vehicle group and 122 of 558 in the highest. |
| Usage and interpretation | Figure 3 and the quartile comparisons. The four groups contribute 261, 173, 160 and 290 served tracts. Medians round to 496, 623, 1,098 and 4,068 monthly departures per station. The text distinguishes area income from rider income. |
| Daily activity | Figure 4 contains 245 occupied grid cells citywide. Figure 5 compares daily member and casual departures. The two categories reconcile to 5,284,398 NYC departures. September 7 has 112,308 starts and September 26 has 201,941. Filtering September 26 to Manhattan gives 126,426. |
| Limitations and further research | The report covers missing trips and endpoints, missing and uncertain income estimates, failed pickups, alternate denominators, walking routes and seasonal limitations. See the [feedback review](feedback_review.md) for sensitivity tests. |
| Reproducibility | Root README, requirements, main.py, ten source inputs and the SHA-256 manifest in the submission ZIP. All map and chart exports work without a tile server or online chart library. |

## Regression checks

- Run `python -m unittest discover -s tests -v` after installing the development dependencies. The 33 tests cover report references, map link versions, tract color classes, daily map frames, shoreline clipping, grid memberships and exact class boundaries, chart values, time series, and the supporting analysis.
- Run `python -m analysis.execute_notebook` to refresh the earlier notebook and its seven PNGs offline. Then run `python main.py` for the website. Compare the processed CSVs and GeoPackage attributes and geometries across runs. Elapsed time, file creation timestamps and notebook execution metadata can vary.
- In a browser, check the five numbered figures at widths of 320, 390, 768, 1024, 1366 and 1440 pixels. Inspect the count tables, axis positions, changing geographic labels, zoom and grid selection, keyboard controls, empty Staten Island view and all 30 daily values.
- After any changes to the report, check references, captions, word count and course requirements again. Rebuild using `python -m analysis.website` and `python -m analysis.package_submission --final`. Check the deployed version against the ZIP before uploading.
