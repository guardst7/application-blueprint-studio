"use strict";

const format = new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 });
const display = value => value === null ? "Unavailable" : format.format(value);
const trendKinds = new Set(["Sparkline", "Line chart", "Multi-series line", "Area chart", "Stacked area"]);
const gaugeKinds = new Set(["Radial gauge", "Bullet gauge", "Progress bar", "Status indicator"]);

function element(tag, label) {
  const node = document.createElement(tag);
  if (label !== undefined) node.textContent = label;
  return node;
}

function selectionUrl(panel, pick, clearSame = true) {
  const target = new URL(panel.dataset.selectUrl, window.location.href);
  if (!clearSame || new URLSearchParams(location.search).get("pick") !== pick) {
    target.searchParams.set("pick", pick);
  }
  return target.href;
}

/** Provide keyboard access to the same marks and exact values shown on canvas. */
function chartData(panel, spec) {
  const region = panel.querySelector("[data-values]");
  const details = region.closest("details");
  const points = spec.series.flatMap(series => series.points.map(point => [series.name, point]));
  if (!points.length) {
    region.textContent = "No observations match the current scope.";
    return;
  }
  const scroll = element("div");
  scroll.className = "table-scroll";
  scroll.tabIndex = 0;
  const table = element("table");
  table.setAttribute("aria-label", spec.title + " values");
  const labels = ["Series", "Observation", ...(spec.kind === "Scatter" ? ["Availability (%)"] : []), spec.unit];
  const head = table.createTHead().insertRow();
  for (const label of labels) {
    const column = element("th", label);
    column.scope = "col";
    head.append(column);
  }
  const body = table.createTBody();
  scroll.append(table);
  const next = element("button", "Show 50 more");
  next.type = "button";
  next.className = "secondary more";
  const status = element("p");
  status.className = "note";
  status.setAttribute("aria-live", "polite");
  let end = 0;
  function append() {
    for (const [series, point] of points.slice(end, end + 50)) {
      const row = body.insertRow();
      row.insertCell().textContent = series;
      const label = row.insertCell();
      if (point.pick) {
        const link = element("a", point.label);
        link.href = selectionUrl(panel, point.pick);
        label.append(link);
      } else {
        label.textContent = point.label;
      }
      if (spec.kind === "Scatter") row.insertCell().textContent = display(point.x);
      row.insertCell().textContent = display(point.value);
    }
    end = Math.min(points.length, end + 50);
    next.hidden = end >= points.length;
    status.textContent = format.format(end) + " of " + format.format(points.length) + " values shown";
  }
  region.append(scroll, status, next);
  next.addEventListener("click", append);
  details.addEventListener("toggle", () => {
    if (details.open && end === 0) append();
  });
}

function quantile(values, q) {
  const i = (values.length - 1) * q;
  return values[Math.floor(i)] + (values[Math.ceil(i)] - values[Math.floor(i)]) * (i % 1);
}

/** Render one component and retain geometries for pointer selection. */
function mountChart(panel) {
  const spec = JSON.parse(panel.querySelector('script[type="application/json"]').textContent);
  const canvas = panel.querySelector("canvas");
  const tooltip = panel.querySelector(".chart-tooltip");
  const ctx = canvas.getContext("2d");
  const legend = panel.querySelector("[data-legend]");
  const hidden = new Set();
  let colors, width, height, area, marks, coords, brush, drag;
  const label = (value, x, y, align = "left", ink = colors.muted) => {
    ctx.fillStyle = ink;
    ctx.textAlign = align;
    ctx.fillText(value, x, y);
  };
  function line(x1, y1, x2, y2, color = colors.line, size = 1) {
    ctx.strokeStyle = color;
    ctx.lineWidth = size;
    ctx.beginPath();
    ctx.moveTo(x1, y1);
    ctx.lineTo(x2, y2);
    ctx.stroke();
  }
  function box(x, y, w, h, color) {
    ctx.fillStyle = color;
    ctx.fillRect(x, y, w, h);
  }
  function rect(point, series, x, y, w, h, color) {
    box(x, y, w, h, color);
    if (point.active) {
      ctx.strokeStyle = colors.ink;
      ctx.lineWidth = 2;
      ctx.strokeRect(x, y, w, h);
    }
    marks.push({ point, series, hit: (px, py) => px >= x && px <= x + w && py >= y && py <= y + h });
  }
  function dot(point, series, x, y, color, radius = 3.5) {
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.arc(x, y, radius, 0, 2 * Math.PI);
    ctx.fill();
    if (point.active) {
      ctx.strokeStyle = colors.ink;
      ctx.lineWidth = 2;
      ctx.stroke();
    }
    marks.push({ point, series, hit: (px, py) => Math.hypot(px - x, py - y) <= Math.max(6, radius) });
  }
  function xAt(index, count, centered = true) {
    return area.left + area.w * (centered ? (index + 0.5) / count : index / Math.max(1, count - 1));
  }
  function names(points, centered = true) {
    const limit = Math.max(2, Math.floor(area.w / 76));
    const step = Math.max(1, Math.ceil(points.length / limit));
    points.forEach((point, index) => {
      if (index % step === 0) label(shorten(point.label, 12), xAt(index, points.length, centered), area.bottom + 17, "center");
    });
  }
  function axis(values, fixed = null) {
    let [min, max] = fixed || [Math.min(0, ...values), Math.max(0, ...values)];
    if (min === max) max = min + 1;
    const y = value => area.bottom - area.h * (value - min) / (max - min);
    for (let tick = 0; tick <= 4; tick++) {
      const value = min + tick / 4 * (max - min);
      const py = y(value);
      line(area.left, py, area.right, py);
      label(new Intl.NumberFormat(undefined, { notation: "compact", maximumFractionDigits: 1 }).format(value),
            area.left - 8, py + 4, "right");
    }
    line(area.left, y(0), area.right, y(0), colors.muted);
    return { y, inverse: py => min + (area.bottom - py) / area.h * (max - min) };
  }
  const shorten = (text, max) => text.length > max ? text.slice(0, max - 1) + "…" : text;

  function trends(series) {
    const n = series[0].points.length;
    const stacked = spec.kind === "Stacked area";
    const filled = stacked || spec.kind === "Area chart";
    const cumulative = Array(n).fill(0);
    const values = stacked
      ? Array.from({ length: n }, (_, i) => series.reduce((sum, group) => sum + (group.points[i].value || 0), 0))
      : numeric(series);
    const { y } = axis(values);
    const x = i => xAt(i, n, n === 1);
    names(series[0].points, n === 1);
    brush = (a, b) => {
      const index = pixel => Math.max(0, Math.min(n - 1, Math.round((pixel - area.left) / area.w * (n - 1))));
      const first = JSON.parse(series[0].points[index(Math.min(a.x, b.x))].pick)[1].From;
      const last = JSON.parse(series[0].points[index(Math.max(a.x, b.x))].pick)[1].Through;
      return JSON.stringify([first + " to " + last, { From: first, Through: last }, null]);
    };
    for (const group of series) {
      let segment = [];
      const render = () => {
        if (!segment.length) return;
        if (filled && segment.length > 1) {
          ctx.beginPath();
          segment.forEach(([px, py]) => ctx.lineTo(px, py));
          [...segment].reverse().forEach(([px, , base]) => ctx.lineTo(px, base));
          ctx.closePath();
          ctx.fillStyle = group.color;
          ctx.globalAlpha = stacked ? 0.36 : 0.22;
          ctx.fill();
          ctx.globalAlpha = 1;
        }
        segment.slice(1).forEach(([px, py], index) => line(segment[index][0], segment[index][1], px, py, group.color, 2));
        for (const [px, py, , point] of segment) dot(point, group.name, px, py, group.color, n > 90 ? 1.45 : 3);
        segment = [];
      };
      group.points.forEach((point, i) => {
        if (point.value === null) {
          render();
          return;
        }
        const base = stacked ? cumulative[i] : 0;
        segment.push([x(i), y(base + point.value), y(base), point]);
        if (stacked) cumulative[i] += point.value;
      });
      render();
    }
  }

  function bars(series) {
    const points = series[0].points;
    const n = points.length;
    const stacked = ["Stacked bar", "100% stacked bar"].includes(spec.kind);
    const sums = Array(n).fill(0);
    const values = stacked
      ? sums.map((_, i) => series.reduce((sum, group) => sum + (group.points[i].value || 0), 0))
      : numeric(series);
    const { y } = axis(values, spec.kind === "100% stacked bar" ? [0, 100] : null);
    const slot = area.w / n;
    const total = Math.min(64, slot * 0.76);
    const size = total / (stacked ? 1 : series.length);
    names(points);
    for (const [j, group] of series.entries()) {
      group.points.forEach((point, i) => {
        if (point.value === null) return;
        const base = stacked ? sums[i] : 0;
        const end = base + point.value;
        if (stacked) sums[i] = end;
        const px = xAt(i, n) - total / 2 + (stacked ? 0 : j * size);
        rect(point, group.name, px, Math.min(y(base), y(end)), Math.max(1, size - 1),
             Math.max(1, Math.abs(y(base) - y(end))), group.color);
      });
    }
  }

  function ranking(series) {
    const group = series[0];
    const maximum = Math.max(1, ...numeric(series));
    const h = area.h / group.points.length;
    group.points.forEach((point, index) => {
      if (point.value === null) return;
      const y = area.top + index * h;
      const w = (area.w - 84) * point.value / maximum;
      label(shorten(point.label, 10), area.left + 15, y + h / 2 + 3, "right");
      rect(point, group.name, area.left + 22, y + h * 0.12, Math.max(1, w), h * 0.75, group.color);
      label(display(point.value), area.left + 27 + w, y + h / 2 + 3);
    });
  }

  function waterfall(series) {
    const group = series[0];
    let current = spec.baseline || 0;
    const steps = [{ label: "Planned", value: current, from: 0, to: current }];
    for (const point of group.points) {
      if (point.value === null) continue;
      steps.push({ ...point, from: current, to: current + point.value });
      current += point.value;
    }
    steps.push({ label: "Actual", value: current, from: 0, to: current });
    const { y } = axis(steps.flatMap(point => [point.from, point.to]));
    const w = area.w / steps.length * 0.6;
    names(steps);
    steps.forEach((point, i) => {
      const center = xAt(i, steps.length);
      const color = i === 0 || i === steps.length - 1 ? colors.ink : colors.series[point.value < 0 ? 4 : 1];
      rect(point, group.name, center - w / 2, Math.min(y(point.from), y(point.to)),
           w, Math.max(1, Math.abs(y(point.from) - y(point.to))), color);
      if (i + 1 < steps.length) {
        line(center + w / 2, y(point.to), xAt(i + 1, steps.length) - w / 2, y(point.to), colors.muted);
      }
    });
  }

  function donut(series) {
    const group = series[0];
    const total = group.points.reduce((sum, point) => sum + (point.value || 0), 0);
    if (total <= 0) return empty("No positive values for composition");
    const x = width / 2;
    const y = height / 2;
    const r = Math.min(x - 8, y - 8);
    const inner = spec.pie ? 0 : r * 0.65;
    let start = -Math.PI / 2;
    group.points.forEach((point, index) => {
      if (!point.value || point.value < 0) return;
      const from = start;
      const end = from + 2 * Math.PI * point.value / total;
      ctx.beginPath();
      ctx.arc(x, y, r, from, end);
      ctx.arc(x, y, inner, end, from, true);
      ctx.closePath();
      ctx.fillStyle = colors.series[index % colors.series.length];
      ctx.fill();
      ctx.strokeStyle = point.active ? colors.ink : colors.surface;
      ctx.lineWidth = point.active ? 3 : 2;
      ctx.stroke();
      marks.push({ point, series: (100 * point.value / total).toFixed(1) + "% of total", hit: (px, py) => {
        const distance = Math.hypot(px - x, py - y);
        const raw = Math.atan2(py - y, px - x);
        const angle = raw < -Math.PI / 2 ? raw + 2 * Math.PI : raw;
        return distance >= inner && distance <= r && angle >= from && angle < end;
      } });
      start = end;
    });
    if (!spec.pie) label(display(total), x, y + 4, "center", colors.ink);
  }

  function treemap(series) {
    const sum = group => group.points.reduce((value, point) => value + Math.max(0, point.value || 0), 0);
    const total = series.reduce((value, group) => value + sum(group), 0);
    if (!total) return empty("No positive values for composition");
    let x = 8;
    for (const group of series) {
      const groupTotal = sum(group);
      if (!groupTotal) continue;
      const w = (width - 16) * groupTotal / total;
      let y = 27;
      if (w > 38) label(shorten(group.name, Math.max(4, Math.floor(w / 7))), x + 4, 17, "left", colors.ink);
      for (const point of group.points) {
        if (!point.value || point.value < 0) continue;
        const h = (height - 35) * point.value / groupTotal;
        rect(point, group.name, x + 1, y, Math.max(1, w - 2), Math.max(1, h - 2), group.color);
        if (w > 55 && h > 26) {
          box(x + 6, y + 6, w - 13, 18, colors.surface);
          label(shorten(point.label, Math.max(5, Math.floor((w - 20) / 7))), x + 9, y + 19);
        }
        y += h;
      }
      x += w;
    }
  }

  function scatter(series) {
    const group = series[0];
    const { y, inverse } = axis(numeric(series));
    const getX = value => area.left + area.w * value / 100;
    for (let value = 0; value <= 100; value += 20) {
      label(value + "%", getX(value), area.bottom + 17, "center");
    }
    for (const point of group.points) {
      dot(point, group.name, getX(point.x), y(point.value), group.color, group.points.length > 100 ? 2.4 : 4);
    }
    brush = (a, b) => {
      const x = p => Math.max(0, Math.min(100, (p.x - area.left) / area.w * 100));
      const v = p => Math.max(0, inverse(Math.max(area.top, Math.min(area.bottom, p.y))));
      return JSON.stringify(["Scatter range", {
        "Minimum scatter availability": String(Math.min(x(a), x(b))),
        "Maximum scatter availability": String(Math.max(x(a), x(b))),
        "Minimum scatter cost": String(Math.min(v(a), v(b))),
        "Maximum scatter cost": String(Math.max(v(a), v(b))),
      }, null]);
    };
  }

  function heatmap(series) {
    const max = Math.max(1, ...numeric(series));
    const h = area.h / series.length;
    const w = area.w / series[0].points.length;
    names(series[0].points);
    series.forEach((group, i) => {
      const y = area.top + i * h;
      label(group.name, area.left - 8, y + h / 2 + 3, "right");
      group.points.forEach((point, j) => {
        ctx.globalAlpha = point.value ? 0.24 + 0.76 * point.value / max : 0.12;
        rect(point, group.name, area.left + j * w, y, Math.max(1, w - 2), Math.max(1, h - 2), colors.series[0]);
        ctx.globalAlpha = 1;
      });
    });
    label("0 – " + format.format(max) + " starts", area.right, area.top - 3, "right");
  }

  function boxplot(series) {
    const { y } = axis(numeric(series));
    names(series.map(group => ({ label: group.name })));
    series.forEach((group, i) => {
      const values = group.points.map(point => point.value).filter(value => value !== null).sort((a, b) => a - b);
      if (!values.length) return;
      const [q1, median, q3] = [0.25, 0.5, 0.75].map(q => quantile(values, q));
      const iqr = q3 - q1;
      const inside = values.filter(value => value >= q1 - 1.5 * iqr && value <= q3 + 1.5 * iqr);
      const lo = inside[0];
      const hi = inside.at(-1);
      const x = xAt(i, series.length);
      const w = Math.min(43, area.w / series.length * 0.55);
      line(x, y(lo), x, y(hi), group.color, 2);
      for (const end of [lo, hi]) line(x - w / 4, y(end), x + w / 4, y(end), group.color, 2);
      rect({ label: "Median", value: median }, group.name, x - w / 2, y(q3), w, Math.max(2, y(q1) - y(q3)), group.color);
      line(x - w / 2, y(median), x + w / 2, y(median), colors.surface, 2);
      for (const v of new Set(values.filter(value => value < lo || value > hi))) {
        dot({ label: "Outlier", value: v }, group.name, x, y(v), group.color, 2);
      }
    });
  }

  function gauge(series) {
    const group = series[0];
    const point = group.points[0];
    const value = point.value;
    const [min, max] = spec.bounds;
    const ratio = n => Math.max(0, Math.min(1, (n - min) / (max - min)));
    const center = width / 2;
    const status = spec.kind === "Status indicator";
    ctx.font = "bold 26px system-ui";
    if (status) {
      label(display(value), center, 69, "center", colors.ink);
      ctx.font = "13px system-ui";
      label(point.label, center, 96, "center");
      if (point.pick) marks.push({ point, series: group.name, hit: (x, y) => x > center - 70 && x < center + 70 && y > 36 && y < 110 });
      return;
    }
    if (spec.kind === "Radial gauge") {
      const y = height * 0.76;
      const radius = Math.min(center - 18, y - 20, 92);
      const arc = (from, to, color, stroke) => {
        ctx.beginPath();
        ctx.arc(center, y, radius, Math.PI * (1 + from), Math.PI * (1 + to));
        ctx.strokeStyle = color;
        ctx.lineWidth = stroke;
        ctx.stroke();
      };
      arc(0, 1, colors.line, 22);
      [0, ...spec.ranges, max].slice(0, -1).forEach((from, i) => {
        arc(ratio(from), ratio([...spec.ranges, max][i]), colors.series[[4, 3, 1][i]], 7);
      });
      const angle = Math.PI * (1 + ratio(value));
      line(center, y, center + 0.83 * radius * Math.cos(angle), y + 0.83 * radius * Math.sin(angle), colors.ink, 3);
      label(display(value) + "%", center, y + 32, "center", colors.ink);
      ctx.font = "12px system-ui";
      label("Target " + spec.baseline + "%", center, y + 50, "center");
      return;
    }
    const x = 23, w = width - 46, y = 75;
    box(x, y, w, 23, colors.line);
    for (const [index, bound] of spec.ranges.entries()) {
      const base = index ? ratio(spec.ranges[index - 1]) : 0;
      ctx.globalAlpha = 0.25;
      box(x + w * base, y, w * (ratio(bound) - base), 23, colors.series[3 - index]);
      ctx.globalAlpha = 1;
    }
    box(x, y + 5, w * ratio(value), 13, group.color);
    if (spec.baseline !== null) {
      const target = x + w * ratio(spec.baseline);
      line(target, y - 5, target, y + 28, colors.ink, 2);
      ctx.font = "12px system-ui";
      label("Target " + display(spec.baseline) + " " + spec.unit, Math.min(target, width - 116), y + 49);
    }
    ctx.font = "bold 24px system-ui";
    label(display(value) + " " + spec.unit, center, 50, "center", colors.ink);
  }

  function numeric(series) {
    return series.flatMap(group => group.points.map(point => point.value)).filter(value => value !== null);
  }
  function empty(message) {
    label(message, width / 2, height / 2, "center");
  }
  function draw() {
    const style = getComputedStyle(panel);
    const color = key => style.getPropertyValue(key).trim();
    colors = { line: color("--line"), ink: color("--ink"), muted: color("--muted"), surface: color("--surface"),
      series: Array.from({ length: 5 }, (_, i) => color("--chart-" + (i + 1))) };
    width = Math.max(160, canvas.clientWidth);
    height = canvas.clientHeight;
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.font = "11px system-ui";
    const left = 47, right = width - 29, top = 17, bottom = height - 33;
    area = { left, right, top, bottom, w: right - left, h: bottom - top };
    marks = [];
    brush = null;
    const series = spec.series.map((group, i) => ({ ...group, color: colors.series[i % 5] }))
      .filter(group => !hidden.has(group.name) && group.points.length);
    if (!series.length || !numeric(series).length) return empty("No observations in this view");
    if (trendKinds.has(spec.kind)) trends(series);
    else if (gaugeKinds.has(spec.kind)) gauge(series);
    else {
      const renderers = { "Horizontal bar": ranking, Waterfall: waterfall, "Pie / donut": donut,
        Treemap: treemap, Scatter: scatter, Heatmap: heatmap, "Box plot": boxplot };
      (renderers[spec.kind] || bars)(series);
    }
    if (drag && coords) {
      const x = Math.min(drag.x, coords.x), y = Math.min(drag.y, coords.y);
      ctx.globalAlpha = 0.18;
      box(x, spec.kind === "Scatter" ? y : area.top, Math.abs(drag.x - coords.x),
          spec.kind === "Scatter" ? Math.abs(drag.y - coords.y) : area.h, colors.series[0]);
      ctx.globalAlpha = 1;
    }
  }

  function position(event) {
    const bounds = canvas.getBoundingClientRect();
    return { x: event.clientX - bounds.left, y: event.clientY - bounds.top };
  }
  function markAt(pos) {
    return marks.findLast(mark => mark.hit(pos.x, pos.y));
  }

  canvas.addEventListener("pointermove", event => {
    coords = position(event);
    if (drag) draw();
    const mark = drag ? null : markAt(coords);
    tooltip.hidden = !mark;
    canvas.classList.toggle("clickable", !!mark?.point.pick);
    if (mark) {
      tooltip.textContent = mark.series + " · " + mark.point.label + " · " + display(mark.point.value) + " " + spec.unit;
      tooltip.style.left = Math.max(4, Math.min(width - tooltip.offsetWidth - 3, coords.x + 10)) + "px";
      tooltip.style.top = Math.max(0, coords.y - tooltip.offsetHeight - 9) + "px";
    }
  });
  canvas.addEventListener("pointerleave", () => { tooltip.hidden = true; });
  canvas.addEventListener("pointerdown", event => {
    if (event.button !== 0 || !brush || event.pointerType === "touch") return;
    drag = position(event);
    canvas.setPointerCapture(event.pointerId);
  });
  canvas.addEventListener("pointercancel", () => { drag = null; draw(); });
  canvas.addEventListener("pointerup", event => {
    if (event.button !== 0) return;
    const end = position(event);
    const start = drag;
    drag = null;
    if (brush && start && Math.abs(end.x - start.x) > 8 &&
        (spec.kind !== "Scatter" || Math.abs(end.y - start.y) > 8)) {
      window.location.assign(selectionUrl(panel, brush(start, end), false));
      return;
    }
    const mark = markAt(end);
    if (mark?.point.pick) window.location.assign(selectionUrl(panel, mark.point.pick));
    else if (start) draw();
  });

  if (spec.kind === "Pie / donut") {
    const total = (spec.series[0]?.points || []).reduce((sum, point) => sum + (point.value || 0), 0);
    for (const [i, point] of (spec.series[0]?.points || []).entries()) {
      if (!point.pick || !total) continue;
      const link = element("a", point.label + " " + format.format(100 * point.value / total) + "%");
      link.className = "series series-" + i % 5;
      link.href = selectionUrl(panel, point.pick);
      legend.append(link);
    }
  } else if (spec.series.length > 1 && !["Heatmap", "Box plot", "Treemap"].includes(spec.kind)) {
    for (const [i, group] of spec.series.entries()) {
      const button = element("button", group.name);
      button.className = "series series-" + i % 5;
      button.type = "button";
      button.setAttribute("aria-pressed", "true");
      button.addEventListener("click", () => {
        if (hidden.has(group.name)) hidden.delete(group.name);
        else hidden.add(group.name);
        button.setAttribute("aria-pressed", String(!hidden.has(group.name)));
        draw();
      });
      legend.append(button);
    }
  }
  chartData(panel, spec);
  new ResizeObserver(draw).observe(canvas);
  window.addEventListener("studio-appearance", draw);
  draw();
}

document.querySelectorAll("[data-chart-kind]").forEach(mountChart);
