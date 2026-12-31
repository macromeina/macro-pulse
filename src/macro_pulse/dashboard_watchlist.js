(function () {
  var cfg = __MACRO_PULSE_WATCHLIST_CFG__;
  var TICKER_RE = /^\^?[A-Za-z0-9][A-Za-z0-9.^=-]{0,19}$/;
  var TOKEN_SPLIT = /[,，、;；\s]+/;
  var YAHOO_EXCHANGE_SUFFIXES = {
    AX: 1, AS: 1, AT: 1, BA: 1, BD: 1, BE: 1, BK: 1, BO: 1, BR: 1, CN: 1,
    CO: 1, DE: 1, DU: 1, F: 1, HA: 1, HE: 1, HK: 1, HM: 1, IL: 1, IR: 1,
    IS: 1, JK: 1, JO: 1, KL: 1, KQ: 1, KS: 1, L: 1, LS: 1, MC: 1, ME: 1,
    MI: 1, MU: 1, MX: 1, NE: 1, NS: 1, NZ: 1, OL: 1, PA: 1, PR: 1, SA: 1,
    SG: 1, SI: 1, SN: 1, SR: 1, SS: 1, ST: 1, SW: 1, SZ: 1, T: 1, TA: 1,
    TO: 1, TW: 1, TWO: 1, V: 1, VI: 1, WA: 1
  };
  var PRESET_TO_SECTOR = {
    "all": "all",
    "tech-ai": "tech",
    "healthcare": "healthcare",
    "cybersecurity": "cybersecurity",
    "china-tech": "china-tech",
    "country-etfs": "country-etfs"
  };
  var SECTOR_TO_PRESET = {
    "all": "all",
    "tech": "tech-ai",
    "healthcare": "healthcare",
    "cybersecurity": "cybersecurity",
    "china-tech": "china-tech",
    "country-etfs": "country-etfs"
  };
  var customRows = [];
  var desiredTickers = [];
  var loadGeneration = 0;

  function currentLang() {
    var lang = document.documentElement.lang === "zh-CN" ? "zh" : "en";
    try {
      var stored = window.localStorage.getItem("macro_pulse_lang");
      if (stored === "zh" || stored === "en") lang = stored;
    } catch (err) {}
    var params = new URLSearchParams(window.location.search);
    var q = params.get("lang");
    if (q === "zh" || q === "en") lang = q;
    return lang;
  }
  function dict() {
    var lang = currentLang();
    var strings = {
      en: {
        loading: "Loading custom tickers from Yahoo Finance…",
        invalid: "Invalid ticker: {symbol}",
        invalid_row: "This symbol is not a valid Yahoo ticker. It is still saved.",
        fetch_error: "Could not load {symbol} from Yahoo Finance.",
        fetch_row: "Could not load this ticker. It is still saved.",
        limit: "Custom ticker limit is {limit}. Remove some before adding more.",
        count: "{used} / {limit} saved",
        storage_error: "Could not save custom tickers in this browser. Free some storage and try again.",
        note: "Custom tickers load from the public Yahoo Finance chart endpoint. Every ticker you add is saved in this browser, including symbols that fail to load. Non-USD listings keep their own currency.",
        remove: "Remove",
        removeAria: "Remove {symbol}",
        clear: "Clear all",
        clearAria: "Clear all custom tickers",
        export: "Copy list",
        exportAria: "Copy custom ticker list",
        exported: "Ticker list copied.",
        import: "Import list",
        importAria: "Replace custom tickers with the pasted list",
        imported: "Imported {count} custom tickers.",
        import_empty: "Paste a ticker list into the box, then choose Import list.",
        asset: "Asset",
        symbol: "Symbol",
        last: "Last",
        d1: "1D",
        d5: "5D",
        m1: "1M",
        ytd: "YTD",
        volume: "Volume",
        relvol: "Rel Vol",
        macd: "MACD",
        volPrice: "Vol/Price",
        macd_cross_up: "Cross up",
        macd_cross_down: "Cross down",
        macd_bull: "Bull",
        macd_bear: "Bear",
        macd_flat: "Flat",
        price_up_vol_up: "Price up, vol up",
        price_up_vol_down: "Price up, vol down",
        price_up_vol_flat: "Price up, vol flat",
        price_down_vol_up: "Price down, vol up",
        price_down_vol_down: "Price down, vol down",
        price_down_vol_flat: "Price down, vol flat",
        price_flat_vol_up: "Price flat, vol up",
        price_flat_vol_down: "Price flat, vol down",
        price_flat_vol_flat: "Price flat, vol flat",
        gainer: "1-day gainer: {label} ({symbol}) {change}",
        loser: "1-day loser: {label} ({symbol}) {change}",
        rel: "Unusual relative volume: {label} ({symbol}) {rel}",
        yield: "{label} yield {change} vs prior reading",
        liquidity: "Fed net liquidity {change} vs prior reading",
        dxy: "DXY {change} vs prior reading",
        popClose: "Close",
        popSector: "Sector",
        popIndustry: "Industry",
        popMarketCap: "Market cap",
        popRevenue: "Revenue",
        popNetIncome: "Net income",
        popMargin: "Profit margin",
        popPe: "P/E",
        popFundFamily: "Fund family",
        popFundSize: "Fund size",
        popExpense: "Expense ratio",
        popUnavailable: "Unavailable",
        popNoDescription: "No short description is included for this symbol.",
        popNoFigures: "Fundamentals were not included for this symbol in this snapshot.",
        popQuoteAsOf: "Market cap and P/E as of {time}.",
        popQuoteMissing: "Yahoo did not provide an as-of time for the quote.",
        popFundamentalsAsOf: "Revenue, net income, and profit margin are through the quarter ended {date}.",
        popFundamentalsMissing: "Yahoo did not provide an as-of date for the reported fundamentals.",
        popEtfAsOf: "Fund size is Yahoo's latest reported total assets. Yahoo did not provide a separate as-of date.",
        popCurrencySplit: "Market cap is in {listing}. Revenue and net income are in {reporting}.",
        popListingCurrencyMissing: "Yahoo did not provide the listing currency for market cap.",
        popReportingCurrencyMissing: "Yahoo did not provide the reporting currency for revenue and net income.",
        popSource: "Description is maintained in macro-pulse. Figures come from Yahoo Finance quoteSummary and are saved when the page is built.",
        tipRelVolAria: "Explain Rel Vol",
        tipMacdAria: "Explain MACD",
        tipVolPriceAria: "Explain Vol/Price",
        tipMacdCellAria: "Show this row's MACD, signal, and histogram"
      },
      zh: {
        loading: "正在从 Yahoo Finance 加载自定义代码…",
        invalid: "无效代码：{symbol}",
        invalid_row: "这不是有效的 Yahoo 代码，但仍会保存。",
        fetch_error: "无法从 Yahoo Finance 加载 {symbol}。",
        fetch_row: "无法加载该代码，但仍会保存。",
        limit: "自定义代码上限为 {limit} 个。请先移除一些再添加。",
        count: "已保存 {used} / {limit}",
        storage_error: "无法在此浏览器保存自定义代码。请清理存储空间后重试。",
        note: "自定义代码从公开的 Yahoo Finance 图表接口加载。你添加的每个代码都会保存在这个浏览器里，加载失败的也会留下。非美元上市代码保留其交易货币。",
        remove: "移除",
        removeAria: "移除 {symbol}",
        clear: "全部清除",
        clearAria: "清除全部自定义代码",
        export: "复制列表",
        exportAria: "复制自定义代码列表",
        exported: "已复制代码列表。",
        import: "导入列表",
        importAria: "用粘贴的列表替换自定义代码",
        imported: "已导入 {count} 个自定义代码。",
        import_empty: "请先把代码列表粘贴到输入框，再点导入列表。",
        asset: "资产",
        symbol: "代码",
        last: "最新",
        d1: "1日",
        d5: "5日",
        m1: "1月",
        ytd: "年初至今",
        volume: "成交量",
        relvol: "量比",
        macd: "MACD",
        volPrice: "量价",
        macd_cross_up: "金叉",
        macd_cross_down: "死叉",
        macd_bull: "多头",
        macd_bear: "空头",
        macd_flat: "持平",
        price_up_vol_up: "价涨量增",
        price_up_vol_down: "价涨量缩",
        price_up_vol_flat: "价涨量平",
        price_down_vol_up: "价跌量增",
        price_down_vol_down: "价跌量缩",
        price_down_vol_flat: "价跌量平",
        price_flat_vol_up: "价平量增",
        price_flat_vol_down: "价平量缩",
        price_flat_vol_flat: "价平量平",
        gainer: "1日涨幅居前：{label}（{symbol}）{change}",
        loser: "1日跌幅居前：{label}（{symbol}）{change}",
        rel: "量比异常：{label}（{symbol}）{rel}",
        yield: "{label} 收益率 {change}，对比上一笔读数",
        liquidity: "美联储净流动性 {change}，对比上一笔读数",
        dxy: "DXY {change}，对比上一笔读数",
        popClose: "关闭",
        popSector: "行业板块",
        popIndustry: "细分行业",
        popMarketCap: "市值",
        popRevenue: "营收",
        popNetIncome: "净利润",
        popMargin: "利润率",
        popPe: "市盈率",
        popFundFamily: "基金公司",
        popFundSize: "基金规模",
        popExpense: "费用率",
        popUnavailable: "暂无",
        popNoDescription: "这份快照没有收录该代码的简介。",
        popNoFigures: "这份快照没有收录该代码的基本面数字。",
        popQuoteAsOf: "市值和市盈率截至 {time}。",
        popQuoteMissing: "Yahoo 没有提供行情的截止时间。",
        popFundamentalsAsOf: "营收、净利润和利润率截至最近报告季度 {date}。",
        popFundamentalsMissing: "Yahoo 没有提供财报数字的截止日期。",
        popEtfAsOf: "基金规模是 Yahoo 最近报告的总资产。Yahoo 没有另行提供截止日期。",
        popCurrencySplit: "市值以 {listing} 计价。营收和净利润以 {reporting} 计价。",
        popListingCurrencyMissing: "Yahoo 没有提供市值使用的交易货币。",
        popReportingCurrencyMissing: "Yahoo 没有提供营收和净利润使用的报告货币。",
        popSource: "简介由 macro-pulse 维护。数字来自 Yahoo Finance quoteSummary，在生成页面时写入。",
        tipRelVolAria: "解释量比",
        tipMacdAria: "解释 MACD",
        tipVolPriceAria: "解释量价",
        tipMacdCellAria: "查看本行的 MACD、信号线和柱状值"
      }
    };
    return strings[lang] || strings.en;
  }
  function fill(template, values) {
    return String(template).replace(/\{(\w+)\}/g, function (_, key) {
      return values[key] == null ? "" : String(values[key]);
    });
  }
  function normalizePreset(value) {
    if (!value) return null;
    var token = String(value).trim().toLowerCase().replace(/_/g, "-");
    if (token === "tech" || token === "tech-ai" || token === "ai") return "tech-ai";
    if (token === "healthcare" || token === "health") return "healthcare";
    if (token === "cyber" || token === "cybersecurity") return "cybersecurity";
    if (token === "china" || token === "china-tech" || token === "hk" || token === "hk-tech") {
      return "china-tech";
    }
    if (
      token === "country-etfs" || token === "country-etf" || token === "etf" ||
      token === "etfs" || token === "countries"
    ) {
      return "country-etfs";
    }
    if (token === "all") return "all";
    return null;
  }
  function queryValue(name) {
    try { return new URLSearchParams(window.location.search).get(name); }
    catch (err) { return null; }
  }
  function storedValue(key) {
    try { return window.localStorage.getItem(key); } catch (err) { return null; }
  }
  function backupKey() {
    return cfg.backupKey || (cfg.tickersKey + "_backup");
  }
  function cacheKey() {
    return cfg.cacheKey || "macro_pulse_ticker_cache";
  }
  function maxCustom() {
    var limit = Number(cfg.maxCustom);
    return limit > 0 ? limit : 80;
  }
  function evictTickerCache() {
    try { window.localStorage.removeItem(cacheKey()); } catch (err) {}
  }
  function storageSet(key, value) {
    try {
      window.localStorage.setItem(key, value);
      return true;
    } catch (err) {
      evictTickerCache();
      try {
        window.localStorage.removeItem(cacheKey());
      } catch (ignore) {}
      try {
        window.localStorage.setItem(key, value);
        return true;
      } catch (err2) {
        return false;
      }
    }
  }
  function encodeTickerStore(tickers) {
    return JSON.stringify({ v: 1, tickers: tickers });
  }
  function decodeTickerStore(raw) {
    if (raw == null) return null;
    var text = String(raw);
    if (!text) return [];
    var trimmed = text.replace(/^\s+|\s+$/g, "");
    if (trimmed.charAt(0) === "{" || trimmed.charAt(0) === "[") {
      try {
        var parsed = JSON.parse(trimmed);
        if (parsed && Array.isArray(parsed.tickers)) {
          return parsed.tickers.map(function (item) { return String(item); });
        }
        if (Array.isArray(parsed)) {
          return parsed.map(function (item) { return String(item); });
        }
      } catch (err) {
        return null;
      }
      return null;
    }
    return trimmed.split(",").map(function (part) {
      return part.trim();
    }).filter(Boolean);
  }
  function readStoredTickers() {
    var primary = decodeTickerStore(storedValue(cfg.tickersKey));
    if (primary) return primary;
    var backup = decodeTickerStore(storedValue(backupKey()));
    if (backup) return backup;
    return [];
  }
  function persistUrl(preset, tickers) {
    try {
      var url = new URL(window.location.href);
      if (preset && preset !== "all") url.searchParams.set("preset", preset);
      else url.searchParams.delete("preset");
      if (tickers.length) url.searchParams.set("tickers", tickers.join(","));
      else url.searchParams.delete("tickers");
      history.replaceState(null, "", url.pathname + url.search + url.hash);
    } catch (err) {}
  }
  function persistPreset(preset) {
    storageSet(cfg.presetKey, preset);
    persistUrl(preset, currentTickers());
  }
  function persistTickers(tickers) {
    var encoded = encodeTickerStore(tickers);
    var saved = storageSet(cfg.tickersKey, encoded);
    if (saved) storageSet(backupKey(), encoded);
    persistUrl(detectPresetSafe(), tickers);
    if (!saved) setStatus(dict().storage_error);
    return saved;
  }
  function persistWatchlist(preset, tickers) {
    storageSet(cfg.presetKey, preset);
    persistTickers(tickers);
    persistUrl(preset, tickers);
  }
  function detectPresetSafe() {
    try { return detectPreset(); } catch (err) { return "all"; }
  }
  function normalizeToken(part) {
    var token = String(part || "").trim();
    if (token.charAt(0) === "+") token = token.slice(1).trim();
    return token;
  }
  function canonicalSymbol(token) {
    return normalizeYahooSymbol(token);
  }
  function normalizeYahooSymbol(token) {
    var text = String(token || "").trim().toUpperCase();
    var dot = text.lastIndexOf(".");
    if (dot <= 0) return text;
    var base = text.slice(0, dot);
    var suffix = text.slice(dot + 1);
    if (
      base &&
      suffix.length >= 1 &&
      suffix.length <= 2 &&
      /^[A-Z]+$/.test(suffix) &&
      !YAHOO_EXCHANGE_SUFFIXES[suffix]
    ) {
      return base + "-" + suffix;
    }
    return text;
  }
  function parseTickers(raw, existing) {
    var kept = (existing || []).slice();
    var valid = [];
    var invalid = [];
    var overflow = [];
    var seen = {};
    kept.forEach(function (item) { seen[canonicalSymbol(item)] = true; });
    String(raw || "").split(TOKEN_SPLIT).forEach(function (part) {
      var token = normalizeToken(part);
      if (!token) return;
      var symbol = canonicalSymbol(token);
      var key = symbol;
      if (seen[key]) return;
      if (kept.length >= maxCustom()) {
        overflow.push(token);
        return;
      }
      seen[key] = true;
      if (!TICKER_RE.test(symbol)) {
        invalid.push(token);
        kept.push(token);
        return;
      }
      valid.push(symbol);
      kept.push(symbol);
    });
    return { kept: kept, valid: valid, invalid: invalid, overflow: overflow };
  }
  function parseStoredList(items) {
    return parseTickers((items || []).join(","), []);
  }
  function setStatus(text) {
    var node = document.querySelector("[data-custom-status]");
    if (node) node.textContent = text;
  }
  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }
  function applyPreset(preset, save) {
    preset = normalizePreset(preset) || "all";
    var select = document.querySelector("[data-preset-select]");
    if (select) select.value = preset;
    var sector = PRESET_TO_SECTOR[preset] || "all";
    var tabs = document.querySelectorAll("[data-sector-tab]");
    for (var i = 0; i < tabs.length; i++) {
      var active = tabs[i].getAttribute("data-sector-tab") === sector;
      if (active) tabs[i].classList.add("active");
      else tabs[i].classList.remove("active");
    }
    var panels = document.querySelectorAll("[data-sector-panel]");
    for (var j = 0; j < panels.length; j++) {
      var panelSector = panels[j].getAttribute("data-sector-panel");
      var show = panelSector === "custom"
        ? customRows.length > 0
        : (sector === "all" || panelSector === sector);
      if (show) panels[j].removeAttribute("hidden");
      else panels[j].setAttribute("hidden", "hidden");
    }
    if (save) persistPreset(preset);
    refreshHighlights();
  }
  function currentTickers() {
    return desiredTickers.slice();
  }
  function syncInput(clear) {
    var input = document.querySelector("[data-custom-input]");
    if (input && clear) input.value = "";
  }
  function syncClearButton() {
    var copy = dict();
    var empty = desiredTickers.length === 0;
    var clearBtn = document.querySelector("[data-custom-clear]");
    if (clearBtn) {
      clearBtn.textContent = copy.clear;
      clearBtn.setAttribute("aria-label", copy.clearAria);
      clearBtn.disabled = empty;
      if (empty) clearBtn.setAttribute("disabled", "disabled");
      else clearBtn.removeAttribute("disabled");
    }
    var exportBtn = document.querySelector("[data-custom-export]");
    if (exportBtn) {
      exportBtn.textContent = copy.export;
      exportBtn.setAttribute("aria-label", copy.exportAria);
      exportBtn.disabled = empty;
      if (empty) exportBtn.setAttribute("disabled", "disabled");
      else exportBtn.removeAttribute("disabled");
    }
    var importBtn = document.querySelector("[data-custom-import]");
    if (importBtn) {
      importBtn.textContent = copy.import;
      importBtn.setAttribute("aria-label", copy.importAria);
    }
    var count = document.querySelector("[data-custom-count]");
    if (count) {
      count.textContent = fill(copy.count, {
        used: String(desiredTickers.length),
        limit: String(maxCustom())
      });
    }
  }
  function commitTickers(tickers) {
    desiredTickers = tickers.slice();
    syncClearButton();
    persistTickers(desiredTickers);
  }
  function removeCustom(symbol) {
    var next = desiredTickers.filter(function (item) { return item !== symbol; });
    customRows = customRows.filter(function (row) { return row.symbol !== symbol; });
    commitTickers(next);
    renderCustomTable();
    refreshHighlights();
    if (!next.length) setStatus(dict().note);
  }
  function clearCustom() {
    loadGeneration += 1;
    customRows = [];
    commitTickers([]);
    syncInput(true);
    renderCustomTable();
    refreshHighlights();
    setStatus(dict().note);
  }
  function formatSigned(value, digits, suffix) {
    if (value == null || isNaN(value)) return "N/A";
    var n = Number(value);
    return (n > 0 ? "+" : "") + n.toFixed(digits) + (suffix || "");
  }
  function formatVolume(value) {
    if (value == null || isNaN(value)) return "N/A";
    var n = Number(value);
    var mag = Math.abs(n);
    if (mag >= 1e9) return (n / 1e9).toFixed(1) + "B";
    if (mag >= 1e6) return (n / 1e6).toFixed(1) + "M";
    if (mag >= 1e3) return (n / 1e3).toFixed(1) + "K";
    return n.toFixed(0);
  }
  function listingCurrency(currency, symbol) {
    var cur = (currency || "").toUpperCase();
    if (cur) return cur;
    var sym = String(symbol || "").toUpperCase();
    if (sym.slice(-2) === ".T") return "JPY";
    if (sym.slice(-3) === ".KS") return "KRW";
    if (sym.slice(-3) === ".HK") return "HKD";
    return "USD";
  }
  function formatPlain(price) {
    return Number(price).toLocaleString("en-US", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2
    });
  }
  function formatPrice(price, currency, symbol) {
    if (price == null || isNaN(price)) return "N/A";
    var cur = listingCurrency(currency, symbol);
    if (cur === "JPY") return "¥" + Math.round(price).toLocaleString("en-US") + " JPY";
    if (cur === "KRW") return "₩" + Math.round(price).toLocaleString("en-US") + " KRW";
    if (cur === "HKD") return "HK$" + formatPlain(price) + " HKD";
    if (cur !== "USD") return formatPlain(price) + " " + cur;
    return formatPlain(price);
  }
  function deltaClass(value) {
    if (value == null || value === 0) return "flat";
    return value > 0 ? "up" : "down";
  }
  function pctChange(latest, prior) {
    if (latest == null || prior == null || prior === 0) return null;
    return Math.round((latest / prior - 1) * 100 * 10000) / 10000;
  }
  var MACD_FAST = 12;
  var MACD_SLOW = 26;
  var MACD_SIGNAL = 9;
  var PRICE_FLAT_PCT = 0.005;
  function ema(values, period) {
    var out = [];
    var index;
    for (index = 0; index < values.length; index++) out.push(null);
    if (period < 1 || values.length < period) return out;
    var smoothing = 2 / (period + 1);
    var previous = 0;
    for (index = 0; index < period; index++) previous += values[index];
    previous = previous / period;
    out[period - 1] = previous;
    for (index = period; index < values.length; index++) {
      previous = values[index] * smoothing + previous * (1 - smoothing);
      out[index] = previous;
    }
    return out;
  }
  function macdState(histogram, previous) {
    if (Math.abs(histogram) < 1e-12) return "flat";
    if (previous != null && previous <= 0 && histogram > 0) return "cross_up";
    if (previous != null && previous >= 0 && histogram < 0) return "cross_down";
    return histogram > 0 ? "bull" : "bear";
  }
  function round6(value) {
    return Math.round(value * 1e6) / 1e6;
  }
  function computeMacd(closes) {
    var empty = { macd: null, signal: null, histogram: null, state: null };
    if (!closes || closes.length < MACD_SLOW) return empty;
    var fastEma = ema(closes, MACD_FAST);
    var slowEma = ema(closes, MACD_SLOW);
    var macdLine = [];
    for (var index = 0; index < closes.length; index++) {
      if (fastEma[index] == null || slowEma[index] == null) continue;
      macdLine.push(fastEma[index] - slowEma[index]);
    }
    if (macdLine.length < MACD_SIGNAL) return empty;
    var signalLine = ema(macdLine, MACD_SIGNAL);
    var last = macdLine.length - 1;
    if (signalLine[last] == null) return empty;
    var histogram = macdLine[last] - signalLine[last];
    var previous = null;
    if (last > 0 && signalLine[last - 1] != null) {
      previous = macdLine[last - 1] - signalLine[last - 1];
    }
    return {
      macd: round6(macdLine[last]),
      signal: round6(signalLine[last]),
      histogram: round6(histogram),
      state: macdState(histogram, previous)
    };
  }
  function priceDirection(change) {
    if (change == null || isNaN(change)) return null;
    if (Math.abs(change) < PRICE_FLAT_PCT) return "flat";
    return change > 0 ? "up" : "down";
  }
  function volumeDirection(latest, prior) {
    if (latest == null || prior == null || isNaN(latest) || isNaN(prior)) return null;
    if (latest > prior) return "up";
    if (latest < prior) return "down";
    return "flat";
  }
  function volumePriceState(change, latest, prior) {
    var price = priceDirection(change);
    var volume = volumeDirection(latest, prior);
    if (!price || !volume) return null;
    return "price_" + price + "_vol_" + volume;
  }
  function lastBarIsCurrent(bars, meta) {
    if (!bars.length) return false;
    if (meta.regularMarketTime == null) return true;
    var marketDay = new Date(Number(meta.regularMarketTime) * 1000).toISOString().slice(0, 10);
    return bars[bars.length - 1].date === marketDay;
  }
  function indicatorCloses(bars, meta) {
    var closes = bars.map(function (bar) { return bar.close; });
    var price = meta.regularMarketPrice != null ? Number(meta.regularMarketPrice) : null;
    if (price == null) return closes;
    if (!closes.length) return [price];
    if (lastBarIsCurrent(bars, meta)) {
      closes[closes.length - 1] = price;
      return closes;
    }
    closes.push(price);
    return closes;
  }
  function priorSessionVolume(bars, meta) {
    if (!bars.length) return null;
    var earlier = lastBarIsCurrent(bars, meta) ? bars.slice(0, -1) : bars;
    for (var index = earlier.length - 1; index >= 0; index--) {
      if (earlier[index].volume != null) return earlier[index].volume;
    }
    return null;
  }
  function formatMacd(value) {
    if (value == null || isNaN(value)) return "N/A";
    var magnitude = Math.abs(value);
    var digits = magnitude >= 100 ? 1 : (magnitude >= 1 ? 2 : 3);
    var sign = value < 0 ? "-" : "+";
    var parts = Math.abs(value).toFixed(digits).split(".");
    parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ",");
    return sign + parts.join(".");
  }
  function macdHistPct(histogram, price) {
    if (histogram == null || price == null) return null;
    var hist = Number(histogram);
    var last = Number(price);
    if (!isFinite(hist) || !isFinite(last) || last <= 0) return null;
    return (hist / last) * 100;
  }
  function formatMacdHistPct(histogram, price) {
    var pct = macdHistPct(histogram, price);
    if (pct == null || !isFinite(pct)) return "N/A";
    var sign = pct < 0 ? "-" : "+";
    return sign + Math.abs(pct).toFixed(2) + "%";
  }
  function formatMacdCell(row, copy) {
    if (row.macd_histogram == null || !row.macd_state) return '<td class="num">N/A</td>';
    var tone = "flat";
    if (row.macd_state === "bull" || row.macd_state === "cross_up") tone = "up";
    else if (row.macd_state === "bear" || row.macd_state === "cross_down") tone = "down";
    var label = copy["macd_" + row.macd_state] || row.macd_state;
    return '<td class="num ' + tone + ' ind" tabindex="0" data-macd-tip="1"' +
      ' data-macd-state="' + escapeHtml(row.macd_state) + '"' +
      ' data-macd="' + escapeHtml(formatMacd(row.macd)) + '"' +
      ' data-macd-signal="' + escapeHtml(formatMacd(row.macd_signal)) + '"' +
      ' data-macd-histogram="' + escapeHtml(formatMacd(row.macd_histogram)) + '"' +
      ' data-macd-hist-pct="' + escapeHtml(formatMacdHistPct(row.macd_histogram, row.price)) + '"' +
      ' aria-haspopup="dialog" aria-expanded="false" aria-controls="indicator-popover"' +
      ' aria-label="' + escapeHtml(copy.tipMacdCellAria) + '">' +
      formatMacd(row.macd_histogram) +
      '<span class="ind-tag">' + escapeHtml(label) + "</span></td>";
  }
  function colTipHeader(kind, label, aria) {
    return '<th><button type="button" class="col-tip" data-col-tip="' + kind +
      '" aria-haspopup="dialog" aria-expanded="false" aria-controls="indicator-popover"' +
      ' aria-label="' + escapeHtml(aria) + '">' + escapeHtml(label) + "</button></th>";
  }
  function formatVolumePriceCell(row, copy) {
    if (!row.volume_price) return '<td class="num">N/A</td>';
    var tone = "flat";
    if (row.volume_price === "price_up_vol_up") tone = "up";
    else if (row.volume_price === "price_down_vol_up") tone = "down";
    var label = copy[row.volume_price] || row.volume_price;
    return '<td class="num ' + tone + ' vp">' + escapeHtml(label) + "</td>";
  }
  function closeOnOrBefore(bars, asOf) {
    var chosen = null;
    for (var i = 0; i < bars.length; i++) {
      if (bars[i].date <= asOf) chosen = bars[i].close;
      else break;
    }
    return chosen;
  }
  function parseChart(payload, symbol) {
    var chart = payload && payload.chart;
    if (!chart) throw new Error("bad payload");
    if (chart.error) {
      var desc = chart.error.description || String(chart.error);
      throw new Error(desc);
    }
    var results = chart.result || [];
    if (!results.length) throw new Error("no result");
    var result = results[0];
    var meta = result.meta || {};
    var timestamps = result.timestamp || [];
    var quote = (((result.indicators || {}).quote) || [{}])[0] || {};
    var closes = quote.close || [];
    var volumes = quote.volume || [];
    var bars = [];
    for (var i = 0; i < timestamps.length; i++) {
      if (closes[i] == null) continue;
      var dt = new Date(Number(timestamps[i]) * 1000);
      var day = dt.toISOString().slice(0, 10);
      bars.push({
        date: day,
        close: Number(closes[i]),
        volume: volumes[i] == null ? null : Number(volumes[i])
      });
    }
    var price = meta.regularMarketPrice != null ? Number(meta.regularMarketPrice) : (bars.length ? bars[bars.length - 1].close : null);
    var marketTime = meta.regularMarketTime != null ? new Date(Number(meta.regularMarketTime) * 1000) : null;
    var latestDate = marketTime ? marketTime.toISOString().slice(0, 10) : (bars.length ? bars[bars.length - 1].date : null);
    var prior1d = null;
    if (bars.length) {
      var lastBarIsToday = marketTime && bars[bars.length - 1].date === marketTime.toISOString().slice(0, 10);
      if (lastBarIsToday && bars.length >= 2) prior1d = bars[bars.length - 2].close;
      else if (!lastBarIsToday) prior1d = bars[bars.length - 1].close;
      else if (bars.length >= 2) prior1d = bars[bars.length - 2].close;
    }
    var prior5d = bars.length >= 6 ? bars[bars.length - 6].close : null;
    var prior1m = null;
    var priorYtd = null;
    if (latestDate) {
      var latest = new Date(latestDate + "T00:00:00Z");
      var monthAgo = new Date(latest.getTime() - 30 * 86400000).toISOString().slice(0, 10);
      prior1m = closeOnOrBefore(bars, monthAgo);
      priorYtd = closeOnOrBefore(bars, String(latest.getUTCFullYear() - 1) + "-12-31");
    }
    var vols = bars.filter(function (bar) { return bar.volume != null; }).map(function (bar) { return bar.volume; });
    var latestVol = meta.regularMarketVolume != null ? Number(meta.regularMarketVolume) : (bars.length ? bars[bars.length - 1].volume : null);
    var avg = null;
    var rel = null;
    if (vols.length >= 20) {
      var sample = vols.slice(-20);
      avg = sample.reduce(function (a, b) { return a + b; }, 0) / 20;
      if (latestVol != null && avg) rel = Math.round((latestVol / avg) * 10000) / 10000;
    }
    var currency = listingCurrency(meta.currency, symbol);
    var change1d = pctChange(price, prior1d);
    var reading = computeMacd(indicatorCloses(bars, meta));
    return {
      symbol: symbol,
      label: meta.shortName || meta.longName || symbol,
      sector: "custom",
      price: price,
      currency: currency,
      change_1d_pct: change1d,
      change_5d_pct: pctChange(price, prior5d),
      change_1m_pct: pctChange(price, prior1m),
      change_ytd_pct: pctChange(price, priorYtd),
      volume: latestVol,
      rel_volume: rel,
      macd: reading.macd,
      macd_signal: reading.signal,
      macd_histogram: reading.histogram,
      macd_state: reading.state,
      volume_price: volumePriceState(change1d, latestVol, priorSessionVolume(bars, meta)),
      quote_as_of: marketTime ? marketTime.toISOString() : null
    };
  }
  function renderCustomTable() {
    var host = document.querySelector("[data-custom-table]");
    var panel = document.querySelector('[data-sector-panel="custom"]');
    if (!host) return;
    if (!customRows.length) {
      host.innerHTML = "";
      if (panel) panel.setAttribute("hidden", "hidden");
      refreshCompanyPopover();
      return;
    }
    if (panel) panel.removeAttribute("hidden");
    var copy = dict();
    var rows = customRows.map(function (row) {
      var hot = row.rel_volume != null && row.rel_volume >= cfg.relHot;
      var relClass = hot ? "num rel-hot" : "num";
      var change = row.change_1d_pct == null ? "" : String(row.change_1d_pct);
      var rel = row.rel_volume == null ? "" : String(row.rel_volume);
      var safeSymbol = escapeHtml(row.symbol);
      var safeLabel = escapeHtml(row.label);
      var safeQuote = escapeHtml(row.quote_as_of || "");
      var removeLabel = escapeHtml(fill(copy.removeAria, { symbol: row.symbol }));
      var note = "";
      if (row.error === "invalid") note = copy.invalid_row;
      else if (row.error === "fetch") note = copy.fetch_row;
      else if (row.pending) note = copy.loading;
      var noteHtml = note
        ? '<span class="custom-row-note">' + escapeHtml(note) + "</span>"
        : "";
      return '<tr data-watch-row="1" data-sector="custom" data-symbol="' + safeSymbol +
        '" data-label="' + safeLabel + '" data-change-1d="' + change +
        '" data-rel-volume="' + rel + '">' +
        '<td class="custom-asset"><button type="button" class="name-tip" data-symbol="' + safeSymbol +
        '" data-quote-as-of="' + safeQuote +
        '" aria-haspopup="dialog" aria-expanded="false" aria-controls="company-popover">' +
        safeLabel + "</button>" +
        '<button type="button" class="row-remove" data-remove-ticker="' + safeSymbol +
        '" aria-label="' + removeLabel + '">' + escapeHtml(copy.remove) + "</button>" +
        noteHtml + "</td>" +
        "<td><code>" + safeSymbol + "</code></td>" +
        '<td class="num">' + formatPrice(row.price, row.currency, row.symbol) + "</td>" +
        '<td class="num ' + deltaClass(row.change_1d_pct) + '">' + formatSigned(row.change_1d_pct, 2, "%") + "</td>" +
        '<td class="num ' + deltaClass(row.change_5d_pct) + '">' + formatSigned(row.change_5d_pct, 2, "%") + "</td>" +
        '<td class="num ' + deltaClass(row.change_1m_pct) + '">' + formatSigned(row.change_1m_pct, 2, "%") + "</td>" +
        '<td class="num ' + deltaClass(row.change_ytd_pct) + '">' + formatSigned(row.change_ytd_pct, 2, "%") + "</td>" +
        '<td class="num">' + formatVolume(row.volume) + "</td>" +
        '<td class="' + relClass + '">' + (row.rel_volume == null ? "N/A" : row.rel_volume.toFixed(2) + "x") + "</td>" +
        formatMacdCell(row, copy) +
        formatVolumePriceCell(row, copy) +
        "</tr>";
    }).join("");
    host.innerHTML = '<div class="table-wrap"><table><thead><tr>' +
      "<th>" + escapeHtml(copy.asset) + "</th><th>" + escapeHtml(copy.symbol) + "</th><th>" +
      escapeHtml(copy.last) + "</th><th>" + escapeHtml(copy.d1) + "</th><th>" + escapeHtml(copy.d5) +
      "</th><th>" + escapeHtml(copy.m1) + "</th><th>" + escapeHtml(copy.ytd) + "</th><th>" +
      escapeHtml(copy.volume) + "</th>" +
      colTipHeader("rel_vol", copy.relvol, copy.tipRelVolAria) +
      colTipHeader("macd", copy.macd, copy.tipMacdAria) +
      colTipHeader("vol_price", copy.volPrice, copy.tipVolPriceAria) +
      "</tr></thead><tbody>" + rows + "</tbody></table></div>";
    refreshCompanyPopover();
    refreshIndicatorPopover();
  }
  function visibleRows() {
    var preset = normalizePreset((document.querySelector("[data-preset-select]") || {}).value) || "all";
    var sector = PRESET_TO_SECTOR[preset] || "all";
    var rows = [];
    var seen = {};
    (cfg.bakedRows || []).forEach(function (row) {
      if (row.price == null) return;
      if (sector !== "all" && row.sector !== sector) return;
      rows.push(row);
      seen[row.symbol] = true;
    });
    customRows.forEach(function (row) {
      if (row.price != null && !seen[row.symbol]) rows.push(row);
    });
    return rows;
  }
  function refreshHighlights() {
    var list = document.querySelector("[data-highlight-list]");
    var section = document.getElementById("highlights");
    if (!list || !section) return;
    var copy = dict();
    var items = [];
    var rows = visibleRows().filter(function (row) { return row.change_1d_pct != null; });
    var gainers = rows.slice().sort(function (a, b) { return b.change_1d_pct - a.change_1d_pct; });
    var losers = rows.slice().sort(function (a, b) { return a.change_1d_pct - b.change_1d_pct; });
    gainers.slice(0, 3).forEach(function (row) {
      if (row.change_1d_pct > 0) items.push(fill(copy.gainer, {
        label: row.label, symbol: row.symbol, change: formatSigned(row.change_1d_pct, 2, "%")
      }));
    });
    losers.slice(0, 3).forEach(function (row) {
      if (row.change_1d_pct < 0) items.push(fill(copy.loser, {
        label: row.label, symbol: row.symbol, change: formatSigned(row.change_1d_pct, 2, "%")
      }));
    });
    visibleRows().filter(function (row) {
      return row.rel_volume != null && row.rel_volume >= cfg.relHot;
    }).sort(function (a, b) { return b.rel_volume - a.rel_volume; }).slice(0, 5).forEach(function (row) {
      items.push(fill(copy.rel, {
        label: row.label, symbol: row.symbol, rel: row.rel_volume.toFixed(2) + "x"
      }));
    });
    (cfg.macroHighlights || []).forEach(function (item) {
      if (item.kind === "yield") {
        items.push(fill(copy.yield, {
          label: item.label, change: formatSigned(item.change, 1, " bps")
        }));
      } else if (item.kind === "liquidity") {
        items.push(fill(copy.liquidity, { change: formatSigned(item.change, 1, " B") }));
      } else if (item.kind === "dxy") {
        items.push(fill(copy.dxy, { change: formatSigned(item.change, 2, "%") }));
      }
    });
    list.innerHTML = items.map(function (text) {
      var li = document.createElement("li");
      li.textContent = text;
      return li.outerHTML;
    }).join("");
    if (items.length) section.removeAttribute("hidden");
    else section.setAttribute("hidden", "hidden");
  }
  async function fetchChart(url, symbol) {
    var response = await fetch(url, { credentials: "omit" });
    var payload = await response.json().catch(function () { return null; });
    if (!response.ok || !payload) throw new Error("fetch failed");
    return parseChart(payload, symbol);
  }
  async function fetchTicker(symbol) {
    var yahooSymbol = normalizeYahooSymbol(symbol);
    var yahoo = cfg.yahooChartUrl.replace("{symbol}", encodeURIComponent(yahooSymbol)) +
      "?range=1y&interval=1d";
    // Yahoo's public chart endpoint omits CORS headers, so the browser reads the same
    // Yahoo URL through a public CORS bridge. Prices still come from Yahoo Finance.
    return await fetchChart("https://proxy.cors.dev/" + yahoo, symbol);
  }
  function emptyCustomRow(symbol, error) {
    return {
      symbol: symbol,
      label: symbol,
      sector: "custom",
      price: null,
      currency: null,
      change_1d_pct: null,
      change_5d_pct: null,
      change_1m_pct: null,
      change_ytd_pct: null,
      volume: null,
      rel_volume: null,
      macd: null,
      macd_signal: null,
      macd_histogram: null,
      macd_state: null,
      volume_price: null,
      quote_as_of: null,
      pending: !error,
      error: error || null
    };
  }
  function rowStatusMessage(copy) {
    var failed = [];
    var invalid = [];
    customRows.forEach(function (row) {
      if (row.error === "fetch") failed.push(row.symbol);
      if (row.error === "invalid") invalid.push(row.symbol);
    });
    if (invalid.length) return fill(copy.invalid, { symbol: invalid[0] });
    if (failed.length) return fill(copy.fetch_error, { symbol: failed[0] });
    return copy.note;
  }
  async function loadCustom(tickers) {
    var generation = ++loadGeneration;
    var requested = tickers.slice();
    var copy = dict();
    customRows = requested.map(function (symbol) {
      var valid = TICKER_RE.test(canonicalSymbol(symbol));
      return emptyCustomRow(symbol, valid ? null : "invalid");
    });
    renderCustomTable();
    refreshHighlights();
    syncClearButton();
    if (!requested.length) {
      setStatus(copy.note);
      return;
    }
    setStatus(copy.loading);
    for (var i = 0; i < requested.length; i++) {
      if (generation !== loadGeneration) return;
      var symbol = requested[i];
      if (desiredTickers.indexOf(symbol) === -1) continue;
      if (!TICKER_RE.test(canonicalSymbol(symbol))) continue;
      var row;
      try {
        row = await fetchTicker(symbol);
        row.pending = false;
        row.error = null;
      } catch (err) {
        if (generation !== loadGeneration) return;
        row = emptyCustomRow(symbol, "fetch");
      }
      if (generation !== loadGeneration) return;
      if (desiredTickers.indexOf(symbol) === -1) continue;
      for (var r = 0; r < customRows.length; r++) {
        if (customRows[r].symbol === symbol) customRows[r] = row;
      }
      renderCustomTable();
      refreshHighlights();
    }
    if (generation !== loadGeneration) return;
    setStatus(rowStatusMessage(copy));
    syncClearButton();
  }
  function detectPreset() {
    return normalizePreset(queryValue("preset")) || normalizePreset(storedValue(cfg.presetKey)) || "all";
  }
  function detectTickers() {
    var raw = queryValue("tickers");
    if (raw != null && String(raw).trim() !== "") return parseTickers(raw, []);
    var stored = readStoredTickers();
    var parsed = parseStoredList(stored);
    if (!parsed.kept.length) {
      var backup = decodeTickerStore(storedValue(backupKey()));
      if (backup && backup.length) parsed = parseStoredList(backup);
    }
    return parsed;
  }
  function applyTickerList(tickers, statusText) {
    commitTickers(tickers);
    loadCustom(tickers).then(function () {
      if (statusText) setStatus(statusText);
    });
    applyPreset(detectPreset(), false);
  }
  function statusAfterParse(parsed, copy) {
    if (parsed.overflow.length) {
      return fill(copy.limit, { limit: String(maxCustom()) });
    }
    if (parsed.invalid.length) {
      return fill(copy.invalid, { symbol: parsed.invalid[0] });
    }
    return "";
  }
  function copyTickerList() {
    var text = desiredTickers.join(", ");
    var copy = dict();
    function done() { setStatus(copy.exported); }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done).catch(function () {
        fallbackCopy(text);
        done();
      });
      return;
    }
    fallbackCopy(text);
    done();
  }
  function fallbackCopy(text) {
    var input = document.querySelector("[data-custom-input]");
    if (!input) return;
    var previous = input.value;
    input.value = text;
    try {
      input.select();
      document.execCommand("copy");
    } catch (err) {}
    input.value = previous;
  }
  function importTickerList() {
    var input = document.querySelector("[data-custom-input]");
    var copy = dict();
    var raw = input ? input.value : "";
    if (!String(raw || "").trim()) {
      setStatus(copy.import_empty);
      return;
    }
    var parsed = parseTickers(raw, []);
    syncInput(true);
    applyTickerList(parsed.kept, statusAfterParse(parsed, copy) || fill(copy.imported, {
      count: String(parsed.kept.length)
    }));
  }
  function restoreFromStorageEvent() {
    var stored = readStoredTickers();
    var parsed = parseStoredList(stored);
    if (parsed.kept.join(",") === desiredTickers.join(",")) return;
    desiredTickers = parsed.kept.slice();
    syncClearButton();
    persistUrl(detectPreset(), desiredTickers);
    loadCustom(desiredTickers);
    applyPreset(detectPreset(), false);
  }
  var select = document.querySelector("[data-preset-select]");
  if (select) {
    select.addEventListener("change", function () {
      applyPreset(select.value, true);
    });
  }
  var tabs = document.querySelectorAll("[data-sector-tab]");
  for (var t = 0; t < tabs.length; t++) {
    tabs[t].addEventListener("click", function (event) {
      var sector = event.currentTarget.getAttribute("data-sector-tab");
      applyPreset(SECTOR_TO_PRESET[sector] || "all", true);
    });
  }
  var form = document.querySelector("[data-custom-form]");
  if (form) {
    form.addEventListener("submit", function (event) {
      event.preventDefault();
      var input = document.querySelector("[data-custom-input]");
      var raw = input ? input.value : "";
      if (!String(raw || "").trim()) return;
      var parsed = parseTickers(raw, desiredTickers);
      var copy = dict();
      syncInput(true);
      applyTickerList(parsed.kept, statusAfterParse(parsed, copy));
    });
  }
  var exportBtn = document.querySelector("[data-custom-export]");
  if (exportBtn) {
    exportBtn.addEventListener("click", function () {
      if (exportBtn.disabled) return;
      copyTickerList();
    });
  }
  var importBtn = document.querySelector("[data-custom-import]");
  if (importBtn) {
    importBtn.addEventListener("click", function () {
      importTickerList();
    });
  }
  var langButtons = document.querySelectorAll(".lang-switch [data-lang]");
  for (var lb = 0; lb < langButtons.length; lb++) {
    langButtons[lb].addEventListener("click", function () {
      renderCustomTable();
      syncClearButton();
      refreshHighlights();
      refreshCompanyPopover();
      refreshIndicatorPopover();
      if (desiredTickers.length) setStatus(rowStatusMessage(dict()));
      else setStatus(dict().note);
    });
  }
  var customHost = document.querySelector("[data-custom-table]");
  if (customHost) {
    customHost.addEventListener("click", function (event) {
      var node = event.target;
      if (node && node.nodeType === 3) node = node.parentNode;
      var button = node && node.closest ? node.closest("[data-remove-ticker]") : null;
      if (!button || !customHost.contains(button)) return;
      var symbol = button.getAttribute("data-remove-ticker");
      if (symbol) removeCustom(symbol);
    });
  }
  var clearBtn = document.querySelector("[data-custom-clear]");
  if (clearBtn) {
    clearBtn.addEventListener("click", function () {
      if (clearBtn.disabled) return;
      clearCustom();
    });
  }
  var initial = detectTickers();
  desiredTickers = initial.kept.slice();
  syncInput(true);
  syncClearButton();
  applyPreset(detectPreset(), false);
  persistPreset(detectPreset());
  persistTickers(desiredTickers);
  if (initial.overflow.length) {
    setStatus(fill(dict().limit, { limit: String(maxCustom()) }));
  } else if (initial.invalid.length) {
    setStatus(fill(dict().invalid, { symbol: initial.invalid[0] }));
  }
  if (desiredTickers.length) {
    loadCustom(desiredTickers);
  }
  if (typeof window.addEventListener === "function") {
    window.addEventListener("storage", function (event) {
      if (!event) return;
      if (event.key && event.key !== cfg.tickersKey && event.key !== backupKey()) return;
      restoreFromStorageEvent();
    });
  }
  var companyPop = null;
  var companyBtn = null;
  var companySymbol = "";
  var companyPinned = false;
  var companyHovering = false;
  var companyHideTimer = null;

  function formatCompact(value, currency) {
    if (value == null || value === "" || isNaN(Number(value))) return null;
    var n = Number(value);
    var sign = n < 0 ? "-" : "";
    var abs = Math.abs(n);
    var scaled = abs;
    var suffix = "";
    if (abs >= 1e12) { scaled = abs / 1e12; suffix = "T"; }
    else if (abs >= 1e9) { scaled = abs / 1e9; suffix = "B"; }
    else if (abs >= 1e6) { scaled = abs / 1e6; suffix = "M"; }
    var digits = suffix ? 2 : 2;
    var text = sign + scaled.toLocaleString("en-US", {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits
    });
    return currency ? text + suffix + " " + currency : text + suffix;
  }
  function formatRatioPercent(value) {
    if (value == null || value === "" || isNaN(Number(value))) return null;
    return (Number(value) * 100).toFixed(2) + "%";
  }
  function formatMultiple(value) {
    if (value == null || value === "" || isNaN(Number(value))) return null;
    return Number(value).toFixed(2);
  }
  function formatQuoteTime(value) {
    if (!value) return "";
    var dt = new Date(value);
    if (isNaN(dt.getTime())) return String(value);
    return dt.toISOString().slice(0, 16).replace("T", " ") + " UTC";
  }
  function formatQuarterDay(value) {
    if (!value) return "";
    var text = String(value);
    if (/^\d{4}-\d{2}-\d{2}/.test(text)) return text.slice(0, 10);
    return formatQuoteTime(value).slice(0, 10);
  }
  function factValue(copy, formatted) {
    return formatted == null || formatted === "" ? copy.popUnavailable : formatted;
  }
  function addFact(list, label, value) {
    var dt = document.createElement("dt");
    dt.textContent = label;
    var dd = document.createElement("dd");
    dd.textContent = value;
    list.appendChild(dt);
    list.appendChild(dd);
  }
  function profileFor(symbol) {
    var profiles = cfg.profiles || {};
    return profiles[symbol] || null;
  }
  function findNameButton(symbol) {
    var buttons = document.querySelectorAll(".name-tip");
    for (var i = 0; i < buttons.length; i++) {
      if (buttons[i].getAttribute("data-symbol") === symbol) return buttons[i];
    }
    return null;
  }
  function renderCompanyPopover(button) {
    if (!companyPop || !button) return;
    var symbol = button.getAttribute("data-symbol") || "";
    var profile = profileFor(symbol);
    var copy = dict();
    var lang = currentLang();
    var title = document.getElementById("company-popover-title");
    var name = (button.textContent || "").replace(/\s+/g, " ").trim();
    if (title) {
      title.textContent = name && name !== symbol ? name + " (" + symbol + ")" : symbol;
    }
    var closeBtn = companyPop.querySelector("[data-pop-close]");
    if (closeBtn) closeBtn.setAttribute("aria-label", copy.popClose);
    var desc = companyPop.querySelector("[data-pop-desc]");
    var description = "";
    if (profile) {
      description = lang === "zh"
        ? (profile.descriptionZh || profile.descriptionEn || "")
        : (profile.descriptionEn || profile.descriptionZh || "");
    }
    if (desc) desc.textContent = description || copy.popNoDescription;
    var facts = companyPop.querySelector("[data-pop-facts]");
    if (facts) {
      while (facts.firstChild) facts.removeChild(facts.firstChild);
      var kind = profile && profile.kind ? profile.kind : "unknown";
      if (kind === "equity") {
        var sector = lang === "zh" && profile.sectorZh ? profile.sectorZh : profile.sector;
        var industry = lang === "zh" && profile.industryZh ? profile.industryZh : profile.industry;
        addFact(facts, copy.popSector, factValue(copy, sector));
        addFact(facts, copy.popIndustry, factValue(copy, industry));
        addFact(facts, copy.popMarketCap, factValue(copy, formatCompact(profile.marketCap, profile.priceCurrency)));
        addFact(facts, copy.popRevenue, factValue(copy, formatCompact(profile.revenue, profile.financialCurrency)));
        addFact(facts, copy.popNetIncome, factValue(copy, formatCompact(profile.netIncome, profile.financialCurrency)));
        addFact(facts, copy.popMargin, factValue(copy, formatRatioPercent(profile.profitMargin)));
        addFact(facts, copy.popPe, factValue(copy, formatMultiple(profile.trailingPe)));
      } else if (kind === "etf") {
        var assetsCurrency = profile.fundAssetsCurrency || profile.priceCurrency;
        addFact(facts, copy.popFundFamily, factValue(copy, profile.fundFamily));
        addFact(facts, copy.popFundSize, factValue(copy, formatCompact(profile.fundAssets, assetsCurrency)));
        addFact(facts, copy.popExpense, factValue(copy, formatRatioPercent(profile.expenseRatio)));
      }
    }
    var notes = [];
    var kindName = profile && profile.kind ? profile.kind : "unknown";
    if (!profile || kindName === "unknown") notes.push(copy.popNoFigures);
    var quoteAsOf = button.getAttribute("data-quote-as-of") || (profile && profile.quoteAsOf) || "";
    if (kindName === "equity" && profile) {
      var hasQuoteFig = profile.marketCap != null || profile.trailingPe != null;
      var hasReported = profile.revenue != null || profile.netIncome != null || profile.profitMargin != null;
      if (hasQuoteFig && quoteAsOf) notes.push(fill(copy.popQuoteAsOf, { time: formatQuoteTime(quoteAsOf) }));
      else if (hasQuoteFig) notes.push(copy.popQuoteMissing);
      if (hasReported && profile.fundamentalsAsOf) {
        notes.push(fill(copy.popFundamentalsAsOf, { date: formatQuarterDay(profile.fundamentalsAsOf) }));
      } else if (hasReported) notes.push(copy.popFundamentalsMissing);
      if (hasQuoteFig && !profile.priceCurrency) notes.push(copy.popListingCurrencyMissing);
      if ((profile.revenue != null || profile.netIncome != null) && !profile.financialCurrency) {
        notes.push(copy.popReportingCurrencyMissing);
      }
      if (profile.priceCurrency && profile.financialCurrency && profile.priceCurrency !== profile.financialCurrency &&
          (profile.marketCap != null || profile.revenue != null || profile.netIncome != null)) {
        notes.push(fill(copy.popCurrencySplit, {
          listing: profile.priceCurrency,
          reporting: profile.financialCurrency
        }));
      }
    } else if (kindName === "etf" && profile && (profile.fundAssets != null || profile.expenseRatio != null)) {
      notes.push(copy.popEtfAsOf);
    }
    notes.push(copy.popSource);
    var note = companyPop.querySelector("[data-pop-note]");
    if (note) note.textContent = notes.join(" ");
  }
  function placeCompanyPopover(button) {
    if (!companyPop || !button) return;
    var rect = button.getBoundingClientRect();
    var margin = 8;
    var gap = 8;
    companyPop.style.maxHeight = "460px";
    var width = companyPop.offsetWidth;
    var left = rect.left;
    if (left + width > window.innerWidth - margin) left = window.innerWidth - width - margin;
    if (left < margin) left = margin;
    var spaceBelow = Math.max(0, window.innerHeight - rect.bottom - gap);
    var spaceAbove = Math.max(0, rect.top - gap);
    var openBelow = spaceBelow >= spaceAbove;
    var available = Math.min(460, openBelow ? spaceBelow : spaceAbove);
    companyPop.style.maxHeight = Math.max(80, available) + "px";
    var height = companyPop.offsetHeight;
    var top = openBelow ? rect.bottom + gap : rect.top - height - gap;
    companyPop.style.left = left + "px";
    companyPop.style.top = top + "px";
  }
  function hideCompanyPopover() {
    if (!companyPop) return;
    companyPop.hidden = true;
    if (companyBtn) companyBtn.setAttribute("aria-expanded", "false");
    companyBtn = null;
    companySymbol = "";
    companyPinned = false;
    companyHovering = false;
  }
  function showCompanyPopover(button, pin) {
    if (!companyPop || !button) return;
    hideIndicatorPopover();
    var switched = companyBtn && companyBtn !== button;
    if (switched) companyBtn.setAttribute("aria-expanded", "false");
    if (pin) companyPinned = true;
    else if (switched) companyPinned = false;
    companyBtn = button;
    companySymbol = button.getAttribute("data-symbol") || "";
    var pre = button.getBoundingClientRect();
    if (pre.top < 72 || window.innerHeight - pre.bottom < 240) {
      try { button.scrollIntoView({ block: "center", inline: "nearest" }); }
      catch (err) {}
    }
    renderCompanyPopover(button);
    companyPop.hidden = false;
    button.setAttribute("aria-expanded", "true");
    placeCompanyPopover(button);
  }
  function scheduleHideCompanyPopover() {
    clearTimeout(companyHideTimer);
    companyHideTimer = setTimeout(function () {
      if (companyPinned || companyHovering) return;
      var active = document.activeElement;
      if (active && active.closest && companyPop &&
          (active.closest(".name-tip") === companyBtn || companyPop.contains(active))) return;
      hideCompanyPopover();
    }, 160);
  }
  function refreshCompanyPopover() {
    if (!companyPop || companyPop.hidden || !companySymbol) return;
    var button = findNameButton(companySymbol);
    if (!button) {
      hideCompanyPopover();
      return;
    }
    companyBtn = button;
    renderCompanyPopover(button);
    placeCompanyPopover(button);
  }
  function initCompanyPopover() {
    companyPop = document.getElementById("company-popover");
    if (!companyPop || typeof document.addEventListener !== "function") return;
    document.addEventListener("mouseover", function (event) {
      var target = event.target;
      if (!target || !target.closest) return;
      if (target.closest("#company-popover")) {
        companyHovering = true;
        clearTimeout(companyHideTimer);
        return;
      }
      var btn = target.closest(".name-tip");
      if (!btn) return;
      companyHovering = true;
      clearTimeout(companyHideTimer);
      if (companyBtn !== btn || companyPop.hidden) showCompanyPopover(btn, false);
    });
    document.addEventListener("mouseout", function (event) {
      var target = event.target;
      if (!target || !target.closest) return;
      var fromBtn = target.closest(".name-tip");
      var fromPop = target.closest("#company-popover");
      if (!fromBtn && !fromPop) return;
      var next = event.relatedTarget;
      if (next && next.closest &&
          (next.closest("#company-popover") || next.closest(".name-tip") === (fromBtn || companyBtn))) {
        return;
      }
      companyHovering = false;
      scheduleHideCompanyPopover();
    });
    document.addEventListener("focusin", function (event) {
      var btn = event.target && event.target.closest && event.target.closest(".name-tip");
      if (!btn) return;
      showCompanyPopover(btn, false);
    });
    document.addEventListener("focusout", function (event) {
      var next = event.relatedTarget;
      if (next && next.closest && (next.closest(".name-tip") || next.closest("#company-popover"))) return;
      scheduleHideCompanyPopover();
    });
    document.addEventListener("click", function (event) {
      var target = event.target;
      if (!target || !target.closest) return;
      if (target.closest("[data-pop-close]")) {
        event.preventDefault();
        hideCompanyPopover();
        return;
      }
      var btn = target.closest(".name-tip");
      if (btn) {
        event.preventDefault();
        if (companyPinned && companyBtn === btn) hideCompanyPopover();
        else showCompanyPopover(btn, true);
        return;
      }
      if (target.closest("#company-popover")) return;
      if (companyPinned) hideCompanyPopover();
    });
    document.addEventListener("keydown", function (event) {
      if (event.key !== "Escape" || !companyPop || companyPop.hidden) return;
      hideCompanyPopover();
    });
    window.addEventListener("resize", function () {
      if (companyPop && !companyPop.hidden && companyBtn) placeCompanyPopover(companyBtn);
    });
    window.addEventListener("scroll", function () {
      if (companyPop && !companyPop.hidden && companyBtn) placeCompanyPopover(companyBtn);
    }, true);
  }
  var indicatorPop = null;
  var indicatorTrigger = null;
  var indicatorPinned = false;
  var indicatorHovering = false;
  var indicatorHideTimer = 0;
  var indicatorIgnoreHoverUntil = 0;
  function tipCopy(key) {
    var node = document.querySelector('[data-tip-copy="' + key + '"]');
    if (!node) return "";
    return String(node.textContent || "").replace(/\s+/g, " ").trim();
  }
  function indicatorTriggerFrom(node) {
    if (!node || !node.closest) return null;
    return node.closest("[data-col-tip], [data-macd-tip]");
  }
  function renderIndicatorPopover(trigger) {
    if (!indicatorPop || !trigger) return;
    var body = indicatorPop.querySelector("[data-indicator-body]");
    if (!body) return;
    var kind = trigger.getAttribute("data-col-tip");
    if (kind) {
      body.textContent = tipCopy("tip." + kind);
      return;
    }
    var state = trigger.getAttribute("data-macd-state") || "";
    var heading = tipCopy("macd." + state);
    var explain = tipCopy("tip.macd." + state);
    var lines = [];
    if (heading && explain) lines.push(heading + " — " + explain);
    else if (explain) lines.push(explain);
    else if (heading) lines.push(heading);
    lines.push(tipCopy("tip.macd.line") + " " + (trigger.getAttribute("data-macd") || "N/A"));
    lines.push(
      tipCopy("tip.macd.signal") + " " + (trigger.getAttribute("data-macd-signal") || "N/A")
    );
    lines.push(
      tipCopy("tip.macd.hist") + " " + (trigger.getAttribute("data-macd-histogram") || "N/A")
    );
    lines.push(
      tipCopy("tip.macd.hist_pct") + " " + (trigger.getAttribute("data-macd-hist-pct") || "N/A")
    );
    body.textContent = lines.join("\n");
  }
  function placeIndicatorPopover(trigger) {
    if (!indicatorPop || !trigger || typeof trigger.getBoundingClientRect !== "function") return;
    var rect = trigger.getBoundingClientRect();
    var margin = 8;
    var gap = 8;
    indicatorPop.style.maxHeight = "";
    var width = indicatorPop.offsetWidth;
    var left = rect.left;
    if (left + width > window.innerWidth - margin) left = window.innerWidth - width - margin;
    if (left < margin) left = margin;
    var spaceBelow = Math.max(0, window.innerHeight - rect.bottom - gap);
    var spaceAbove = Math.max(0, rect.top - gap);
    var openBelow = spaceBelow >= spaceAbove;
    var available = Math.min(320, openBelow ? spaceBelow : spaceAbove);
    indicatorPop.style.maxHeight = Math.max(80, available) + "px";
    var height = indicatorPop.offsetHeight;
    var top = openBelow ? rect.bottom + gap : rect.top - height - gap;
    if (top + height > window.innerHeight - margin) top = window.innerHeight - height - margin;
    if (top < margin) top = margin;
    indicatorPop.style.left = left + "px";
    indicatorPop.style.top = top + "px";
  }
  function hideIndicatorPopover(fromPointer) {
    if (!indicatorPop) return;
    indicatorPop.hidden = true;
    if (indicatorTrigger) indicatorTrigger.setAttribute("aria-expanded", "false");
    indicatorTrigger = null;
    indicatorPinned = false;
    indicatorHovering = false;
    if (fromPointer) indicatorIgnoreHoverUntil = Date.now() + 120;
  }
  function showIndicatorPopover(trigger, pin) {
    if (!indicatorPop || !trigger) return;
    hideCompanyPopover();
    var switched = indicatorTrigger && indicatorTrigger !== trigger;
    if (switched) indicatorTrigger.setAttribute("aria-expanded", "false");
    if (pin) indicatorPinned = true;
    else if (switched) indicatorPinned = false;
    indicatorTrigger = trigger;
    renderIndicatorPopover(trigger);
    indicatorPop.hidden = false;
    trigger.setAttribute("aria-expanded", "true");
    placeIndicatorPopover(trigger);
  }
  function scheduleHideIndicatorPopover() {
    clearTimeout(indicatorHideTimer);
    indicatorHideTimer = setTimeout(function () {
      if (indicatorPinned || indicatorHovering) return;
      var active = document.activeElement;
      if (active && indicatorPop &&
          (active === indicatorTrigger || indicatorPop.contains(active))) return;
      hideIndicatorPopover();
    }, 160);
  }
  function refreshIndicatorPopover() {
    if (!indicatorPop || indicatorPop.hidden || !indicatorTrigger) return;
    var host = document.body || document.documentElement;
    if (host && host.contains && !host.contains(indicatorTrigger)) {
      hideIndicatorPopover();
      return;
    }
    renderIndicatorPopover(indicatorTrigger);
    placeIndicatorPopover(indicatorTrigger);
  }
  function initIndicatorPopover() {
    indicatorPop = document.getElementById("indicator-popover");
    if (!indicatorPop || typeof document.addEventListener !== "function") return;
    document.addEventListener("mouseover", function (event) {
      var target = event.target;
      if (!target || !target.closest) return;
      if (target.closest("#indicator-popover")) {
        indicatorHovering = true;
        clearTimeout(indicatorHideTimer);
        return;
      }
      var trigger = indicatorTriggerFrom(target);
      if (!trigger) return;
      if (Date.now() < indicatorIgnoreHoverUntil) return;
      indicatorHovering = true;
      clearTimeout(indicatorHideTimer);
      if (indicatorTrigger !== trigger || indicatorPop.hidden) showIndicatorPopover(trigger, false);
    });
    document.addEventListener("mouseout", function (event) {
      var target = event.target;
      if (!target || !target.closest) return;
      var fromTrigger = indicatorTriggerFrom(target);
      var fromPop = target.closest("#indicator-popover");
      if (!fromTrigger && !fromPop) return;
      var next = event.relatedTarget;
      if (next && next.closest &&
          (next.closest("#indicator-popover") ||
            indicatorTriggerFrom(next) === (fromTrigger || indicatorTrigger))) {
        return;
      }
      indicatorHovering = false;
      scheduleHideIndicatorPopover();
    });
    document.addEventListener("focusin", function (event) {
      var trigger = indicatorTriggerFrom(event.target);
      if (!trigger) return;
      showIndicatorPopover(trigger, false);
    });
    document.addEventListener("focusout", function (event) {
      var next = event.relatedTarget;
      if (next && next.closest &&
          (indicatorTriggerFrom(next) || next.closest("#indicator-popover"))) return;
      scheduleHideIndicatorPopover();
    });
    document.addEventListener("click", function (event) {
      var target = event.target;
      if (!target || !target.closest) return;
      var trigger = indicatorTriggerFrom(target);
      if (trigger) {
        event.preventDefault();
        if (indicatorPinned && indicatorTrigger === trigger) hideIndicatorPopover(true);
        else showIndicatorPopover(trigger, true);
        return;
      }
      if (target.closest("#indicator-popover")) return;
      if (target.closest(".lang-switch")) {
        refreshIndicatorPopover();
        return;
      }
      if (indicatorPinned) hideIndicatorPopover(true);
    });
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && indicatorPop && !indicatorPop.hidden) {
        hideIndicatorPopover();
        return;
      }
      if (event.key !== "Enter" && event.key !== " ") return;
      var trigger = indicatorTriggerFrom(event.target);
      if (!trigger || trigger.tagName === "BUTTON") return;
      event.preventDefault();
      if (indicatorPinned && indicatorTrigger === trigger) hideIndicatorPopover();
      else showIndicatorPopover(trigger, true);
    });
    window.addEventListener("resize", function () {
      if (indicatorPop && !indicatorPop.hidden && indicatorTrigger) {
        placeIndicatorPopover(indicatorTrigger);
      }
    });
    window.addEventListener("scroll", function () {
      if (indicatorPop && !indicatorPop.hidden && indicatorTrigger) {
        placeIndicatorPopover(indicatorTrigger);
      }
    }, true);
    if (typeof MutationObserver === "function" && document.documentElement) {
      var langWatch = new MutationObserver(function () {
        refreshIndicatorPopover();
      });
      langWatch.observe(document.documentElement, {
        attributes: true,
        attributeFilter: ["lang"]
      });
    }
  }
  initCompanyPopover();
  initIndicatorPopover();
  if (typeof process !== "undefined" && process.versions && process.versions.node) {
    globalThis.__macroPulseIndicators = {
      computeMacd: computeMacd,
      volumePriceState: volumePriceState,
      formatMacd: formatMacd,
      formatMacdHistPct: formatMacdHistPct
    };
  }
})();