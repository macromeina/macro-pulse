# Changelog

All notable changes to macro-pulse are documented here.

## [Unreleased]

### Fixed

- Dashboard custom tickers map US share classes to Yahoo's dash form on save and fetch (`BRK.B` → `BRK-B`, `BF.B` → `BF-B`). Exchange suffixes such as `.HK`, `.T`, `.L`, `.TO`, `.DE`, `.SS`, and `.SZ` stay unchanged. Saved lists that still contain `BRK.B` are rewritten, and `BRK.B` plus `BRK-B` collapse to one row.


- Dashboard custom tickers now save immediately and survive reload. **Add** appends instead of replacing the list, Chinese input-method commas are accepted, index symbols such as `^VIX` are kept, and the previous silent cap of 12 is raised to 80 with a visible count. Invalid or unfetchable symbols stay in the list with a bilingual note and Remove button. The ticker list uses its own storage keys plus a backup copy; cached quote data cannot crowd it out. **Copy list** / **Import list** restore a personal list if browser storage is cleared.

### Changed

- The GitHub Pages dashboard uses a quieter editorial layout: paper surfaces, serif section titles, hairline rules, and fewer pill badges. Major sections are collapsible, with a sticky jump bar plus **Expand All / Collapse All** (中文：全部展开 / 全部收起). The Polymarket panel is labeled **Prediction Markets · Polymarket** (中文：预测市场 · Polymarket). Yield-curve, gold-cycle, and sparkline charts show bilingual hover, focus, and tap tooltips.
- Chart and sparkline values now follow the pointer in a floating tooltip beside the cursor or tap point, including near the edges of the viewport. The old below-chart gold readout is no longer used.

## [0.3.0] - 2026-12-28

### Added

- One-click bilingual PNG / X-brief export (PR #27) on the dashboard Market Risk Thermometer, AI Token Prices, Sector Watchlists, US Treasury Yield Curve, and Major FX Pairs panels. **Copy X Brief / 复制推文摘要** copies a plain-text summary of the current readings, and **Save Card PNG / 导出卡片图** downloads a 2× PNG card. Both follow the EN / 中文 toggle and run entirely in the browser.
- A bilingual **Gold & Dollar Cycle / 黄金与美元周期** panel (PR #28) on the dashboard and morning brief. It compares COMEX gold (`GC=F`) with the US 10-year TIPS real yield (`DFII10` from FRED) and the US Dollar Index (`DX-Y.NYB`). Gold and DXY reuse the Yahoo chart series already fetched for the cross-asset snapshot. If `DFII10` is missing, the panel uses 10-year Treasury minus 10-year breakeven (`DGS10 - T10YIE`), then the TIP ETF price as a labeled proxy. The panel shows 1D / 1W / 1M changes, a 60-day rolling correlation, an indexed chart with hover/tap tooltips, and a plain-language regime takeaway. A failed source is marked unavailable and does not stop the Pages build.
- A bilingual **Macro Prediction Odds (Polymarket) / 宏观预测概率 (Polymarket)** panel (PR #29) on the dashboard and morning brief. It reads live probabilities from Polymarket's public Gamma API (no API key), keeps a short curated set of high-volume macro events such as the next Fed decision, US recession odds, CPI/inflation, and tariff or trade policy, and shows outcome probabilities, 24h probability change when the API provides it, volume, and a link to the Polymarket event. Closed, expired, noisy, and thin markets are dropped. If the API is unreachable or returns nothing usable, the rest of the page still builds and the section shows a bilingual unavailable note.
- Sector Watchlists column headers for Rel Vol, MACD, and Vol/Price open a bilingual English / 中文 tooltip on hover, keyboard focus, or tap. Each MACD cell opens a matching tooltip with that row's state plus the MACD, signal, and histogram numbers. A compact collapsible legend in the same section explains the histogram, the five MACD states, Rel Vol, and Vol/Price. The popover stays inside the viewport, including on a horizontally scrolled table.
- MACD cell hover/tap tooltips also show the histogram as a percent of last price (`histogram / price * 100`), so names at different price levels can be compared. The table cell still shows the daily MACD(12, 26, 9) histogram in price points plus the state badge. Missing or zero prices show `N/A`.
- Major FX Pairs on the morning brief and dashboard: USD/JPY (`JPY=X`), USD/CNH (`CNH=X`, falling back to USD/CNY from `CNY=X` when Yahoo has no usable CNH quote), EUR/USD (`EURUSD=X`), and GBP/USD (`GBPUSD=X`). Quotes come from the public Yahoo Finance chart endpoint. Last prints use 2 decimals for USD/JPY and 4 decimals for the other pairs, with 1D / 5D / 1M / YTD percent changes. A bilingual note explains quote direction. A failed pair stays `N/A` and does not stop the rest of the build.
- US Treasury yield curve chart now overlays 1-week and 1-month comparison curves from the FRED history already fetched, with a bilingual legend. The existing tenor table stays beside the chart.
- Compact inline SVG sparklines for Fed net liquidity, the cross-asset snapshot, and KPI cards. Short or missing series omit the sparkline.
- A **Market Risk Thermometer / 市场风险温度计** on the dashboard and morning brief. It combines VIX from Yahoo Finance, the US high-yield option-adjusted spread (`BAMLH0A0HYM2` from FRED), and the Alternative.me Crypto Fear & Greed Index. Each source shows its latest value, date, and a plain-language regime, plus an equal-weight Risk-On / Neutral / Risk-Off composite. A failed source is marked unavailable and does not stop the Pages build.
- AI token prices on the morning brief and dashboard: five closed-source and five open-weight models ranked by the Artificial Analysis Intelligence Index v5.1, priced from the public OpenRouter models catalog at build time. A failed fetch leaves the rest of the brief intact and shows the section as unavailable.
- A **Today's top 3 / 今日三大要闻** dashboard section with the day's most important global markets events. Each item shows the headline, one short sentence on what happened, the source, the publication time, and a link to the original report. Stories come from public RSS feeds (BBC Business, CNBC, Google News, Investing.com, Federal Reserve, and ECB) with no API key. A failed feed does not stop the Pages build; the section shows a short note if stories cannot be loaded. Headlines and summaries stay in the source language.
- A Buy me a coffee button in the About MacroMeina section (中文：请我喝杯咖啡). It opens https://buymeacoffee.com/macromeina in a new tab and follows the EN / 中文 toggle. No payment form or third-party script.
- Watchlist name popover on the dashboard. Hover, keyboard focus, or tap opens a short English / 中文 description plus sector, market cap, revenue, net income, profit margin, and P/E for companies, or the tracked market, fund size, and expense ratio for ETFs. Descriptions live in the repo. Figures come from Yahoo quoteSummary at build time. Missing figures stay unavailable.
- Sector watchlists show a MACD (12/26/9) histogram and a volume-price reading next to the existing share volume and 20-day relative volume. Relative volume remains the volume multiple (量比 / 量倍) and is not repeated under another column.
- Post-deploy smoke check of the live Pages index, `brief.json`, `brief.md`, and `calendar.json`, with retries for transient network errors and propagation delay.
- Execution-level tests for the dashboard EN / 中文 toggle, watchlist presets, and custom tickers loaded through `https://proxy.cors.dev/`.
- GitHub issue templates, a pull request template, `CODE_OF_CONDUCT.md`, and `SECURITY.md`.
- Dashboard header credit and avatar for MacroMeina, plus an About MacroMeina section in English and 中文. The README leads with the same avatar and names her as author and developer.
- Browser tab icon from a face crop of the MacroMeina avatar: `favicon.ico` (16, 32, and 48), `favicon-32.png`, and `apple-touch-icon.png`, published beside the dashboard.
- China Tech Leaders (中国科技) watchlist for Hong Kong listings, priced in HKD: `0700.HK`, `9988.HK`, `3690.HK`, `1810.HK`, `1211.HK`, `9888.HK`, `9618.HK`, `9999.HK`, `0981.HK`, `1024.HK`. Preset `china-tech` (aliases `china`, `hk`).
- Country ETFs (国家 ETF), the five best 3-year performers as of 2026-12-21, US-listed and priced in USD: `EPU`, `EWY`, `COLO`, `EWT`, `GREK`. Preset `country-etfs` (aliases `etf`, `etfs`).
- Both presets on `macro-pulse tech`, `brief`, and `dashboard`, and on the GitHub Pages selector. Share them with `?preset=china-tech` and `?preset=country-etfs`.
- HKD prices render as `HK$349.40 HKD`. A missing Yahoo currency falls back to HKD for `.HK`, next to the existing JPY (`.T`) and KRW (`.KS`) fallbacks. Other non-USD currencies are labeled instead of shown as a bare number.
- Dashboard custom tickers note that a visitor's additions stay in their own browser, with per-row Remove and Clear all controls. Those controls update only that browser's `localStorage` and `tickers` URL parameter.
- An idempotent GitHub Release workflow that publishes `vX.Y.Z` from `pyproject.toml` when `main` receives a version or release-notes change, and skips cleanly if that release already exists.

### Changed

- Package version is `0.3.0`.
- The About MacroMeina tip button label is now **Buy me a book** (中文：给我买本书). The destination remains https://buymeacoffee.com/macromeina.
- The tip button is yellow with white text so it is easier to see in English and 中文. Placement and the Buy Me a Coffee link are unchanged.
- Preset `all` now includes China Tech Leaders and Country ETFs after the original three groups. Tech & AI, Healthcare Leaders, and Cybersecurity Leaders, and their members, are unchanged. `all` is what `macro-pulse brief` and the GitHub Pages build fetch, so the new groups are baked into the static dashboard and the in-page preset control filters those rows. Each group stays in its own table or panel. Comparison highlights still rank by percent change and relative volume, capped at the same limits, so HKD prices are not compared with USD prices.
- The Pages workflow builds the dashboard with one `macro-pulse dashboard` run, so the published files come from a single fetch. The weekday and Saturday schedule is unchanged.
- The GitHub Pages dashboard now refreshes every day at 9:55 AM America/New_York and at 4:15 PM America/New_York. The schedule uses GitHub's `timezone: "America/New_York"` field so those local times stay put across EST and EDT.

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
