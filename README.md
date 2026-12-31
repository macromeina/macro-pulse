# macro-pulse

<p align="center">
  <a href="https://github.com/macromeina">
    <img src="src/macro_pulse/assets/macromeina-avatar.webp" alt="MacroMeina" width="160" height="160" />
  </a>
</p>

Zero-config Python CLI for a daily macro morning brief: US Treasury yields, Fed net liquidity, a cross-asset market snapshot, and major FX pairs. Current release: **v0.3.0**.

**MacroMeina** (Meina Zhou) is the author and developer of this project.

- English YouTube: [https://www.youtube.com/@MacroMeina](https://www.youtube.com/@MacroMeina)
- Chinese YouTube: [https://www.youtube.com/@MacroMeinaCN](https://www.youtube.com/@MacroMeinaCN)
- X: [@MacroMeina](https://x.com/MacroMeina)

No API keys are required. FRED series come from the public CSV graph endpoint, and market quotes come from Yahoo Finance's public chart endpoint. The daily top-3 news section reads public RSS feeds. Company and ETF profile figures are read from Yahoo's public quoteSummary endpoint while the page is built, then saved into the HTML. The chart endpoint does not include those fundamentals.

## Live Dashboard

Open the auto-updating brief in any browser:

**[https://macromeina.github.io/macro-pulse/](https://macromeina.github.io/macro-pulse/)**

v0.3.0 adds a **Gold & Dollar Cycle / 黄金与美元周期** panel, a **Macro Prediction Odds (Polymarket) / 宏观预测概率 (Polymarket)** panel, and **One-Click PNG / X-Brief Export** on key dashboard panels.

The page is a static HTML dashboard (inline CSS + SVG yield curve with 1-week and 1-month comparison curves, compact sparklines, no CDN). The layout is a quiet editorial brief: major sections collapse, a sticky bar jumps to each section, and charts show exact values in a floating tooltip beside the pointer on hover, focus, or tap. Writing the page also copies `macromeina-avatar.webp`, `favicon.ico`, `favicon-32.png`, and `apple-touch-icon.png` beside `index.html`, which is what GitHub Pages publishes. The tab icon is a face crop of the MacroMeina avatar, linked with relative paths so it loads under `/macro-pulse/`. The header shows MacroMeina’s avatar beside the title, with the credit “Built by MacroMeina · Developer” (中文：开发者：MacroMeina). An **About MacroMeina / 关于 MacroMeina** section sits above the data and follows the language toggle. That section includes a **Buy me a book / 给我买本书** button that opens [buymeacoffee.com/macromeina](https://buymeacoffee.com/macromeina) in a new tab. Directly below that, **Today's top 3 / 今日三大要闻** lists three global markets events for the day: the headline, one sentence on what happened, the source, the publication time, and a link to the original story. Below the KPI strip, a **Market Risk Thermometer / 市场风险温度计** shows the day's risk-on versus risk-off tone from VIX, the US high-yield credit spread, and the Crypto Fear & Greed Index. Each source lists its latest value, date, and a Calm / Elevated / Stress or Fear / Neutral / Greed label, plus an equal-weight composite. If one source fails during the build, that card stays unavailable and the rest of the page still publishes. Key panels — Market Risk Thermometer, AI Token Prices, Sector Watchlists, the yield curve, and Major FX Pairs — include **One-Click PNG / X-Brief Export**: **Copy X Brief / 复制推文摘要** and **Save Card PNG / 导出卡片图**. Copy writes a plain-text summary of the current readings; Save Card downloads a 2× PNG. Both follow the language toggle and run entirely in the browser. A built-in **EN / 中文** switcher in the sticky control bar updates every label instantly, with no reload. The same bar includes **Expand All / Collapse All**. Share [`?lang=zh`](https://macromeina.github.io/macro-pulse/?lang=zh) for Chinese labels and [`?lang=en`](https://macromeina.github.io/macro-pulse/?lang=en) (or the base URL) for English. The choice is also remembered in the browser.

Directly below the Market Risk Thermometer, a bilingual **Gold & Dollar Cycle / 黄金与美元周期** panel compares gold with the US 10-year real yield and the dollar. Gold (`GC=F`) and DXY (`DX-Y.NYB`) reuse the Yahoo Finance series already on the cross-asset snapshot. The preferred real yield is FRED `DFII10`. If that public CSV is missing, the panel falls back to `DGS10` minus `T10YIE`, then to the TIP ETF price labeled as a proxy. The panel shows last prints, 1D / 1W / 1M changes, a 60-day rolling correlation, an indexed chart with hover or tap tooltips, and a short English / 中文 regime takeaway. A failed source stays unavailable and does not stop the rest of the page.

The header includes YouTube links for [@MacroMeina](https://www.youtube.com/@MacroMeina) and [@MacroMeinaCN](https://www.youtube.com/@MacroMeinaCN). English leads with `@MacroMeina`; 中文 leads with `@MacroMeinaCN`. The dashboard also tracks sector watchlists — **Tech & AI**, **Healthcare Leaders**, **Cybersecurity Leaders**, **China Tech Leaders** (Hong Kong, HKD), and **Country ETFs** (US-listed, USD) — with last price, returns, volume, relative volume, MACD, and volume-price. Hover, focus, or tap the Rel Vol, MACD, or Vol/Price headers for a short English / 中文 definition, or a MACD cell for that row's histogram, signal, state, and histogram as a percent of last price. A collapsible legend under the tables explains the same readings. A preset selector switches All / Tech & AI / Healthcare / Cybersecurity / China Tech Leaders / Country ETFs. **All** includes every group, each in its own panel; that is also what the GitHub Pages build bakes in, so the in-page selector can filter those rows without another fetch. Narrower views are shareable, for example [`?preset=china-tech`](https://macromeina.github.io/macro-pulse/?preset=china-tech) and [`?preset=country-etfs`](https://macromeina.github.io/macro-pulse/?preset=country-etfs). A custom ticker box adds extra Yahoo symbols, including index symbols such as `^VIX` and `^GSPC`. US share classes are saved in Yahoo's dash form, so `BRK.B` becomes `BRK-B`. Exchange suffixes such as `0700.HK` stay unchanged. **Add** appends to the saved list. Those choices are remembered in the browser, including tickers whose quotes fail to load, and can be shared with [`?preset=healthcare&tickers=AMD,SMCI`](https://macromeina.github.io/macro-pulse/?preset=healthcare&tickers=AMD,SMCI). **Copy list** and **Import list** export or restore that personal list. Hover, focus, or tap a company or ETF name for a short profile: what it does, plus sector, market cap, revenue, net income, profit margin, and P/E when Yahoo provided them. ETF profiles say which market the fund tracks and show fund size and the expense ratio when those figures exist. Missing numbers stay marked unavailable. Descriptions are kept in the repo in English and 中文. The figures are baked in at build time, so the popup does not call Yahoo from the browser. A custom ticker uses that baked profile when the symbol is already known; otherwise the popup says the snapshot has no profile for it. Custom tickers fetch the same public Yahoo Finance chart endpoint used by the CLI. Invalid or unfetchable symbols stay in the list with a short note and a Remove button. Yahoo’s chart endpoint does not send browser CORS headers, so the dashboard reads that same Yahoo URL through the public CORS bridge at `https://proxy.cors.dev/` when a direct browser read is blocked. A **Major FX Pairs / 主要外汇货币对** section sits under the cross-asset snapshot and lists USD/JPY, USD/CNH, EUR/USD, and GBP/USD with Last, 1D, 5D, 1M, and YTD. USD/JPY uses 2 decimal places; the other pairs use 4. A short note explains quote direction (a higher USD/JPY means a stronger dollar and a weaker yen). USD/CNH reads Yahoo `CNH=X` and falls back to `CNY=X` when that offshore quote is unavailable. A failed pair shows `N/A` and does not stop the rest of the page. A **Macro Prediction Odds (Polymarket) / 宏观预测概率 (Polymarket)** panel sits under the Gold & Dollar Cycle panel and is labeled **Prediction Markets · Polymarket** (中文：**预测市场 · Polymarket**) so the live real-money odds are obvious at a glance. It shows a curated set of live Polymarket probabilities for the next Fed decision, US recession odds, inflation/CPI, tariff or trade policy, and other high-volume macro events. Each card lists outcome probabilities, 24h probability change when available, volume, and a link to the Polymarket event. Hover, focus, or tap **What these odds mean / 这些概率代表什么** for a short bilingual explanation. Odds come from Polymarket's public Gamma API at build time, with no API key. Closed, expired, and thin markets are dropped. If that fetch fails, the rest of the page still publishes and the panel shows a short unavailable note. A **Comparison highlights** section lists watchlist 1-day gainers and losers (ranked by percent, so an HKD price is not compared with a USD price), unusual relative volume, and notable yield, net liquidity, and DXY moves versus the prior reading when those prints exist. A bilingual **Upcoming Macro & Earnings Calendar / 本周宏观与财报日历** lists the next seven days of official macro releases and company-confirmed earnings in ET. An **AI Token Prices / AI Token 价格** section lists standard input and output prices, in USD per 1 million tokens, for five leading closed-source models and five leading open-weight models. Prices come from the public OpenRouter catalog at build time. If that fetch fails, the rest of the page still builds and the section shows those models as unavailable.

GitHub Actions rebuilds it on pushes to `main`, every day at 9:55 AM America/New_York and at 4:15 PM America/New_York, and whenever you click **Run workflow**. The 9:55 AM run is timed so the published page can update before 10:00 AM ET when GitHub starts the job on time. The 4:15 PM run is shortly after the 4:00 PM ET cash close so closing prices are available. Those schedule entries set `timezone: "America/New_York"`, so GitHub keeps 9:55 AM and 4:15 PM New York time in both EST and EDT. GitHub scheduled runs can start several minutes late, and delays are more common at the start of each hour. Each run writes the site with one `macro-pulse dashboard` snapshot, then smoke-checks the live index, `brief.json`, `brief.md`, and `calendar.json`, retrying transient network errors and Pages propagation delays.

Enable Pages once: **Settings → Pages → Source: GitHub Actions**.

Local preview:

```bash
macro-pulse brief --format html --output index.html
macro-pulse brief --format html --lang zh --output index.html
# or write the full Pages directory:
macro-pulse dashboard --output site
```

Raw files published next to the dashboard:

- [brief.json](https://macromeina.github.io/macro-pulse/brief.json)
- [brief.md](https://macromeina.github.io/macro-pulse/brief.md)
- [calendar.json](https://macromeina.github.io/macro-pulse/calendar.json)

## 中文摘要

当前版本为 **v0.3.0**。`macro-pulse` 的作者与开发者是 MacroMeina（Meina Zhou）。她开发并维护这个开源项目。默认无需 API key，即可拉取美债收益率曲线（含一周前与一月前对比）、美联储净流动性（`WALCL - WTREGEN - RRPONTSYD`）以及美元、黄金、比特币、标普、纳指和 VIX 等跨资产行情，并列出 USD/JPY、USD/CNH、EUR/USD、GBP/USD 等主要外汇货币对，生成适合笔记、Notion 或 Substack 的 Markdown 早报。迷你走势图只在序列足够时显示。也可以直接打开网页仪表盘查看最新早报。市场风险温度计、AI Token 价格、板块头部股追踪、收益率曲线和主要外汇货币对提供 **一键导出**：**复制推文摘要** 与 **导出卡片图**，均跟随中英切换并在浏览器内完成。仪表盘采用更安静的编辑式版面：主要分区可折叠，顶部固定栏可跳转分区，并提供 **全部展开 / 全部收起**。图表在悬停、聚焦或点按时，会在指针旁的浮动提示中显示具体数值。固定栏提供 **EN / 中文** 切换；中文页面可分享 [https://macromeina.github.io/macro-pulse/?lang=zh](https://macromeina.github.io/macro-pulse/?lang=zh)。跨资产快照下方有 **主要外汇货币对**，列出 USD/JPY、USD/CNH、EUR/USD、GBP/USD 的最新价与 1日/5日/1月/年初至今涨跌幅。USD/JPY 保留 2 位小数，其余货币对保留 4 位。说明文字解释报价方向：USD/JPY 上升表示美元走强、日元走弱。USD/CNH 读取 Yahoo `CNH=X`，若该离岸报价不可用则回退到 `CNY=X`。某一货币对失败时显示暂无，不影响其余板块。页面同时提供 YouTube 频道链接、热门 AI 与科技股追踪、中国科技（港股，港元）、国家 ETF（美国上市，美元）、观察名单预设与自定义代码，以及对比要点和本周宏观与财报日历（默认美东时间）。将指针悬停、聚焦或点按量比、MACD 或量价表头，可查看中英说明；点按某一行的 MACD 可查看该股的柱状值、信号线、状态，以及柱状值占股价的百分比。表格下方有可展开的图例。预设 **全部** 包含以上每一组，各组单独成表。另有 **AI Token 价格** 分区，列出 5 个闭源与 5 个开源头部模型的标准输入/输出价格（每百万 token，美元），数据在构建时取自 OpenRouter 公开目录；拉取失败时其余板块照常生成，价格显示为暂无。可用 [`?preset=china-tech`](https://macromeina.github.io/macro-pulse/?preset=china-tech)、[`?preset=country-etfs`](https://macromeina.github.io/macro-pulse/?preset=country-etfs) 或 `?preset=healthcare&tickers=AMD,SMCI` 分享当前观察名单。对比要点按百分比排序，不会把港元价格和美元价格直接比较。将指针悬停、聚焦或点按公司或 ETF 名称，会打开中英双语简介；市值、营收、净利润、利润率、市盈率或基金规模只在 Yahoo 提供时显示，没有的数字会标明暂无，不会猜一个数。这些数字在生成页面时写入，弹窗不会在浏览器里再请求 Yahoo。关于 MacroMeina 一节有「给我买本书」按钮，在新标签页打开 [buymeacoffee.com/macromeina](https://buymeacoffee.com/macromeina)。页面上方的「今日三大要闻」列出当天三条全球市场要闻，每条说明发生了什么，并附来源、时间和原文链接。标题与摘要保持原文。关键读数下方有「市场风险温度计」，综合 VIX、美国高收益债信用利差和加密恐惧贪婪指数，给出风险偏好、中性或风险规避。某一来源拉取失败时，该项显示暂无，其余板块照常生成。温度计下方有「黄金与美元周期」，对照黄金、美国 10 年期实际利率和美元指数。黄金与 DXY 复用跨资产快照已拉取的 Yahoo 序列。实际利率优先读取 FRED `DFII10`；若缺失则改用 `DGS10` 减 `T10YIE`，再不行则显示 TIP ETF 价格并标明为代理。面板给出 1日/1周/1月变动、60 日相关、可悬停或点按的指数化走势图，以及中英对照的周期解读。黄金与美元周期下方有 **宏观预测概率 (Polymarket)**，分区标明 **预测市场 · Polymarket**，列出下次美联储决议、美国衰退、通胀/CPI、关税或贸易政策等高成交宏观事件的即时概率、可用时的 24 小时变动、成交量和 Polymarket 链接。悬停、聚焦或点按「这些概率代表什么」可查看中英说明。数据在构建时取自 Polymarket 公开 Gamma API，无需 API key；接口失败时其余板块照常生成，该分区显示暂无。

## Quickstart

```bash
git clone https://github.com/macromeina/macro-pulse.git
cd macro-pulse
pip install -e .
# or: uv tool install .
macro-pulse brief
macro-pulse brief --format html --output index.html
```

Optional: set `FRED_API_KEY` if you prefer the official FRED JSON API. The public CSV path remains the default.

## Commands

```bash
macro-pulse yields
macro-pulse liquidity
macro-pulse markets
macro-pulse brief
macro-pulse tech
macro-pulse calendar
macro-pulse dashboard --output site
```

Useful flags:

| Flag | Commands | Meaning |
| --- | --- | --- |
| `--format table\|markdown\|json\|html` | `brief` (`html`); others: table/markdown/json | Rich tables (default), Markdown, JSON, or a self-contained HTML dashboard |
| `--output PATH` | all | Save Markdown/JSON/HTML to a file (`table` writes Markdown). `dashboard` treats this as a directory |
| `--tz America/New_York` | `brief`, `calendar`, `dashboard` | Timestamp and event timezone (default ET) |
| `--days N` | `calendar` | Window length when `--from`/`--to` are omitted (default 7) |
| `--from` / `--to` | `calendar` | Inclusive YYYY-MM-DD window |
| `--earnings-csv PATH` | `calendar`, `brief`, `dashboard` | Optional CSV of verified earnings dates |
| `--tickers AAPL,MSFT` | `markets`, `brief`, `dashboard` | Replace the default cross-asset watchlist |
| `--tickers +CL=F,+SI=F` | `markets`, `brief`, `dashboard` | Add tickers to the default cross-asset watchlist |
| `--tickers AMD,SMCI` | `tech` | Add custom Yahoo symbols to the selected sector preset |
| `--preset all\|tech-ai\|healthcare\|cybersecurity\|china-tech\|country-etfs` | `tech`, `brief`, `dashboard` | Choose a watchlist preset (default `all`, every group) |
| `--watchlist-tickers AMD,SMCI` | `brief`, `dashboard` | Add custom Yahoo symbols to the sector watchlist |
| `--tech-tickers NVDA,AMD` | `tech`, `brief`, `dashboard` | Replace the default tech/AI watchlist |
| `--tech-tickers +SNOW` | `tech`, `brief`, `dashboard` | Add tickers to the default tech/AI watchlist |
| `--healthcare-tickers LLY,UNH` | `tech`, `brief`, `dashboard` | Replace the default healthcare leaders |
| `--cyber-tickers PANW,CRWD` | `tech`, `brief`, `dashboard` | Replace the default cybersecurity leaders |
| `--china-tickers 0700.HK,9988.HK` | `tech`, `brief`, `dashboard` | Replace the default China Tech Leaders (Hong Kong, HKD) |
| `--country-etf-tickers EPU,EWY` | `tech`, `brief`, `dashboard` | Replace the default country ETFs |
| `--lang en\|zh` | `brief`, `tech`, `calendar`, `dashboard` | Default language for HTML/Markdown (`en`). The HTML dashboard still includes the EN / 中文 toggle |

Examples:

```bash
macro-pulse yields --format markdown
macro-pulse liquidity --format json
macro-pulse markets --tickers +CL=F
macro-pulse tech --format markdown
macro-pulse tech --preset healthcare --tickers AMD,SMCI
macro-pulse tech --preset china-tech
macro-pulse tech --preset country-etfs
macro-pulse brief --preset tech-ai --watchlist-tickers SMCI
macro-pulse brief --china-tickers 0700.HK,9988.HK
macro-pulse brief --tech-tickers +SNOW
macro-pulse brief --format markdown --output notes/morning-brief.md
macro-pulse brief --format html --output index.html
macro-pulse brief --format html --lang zh --output index.html
macro-pulse brief --format markdown --lang zh
macro-pulse calendar --days 7
macro-pulse calendar --from 2026-12-20 --to 2026-12-31 --format markdown
macro-pulse calendar --earnings-csv notes/earnings.csv --format json
macro-pulse dashboard --output site
macro-pulse brief --format json | jq .liquidity.net_liquidity_trillions
```

## Sample output

Table view (`macro-pulse brief`):

```text
Macro Pulse Morning Brief
Generated 2026-12-19 16:37 EST (America/New_York)
MacroMeina livestream prep

US Treasury Yield Curve
Tenor    Yield    Date         1D (bps)   5D (bps)
3M       4.40%    2026-12-17      +1.0       +4.0
2Y       4.81%    2026-12-17     +10.0       +3.0
10Y      4.99%    2026-12-17      +9.0       +6.0
30Y      5.38%    2026-12-17      +8.0       +8.0
10Y-2Y   0.17%    2026-12-18      -1.0       +3.0
10Y-3M   0.56%    2026-12-18      -3.0       +5.0
Curve status: Normal   10Y-2Y 0.17%   10Y-3M 0.56%

Fed Net Liquidity
WALCL - WTREGEN - RRPONTSYD
Net liquidity: 5.900 T USD (5,899.5 B USD)

Cross-Asset Markets
Asset        Last      1D      5D      1M     YTD
DXY         106.44   +0.37%  +0.88%  +2.49%  +8.30%
Gold      3,677.90   -1.52%  -1.76%  -1.71% -15.28%
BTC      47,165.50   +3.20%  +3.21% -23.81% -46.10%
S&P 500   7,301.33   +1.46%  +3.33%  -0.30%  +6.66%

Major FX Pairs
Pair       Last      1D      5D      1M     YTD
USD/JPY   157.42   +0.21%  -0.44%  +1.12%  +3.05%
USD/CNH   7.2841   -0.08%  +0.12%  -0.31%  -1.04%
EUR/USD   1.0842   +0.15%  +0.40%  -0.22%  +1.18%
GBP/USD   1.2735   -0.11%  +0.09%  +0.55%  +0.72%
```

Markdown view (`macro-pulse brief --format markdown`):

```markdown
# Macro Pulse Morning Brief

_Generated 2026-12-19 16:37 EST (America/New_York) for MacroMeina livestream prep._

## US Treasury Yield Curve

- Curve status: **Normal**
- 10Y-2Y: 0.17%
- 10Y-3M: 0.56%

| Tenor | Yield | Date | 1D (bps) | 5D (bps) |
| --- | ---: | --- | ---: | ---: |
| 10Y | 4.99% | 2026-12-17 | +9.0 | +6.0 |

## Fed Net Liquidity & Funding

- Formula: `WALCL - WTREGEN - RRPONTSYD`
- Net liquidity: **5.900 T USD** (5,899.5 B USD)

## Cross-Asset Markets

| Asset | Symbol | Last | 1D | 5D | 1M | YTD |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| S&P 500 | `^GSPC` | 7,301.33 | +1.46% | +3.33% | -0.30% | +6.66% |

## Major FX Pairs

| Pair | Symbol | Last | 1D | 5D | 1M | YTD |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| USD/JPY | `JPY=X` | 157.42 | +0.21% | -0.44% | +1.12% | +3.05% |
| EUR/USD | `EURUSD=X` | 1.0842 | +0.15% | +0.40% | -0.22% | +1.18% |
```

Live values change every session. Run the CLI for the current print.

## Data sources

### FRED (default: public CSV, no key)

`https://fred.stlouisfed.org/graph/fredgraph.csv?id=<SERIES_ID>`

If that public graph endpoint challenges or rejects the request, macro-pulse falls back to the St. Louis Fed ALFRED CSV mirror:

`https://alfred.stlouisfed.org/graph/alfredgraph.csv?id=<SERIES_ID>`

The CSV client uses a simple compatible User-Agent. Yahoo Finance requests use a standard browser-like User-Agent.

If `FRED_API_KEY` is set, macro-pulse uses:

`https://api.stlouisfed.org/fred/series/observations?series_id=<SERIES_ID>&api_key=...&file_type=json`

Missing FRED observations (`.` or blank) are skipped.

**Yields**

| Series | Meaning |
| --- | --- |
| `DGS3MO` | 3-month Treasury yield |
| `DGS2` | 2-year Treasury yield |
| `DGS10` | 10-year Treasury yield |
| `DGS30` | 30-year Treasury yield |
| `T10Y2Y` | 10-year minus 2-year spread |
| `T10Y3M` | 10-year minus 3-month spread |

Curve status uses the 10Y-2Y spread: **Inverted** if below 0, **Flat** if below 10 bp, otherwise **Normal**. Daily and weekly yield changes are reported in basis points. The dashboard chart plots the latest 3M/2Y/10Y/30Y curve and overlays the same tenors from 1 week ago and 1 month ago when those FRED prints exist.

**Gold, real yields, and the dollar**

| Series | Meaning |
| --- | --- |
| Yahoo `GC=F` | COMEX gold futures, reused from the cross-asset snapshot |
| Yahoo `DX-Y.NYB` | US Dollar Index, reused from the cross-asset snapshot |
| FRED `DFII10` | Market yield on 10-year TIPS |
| FRED `DGS10` − `T10YIE` | Fallback real-yield proxy when `DFII10` is missing |
| Yahoo `TIP` | Last-resort ETF price proxy, labeled as a price rather than a yield |

**Fed net liquidity**

| Series | Native FRED unit | Converted unit |
| --- | --- | --- |
| `WALCL` Fed total assets | millions USD | billions USD (`/ 1,000`) |
| `WTREGEN` Treasury General Account | millions USD | billions USD (`/ 1,000`) |
| `RRPONTSYD` overnight reverse repo | billions USD | billions USD (unchanged) |
| `SOFR` | percent | percent |
| `EFFR` | percent | percent |

```text
Net Liquidity (USD billions) = WALCL/1000 - WTREGEN/1000 - RRPONTSYD
```

Each component keeps its own latest observation date, because the Fed balance sheet and TGA are weekly while reverse repo is daily. 1-week and 4-week deltas rebuild net liquidity from the latest prints available on or before those lookback dates.

### Market risk thermometer

| Series / feed | Meaning |
| --- | --- |
| Yahoo `^VIX` | CBOE Volatility Index |
| FRED `BAMLH0A0HYM2` | ICE BofA US High Yield OAS, percent |
| `https://api.alternative.me/fng/?limit=2` | Crypto Fear & Greed Index, 0–100 |

Each print is mapped to a 0–100 risk-on score. VIX maps 12 → 100 and 32 → 0. HY OAS maps 2.50% → 100 and 7.50% → 0. Fear & Greed uses the published index, where higher is greed. The composite is the equal-weight average of the sources that printed: 60 or higher is Risk-On, below 40 is Risk-Off, otherwise Neutral. Regime labels: VIX and HY OAS use Calm / Elevated / Stress; Fear & Greed uses Fear / Neutral / Greed. No API key is required. A failed source is marked unavailable and does not stop the rest of the brief.

### Yahoo Finance (public chart endpoint)

`https://query1.finance.yahoo.com/v8/finance/chart/<SYMBOL>?range=1y&interval=1d`

Chart `meta` includes the price, volume, name, exchange, currency, and instrument type. It does not include market cap, revenue, net income, profit margin, P/E, or ETF assets. Those fields are read at build time from `https://query1.finance.yahoo.com/v10/finance/quoteSummary/<SYMBOL>` (a public cookie crumb, no API key) and stored in the dashboard. If that request fails, the written description still appears and the figures are omitted. Revenue and net income keep Yahoo's reporting currency, which can differ from the listing currency (Tencent quotes in HKD and reports in CNY). ETF fund size is `summaryDetail.totalAssets`. The fee table's `totalNetAssets` is not used.

Default watchlist:

| Symbol | Label |
| --- | --- |
| `DX-Y.NYB` | DXY |
| `GC=F` | Gold |
| `BTC-USD` | BTC |
| `^GSPC` | S&P 500 |
| `^NDX` | Nasdaq 100 |
| `^VIX` | VIX |

Major FX pairs (same Yahoo chart endpoint):

| Symbol | Pair | Last decimals |
| --- | --- | ---: |
| `JPY=X` | USD/JPY | 2 |
| `CNH=X` | USD/CNH | 4 |
| `CNY=X` | USD/CNY fallback when `CNH=X` is unavailable | 4 |
| `EURUSD=X` | EUR/USD | 4 |
| `GBPUSD=X` | GBP/USD | 4 |

Yahoo quotes `JPY=X` as USD/JPY and `CNH=X` as USD/CNH. If `CNH=X` has no usable price, the brief shows USD/CNY from `CNY=X` and notes the fallback. A pair that still fails stays `N/A`.

Default Tech & AI watchlist:

| Symbol | Name |
| --- | --- |
| `NVDA` | NVIDIA |
| `AAPL` | Apple |
| `MSFT` | Microsoft |
| `AMZN` | Amazon |
| `GOOGL` | Alphabet |
| `META` | Meta |
| `TSLA` | Tesla |
| `AVGO` | Broadcom |
| `TSM` | TSMC |
| `9984.T` | SoftBank Group (Tokyo, JPY) |
| `000660.KS` | SK Hynix (Korea, KRW) |
| `AMD` | AMD |
| `PLTR` | Palantir |
| `ORCL` | Oracle |

Healthcare Leaders (Top 3):

| Symbol | Name |
| --- | --- |
| `LLY` | Eli Lilly |
| `UNH` | UnitedHealth |
| `JNJ` | Johnson & Johnson |

Cybersecurity Leaders (Top 3):

| Symbol | Name |
| --- | --- |
| `PANW` | Palo Alto Networks |
| `CRWD` | CrowdStrike |
| `FTNT` | Fortinet |

China Tech Leaders (Hong Kong, HKD). Yahoo symbols keep the leading zero (`0700.HK`, not `700.HK`):

| Symbol | Name |
| --- | --- |
| `0700.HK` | Tencent (腾讯) |
| `9988.HK` | Alibaba (阿里巴巴) |
| `3690.HK` | Meituan (美团) |
| `1810.HK` | Xiaomi (小米) |
| `1211.HK` | BYD (比亚迪) |
| `9888.HK` | Baidu (百度) |
| `9618.HK` | JD.com (京东) |
| `9999.HK` | NetEase (网易) |
| `0981.HK` | SMIC (中芯国际) |
| `1024.HK` | Kuaishou (快手) |

Country ETFs (US-listed, USD). The five best 3-year performers as of 2026-12-21:

| Symbol | Name |
| --- | --- |
| `EPU` | iShares MSCI Peru |
| `EWY` | iShares MSCI South Korea |
| `COLO` | Global X MSCI Colombia |
| `EWT` | iShares MSCI Taiwan |
| `GREK` | Global X MSCI Greece |

Volume is formatted like `182.4M` and is share volume on that listing (成交量), not a USD notional. **Rel Vol / 量比** is the volume multiple (量倍): latest volume divided by the name's own 20-day average volume, so it stays comparable across HKD and USD names. Readings at or above `1.30x` are highlighted. The same columns are reused; there is no second volume or volume-multiple field.

The watchlist also shows **MACD** and **Vol/Price (量价)** for those names, including a custom ticker once its chart loads. MACD is the standard 12/26/9 histogram from the daily closes already fetched for returns. The cell shows the histogram. **Bull / 多头** means it is above zero, **Bear / 空头** means it is below zero, and **Cross up / 金叉** or **Cross down / 死叉** is the session the histogram changes sign. Vol/Price pairs the 1-day price move with whether volume is above, below, or level with the prior session: price up with volume up, price up with volume down, price down with volume up, or price down with volume down. A 1-day move smaller than 0.005% counts as flat. A session that has not closed yet can make volume look light. Missing inputs stay `N/A`.

Non-USD listings keep their Yahoo `meta.currency` (falling back to `JPY` for `.T`, `KRW` for `.KS`, and `HKD` for `.HK`). Prices render as `¥9,420 JPY` or `₩185,000 KRW` with 0 decimal places, and as `HK$349.40 HKD` with 2 decimal places. USD prices keep 2 decimal places and no currency suffix. Any other non-USD currency is shown as a code after the price, so a bare number is only used for USD.

Hong Kong's cash session closes at 16:00 HKT (03:00 ET). Daily bars for `.HK` names are that session (Yahoo stamps the bar at 09:30 HKT), and 1D / 5D / 1M / YTD use those bars. The same date handling already used for `9984.T` and `000660.KS` applies: the UTC calendar date of the bar matches the local session, so returns are not shifted onto the US close.

Returns:

- **1D**: latest price vs previous session close
- **5D**: latest price vs the close 5 observations earlier
- **1M**: latest price vs the last close on or before 30 calendar days ago
- **YTD**: latest price vs the last close on or before December 31 of the prior year

If one series or ticker fails, the brief still prints. The missing field shows `N/A` and a warning names the source.

### Daily top 3 global markets stories

The GitHub Pages dashboard rebuilds **Today's top 3 / 今日三大要闻** on each scheduled or manual Pages run. The picker prefers international macro and markets developments: central banks, rates, inflation and economic data, currencies, commodities, geopolitics that moves markets, and major market moves across the US, China, Europe, and Asia. Narrow single-company items rank lower unless the event itself is a broad market story.

Public RSS feeds, no key:

| Source | Feed |
| --- | --- |
| BBC Business | `https://feeds.bbci.co.uk/news/business/rss.xml` |
| CNBC World, Economy, Top News | CNBC public RSS |
| Google News markets search | `https://news.google.com/rss/search?q=when:1d+...` |
| Investing.com | `https://www.investing.com/rss/news.rss` |
| Federal Reserve press | `https://www.federalreserve.gov/feeds/press_all.xml` |
| ECB press | `https://www.ecb.europa.eu/rss/press.html` |

Stories from the last 36 hours are scored for market relevance, source, and recency, then de-duplicated so one event does not fill all three slots. The summary is the feed's own short description when it is usable; otherwise the headline is restated as one sentence. Article bodies are not copied. Headlines and summaries stay in the source language. If every feed fails, the dashboard still publishes and the news section shows a short note.

The morning brief also prints **Comparison highlights** when the fetched data supports them: the largest 1-day watchlist gainers and losers, relative volume at or above `1.30x`, and notable changes in 2Y/10Y/30Y yields, Fed net liquidity, and DXY versus the prior reading. Gainers and losers are ranked by percent change inside the selected preset, capped at three names each, so a higher HKD price does not outrank a larger USD percent move. If a print is missing, that highlight is omitted. Preset `all` is every group (Tech & AI, Healthcare Leaders, Cybersecurity Leaders, China Tech Leaders, Country ETFs), in that order. The original three lists and their members are unchanged.

### Macro prediction odds (Polymarket Gamma API, no key)

`https://gamma-api.polymarket.com/events`

The dashboard and morning brief read active macro events from Polymarket's public Gamma API. Tag queries cover Fed, Economy, Inflation, Recession, Tariffs, Macro, and CPI, and a public search fills in US recession, the next Fed decision, and US CPI when those events are missing from a tag page. Closed, archived, expired, noisy, and low-liquidity markets are dropped. Duplicate events are removed. The curated list prefers the next Fed decision, US recession odds, US inflation/CPI, and tariff or trade policy, then other high-volume macro events, capped at six. Each row keeps the Polymarket title, outcome probabilities, 24h probability change when `oneDayPriceChange` is present, volume, and `https://polymarket.com/event/<slug>`. Titles stay in Polymarket's original language. A failed or empty fetch does not stop the rest of the brief.

### AI token prices (OpenRouter, no key)

`https://openrouter.ai/api/v1/models`

The morning brief and dashboard price ten models. The lists live in `src/macro_pulse/ai_prices.py` (`TRACKED_MODELS`) and follow the Artificial Analysis Intelligence Index v5.1 as of 21 Dec 2026: the best published score for each model, closed-source and open-weight kept separate. Open-weight follows Artificial Analysis's downloadable-weights label, including restricted licenses. Tied scores keep Artificial Analysis source order.

| Group | Model | OpenRouter id |
| --- | --- | --- |
| Closed-source | Claude Opus 5.6 | `anthropic/claude-opus-5.6` |
| Closed-source | Claude Fable 5.2 | `anthropic/claude-fable-5.2` |
| Closed-source | GPT-6.3 Astra | `openai/gpt-6.3-astra` |
| Closed-source | Claude Sonnet 5.6 | `anthropic/claude-sonnet-5.6` |
| Closed-source | Gemini 4 Neon | `google/gemini-4-neon` |
| Open-source | Kimi K3.1 Pro | `moonshotai/kimi-k3.1-pro` |
| Open-source | DeepSeek V4.1 Flash 1214 | `deepseek/deepseek-v4.1-flash-1214` |
| Open-source | Mistral 5 Flash | `mistralai/mistral-5-flash` |
| Open-source | Amazon Ergo | `amazon/ergo-1.0` |
| Open-source | Mistral 5 Nano | `mistralai/mistral-5-nano` |

Only the base catalog id is used. Suffixes such as `:batch`, `:tee`, and `:free`, and alias ids starting with `~`, are skipped. `pricing.prompt` and `pricing.completion` are USD per token and are shown per 1 million tokens. A model that is missing from the catalog is shown as unavailable. A failed fetch does not reuse an older price and does not stop the rest of the brief. GitHub Pages rebuilds prices on the existing schedule.

## 中文说明：观察名单与对比要点

`macro-pulse tech --preset healthcare --tickers AMD,SMCI` 可切换医疗健康预设并追加自定义代码。`macro-pulse tech --preset china-tech` 查看中国科技（港股，价格为港元，16:00 香港时间收盘），`macro-pulse tech --preset country-etfs` 查看国家 ETF（美国上市，美元）。仪表盘上的预设选择和自定义代码会写入浏览器，并可通过 URL 参数分享，例如 `?preset=china-tech` 与 `?preset=country-etfs`。点「添加」会把新代码追加到已保存列表；中文逗号、`^VIX` 这类指数代码也会保存。加载失败或无效的代码会留在列表里并显示说明，可用「移除」删掉。预设「全部」包含每一组，各组单独成表；GitHub Pages 默认构建的就是这一份，页面上的预设只做筛选。对比要点只使用已拉取的真实数据，并按百分比排序；缺数则省略，不会补造数字。自定义代码仍走 `https://proxy.cors.dev/`，以便浏览器读取没有 CORS 头的 Yahoo 图表接口。观察名单另有 MACD（12/26/9 柱）和量价。成交量和量比沿用原来的计算：成交量是股数，量比（量倍）是最新成交量除以该股 20 日均量，不另起一列。

### Macro & earnings calendar

`macro-pulse calendar` and the brief/dashboard calendar section use official public schedules:

| Event | Source |
| --- | --- |
| CPI, PPI, Employment Situation | [BLS release calendar](https://www.bls.gov/schedule/) |
| FOMC decisions | [Federal Reserve FOMC calendar](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm) |
| GDP, PCE / personal income | [BEA release schedule](https://www.bea.gov/news/schedule) |
| Advance retail sales | [Census retail schedule](https://www.census.gov/retail/release_schedule.html) |
| Initial jobless claims | [DOL UI claims schedule](https://oui.doleta.gov/unemploy/claims_arch.asp) |

BLS and DOL often block non-browser clients. When a live fetch fails, macro-pulse falls back to the bundled 2026–2027 schedule in `src/macro_pulse/data/macro_schedule_2026_2027.json` (as of 2026-12-20) and keeps the source URL on every row. Dates are copied from those official pages; they are never invented.

Previous and actual values come from FRED/ALFRED when the series is available. Consensus is shown as `—` because a free official consensus feed is not available.

Earnings dates are listed only when a company has confirmed them. The bundled file `src/macro_pulse/data/earnings_schedule.json` (as of 2026-12-20) currently includes Johnson & Johnson’s confirmed 2027-01-26 call. Other tracked names can be added with `--earnings-csv`. Foreign announcement times are converted to ET when the local timezone is known.

## Development

```bash
pip install -e ".[dev]"
ruff check
pytest
```

CI runs `ruff check` and `pytest` on Python 3.10, 3.11, and 3.12. The dashboard behavior tests execute the generated page scripts with Node.js 20+.

See [CONTRIBUTING.md](CONTRIBUTING.md) for setup and pull requests, [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) for community standards, and [SECURITY.md](SECURITY.md) to report a vulnerability.

## Roadmap

- **Phase A:** yields, Fed net liquidity, cross-asset snapshot, combined morning brief
- **Major FX Pairs:** USD/JPY, USD/CNH (CNY fallback), EUR/USD, and GBP/USD on the brief and dashboard
- **Live dashboard:** self-contained HTML brief on GitHub Pages, with EN / 中文 switching and a Tech & AI watchlist
- **Phase B: Macro & Earnings Calendar** — CPI, NFP, FOMC, PCE, GDP, retail sales, jobless claims, and confirmed earnings in ET
- **v0.2.0:** watchlist presets, custom tickers, and comparison highlights
- **Market Risk Thermometer:** VIX, US high-yield OAS, and Crypto Fear & Greed on the dashboard and brief
- **v0.3.0:** Gold & Dollar Cycle, Polymarket Macro Prediction Odds, and One-Click PNG / X-Brief Export
- **Gold & Dollar Cycle:** gold versus the US 10-year real yield and DXY, with fallbacks when `DFII10` is missing
- **Macro Prediction Odds:** curated Polymarket probabilities for Fed decisions, recession, inflation, and trade policy
- **One-Click PNG / X-Brief Export:** copy a plain-text panel summary or download a 2× PNG card from the dashboard
- **Watchlists:** China Tech Leaders (Hong Kong, HKD) and Country ETFs (US-listed, USD) on the CLI and the Pages dashboard
- **Dashboard charts:** yield curve with 1-week / 1-month overlays and compact sparklines
- Later: richer curve analytics, liquidity impulse charts, and scheduled brief delivery

## License

MIT © 2026 Meina Zhou. See [CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), and [SECURITY.md](SECURITY.md).
