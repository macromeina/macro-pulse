# macro-pulse

Zero-config Python CLI for a daily macro morning brief: US Treasury yields, Fed net liquidity, and a cross-asset market snapshot.

Built and used by **Meina Zhou** for daily pre-livestream prep on the **MacroMeina** livestream:

- English YouTube: [https://www.youtube.com/@MacroMeina](https://www.youtube.com/@MacroMeina)
- Chinese YouTube: [https://www.youtube.com/@MacroMeinaCN](https://www.youtube.com/@MacroMeinaCN)
- X: [@MacroMeina](https://x.com/MacroMeina)

No API keys are required. FRED series come from the public CSV graph endpoint, and market quotes come from Yahoo Finance's public chart endpoint.

## Live Dashboard

Open the auto-updating brief in any browser:

**[https://macromeina.github.io/macro-pulse/](https://macromeina.github.io/macro-pulse/)**

The page is a self-contained HTML dashboard (inline CSS + SVG yield curve, no CDN). A built-in **EN / 中文** switcher in the header updates every label instantly, with no reload. Share [`?lang=zh`](https://macromeina.github.io/macro-pulse/?lang=zh) with the Chinese livestream audience and [`?lang=en`](https://macromeina.github.io/macro-pulse/?lang=en) (or the base URL) with the English audience. The choice is also remembered in the browser.

The header includes a compact YouTube creator strip for [YouTube @MacroMeina](https://www.youtube.com/@MacroMeina) and [中文频道 @MacroMeinaCN](https://www.youtube.com/@MacroMeinaCN). English leads with `@MacroMeina`; 中文 leads with `@MacroMeinaCN`. The dashboard also tracks sector watchlists — **Tech & AI**, **Healthcare Leaders**, and **Cybersecurity Leaders** — with last price, returns, volume, and relative volume. A preset selector switches All / Tech & AI / Healthcare / Cybersecurity, and a custom ticker box adds extra Yahoo symbols. Those choices are remembered in the browser and can be shared with [`?preset=healthcare&tickers=AMD,SMCI`](https://macromeina.github.io/macro-pulse/?preset=healthcare&tickers=AMD,SMCI). Custom tickers fetch the same public Yahoo Finance chart endpoint used by the CLI; invalid symbols are skipped. Yahoo’s chart endpoint does not send browser CORS headers, so the dashboard retries that same Yahoo URL through a public CORS bridge when a direct browser read is blocked. A **Comparison highlights** section lists watchlist 1-day gainers and losers, unusual relative volume, and notable yield, net liquidity, and DXY moves versus the prior reading when those prints exist. A bilingual **Upcoming Macro & Earnings Calendar / 本周宏观与财报日历** lists the next seven days of official macro releases and company-confirmed earnings in ET. An **AI Token Prices / AI Token 价格** section lists standard input and output prices, in USD per 1 million tokens, for five leading closed-source models and five leading open-weight models. Prices come from the public OpenRouter catalog at build time. If that fetch fails, the rest of the page still builds and the section shows those models as unavailable.

GitHub Actions rebuilds it on pushes to `main`, twice on weekdays, once on Saturday, and whenever you click **Run workflow**.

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

`macro-pulse` 是 Meina Zhou 为 MacroMeina 每日直播准备的开源命令行工具。默认无需 API key，即可拉取美债收益率曲线、美联储净流动性（`WALCL - WTREGEN - RRPONTSYD`）以及美元、黄金、比特币、标普、纳指和 VIX 等跨资产行情，并生成适合直播提纲、Notion 或 Substack 的 Markdown 早报。直播观众也可以直接打开网页仪表盘查看最新早报。仪表盘右上角提供 **EN / 中文** 切换；中文频道可分享 [https://macromeina.github.io/macro-pulse/?lang=zh](https://macromeina.github.io/macro-pulse/?lang=zh)。页面同时提供 YouTube 频道入口、热门 AI 与科技股追踪、观察名单预设与自定义代码，以及对比要点和本周宏观与财报日历（默认美东时间）。另有 **AI Token 价格** 分区，列出 5 个闭源与 5 个开源头部模型的标准输入/输出价格（每百万 token，美元），数据在构建时取自 OpenRouter 公开目录；拉取失败时其余板块照常生成，价格显示为暂无。可用 `?preset=healthcare&tickers=AMD,SMCI` 分享当前观察名单。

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
| `--preset all\|tech-ai\|healthcare\|cybersecurity` | `tech`, `brief`, `dashboard` | Choose a sector watchlist preset (default `all`) |
| `--watchlist-tickers AMD,SMCI` | `brief`, `dashboard` | Add custom Yahoo symbols to the sector watchlist |
| `--tech-tickers NVDA,AMD` | `tech`, `brief`, `dashboard` | Replace the default tech/AI watchlist |
| `--tech-tickers +SNOW` | `tech`, `brief`, `dashboard` | Add tickers to the default tech/AI watchlist |
| `--healthcare-tickers LLY,UNH` | `tech`, `brief`, `dashboard` | Replace the default healthcare leaders |
| `--cyber-tickers PANW,CRWD` | `tech`, `brief`, `dashboard` | Replace the default cybersecurity leaders |
| `--lang en\|zh` | `brief`, `tech`, `calendar`, `dashboard` | Default language for HTML/Markdown (`en`). The HTML dashboard still includes the EN / 中文 toggle |

Examples:

```bash
macro-pulse yields --format markdown
macro-pulse liquidity --format json
macro-pulse markets --tickers +CL=F
macro-pulse tech --format markdown
macro-pulse tech --preset healthcare --tickers AMD,SMCI
macro-pulse brief --preset tech-ai --watchlist-tickers SMCI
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

Curve status uses the 10Y-2Y spread: **Inverted** if below 0, **Flat** if below 10 bp, otherwise **Normal**. Daily and weekly yield changes are reported in basis points.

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

### Yahoo Finance (public chart endpoint)

`https://query1.finance.yahoo.com/v8/finance/chart/<SYMBOL>?range=1y&interval=1d`

Default watchlist:

| Symbol | Label |
| --- | --- |
| `DX-Y.NYB` | DXY |
| `GC=F` | Gold |
| `BTC-USD` | BTC |
| `^GSPC` | S&P 500 |
| `^NDX` | Nasdaq 100 |
| `^VIX` | VIX |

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

Volume is formatted like `182.4M`. **Rel Vol / 量比** is latest volume divided by the 20-day average volume. Readings at or above `1.30x` are highlighted.

Non-USD listings keep their Yahoo `meta.currency` (falling back to `JPY` for `.T` and `KRW` for `.KS`). Prices render as `¥9,420 JPY` or `₩185,000 KRW` with 0 decimal places, while USD prices keep 2 decimal places.

Returns:

- **1D**: latest price vs previous session close
- **5D**: latest price vs the close 5 observations earlier
- **1M**: latest price vs the last close on or before 30 calendar days ago
- **YTD**: latest price vs the last close on or before December 31 of the prior year

If one series or ticker fails, the brief still prints. The missing field shows `N/A` and a warning names the source.

The morning brief also prints **Comparison highlights** when the fetched data supports them: the largest 1-day watchlist gainers and losers, relative volume at or above `1.30x`, and notable changes in 2Y/10Y/30Y yields, Fed net liquidity, and DXY versus the prior reading. If a print is missing, that highlight is omitted.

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

`macro-pulse tech --preset healthcare --tickers AMD,SMCI` 可切换医疗健康预设并追加自定义代码。仪表盘上的预设选择和自定义代码会写入浏览器，并可通过 URL 参数分享。对比要点只使用已拉取的真实数据；缺数则省略，不会补造数字。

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

CI runs `ruff check` and `pytest` on Python 3.10, 3.11, and 3.12.

## Roadmap

- **Phase A:** yields, Fed net liquidity, cross-asset snapshot, combined morning brief
- **Live dashboard:** self-contained HTML brief on GitHub Pages, with EN / 中文 switching and a Tech & AI watchlist
- **Phase B: Macro & Earnings Calendar** — CPI, NFP, FOMC, PCE, GDP, retail sales, jobless claims, and confirmed earnings in ET
- **v0.2.0:** watchlist presets, custom tickers, and comparison highlights
- Later: richer curve analytics, liquidity impulse charts, and scheduled brief export

## License

MIT © 2026 Meina Zhou
