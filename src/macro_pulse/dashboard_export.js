(function () {
  var cfg = __MACRO_PULSE_EXPORT_CFG__;
  var FONT = '"Segoe UI", "PingFang SC", "Noto Sans SC", "Microsoft YaHei", "Helvetica Neue", Arial, sans-serif';
  var CARD_WIDTH = 720;
  var SCALE = 2;
  var TECH_BRIEF_LIMIT = 8;
  var TECH_CARD_LIMIT = 12;

  function currentLang() {
    var htmlLang = "";
    try {
      htmlLang = document.documentElement && document.documentElement.lang;
    } catch (err) {}
    if (htmlLang === "zh-CN" || htmlLang === "zh") return "zh";
    return "en";
  }

  function uiCopy() {
    var lang = currentLang();
    var pack = (cfg.ui && (cfg.ui[lang] || cfg.ui.en)) || {};
    return {
      copied: pack.copied || (lang === "zh" ? "已复制" : "Copied!"),
      saved: pack.saved || (lang === "zh" ? "已导出" : "Saved"),
      failed: pack.failed || (lang === "zh" ? "导出失败" : "Export failed")
    };
  }

  function panelPack(panelId) {
    var panels = cfg.panels || {};
    var entry = panels[panelId] || {};
    var lang = currentLang();
    return entry[lang] || entry.en || { id: panelId, title: panelId, rows: [] };
  }

  function textOf(node) {
    return node && node.textContent ? String(node.textContent).replace(/\s+/g, " ").trim() : "";
  }

  function liveTechSnapshot(base) {
    if (!document.querySelectorAll) return base;
    var groups = [];
    var flat = [];
    var panels = document.querySelectorAll("#tech [data-sector-panel]");
    for (var i = 0; i < panels.length; i++) {
      var panel = panels[i];
      if (panel.hasAttribute && panel.hasAttribute("hidden")) continue;
      var heading = panel.querySelector ? panel.querySelector("h3") : null;
      var title = textOf(heading) || panel.getAttribute("data-sector-panel") || "";
      var rows = [];
      var trs = panel.querySelectorAll("tr[data-watch-row]");
      for (var r = 0; r < trs.length; r++) {
        var cells = trs[r].querySelectorAll("td");
        if (!cells || cells.length < 4) continue;
        var item = {
          label: textOf(cells[0]),
          value: textOf(cells[2]),
          detail: textOf(cells[3]),
          symbol: trs[r].getAttribute("data-symbol") || "",
          sector: trs[r].getAttribute("data-sector") || ""
        };
        if (!item.label && !item.value) continue;
        rows.push(item);
        flat.push(item);
      }
      if (rows.length) groups.push({ title: title, rows: rows });
    }
    if (!flat.length) return base;
    var next = {};
    for (var key in base) {
      if (Object.prototype.hasOwnProperty.call(base, key)) next[key] = base[key];
    }
    next.rows = flat;
    next.groups = groups;
    var active = document.querySelector("#tech .sector-tab.active");
    if (active) next.headline = textOf(active) || next.headline;
    return next;
  }

  function snapshotFor(panelId) {
    var base = panelPack(panelId);
    if (panelId === "tech") return liveTechSnapshot(base);
    return base;
  }

  function rowBit(row) {
    var label = String((row && row.label) || "").trim();
    var value = String((row && row.value) || "").trim();
    var detail = String((row && row.detail) || "").trim();
    if (!label && !value) return "";
    var core = (label + " " + value).trim();
    return detail ? core + " (" + detail + ")" : core;
  }

  function briefLines(snapshot) {
    var groups = snapshot.groups;
    var lines = [];
    if (groups && groups.length) {
      for (var g = 0; g < groups.length; g++) {
        var bits = [];
        var rows = groups[g].rows || [];
        for (var i = 0; i < rows.length; i++) {
          var bit = rowBit(rows[i]);
          if (bit) bits.push(bit);
        }
        if (!bits.length) continue;
        var title = String(groups[g].title || "").trim();
        var joined = bits.join(" · ");
        lines.push(title ? title + ": " + joined : joined);
      }
      return lines;
    }
    var flatBits = [];
    var flatRows = snapshot.rows || [];
    for (var r = 0; r < flatRows.length; r++) {
      var flatBit = rowBit(flatRows[r]);
      if (flatBit) flatBits.push(flatBit);
    }
    if (!flatBits.length) return [];
    if (snapshot.id === "tech") return [flatBits.slice(0, TECH_BRIEF_LIMIT).join(" · ")];
    return [flatBits.join(" · ")];
  }

  function formatBrief(panelId, snapshot) {
    var lang = currentLang();
    var data = snapshot || snapshotFor(panelId);
    var lines = [];
    var title = String(data.title || "").trim();
    lines.push(title ? "Macro Pulse · " + title : "Macro Pulse");
    var headline = String(data.headline || "").trim();
    if (headline) lines.push(headline);
    var body = briefLines(data);
    for (var i = 0; i < body.length; i++) lines.push(body[i]);
    var stamp = String(data.stamp || cfg.stamp || "").trim();
    if (stamp) {
      var suffix = lang === "zh" ? "（美东）" : "(ET)";
      lines.push((stamp + " " + suffix).trim());
    }
    lines.push(cfg.url || "https://macromeina.github.io/macro-pulse/");
    return lines.filter(Boolean).join("\n");
  }

  function cardRows(snapshot) {
    var rows = snapshot.rows || [];
    var limit = snapshot.id === "tech" ? TECH_CARD_LIMIT : 12;
    return rows.slice(0, limit);
  }

  function wrapText(ctx, text, maxWidth) {
    var source = String(text || "");
    if (!source) return [""];
    var chars = source.split("");
    var lines = [];
    var current = "";
    for (var i = 0; i < chars.length; i++) {
      var next = current + chars[i];
      if (current && ctx.measureText(next).width > maxWidth) {
        lines.push(current);
        current = chars[i];
      } else {
        current = next;
      }
    }
    if (current) lines.push(current);
    return lines.length ? lines : [""];
  }

  function roundRect(ctx, x, y, w, h, r) {
    var radius = Math.min(r, w / 2, h / 2);
    ctx.beginPath();
    ctx.moveTo(x + radius, y);
    ctx.arcTo(x + w, y, x + w, y + h, radius);
    ctx.arcTo(x + w, y + h, x, y + h, radius);
    ctx.arcTo(x, y + h, x, y, radius);
    ctx.arcTo(x, y, x + w, y, radius);
    ctx.closePath();
  }

  function renderCard(panelId, snapshot) {
    var data = snapshot || snapshotFor(panelId);
    var rows = cardRows(data);
    var pad = 36;
    var lineH = 28;
    var headerH = 118;
    var footerH = 64;
    var bodyH = 36 + Math.max(rows.length, 1) * lineH;
    var height = headerH + bodyH + footerH;
    var canvas = document.createElement("canvas");
    canvas.width = CARD_WIDTH * SCALE;
    canvas.height = height * SCALE;
    var ctx = canvas.getContext("2d");
    if (!ctx) throw new Error("canvas unavailable");
    ctx.scale(SCALE, SCALE);
    ctx.fillStyle = "#0b1220";
    ctx.fillRect(0, 0, CARD_WIDTH, height);
    ctx.fillStyle = "#162033";
    roundRect(ctx, 16, 16, CARD_WIDTH - 32, height - 32, 20);
    ctx.fill();
    ctx.strokeStyle = "#2a3a55";
    ctx.lineWidth = 1;
    roundRect(ctx, 16.5, 16.5, CARD_WIDTH - 33, height - 33, 20);
    ctx.stroke();

    ctx.fillStyle = "#7dd3fc";
    ctx.font = "700 13px " + FONT;
    ctx.fillText("MACRO PULSE", pad, 48);
    ctx.fillStyle = "#e8eef8";
    ctx.font = "700 26px " + FONT;
    var titleLines = wrapText(ctx, data.title || "", CARD_WIDTH - pad * 2);
    ctx.fillText(titleLines[0], pad, 80);
    ctx.fillStyle = "#93a4bf";
    ctx.font = "600 15px " + FONT;
    var headlineLines = wrapText(ctx, data.headline || "", CARD_WIDTH - pad * 2);
    ctx.fillText(headlineLines[0], pad, 106);

    var y = headerH + 8;
    if (!rows.length) {
      ctx.fillStyle = "#93a4bf";
      ctx.font = "500 16px " + FONT;
      ctx.fillText(currentLang() === "zh" ? "暂无" : "N/A", pad, y + 18);
    }
    for (var i = 0; i < rows.length; i++) {
      var row = rows[i];
      var top = y + i * lineH;
      ctx.fillStyle = "#e8eef8";
      ctx.font = "600 15px " + FONT;
      var label = wrapText(ctx, row.label || "", 280)[0];
      ctx.fillText(label, pad, top + 18);
      ctx.font = "700 15px " + FONT;
      var value = String(row.value || "");
      var valueWidth = ctx.measureText(value).width;
      ctx.fillText(value, CARD_WIDTH - pad - 150 - valueWidth, top + 18);
      ctx.fillStyle = "#93a4bf";
      ctx.font = "600 14px " + FONT;
      var detail = wrapText(ctx, row.detail || "", 140)[0];
      var detailWidth = ctx.measureText(detail).width;
      ctx.fillText(detail, CARD_WIDTH - pad - detailWidth, top + 18);
    }

    var footY = height - 40;
    ctx.strokeStyle = "#2a3a55";
    ctx.beginPath();
    ctx.moveTo(pad, footY - 18);
    ctx.lineTo(CARD_WIDTH - pad, footY - 18);
    ctx.stroke();
    ctx.fillStyle = "#93a4bf";
    ctx.font = "500 12px " + FONT;
    var stamp = String(data.stamp || cfg.stamp || "");
    ctx.fillText(stamp, pad, footY);
    var footer = "Macro Pulse · " + (cfg.host || "macromeina.github.io/macro-pulse");
    var footerWidth = ctx.measureText(footer).width;
    ctx.fillText(footer, CARD_WIDTH - pad - footerWidth, footY);
    return canvas;
  }

  function hostNode() {
    return document.body || document.documentElement || null;
  }

  function copyText(text) {
    if (typeof navigator !== "undefined" && navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text);
    }
    return new Promise(function (resolve, reject) {
      try {
        var area = document.createElement("textarea");
        area.value = text;
        area.setAttribute("readonly", "readonly");
        area.style.position = "fixed";
        area.style.left = "-9999px";
        var host = hostNode();
        if (!host || !host.appendChild) {
          reject(new Error("copy unavailable"));
          return;
        }
        host.appendChild(area);
        if (area.select) area.select();
        var ok = document.execCommand && document.execCommand("copy");
        if (area.remove) area.remove();
        else if (host.removeChild) host.removeChild(area);
        if (ok) resolve();
        else reject(new Error("copy failed"));
      } catch (err) {
        reject(err);
      }
    });
  }

  function downloadBlob(blob, filename) {
    var url = URL.createObjectURL(blob);
    var link = document.createElement("a");
    link.href = url;
    link.download = filename;
    link.rel = "noopener";
    var host = hostNode();
    if (host && host.appendChild) host.appendChild(link);
    if (typeof link.click === "function") link.click();
    else link.dispatchEvent && link.dispatchEvent({ type: "click" });
    if (link.remove) link.remove();
    else if (host && host.removeChild) host.removeChild(link);
    setTimeout(function () {
      try { URL.revokeObjectURL(url); } catch (err) {}
    }, 1500);
  }

  function downloadCanvas(canvas, filename) {
    return new Promise(function (resolve, reject) {
      try {
        if (canvas.toBlob) {
          canvas.toBlob(function (blob) {
            if (!blob) {
              reject(new Error("png failed"));
              return;
            }
            downloadBlob(blob, filename);
            resolve(blob);
          }, "image/png");
          return;
        }
        var dataUrl = canvas.toDataURL("image/png");
        var link = document.createElement("a");
        link.href = dataUrl;
        link.download = filename;
        var host = hostNode();
        if (host && host.appendChild) host.appendChild(link);
        if (typeof link.click === "function") link.click();
        if (link.remove) link.remove();
        resolve(dataUrl);
      } catch (err) {
        reject(err);
      }
    });
  }

  function filenameFor(panelId) {
    var stamp = String(cfg.stamp || "").slice(0, 10) || "snapshot";
    return "macro-pulse-" + panelId + "-" + stamp + ".png";
  }

  function setStatus(panelId, message) {
    if (!document.querySelector) return;
    var node = document.querySelector('[data-export-status="' + panelId + '"]');
    if (!node) return;
    node.textContent = message || "";
    if (message) {
      setTimeout(function () {
        if (node.textContent === message) node.textContent = "";
      }, 1800);
    }
  }

  function onCopy(panelId) {
    var copy = uiCopy();
    var text = formatBrief(panelId);
    return copyText(text).then(function () {
      setStatus(panelId, copy.copied);
      return text;
    }).catch(function () {
      setStatus(panelId, copy.failed);
    });
  }

  function onPng(panelId) {
    var copy = uiCopy();
    try {
      var canvas = renderCard(panelId);
      return downloadCanvas(canvas, filenameFor(panelId)).then(function () {
        setStatus(panelId, copy.saved);
        return canvas;
      }).catch(function () {
        setStatus(panelId, copy.failed);
      });
    } catch (err) {
      setStatus(panelId, copy.failed);
      return Promise.resolve(null);
    }
  }

  function bind() {
    if (!document.querySelectorAll) return;
    var copies = document.querySelectorAll("[data-export-copy]");
    for (var i = 0; i < copies.length; i++) {
      copies[i].addEventListener("click", function (event) {
        if (event && event.stopPropagation) event.stopPropagation();
        var panelId = event.currentTarget.getAttribute("data-export-copy");
        if (panelId) onCopy(panelId);
      });
    }
    var pngs = document.querySelectorAll("[data-export-png]");
    for (var j = 0; j < pngs.length; j++) {
      pngs[j].addEventListener("click", function (event) {
        if (event && event.stopPropagation) event.stopPropagation();
        var panelId = event.currentTarget.getAttribute("data-export-png");
        if (panelId) onPng(panelId);
      });
    }
  }

  bind();

  var api = {
    formatBrief: formatBrief,
    snapshotFor: snapshotFor,
    renderCard: renderCard,
    cardRows: cardRows,
    currentLang: currentLang,
    filenameFor: filenameFor,
    onCopy: onCopy,
    onPng: onPng
  };
  if (typeof window !== "undefined") window.MacroPulseExport = api;
  if (typeof globalThis !== "undefined") globalThis.MacroPulseExport = api;
})();
