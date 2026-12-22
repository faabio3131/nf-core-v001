/*
 * NFCore — gráficos SVG sem dependências (Fase 1 da modernização de UI).
 * Apresentação apenas: recebem dados já lidos da API e nunca inventam valores.
 * Cores vêm de classes CSS (a CSP do portal não permite estilos inline).
 */
(function () {
  "use strict";
  const NS = "http://www.w3.org/2000/svg";
  const integer = new Intl.NumberFormat("pt-BR", {maximumFractionDigits: 0});
  const decimal = new Intl.NumberFormat("pt-BR", {maximumFractionDigits: 2});
  const percent = new Intl.NumberFormat("pt-BR", {style: "percent", maximumFractionDigits: 1});

  /**
   * @param {string} tag
   * @param {Record<string, string|number>} [attrs]
   * @param {string} [title]
   * @returns {SVGElement}
   */
  function el(tag, attrs = {}, title) {
    const node = /** @type {SVGElement} */ (document.createElementNS(NS, tag));
    for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, String(value));
    if (title) {
      const tip = document.createElementNS(NS, "title");
      tip.textContent = title;
      node.append(tip);
    }
    return node;
  }

  /** @param {number} width @param {number} height @param {string} label */
  function root(width, height, label) {
    const svg = el("svg", {viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": label, preserveAspectRatio: "xMidYMid meet"});
    return svg;
  }

  /** @param {number} max */
  function niceMax(max) {
    if (!(max > 0)) return 1;
    const power = Math.pow(10, Math.floor(Math.log10(max)));
    const step = [1, 2, 2.5, 5, 10].find((candidate) => candidate * power >= max) || 10;
    return step * power;
  }

  /** @param {number[]} values */
  const finite = (values) => values.filter((value) => typeof value === "number" && Number.isFinite(value));

  /**
   * Mini linha de tendência para cartões de KPI.
   * @param {number[]} values @param {string} [tone]
   */
  function sparkline(values, tone = "primary") {
    const data = finite(values);
    if (data.length < 2) return null;
    const width = 96, height = 28, pad = 2;
    const min = Math.min(...data), max = Math.max(...data);
    const span = max - min || 1;
    const points = data.map((value, index) => [
      pad + (index * (width - 2 * pad)) / (data.length - 1),
      height - pad - ((value - min) * (height - 2 * pad)) / span,
    ]);
    const svg = root(width, height, "Tendência");
    svg.classList.add("nf-sparkline");
    svg.append(el("path", {class: `nf-line nf-stroke-${tone}`, d: "M" + points.map((p) => p.join(",")).join(" L")}));
    return svg;
  }

  /**
   * Área/linha com várias séries (ex.: autorizadas x rejeitadas).
   * @param {{labels:string[], series:{name:string,tone:string,values:number[]}[], format?:(n:number)=>string}} spec
   */
  function lineArea(spec) {
    const width = 640, height = 240, left = 44, right = 12, top = 12, bottom = 28;
    const all = spec.series.flatMap((serie) => finite(serie.values));
    if (!spec.labels.length || !all.length) return null;
    const max = niceMax(Math.max(...all));
    const fmt = spec.format || ((n) => integer.format(n));
    const x = (/** @type {number} */ i) => left + (spec.labels.length === 1 ? 0 : (i * (width - left - right)) / (spec.labels.length - 1));
    const y = (/** @type {number} */ v) => top + (height - top - bottom) * (1 - v / max);
    const svg = root(width, height, spec.series.map((serie) => serie.name).join(" e ") + " por período");
    const axis = el("g", {class: "nf-axis"});
    for (let step = 0; step <= 4; step += 1) {
      const value = (max * step) / 4;
      axis.append(el("line", {x1: left, x2: width - right, y1: y(value), y2: y(value)}));
      const tick = el("text", {x: left - 8, y: y(value) + 4, "text-anchor": "end"});
      tick.textContent = fmt(value);
      axis.append(tick);
    }
    const every = Math.max(1, Math.ceil(spec.labels.length / 8));
    spec.labels.forEach((label, index) => {
      if (index % every) return;
      const tick = el("text", {x: x(index), y: height - 8, "text-anchor": "middle"});
      tick.textContent = label;
      axis.append(tick);
    });
    svg.append(axis);
    for (const serie of spec.series) {
      const points = serie.values.map((value, index) => [x(index), y(Number(value) || 0)]);
      const line = "M" + points.map((p) => p.join(",")).join(" L");
      svg.append(el("path", {class: `nf-area nf-fill-${serie.tone}`, d: `${line} L${x(points.length - 1)},${y(0)} L${x(0)},${y(0)} Z`}));
      svg.append(el("path", {class: `nf-line nf-stroke-${serie.tone}`, d: line}));
      points.forEach(([px, py], index) => {
        svg.append(el("circle", {cx: px, cy: py, r: 3, class: `nf-fill-${serie.tone}`},
          `${serie.name} · ${spec.labels[index]}: ${fmt(Number(serie.values[index]) || 0)}`));
      });
    }
    return svg;
  }

  /**
   * Rosca de composição (ex.: mix NF-e / NFC-e / NFS-e).
   * @param {{items:{label:string,value:number,tone:string}[], centerLabel?:string}} spec
   */
  function donut(spec) {
    const items = spec.items.filter((item) => item.value > 0);
    const total = items.reduce((sum, item) => sum + item.value, 0);
    if (!total) return null;
    const size = 220, radius = 84, stroke = 26, center = size / 2;
    const svg = root(size, size, "Composição: " + items.map((item) => `${item.label} ${percent.format(item.value / total)}`).join(", "));
    svg.append(el("circle", {cx: center, cy: center, r: radius, fill: "none", class: "nf-stroke-muted", "stroke-width": stroke}));
    let angle = -Math.PI / 2;
    for (const item of items) {
      const sweep = (item.value / total) * Math.PI * 2;
      const end = angle + sweep;
      const large = sweep > Math.PI ? 1 : 0;
      const [x1, y1] = [center + radius * Math.cos(angle), center + radius * Math.sin(angle)];
      const [x2, y2] = [center + radius * Math.cos(end - 0.0001), center + radius * Math.sin(end - 0.0001)];
      svg.append(el("path", {
        class: `nf-slice nf-stroke-${item.tone}`, fill: "none", "stroke-width": stroke,
        d: `M${x1},${y1} A${radius},${radius} 0 ${large} 1 ${x2},${y2}`,
      }, `${item.label}: ${integer.format(item.value)} (${percent.format(item.value / total)})`));
      angle = end;
    }
    const value = el("text", {x: center, y: center + 4, "text-anchor": "middle", class: "nf-center-value"});
    value.textContent = integer.format(total);
    const label = el("text", {x: center, y: center + 24, "text-anchor": "middle", class: "nf-center-label"});
    label.textContent = spec.centerLabel || "total";
    svg.append(value, label);
    return svg;
  }

  /**
   * Barras horizontais (ex.: volume por status, municípios por região).
   * @param {{items:{label:string,value:number,tone?:string}[], format?:(n:number)=>string}} spec
   */
  function hbar(spec) {
    const items = spec.items.filter((item) => Number.isFinite(item.value));
    if (!items.length || !items.some((item) => item.value > 0)) return null;
    const fmt = spec.format || ((n) => integer.format(n));
    const rowHeight = 30, labelWidth = 150, width = 560, right = 48;
    const height = items.length * rowHeight + 6;
    const max = Math.max(...items.map((item) => item.value));
    const svg = root(width, height, items.map((item) => `${item.label}: ${fmt(item.value)}`).join("; "));
    items.forEach((item, index) => {
      const y = index * rowHeight + 4;
      const label = el("text", {x: labelWidth - 10, y: y + 15, "text-anchor": "end", class: "nf-label"});
      label.textContent = item.label.length > 24 ? item.label.slice(0, 23) + "…" : item.label;
      const track = el("rect", {x: labelWidth, y: y + 4, width: width - labelWidth - right, height: 16, rx: 5, class: "nf-fill-track"});
      const barWidth = Math.max(2, ((width - labelWidth - right) * item.value) / max);
      const bar = el("rect", {x: labelWidth, y: y + 4, width: barWidth, height: 16, rx: 5, class: `nf-bar nf-fill-${item.tone || "primary"}`}, `${item.label}: ${fmt(item.value)}`);
      const value = el("text", {x: labelWidth + barWidth + 6, y: y + 16, class: "nf-value-label"});
      value.textContent = fmt(item.value);
      svg.append(label, track, bar, value);
    });
    return svg;
  }

  /**
   * Colunas empilhadas por categoria (ex.: alíquotas por ano da transição).
   * Valores nulos ficam fora da pilha e a categoria é marcada como pendente.
   * @param {{labels:string[], series:{name:string,tone:string,values:(number|null)[]}[], format?:(n:number)=>string, pendingLabel?:string}} spec
   */
  function stackedColumns(spec) {
    const totals = spec.labels.map((_, index) => spec.series.reduce((sum, serie) => sum + (Number(serie.values[index]) || 0), 0));
    if (!totals.some((total) => total > 0)) return null;
    const fmt = spec.format || ((n) => decimal.format(n));
    const width = 640, height = 250, left = 44, right = 10, top = 14, bottom = 30;
    const max = niceMax(Math.max(...totals));
    const band = (width - left - right) / spec.labels.length;
    const y = (/** @type {number} */ v) => top + (height - top - bottom) * (1 - v / max);
    const svg = root(width, height, "Colunas empilhadas por " + spec.labels.join(", "));
    const axis = el("g", {class: "nf-axis"});
    for (let step = 0; step <= 4; step += 1) {
      const value = (max * step) / 4;
      axis.append(el("line", {x1: left, x2: width - right, y1: y(value), y2: y(value)}));
      const tick = el("text", {x: left - 8, y: y(value) + 4, "text-anchor": "end"});
      tick.textContent = fmt(value);
      axis.append(tick);
    }
    svg.append(axis);
    spec.labels.forEach((label, index) => {
      const x = left + index * band + band * 0.2;
      const barWidth = band * 0.6;
      let base = 0;
      for (const serie of spec.series) {
        const value = serie.values[index];
        if (typeof value !== "number" || !(value > 0)) continue;
        svg.append(el("rect", {x, y: y(base + value), width: barWidth, height: y(base) - y(base + value), rx: 3, class: `nf-bar nf-fill-${serie.tone}`},
          `${label} · ${serie.name}: ${fmt(value)}`));
        base += value;
      }
      const tick = el("text", {x: x + barWidth / 2, y: height - 10, "text-anchor": "middle", class: "nf-tick"});
      tick.textContent = label;
      svg.append(tick);
      if (!base && spec.pendingLabel) {
        const pending = el("text", {x: x + barWidth / 2, y: y(0) - 6, "text-anchor": "middle", class: "nf-label"});
        pending.textContent = spec.pendingLabel;
        svg.append(pending);
      }
    });
    return svg;
  }

  /**
   * Pareto: barras por causa (decrescente) e linha de % acumulado.
   * @param {{items:{label:string,value:number}[]}} spec
   */
  function pareto(spec) {
    const items = spec.items.filter((item) => item.value > 0).sort((a, b) => b.value - a.value).slice(0, 10);
    const total = items.reduce((sum, item) => sum + item.value, 0);
    if (!total) return null;
    const width = 640, height = 250, left = 40, right = 44, top = 12, bottom = 34;
    const max = niceMax(items[0].value);
    const band = (width - left - right) / items.length;
    const y = (/** @type {number} */ v) => top + (height - top - bottom) * (1 - v / max);
    const yp = (/** @type {number} */ p) => top + (height - top - bottom) * (1 - p);
    const svg = root(width, height, "Pareto de causas: " + items.map((item) => `${item.label} ${integer.format(item.value)}`).join(", "));
    const axis = el("g", {class: "nf-axis"});
    for (let step = 0; step <= 4; step += 1) {
      axis.append(el("line", {x1: left, x2: width - right, y1: yp(step / 4), y2: yp(step / 4)}));
      const tick = el("text", {x: width - right + 6, y: yp(step / 4) + 4});
      tick.textContent = percent.format(step / 4);
      axis.append(tick);
    }
    svg.append(axis);
    let cumulative = 0;
    /** @type {number[][]} */
    const points = [];
    items.forEach((item, index) => {
      const x = left + index * band + band * 0.18;
      const barWidth = band * 0.64;
      svg.append(el("rect", {x, y: y(item.value), width: barWidth, height: y(0) - y(item.value), rx: 3, class: "nf-bar nf-fill-danger"},
        `${item.label}: ${integer.format(item.value)}`));
      cumulative += item.value;
      points.push([x + barWidth / 2, yp(cumulative / total)]);
      const tick = el("text", {x: x + barWidth / 2, y: height - 12, "text-anchor": "middle", class: "nf-tick"});
      tick.textContent = item.label.length > 9 ? item.label.slice(0, 8) + "…" : item.label;
      svg.append(tick);
    });
    svg.append(el("path", {class: "nf-line nf-stroke-warning", d: "M" + points.map((p) => p.join(",")).join(" L")}));
    points.forEach(([px, py], index) => svg.append(el("circle", {cx: px, cy: py, r: 3, class: "nf-fill-warning"},
      `Acumulado até ${items[index].label}`)));
    return svg;
  }

  /** Mosaico das 27 UFs (coluna, linha), aproximando a geografia do Brasil. */
  const UF_TILES = /** @type {Record<string, [number, number]>} */ ({
    RR: [2, 0], AP: [4, 0],
    AM: [1, 1], PA: [3, 1], MA: [4, 1], CE: [5, 1], RN: [6, 1],
    AC: [0, 2], RO: [1, 2], MT: [2, 2], TO: [3, 2], PI: [4, 2], PE: [5, 2], PB: [6, 2],
    MS: [2, 3], GO: [3, 3], DF: [4, 3], BA: [5, 3], AL: [6, 3],
    SP: [3, 4], MG: [4, 4], ES: [5, 4], SE: [6, 4],
    PR: [3, 5], RJ: [4, 5], SC: [3, 6], RS: [3, 7],
  });

  /**
   * Mapa em mosaico das UFs. Sem dados, todas as UFs ficam neutras.
   * @param {{values?:Record<string,{tone:string,title:string}>, label?:string}} spec
   */
  function tileMap(spec) {
    const size = 52, gap = 6;
    const width = 7 * (size + gap), height = 8 * (size + gap);
    const svg = root(width, height, spec.label || "Mapa das 27 UFs");
    svg.classList.add("nf-tilemap");
    for (const [uf, [col, row]] of Object.entries(UF_TILES)) {
      const info = spec.values?.[uf];
      const x = col * (size + gap), y = row * (size + gap);
      svg.append(el("rect", {x, y, width: size, height: size, rx: 9, class: `nf-tile nf-fill-${info?.tone || "muted"}`}, `${uf}: ${info?.title || "sem dados da API"}`));
      const text = el("text", {x: x + size / 2, y: y + size / 2 + 4, "text-anchor": "middle", class: "nf-tile-label"});
      text.textContent = uf;
      svg.append(text);
    }
    return svg;
  }

  const target = /** @type {any} */ (window);
  target.NFUI = target.NFUI || {};
  target.NFUI.charts = {sparkline, lineArea, donut, hbar, stackedColumns, pareto, tileMap, UF_TILES};
})();
