# Scientific methods and limits

## Historical archive

The study bounds capture the eastern Antarctic Peninsula, the Weddell Sea, and part of iceberg A23A's 2023 track. The source mask excludes land, coast, and lakes conservatively. Nearest-cell EPSG:3412 → EPSG:3031 sampling preserves categorical QA. Positions are projected from geodetic longitude and latitude. Missing, temporally interpolated, QA-rejected, and out-of-bounds data stay masked. Iceberg positions with apparent speeds above 1.25 m/s are flagged and omitted from baseline evaluation.

Issue dates and forecast target windows are chronological, with a seven-day embargo before each split boundary. SIC persistence and the optional CNN use the same validation and held-out dates for comparison. The CNN uses three consecutive masked SIC frames, three horizon heads, a persistence skip, fixed training duration, and CPU inference. Interval radii use only validation error quantiles. Spatial MAE and masked-window SSIM use pixels with matched observations and forecasts. Coverage statistics are empirical for this one archival window and include spatially dependent pixels. Exact USNIC targets are required for iceberg errors. A separate 168 h diagnostic reflects weekly reporting cadence.

## Synthetic decision experiment

The fixture uses 24 whole residual blocks from a fixed validation partition. Shared autocorrelated wind/current drivers influence both simulated SIC and iceberg drift, with variable-specific noise. The B1 comparison permutes whole iceberg trajectories, preserving both forecasts' marginals and serial structure. B2 retains matching member assignments. B3 applies a separate evidence gate. B1 and B2 use equal path objectives for an isolated coupling comparison. Twenty-four disjoint held-out fixture realizations provide the same realized environment proxies for every variant. The paired interval reflects variation across those realizations for one starting snapshot.

The model reports the fraction of members reaching the vessel SIC limit or iceberg clearance threshold. A separate severity combines quadratic normalized SIC, tracked-iceberg proximity, wind, and current. It is integrated along edges into severity-hours. Independent evidence statuses retain missingness, source freshness, lead, and ensemble disagreement. The public API returns null for exposure and frequency where critical evidence is absent.

## Route and adaptation

Reference travel time uses vessel speed reduced by expected SIC and rounded up on the two-hour grid. Each member uses that reference schedule. Land/restricted cells, the nominal moving-iceberg buffer, and the illustrative robust SIC threshold are hard exclusions. The last threshold excludes a cell when 60% of members exceed the vessel limit. Traversal checks occupied cells at each forecast bin. At a diagonal crossing it also checks both touched orthogonal cells at the bins bracketing the midpoint. Iceberg clearance uses piecewise-linear vessel and nominal iceberg positions within each interval. Realized feasibility uses the published edge times.

Scalar A* generates candidates with different route objectives, directional biases and an adverse member. Final comparison uses weighted distance, ETA, relative fuel, expected exposure and the exact empirical upper-tail mean at q=0.90. The tail is evaluated on a whole path's coherent member losses. Search remains limited to the generated paths. Four modes can share a geometry and a two-hour bin can tie ETAs.

A trigger requests pre-departure reevaluation. A switch requires feasibility and an improvement beyond the configured margin, except when the existing corridor becomes infeasible. Counterfactual replay keeps one component fixed at a time on a common relative lead grid. This gives a controlled attribution within the simulated update, with possible interactions between components. In-progress replanning remains out of scope for this build.

VOI is exploratory and local to the candidate routes. It integrates the best expected action across two possible outcomes defined by a fitted median, deducts simulated severity-equivalent acquisition cost, and compares four selection policies across separate held-out outcomes. No live sensing requests are made.

## Interpretation

The frozen historical pilot tests forecasts only. The fixture checks algorithm behavior and generates controlled ablation metrics. An issue-time historical reconstruction, real coupled scenario calibration, historical route outcomes, and geographically independent evaluation are required to test the main applied claims. A null or worse result is retained in the reports. Vessel characteristics, safety buffers, and relative fuel coefficients are illustrative.


## Prescribed iceberg forcing and near-real-time replays

The 2023 drift hindcast retains only BYU scatterometer rows flagged as original observations. It requires an exact target day and a preceding fix no older than 96 h for paired comparison. Archived GLORYS surface currents and ERA5 winds are projected to EPSG:3031 at the sampled position. The integrator takes daily predictor/corrector steps and rejects missing or out-of-domain forcing. Endpoint errors are WGS84 geodesic kilometres. Windage is fixed at 2% for this comparison. Two to three validation cases per horizon limit interpretation of interval diagnostics.

The 2026 SIC benchmark uses the latest retained vintage whose coverage end, creation time and server modification timestamp are all at or before the issue. Future daily observations are targets. The SIC-only routing benchmark uses this same audited input for planning, then scores the original route/time schedule against later daily SIC. Both prespecified corridor failures are reported, alongside a control chosen strictly from the training inputs under the same threshold. The SIC-only severity term and exploratory vessel limits do not represent navigational or joint-hazard validation.
