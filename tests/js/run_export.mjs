// Execute the dashboard export helpers against a tiny DOM stub.
import { readFileSync } from "node:fs";

const input = JSON.parse(readFileSync(0, "utf8"));
const source = String(input.script || "").replace(
  "__MACRO_PULSE_EXPORT_CFG__",
  JSON.stringify(input.cfg || {}),
);

const listeners = [];
const nodes = {
  html: { lang: input.lang === "zh" ? "zh-CN" : "en" },
};

function stubNode() {
  return {
    textContent: "",
    style: {},
    setAttribute() {},
    getAttribute() {
      return null;
    },
    hasAttribute() {
      return false;
    },
    addEventListener(type, fn) {
      listeners.push({ type, fn });
    },
    querySelector() {
      return null;
    },
    querySelectorAll() {
      return [];
    },
    appendChild() {},
    removeChild() {},
    select() {},
    click() {},
    remove() {},
  };
}

globalThis.window = globalThis;
globalThis.document = {
  documentElement: nodes.html,
  body: stubNode(),
  querySelector() {
    return null;
  },
  querySelectorAll() {
    return [];
  },
  createElement() {
    return stubNode();
  },
  execCommand() {
    return true;
  },
};
Object.defineProperty(globalThis, "navigator", {
  configurable: true,
  value: {
    clipboard: {
      writeText(text) {
        globalThis.__copied = text;
        return Promise.resolve();
      },
    },
  },
});

const report = { ok: true, errors: [], briefs: {}, langs: {} };

try {
  const fn = new Function(`${source}\n//# sourceURL=dashboard-export.js`);
  fn();
  const api = globalThis.MacroPulseExport;
  if (!api) throw new Error("MacroPulseExport was not registered");
  for (const lang of ["en", "zh"]) {
    nodes.html.lang = lang === "zh" ? "zh-CN" : "en";
    report.langs[lang] = api.currentLang();
    report.briefs[lang] = {};
    const panels = Object.keys((input.cfg && input.cfg.panels) || {});
    for (const panelId of panels) {
      report.briefs[lang][panelId] = api.formatBrief(panelId);
    }
  }
} catch (error) {
  report.ok = false;
  report.errors.push(String(error && error.stack ? error.stack : error));
}

process.stdout.write(`${JSON.stringify(report)}\n`);
process.exit(report.ok ? 0 : 1);
