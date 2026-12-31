// Execute the dashboard's real inline scripts against a small DOM.
// Python renders the page, extracts the scripts, and passes a JSON tree on stdin.
import { readFileSync } from "node:fs";

const input = JSON.parse(readFileSync(0, "utf8"));
const scripts = input.scripts || [];
const tree = input.tree;
const rejections = [];
process.on("unhandledRejection", (reason) => {
  rejections.push(String(reason && reason.stack ? reason.stack : reason));
});

function parseSimple(part) {
  const spec = { tag: "*", id: null, classes: [], attrs: [] };
  let i = 0;
  if (part[0] !== "." && part[0] !== "#" && part[0] !== "[") {
    let tag = "";
    while (i < part.length && part[i] !== "." && part[i] !== "#" && part[i] !== "[") {
      tag += part[i++];
    }
    spec.tag = tag.toLowerCase();
  }
  while (i < part.length) {
    if (part[i] === "#") {
      i += 1;
      let id = "";
      while (i < part.length && part[i] !== "." && part[i] !== "[") id += part[i++];
      spec.id = id;
    } else if (part[i] === ".") {
      i += 1;
      let cls = "";
      while (i < part.length && ".#[".indexOf(part[i]) === -1) cls += part[i++];
      spec.classes.push(cls);
    } else if (part[i] === "[") {
      const end = part.indexOf("]", i);
      const body = part.slice(i + 1, end);
      i = end + 1;
      const eq = body.indexOf("=");
      if (eq === -1) spec.attrs.push([body, null]);
      else {
        spec.attrs.push([body.slice(0, eq), body.slice(eq + 1).replace(/^"|"$/g, "")]);
      }
    } else {
      i += 1;
    }
  }
  return spec;
}

function matches(el, spec) {
  if (!el || el.nodeType !== 1) return false;
  if (spec.tag !== "*" && el.tagName !== spec.tag) return false;
  if (spec.id && el.getAttribute("id") !== spec.id) return false;
  for (const cls of spec.classes) {
    if (!el.classList.contains(cls)) return false;
  }
  for (const [name, value] of spec.attrs) {
    const actual = el.getAttribute(name);
    if (actual == null) return false;
    if (value != null && actual !== value) return false;
  }
  return true;
}

function descendants(node) {
  const found = [];
  for (const child of node.nodes || []) {
    if (child.nodeType !== 1) continue;
    found.push(child);
    found.push(...descendants(child));
  }
  return found;
}

function queryAll(start, selector) {
  const specs = String(selector).trim().split(/\s+/).filter(Boolean).map(parseSimple);
  let nodes = descendants(start).filter((el) => matches(el, specs[0]));
  for (let i = 1; i < specs.length; i += 1) {
    const next = [];
    for (const node of nodes) {
      for (const el of descendants(node)) {
        if (matches(el, specs[i])) next.push(el);
      }
    }
    nodes = next;
  }
  return nodes;
}

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

class ClassList {
  constructor(el) {
    this.el = el;
  }
  _list() {
    return (this.el.getAttribute("class") || "").split(/\s+/).filter(Boolean);
  }
  _set(list) {
    if (list.length) this.el.setAttribute("class", list.join(" "));
    else this.el.removeAttribute("class");
  }
  add(name) {
    const list = this._list();
    if (!list.includes(name)) list.push(name);
    this._set(list);
  }
  remove(name) {
    this._set(this._list().filter((item) => item !== name));
  }
  contains(name) {
    return this._list().includes(name);
  }
}

class Element {
  constructor(tag, attrs, nodes) {
    this.nodeType = 1;
    this.tagName = String(tag || "div").toLowerCase();
    this.attrs = { ...(attrs || {}) };
    this.nodes = [];
    this.parent = null;
    this.parentNode = null;
    this.classList = new ClassList(this);
    this.listeners = {};
    this.explicitText = false;
    this.textValue = "";
    this.htmlOverride = null;
    this.valueOverride = null;
    this.style = {};
    this.offsetWidth = 220;
    this.offsetHeight = 80;
    for (const node of nodes || []) this.appendChild(node);
  }
  getAttribute(name) {
    return Object.prototype.hasOwnProperty.call(this.attrs, name) ? this.attrs[name] : null;
  }
  setAttribute(name, value) {
    this.attrs[name] = String(value);
  }
  removeAttribute(name) {
    delete this.attrs[name];
  }
  hasAttribute(name) {
    return Object.prototype.hasOwnProperty.call(this.attrs, name);
  }
  get lang() {
    return this.getAttribute("lang") || "";
  }
  set lang(value) {
    this.setAttribute("lang", value);
  }
  get value() {
    if (this.tagName === "select") {
      if (this.valueOverride != null) return this.valueOverride;
      const option = this.querySelector("option");
      return option ? option.getAttribute("value") || "" : "";
    }
    if (this.valueOverride != null) return this.valueOverride;
    return this.getAttribute("value") || "";
  }
  set value(next) {
    const text = String(next);
    if (this.tagName === "select") {
      const options = this.querySelectorAll("option");
      const match = options.some((option) => option.getAttribute("value") === text);
      this.valueOverride = match ? text : "";
      return;
    }
    this.valueOverride = text;
  }
  get textContent() {
    if (this.explicitText) return this.textValue;
    if (this.htmlOverride != null) {
      return String(this.htmlOverride).replace(/<[^>]+>/g, " ").replace(/\s+/g, " ").trim();
    }
    return this.nodes
      .map((node) => (node.nodeType === 3 ? node.data : node.textContent))
      .join("");
  }
  set textContent(value) {
    this.explicitText = true;
    this.textValue = String(value);
    this.htmlOverride = null;
    this.nodes = [];
  }
  get innerHTML() {
    if (this.htmlOverride != null) return this.htmlOverride;
    if (this.explicitText) return escapeHtml(this.textValue);
    return this.nodes
      .map((node) => (node.nodeType === 3 ? escapeHtml(node.data) : node.outerHTML))
      .join("");
  }
  set innerHTML(value) {
    this.htmlOverride = String(value);
    this.explicitText = false;
    this.nodes = [];
  }
  get outerHTML() {
    const attrs = Object.entries(this.attrs)
      .map(([key, value]) => (value === "" ? ` ${key}` : ` ${key}="${escapeHtml(value)}"`))
      .join("");
    return `<${this.tagName}${attrs}>${this.innerHTML}</${this.tagName}>`;
  }
  get firstChild() {
    return this.nodes[0] || null;
  }
  appendChild(child) {
    if (child.parent) child.parent.removeChild(child);
    child.parent = this;
    child.parentNode = this;
    this.nodes.push(child);
    this.explicitText = false;
    this.htmlOverride = null;
    return child;
  }
  removeChild(child) {
    const index = this.nodes.indexOf(child);
    if (index < 0) throw new Error("node is not a child");
    this.nodes.splice(index, 1);
    child.parent = null;
    child.parentNode = null;
    return child;
  }
  get hidden() {
    return this.hasAttribute("hidden");
  }
  set hidden(value) {
    if (value) this.setAttribute("hidden", "hidden");
    else this.removeAttribute("hidden");
  }
  getBoundingClientRect() {
    return { left: 40, top: 80, width: 640, height: 292, right: 680, bottom: 372 };
  }
  addEventListener(type, fn) {
    (this.listeners[type] || (this.listeners[type] = [])).push(fn);
  }
  dispatch(type, extras) {
    const event = {
      type,
      currentTarget: this,
      target: this,
      clientX: 120,
      clientY: 90,
      key: "",
      defaultPrevented: false,
      propagationStopped: false,
      preventDefault() {
        this.defaultPrevented = true;
      },
      stopPropagation() {
        this.propagationStopped = true;
      },
      ...(extras || {}),
    };
    let node = this;
    while (node) {
      event.currentTarget = node;
      for (const fn of node.listeners[type] || []) fn(event);
      if (event.propagationStopped) break;
      node = node.parent;
    }
    return event;
  }
  querySelector(selector) {
    return queryAll(this, selector)[0] || null;
  }
  querySelectorAll(selector) {
    return queryAll(this, selector);
  }
}

class TextNode {
  constructor(data) {
    this.nodeType = 3;
    this.data = String(data);
    this.parent = null;
  }
}

function buildNode(spec) {
  if (typeof spec === "string") return new TextNode(spec);
  const el = new Element(spec.tag, spec.attrs, []);
  for (const child of spec.children || []) el.appendChild(buildNode(child));
  return el;
}

class DocumentRoot {
  constructor(html) {
    this.nodeType = 9;
    this.nodes = [html];
    this.titleOverride = null;
  }
  get documentElement() {
    return this.nodes[0];
  }
  get body() {
    return this.querySelector("body");
  }
  get title() {
    if (this.titleOverride != null) return this.titleOverride;
    const title = this.querySelector("title");
    return title ? title.textContent : "";
  }
  set title(value) {
    this.titleOverride = String(value);
  }
  querySelector(selector) {
    return queryAll(this, selector)[0] || null;
  }
  querySelectorAll(selector) {
    return queryAll(this, selector);
  }
  getElementById(id) {
    return descendants(this).find((el) => el.getAttribute("id") === id) || null;
  }
  createElement(tag) {
    return new Element(tag, {}, []);
  }
}

function makeStorage(seed, throwing) {
  const map = new Map(Object.entries(seed || {}));
  return {
    getItem(key) {
      if (throwing) throw new Error("storage blocked");
      return map.has(key) ? map.get(key) : null;
    },
    setItem(key, value) {
      if (throwing) throw new Error("storage blocked");
      map.set(key, String(value));
    },
    removeItem(key) {
      if (throwing) throw new Error("storage blocked");
      map.delete(key);
    },
    peek(key) {
      return map.has(key) ? map.get(key) : null;
    },
  };
}

function chartFor(symbol) {
  const now = 1_767_225_600;
  const timestamps = [];
  const closes = [];
  const volumes = [];
  for (let i = 0; i < 40; i += 1) {
    timestamps.push(now - (39 - i) * 86400);
    closes.push(100 + i);
    volumes.push(1000);
  }
  const price = symbol === "SMCI" ? 42.5 : 150;
  return {
    chart: {
      result: [
        {
          meta: {
            currency: "USD",
            symbol,
            shortName: symbol === "AMD" ? "<b>AMD</b>" : symbol,
            regularMarketPrice: price,
            regularMarketTime: timestamps[timestamps.length - 1],
            regularMarketVolume: 5000,
          },
          timestamp: timestamps,
          indicators: { quote: [{ close: closes, volume: volumes }] },
        },
      ],
    },
  };
}

const locationState = { href: "https://macromeina.github.io/macro-pulse/" };
const historyState = {
  replaceState(_state, _title, next) {
    locationState.href = new URL(String(next), locationState.href).href;
  },
};
Object.defineProperty(locationState, "search", {
  get() {
    return new URL(locationState.href).search;
  },
});
Object.defineProperty(locationState, "pathname", {
  get() {
    return new URL(locationState.href).pathname;
  },
});
Object.defineProperty(locationState, "hash", {
  get() {
    return new URL(locationState.href).hash;
  },
});

let activeStorage = makeStorage();
let fetches = [];
let failFetch = false;

globalThis.window = globalThis;
globalThis.innerWidth = 1280;
globalThis.innerHeight = 800;
globalThis.pageYOffset = 0;
globalThis.scrollTo = () => {};
globalThis.history = historyState;
globalThis.location = locationState;
globalThis.localStorage = activeStorage;
globalThis.fetch = (url, options) => {
  const record = {
    url: String(url),
    credentials: options && options.credentials,
  };
  fetches.push(record);
  return Promise.resolve({
    ok: !failFetch,
    status: failFetch ? 502 : 200,
    json: async () => {
      if (failFetch) return null;
      const raw = String(url).split("/chart/")[1] || "";
      const symbol = decodeURIComponent(raw.split("?")[0]);
      return chartFor(symbol);
    },
  });
};

function installDocument() {
  const htmlSpec = (tree.children || []).find((child) => child && child.tag === "html");
  if (!htmlSpec) throw new Error("parsed dashboard is missing the html element");
  globalThis.document = new DocumentRoot(buildNode(htmlSpec));
}

function setLocation(search) {
  const qs = search ? (search.startsWith("?") ? search : `?${search}`) : "";
  locationState.href = `https://macromeina.github.io/macro-pulse/${qs}`;
}

async function settle() {
  for (let i = 0; i < 20; i += 1) {
    await new Promise((resolve) => setTimeout(resolve, 0));
  }
}

function runScripts() {
  scripts.forEach((source, index) => {
    const fn = new Function(`${source}\n//# sourceURL=dashboard-${index}.js`);
    fn();
  });
}

async function boot(options) {
  fetches = [];
  failFetch = Boolean(options.failFetch);
  activeStorage = makeStorage(options.storage, options.throwStorage);
  globalThis.localStorage = activeStorage;
  setLocation(options.search || "");
  installDocument();
  const before = rejections.length;
  runScripts();
  await settle();
  return rejections.slice(before);
}

function doc() {
  return globalThis.document;
}

function hidden(selector) {
  const el = doc().querySelector(selector);
  return el ? el.hasAttribute("hidden") : null;
}

function observe() {
  const page = doc();
  const yields = page.querySelector('[data-i18n="section.yields"]');
  const nav = page.querySelector("[data-channel-nav]");
  const lead = nav ? nav.querySelector("a") : null;
  const zh = page.querySelector('[data-lang="zh"]');
  const en = page.querySelector('[data-lang="en"]');
  const list = page.querySelector("[data-highlight-list]");
  const status = page.querySelector("[data-custom-status]");
  const table = page.querySelector("[data-custom-table]");
  const select = page.querySelector("[data-preset-select]");
  const tip = page.querySelector("a.tip-btn");
  const tipLabel = tip ? tip.querySelector('[data-i18n="tip.coffee"]') : null;
  return {
    lang: page.documentElement.lang,
    title: page.title,
    yields: yields ? yields.textContent : null,
    tip: tipLabel ? tipLabel.textContent : null,
    tipAria: tip ? tip.getAttribute("aria-label") : null,
    tipHref: tip ? tip.getAttribute("href") : null,
    tipTarget: tip ? tip.getAttribute("target") : null,
    tipRel: tip ? tip.getAttribute("rel") : null,
    preset: select ? select.value : null,
    techHidden: hidden('[data-sector-panel="tech"]'),
    healthcareHidden: hidden('[data-sector-panel="healthcare"]'),
    cyberHidden: hidden('[data-sector-panel="cybersecurity"]'),
    customHidden: hidden('[data-sector-panel="custom"]'),
    highlights: list ? list.innerHTML : "",
    status: status ? status.textContent : "",
    table: table ? table.innerHTML : "",
    search: locationState.search,
    storedLang: activeStorage.peek("macro_pulse_lang"),
    storedPreset: activeStorage.peek("macro_pulse_preset"),
    storedTickers: activeStorage.peek("macro_pulse_tickers"),
    zhPressed: zh ? zh.getAttribute("aria-pressed") : null,
    enPressed: en ? en.getAttribute("aria-pressed") : null,
    zhActive: zh ? zh.classList.contains("active") : false,
    channelLead: lead ? lead.getAttribute("data-channel") : null,
    fetches: fetches.map((item) => ({ url: item.url, credentials: item.credentials })),
  };
}

function click(selector) {
  const el = doc().querySelector(selector);
  if (!el) throw new Error(`missing ${selector}`);
  el.dispatch("click");
}

const report = { ok: true, scenarios: {}, errors: [] };

try {
  if (scripts.length < 5) throw new Error(`expected 5 dashboard scripts, found ${scripts.length}`);

  let rejected = await boot({});
  if (!doc().querySelector("[data-preset-select]")) {
    throw new Error("parsed dashboard is missing the preset select");
  }
  const initial = observe();
  click('[data-sector-tab="healthcare"]');
  const healthcare = observe();
  click('[data-lang="zh"]');
  await settle();
  const chinese = observe();
  doc().querySelector("[data-custom-input]").value = "amd, bad!";
  doc().querySelector("[data-custom-form]").dispatch("submit");
  await settle();
  const custom = observe();
  report.scenarios.interactive = { initial, healthcare, chinese, custom, rejected };

  rejected = await boot({ search: "?lang=zh&preset=cyber&tickers=SMCI" });
  report.scenarios.query = { ...observe(), rejected };

  rejected = await boot({
    storage: { macro_pulse_preset: "healthcare", macro_pulse_tickers: "AMD" },
  });
  report.scenarios.storage = { ...observe(), rejected };

  rejected = await boot({ search: "?tickers=AMD", failFetch: true });
  report.scenarios.fetchError = { ...observe(), rejected };

  rejected = await boot({ search: "?lang=zh", throwStorage: true });
  report.scenarios.storageBlocked = { ...observe(), rejected };

  rejected = await boot({});
  const page = doc();
  const brandNode = page.querySelector("[data-poly-brand]")
    || page.querySelector('[data-i18n="zone.polymarket"]');
  const brand = brandNode ? brandNode.textContent : "";
  const yields = page.querySelector('[data-section="yields"]');
  const yieldsToggle = page.querySelector('[data-section-toggle="yields"]');
  const exportCopy = page.querySelector('[data-export-copy="yields"]');
  const expandAll = page.querySelector("[data-expand-all]");
  const yieldChart = page.querySelector("svg.yield-chart");
  const spark = page.querySelector("[data-sparkline]");
  const goldChart = page.querySelector("svg.gold-cycle-chart");
  if (!brandNode || !yields || !yieldsToggle || !exportCopy || !expandAll || !yieldChart || !spark) {
    throw new Error("ux scenario is missing required dashboard hooks");
  }
  exportCopy.dispatch("click");
  const exportWhileOpen = {
    collapsed: yields.getAttribute("data-collapsed"),
    expanded: yieldsToggle.getAttribute("aria-expanded"),
  };
  yieldsToggle.dispatch("click");
  const collapsed = {
    collapsed: yields.getAttribute("data-collapsed"),
    expanded: yieldsToggle.getAttribute("aria-expanded"),
    stored: activeStorage.peek("macro_pulse_sections"),
  };
  exportCopy.dispatch("click");
  const afterExport = {
    collapsed: yields.getAttribute("data-collapsed"),
    expanded: yieldsToggle.getAttribute("aria-expanded"),
  };
  yieldsToggle.dispatch("click");
  expandAll.dispatch("click");
  const afterCollapseAll = {
    yields: yields.getAttribute("data-collapsed"),
    news: page.querySelector('[data-section="news"]').getAttribute("data-collapsed"),
    label: expandAll.textContent,
    stored: activeStorage.peek("macro_pulse_sections"),
  };
  expandAll.dispatch("click");
  const afterExpandAll = {
    yields: yields.getAttribute("data-collapsed"),
    label: expandAll.textContent,
  };
  function tipState() {
    const tip = page.getElementById("chart-tooltip");
    return {
      hidden: tip ? tip.hasAttribute("hidden") : true,
      text: tip ? tip.textContent : "",
      left: tip && tip.style ? tip.style.left || "" : "",
      top: tip && tip.style ? tip.style.top || "" : "",
      tipX: tip ? tip.getAttribute("data-tip-x") : null,
      tipY: tip ? tip.getAttribute("data-tip-y") : null,
    };
  }
  yieldChart.dispatch("mousemove", { clientX: 220, clientY: 140 });
  const yieldHover = tipState();
  yieldChart.dispatch("mousemove", { clientX: 1260, clientY: 780 });
  const yieldEdge = tipState();
  spark.dispatch("mousemove", { clientX: 80, clientY: 90 });
  const sparkHover = tipState();
  let goldHover = { hidden: true, text: "", present: Boolean(goldChart) };
  if (goldChart) {
    goldChart.dispatch("mousemove", { clientX: 240, clientY: 150 });
    goldHover = { ...tipState(), present: true };
  }
  const sectionIds = [
    "about", "news", "kpis", "risk", "gold-cycle", "polymarket", "highlights",
    "yields", "liquidity", "markets", "fx", "tech", "ai-prices", "calendar",
  ];
  const toggles = sectionIds.map((id) => {
    const toggle = page.querySelector(`[data-section-toggle="${id}"]`);
    return {
      id,
      present: Boolean(toggle),
      expanded: toggle ? toggle.getAttribute("aria-expanded") : null,
    };
  });
  click('[data-lang="zh"]');
  await settle();
  const zhBrand = page.querySelector("[data-poly-brand]")
    || page.querySelector('[data-i18n="zone.polymarket"]');
  expandAll.dispatch("click");
  const zhCollapsed = {
    yields: page.querySelector('[data-section="yields"]').getAttribute("data-collapsed"),
    label: expandAll.textContent,
  };
  expandAll.dispatch("click");
  const zhUx = {
    brand: zhBrand ? zhBrand.textContent : "",
    expand: expandAll.textContent,
    lang: page.documentElement.lang,
    collapsed: zhCollapsed,
    reopened: page.querySelector('[data-section="yields"]').getAttribute("data-collapsed"),
  };
  report.scenarios.ux = {
    brand,
    exportWhileOpen,
    collapsed,
    afterExport,
    afterCollapseAll,
    afterExpandAll,
    yieldHover,
    yieldEdge,
    sparkHover,
    goldHover,
    toggles,
    zh: zhUx,
    rejected,
  };
} catch (error) {
  report.ok = false;
  report.errors.push(String(error && error.stack ? error.stack : error));
}

if (rejections.length) {
  report.ok = false;
  report.errors.push(...rejections);
}

process.stdout.write(`${JSON.stringify(report)}\n`);
process.exit(report.ok ? 0 : 1);
