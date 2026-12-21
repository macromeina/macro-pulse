# Changelog

All notable changes to macro-pulse are documented here.

## [Unreleased]

### Added

- Post-deploy smoke check of the live Pages index, `brief.json`, `brief.md`, and `calendar.json`, with retries for transient network errors and propagation delay.
- Execution-level tests for the dashboard EN / 中文 toggle, watchlist presets, and custom tickers loaded through `https://proxy.cors.dev/`.
- GitHub issue templates, a pull request template, `CODE_OF_CONDUCT.md`, and `SECURITY.md`.

### Changed

- The Pages workflow builds the dashboard with one `macro-pulse dashboard` run, so the published files come from a single fetch. The weekday and Saturday schedule is unchanged.

### Fixed

- Live BLS (and other official calendar) fetch failures that are recovered from the bundled schedule dated 2026-12-20 no longer appear as dashboard "Partial data warnings". Remaining source warnings are short English and Chinese sentences instead of raw HTTP exception text.

## [0.2.0] - 2026-12-21

### Added

- Watchlist presets `all`, `tech-ai`, `healthcare`, and `cybersecurity` on `macro-pulse tech`, `brief`, and `dashboard`.
- Custom Yahoo tickers: `macro-pulse tech --preset healthcare --tickers AMD,SMCI`, plus `--watchlist-tickers` on `brief` and `dashboard`.
- GitHub Pages dashboard preset selector and custom ticker input, remembered in `localStorage` and shareable with `?preset=` and `?tickers=`.
- Comparison highlights in `macro-pulse brief` and the dashboard morning brief: 1-day watchlist gainers/losers, unusual relative volume, and notable yield / net liquidity / DXY moves versus the prior reading. Missing inputs are omitted.
- Phase B macro and earnings calendar (`macro-pulse calendar`) with CPI, PPI, NFP, FOMC, PCE, GDP, retail sales, jobless claims, and company-confirmed earnings.
- Calendar section on the morning brief and bilingual dashboard, plus `calendar.json` on GitHub Pages.

### Changed

- Package version is `0.2.0`.
- Default Tech & AI, Healthcare, and Cybersecurity watchlists are unchanged.

## [0.1.0] - 2026-12-19

### Added

- Phase A CLI: `yields`, `liquidity`, `markets`, and combined `brief` with table, Markdown, and JSON output.
- Zero-config FRED public CSV (ALFRED fallback, optional `FRED_API_KEY`) and Yahoo Finance chart quotes.
- GitHub Pages dashboard with MacroMeina branding, KPI cards, and an inline SVG yield curve.
- Instant EN / 中文 dashboard toggle with `?lang=zh` / `?lang=en` and `localStorage`.
- Sector watchlists for Tech & AI, Healthcare Leaders, and Cybersecurity Leaders, including volume and 20-day relative volume.
