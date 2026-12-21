(function () {
  var cfg = __MACRO_PULSE_WATCHLIST_CFG__;
  var TICKER_RE = /^[A-Za-z0-9][A-Za-z0-9.^=-]{0,19}$/;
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

  function dict() {
    var lang = document.documentElement.lang === "zh-CN" ? "zh" : "en";
    try {
      var stored = window.localStorage.getItem("macro_pulse_lang");
      if (stored === "zh" || stored === "en") lang = stored;
    } catch (err) {}
    var params = new URLSearchParams(window.location.search);
    var q = params.get("lang");
    if (q === "zh" || q === "en") lang = q;
    var strings = {
      en: {
        loading: "Loading custom tickers from Yahoo Finance…",
        invalid: "Invalid ticker: {symbol}",
        fetch_error: "Could not load {symbol} from Yahoo Finance.",
        limit: "Custom ticker limit reached.",
        note: "Custom tickers load from the public Yahoo Finance chart endpoint. Invalid symbols are skipped. Non-USD listings keep their own currency.",
        asset: "Asset",
        symbol: "Symbol",
        last: "Last",
        d1: "1D",
        d5: "5D",
        m1: "1M",
        ytd: "YTD",
        volume: "Volume",
        relvol: "Rel Vol",
        gainer: "1-day gainer: {label} ({symbol}) {change}",
        loser: "1-day loser: {label} ({symbol}) {change}",
        rel: "Unusual relative volume: {label} ({symbol}) {rel}",
        yield: "{label} yield {change} vs prior reading",
        liquidity: "Fed net liquidity {change} vs prior reading",
        dxy: "DXY {change} vs prior reading"
      },
      zh: {
        loading: "正在从 Yahoo Finance 加载自定义代码…",
        invalid: "无效代码：{symbol}",
        fetch_error: "无法从 Yahoo Finance 加载 {symbol}。",
        limit: "已达到自定义代码数量上限。",
        note: "自定义代码从公开的 Yahoo Finance 图表接口加载。无效代码会被跳过。非美元上市代码保留其交易货币。",
        asset: "资产",
        symbol: "代码",
        last: "最新",
        d1: "1日",
        d5: "5日",
        m1: "1月",
        ytd: "年初至今",
        volume: "成交量",
        relvol: "量比",
        gainer: "1日涨幅居前：{label}（{symbol}）{change}",
        loser: "1日跌幅居前：{label}（{symbol}）{change}",
        rel: "量比异常：{label}（{symbol}）{rel}",
        yield: "{label} 收益率 {change}，对比上一笔读数",
        liquidity: "美联储净流动性 {change}，对比上一笔读数",
        dxy: "DXY {change}，对比上一笔读数"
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
  function persistWatchlist(preset, tickers) {
    try {
      window.localStorage.setItem(cfg.presetKey, preset);
      window.localStorage.setItem(cfg.tickersKey, tickers.join(","));
    } catch (err) {}
    try {
      var url = new URL(window.location.href);
      if (preset && preset !== "all") url.searchParams.set("preset", preset);
      else url.searchParams.delete("preset");
      if (tickers.length) url.searchParams.set("tickers", tickers.join(","));
      else url.searchParams.delete("tickers");
      history.replaceState(null, "", url.pathname + url.search + url.hash);
    } catch (err) {}
  }
  function parseTickers(raw) {
    var valid = [];
    var invalid = [];
    var seen = {};
    String(raw || "").split(",").forEach(function (part) {
      var token = part.trim();
      if (!token) return;
      if (token.charAt(0) === "+") token = token.slice(1).trim();
      var symbol = token.toUpperCase();
      if (!TICKER_RE.test(symbol)) {
        invalid.push(part.trim());
        return;
      }
      if (seen[symbol]) return;
      if (valid.length >= cfg.maxCustom) {
        invalid.push(symbol);
        return;
      }
      seen[symbol] = true;
      valid.push(symbol);
    });
    return { valid: valid, invalid: invalid };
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
    if (save) persistWatchlist(preset, currentTickers());
    refreshHighlights();
  }
  function currentTickers() {
    return customRows.map(function (row) { return row.symbol; });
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
    return {
      symbol: symbol,
      label: meta.shortName || meta.longName || symbol,
      sector: "custom",
      price: price,
      currency: currency,
      change_1d_pct: pctChange(price, prior1d),
      change_5d_pct: pctChange(price, prior5d),
      change_1m_pct: pctChange(price, prior1m),
      change_ytd_pct: pctChange(price, priorYtd),
      volume: latestVol,
      rel_volume: rel
    };
  }
  function renderCustomTable() {
    var host = document.querySelector("[data-custom-table]");
    var panel = document.querySelector('[data-sector-panel="custom"]');
    if (!host) return;
    if (!customRows.length) {
      host.innerHTML = "";
      if (panel) panel.setAttribute("hidden", "hidden");
      return;
    }
    if (panel) panel.removeAttribute("hidden");
    var rows = customRows.map(function (row) {
      var hot = row.rel_volume != null && row.rel_volume >= cfg.relHot;
      var relClass = hot ? "num rel-hot" : "num";
      var change = row.change_1d_pct == null ? "" : String(row.change_1d_pct);
      var rel = row.rel_volume == null ? "" : String(row.rel_volume);
      var safeSymbol = escapeHtml(row.symbol);
      var safeLabel = escapeHtml(row.label);
      return '<tr data-watch-row="1" data-sector="custom" data-symbol="' + safeSymbol +
        '" data-label="' + safeLabel + '" data-change-1d="' + change +
        '" data-rel-volume="' + rel + '">' +
        "<td>" + safeLabel + "</td>" +
        "<td><code>" + safeSymbol + "</code></td>" +
        '<td class="num">' + formatPrice(row.price, row.currency, row.symbol) + "</td>" +
        '<td class="num ' + deltaClass(row.change_1d_pct) + '">' + formatSigned(row.change_1d_pct, 2, "%") + "</td>" +
        '<td class="num ' + deltaClass(row.change_5d_pct) + '">' + formatSigned(row.change_5d_pct, 2, "%") + "</td>" +
        '<td class="num ' + deltaClass(row.change_1m_pct) + '">' + formatSigned(row.change_1m_pct, 2, "%") + "</td>" +
        '<td class="num ' + deltaClass(row.change_ytd_pct) + '">' + formatSigned(row.change_ytd_pct, 2, "%") + "</td>" +
        '<td class="num">' + formatVolume(row.volume) + "</td>" +
        '<td class="' + relClass + '">' + (row.rel_volume == null ? "N/A" : row.rel_volume.toFixed(2) + "x") + "</td>" +
        "</tr>";
    }).join("");
    var copy = dict();
    host.innerHTML = '<div class="table-wrap"><table><thead><tr>' +
      "<th>" + copy.asset + "</th><th>" + copy.symbol + "</th><th>" + copy.last +
      "</th><th>" + copy.d1 + "</th><th>" + copy.d5 + "</th><th>" + copy.m1 +
      "</th><th>" + copy.ytd + "</th><th>" + copy.volume + "</th><th>" + copy.relvol +
      "</th></tr></thead><tbody>" + rows + "</tbody></table></div>";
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
    var yahoo = cfg.yahooChartUrl.replace("{symbol}", encodeURIComponent(symbol)) +
      "?range=1y&interval=1d";
    // Yahoo's public chart endpoint omits CORS headers, so the browser reads the same
    // Yahoo URL through a public CORS bridge. Prices still come from Yahoo Finance.
    return await fetchChart("https://proxy.cors.dev/" + yahoo, symbol);
  }
  async function loadCustom(tickers) {
    var copy = dict();
    customRows = [];
    if (!tickers.length) {
      renderCustomTable();
      setStatus(copy.note);
      refreshHighlights();
      return;
    }
    setStatus(copy.loading);
    for (var i = 0; i < tickers.length; i++) {
      var symbol = tickers[i];
      try {
        customRows.push(await fetchTicker(symbol));
      } catch (err) {
        customRows.push({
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
          rel_volume: null
        });
        setStatus(fill(copy.fetch_error, { symbol: symbol }));
      }
    }
    renderCustomTable();
    if (customRows.some(function (row) { return row.price != null; })) setStatus(copy.note);
    refreshHighlights();
  }
  function detectPreset() {
    return normalizePreset(queryValue("preset")) || normalizePreset(storedValue(cfg.presetKey)) || "all";
  }
  function detectTickers() {
    var raw = queryValue("tickers");
    if (raw == null) raw = storedValue(cfg.tickersKey) || "";
    return parseTickers(raw);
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
      var parsed = parseTickers(input ? input.value : "");
      var copy = dict();
      if (parsed.invalid.length) {
        setStatus(fill(copy.invalid, { symbol: parsed.invalid[0] }));
      }
      persistWatchlist(detectPreset(), parsed.valid);
      if (input) input.value = parsed.valid.join(", ");
      if (!parsed.valid.length) {
        loadCustom([]).then(function () {
          if (parsed.invalid.length) {
            setStatus(fill(copy.invalid, { symbol: parsed.invalid[0] }));
          }
        });
        applyPreset(detectPreset(), false);
        return;
      }
      loadCustom(parsed.valid).then(function () {
        if (parsed.invalid.length) {
          setStatus(fill(copy.invalid, { symbol: parsed.invalid[0] }));
        }
      });
      applyPreset(detectPreset(), false);
    });
  }
  var langButtons = document.querySelectorAll(".lang-switch [data-lang]");
  for (var lb = 0; lb < langButtons.length; lb++) {
    langButtons[lb].addEventListener("click", function () {
      renderCustomTable();
      refreshHighlights();
    });
  }
  var initial = detectTickers();
  var input = document.querySelector("[data-custom-input]");
  if (input && initial.valid.length) input.value = initial.valid.join(", ");
  applyPreset(detectPreset(), false);
  if (initial.invalid.length) {
    setStatus(fill(dict().invalid, { symbol: initial.invalid[0] }));
  }
  if (initial.valid.length) {
    persistWatchlist(detectPreset(), initial.valid);
    loadCustom(initial.valid);
  } else {
    persistWatchlist(detectPreset(), []);
  }
})();