# Security, accessibility and performance

The development proxy and packaged launcher use same-origin API access. Production browser builds default to a relative API base. No build-time secret is needed. Route and forecast request types constrain geographic extent, scenario values and time alignment. The replay endpoint accepts bounded integer lookup and fixed policy identifiers. Its archive location is fixed and checksum verified. Source-bundle configuration belongs to the operator. No upload or tasking service is exposed.

The Compose deployment uses a non-root user, loopback-only port mapping, a health probe, bounded concurrent connections and CPU and memory limits. Timeout messages in the browser reflect the client deadline. Server computation cancellation, public access control, rate limits, multiworker route-session persistence, dependency-advisory freshness and sustained resource use remain deployment work.

Keyboard controls and labels cover map movement, field selection, timeline, playback and route selection. Statuses and evidence warnings include text. Tables scroll within their panels on narrow layouts. Playwright exercises desktop and mobile widths. Full assistive-technology and WCAG conformance audits remain unverified.

The production JavaScript bundle measured 241.94 kB, or 75.48 kB gzip. CSS measured 10.98 kB, or 3.29 kB gzip. Three loopback samples taken during integration returned 86,535 environment bytes in 46–154 ms and 10,829 bytes for episode 22/S5 in 3–235 ms. The first measured replay included archive cache initialization and the host was running tests. These are measurements of the test environment. Deployment latency and capacity depend on host and traffic. Playback seeks within loaded records and performs no route recomputation.
