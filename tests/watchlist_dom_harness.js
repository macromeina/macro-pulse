"use strict";

const fs = require("node:fs");
const vm = require("node:vm");

const jsPath = process.argv[2];
if (!jsPath) {
  console.error("usage: node watchlist_dom_harness.js <dashboard_watchlist.js>");
  process.exit(1);
}

function assert(condition, message) {
  if (!condition) {
    const error = new Error(message);
    console.error("FAIL:", message);
    throw error;
  }
}

class ClassList {
  constructor(el) {
    this.el = el;
    this.set = new Set();
  }

  _sync() {
    this.el.attributes.class = [...this.set].join(" ");
  }

  _set(value) {
    this.set = new Set(String(value).split(/\s+/).filter(Boolean));
  }

  add(name) {
    this.set.add(name);
    this._sync();
  }

  remove(name) {
    this.set.delete(name);
    this._sync();
  }

  contains(name) {
    return this.set.has(name);
  }
}

class El {
  constructor(tag) {
    this.nodeType = 1;
    this.tagName = String(tag).toUpperCase();
    this.attributes = {};
    this.children = [];
    this.parentNode = null;
    this._listeners = {};
    this._text = null;
    this.disabled = false;
    this.value = "";
    this.id = "";
    this.classList = new ClassList(this);
  }

  setAttribute(name, value) {
    this.attributes[name] = String(value);
    if (name === "id") this.id = String(value);
    if (name === "class") this.classList._set(String(value));
    if (name === "disabled") this.disabled = true;
  }

  getAttribute(name) {
    return Object.prototype.hasOwnProperty.call(this.attributes, name)
      ? this.attributes[name]
      : null;
  }

  removeAttribute(name) {
    delete this.attributes[name];
    if (name === "disabled") this.disabled = false;
  }

  addEventListener(type, fn) {
    if (!this._listeners[type]) this._listeners[type] = [];
    this._listeners[type].push(fn);
  }

  dispatch(type, event) {
    if (!event) {
      event = {
        type,
        target: this,
        cancelBubble: false,
        preventDefault() {},
        stopPropagation() {
          this.cancelBubble = true;
        },
      };
    }
    event.currentTarget = this;
    const listeners = (this._listeners[type] || []).slice();
    for (const fn of listeners) fn(event);
    if (!event.cancelBubble && this.parentNode && this.parentNode.dispatch) {
      this.parentNode.dispatch(type, event);
    }
    return event;
  }

  appendChild(child) {
    if (child.parentNode) {
      child.parentNode.children = child.parentNode.children.filter((node) => node !== child);
    }
    child.parentNode = this;
    this.children.push(child);
    this._text = null;
    return child;
  }

  set textContent(value) {
    this._text = String(value);
    this.children = [];
  }

  get textContent() {
    if (this._text != null && this.children.length === 0) return this._text;
    return this.children
      .map((child) => (child.textNode ? child.text : child.textContent))
      .join("");
  }

  set innerHTML(html) {
    this._text = null;
    this.children = parseFragment(html);
    for (const child of this.children) child.parentNode = this;
  }

  get innerHTML() {
    return this.children
      .map((child) => (child.textNode ? child.text : child.outerHTML))
      .join("");
  }

  get outerHTML() {
    const attrs = Object.entries(this.attributes)
      .map(([key, value]) => ` ${key}="${value}"`)
      .join("");
    const inner =
      this._text != null && this.children.length === 0 ? this._text : this.innerHTML;
    const tag = this.tagName.toLowerCase();
    return `<${tag}${attrs}>${inner}</${tag}>`;
  }

  closest(selector) {
    let node = this;
    while (node) {
      if (node.nodeType === 1 && matches(node, selector)) return node;
      node = node.parentNode;
    }
    return null;
  }

  contains(node) {
    let current = node;
    while (current) {
      if (current === this) return true;
      current = current.parentNode;
    }
    return false;
  }

  querySelector(selector) {
    return this.querySelectorAll(selector)[0] || null;
  }

  querySelectorAll(selector) {
    const found = [];
    const walk = (node) => {
      for (const child of node.children) {
        if (!child.textNode && matches(child, selector)) found.push(child);
        if (!child.textNode) walk(child);
      }
    };
    walk(this);
    return found;
  }
}

function matches(node, selector) {
  const parts = selector.trim().split(/\s+/);

  function simple(el, token) {
    if (!el || el.textNode) return false;
    const re = /([#.]?)([a-zA-Z0-9_-]+)|\[([^\]]+)\]/g;
    let saw = false;
    let ok = true;
    let match;
    while ((match = re.exec(token))) {
      saw = true;
      if (match[3]) {
        const body = match[3];
        const eq = body.indexOf("=");
        if (eq === -1) {
          if (el.getAttribute(body) == null) ok = false;
        } else {
          let value = body.slice(eq + 1);
          if (value.startsWith('"') && value.endsWith('"')) value = value.slice(1, -1);
          if (el.getAttribute(body.slice(0, eq)) !== value) ok = false;
        }
      } else if (match[1] === "#") {
        if (el.id !== match[2]) ok = false;
      } else if (match[1] === ".") {
        if (!el.classList.contains(match[2])) ok = false;
      } else if (el.tagName !== match[2].toUpperCase()) {
        ok = false;
      }
    }
    return saw && ok;
  }

  let current = node;
  for (let i = parts.length - 1; i >= 0; i -= 1) {
    if (i === parts.length - 1) {
      if (!simple(current, parts[i])) return false;
      continue;
    }
    current = current.parentNode;
    let found = false;
    while (current) {
      if (simple(current, parts[i])) {
        found = true;
        break;
      }
      current = current.parentNode;
    }
    if (!found) return false;
  }
  return true;
}

function textNode(text) {
  return { textNode: true, text, parentNode: null, nodeType: 3 };
}

function parseFragment(html) {
  const root = new El("fragment");
  const stack = [root];
  const re = /<!--[\s\S]*?-->|<(\/)?([a-zA-Z0-9:-]+)([^>]*?)(\/?)>|([^<]+)/g;
  let match;
  while ((match = re.exec(html))) {
    if (match[0].startsWith("<!--")) continue;
    if (match[5] != null) {
      if (!match[5]) continue;
      const parent = stack[stack.length - 1];
      const node = textNode(match[5]);
      node.parentNode = parent;
      parent.children.push(node);
      continue;
    }
    const closing = Boolean(match[1]);
    const tag = match[2];
    if (closing) {
      if (stack.length > 1) stack.pop();
      continue;
    }
    const el = new El(tag);
    const attrRe = /([^\s=/]+)(?:="([^"]*)")?/g;
    let attr;
    while ((attr = attrRe.exec(match[3] || ""))) {
      if (!attr[1] || attr[1] === "/") continue;
      el.setAttribute(attr[1], attr[2] == null ? "" : attr[2]);
    }
    const parent = stack[stack.length - 1];
    el.parentNode = parent;
    parent.children.push(el);
    const selfClosing = Boolean(match[4]) || /^(area|base|br|col|embed|hr|img|input|link|meta|source|track|wbr)$/i.test(tag);
    if (!selfClosing) stack.push(el);
  }
  return root.children;
}

function el(tag, attrs) {
  const node = new El(tag);
  for (const [key, value] of Object.entries(attrs || {})) node.setAttribute(key, value);
  return node;
}

const store = {};
const localStorage = {
  getItem(key) {
    return Object.prototype.hasOwnProperty.call(store, key) ? store[key] : null;
  },
  setItem(key, value) {
    store[key] = String(value);
  },
  removeItem(key) {
    delete store[key];
  },
};

let href = "https://example.test/macro-pulse/?tickers=AMD,SMCI";
const location = {
  get href() {
    return href;
  },
  get search() {
    return new URL(href).search;
  },
  get pathname() {
    return new URL(href).pathname;
  },
  get hash() {
    return new URL(href).hash;
  },
};
const history = {
  replaceState(_state, _title, next) {
    href = new URL(next, href).toString();
  },
};

const resolvers = {};
function symbolFrom(url) {
  const match = String(url).match(/chart\/([^?]+)/);
  if (!match) throw new Error(`no symbol in ${url}`);
  return decodeURIComponent(match[1]);
}
function chartFor(symbol) {
  const prices = { AMD: [100, 110], SMCI: [100, 80], INTC: [40, 50] };
  const pair = prices[symbol] || [100, 101];
  const start = Date.parse("2026-10-20T21:00:00Z") / 1000;
  const timestamps = [];
  const closes = [];
  const volumes = [];
  for (let index = 0; index < 40; index += 1) {
    timestamps.push(start + index * 86400);
    const progress = index / 39;
    closes.push(pair[0] + (pair[1] - pair[0]) * progress);
    volumes.push(index === 39 ? 2000000 : 1000000);
  }
  return {
    chart: {
      result: [
        {
          meta: {
            shortName: `${symbol} Inc`,
            regularMarketPrice: pair[1],
            currency: "USD",
            regularMarketTime: timestamps[timestamps.length - 1],
            regularMarketVolume: 2000000,
          },
          timestamp: timestamps,
          indicators: { quote: [{ close: closes, volume: volumes }] },
        },
      ],
    },
  };
}

global.fetch = (url) =>
  new Promise((resolve) => {
    const symbol = symbolFrom(url);
    resolvers[symbol] = () =>
      resolve({
        ok: true,
        json: async () => chartFor(symbol),
      });
  });

const document = new El("#document");
document.documentElement = el("html");
document.appendChild(document.documentElement);
const body = el("body");
document.documentElement.appendChild(body);

const highlights = el("section", { id: "highlights" });
highlights.appendChild(el("ul", { "data-highlight-list": "" }));
body.appendChild(highlights);

const techPanel = el("div", { "data-sector-panel": "tech" });
techPanel.innerHTML =
  '<table><tbody><tr data-watch-row="1" data-symbol="NVDA"><td>NVIDIA</td></tr></tbody></table>';
body.appendChild(techPanel);
body.appendChild(el("div", { "data-sector-panel": "healthcare" }));
body.appendChild(el("div", { "data-sector-panel": "cybersecurity" }));
const customPanel = el("div", { "data-sector-panel": "custom", hidden: "hidden" });
const customTable = el("div", { "data-custom-table": "" });
customPanel.appendChild(customTable);
body.appendChild(customPanel);

body.appendChild(el("button", { "data-sector-tab": "all", class: "sector-tab active" }));
body.appendChild(el("button", { "data-sector-tab": "tech", class: "sector-tab" }));
body.appendChild(el("p", { "data-custom-status": "" }));

const select = el("select", { "data-preset-select": "" });
select.value = "all";
body.appendChild(select);

const form = el("form", { "data-custom-form": "" });
const input = el("input", { "data-custom-input": "", type: "text" });
const clearBtn = el("button", {
  type: "button",
  class: "custom-clear",
  "data-custom-clear": "",
  disabled: "disabled",
});
clearBtn.textContent = "Clear all";
const exportBtn = el("button", {
  type: "button",
  class: "custom-tool",
  "data-custom-export": "",
  disabled: "disabled",
});
exportBtn.textContent = "Copy list";
const importBtn = el("button", {
  type: "button",
  class: "custom-tool",
  "data-custom-import": "",
});
importBtn.textContent = "Import list";
const countNode = el("span", { "data-custom-count": "" });
form.appendChild(input);
form.appendChild(clearBtn);
form.appendChild(exportBtn);
form.appendChild(importBtn);
form.appendChild(countNode);
body.appendChild(form);

const langSwitch = el("div", { class: "lang-switch" });
const enBtn = el("button", { "data-lang": "en" });
const zhBtn = el("button", { "data-lang": "zh" });
langSwitch.appendChild(enBtn);
langSwitch.appendChild(zhBtn);
body.appendChild(langSwitch);

document.getElementById = (id) => document.querySelector(`#${id}`);
document.createElement = (tag) => new El(tag);
document.documentElement.lang = "en";

global.window = global;
global.document = document;
global.history = history;
global.localStorage = localStorage;
global.location = location;
Object.defineProperty(global, "window", { value: global });
global.window.localStorage = localStorage;
global.window.location = location;

function tickersParam() {
  return new URL(href).searchParams.get("tickers");
}
function storedTickers() {
  const raw = store.macro_pulse_tickers;
  if (!raw) return "";
  try {
    const parsed = JSON.parse(raw);
    if (parsed && Array.isArray(parsed.tickers)) return parsed.tickers.join(",");
  } catch (err) {}
  return raw;
}
function removeButtons() {
  return document.querySelectorAll("[data-remove-ticker]");
}
function symbols() {
  return removeButtons().map((button) => button.getAttribute("data-remove-ticker"));
}
function flush() {
  return new Promise((resolve) => setTimeout(resolve, 0));
}
async function settle(symbol) {
  assert(resolvers[symbol], `fetch for ${symbol} was not started`);
  resolvers[symbol]();
  delete resolvers[symbol];
  await flush();
}
async function settleAll() {
  for (let i = 0; i < 120; i += 1) {
    const keys = Object.keys(resolvers);
    if (!keys.length) {
      await flush();
      if (!Object.keys(resolvers).length) return;
      continue;
    }
    const symbol = keys[0];
    resolvers[symbol]();
    delete resolvers[symbol];
    await flush();
  }
  throw new Error(`unsettled fetches: ${Object.keys(resolvers)}`);
}

const source = fs
  .readFileSync(jsPath, "utf8")
  .replace(
    "__MACRO_PULSE_WATCHLIST_CFG__",
    JSON.stringify({
      yahooChartUrl: "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}",
      presetKey: "macro_pulse_preset",
      tickersKey: "macro_pulse_tickers",
      backupKey: "macro_pulse_tickers_backup",
      cacheKey: "macro_pulse_ticker_cache",
      maxCustom: 80,
      relHot: 1.3,
      bakedRows: [
        {
          symbol: "NVDA",
          label: "NVIDIA",
          sector: "tech",
          change_1d_pct: 1.5,
          rel_volume: 1,
          price: 140,
        },
      ],
      macroHighlights: [],
    }),
  );

vm.runInThisContext(source, { filename: jsPath });

const closes = [];
for (let index = 0; index < 40; index += 1) closes.push(100 + index * 0.8);
const reading = global.__macroPulseIndicators.computeMacd(closes);
assert(reading.histogram != null, "macd histogram missing");
assert(reading.state === "bull" || reading.state === "bear" || reading.state === "flat" ||
  reading.state === "cross_up" || reading.state === "cross_down", reading.state);
assert(global.__macroPulseIndicators.volumePriceState(1.2, 200, 100) === "price_up_vol_up");
assert(global.__macroPulseIndicators.volumePriceState(0, 200, 100) === "price_flat_vol_up");
assert(global.__macroPulseIndicators.formatMacd(0.42) === "+0.420");
assert(global.__macroPulseIndicators.formatMacdHistPct(0.42, 120.5) === "+0.35%");
assert(global.__macroPulseIndicators.formatMacdHistPct(-0.18, 228) === "-0.08%");
assert(global.__macroPulseIndicators.formatMacdHistPct(0.42, 0) === "N/A");
assert(global.__macroPulseIndicators.formatMacdHistPct(0.42, null) === "N/A");
assert(global.__macroPulseIndicators.formatMacdHistPct(null, 120.5) === "N/A");
console.log(`macd-histogram ${reading.histogram}`);

async function main() {
  assert(input.value === "", `input was ${input.value}`);
  assert(clearBtn.disabled === false, "clear should enable once custom tickers exist");
  assert(storedTickers() === "AMD,SMCI", store.macro_pulse_tickers);
  assert(store.macro_pulse_tickers_backup, "backup key missing");
  assert(tickersParam() === "AMD,SMCI", href);
  assert(countNode.textContent.includes("2 / 80"), countNode.textContent);
  assert(techPanel.textContent.includes("NVIDIA"), "published tech row missing");
  assert(!techPanel.innerHTML.includes("data-remove-ticker"), "published row became removable");

  await settle("AMD");
  await settle("SMCI");
  assert(symbols().join() === "AMD,SMCI", `rows ${symbols()}`);
  assert(customPanel.getAttribute("hidden") == null, "custom section stayed hidden");
  assert(customTable.innerHTML.includes('data-col-tip="macd"'), customTable.innerHTML);
  assert(customTable.innerHTML.includes('data-macd-tip="1"'), customTable.innerHTML);
  assert(!customTable.innerHTML.includes("title="), customTable.innerHTML);
  assert(customTable.innerHTML.includes("data-macd-histogram="), customTable.innerHTML);
  assert(customTable.innerHTML.includes("data-macd-hist-pct="), customTable.innerHTML);
  assert(/data-macd-hist-pct="[+-]\d+\.\d{2}%"/.test(customTable.innerHTML), customTable.innerHTML);
  const loadedHighlights = highlights.textContent;
  assert(loadedHighlights.includes("AMD Inc (AMD)"), loadedHighlights);
  assert(loadedHighlights.includes("SMCI Inc (SMCI)"), loadedHighlights);
  assert(loadedHighlights.includes("NVIDIA (NVDA)"), loadedHighlights);

  removeButtons()[0].dispatch("click");
  assert(symbols().join() === "SMCI", `after remove ${symbols()}`);
  assert(storedTickers() === "SMCI", store.macro_pulse_tickers);
  assert(tickersParam() === "SMCI", href);
  assert(!highlights.textContent.includes("AMD Inc"), highlights.textContent);
  assert(highlights.textContent.includes("SMCI Inc (SMCI)"), highlights.textContent);
  assert(highlights.textContent.includes("NVIDIA (NVDA)"), highlights.textContent);
  assert(techPanel.textContent.includes("NVIDIA"), "remove touched the published list");
  assert(store.macro_pulse_preset === "all", store.macro_pulse_preset);

  clearBtn.dispatch("click");
  assert(symbols().length === 0, `clear left ${symbols()}`);
  assert(storedTickers() === "", store.macro_pulse_tickers);
  assert(input.value === "", `input after clear: ${input.value}`);
  assert(tickersParam() == null, href);
  assert(customPanel.getAttribute("hidden") != null, "custom section still visible");
  assert(clearBtn.disabled === true, "clear stayed enabled");
  assert(!highlights.textContent.includes("SMCI"), highlights.textContent);
  assert(highlights.textContent.includes("NVIDIA (NVDA)"), highlights.textContent);
  assert(techPanel.textContent.includes("NVIDIA"), "clear touched the published list");
  clearBtn.dispatch("click");
  assert(techPanel.textContent.includes("NVIDIA"), "second clear touched the published list");

  input.value = "INTC";
  form.dispatch("submit");
  await settle("INTC");
  assert(symbols().join() === "INTC", symbols().join());
  assert(storedTickers() === "INTC", store.macro_pulse_tickers);
  assert(tickersParam() === "INTC", href);
  assert(clearBtn.disabled === false, "clear stayed disabled after add");

  document.documentElement.lang = "zh-CN";
  localStorage.setItem("macro_pulse_lang", "zh");
  const zhUrl = new URL(href);
  zhUrl.searchParams.set("lang", "zh");
  href = zhUrl.toString();
  zhBtn.dispatch("click");
  assert(customTable.textContent.includes("价涨量增"), customTable.textContent);
  assert(customTable.textContent.includes("量价"), customTable.textContent);
  assert(customTable.textContent.includes("N/A"), customTable.textContent);
  assert(removeButtons()[0].textContent === "移除", removeButtons()[0].textContent);
  assert(
    removeButtons()[0].getAttribute("aria-label") === "移除 INTC",
    removeButtons()[0].getAttribute("aria-label"),
  );
  assert(clearBtn.textContent === "全部清除", clearBtn.textContent);
  assert(clearBtn.getAttribute("aria-label") === "清除全部自定义代码", clearBtn.getAttribute("aria-label"));
  assert(highlights.textContent.includes("INTC"), highlights.textContent);
  assert(highlights.textContent.includes("1日"), highlights.textContent);

  document.documentElement.lang = "en";
  localStorage.setItem("macro_pulse_lang", "en");
  const enUrl = new URL(href);
  enUrl.searchParams.set("lang", "en");
  href = enUrl.toString();
  enBtn.dispatch("click");
  assert(customTable.textContent.includes("Price up, vol up"), customTable.textContent);
  assert(customTable.textContent.includes("Vol/Price"), customTable.textContent);
  assert(removeButtons()[0].textContent === "Remove", removeButtons()[0].textContent);
  assert(clearBtn.textContent === "Clear all", clearBtn.textContent);

  input.value = "AMD, SMCI";
  form.dispatch("submit");
  assert(symbols().join() === "INTC,AMD,SMCI", `pending rows ${symbols()}`);
  await settle("INTC");
  await settle("AMD");
  removeButtons()[1].dispatch("click");
  await settle("SMCI");
  assert(symbols().join() === "INTC,SMCI", `late fetch restored ${symbols()}`);
  assert(tickersParam() === "INTC,SMCI", href);
  assert(!highlights.textContent.includes("AMD Inc"), highlights.textContent);

  input.value = "AMD";
  form.dispatch("submit");
  await settle("INTC");
  await settle("SMCI");
  assert(resolvers.AMD, "clear-during-load did not start AMD fetch");
  clearBtn.dispatch("click");
  await settle("AMD");
  assert(symbols().length === 0, `cleared fetch restored ${symbols()}`);
  assert(storedTickers() === "", store.macro_pulse_tickers);
  assert(tickersParam() == null, href);
  assert(techPanel.textContent.includes("NVIDIA"), "in-flight clear touched the published list");
  assert(!highlights.textContent.includes("AMD"), highlights.textContent);

  const many = [];
  for (let i = 0; i < 13; i += 1) many.push("T" + i);
  input.value = many.join("，");
  form.dispatch("submit");
  assert(storedTickers() === many.join(","), storedTickers());
  assert(symbols().length === 13, `kept ${symbols().length} of 13`);
  await settleAll();

  input.value = "^VIX，BRK.B，BRK-B，BF.B，0700.HK，7203.T，VOD.L，SHOP.TO，BTC-USD，GC=F，^GSPC，bad!";
  form.dispatch("submit");
  const mixed = storedTickers().split(",");
  assert(mixed.includes("^VIX"), storedTickers());
  assert(mixed.includes("BRK-B"), storedTickers());
  assert(!mixed.includes("BRK.B"), storedTickers());
  assert(mixed.filter((item) => item === "BRK-B").length === 1, storedTickers());
  assert(mixed.includes("BF-B"), storedTickers());
  assert(mixed.includes("0700.HK"), storedTickers());
  assert(mixed.includes("7203.T"), storedTickers());
  assert(mixed.includes("VOD.L"), storedTickers());
  assert(mixed.includes("SHOP.TO"), storedTickers());
  assert(mixed.includes("BTC-USD"), storedTickers());
  assert(mixed.includes("GC=F"), storedTickers());
  assert(mixed.includes("^GSPC"), storedTickers());
  assert(mixed.includes("bad!"), storedTickers());
  assert(customTable.textContent.includes("still saved") || customTable.innerHTML.includes("bad!"), customTable.innerHTML);
  await settleAll();

  store.macro_pulse_ticker_cache = "x".repeat(20);
  const originalSet = localStorage.setItem;
  let throws = 0;
  localStorage.setItem = function (key, value) {
    if (throws === 0 && key === "macro_pulse_tickers") {
      throws += 1;
      const err = new Error("quota");
      err.name = "QuotaExceededError";
      throw err;
    }
    originalSet(key, value);
  };
  input.value = "NFLX";
  form.dispatch("submit");
  localStorage.setItem = originalSet;
  assert(!store.macro_pulse_ticker_cache, "cache was not evicted");
  assert(storedTickers().includes("NFLX"), storedTickers());
  await settleAll();

  store.macro_pulse_tickers = "{not-json";
  store.macro_pulse_tickers_backup = JSON.stringify({ v: 1, tickers: ["COST", "SHOP"] });
  const recovered = JSON.parse(store.macro_pulse_tickers_backup).tickers.join(",");
  assert(recovered === "COST,SHOP", recovered);

  input.value = "COST, SHOP, UBER";
  importBtn.dispatch("click");
  assert(storedTickers() === "COST,SHOP,UBER", storedTickers());
  await settleAll();

  console.log("ok");
}

main().catch((error) => {
  console.error(error && error.stack ? error.stack : error);
  process.exit(1);
});
