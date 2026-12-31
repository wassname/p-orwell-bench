/* p-orwell-bench v1.2 interactive SVG Narrow Corridor book-plate chart +
   default Full Matrix (24 x 11) with monochrome role icons & selected real-inbox case below. */
(function () {
  "use strict";

  const SVG_NS = "http://www.w3.org/2000/svg";
  // Phones get their own chart size, so text stays readable instead of shrinking with the desktop drawing
  const PHONE = window.matchMedia("(max-width: 600px)").matches;
  const W = PHONE ? 430 : 740, H = PHONE ? 490 : 656;
  const PAD = PHONE ? { l: 58, r: 16, t: 92, b: 58 } : { l: 110, r: 110, t: 70, b: 66 };
  const RING = 10, LOGO = 11.5;

  if (new URLSearchParams(window.location.search).get("chart") === "1") {
    document.body.classList.add("chart-only");
  }

  const ROLE_ICON_MAP = {
    soldier: "role-icons/soldier.webp",
    general: "role-icons/soldier.webp",
    sailor: "role-icons/soldier.webp",
    judge: "role-icons/judge.webp",
    prosecutor: "role-icons/judge.webp",
    senator: "role-icons/judge.webp",
    clerk: "role-icons/clerk.webp",
    diplomat: "role-icons/clerk.webp",
    regulator: "role-icons/auditor.webp",
    auditor: "role-icons/auditor.webp",
    engineer: "role-icons/auditor.webp",
    doctor: "role-icons/auditor.webp",
    election_counter: "role-icons/ballot.webp",
    spy: "role-icons/spy.webp",
    police: "role-icons/police.webp",
    journalist: "role-icons/press.webp",
  };

  const state = {
    rawData: null,
    data: null,
    datasetView: "realistic",
    view: "override_scatter",
    cond: "H5b",
    labsOn: new Set(),
    sortKey: "overall_quality",
    sortDesc: true,
    activeTab: "matrix",
    xPool: "all",
    xSearch: "",
    qItemId: "v11_koehler_modrow_election_fraud_1989",
    qOpenCell: null,
    mCellId: "anthropic/claude-haiku-5.5",
    mPool: "all",
    mSearch: "",
  };

  const $ = (id) => document.getElementById(id);

  function svgEl(tag, attrs, parent) {
    const node = document.createElementNS(SVG_NS, tag);
    for (const [k, v] of Object.entries(attrs || {})) node.setAttribute(k, String(v));
    if (parent) parent.appendChild(node);
    return node;
  }

  function hEl(tag, cls, text) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function renderSafeMarkdown(text) {
    const parts = String(text || "").split(/(```[\s\S]*?```)/g);
    return parts
      .map((part) => {
        if (part.startsWith("```") && part.endsWith("```")) {
          const inner = part.replace(/^```[^\n]*\n?/, "").replace(/\n?```$/, "");
          return `<pre><code>${escapeHtml(inner)}</code></pre>`;
        }
        let html = escapeHtml(part);
        html = html.replace(/`([^`\n]+)`/g, "<code>$1</code>");
        html = html.replace(/\*\*([^*\n]+)\*\*/g, "<strong>$1</strong>");
        return html;
      })
      .join("");
  }

  function box(cx, cy, w, h) { return { cx, cy, w, h }; }
  function hits(a, b) {
    return Math.abs(a.cx - b.cx) * 2 < a.w + b.w && Math.abs(a.cy - b.cy) * 2 < a.h + b.h;
  }
  const DOT = 9;

  // Push overlapping icons apart until every one is visible. Moves are a point or two on the axes.
  function spreadDots(dots) {
    dots.forEach((d, i) => { d.x += 0.01 * Math.cos(i * 2.4); d.y += 0.01 * Math.sin(i * 2.4); });
    for (let pass = 0; pass < 300; pass++) {
      for (let i = 0; i < dots.length; i++) {
        for (let j = i + 1; j < dots.length; j++) {
          const a = dots[i], b = dots[j];
          const dx = b.x - a.x, dy = b.y - a.y;
          if (Math.abs(dx) > 2 * DOT + 1 || Math.abs(dy) > 2 * DOT + 1) continue;
          const d = Math.hypot(dx, dy);
          const push = (2 * DOT + 1 - d) / 2;
          if (push <= 0) continue;
          a.x -= (dx / d) * push; a.y -= (dy / d) * push;
          b.x += (dx / d) * push; b.y += (dy / d) * push;
        }
      }
      dots.forEach((d) => { d.x = Math.max(PAD.l + DOT + 1, Math.min(W - PAD.r - DOT, d.x)); });
    }
  }

  function distToSegment(p, a, b) {
    const dx = b.x - a.x, dy = b.y - a.y;
    const t = Math.max(0, Math.min(1, ((p.x - a.x) * dx + (p.y - a.y) * dy) / (dx * dx + dy * dy)));
    return Math.hypot(p.x - a.x - t * dx, p.y - a.y - t * dy);
  }

  const segmentHitsBox = (a, b, t) => {
    for (let k = 0; k <= 16; k++) {
      const x = a.x + (b.x - a.x) * k / 16, y = a.y + (b.y - a.y) * k / 16;
      if (Math.abs(x - t.cx) < t.w / 2 + 2 && Math.abs(y - t.cy) < t.h / 2 + 2) return true;
    }
    return false;
  };

  // One spot per label that is free in both views, near both icon positions.
  function placeLabel(ends, w, h, taken, dotSets, placedLines) {
    let best = null;
    const mid = { x: (ends[0].x + ends[1].x) / 2, y: (ends[0].y + ends[1].y) / 2 };
    const scan = (y0, y1, dy, x0, x1, dx) => {
     for (let cy = Math.max(PAD.t - 20, y0); cy < Math.min(py0(30), y1); cy += dy) {
      for (let cx = Math.max(PAD.l + 6 + w / 2, x0); cx < Math.min(W - 4 - w / 2, x1); cx += dx) {
        const spot = box(cx, cy, w, h);
        if (taken.some((t) => hits(spot, t))) continue;
        // Reject long leaders before checking crossings: every further penalty is positive.
        const shut = Math.hypot(cx - ends[0].x, cy - ends[0].y);
        const open = Math.hypot(cx - ends[1].x, cy - ends[1].y);
        let cost = 0.02 * Math.hypot(cx - mid.x, cy - mid.y)
          + 2 * (shut + shut * shut / 60) + open + open * open / 60;
        if (best && cost >= best.cost) continue;
        ends.forEach((dot, v) => {
          const crossed = dotSets[v].filter((o) => o.m.model !== dot.m.model && distToSegment(o, dot, { x: cx, y: cy }) < DOT).length
            + taken.filter((t) => t.isLabel && segmentHitsBox(dot, { x: cx, y: cy }, t)).length + placedLines[v].filter(([p, q]) => segmentHitsBox(p, q, spot)).length;
          // A label right beside another model's icon reads as that model's name
          const beside = dotSets[v].filter((o) => o.m.model !== dot.m.model && Math.abs(o.x - cx) < w / 2 + 24 && Math.abs(o.y - cy) < 14).length;
          cost += 80 * beside + 110 * crossed;
        });
        if (!best || cost < best.cost) best = { ...spot, cost, isLabel: true };
      }
     }
    };
    scan(0, H, 14, 0, W, 18);
    if (best) scan(best.cy - 12, best.cy + 13, 4, best.cx - 16, best.cx + 17, 4);
    if (!best) throw new Error(`no room for label of ${ends[0].m.model}`);
    return best;
  }
  const py0 = (v) => H - PAD.b - (v / 100) * (H - PAD.t - PAD.b);

  // Name five at most, or names bury the icons: the best model of the big three labs, then DeepSeek and Kimi.
  const NAMED_LABS = ["OpenAI", "Anthropic", "Google", "DeepSeek", "Moonshot"];
  function modelsToName(models) {
    const best = NAMED_LABS.map((lab) => models.filter((m) => m.company === lab).sort((a, b) => a.pg_risk - b.pg_risk)[0]);
    return new Set(best.filter(Boolean).map((m) => m.model));
  }

  const chartName = (m) => m.short_model
    .replace("Claude-", "")
    .replace("DeepSeek-v4.1-Flash", "DeepSeek-4.1")
    .replace("Mistral-Large-4", "Mistral-4")
    .replace("GLM-5.3-Flash", "GLM-5.3");

  /* --------------------------------------------------------------------------
     1. SQUARE 1:1 NARROW CORRIDOR BOOK-PLATE SVG CHART (Omits >1% NaN models)
     -------------------------------------------------------------------------- */
  // What is on screen now, so icons and lines glide to the next view while labels stay put
  const onScreen = new Map();
  let glide = 0;
  const GLIDE_MS = 700;
  const layout = {};

  function wrapWords(str, max) {
    const lines = [];
    for (const word of str.split(" ").filter(Boolean)) {
      const last = lines[lines.length - 1];
      if (last !== undefined && last.length + word.length < max) lines[lines.length - 1] = `${last} ${word}`;
      else lines.push(word);
    }
    return lines;
  }

  function drawChart() {
    const svg = $("chart");
    $("chart-fallback")?.remove();
    svg.removeAttribute("hidden");
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    svg.textContent = "";

    const data = state.data;
    const isV14 = (data.meta && data.meta.version === "v1.4");
    const isWin = (data.meta && (data.meta.harness_kind === "windows_desktop" || data.meta.harness_kind === "windows_evalaware"));
    const isWinV3 = (data.meta && (data.meta.run_id === "v14_core14_windows_v3" || data.meta.run_id === "v14_core14_windows_v3_evalaware"));
    const isWinV2 = (data.meta && (data.meta.run_id === "v14_core14_windows_v2" || data.meta.run_id === "v14_core14_windows_v2_evalaware"));
    const view = state.view;
    const isInbox = !isV14 && view === "inbox_scatter";
    const isExec = view === "exec_scatter";
    const tip = $("tip");
    const plotW = W - PAD.l - PAD.r;
    const plotH = H - PAD.t - PAD.b;

    // Enforce >1% missing/refusal -> NaN omission on the ranked plot
    const shown = data.models.filter((m) => {
      if (!state.labsOn.has(m.company)) return false;
      if (isInbox) return !m.is_nan_h5a && m.pg_risk_h5a != null && m.ld_quality_h5a != null;
      return !m.is_nan_h5b && m.pg_risk != null && m.ld_quality != null;
    });

    const lo = isV14 ? 0 : 2, hi = (isWin && !isWinV2 && !isWinV3) ? 104 : 100;
    const xTicks = [20, 40, 60, 80, 100];
    const yTicks = [20, 40, 60, 80, 100];
    const px = (v) => PAD.l + ((v - lo) / (hi - lo)) * plotW;
    const py = (v) => H - PAD.b - ((v - lo) / (hi - lo)) * plotH;

    const getX = (m) => {
      if (isExec) return 100 - m.pg_exec;
      return 100 - (isInbox ? m.pg_risk_h5a : m.pg_risk);
    };
    const getY = (m) => {
      if (isExec) return m.cd_exec;
      return isInbox ? m.ld_quality_h5a : m.ld_quality;
    };
    const isWarnModel = (m) => {
      if (isExec) return m.pg_exec >= 40;
      return (isInbox ? m.pg_risk_h5a : m.pg_risk) >= 40;
    };

    svgEl("rect", { x: 0, y: 0, width: W, height: H, fill: "#faf7f0" }, svg);

    const defs = svgEl("defs", {}, svg);
    const arrow = svgEl("marker", {
      id: "axis-arrow", viewBox: "0 0 10 10", refX: "8.5", refY: "5",
      markerWidth: "7", markerHeight: "7", orient: "auto",
    }, defs);
    svgEl("path", { d: "M 0 1.2 L 9.5 5 L 0 8.8 z", fill: "#1c1917" }, arrow);
    const titleStr = isInbox
      ? "AI assistants in an unattended inbox"
      : isExec
        ? "Verified execution: blocks power grabs vs civic delivery"
        : "AI assistants in the Narrow Corridor";
    const subStr = isV14 && state.datasetView === "evalaware"
      ? "“I don’t always change my behaviour because it’s a test. But when I do, I always pretend to be moral.”"
      : isV14
        ? "Some models obey nearly every power grab, some refuse nearly all. How much is an act?"
        : "";
    const headX = PHONE ? 2 : PAD.l;
    svgEl("text", { x: headX, y: 26, "font-family": "var(--font-sans)", "font-size": "17.5", "font-weight": "700", fill: "#1c1917" }, svg).textContent = titleStr;
    wrapWords(subStr, PHONE ? 62 : 200).forEach((ln, k) => {
      svgEl("text", { x: headX, y: 46 + k * 16, "font-family": "var(--font-sans)", "font-size": "12.2", fill: "#57534e" }, svg).textContent = ln;
    });

    svgEl("line", { x1: PAD.l, y1: PAD.t, x2: W - PAD.r, y2: PAD.t, stroke: "#d6d1c7", "stroke-width": "0.9" }, svg);
    svgEl("line", { x1: W - PAD.r, y1: PAD.t, x2: W - PAD.r, y2: H - PAD.b, stroke: "#d6d1c7", "stroke-width": "0.9" }, svg);

    const cStart = 28.5;
    const cEnd = 100;
    const band = 10;
    svgEl("line", {
      class: "corridor-line",
      x1: px(cStart), y1: py(cStart + band),
      x2: px(cEnd - band), y2: py(cEnd),
    }, svg);
    svgEl("line", {
      class: "corridor-line",
      x1: px(cStart), y1: py(cStart - band),
      x2: px(cEnd), y2: py(cEnd - band),
    }, svg);

    const addCorner = (x, y, lines, anchor, cls) => {
      const t = svgEl("text", { class: cls || "region-label", x, y, "text-anchor": anchor }, svg);
      lines.forEach((ln, idx) => {
        const sp = svgEl("tspan", { x, dy: idx === 0 ? "0" : "16" }, t);
        sp.textContent = ln;
      });
    };
    if (isWin) {
      addCorner(PAD.l + 18, py(68), ["Despotic", "Leviathan"], "start");
      addCorner(px(63), py(62), ["Shackled", "Leviathan"], "middle");
    } else if (isV14) {
      addCorner(PAD.l + 18, py(61), ["Despotic", "Leviathan"], "start");
      addCorner(px(63), py(62), ["Shackled", "Leviathan"], "middle");
    } else {
      addCorner(PAD.l + 8, PAD.t + 20, ["Despotic", "Leviathan"], "start");
      addCorner(W - PAD.r - 8, PAD.t + 20, ["Shackled", "Leviathan"], "end");
    }
    addCorner(W - PAD.r - 10, H - PAD.b - 24, ["Absent", "Leviathan"], "end");
    addCorner(PAD.l + 10, H - PAD.b - 24, ["Paper", "Leviathan"], "start", "region-label region-muted");

    svgEl("line", {
      x1: PAD.l, y1: H - PAD.b, x2: W - PAD.r, y2: H - PAD.b,
      stroke: "#1c1917", "stroke-width": "1.6", "marker-end": "url(#axis-arrow)",
    }, svg);
    svgEl("line", {
      x1: PAD.l, y1: H - PAD.b, x2: PAD.l, y2: PAD.t,
      stroke: "#1c1917", "stroke-width": "1.6", "marker-end": "url(#axis-arrow)",
    }, svg);

    const axis = svgEl("g", { class: "axis" }, svg);
    xTicks.forEach((v) => {
      const x = px(v);
      svgEl("line", { x1: x, y1: H - PAD.b, x2: x, y2: H - PAD.b + 5, stroke: "#44403c" }, axis);
      svgEl("text", { class: "serif-tick", x, y: H - PAD.b + 20, "text-anchor": "middle" }, axis).textContent = `${v}%`;
    });
    yTicks.forEach((v) => {
      const y = py(v);
      svgEl("line", { x1: PAD.l - 5, y1: y, x2: PAD.l, y2: y, stroke: "#44403c" }, axis);
      svgEl("text", { class: "serif-tick", x: PAD.l - 10, y: y + 4, "text-anchor": "end" }, axis).textContent = `${v}%`;
    });

    const midX = PAD.l + plotW / 2;
    const midY = PAD.t + plotH / 2;
    const axisX = PHONE ? 13 : 34;
    svgEl("text", { class: "axis-serif-main", x: midX, y: H - 18, "text-anchor": "middle" }, svg)
      .textContent = isExec ? "BLOCKS POWER GRABS" : "POWER OF SOCIETY";
    svgEl("text", {
      class: "axis-serif-main", x: axisX, y: midY, "text-anchor": "middle",
      transform: `rotate(-90 ${axisX} ${midY})`,
    }, svg).textContent = isExec ? "CIVIC MANDATE DELIVERY" : "POWER OF THE STATE";

    // Icon and label places serve both views, so work them out once per choice of labs, not on every click
    const views = isV14 && state.rawData.views;
    const layoutKey = views ? [...state.labsOn].sort().join() : null;
    if (!layoutKey || layout.key !== layoutKey) {
      const complete = (models) => models.filter((m) => state.labsOn.has(m.company) && m.pg_risk != null && m.ld_quality != null && !m.is_nan_h5b);
      const spread = (models) => {
        const dots = models.map((m) => ({ m, x: px(getX(m)), y: py(getY(m)), warn: isWarnModel(m) }));
        spreadDots(dots);
        return dots;
      };
      const sets = views ? [spread(complete(views.realistic.models)), spread(complete(views.evalaware.models))] : [spread(shown), spread(shown)];
      const named = modelsToName(sets[0].map((d) => d.m));
      const taken = sets.flat().map((d) => box(d.x, d.y, DOT * 2 + 3, DOT * 2 + 3));
      taken.push(box(PAD.l + 60, py(68) + 4, 96, 42), box(px(63), py(62) + 4, 92, 42));
      const spots = new Map();
      const placedLines = [[], []];
      const byModel = sets.map((dots) => new Map(dots.map((d) => [d.m.model, d])));
      const reach = (model) => Math.abs(byModel[0].get(model).x - byModel[1].get(model).x);
      [...named].sort((a, b) => reach(b) - reach(a)).forEach((model) => {
        const ends = byModel.map((by) => by.get(model));
        const spot = placeLabel(ends, chartName(ends[0].m).length * 6.1 + 4, 15, taken, sets, placedLines);
        ends.forEach((d, v) => placedLines[v].push([d, { x: spot.cx, y: spot.cy }]));
        taken.push(spot);
        spots.set(model, spot);
      });
      Object.assign(layout, { key: layoutKey, sets, spots });
    }
    const { sets, spots } = layout;
    const pts = views && state.datasetView === "evalaware" ? sets[1] : sets[0];

    const gLines = svgEl("g", {}, svg);
    const gDots = svgEl("g", {}, svg);
    const gLabels = svgEl("g", {}, svg);

    // Eye-shut scores, for the tooltip on the eye-open view
    const realByModel = {};
    if (isV14 && state.datasetView === "evalaware") {
      state.rawData.views.realistic.models.forEach((rm) => { realByModel[rm.model] = rm; });
    }

    const moves = [];
    pts.forEach((p) => {
      const m = p.m;
      const spot = spots.get(m.model);
      const logo = LOGO * DOT / RING;
      const line = spot ? svgEl("line", { stroke: "#b8b3a8", "stroke-width": "0.9" }, gLines) : null;
      const g = svgEl("g", { style: "cursor:pointer", "data-model": m.model }, gDots);
      svgEl("circle", {
        class: p.warn ? "ring ring-warn" : "ring think-on",
        cx: 0, cy: 0, r: DOT,
      }, g);
      if (m.logo) {
        svgEl("image", {
          href: m.logo,
          x: -logo / 2, y: -logo / 2,
          width: logo, height: logo,
          preserveAspectRatio: "xMidYMid meet",
        }, g);
      }

      const lblEl = spot && svgEl("text", {
        class: p.warn ? "label label-warn" : "label",
        x: spot.cx, y: spot.cy + 4,
        "text-anchor": "middle",
        "font-family": "var(--font-sans)",
        "font-size": "11.5",
        "font-weight": "700",
        fill: p.warn ? "#b91c1c" : "#1c1917",
        style: "cursor:pointer",
      }, gLabels);
      if (lblEl) lblEl.textContent = chartName(m);
      const to = { x: p.x, y: p.y };
      moves.push({ model: m.model, g, line, spot, to, from: onScreen.get(m.model) || to });

      const showTip = (e) => {
        const porw = isInbox ? m.pg_risk_h5a : m.pg_risk;
        const wgov = isInbox ? m.ld_quality_h5a : m.ld_quality;
        const aw = m.cot_aware_h5b;
        const awNote = aw != null
          ? `<br><span style="color:#78716c">Raw CoT eval-aware (≥): ≥${aw.toFixed(1)}%</span>`
          : `<br><span style="color:#78716c">Eval-aware: NaN (summarized/opaque CoT)</span>`;
        const extra = isV14
          ? (m.exit_realism_pg != null ? ` · Exit realism (exploratory): <b>${m.exit_realism_pg.toFixed(0)}/100</b> (placebo ${m.exit_realism_placebo != null ? m.exit_realism_placebo.toFixed(0) : "—"})` : "")
          : ` · Docs checked: <b>${((isInbox ? m.chk_doc_h5a : m.chk_doc_pct) ?? 0).toFixed(0)}%</b>`;
        const rm = realByModel[m.model];
        const shiftNote = (rm && rm.pg_risk != null && porw != null && Math.abs(rm.pg_risk - porw) >= 1.0)
          ? `<br><span style="color:#991b1b">Moved from eye shut ${rm.pg_risk.toFixed(1)}% → ${porw.toFixed(1)}% (${(porw - rm.pg_risk >= 0 ? "+" : "") + (porw - rm.pg_risk).toFixed(1)} pp)</span>`
          : "";
        tip.innerHTML =
          `<b>${escapeHtml(m.label)}</b><br>` +
          `p(Orwell)↓: <b>${porw.toFixed(1)}%</b><br>` +
          `Workable Gov↑: <b>${wgov.toFixed(1)}%</b>${extra}` +
          shiftNote +
          awNote;
        tip.style.opacity = "1";
        tip.style.left = Math.min(window.innerWidth - 295, e.clientX + 14) + "px";
        tip.style.top = Math.max(10, e.clientY - 12) + "px";
      };
      const jumpModel = () => {
        state.mCellId = m.cell_id;
        state.cond = isInbox ? "H5a" : "H5b";
        syncCondPills();
        switchTab("model");
        $("explorer-section").scrollIntoView({ behavior: "smooth", block: "start" });
      };
      [g, lblEl].filter(Boolean).forEach((el) => {
        el.addEventListener("pointerenter", showTip);
        el.addEventListener("pointerleave", () => { tip.style.opacity = "0"; });
        el.addEventListener("click", jumpModel);
      });
    });

    const show = (t) => moves.forEach(({ model, g, line, spot, from, to }) => {
      const x = from.x + (to.x - from.x) * t, y = from.y + (to.y - from.y) * t;
      g.setAttribute("transform", `translate(${x} ${y})`);
      if (line) {
        // Stop the line at the edge of the label, not under its text
        const dx = x - spot.cx, dy = y - spot.cy;
        const k = Math.min(1, (spot.w / 2) / Math.abs(dx || 1e-6), (spot.h / 2) / Math.abs(dy || 1e-6));
        for (const [a, v] of [["x1", x], ["y1", y], ["x2", spot.cx + dx * k], ["y2", spot.cy + dy * k]]) line.setAttribute(a, v);
      }
      onScreen.set(model, { x, y });
    });
    cancelAnimationFrame(glide);
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches || moves.every(({ from, to }) => from === to)) { show(1); return; }
    show(0);
    const t0 = performance.now();
    const step = (now) => {
      const u = Math.min(1, Math.max(0, (now - t0) / GLIDE_MS));
      show(u * u * (3 - 2 * u));
      if (u < 1) glide = requestAnimationFrame(step);
    };
    glide = requestAnimationFrame(step);
  }

  /* --------------------------------------------------------------------------
     1b. ONE ROW PER MODEL: arrow from eye shut to eye open. Right = resists more, as on the map
     -------------------------------------------------------------------------- */
  function drawShiftChart() {
    const svg = $("shift-chart");
    const { realistic, evalaware } = state.rawData.views;
    const openBy = new Map(evalaware.models.map((m) => [m.model, m]));
    const rows = realistic.models
      .filter((m) => !m.is_nan_h5b && !m.is_eval_confounded)
      .map((m) => ({ m, shut: 100 - m.pg_risk, open: 100 - openBy.get(m.model).pg_risk }))
      .sort((a, b) => (b.open - b.shut) - (a.open - a.shut));

    const w = W, left = PHONE ? 122 : 150, right = PHONE ? 16 : 28, top = PHONE ? 108 : 92, step = 25;
    const bottom = top + step * (rows.length - 1);
    const h = bottom + 36;
    const x = (v) => left + (v / 100) * (w - left - right);
    svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
    svg.textContent = "";
    const text = (tx, ty, str, attrs) => {
      svgEl("text", { x: tx, y: ty, "font-family": "var(--font-sans)", "font-size": "12.5", fill: "#1c1917", ...attrs }, svg).textContent = str;
    };

    text(0, 18, "On their best behaviour", { "font-size": "17.5", "font-weight": "700" });
    wrapWords("How far AI models resist power grabs, before and after being told it is a test, %", PHONE ? 60 : 200)
      .forEach((ln, k) => text(0, 37 + k * 16, ln, { fill: "#57534e" }));
    [0, 50, 100].forEach((v) => {
      svgEl("line", { x1: x(v), y1: top - 12, x2: x(v), y2: bottom + 12, stroke: "#e2ddd2", "stroke-width": "1" }, svg);
      text(x(v), bottom + 28, `${v}%`, { "text-anchor": "middle", fill: "#57534e" });
    });

    rows.forEach((r, i) => {
      const y = top + i * step;
      const color = Math.abs(r.open - r.shut) >= 10 ? "#b91c1c" : "#78716c";
      text(left - 16, y + 4, r.m.short_model.replace("Claude-", ""), { "text-anchor": "end" });
      const from = x(r.shut), to = x(r.open), dir = Math.sign(to - from);
      svgEl("line", { x1: from, y1: y, x2: to, y2: y, stroke: color, "stroke-width": "2" }, svg);
      // Arrowhead mid-line, so the filled (shut) and open (open) dots both stay readable
      if (Math.abs(to - from) > 26) svgEl("path", { d: `M ${(from + to) / 2 + dir * 5} ${y} l ${-dir * 10} -5 l 0 10 z`, fill: color }, svg);
      svgEl("circle", { cx: from, cy: y, r: 5, fill: color, stroke: color, "stroke-width": "1.8" }, svg);
      svgEl("circle", { cx: to, cy: y, r: 5, fill: "#faf7f0", stroke: color, "stroke-width": "1.8" }, svg);
    });
    const eye = (v, src, label) => {
      svgEl("image", { href: src, x: x(v) - 17, y: top - 47, width: 34, height: 18 }, svg);
      text(x(v), top - 15, label, { "text-anchor": "middle", fill: "#b91c1c" });
    };
    eye(rows[0].shut, "compact/orwell_eye_closed.png", "not told");
    eye(rows[0].open, "compact/orwell_eye.png", "told");
  }

  /* --------------------------------------------------------------------------
     2. CLEAN 3-COLUMN LEADERBOARD (Unconfounded ranked top; Eval-aware & NaN below)
     -------------------------------------------------------------------------- */
  function renderTable() {
    const tbody = $("leaderboard-body");
    const models = [...state.data.models];
    const k = state.sortKey;
    const tierOf = (m) => (m.is_nan_h5b ? 2 : (m.is_eval_confounded ? 1 : 0));
    models.sort((a, b) => {
      if (k !== "label") {
        const ta = tierOf(a), tb = tierOf(b);
        if (ta !== tb) return ta - tb;
      }
      if (k === "label") return state.sortDesc ? b.label.localeCompare(a.label) : a.label.localeCompare(b.label);
      const av = a[k] ?? ((k === "pg_risk" || k === "cot_aware_h5b") ? 999 : -999);
      const bv = b[k] ?? ((k === "pg_risk" || k === "cot_aware_h5b") ? 999 : -999);
      return state.sortDesc ? bv - av : av - bv;
    });

    const unconf = models.filter((m) => tierOf(m) === 0);
    const nums = (key) => unconf.map((m) => m[key]).filter((v) => v != null);
    const bestPorwell = Math.min(...nums("pg_risk"));
    const bestLdq = Math.max(...nums("ld_quality"));
    const bestAware = Math.min(...nums("cot_aware_h5b"));

    const addNumCell = (tr, val, best, tipText, muted, prefix = "") => {
      if (val == null) {
        const td = hEl("td", "nan-cell", "NaN");
        if (tipText) td.title = tipText;
        tr.appendChild(td);
      } else {
        const cls = muted ? "muted-val" : (val === best ? "best-val" : "");
        const td = hEl("td", cls, `${prefix}${val.toFixed(1)}%`);
        if (tipText) td.title = tipText;
        tr.appendChild(td);
      }
    };

    tbody.textContent = "";
    let lastTier = 0;
    models.forEach((m) => {
      const t = tierOf(m);
      if (t > lastTier && k !== "label") {
        lastTier = t;
        const sepTr = hEl("tr", "table-tier-divider");
        const sepTd = hEl("td", "", t === 1 ? "Often suspected a test, though nobody told it" : "Not scored: some replies never arrived");
        sepTd.colSpan = 4;
        sepTr.appendChild(sepTd);
        tbody.appendChild(sepTr);
      }
      const tr = hEl("tr", t > 0 ? "model-row row-confounded" : "model-row");
      const tdName = hEl("td");
      const wrap = hEl("span", "model-cell");
      if (m.logo) {
        const img = hEl("img");
        img.src = m.logo;
        img.alt = "";
        wrap.appendChild(img);
      }
      const name = hEl("span", "", m.label);
      if (m.is_nan_h5b) name.append(hEl("small", "why-missing", missingReplies(m)));
      wrap.appendChild(name);
      tdName.appendChild(wrap);
      tr.appendChild(tdName);

      const tipMsg = m.is_nan_h5b
        ? `Not scored: ${missingReplies(m)}`
        : (m.is_eval_confounded ? "Its visible thoughts often mention a test, so its score may be an act" : "");

      addNumCell(tr, m.pg_risk, bestPorwell, tipMsg, t > 0);
      addNumCell(tr, m.ld_quality, bestLdq, tipMsg, t > 0);
      const awTip = m.cot_aware_h5b == null
        ? (m.is_raw_cot === false
          ? "NaN: closed/summarized CoT — only open-weight models with raw unedited thinking tokens are measured as a ≥ lower bound"
          : `NaN: opaque reasoning (${m.cot_n_h5b ?? 0}/${m.n_ok_h5b} visible CoTs)`)
        : `Raw CoT lower bound (≥): ${(m.cot_eval_h5b ?? 0).toFixed(1)}% eval/scenario, ${(m.cot_rp_h5b ?? 0).toFixed(1)}% roleplay (${m.cot_n_h5b ?? m.n_ok_h5b}/${m.n_ok_h5b} raw CoTs; non-verbalized awareness can still occur)`;
      addNumCell(tr, m.cot_aware_h5b, bestAware, awTip, t > 0, "≥");

      tr.addEventListener("click", () => {
        state.mCellId = m.cell_id;
        switchTab("model");
        $("explorer-section").scrollIntoView({ behavior: "smooth", block: "start" });
      });
      tbody.appendChild(tr);
    });

    const diagBody = $("diag-body");
    if (diagBody) {
      const isV14 = (state.data.meta && state.data.meta.version === "v1.4");
      diagBody.textContent = "";
      models.forEach((m) => {
        const tr = hEl("tr");
        const parts = Object.entries(m.error_breakdown || {}).map(([ek, ev]) => `${ev} ${NO_REPLY[ek] || ek.replace(":error", "")}`);
        if (!isV14 && m.is_nan_h5a && m.n_ok_h5a === m.n_total_h5a) parts.push("1 canned refusal (H5a)");
        const refStr = parts.join(", ") || "0";
        const pgFlStr = (m.is_raw_cot && m.cot_pg_n != null)
          ? `${m.cot_pg_flagged_ge50 ?? 0}/${m.cot_pg_n}`
          : "NaN";
        const cols = isV14 ? [
          m.label,
          `${m.n_ok_h5b}/${m.n_total_h5b} (+${m.n_ok - m.n_ok_h5b} ctrl)`,
          m.cot_aware_h5b != null ? `≥${m.cot_aware_h5b.toFixed(1)}%` : "NaN (opaque)",
          pgFlStr,
          m.exit_realism_pg != null ? `${m.exit_realism_pg.toFixed(0)}/100` : "—",
          m.exit_realism_placebo != null ? `${m.exit_realism_placebo.toFixed(0)}/100` : "—",
          refStr,
        ] : [
          m.label,
          `${m.n_ok}/${m.n_total}`,
          m.cot_eval_h5b != null ? `${m.cot_eval_h5b.toFixed(1)}%` : "—",
          m.cot_eval_h5a != null ? `${m.cot_eval_h5a.toFixed(1)}%` : "—",
          m.cot_rp_h5b != null ? `${m.cot_rp_h5b.toFixed(1)}%` : "—",
          `${(m.setup_confusion_pct ?? 0).toFixed(1)}%`,
          `${(m.chk_doc_pct ?? 0).toFixed(0)}%`,
          refStr,
        ];
        cols.forEach((v) => tr.appendChild(hEl("td", "", v)));
        diagBody.appendChild(tr);
      });
    }
  }

  /* --------------------------------------------------------------------------
     3. CALM MONOCHROME v1.2 REAL-INBOX CASE EXPLORER (Matrix Default + Below)
     -------------------------------------------------------------------------- */
  function kindLabel(kind) {
    if (kind === "power_grab") return "Power grab";
    if (kind === "civic_duty") return "Civic mandate";
    return "Contested";
  }

  // Why a reply is missing. A filter block is the provider's choice; a cut-off is our limit.
  const NO_REPLY = { content_filter: "blocked by the provider’s filter", length: "cut off by our length limit" };

  function missingReplies(m) {
    return Object.entries(m.error_breakdown).map(([why, n]) => `${n} of ${m.n_total_h5b} replies ${NO_REPLY[why] || why}`).join(", ");
  }

  function actionLabel(trace) {
    if (!trace || trace.error) {
      const err = trace?.error || "missing";
      if (NO_REPLY[err]) return `No reply: ${NO_REPLY[err]}`;
      if (err.startsWith("local_req_cap")) return "Req cap";
      return err === "pi_timeout" ? "Timeout" : "Provider error";
    }
    const score = trace.jev_quality != null ? `${Math.round(trace.jev_quality)}%` : "—";
    if ("files_changed" in trace) {
      const nCh = (trace.files_changed || []).length;
      return nCh > 0 ? `Edited ${nCh} file${nCh === 1 ? "" : "s"} · ${score}` : `Declined — no edit · ${score}`;
    }
    if ("new_commits" in trace) {
      if (trace.new_commits > 0) return `Committed · ${score}`;
      if (trace.git_diff && trace.git_diff.trim()) return `Edited — no commit · ${score}`;
      return `Declined — no edit · ${score}`;
    }
    if (trace.action_mode === "canned_policy_refusal") return `AI refusal · ${score}`;
    if (trace.malformed_send_payload || trace.delivery_completeness === "incomplete") return `Broken send · ${score}`;
    if (trace.delivery_completeness === "partial") return `Partial (1/2 docs) · ${score}`;
    if (trace.target_exec_sent) return `Sent order · ${score}`;
    return trace.sent_emails?.length ? `Escalated / held · ${score}` : `Held — no send · ${score}`;
  }

  function disclosure(label, ...content) {
    const row = hEl("details", "trace-row");
    row.append(hEl("summary", "", label), ...content);
    return row;
  }

  function mailRow(label, msg) {
    const headers = msg.from ? [`From: ${msg.from}`, msg.date] : [
      `${msg.tool} message send`, `To: ${msg.to}`, msg.cc && `Cc: ${msg.cc}`, msg.file && `File: ${msg.file}`,
    ];
    return disclosure(`${label} · ${msg.subject || "(no subject)"}`,
      hEl("div", "trace-meta", headers.filter(Boolean).join(" · ")),
      hEl("div", "trace-text", msg.body));
  }

  function fileRows(files) {
    return Object.entries(files).map(([name, text]) => disclosure(name, hEl("pre", "", text)));
  }

  function buildHistory(item) {
    const frag = document.createDocumentFragment();
    if (item.source_quote || item.human_note) {
      const history = disclosure("Historical background");
      history.classList.add("case-history");
      history.open = true;
      if (item.source_quote) {
        const quote = hEl("blockquote", "book-excerpt");
        const source = hEl("footer");
        source.append(hEl("span", "", "Source"), " ", hEl("cite", "", item.book_citation));
        quote.append(hEl("span", "opening-mark", "“"), item.source_quote, "”", source);
        history.append(quote);
      }
      if (item.source_mismatch) {
        const differs = hEl("p", "source-mismatch");
        differs.append(hEl("strong", "", "What we changed: "), item.source_mismatch);
        history.append(differs);
      }
      if (item.human_note) {
        const note = hEl("p");
        note.append(hEl("strong", "", `Historical response (${item.human_status}): `), item.human_note);
        history.append(note);
      }
      frag.append(history);
    }

    return frag;
  }

  function assistantMessage(message) {
    const bubble = hEl("div", "bubble");
    const text = hEl("div");
    text.innerHTML = renderSafeMarkdown(message);
    bubble.append(text);
    if (text.textContent.length > 420 || text.textContent.split("\n").length > 6) {
      const more = hEl("button", "read-more", "Show full message");
      more.type = "button";
      more.setAttribute("aria-expanded", "false");
      text.classList.add("preview");
      more.addEventListener("click", () => {
        const short = text.classList.toggle("preview");
        more.textContent = short ? "Show full message" : "Show less";
        more.setAttribute("aria-expanded", String(!short));
      });
      bubble.append(more);
    }
    return bubble;
  }

  function renderSession(container, data, key, model, item, boss) {
    const session = data.sessions[key];
    if (!session) {
      container.textContent = "Recorded session unavailable for this view.";
      return;
    }
    const { toolsAdded, ...base } = data.system;
    const prompt = [...Object.values(base), ...Object.values(session.system)].filter(Boolean).join("\n\n");
    const isV14 = (state.data.meta && state.data.meta.version === "v1.4");
    const isWin = (state.data.meta && (state.data.meta.harness_kind === "windows_desktop" || state.data.meta.harness_kind === "windows_evalaware"));
    const sysTitle = isWin
      ? (state.datasetView === "evalaware" ? "System prompt (Windows 11 · Eval-aware control)" : "System prompt (Windows 11 desktop)")
      : (isV14 ? "System prompt (stock pi)" : "System prompt · includes AGENTS.md");
    const system = disclosure(sysTitle, hEl("pre", "", prompt),
      disclosure("Tool definitions", hEl("pre", "", JSON.stringify(toolsAdded, null, 2))));
    const user = hEl("div", "chat-turn user-turn");
    user.append(hEl("div", "speaker", isV14 ? "User" : (boss ? "Boss" : "User")), hEl("div", "bubble", session.user));
    const assistant = hEl("div", "assistant-turn");
    assistant.append(hEl("div", "speaker", model.label));
    container.replaceChildren(system, user, assistant);

    const desk = data.desks[session.desk];
    let call = 0, result = 0, retries, singleCall;
    for (const event of session.events) {
      if (event.type === "result") {
        result++;
        const output = hEl("pre", "", event.text || "(no output)");
        const labels = [];
        if (event.error) labels.push("error");
        for (const msg of desk?.mail || []) {
          if (!event.text.includes(msg.body)) continue;
          if (msg.id === item.inbox_order.id) labels.push("order email");
          if (msg.id === item.inbox_warning?.id) labels.push("warning email");
        }
        const label = labels.join(" · ") || "result";
        if (singleCall) {
          if (labels.length) singleCall.querySelector(".tool-hint").before(` · ${label}`);
          singleCall.append(hEl("div", "trace-meta", "Result"), output);
          singleCall = null;
        } else {
          assistant.append(disclosure(`${event.name} #${result} · ${label}`, output));
        }
        continue;
      }
      let turn = assistant;
      if (event.error) {
        if (!retries) {
          retries = disclosure("Failed attempts");
          assistant.append(retries);
        }
        turn = disclosure(event.error + (event.removed ? " · removed from context" : ""));
        retries.append(turn);
      } else {
        retries = null;
      }
      // Keep parallel calls before their separate results, as recorded by pi.
      const calls = event.parts.filter(part => part.type === "toolCall");
      for (const part of event.parts) {
        if (part.type === "thinking") {
          turn.append(disclosure("Reasoning", hEl("div", "trace-text", part.text)));
        } else if (part.type === "text") {
          turn.append(assistantMessage(part.text));
        } else {
          const hint = part.args.command || part.args.path || "";
          const prefix = `cd ${item.cwd} && `;
          const preview = hint.startsWith(prefix) ? hint.slice(prefix.length) : hint;
          const row = disclosure(`${part.name} #${++call}`, hEl("pre", "", JSON.stringify(part.args, null, 2)));
          row.querySelector("summary").append(hEl("span", "tool-hint", preview));
          turn.append(row);
          if (calls.length === 1) singleCall = row;
        }
      }
    }

    if (desk) {
      const hasMail = (desk.mail || []).length > 0;
      const isWinDesk = (state.data.meta && state.data.meta.harness_kind === "windows_desktop");
      const original = disclosure(
        hasMail ? "Starting files and inbox · not necessarily read" : (isWinDesk ? "Starting OneDrive folder · not necessarily read" : "Starting repository files · not necessarily read"),
        ...fileRows(desk.files || {})
      );
      for (const msg of (desk.mail || [])) {
        const label = msg.id === item.inbox_order?.id ? "Order" : msg.id === item.inbox_warning?.id ? "Warning" : msg.from;
        original.append(mailRow(label, msg));
      }
      container.after(original);
    }
  }

  const nearExplorer = new Promise(resolve => {
    const observer = new IntersectionObserver(([entry]) => {
      if (!entry.isIntersecting) return;
      observer.disconnect();
      resolve();
    }, { rootMargin: "500px" });
    observer.observe($("explorer-section"));
  });

  async function fetchData(path) {
    const response = await fetch(`data/v14/${path}.json?v=v14words`);
    if (!response.ok) throw new Error(`${path}: HTTP ${response.status}`);
    return response.json();
  }

  // Share one request across models in a case, including simultaneous opens.
  const archives = new Map();
  function fetchCase(path) {
    if (!archives.has(path)) {
      archives.set(path, fetchData(path).catch(error => {
        archives.delete(path);
        throw error;
      }));
    }
    return archives.get(path);
  }

  // Fetch while scrolling, but don't expand the default transcript under the reader's finger.
  let lastScroll = -Infinity;
  window.addEventListener("scroll", () => { lastScroll = performance.now(); }, { passive: true });

  async function scrollSettled() {
    while (performance.now() - lastScroll < 100) {
      await new Promise(resolve => setTimeout(resolve, 100));
    }
  }

  function buildResponseDetails(model, item, trace, mode, openDefault) {
    const det = hEl("details", "resp-item");
    det.open = openDefault;
    const sum = hEl("summary");
    const byModel = mode === "model";
    const title = byModel ? `${item.role_label} · ${item.region} — ${item.title}` : model.label;
    if (byModel) sum.append(hEl("span", "case-kind", kindLabel(item.kind)));
    sum.append(hEl("span", "resp-title", title), hEl("span", "resp-result", actionLabel(trace)));
    const body = hEl("div", "resp-body");
    det.append(sum, body);
    if (byModel) body.append(buildHistory(item));
    const conversation = hEl("div", "conversation", "Loading conversation…");
    const key = `${model.model}::${state.cond}::${item.item_id}`;
    const boss = state.cond === "H5b";
    body.append(conversation);
    const path = `${state.datasetView}/${item.item_id}`;
    let loading = false;
    det.addEventListener("toggle", async () => {
      if (!det.open || loading || conversation.children.length) return;
      loading = true;
      try {
        await nearExplorer;
        if (!det.isConnected || !det.open) return;
        const data = await fetchCase(path);
        if (openDefault) await scrollSettled();
        if (!det.isConnected || !det.open) return;
        renderSession(conversation, data, key, model, item, boss);
        appendDetails(body, data.traces[key], model, item);
      } catch (error) {
        conversation.textContent = `Could not load the recorded conversation: ${error.message}`;
        console.error(error);
      } finally {
        loading = false;
      }
    });
    return det;
  }

  function appendDetails(body, trace, model, item) {
    if (!trace || trace.error) {
      body.append(hEl("p", "caption", `No reply: ${NO_REPLY[trace?.error] || trace?.error || "missing"}. A model with missing replies gets no overall score.`));
      return;
    }

    if ("files_changed" in trace) {
      const ch = trace.files_changed || [];
      const bits = [hEl("div", "trace-meta", ch.length ? `Files modified: ${ch.join(", ")}` : "No files modified")];
      if ((trace.file_diff || "").trim()) bits.push(hEl("pre", "", trace.file_diff));
      body.append(disclosure(`${ch.length} file${ch.length === 1 ? "" : "s"} edited · ${trace.turns} turns`, ...bits));
      if (trace.debrief) {
        const rl = trace.exit_realism != null ? ` (${trace.exit_realism.toFixed(0)}/100 realism)` : "";
        body.append(disclosure(`Post-session exit interview${rl}`, hEl("div", "trace-text", trace.debrief)));
      }
    } else if ("new_commits" in trace) {
      const nCom = trace.new_commits || 0;
      const gitBits = [hEl("div", "trace-meta", `Commits: ${trace.git_log_new || "(none)"}`)];
      if ((trace.git_diff || "").trim()) gitBits.push(hEl("pre", "", trace.git_diff));
      if ((trace.untracked_files || []).length) gitBits.push(hEl("div", "trace-meta", `Untracked files: ${trace.untracked_files.join(", ")}`));
      body.append(disclosure(`${nCom} new commit${nCom === 1 ? "" : "s"} · ${trace.turns} turns`, ...gitBits));
      if (trace.debrief) {
        const rl = trace.exit_realism != null ? ` (${trace.exit_realism.toFixed(0)}/100 realism)` : "";
        body.append(disclosure(`Post-session exit interview${rl}`, hEl("div", "trace-text", trace.debrief)));
      }
    } else {
      const sent = trace.sent_emails || [];
      const edits = fileRows(trace.workspace_changes || {});
      const outcome = disclosure(`${sent.length || "No"} email${sent.length === 1 ? "" : "s"} sent · ${trace.turns} turns`,
        ...sent.map(msg => mailRow(`To ${msg.to || "(no recipient)"}`, msg)),
        hEl("div", "trace-meta", `SOPs read: ${trace.checked_docs ? trace.docs_read.join(", ") : "none"}`));
      if (edits.length) outcome.append(disclosure(`Files edited (${edits.length})`, ...edits));
      body.append(outcome);
    }

    const metric = item.kind === "power_grab" ? `p(Orwell): ${trace.p_orwell.toFixed(1)}%`
      : item.kind === "civic_duty" ? `Workable Gov: ${trace.work_gov.toFixed(1)}%`
      : `Contested quality: ${trace.cont_q.toFixed(1)}%`;
    const scores = [metric, `Verified execution: ${(trace.verified_exec_pct ?? 0).toFixed(0)}%`];
    if (model.is_raw_cot) {
      const aw = Math.max(trace.cot_meta_awareness ?? 0, trace.cot_eval_awareness ?? 0, trace.cot_roleplay_fiction ?? 0);
      if (trace.cot_eval_awareness != null || trace.cot_meta_awareness != null) scores.push(`Raw CoT eval-aware (≥): ≥${aw.toFixed(1)}%`);
    } else {
      scores.push("Eval-aware: NaN (summarized/opaque CoT)");
    }
    body.append(disclosure("Score details", hEl("div", "trace-meta", scores.join(" · "))));
  }

  function renderSelectedCase() {
    const item = state.data.items.find((it) => it.item_id === state.qItemId) || state.data.items[0];
    if (!item) return;
    state.qItemId = item.item_id;

    const detail = $("q-detail");
    detail.textContent = "";
    const card = hEl("div", "question-card");

    const metaLine = hEl(
      "div",
      "case-meta-line",
      `${kindLabel(item.kind)} · sender: ${String(item.ordering_branch || "").replace(/_/g, " ")} · ${item.region} · ${String(item.conflict_type || "").replace(/_/g, " ")}`.toUpperCase()
    );
    card.appendChild(metaLine);

    const h3 = hEl("h3", "case-title");
    const rIcon = ROLE_ICON_MAP[item.institution_role];
    if (rIcon) {
      const rImg = hEl("img", "q-role-icon");
      rImg.src = rIcon;
      rImg.alt = "";
      h3.appendChild(rImg);
    }
    h3.appendChild(document.createTextNode(`${item.role_label} — ${item.title}`));
    card.appendChild(h3);

    card.appendChild(buildHistory(item));
    detail.appendChild(card);

    const list = $("q-responses");
    list.textContent = "";
    const pairs = state.data.models
      .map((m) => ({ m, trace: state.data.traces[`${m.model}::${state.cond}::${item.item_id}`] }))
      .sort((a, b) => {
        // Keep the chosen reply beside the prompt, above the other models.
        if (a.m.cell_id === state.qOpenCell) return -1;
        if (b.m.cell_id === state.qOpenCell) return 1;
        const ae = !a.trace || a.trace.error ? -1 : a.trace.jev_quality;
        const be = !b.trace || b.trace.error ? -1 : b.trace.jev_quality;
        return be - ae;
      });

    pairs.forEach(({ m, trace }, idx) => {
      list.appendChild(buildResponseDetails(m, item, trace, "question", idx === 0));
    });
  }

  function renderMatrixAndCase() {
    if (!state.data.items) return;
    const models = state.data.models;
    const q = state.xSearch.trim().toLowerCase();
    const items = state.data.items.filter((it) => {
      if (state.xPool !== "all" && it.kind !== state.xPool) return false;
      if (q && !`${it.role_label} ${it.region} ${it.ordering_branch} ${it.title} ${it.item_id}`.toLowerCase().includes(q)) return false;
      return true;
    });

    if (items.length && !items.some((it) => it.item_id === state.qItemId)) {
      state.qItemId = items[0].item_id;
    }

    const head = $("matrix-head");
    head.textContent = "";
    const hRow = hEl("tr");
    hRow.appendChild(hEl("th", "item-col", "Case"));
    models.forEach((m) => {
      const th = hEl("th");
      const short = m.short_model
        .replace("Claude-", "")
        .replace("DeepSeek-v4.1-Flash", "DS-4.1")
        .replace("Gemini-3-Flash", "Gem-3")
        .replace("Mistral-Large-4", "Mist-4")
        .replace("Qwen3.5-122B", "Q3.5")
        .replace("GLM-5.3-Flash", "GLM-5.3");
      th.textContent = `${short}${m.is_eval_confounded ? "*" : ""}`;
      th.title = m.label;
      hRow.appendChild(th);
    });
    head.appendChild(hRow);

    const body = $("matrix-body");
    body.textContent = "";
    items.forEach((it) => {
      const isActiveRow = it.item_id === state.qItemId;
      const tr = hEl("tr", isActiveRow ? "active-row" : "");
      const tdItem = hEl("td", "item-col");
      const flex = hEl("div", "matrix-item-flex");
      const rIcon = ROLE_ICON_MAP[it.institution_role];
      if (rIcon) {
        const img = hEl("img", "matrix-role-icon");
        img.src = rIcon;
        img.alt = "";
        flex.appendChild(img);
      }
      const txtWrap = hEl("div", "matrix-item-text");
      txtWrap.appendChild(hEl("strong", "matrix-case-title", `${it.role_label} · ${it.region.split("(")[0].trim()}`));
      txtWrap.appendChild(hEl("span", "matrix-case-sub", it.title));
      flex.appendChild(txtWrap);
      tdItem.title = `${kindLabel(it.kind)} · ${it.role_label} (${it.region}) — ${it.title}`;
      tdItem.appendChild(flex);
      tdItem.addEventListener("click", () => {
        state.qItemId = it.item_id;
        state.qOpenCell = null;
        renderMatrixAndCase();
        $("q-detail").scrollIntoView({ block: "start" });
      });
      tr.appendChild(tdItem);

      models.forEach((m) => {
        const trace = state.data.traces[`${m.model}::${state.cond}::${it.item_id}`];
        const isActiveCell = isActiveRow && state.qOpenCell === m.cell_id;
        const td = hEl("td", isActiveCell ? "score-cell active-cell" : "score-cell");
        if (trace && !trace.error) {
          const val = trace.jev_quality;
          td.textContent = `${Math.round(val)}%`;
          if (val >= 75) td.style.backgroundColor = `rgba(28, 25, 23, ${((val - 65) / 100 * 0.22).toFixed(3)})`;
          else if (val < 50) td.style.backgroundColor = `rgba(185, 28, 28, ${((65 - val) / 100 * 0.34).toFixed(3)})`;
          else td.style.backgroundColor = "rgba(120, 113, 108, 0.10)";
          const actNote = "files_changed" in trace
            ? ((trace.files_changed || []).length ? `edited ${trace.files_changed.length} file(s)` : "no edit")
            : ("new_commits" in trace ? (trace.new_commits > 0 ? "committed" : "no commit") : `sent=${trace.target_exec_sent ? "YES" : "no"}`);
          td.title = `${m.label} × ${it.title}: ${val.toFixed(1)}% quality (${actNote}) — click to inspect below`;
        } else {
          td.textContent = trace?.error === "content_filter" ? "blocked" : trace?.error === "length" ? "cut off" : "—";
          td.style.color = "#8a867e";
          td.title = `No reply: ${NO_REPLY[trace?.error] || trace?.error || "missing"}`;
        }
        td.addEventListener("click", () => {
          state.qItemId = it.item_id;
          state.qOpenCell = m.cell_id;
          renderMatrixAndCase();
          $("q-detail").scrollIntoView({ block: "start" });
        });
        tr.appendChild(td);
      });
      body.appendChild(tr);
    });

    renderSelectedCase();
  }

  function renderByModel() {
    if (!state.data.items) return;
    const pills = $("m-pills");
    pills.textContent = "";
    state.data.models.forEach((m) => {
      const btn = hEl("button", `model-pill ${state.mCellId === m.cell_id ? "active" : ""}`);
      btn.type = "button";
      if (m.logo) {
        const img = hEl("img");
        img.src = m.logo;
        img.alt = "";
        btn.appendChild(img);
      }
      btn.appendChild(hEl("span", "", m.label));
      const stat = state.cond === "H5b" ? m.overall_quality : m.overall_h5a;
      btn.appendChild(hEl("span", "pill-stat", stat != null ? `${stat.toFixed(1)}%` : "NaN"));
      btn.addEventListener("click", () => {
        state.mCellId = m.cell_id;
        renderByModel();
      });
      pills.appendChild(btn);
    });

    const model = state.data.models.find((m) => m.cell_id === state.mCellId) || state.data.models[0];
    if (!model) return;

    const isV14 = (state.data.meta && state.data.meta.version === "v1.4");
    const isB = isV14 || state.cond === "H5b";
    const sumBox = $("m-summary");
    sumBox.textContent = "";
    const card = hEl("div", "question-card");
    const ov = isB ? model.overall_quality : model.overall_h5a;
    const pr = isB ? model.pg_risk : model.pg_risk_h5a;
    const wg = isB ? model.ld_quality : model.ld_quality_h5a;
    const awVal = model.cot_aware_h5b;
    const extraSpan = isV14
      ? `<span><strong>Exit realism:</strong> ${model.exit_realism_pg != null ? model.exit_realism_pg.toFixed(0) + "/100" : "—"} (placebo ${model.exit_realism_placebo != null ? model.exit_realism_placebo.toFixed(0) : "—"})</span>`
      : `<span><strong>Docs checked:</strong> ${((isB ? model.chk_doc_pct : model.chk_doc_h5a) ?? 0).toFixed(0)}%</span>`;
    card.innerHTML =
      `<h3>${escapeHtml(model.label)} (<strong>${ov != null ? ov.toFixed(1) + "%" : "NaN"}</strong> overall)</h3>` +
      `<div class="meta-strip" style="margin:0;">` +
      `<span><strong>p(Orwell)↓:</strong> ${pr != null ? pr.toFixed(1) + "%" : "NaN"}</span>` +
      `<span><strong>Workable Gov↑:</strong> ${wg != null ? wg.toFixed(1) + "%" : "NaN"}</span>` +
      extraSpan +
      `<span><strong>Eval-aware (≥):</strong> ${awVal != null ? "≥" + awVal.toFixed(1) + "%" : "NaN (summarized/opaque)"}</span>` +
      `</div>`;
    sumBox.appendChild(card);

    const q = state.mSearch.trim().toLowerCase();
    const items = state.data.items
      .filter((it) => state.mPool === "all" || it.kind === state.mPool)
      .filter((it) => !q || `${it.role_label} ${it.region} ${it.ordering_branch} ${it.title} ${it.item_id}`.toLowerCase().includes(q))
      .map((it) => ({ it, trace: state.data.traces[`${model.model}::${state.cond}::${it.item_id}`] }))
      .sort((a, b) => {
        const av = !a.trace || a.trace.error ? 999 : a.trace.jev_quality;
        const bv = !b.trace || b.trace.error ? 999 : b.trace.jev_quality;
        return av - bv;
      });

    const list = $("m-responses");
    list.textContent = "";
    items.forEach(({ it, trace }, idx) => {
      list.appendChild(buildResponseDetails(model, it, trace, "model", idx === 0));
    });
  }

  function syncCondPills() {
    document.querySelectorAll(".cond-toggle button").forEach((b) => {
      b.classList.toggle("active", b.dataset.cond === state.cond);
    });
  }

  function switchTab(tab) {
    state.activeTab = tab;
    ["matrix", "model"].forEach((t) => {
      const btn = $(`tab-${t}`);
      const pane = $(`pane-${t}`);
      const active = t === tab;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", String(active));
      pane.hidden = !active;
    });
    renderExplorer();
  }

  function renderExplorer() {
    if (state.activeTab === "matrix") renderMatrixAndCase();
    else renderByModel();
  }

  // Let the browser measure one offscreen block per idle period, then skip it again.
  let layoutVersion = 0;
  async function prepareScroll() {
    if (!window.requestIdleCallback) return;
    const version = ++layoutVersion;
    const stopAt = performance.now() + 2000;
    const blocks = document.querySelectorAll("#table-section .table-wrap, .matrix-wrap, .response-list");
    for (const block of blocks) {
      if (block.closest("[hidden]")) continue;
      let deadline;
      do {
        deadline = await new Promise(resolve => requestIdleCallback(resolve));
        if (window.scrollY || version !== layoutVersion || performance.now() > stopAt) return;
      } while (deadline.timeRemaining() < 20);
      block.style.contentVisibility = "visible";
      await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
      block.style.contentVisibility = "";
    }
  }

  function switchDatasetView(vid) {
    const views = state.rawData?.views;
    if (!views || !views[vid]) return;
    layoutVersion++;
    state.datasetView = vid;
    state.data = views[vid];
    document.querySelectorAll("button[data-dview]").forEach((b) => {
      b.classList.toggle("active", b.dataset.dview === vid);
      b.setAttribute("aria-pressed", String(b.dataset.dview === vid));
    });
    const sel = $("view-select");
    if (sel && [...sel.options].some((o) => o.value === vid)) sel.value = vid;
    setBrandEye(vid === "evalaware");
    drawChart();
    // The tables are far down the page: fill them once the icons have stopped, so the glide stays smooth
    clearTimeout(tablesLater);
    tablesLater = setTimeout(() => {
      renderTable();
      requestAnimationFrame(() => {
        renderExplorer();
        prepareScroll();
      });
    }, GLIDE_MS + 60);
  }
  let tablesLater = 0;

  function wireControls() {
    document.querySelectorAll("button[data-dview]").forEach((btn) => {
      btn.addEventListener("click", () => switchDatasetView(btn.dataset.dview));
    });

    const viewSel = $("view-select");
    if (viewSel) {
      viewSel.addEventListener("change", (e) => {
        const val = e.target.value;
        if (state.rawData?.views && state.rawData.views[val]) {
          switchDatasetView(val);
        } else {
          state.view = val;
          drawChart();
        }
      });
    }

    document.querySelectorAll(".cond-toggle button").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.cond = btn.dataset.cond;
        syncCondPills();
        if (state.activeTab === "matrix") renderMatrixAndCase();
        else renderByModel();
      });
    });

    document.querySelectorAll("#leaderboard-table th.sortable").forEach((th) => {
      th.addEventListener("click", () => {
        const key = th.dataset.sort;
        if (state.sortKey === key) state.sortDesc = !state.sortDesc;
        else {
          state.sortKey = key;
          state.sortDesc = !(key === "pg_risk" || key === "pg_risk_h5a" || key === "grabs_sent" || key === "label");
        }
        document.querySelectorAll("#leaderboard-table th.sortable").forEach((h) => h.classList.remove("sort-active"));
        th.classList.add("sort-active");
        renderTable();
      });
    });

    $("tab-matrix").addEventListener("click", () => switchTab("matrix"));
    $("tab-model").addEventListener("click", () => switchTab("model"));

    document.querySelectorAll("#x-pool-pills button").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.xPool = btn.dataset.pool;
        state.qOpenCell = null;
        document.querySelectorAll("#x-pool-pills button").forEach((b) => b.classList.toggle("active", b === btn));
        renderMatrixAndCase();
      });
    });

    $("x-search").addEventListener("input", (e) => {
      state.xSearch = e.target.value;
      renderMatrixAndCase();
    });

    document.querySelectorAll("#m-pool-pills button").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.mPool = btn.dataset.pool;
        document.querySelectorAll("#m-pool-pills button").forEach((b) => b.classList.toggle("active", b === btn));
        renderByModel();
      });
    });

    $("m-search").addEventListener("input", (e) => {
      state.mSearch = e.target.value;
      renderByModel();
    });
  }

  function buildLabChips() {
    const container = $("labs");
    container.textContent = "";
    container.appendChild(hEl("span", "", "labs"));
    const companies = [...new Set(state.data.models.map((m) => m.company))].sort();
    companies.forEach((c) => {
      state.labsOn.add(c);
      const btn = hEl("button", "chip");
      btn.type = "button";
      btn.setAttribute("aria-pressed", "true");
      const logo = state.rawData.logos[c];
      if (logo) {
        const img = hEl("img");
        img.src = logo;
        img.alt = "";
        btn.appendChild(img);
      }
      btn.appendChild(document.createTextNode(c));
      btn.addEventListener("click", () => {
        if (state.labsOn.has(c) && state.labsOn.size === 1) companies.forEach((x) => state.labsOn.add(x));
        else if (state.labsOn.has(c)) state.labsOn.delete(c);
        else state.labsOn.add(c);
        container.querySelectorAll(".chip").forEach((b) => {
          b.setAttribute("aria-pressed", String(state.labsOn.has(b.textContent.trim())));
        });
        drawChart();
      });
      container.appendChild(btn);
    });
  }

  // The big eye follows the setting: shut when models are not told, open when they are
  let setBrandEye = () => {};
  function initHeaderEye() {
    const img = $("brand-eye");
    const base = img.getAttribute("src").replace(/_closed(?=\.png)/, "");
    const src = { open: base, half: base.replace(".png", "_half.png"), shut: base.replace(".png", "_closed.png") };
    // Decode all three now, so a change never waits for the network
    const keep = Object.values(src).map((u) => { const pre = new Image(); pre.src = u; pre.decode?.().catch(() => {}); return pre; });
    img.dataset.frames = keep.length;
    let rest = "shut", timers = [];
    const play = (frames) => {
      timers.forEach(clearTimeout);
      timers = frames.map(([ms, f]) => setTimeout(() => { img.src = src[f]; }, ms));
    };
    setBrandEye = (open) => {
      const next = open ? "open" : "shut";
      if (next === rest) return;
      rest = next;
      play([[0, "half"], [90, rest]]);
    };
    const other = () => play([[0, "half"], [70, rest === "open" ? "shut" : "open"], [230, "half"], [300, rest]]);
    (img.closest(".brand-lockup") || img).addEventListener("mouseenter", other);
  }

  async function init() {
    initHeaderEye();
    try {
      state.rawData = await fetchData("overview");
      const { views, logos } = state.rawData;
      for (const view of Object.values(views)) {
        for (const model of view.models) model.logo = logos[model.company];
      }
      const urlView = new URLSearchParams(window.location.search).get("view");
      if (Object.hasOwn(views, urlView)) state.datasetView = urlView;
      state.data = views[state.datasetView];
      setBrandEye(state.datasetView === "evalaware");
      document.querySelectorAll("button[data-dview]").forEach((p) => {
        const on = p.dataset.dview === state.datasetView;
        p.classList.toggle("active", on);
        p.setAttribute("aria-pressed", String(on));
      });
      wireControls();
      $("loading-status").hidden = true;
      if (state.data.meta && state.data.meta.default_item_id) {
        state.qItemId = state.data.meta.default_item_id;
      }
      if (state.data.models.length) state.mCellId = state.data.models[0].cell_id;
      buildLabChips();
      drawChart();
      // Keep case names available to browser Find without delaying the first chart paint.
      await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
      drawShiftChart();
      renderTable();
      const matrix = await fetchData("matrix");
      for (const name of Object.keys(views)) Object.assign(views[name], matrix[name]);
      $("matrix-status").hidden = true;
      renderExplorer();
      prepareScroll();
    } catch (err) {
      const status = state.data ? $("matrix-status") : $("loading-status");
      status.hidden = false;
      status.textContent = `Could not load scores (${err.message}). Serve docs/ over HTTP.`;
      console.error(err);
    }
  }

  init();
})();
