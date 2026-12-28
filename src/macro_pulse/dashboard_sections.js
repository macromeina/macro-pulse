(function () {
  var STORAGE_KEY = "macro_pulse_sections";
  var NAV_OFFSET = 64;

  function sections() {
    return document.querySelectorAll("[data-section]");
  }

  function readState() {
    try {
      var raw = window.localStorage.getItem(STORAGE_KEY);
      if (!raw) return {};
      var parsed = JSON.parse(raw);
      return parsed && typeof parsed === "object" ? parsed : {};
    } catch (err) {
      return {};
    }
  }

  function writeState(state) {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch (err) {}
  }

  function isCollapsed(section) {
    return section.getAttribute("data-collapsed") === "true";
  }

  function setCollapsed(section, collapsed, persist) {
    var id = section.getAttribute("data-section");
    var toggle = section.querySelector("[data-section-toggle]");
    var body = section.querySelector("[data-section-body]");
    if (collapsed) {
      section.setAttribute("data-collapsed", "true");
      if (body) body.setAttribute("hidden", "hidden");
      if (toggle) toggle.setAttribute("aria-expanded", "false");
    } else {
      section.removeAttribute("data-collapsed");
      if (body) body.removeAttribute("hidden");
      if (toggle) toggle.setAttribute("aria-expanded", "true");
    }
    if (persist && id) {
      var state = readState();
      state[id] = collapsed ? "collapsed" : "open";
      writeState(state);
    }
    syncExpandButton();
  }

  function allCollapsed() {
    var nodes = sections();
    if (!nodes.length) return false;
    for (var i = 0; i < nodes.length; i++) {
      if (nodes[i].hasAttribute("hidden")) continue;
      if (!isCollapsed(nodes[i])) return false;
    }
    return true;
  }

  function syncExpandButton() {
    var button = document.querySelector("[data-expand-all]");
    if (!button) return;
    var collapsed = allCollapsed();
    button.setAttribute("data-all-collapsed", collapsed ? "true" : "false");
    var key = collapsed ? "nav.expand_all" : "nav.collapse_all";
    button.setAttribute("data-i18n", key);
    var lang = ((document.documentElement && document.documentElement.lang) || "en").toLowerCase();
    var zh = lang.indexOf("zh") === 0;
    if (collapsed) button.textContent = zh ? "全部展开" : "Expand All";
    else button.textContent = zh ? "全部收起" : "Collapse All";
  }

  function expandSection(id) {
    var section = document.querySelector('[data-section="' + id + '"]');
    if (!section) return null;
    if (section.hasAttribute("hidden")) section.removeAttribute("hidden");
    setCollapsed(section, false, true);
    return section;
  }

  function jumpTo(id) {
    var section = expandSection(id);
    if (!section) return;
    var top = 0;
    if (section.getBoundingClientRect) {
      var box = section.getBoundingClientRect();
      var scrollY = window.pageYOffset || document.documentElement.scrollTop || 0;
      top = box.top + scrollY - NAV_OFFSET;
    }
    try {
      window.scrollTo({ top: Math.max(0, top), behavior: "smooth" });
    } catch (err) {
      window.scrollTo(0, Math.max(0, top));
    }
  }

  function applyStored() {
    var state = readState();
    var nodes = sections();
    for (var i = 0; i < nodes.length; i++) {
      var id = nodes[i].getAttribute("data-section");
      setCollapsed(nodes[i], state[id] === "collapsed", false);
    }
    syncExpandButton();
  }

  function isActionTarget(node) {
    while (node && node !== document && node !== document.body) {
      if (node.getAttribute) {
        if (node.getAttribute("data-section-toggle") != null) return false;
        var tag = (node.tagName || "").toLowerCase();
        if (
          tag === "a" ||
          tag === "select" ||
          tag === "input" ||
          tag === "textarea" ||
          (tag === "button" && node.getAttribute("data-section-toggle") == null)
        ) {
          return true;
        }
        if (
          node.hasAttribute("data-export-copy") ||
          node.hasAttribute("data-export-png") ||
          node.hasAttribute("data-preset-select") ||
          node.hasAttribute("data-sector-tab")
        ) {
          return true;
        }
      }
      node = node.parentNode || node.parent;
    }
    return false;
  }

  function bind() {
    var nodes = sections();
    for (var i = 0; i < nodes.length; i++) {
      (function (section) {
        var toggle = section.querySelector("[data-section-toggle]");
        if (!toggle) return;
        toggle.addEventListener("click", function (event) {
          if (event && event.stopPropagation) event.stopPropagation();
          setCollapsed(section, !isCollapsed(section), true);
        });
        var head = section.querySelector(".zone-head");
        if (head) {
          head.addEventListener("click", function (event) {
            var target = event.target;
            if (isActionTarget(target)) {
              if (event.stopPropagation) event.stopPropagation();
            }
          });
        }
      })(nodes[i]);
    }

    var actions = document.querySelectorAll(
      "[data-export-copy], [data-export-png], [data-preset-select], [data-sector-tab], .zone-head a, .zone-head button:not([data-section-toggle])"
    );
    for (var a = 0; a < actions.length; a++) {
      actions[a].addEventListener("click", function (event) {
        if (event && event.stopPropagation) event.stopPropagation();
      });
    }

    var expand = document.querySelector("[data-expand-all]");
    if (expand) {
      expand.addEventListener("click", function () {
        var collapse = !allCollapsed();
        var list = sections();
        var state = readState();
        for (var i = 0; i < list.length; i++) {
          var id = list[i].getAttribute("data-section");
          setCollapsed(list[i], collapse, false);
          if (id) state[id] = collapse ? "collapsed" : "open";
        }
        writeState(state);
        syncExpandButton();
      });
    }

    var links = document.querySelectorAll("[data-jump]");
    for (var j = 0; j < links.length; j++) {
      links[j].addEventListener("click", function (event) {
        var id = event.currentTarget.getAttribute("data-jump");
        if (!id) return;
        if (event.preventDefault) event.preventDefault();
        jumpTo(id);
      });
    }

    var langButtons = document.querySelectorAll(".lang-switch [data-lang]");
    for (var k = 0; k < langButtons.length; k++) {
      langButtons[k].addEventListener("click", function () {
        setTimeout(syncExpandButton, 0);
      });
    }
  }

  applyStored();
  bind();
  window.MacroPulseSections = {
    expandSection: expandSection,
    jumpTo: jumpTo,
    setCollapsed: setCollapsed,
    readState: readState
  };
})();
