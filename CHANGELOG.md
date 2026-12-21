# Changelog

All notable changes to macro-pulse are documented here.

## [Unreleased]

### Added

- AI token prices on the morning brief and dashboard: five closed-source and five open-weight models ranked by the Artificial Analysis Intelligence Index v5.1, priced from the public OpenRouter models catalog at build time. A failed fetch leaves the rest of the brief intact and shows the section as unavailable.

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
