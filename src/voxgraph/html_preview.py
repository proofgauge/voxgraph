"""Self-contained interactive HTML chart scrubber."""

from __future__ import annotations

import json
from pathlib import Path

from voxgraph._output import check_paths, write_text_output
from voxgraph.data import Dataset
from voxgraph.options import RenderOptions, load_options_dataset, resolve_grain
from voxgraph.themes import get_theme


def dataset_payload(dataset: Dataset) -> dict:
    return {
        "title": dataset.title,
        "subtitle": dataset.subtitle,
        "unit": dataset.unit,
        "source": dataset.source,
        "value_format": dataset.value_format,
        "year_min": dataset.span()[0],
        "year_max": dataset.span()[1],
        "hold_last": dataset.hold_last,
        "pictogram_unit": dataset.pictogram_unit,
        "pictogram_glyph": dataset.pictogram_glyph,
        "eras": [{"start": e.start, "end": e.end, "label": e.label} for e in dataset.eras],
        "milestones": [
            {"year": m.year, "label": m.label, "series_id": m.series_id} for m in dataset.milestones
        ],
        "series": [
            {
                "id": s.id,
                "name": s.name,
                "color": s.color,
                "values": {str(year): value for year, value in sorted(s.values.items())},
            }
            for s in dataset.series
        ],
    }


def write_preview_html(
    options: RenderOptions,
    output: str | Path,
    dataset: Dataset | None = None,
) -> Path:
    path = Path(output)
    check_paths(path, options=options)
    data = dataset or load_options_dataset(options)
    theme = get_theme(options.theme)
    payload = {
        "dataset": dataset_payload(data),
        "mode": options.mode,
        "theme": {
            "id": theme.id,
            "background": theme.background,
            "ink": theme.ink,
            "muted": theme.muted,
            "accent": theme.accent,
            "panel": theme.panel,
            "grid": theme.grid,
            "palette": theme.palette,
            "kicker": theme.kicker,
            "rule": theme.rule,
        },
        "aspect": options.aspect,
        "top_n": options.top_n,
        "font_scale": options.font_scale,
        "grain": resolve_grain(options),
    }
    html = HTML_TEMPLATE.replace("__PAYLOAD__", json.dumps(payload))
    return write_text_output(path, html)


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>voxgraph preview</title>
  <style>
    :root { color-scheme: dark; }
    * { box-sizing: border-box; }
    body {
      margin: 0; min-height: 100vh; background: #0c0e12; color: #ece6da;
      font-family: "Iowan Old Style", "Palatino Linotype", Palatino, serif;
    }
    header {
      display: flex; justify-content: space-between; align-items: baseline;
      padding: 18px 24px 8px; border-bottom: 1px solid #2a3038;
    }
    header h1 { margin: 0; font-size: 22px; letter-spacing: 0.08em; font-weight: 600; }
    header p {
      margin: 0; color: #9c968a;
      font-family: ui-sans-serif, system-ui, sans-serif; font-size: 13px;
    }
    main { padding: 18px 24px 32px; display: grid; gap: 16px; }
    canvas { width: 100%; height: auto; background: #111; border: 1px solid #2a3038; }
    .controls {
      display: grid; grid-template-columns: 1fr auto auto; gap: 12px; align-items: center;
      font-family: ui-sans-serif, system-ui, sans-serif; font-size: 13px;
    }
    input[type=range] { width: 100%; }
    button {
      background: #d6a84a; color: #16120c; border: 0; padding: 8px 14px; cursor: pointer;
      font-weight: 700; letter-spacing: 0.04em;
    }
    .year { min-width: 4.5em; text-align: right; font-variant-numeric: tabular-nums; }
  </style>
</head>
<body>
  <header>
    <h1>VOXGRAPH PREVIEW</h1>
    <p>Interactive year scrubber · documentary chart desk</p>
  </header>
  <main>
    <canvas id="stage"></canvas>
    <div class="controls">
      <input id="year" type="range" min="0" max="1000" value="1000" />
      <div class="year" id="yearLabel">—</div>
      <button id="play" type="button">Play</button>
    </div>
  </main>
  <script>
    const PAYLOAD = __PAYLOAD__;
    const ds = PAYLOAD.dataset;
    const theme = PAYLOAD.theme;
    const canvas = document.getElementById("stage");
    const ctx = canvas.getContext("2d");
    const slider = document.getElementById("year");
    const yearLabel = document.getElementById("yearLabel");
    const playBtn = document.getElementById("play");
    const portrait = PAYLOAD.aspect === "9:16";
    canvas.width = portrait ? 720 : 1280;
    canvas.height = portrait ? 1280 : 720;

    function rgb(c) { return `rgb(${c[0]},${c[1]},${c[2]})`; }
    function yearsOf(series) { return Object.keys(series.values).map(Number).sort((a,b)=>a-b); }
    function valueAt(series, year) {
      const years = yearsOf(series);
      if (!years.length || year < years[0]) return null;
      if (year > years[years.length-1]) {
        if (!ds.hold_last) return null;
        const last = series.values[String(years[years.length-1])];
        return last > 0 ? last : null;
      }
      let lo = years[0], hi = years[years.length-1];
      for (let i = 0; i < years.length - 1; i++) {
        if (years[i] <= year && year <= years[i+1]) { lo = years[i]; hi = years[i+1]; break; }
      }
      const v0 = series.values[String(lo)], v1 = series.values[String(hi)];
      if (hi === lo) return v0 > 0 ? v0 : null;
      const t = (year - lo) / (hi - lo);
      const te = 0.5 - 0.5 * Math.cos(t * Math.PI);
      const v = v0 + (v1 - v0) * te;
      return v > 0 ? v : null;
    }
    function ranked(year) {
      return ds.series.map(s => ({s, v: valueAt(s, year)}))
        .filter(r => r.v && r.v > 0)
        .sort((a,b) => b.v - a.v || a.s.name.localeCompare(b.s.name))
        .slice(0, PAYLOAD.top_n);
    }
    function colorFor(series, idx) {
      if (series.color) return series.color;
      const p = theme.palette[idx % theme.palette.length];
      return rgb(p);
    }
    function eraAt(year) {
      let current = null;
      for (const era of ds.eras) {
        if (year >= era.start && (era.end == null || year < era.end)) current = era;
      }
      return current;
    }
    function formatValue(v) {
      const digits = ds.unit === "ships" ? 0 : 1;
      const whole = Math.abs(v) >= 10 && Number.isInteger(v);
      const body = whole ? String(Math.round(v)) : v.toFixed(digits);
      return ds.unit ? `${body} ${ds.unit}` : body;
    }
    function yearFromSlider() {
      const t = Number(slider.value) / 1000;
      return ds.year_min + (ds.year_max - ds.year_min) * t;
    }
    function drawHeader(year) {
      ctx.fillStyle = rgb(theme.background);
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.fillStyle = rgb(theme.accent);
      ctx.font = "700 13px ui-sans-serif, system-ui, sans-serif";
      ctx.fillText(theme.kicker, 36, 36);
      ctx.strokeStyle = rgb(theme.rule);
      ctx.beginPath(); ctx.moveTo(36, 48); ctx.lineTo(canvas.width-36, 48); ctx.stroke();
      ctx.fillStyle = rgb(theme.ink);
      ctx.font = "700 32px Palatino, serif";
      ctx.fillText(ds.title, 36, 86);
      ctx.fillStyle = rgb(theme.muted);
      ctx.font = "italic 16px Palatino, serif";
      ctx.fillText(ds.subtitle || "", 36, 110);
      ctx.fillStyle = rgb(theme.ink);
      ctx.font = "700 48px Palatino, serif";
      const label = String(Math.round(year));
      ctx.fillText(label, canvas.width - 36 - ctx.measureText(label).width, 78);
    }
    function drawFooter(year) {
      ctx.strokeStyle = rgb(theme.rule);
      ctx.beginPath();
      ctx.moveTo(36, canvas.height - 42);
      ctx.lineTo(canvas.width - 36, canvas.height - 42);
      ctx.stroke();
      const era = eraAt(year);
      ctx.fillStyle = rgb(theme.accent);
      ctx.font = "700 13px ui-sans-serif, system-ui, sans-serif";
      ctx.fillText((era ? era.label : "").toUpperCase(), 36, canvas.height-20);
      ctx.fillStyle = rgb(theme.muted);
      ctx.font = "12px ui-sans-serif, system-ui, sans-serif";
      const src = ds.source || "voxgraph";
      ctx.fillText(src, canvas.width - 36 - ctx.measureText(src).width, canvas.height-20);
    }
    function drawBars(year) {
      const rows = ranked(year);
      const top = 140, bottom = canvas.height - 70;
      const n = Math.max(rows.length, 1);
      const gap = 8;
      const barH = Math.max(18, (bottom - top - gap * (n-1)) / n);
      const maxV = Math.max(...rows.map(r => r.v), 1);
      rows.forEach((row, i) => {
        const y = top + i * (barH + gap);
        ctx.fillStyle = rgb(theme.muted);
        ctx.font = "700 12px ui-sans-serif, system-ui, sans-serif";
        ctx.fillText(String(i+1).padStart(2,"0"), 36, y + barH*0.62);
        ctx.fillStyle = rgb(theme.ink);
        ctx.font = "700 15px ui-sans-serif, system-ui, sans-serif";
        ctx.fillText(row.s.name, 68, y + barH*0.62);
        const left = portrait ? 210 : 280;
        const right = canvas.width - 140;
        ctx.fillStyle = rgb(theme.grid);
        ctx.fillRect(left, y, right-left, barH);
        const idx = ds.series.findIndex(s => s.id === row.s.id);
        ctx.fillStyle = colorFor(row.s, idx);
        ctx.fillRect(left, y, Math.max(8, (right-left) * (row.v / maxV)), barH);
        ctx.fillStyle = rgb(theme.ink);
        const label = formatValue(row.v);
        ctx.fillText(label, canvas.width - 36 - ctx.measureText(label).width, y + barH*0.62);
      });
      if (rows.length >= 2) {
        const delta = rows[0].v - rows[1].v;
        ctx.fillStyle = rgb(theme.ink);
        ctx.font = "700 12px ui-sans-serif, system-ui, sans-serif";
        ctx.fillText(`${rows[0].s.name} · +${formatValue(delta)} ahead`, 36, canvas.height - 54);
      }
    }
    function drawLines(year) {
      const rows = ranked(year);
      const left = 70, right = canvas.width - 36, top = 150, bottom = canvas.height - 80;
      ctx.strokeStyle = rgb(theme.grid);
      for (let i = 0; i <= 4; i++) {
        const y = bottom - (bottom-top) * (i/4);
        ctx.beginPath(); ctx.moveTo(left, y); ctx.lineTo(right, y); ctx.stroke();
      }
      let maxV = 1;
      rows.forEach(r => { maxV = Math.max(maxV, r.v); });
      ds.series.forEach(series => {
        yearsOf(series).forEach(y => {
          if (y <= year) maxV = Math.max(maxV, series.values[String(y)] || 0);
        });
      });
      const span = Math.max(ds.year_max - ds.year_min, 1);
      function xy(t, v) {
        const x = left + (right - left) * ((t - ds.year_min) / span);
        const y = bottom - (bottom - top) * (v / (maxV * 1.08));
        return [x, y];
      }
      rows.forEach((row, idx) => {
        ctx.strokeStyle = colorFor(row.s, ds.series.findIndex(s => s.id === row.s.id));
        ctx.lineWidth = 2.5;
        ctx.beginPath();
        let started = false;
        for (let i = 0; i <= 80; i++) {
          const t = ds.year_min + (year - ds.year_min) * (i/80);
          const v = valueAt(row.s, t);
          if (v == null) { started = false; continue; }
          const [x,y] = xy(t, v);
          if (!started) { ctx.moveTo(x,y); started = true; } else ctx.lineTo(x,y);
        }
        ctx.stroke();
        const [cx, cy] = xy(year, row.v);
        ctx.fillStyle = ctx.strokeStyle;
        ctx.beginPath(); ctx.arc(cx, cy, 4, 0, Math.PI*2); ctx.fill();
        ctx.fillStyle = rgb(theme.ink);
        ctx.font = "12px ui-sans-serif, system-ui, sans-serif";
        ctx.fillText(row.s.name, 36, 132 + idx * 0);
      });
      const cursorX = left + (right-left) * ((year - ds.year_min) / span);
      ctx.strokeStyle = rgb(theme.accent);
      ctx.beginPath(); ctx.moveTo(cursorX, top); ctx.lineTo(cursorX, bottom); ctx.stroke();
      const reached = ds.milestones.filter(m => m.year <= year).slice(-2);
      reached.forEach((m, i) => {
        ctx.fillStyle = rgb(theme.panel);
        ctx.strokeStyle = rgb(theme.rule);
        const x = 80, y = 160 + i * 48;
        ctx.fillRect(x, y, 280, 40);
        ctx.strokeRect(x, y, 280, 40);
        ctx.fillStyle = rgb(theme.ink);
        ctx.font = "italic 13px Palatino, serif";
        ctx.fillText(m.label, x + 10, y + 24);
      });
    }
    function drawPictogram(year) {
      const rows = ranked(year);
      const unit = ds.pictogram_unit || Math.max(1, Math.ceil((rows[0]?.v || 1) / 20));
      ctx.fillStyle = rgb(theme.muted);
      ctx.font = "13px ui-sans-serif, system-ui, sans-serif";
      ctx.fillText(`Each mark = ${formatValue(unit)}`, 36, 132);
      const top = 150, bottom = canvas.height - 70;
      const rowH = (bottom - top) / Math.max(rows.length, 1);
      rows.forEach((row, i) => {
        const y = top + i * rowH;
        ctx.fillStyle = rgb(theme.ink);
        ctx.font = "700 14px ui-sans-serif, system-ui, sans-serif";
        ctx.fillText(row.s.name, 36, y + rowH * 0.55);
        const count = Math.round(row.v / unit);
        const color = colorFor(row.s, ds.series.findIndex(s => s.id === row.s.id));
        ctx.fillStyle = color;
        for (let k = 0; k < count; k++) {
          const x = 220 + (k % 24) * 16;
          const yy = y + 8 + Math.floor(k / 24) * 16;
          ctx.fillRect(x, yy, 11, 11);
        }
        const label = formatValue(row.v);
        ctx.fillStyle = rgb(theme.ink);
        ctx.fillText(label, canvas.width - 36 - ctx.measureText(label).width, y + rowH * 0.55);
      });
    }
    function render() {
      const year = yearFromSlider();
      yearLabel.textContent = String(Math.round(year));
      drawHeader(year);
      if (PAYLOAD.mode === "line-race") drawLines(year);
      else if (PAYLOAD.mode === "pictogram") drawPictogram(year);
      else drawBars(year);
      drawFooter(year);
    }
    slider.addEventListener("input", render);
    let playing = false, raf = 0;
    playBtn.addEventListener("click", () => {
      playing = !playing;
      playBtn.textContent = playing ? "Pause" : "Play";
      const step = () => {
        if (!playing) return;
        slider.value = String((Number(slider.value) + 3) % 1001);
        render();
        raf = requestAnimationFrame(step);
      };
      if (playing) raf = requestAnimationFrame(step);
      else cancelAnimationFrame(raf);
    });
    render();
  </script>
</body>
</html>
"""
