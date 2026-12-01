# Dashboard guide

**Navigation.** Select a vessel, uncertainty representation and UTC departure. Choose an origin or destination and select a projected grid cell. Use Compute routes to repeat the request. The route table selects a ranking objective and shows distance, ETA, exposure, scenario CVaR and warning counts. Expand the selected route details for forecast issue and warnings. Export downloads the selected backend route as JSON, including its coordinate and time fields.

Use the forecast timeline for valid time and the lower map controls for opacity and iceberg tracks. Zoom, pan and reset use buttons. With the map focused, use arrows to navigate the grid and Enter to select a cell. The map uses EPSG:3031 on the server's 16 × 24 Weddell grid at 25 km spacing. Grid row increases northward along the projected y axis. The planner accepts grid cells only. No input or line interpolation crosses a geographic longitude seam. General longitude wrapping and global Antarctic chart coverage are outside this map.

The map offers observed and forecast SIC, ensemble SIC spread, evidence classification, observation age and hazard frequency. An unavailable value has its own color. The cell inspector reports actual units and warns about missing data. The iceberg overlay shows the projected forecast ensemble. Wind and currents contribute to the forecasts, and no vector overlay is supplied through the dashboard API.

**Voyage replay.** Pick a frozen episode and policy. Start, pause, resume, advance one step, scrub, adjust speed or reset. The dashed line shows recorded prior commitment, blue shows executed movement and amber marks a selected changed segment or an observation-updated suffix when available. Decisions expose forecast issue and availability, event reasons, exposure, evidence warnings and acquisition times. Original route choices and subsequent realized exposure use different fields.

**Research.** Reports remain labeled by evidence category. Historical-observation and archived-forecast metrics belong to their specific evaluation datasets. Navigation and voyage replay carry synthetic labels. Encounter severity uses a research exposure proxy.
