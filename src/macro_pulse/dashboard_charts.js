(function () {
  var TIP_ID = "chart-tooltip";

  function lang() {
    var token = "";
    try {
      token = (document.documentElement && document.documentElement.lang) || "en";
    } catch (err) {}
    return String(token).toLowerCase().indexOf("zh") === 0 ? "zh" : "en";
  }

  function copy() {
    if (lang() === "zh") {
      return {
        today: "今日",
        week: "一周前",
        month: "一月前",
        change: "变动",
        gold: "黄金",
        yield: "实际利率",
        tip: "TIP",
        dxy: "DXY",
        index: "指数",
        raw: "原值",
        fromStart: "相对起点",
        value: "数值",
        period: "区间变动",
        na: "暂无"
      };
    }
    return {
      today: "Today",
      week: "1W ago",
      month: "1M ago",
      change: "Change",
      gold: "Gold",
      yield: "Real yield",
      tip: "TIP",
      dxy: "DXY",
      index: "Indexed",
      raw: "Print",
      fromStart: "From start",
      value: "Value",
      period: "Period change",
      na: "N/A"
    };
  }

  function tooltip() {
    var node = document.getElementById(TIP_ID);
    if (node) return node;
    node = document.createElement("div");
    node.id = TIP_ID;
    node.className = "chart-tooltip";
    node.setAttribute("hidden", "hidden");
    node.setAttribute("role", "status");
    if (document.body) document.body.appendChild(node);
    return node;
  }

  function hideTip() {
    var node = tooltip();
    node.setAttribute("hidden", "hidden");
    node.innerHTML = "";
  }

  function coversPoint(left, top, width, height, clientX, clientY) {
    return clientX >= left && clientX <= left + width && clientY >= top && clientY <= top + height;
  }

  function clampTip(clientX, clientY) {
    var node = tooltip();
    node.removeAttribute("hidden");
    var pad = 8;
    var gapX = 14;
    var gapY = 16;
    var width = node.offsetWidth || 220;
    var height = node.offsetHeight || 80;
    var viewW = window.innerWidth || 1024;
    var viewH = window.innerHeight || 768;
    var left = clientX + gapX;
    var top = clientY + gapY;
    if (left + width + pad > viewW) left = clientX - width - gapX;
    if (top + height + pad > viewH) top = clientY - height - gapY;
    if (left < pad) left = pad;
    if (top < pad) top = pad;
    if (left + width + pad > viewW) left = Math.max(pad, viewW - width - pad);
    if (top + height + pad > viewH) top = Math.max(pad, viewH - height - pad);
    if (coversPoint(left, top, width, height, clientX, clientY)) {
      var altLeft = clientX - width - gapX;
      var altTop = clientY - height - gapY;
      if (altLeft >= pad && !coversPoint(altLeft, top, width, height, clientX, clientY)) {
        left = altLeft;
      } else if (altTop >= pad && !coversPoint(left, altTop, width, height, clientX, clientY)) {
        top = altTop;
      } else if (
        altLeft >= pad &&
        altTop >= pad &&
        !coversPoint(altLeft, altTop, width, height, clientX, clientY)
      ) {
        left = altLeft;
        top = altTop;
      }
    }
    node.style.left = Math.round(left) + "px";
    node.style.top = Math.round(top) + "px";
    node.setAttribute("data-tip-x", String(Math.round(clientX)));
    node.setAttribute("data-tip-y", String(Math.round(clientY)));
  }

  function showTip(html, clientX, clientY) {
    var node = tooltip();
    node.innerHTML = html;
    clampTip(clientX == null ? 24 : clientX, clientY == null ? 24 : clientY);
  }

  function fmt(value, digits, suffix) {
    if (value == null || value === "") return copy().na;
    var num = Number(value);
    if (!isFinite(num)) return copy().na;
    return num.toFixed(digits) + (suffix || "");
  }

  function signed(value, digits, suffix) {
    if (value == null || value === "") return copy().na;
    var num = Number(value);
    if (!isFinite(num)) return copy().na;
    var text = (num > 0 ? "+" : "") + num.toFixed(digits) + (suffix || "");
    return text;
  }

  function svgPoint(svg, event) {
    var box = svg.getBoundingClientRect ? svg.getBoundingClientRect() : { left: 0, top: 0, width: 1, height: 1 };
    var clientX = event.clientX;
    var clientY = event.clientY;
    if ((clientX == null || clientY == null) && event.touches && event.touches[0]) {
      clientX = event.touches[0].clientX;
      clientY = event.touches[0].clientY;
    }
    if ((clientX == null || clientY == null) && event.changedTouches && event.changedTouches[0]) {
      clientX = event.changedTouches[0].clientX;
      clientY = event.changedTouches[0].clientY;
    }
    return {
      clientX: clientX == null ? box.left + box.width / 2 : clientX,
      clientY: clientY == null ? box.top + 12 : clientY,
      box: box
    };
  }

  function parseJson(node) {
    if (!node) return null;
    try {
      return JSON.parse(node.textContent || "{}");
    } catch (err) {
      return null;
    }
  }

  function bindYieldCurve() {
    var panel = document.querySelector("#yields .chart-panel");
    if (!panel) return;
    var svg = panel.querySelector("svg.yield-chart");
    var dataNode = panel.querySelector("[data-yield-curve-data]");
    var payload = parseJson(dataNode);
    if (!svg || !payload || !payload.tenors || payload.tenors.length < 2) return;
    var tenors = payload.tenors;
    var cross = svg.querySelector(".yield-crosshair");
    var dots = svg.querySelectorAll(".yield-active");
    var view = svg.viewBox && svg.viewBox.baseVal ? svg.viewBox.baseVal : { width: 640, height: 292 };
    var left = payload.left || 58;
    var right = payload.right || 22;
    var top = payload.top || 22;
    var bottom = payload.bottom || 42;
    var plotW = view.width - left - right;
    var plotH = view.height - top - bottom;
    var active = -1;

    function xAt(index) {
      if (tenors.length === 1) return left + plotW / 2;
      return left + (plotW * index) / (tenors.length - 1);
    }

    function hide() {
      active = -1;
      hideTip();
      if (cross) cross.setAttribute("hidden", "hidden");
      for (var i = 0; i < dots.length; i++) dots[i].setAttribute("hidden", "hidden");
    }

    function show(index, clientX, clientY) {
      var row = tenors[index];
      if (!row) return;
      active = index;
      var labels = copy();
      var html = "<strong>" + (row.label || "") + "</strong>";
      html += labels.today + ": " + fmt(row.today, 2, "%") + "<br>";
      html += labels.week + ": " + fmt(row.week, 2, "%");
      if (row.week != null && row.today != null) {
        html += " · " + signed((row.today - row.week) * 100, 1, " bp");
      }
      html += "<br>" + labels.month + ": " + fmt(row.month, 2, "%");
      if (row.month != null && row.today != null) {
        html += " · " + signed((row.today - row.month) * 100, 1, " bp");
      }
      showTip(html, clientX, clientY);
      var x = xAt(index);
      if (cross) {
        cross.setAttribute("x1", x.toFixed(1));
        cross.setAttribute("x2", x.toFixed(1));
        cross.setAttribute("y1", String(top));
        cross.setAttribute("y2", String(top + plotH));
        cross.removeAttribute("hidden");
      }
      for (var d = 0; d < dots.length; d++) {
        var series = dots[d].getAttribute("data-series");
        var value = series === "1w" ? row.week : series === "1m" ? row.month : row.today;
        if (value == null || payload.ymin == null || payload.span == null) {
          dots[d].setAttribute("hidden", "hidden");
          continue;
        }
        var y = top + plotH * (1 - (Number(value) - payload.ymin) / payload.span);
        dots[d].setAttribute("cx", x.toFixed(1));
        dots[d].setAttribute("cy", y.toFixed(1));
        dots[d].removeAttribute("hidden");
      }
    }

    function indexFromEvent(event) {
      var point = svgPoint(svg, event);
      var ratio = point.box.width ? view.width / point.box.width : 1;
      var localX = (point.clientX - point.box.left) * ratio;
      var best = 0;
      var bestDist = Infinity;
      for (var i = 0; i < tenors.length; i++) {
        var dist = Math.abs(localX - xAt(i));
        if (dist < bestDist) {
          bestDist = dist;
          best = i;
        }
      }
      return { index: best, clientX: point.clientX, clientY: point.clientY };
    }

    function onMove(event) {
      var hit = indexFromEvent(event);
      show(hit.index, hit.clientX, hit.clientY);
    }

    svg.setAttribute("tabindex", "0");
    svg.addEventListener("mousemove", onMove);
    svg.addEventListener("pointermove", onMove);
    svg.addEventListener("mouseleave", hide);
    svg.addEventListener("click", onMove);
    svg.addEventListener("focus", function () {
      show(active >= 0 ? active : tenors.length - 1, 48, 48);
    });
    svg.addEventListener("blur", hide);
    svg.addEventListener("keydown", function (event) {
      var key = event.key || "";
      if (key !== "ArrowLeft" && key !== "ArrowRight" && key !== "Home" && key !== "End") return;
      if (event.preventDefault) event.preventDefault();
      var next = active < 0 ? 0 : active;
      if (key === "ArrowLeft") next = Math.max(0, next - 1);
      if (key === "ArrowRight") next = Math.min(tenors.length - 1, next + 1);
      if (key === "Home") next = 0;
      if (key === "End") next = tenors.length - 1;
      var box = svg.getBoundingClientRect ? svg.getBoundingClientRect() : { left: 40, top: 40, width: 200 };
      show(next, box.left + 40, box.top + 24);
    });
    svg.addEventListener("touchstart", function (event) {
      onMove(event);
    }, { passive: true });
    svg.addEventListener("touchmove", function (event) {
      onMove(event);
    }, { passive: true });
  }

  function rebase(values) {
    var base = null;
    for (var i = 0; i < values.length; i++) {
      if (values[i] != null && values[i] !== 0) {
        base = values[i];
        break;
      }
    }
    return values.map(function (value) {
      if (value == null || base == null) return null;
      return (100 * value) / base;
    });
  }

  function invertIndex(values) {
    return values.map(function (value) {
      return value == null ? null : 200 - value;
    });
  }

  function bindGoldCycle() {
    var panel = document.querySelector("#gold-cycle .gold-cycle-panel");
    if (!panel) return;
    var svg = panel.querySelector("svg.gold-cycle-chart");
    var dataNode = panel.querySelector("[data-gold-cycle-data]");
    var payload = parseJson(dataNode);
    if (!svg || !payload) return;
    var points = payload.points || [];
    if (points.length < 2) return;
    var cross = svg.querySelector(".gold-cycle-crosshair");
    var marks = {
      gold: svg.querySelector(".gold-active-gold"),
      yield: svg.querySelector(".gold-active-yield"),
      dxy: svg.querySelector(".gold-active-dxy")
    };
    var view = svg.viewBox && svg.viewBox.baseVal ? svg.viewBox.baseVal : { width: 720, height: 308 };
    var left = 64;
    var right = 18;
    var top = 20;
    var bottom = 44;
    var plotW = view.width - left - right;
    var plotH = view.height - top - bottom;
    var goldIdx = rebase(points.map(function (point) { return point.g; }));
    var dxyIdx = rebase(points.map(function (point) { return point.x; }));
    var yieldRaw = rebase(points.map(function (point) { return point.y; }));
    var yieldIdx = payload.tip ? yieldRaw : invertIndex(yieldRaw);
    var plotted = [];
    [goldIdx, yieldIdx, dxyIdx].forEach(function (series) {
      series.forEach(function (value) {
        if (value != null) plotted.push(value);
      });
    });
    var ymin = Math.min.apply(null, plotted);
    var ymax = Math.max.apply(null, plotted);
    var pad = Math.max((ymax - ymin) * 0.16, 2);
    ymin -= pad;
    ymax += pad;
    var span = ymax > ymin ? ymax - ymin : 1;
    var start = points[0] || {};

    function xAt(index) {
      if (points.length === 1) return left + plotW / 2;
      return left + (plotW * index) / (points.length - 1);
    }
    function yAt(value) {
      return top + plotH * (1 - (value - ymin) / span);
    }
    function hide() {
      hideTip();
      if (cross) cross.setAttribute("hidden", "hidden");
      ["gold", "yield", "dxy"].forEach(function (key) {
        if (marks[key]) marks[key].setAttribute("hidden", "hidden");
      });
    }
    function place(mark, index, value) {
      if (!mark) return;
      if (value == null) {
        mark.setAttribute("hidden", "hidden");
        return;
      }
      mark.setAttribute("cx", xAt(index).toFixed(1));
      mark.setAttribute("cy", yAt(value).toFixed(1));
      mark.removeAttribute("hidden");
    }
    function seriesLine(label, indexed, raw, startRaw, digits, suffix) {
      var labels = copy();
      var change = raw != null && startRaw != null ? raw - startRaw : null;
      return (
        label +
        ": " +
        labels.index +
        " " +
        fmt(indexed, 1, "") +
        " · " +
        labels.raw +
        " " +
        fmt(raw, digits, suffix) +
        " · " +
        labels.fromStart +
        " " +
        signed(change, digits, suffix)
      );
    }
    function show(index, clientX, clientY) {
      var point = points[index];
      if (!point) return;
      var labels = copy();
      var pack = (payload.labels && (payload.labels[lang()] || payload.labels.en)) || {};
      var yieldLabel = pack.yield || (payload.tip ? labels.tip : labels.yield);
      var html = "<strong>" + point.d + "</strong>";
      html += seriesLine(pack.gold || labels.gold, goldIdx[index], point.g, start.g, 2, "") + "<br>";
      html +=
        seriesLine(
          yieldLabel,
          yieldIdx[index],
          point.y,
          start.y,
          2,
          payload.tip ? "" : "%"
        ) + "<br>";
      html += seriesLine(pack.dxy || labels.dxy, dxyIdx[index], point.x, start.x, 2, "");
      showTip(html, clientX, clientY);
      if (cross) {
        var x = xAt(index);
        cross.setAttribute("x1", x.toFixed(1));
        cross.setAttribute("x2", x.toFixed(1));
        cross.setAttribute("y1", String(top));
        cross.setAttribute("y2", String(top + plotH));
        cross.removeAttribute("hidden");
      }
      place(marks.gold, index, goldIdx[index]);
      place(marks.yield, index, yieldIdx[index]);
      place(marks.dxy, index, dxyIdx[index]);
    }
    function indexFromEvent(event) {
      var point = svgPoint(svg, event);
      var ratio = point.box.width ? view.width / point.box.width : 1;
      var localX = (point.clientX - point.box.left) * ratio;
      var t = (localX - left) / plotW;
      if (t < 0) t = 0;
      if (t > 1) t = 1;
      return {
        index: Math.round(t * (points.length - 1)),
        clientX: point.clientX,
        clientY: point.clientY
      };
    }
    function onMove(event) {
      var hit = indexFromEvent(event);
      show(hit.index, hit.clientX, hit.clientY);
    }
    svg.setAttribute("tabindex", "0");
    svg.addEventListener("mousemove", onMove);
    svg.addEventListener("pointermove", onMove);
    svg.addEventListener("mouseleave", hide);
    svg.addEventListener("click", onMove);
    svg.addEventListener("focus", function () {
      show(points.length - 1, 48, 48);
    });
    svg.addEventListener("blur", hide);
    svg.addEventListener("keydown", function (event) {
      var key = event.key || "";
      if (key !== "ArrowLeft" && key !== "ArrowRight") return;
      if (event.preventDefault) event.preventDefault();
      var current = Number(svg.getAttribute("data-active-index") || points.length - 1);
      current = key === "ArrowLeft" ? Math.max(0, current - 1) : Math.min(points.length - 1, current + 1);
      svg.setAttribute("data-active-index", String(current));
      var box = svg.getBoundingClientRect ? svg.getBoundingClientRect() : { left: 40, top: 40 };
      show(current, box.left + 40, box.top + 24);
    });
    svg.addEventListener("touchstart", onMove, { passive: true });
    svg.addEventListener("touchmove", onMove, { passive: true });
  }

  function bindSparklines() {
    var nodes = document.querySelectorAll("[data-sparkline]");
    for (var i = 0; i < nodes.length; i++) bindSpark(nodes[i]);
  }

  function bindSpark(wrap) {
    var svg = wrap.querySelector("svg.sparkline");
    var dataNode = wrap.querySelector("[data-spark-data]");
    var payload = parseJson(dataNode);
    if (!svg || !payload || !payload.v || payload.v.length < 2) return;
    var values = payload.v;
    var dates = payload.d || [];
    var xs = payload.x || [];
    var ys = payload.y || [];
    var dot = svg.querySelector(".spark-active");
    var active = values.length - 1;

    function hide() {
      hideTip();
      if (dot) dot.setAttribute("hidden", "hidden");
    }
    function show(index, clientX, clientY) {
      if (index < 0 || index >= values.length) return;
      active = index;
      var labels = copy();
      var start = values[0];
      var last = values[index];
      var change = last - start;
      var pct = start ? (change / start) * 100 : null;
      var unit = payload.u || "";
      var digits = payload.p == null ? 2 : payload.p;
      var html = "<strong>" + (dates[index] || labels.value) + "</strong>";
      html += labels.value + ": " + fmt(last, digits, unit) + "<br>";
      html += labels.period + ": " + signed(change, digits, unit);
      if (pct != null) html += " · " + signed(pct, 2, "%");
      showTip(html, clientX, clientY);
      if (dot && xs[index] != null && ys[index] != null) {
        dot.setAttribute("cx", Number(xs[index]).toFixed(1));
        dot.setAttribute("cy", Number(ys[index]).toFixed(1));
        dot.removeAttribute("hidden");
      }
    }
    function indexFromEvent(event) {
      var point = svgPoint(svg, event);
      var box = point.box;
      var t = box.width ? (point.clientX - box.left) / box.width : 1;
      if (t < 0) t = 0;
      if (t > 1) t = 1;
      return {
        index: Math.round(t * (values.length - 1)),
        clientX: point.clientX,
        clientY: point.clientY
      };
    }
    function onMove(event) {
      var hit = indexFromEvent(event);
      show(hit.index, hit.clientX, hit.clientY);
    }
    wrap.setAttribute("tabindex", "0");
    wrap.addEventListener("mousemove", onMove);
    wrap.addEventListener("pointermove", onMove);
    wrap.addEventListener("mouseleave", hide);
    wrap.addEventListener("click", onMove);
    wrap.addEventListener("focus", function () {
      var box = wrap.getBoundingClientRect ? wrap.getBoundingClientRect() : { left: 24, top: 24 };
      show(active, box.left + 12, box.top + 8);
    });
    wrap.addEventListener("blur", hide);
    wrap.addEventListener("keydown", function (event) {
      var key = event.key || "";
      if (key !== "ArrowLeft" && key !== "ArrowRight") return;
      if (event.preventDefault) event.preventDefault();
      active = key === "ArrowLeft" ? Math.max(0, active - 1) : Math.min(values.length - 1, active + 1);
      var box = wrap.getBoundingClientRect ? wrap.getBoundingClientRect() : { left: 24, top: 24 };
      show(active, box.left + 12, box.top + 8);
    });
    wrap.addEventListener("touchstart", onMove, { passive: true });
    wrap.addEventListener("touchmove", onMove, { passive: true });
  }

  bindYieldCurve();
  bindGoldCycle();
  bindSparklines();
})();
