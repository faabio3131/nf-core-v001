/*
 * NFCore — gráficos SVG sem dependências (modernização de UI).
 * Apresentação apenas: recebem dados já lidos da API e nunca inventam valores.
 * Cores vêm de classes CSS ligadas aos tokens do tema (a CSP do portal não
 * permite estilos inline). Cada gráfico aceita `width`: o cartão desenha o SVG
 * na largura real, então o texto fica em 11–12 px também no celular.
 * Cada gráfico também guarda os mesmos dados em tabela, para "Ver dados em tabela".
 */
(function () {
  "use strict";
  const NS = "http://www.w3.org/2000/svg";
  const integer = new Intl.NumberFormat("pt-BR", {maximumFractionDigits: 0});
  const decimal = new Intl.NumberFormat("pt-BR", {maximumFractionDigits: 2});
  const percent = new Intl.NumberFormat("pt-BR", {style: "percent", maximumFractionDigits: 1});
  const GAP = 2; // espaço de superfície entre preenchimentos vizinhos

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
    return el("svg", {viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": label, preserveAspectRatio: "xMinYMin meet"});
  }

  /** Largura útil: a do cartão, com limites para não estourar nem esmagar.
   * @param {number|undefined} width @param {number} fallback */
  const clampWidth = (width, fallback) => Math.max(260, Math.min(1200, Math.round(width || fallback)));

  /** @param {number} max */
  function niceMax(max) {
    if (!(max > 0)) return 1;
    const power = Math.pow(10, Math.floor(Math.log10(max)));
    const step = [1, 2, 2.5, 5, 10].find((candidate) => candidate * power >= max) || 10;
    return step * power;
  }

  /** @param {number[]} values */
  const finite = (values) => values.filter((value) => typeof value === "number" && Number.isFinite(value));

  /** @param {string} text @param {number} max */
  const cut = (text, max) => text.length > max ? text.slice(0, Math.max(1, max - 1)) + "…" : text;

  /**
   * Barra com só a ponta de dados arredondada (base reta, ancorada no eixo).
   * @param {number} x @param {number} y @param {number} w @param {number} h @param {"up"|"right"} direction
   */
  function barPath(x, y, w, h, direction) {
    const r = Math.max(0, Math.min(4, direction === "up" ? w / 2 : h / 2, direction === "up" ? h : w));
    if (direction === "up") {
      return `M${x},${y + h} V${y + r} Q${x},${y} ${x + r},${y} H${x + w - r} Q${x + w},${y} ${x + w},${y + r} V${y + h} Z`;
    }
    return `M${x},${y} H${x + w - r} Q${x + w},${y} ${x + w},${y + r} V${y + h - r} Q${x + w},${y + h} ${x + w - r},${y + h} H${x} Z`;
  }

  /** Guarda os dados tabulares no SVG para o cartão montar a tabela acessível.
   * @param {SVGElement} svg @param {string[]} headers @param {string[][]} rows */
  function withTable(svg, headers, rows) {
    /** @type {any} */ (svg).nfTable = {headers, rows};
    return svg;
  }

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
   * @param {{labels:string[], series:{name:string,tone:string,values:number[]}[], format?:(n:number)=>string, width?:number}} spec
   */
  function lineArea(spec) {
    const width = clampWidth(spec.width, 640), height = 240, left = 48, right = 12, top = 12, bottom = 28;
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
    const every = Math.max(1, Math.ceil(spec.labels.length / Math.max(2, Math.floor(width / 80))));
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
        svg.append(el("circle", {cx: px, cy: py, r: 4, class: `nf-dot nf-fill-${serie.tone}`},
          `${serie.name} · ${spec.labels[index]}: ${fmt(Number(serie.values[index]) || 0)}`));
      });
    }
    return withTable(svg, ["Período", ...spec.series.map((serie) => serie.name)],
      spec.labels.map((label, index) => [label, ...spec.series.map((serie) => fmt(Number(serie.values[index]) || 0))]));
  }

  /**
   * Rosca de composição (ex.: mix NF-e / NFC-e / NFS-e).
   * @param {{items:{label:string,value:number,tone:string}[], centerLabel?:string, width?:number}} spec
   */
  function donut(spec) {
    const items = spec.items.filter((item) => item.value > 0);
    const total = items.reduce((sum, item) => sum + item.value, 0);
    if (!total) return null;
    const size = 220, radius = 84, stroke = 26, center = size / 2;
    const svg = root(size, size, "Composição: " + items.map((item) => `${item.label} ${percent.format(item.value / total)}`).join(", "));
    svg.append(el("circle", {cx: center, cy: center, r: radius, fill: "none", class: "nf-stroke-track", "stroke-width": stroke}));
    let angle = -Math.PI / 2;
    const gapAngle = items.length > 1 ? GAP / radius : 0;
    for (const item of items) {
      const sweep = (item.value / total) * Math.PI * 2;
      const start = angle + gapAngle / 2, end = angle + sweep - gapAngle / 2;
      const large = end - start > Math.PI ? 1 : 0;
      const [x1, y1] = [center + radius * Math.cos(start), center + radius * Math.sin(start)];
      const [x2, y2] = [center + radius * Math.cos(end - 0.0001), center + radius * Math.sin(end - 0.0001)];
      svg.append(el("path", {
        class: `nf-slice nf-stroke-${item.tone}`, fill: "none", "stroke-width": stroke,
        d: `M${x1},${y1} A${radius},${radius} 0 ${large} 1 ${x2},${y2}`,
      }, `${item.label}: ${integer.format(item.value)} (${percent.format(item.value / total)})`));
      angle += sweep;
    }
    const value = el("text", {x: center, y: center + 4, "text-anchor": "middle", class: "nf-center-value"});
    value.textContent = integer.format(total);
    const label = el("text", {x: center, y: center + 24, "text-anchor": "middle", class: "nf-center-label"});
    label.textContent = spec.centerLabel || "total";
    svg.append(value, label);
    return withTable(svg, ["Categoria", "Quantidade", "Participação"],
      items.map((item) => [item.label, integer.format(item.value), percent.format(item.value / total)]));
  }

  /**
   * Barras horizontais (ex.: volume por estado, funil do crédito).
   * @param {{items:{label:string,value:number,tone?:string}[], format?:(n:number)=>string, width?:number}} spec
   */
  function hbar(spec) {
    const items = spec.items.filter((item) => Number.isFinite(item.value));
    if (!items.length || !items.some((item) => item.value > 0)) return null;
    const fmt = spec.format || ((n) => integer.format(n));
    const width = clampWidth(spec.width, 560);
    const rowHeight = 30, right = Math.min(110, Math.max(56, width * 0.2));
    const labelWidth = Math.min(170, Math.max(96, width * 0.34));
    const labelChars = Math.max(10, Math.floor((labelWidth - 12) / 6.6));
    const height = items.length * rowHeight + 6;
    const max = Math.max(...items.map((item) => item.value));
    const track = width - labelWidth - right;
    const svg = root(width, height, items.map((item) => `${item.label}: ${fmt(item.value)}`).join("; "));
    items.forEach((item, index) => {
      const y = index * rowHeight + 4;
      const label = el("text", {x: labelWidth - 10, y: y + 16, "text-anchor": "end", class: "nf-label"});
      label.textContent = cut(item.label, labelChars);
      svg.append(label, el("rect", {x: labelWidth, y: y + 4, width: track, height: 16, rx: 4, class: "nf-fill-track"}));
      const barWidth = item.value > 0 ? Math.max(3, (track * item.value) / max) : 0;
      if (barWidth) {
        svg.append(el("path", {d: barPath(labelWidth, y + 4, barWidth, 16, "right"), class: `nf-bar nf-fill-${item.tone || "primary"}`}, `${item.label}: ${fmt(item.value)}`));
      }
      const value = el("text", {x: labelWidth + barWidth + 6, y: y + 16, class: "nf-value-label"});
      value.textContent = fmt(item.value);
      svg.append(value);
    });
    return withTable(svg, ["Item", "Valor"], items.map((item) => [item.label, fmt(item.value)]));
  }

  /**
   * Colunas empilhadas por categoria (ex.: alíquotas por ano da transição).
   * Valores nulos ficam fora da pilha e a categoria é marcada como pendente.
   * @param {{labels:string[], series:{name:string,tone:string,values:(number|null)[]}[], format?:(n:number)=>string, pendingLabel?:string, width?:number}} spec
   */
  function stackedColumns(spec) {
    const totals = spec.labels.map((_, index) => spec.series.reduce((sum, serie) => sum + (Number(serie.values[index]) || 0), 0));
    if (!totals.some((total) => total > 0)) return null;
    const fmt = spec.format || ((n) => decimal.format(n));
    const width = clampWidth(spec.width, 640), height = 250, left = 48, right = 10, top = 14, bottom = 30;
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
      const barWidth = Math.max(8, Math.min(48, band * 0.6));
      const x = left + index * band + (band - barWidth) / 2;
      const segments = spec.series
        .map((serie) => ({serie, value: serie.values[index]}))
        .filter((item) => typeof item.value === "number" && item.value > 0);
      let base = 0;
      segments.forEach(({serie, value}, position) => {
        const amount = /** @type {number} */ (value);
        const yTop = y(base + amount), yBottom = y(base);
        // 2 px de superfície entre segmentos; só a ponta de cima da pilha é arredondada.
        const h = Math.max(1, yBottom - yTop - (position > 0 ? GAP : 0));
        const isTop = position === segments.length - 1;
        svg.append(el("path", {
          d: isTop ? barPath(x, yTop, barWidth, h, "up") : `M${x},${yTop} H${x + barWidth} V${yTop + h} H${x} Z`,
          class: `nf-bar nf-fill-${serie.tone}`,
        }, `${label} · ${serie.name}: ${fmt(amount)}`));
        base += amount;
      });
      const tick = el("text", {x: x + barWidth / 2, y: height - 10, "text-anchor": "middle", class: "nf-tick"});
      tick.textContent = label;
      svg.append(tick);
      if (!base && spec.pendingLabel) {
        const pending = el("text", {x: x + barWidth / 2, y: y(0) - 6, "text-anchor": "middle", class: "nf-label"});
        pending.textContent = spec.pendingLabel;
        svg.append(pending);
      }
    });
    return withTable(svg, ["Categoria", ...spec.series.map((serie) => serie.name)],
      spec.labels.map((label, index) => [label, ...spec.series.map((serie) => {
        const value = serie.values[index];
        return typeof value === "number" ? fmt(value) : (spec.pendingLabel || "—");
      })]));
  }

  /**
   * Pareto: barras por causa (decrescente) com a contagem escrita em cada barra,
   * e linha de % acumulado. Um só eixo (o de %); a contagem não depende de escala.
   * @param {{items:{label:string,value:number}[], width?:number}} spec
   */
  function pareto(spec) {
    const items = spec.items.filter((item) => item.value > 0).sort((a, b) => b.value - a.value).slice(0, 10);
    const total = items.reduce((sum, item) => sum + item.value, 0);
    if (!total) return null;
    const width = clampWidth(spec.width, 640), height = 260, left = 12, right = 48, top = 22, bottom = 34;
    const max = items[0].value;
    const band = (width - left - right) / items.length;
    const plot = height - top - bottom;
    const y = (/** @type {number} */ v) => top + plot * (1 - (v / max) * 0.86);
    const yp = (/** @type {number} */ p) => top + plot * (1 - p);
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
    /** @type {string[][]} */
    const rows = [];
    const chars = Math.max(4, Math.floor(band / 7));
    items.forEach((item, index) => {
      const barWidth = Math.max(8, Math.min(44, band * 0.64));
      const x = left + index * band + (band - barWidth) / 2;
      const yTop = y(item.value);
      svg.append(el("path", {d: barPath(x, yTop, barWidth, yp(0) - yTop, "up"), class: "nf-bar nf-fill-danger"},
        `${item.label}: ${integer.format(item.value)}`));
      const count = el("text", {x: x + barWidth / 2, y: yTop - 5, "text-anchor": "middle", class: "nf-value-label"});
      count.textContent = integer.format(item.value);
      svg.append(count);
      cumulative += item.value;
      points.push([x + barWidth / 2, yp(cumulative / total)]);
      rows.push([item.label, integer.format(item.value), percent.format(cumulative / total)]);
      const tick = el("text", {x: x + barWidth / 2, y: height - 12, "text-anchor": "middle", class: "nf-tick"});
      tick.textContent = cut(item.label, chars);
      svg.append(tick);
    });
    svg.append(el("path", {class: "nf-line nf-stroke-warning", d: "M" + points.map((p) => p.join(",")).join(" L")}));
    points.forEach(([px, py], index) => svg.append(el("circle", {cx: px, cy: py, r: 4, class: "nf-dot nf-fill-warning"},
      `Acumulado até ${items[index].label}: ${rows[index][2]}`)));
    return withTable(svg, ["Causa", "Ocorrências", "% acumulado"], rows);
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
   * @param {{values?:Record<string,{tone:string,title:string}>, label?:string, width?:number}} spec
   */
  function tileMap(spec) {
    const available = clampWidth(spec.width, 406);
    const gap = 6;
    const size = Math.max(30, Math.min(52, Math.floor((available - 6 * gap) / 7)));
    const width = 7 * size + 6 * gap, height = 8 * size + 7 * gap;
    const svg = root(width, height, spec.label || "Mapa das 27 UFs");
    svg.classList.add("nf-tilemap");
    /** @type {string[][]} */
    const rows = [];
    for (const [uf, [col, row]] of Object.entries(UF_TILES)) {
      const info = spec.values?.[uf];
      const tone = info?.tone || "muted";
      const x = col * (size + gap), y = row * (size + gap);
      svg.append(el("rect", {x, y, width: size, height: size, rx: 8, class: `nf-tile nf-fill-${tone}`}, `${uf}: ${info?.title || "sem dados da API"}`));
      const text = el("text", {x: x + size / 2, y: y + size / 2 + 4, "text-anchor": "middle", class: `nf-tile-label${tone === "muted" ? "" : " nf-on-color"}`});
      text.textContent = uf;
      svg.append(text);
      rows.push([uf, info?.title || "Sem dados da API"]);
    }
    return withTable(svg, ["UF", "Situação"], rows.sort((a, b) => a[0].localeCompare(b[0])));
  }

  const target = /** @type {any} */ (window);
  target.NFUI = target.NFUI || {};
  target.NFUI.charts = {sparkline, lineArea, donut, hbar, stackedColumns, pareto, tileMap, UF_TILES};
})();
