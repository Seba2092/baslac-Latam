#!/usr/bin/env python3
"""
build_dashboard.py — Compilador del Dashboard Ejecutivo Orgánico para baslac Latam.
Tema claro de alto contraste + botón de exportación a PDF (@media print A4 horizontal).
Lee todos los snapshots mensuales congelados en data/months/*.json y las notas estratégicas
en data/notes/*.json, copia assets/ a dist/assets/ y genera dist/index.html 100% estático
(0 gasto de tokens de IA y $0 hosting en GitHub Pages).

0 dependencias externas (solo librería estándar de Python).
"""

import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"
MONTHS_DIR = BASE_DIR / "data" / "months"
NOTES_DIR = BASE_DIR / "data" / "notes"
ASSETS_DIR = BASE_DIR / "assets"
DIST_DIR = BASE_DIR / "dist"


def load_all_data():
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    months = {}
    for p in sorted(MONTHS_DIR.glob("*.json")):
        try:
            obj = json.loads(p.read_text(encoding="utf-8"))
            mkey = obj.get("month") or p.stem
            months[mkey] = obj
        except Exception as e:
            print(f"[WARN] No se pudo leer {p.name}: {e}")

    notes = {}
    if NOTES_DIR.exists():
        for p in sorted(NOTES_DIR.glob("*.json")):
            try:
                obj = json.loads(p.read_text(encoding="utf-8"))
                mkey = obj.get("month") or p.stem
                notes[mkey] = obj
            except Exception as e:
                print(f"[WARN] No se pudo leer nota {p.name}: {e}")

    return {
        "config": cfg,
        "built_at": datetime.now(timezone.utc).isoformat(),
        "month_keys": sorted(months.keys()),
        "months": months,
        "notes": notes,
    }


def copy_assets():
    dst_assets = DIST_DIR / "assets"
    if dst_assets.exists():
        shutil.rmtree(dst_assets)
    if ASSETS_DIR.exists():
        shutil.copytree(ASSETS_DIR, dst_assets)


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>baslac Latam — Dashboard Orgánico Social Media | Freehub</title>
  <link rel="icon" type="image/svg+xml" href="assets/favicon.svg" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet" />
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.3/dist/chart.umd.min.js"></script>
  <style>
    :root {
      --bg: #ffffff;
      --bg-elev: #f8fafc;
      --card: #ffffff;
      --card-subtle: #f8fafc;
      --border: #e2e8f0;
      --border-strong: #cbd5e1;
      --border-soft: #f1f5f9;
      --text: #0f172a;
      --text-body: #1e293b;
      --muted: #475569;
      --dim: #64748b;
      --brand: #0089cf;
      --brand-dark: #00669e;
      --brand-soft: #e0f2fe;
      --ig: #d62976;
      --ig-soft: #fce7f3;
      --fb: #1877f2;
      --fb-soft: #dbeafe;
      --pos: #047857;
      --pos-bg: #d1fae5;
      --neg: #be123c;
      --neg-bg: #ffe4e6;
      --warn: #b45309;
      --warn-bg: #fef3c7;
      --radius: 14px;
      --radius-sm: 10px;
      --shadow: 0 1px 3px rgba(15, 23, 42, 0.06), 0 1px 2px rgba(15, 23, 42, 0.04);
      --shadow-md: 0 6px 18px rgba(15, 23, 42, 0.07);
    }

    * { box-sizing: border-box; margin: 0; padding: 0; }
    html { scroll-behavior: smooth; }
    body {
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
      -webkit-font-smoothing: antialiased;
    }
    a { color: var(--brand-dark); text-decoration: none; }
    a:hover { text-decoration: underline; }

    /* Header */
    .topbar {
      background: #ffffff;
      border-bottom: 1px solid var(--border);
      padding: 16px 24px;
    }
    .topbar-inner {
      max-width: 1380px;
      margin: 0 auto;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
    }
    .brand-group {
      display: flex;
      align-items: center;
      gap: 14px;
    }
    .brand-logo-wrap {
      display: flex;
      align-items: center;
      padding: 2px 4px;
    }
    .brand-logo-wrap img {
      height: 40px;
      width: auto;
      display: block;
    }
    .brand-title h1 {
      font-size: 1.18rem;
      font-weight: 800;
      letter-spacing: -0.02em;
      color: var(--text);
    }
    .brand-title p {
      font-size: 0.8rem;
      color: var(--muted);
    }
    .header-right {
      display: flex;
      flex-direction: column;
      align-items: flex-end;
      gap: 8px;
    }
    .agency-corner-logo {
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }
    .agency-corner-logo img {
      height: 19px;
      width: auto;
      display: block;
    }
    .status-pills {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }
    .pill {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 5px 11px;
      border-radius: 999px;
      font-size: 0.74rem;
      font-weight: 600;
      border: 1px solid var(--border);
      background: var(--bg-elev);
      color: var(--muted);
    }
    .pill .dot {
      width: 7px;
      height: 7px;
      border-radius: 50%;
      background: var(--dim);
    }
    .pill.ok {
      border-color: #a7f3d0;
      background: #ecfdf5;
      color: #065f46;
    }
    .pill.ok .dot { background: #10b981; }
    .pill.partial {
      border-color: #fde68a;
      background: #fffbeb;
      color: #92400e;
    }
    .pill.partial .dot { background: #f59e0b; }

    /* Print-only period summary */
    .print-meta {
      display: none;
      max-width: 1380px;
      margin: 10px auto 0;
      padding: 8px 14px;
      border-radius: 8px;
      background: #f1f5f9;
      border: 1px solid #cbd5e1;
      font-size: 0.82rem;
      font-weight: 600;
      color: #0f172a;
    }

    /* Sticky Control Bar */
    .sticky-bar {
      position: sticky;
      top: 0;
      z-index: 50;
      background: rgba(255, 255, 255, 0.96);
      backdrop-filter: blur(10px);
      border-bottom: 1px solid var(--border);
      box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04);
      padding: 10px 24px;
    }
    .sticky-inner {
      max-width: 1380px;
      margin: 0 auto;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
    }
    .controls {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 10px;
    }
    .ctrl-group {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      background: var(--bg-elev);
      border: 1px solid var(--border-strong);
      border-radius: 10px;
      padding: 6px 12px;
      font-size: 0.82rem;
    }
    .ctrl-group label {
      color: var(--muted);
      font-weight: 700;
      font-size: 0.74rem;
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }
    select {
      background: transparent;
      color: var(--text);
      border: none;
      font-family: inherit;
      font-size: 0.85rem;
      font-weight: 700;
      outline: none;
      cursor: pointer;
      padding-right: 6px;
    }
    select option { background: #ffffff; color: #0f172a; }
    .toggle-btn {
      display: inline-flex;
      align-items: center;
      gap: 7px;
      cursor: pointer;
      user-select: none;
      font-size: 0.8rem;
      font-weight: 600;
      color: var(--text);
    }
    .toggle-btn input { accent-color: var(--brand); width: 15px; height: 15px; cursor: pointer; }
    .period-badge {
      font-size: 0.76rem;
      color: var(--brand-dark);
      background: var(--brand-soft);
      border: 1px solid #bae6fd;
      padding: 5px 10px;
      border-radius: 8px;
      font-weight: 700;
    }
    .right-actions {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
    }
    .nav-links {
      display: flex;
      flex-wrap: wrap;
      gap: 4px;
    }
    .nav-links a {
      font-size: 0.78rem;
      font-weight: 600;
      color: var(--muted);
      padding: 6px 10px;
      border-radius: 8px;
      border: 1px solid transparent;
      transition: all 0.15s;
    }
    .nav-links a:hover {
      color: var(--text);
      background: #f1f5f9;
      border-color: var(--border);
      text-decoration: none;
    }
    .btn-pdf {
      display: inline-flex;
      align-items: center;
      gap: 7px;
      background: var(--brand);
      color: #ffffff;
      border: 1px solid var(--brand-dark);
      border-radius: 9px;
      padding: 7px 14px;
      font-family: inherit;
      font-size: 0.8rem;
      font-weight: 700;
      cursor: pointer;
      box-shadow: 0 2px 6px rgba(0, 137, 207, 0.22);
      transition: background 0.15s, transform 0.1s;
    }
    .btn-pdf:hover {
      background: var(--brand-dark);
      transform: translateY(-1px);
    }
    .btn-pdf svg {
      width: 15px;
      height: 15px;
      stroke: currentColor;
      fill: none;
      stroke-width: 2.2;
      stroke-linecap: round;
      stroke-linejoin: round;
    }

    /* Main Layout */
    .container {
      max-width: 1380px;
      margin: 0 auto;
      padding: 26px 24px 60px;
    }
    section {
      margin-bottom: 42px;
      scroll-margin-top: 76px;
    }
    .section-head {
      display: flex;
      flex-wrap: wrap;
      align-items: flex-end;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 18px;
      padding-bottom: 12px;
      border-bottom: 2px solid var(--border);
    }
    .section-title {
      display: flex;
      align-items: center;
      gap: 10px;
    }
    .section-badge {
      width: 8px;
      height: 26px;
      border-radius: 4px;
      background: var(--brand);
    }
    .section-badge.ig { background: linear-gradient(180deg, #f58529, #dd2a7b, #8134af); }
    .section-badge.fb { background: var(--fb); }
    .section-badge.geo { background: #059669; }
    .section-badge.strat { background: #d97706; }
    .section-title h2 {
      font-size: 1.28rem;
      font-weight: 800;
      letter-spacing: -0.02em;
      color: var(--text);
    }
    .section-sub {
      font-size: 0.82rem;
      color: var(--muted);
    }

    /* Grids & Cards */
    .kpi-grid-4 { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; }
    .kpi-grid-3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }
    .grid-2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
    .grid-3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; }
    .grid-12 { display: grid; grid-template-columns: 7fr 5fr; gap: 16px; }

    .card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 18px 20px;
      box-shadow: var(--shadow);
      transition: border-color 0.15s, box-shadow 0.15s;
    }
    .card:hover { border-color: var(--border-strong); }
    .card-title {
      font-size: 0.88rem;
      font-weight: 700;
      color: var(--text);
      margin-bottom: 14px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
    }
    .card-title span.tag {
      font-size: 0.7rem;
      font-weight: 700;
      padding: 3px 8px;
      border-radius: 6px;
      background: #f1f5f9;
      border: 1px solid var(--border);
      color: var(--muted);
    }

    .kpi-card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 16px 18px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 8px;
      position: relative;
      overflow: hidden;
      box-shadow: var(--shadow);
    }
    .kpi-card::before {
      content: '';
      position: absolute;
      top: 0; left: 0; right: 0;
      height: 3.5px;
      background: var(--brand);
    }
    .kpi-card.ig::before { background: linear-gradient(90deg, #f58529, #dd2a7b, #8134af); }
    .kpi-card.fb::before { background: var(--fb); }
    .kpi-label {
      font-size: 0.75rem;
      font-weight: 700;
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }
    .kpi-val-row {
      display: flex;
      align-items: baseline;
      justify-content: space-between;
      gap: 8px;
      flex-wrap: wrap;
    }
    .kpi-value {
      font-size: 1.72rem;
      font-weight: 800;
      letter-spacing: -0.03em;
      color: var(--text);
      font-variant-numeric: tabular-nums;
    }
    .kpi-meta {
      font-size: 0.77rem;
      color: var(--muted);
      line-height: 1.38;
    }
    .delta {
      display: inline-flex;
      align-items: center;
      gap: 3px;
      font-size: 0.74rem;
      font-weight: 700;
      padding: 2px 8px;
      border-radius: 999px;
      font-variant-numeric: tabular-nums;
    }
    .delta.up { color: var(--pos); background: var(--pos-bg); }
    .delta.down { color: var(--neg); background: var(--neg-bg); }
    .delta.flat { color: var(--muted); background: #f1f5f9; }

    /* Callout */
    .callout {
      margin-top: 14px;
      padding: 14px 16px;
      border-radius: var(--radius-sm);
      border: 1px solid #bae6fd;
      background: #f0f9ff;
      font-size: 0.84rem;
      color: #0c4a6e;
      display: flex;
      gap: 10px;
      align-items: flex-start;
    }

    /* Breakdown Bars */
    .bar-list { display: flex; flex-direction: column; gap: 11px; }
    .bar-row { display: flex; flex-direction: column; gap: 5px; }
    .bar-meta {
      display: flex;
      justify-content: space-between;
      font-size: 0.81rem;
      gap: 8px;
    }
    .bar-name { font-weight: 600; color: var(--text); }
    .bar-num { color: var(--text-body); font-variant-numeric: tabular-nums; font-weight: 700; }
    .bar-track {
      height: 8px;
      border-radius: 999px;
      background: #e2e8f0;
      overflow: hidden;
    }
    .bar-fill {
      height: 100%;
      border-radius: 999px;
      background: linear-gradient(90deg, var(--brand), #38bdf8);
    }
    .bar-fill.ig { background: linear-gradient(90deg, #dd2a7b, #f58529); }
    .bar-fill.fb { background: linear-gradient(90deg, #1877f2, #3b82f6); }
    .bar-fill.em { background: linear-gradient(90deg, #059669, #10b981); }

    /* Charts */
    .chart-box { position: relative; height: 260px; width: 100%; }
    .chart-box.sm { height: 220px; }

    /* Top Posts Visual Grid */
    .top-posts-grid {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 14px;
      margin-top: 14px;
    }
    .post-card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      overflow: hidden;
      display: flex;
      flex-direction: column;
      box-shadow: var(--shadow);
      transition: transform 0.15s, border-color 0.15s, box-shadow 0.15s;
    }
    .post-card:hover { transform: translateY(-2px); border-color: var(--brand); box-shadow: var(--shadow-md); }
    .post-card.low { border-color: #fecdd3; }
    .post-thumb-lg {
      position: relative;
      aspect-ratio: 4/3;
      background: #f1f5f9;
      overflow: hidden;
      display: flex;
      align-items: center;
      justify-content: center;
    }
    .post-thumb-lg img {
      width: 100%;
      height: 100%;
      object-fit: cover;
      display: block;
    }
    .rank-badge {
      position: absolute;
      top: 10px;
      left: 10px;
      padding: 4px 9px;
      border-radius: 999px;
      font-size: 0.72rem;
      font-weight: 800;
      background: #0f172a;
      color: #ffffff;
      box-shadow: 0 2px 6px rgba(15, 23, 42, 0.28);
    }
    .rank-badge.gold { background: var(--brand); }
    .rank-badge.low { background: #e11d48; }
    .post-body {
      padding: 13px 14px;
      display: flex;
      flex-direction: column;
      gap: 8px;
      flex: 1;
    }
    .post-date {
      font-size: 0.73rem;
      color: var(--muted);
      font-weight: 600;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }
    .post-caption {
      font-size: 0.8rem;
      color: var(--text-body);
      display: -webkit-box;
      -webkit-line-clamp: 3;
      -webkit-box-orient: vertical;
      overflow: hidden;
      min-height: 3.6em;
    }
    .post-stats {
      margin-top: auto;
      padding-top: 8px;
      border-top: 1px solid var(--border);
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 6px;
      text-align: center;
    }
    .post-stats div strong {
      display: block;
      font-size: 0.9rem;
      color: var(--text);
      font-variant-numeric: tabular-nums;
    }
    .post-stats div span {
      font-size: 0.68rem;
      color: var(--dim);
      font-weight: 600;
      text-transform: uppercase;
    }
    .post-cta {
      margin-top: 8px;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
      width: 100%;
      padding: 7px 10px;
      border-radius: 8px;
      background: var(--brand-soft);
      border: 1px solid #bae6fd;
      color: var(--brand-dark);
      font-size: 0.76rem;
      font-weight: 700;
      transition: background 0.15s, color 0.15s;
    }
    .post-card:hover .post-cta {
      background: var(--brand);
      border-color: var(--brand-dark);
      color: #ffffff;
    }
    .link-chip {
      display: inline-flex;
      align-items: center;
      gap: 4px;
      padding: 4px 9px;
      border-radius: 7px;
      background: var(--brand-soft);
      border: 1px solid #bae6fd;
      color: var(--brand-dark) !important;
      font-size: 0.73rem;
      font-weight: 700;
      white-space: nowrap;
      text-decoration: none !important;
    }
    .link-chip:hover {
      background: var(--brand);
      color: #ffffff !important;
    }

    /* Tables */
    .table-wrap {
      overflow-x: auto;
      margin-top: 10px;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 0.81rem;
    }
    th {
      text-align: left;
      padding: 10px 10px;
      font-size: 0.71rem;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--muted);
      background: #f8fafc;
      border-bottom: 1.5px solid var(--border);
      white-space: nowrap;
    }
    td {
      padding: 10px 10px;
      border-bottom: 1px solid var(--border);
      vertical-align: middle;
      color: var(--text-body);
      font-variant-numeric: tabular-nums;
    }
    tr:hover td { background: #f8fafc; }
    th.num, td.num { text-align: right; }
    .cell-post {
      display: flex;
      align-items: center;
      gap: 11px;
      min-width: 230px;
      max-width: 380px;
    }
    .thumb-sm {
      width: 44px;
      height: 44px;
      border-radius: 8px;
      object-fit: cover;
      flex-shrink: 0;
      border: 1px solid var(--border);
      background: #f1f5f9;
    }
    .thumb-fallback {
      width: 44px;
      height: 44px;
      border-radius: 8px;
      flex-shrink: 0;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      font-size: 0.65rem;
      font-weight: 800;
      color: var(--brand-dark);
      background: var(--brand-soft);
      border: 1px solid #bae6fd;
      text-transform: uppercase;
    }
    .thumb-fallback.lg {
      width: 100%;
      height: 100%;
      border-radius: 0;
      font-size: 0.85rem;
    }
    .cap-text {
      display: -webkit-box;
      -webkit-line-clamp: 2;
      -webkit-box-orient: vertical;
      overflow: hidden;
      color: var(--text);
      font-weight: 500;
      font-size: 0.8rem;
    }
    .type-chip {
      display: inline-block;
      padding: 2px 7px;
      border-radius: 6px;
      font-size: 0.69rem;
      font-weight: 700;
      background: #f1f5f9;
      color: #334155;
      border: 1px solid var(--border);
      text-transform: uppercase;
    }
    .type-chip.reel { background: var(--ig-soft); color: #be185d; border-color: #fbcfe8; }
    .type-chip.album { background: var(--brand-soft); color: var(--brand-dark); border-color: #bae6fd; }
    .type-chip.video { background: #ede9fe; color: #6d28d9; border-color: #ddd6fe; }

    /* Story highlight & FB story strip */
    .story-hero {
      display: grid;
      grid-template-columns: 160px 1fr;
      gap: 18px;
      align-items: center;
      background: linear-gradient(135deg, #fdf2f8, #f0f9ff);
      border: 1px solid #fbcfe8;
      border-radius: var(--radius);
      padding: 16px;
      margin-bottom: 16px;
      box-shadow: var(--shadow);
    }
    .story-hero-img {
      width: 160px;
      height: 220px;
      border-radius: 12px;
      overflow: hidden;
      border: 1px solid var(--border-strong);
      background: #f1f5f9;
    }
    .story-hero-img img { width: 100%; height: 100%; object-fit: cover; display: block; }
    .story-strip {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(92px, 1fr));
      gap: 10px;
      margin-top: 12px;
    }
    .story-tile {
      background: var(--bg-elev);
      border: 1px solid var(--border);
      border-radius: 10px;
      overflow: hidden;
      text-align: center;
    }
    .story-tile-media {
      aspect-ratio: 9/14;
      background: #f1f5f9;
      overflow: hidden;
    }
    .story-tile-media img { width: 100%; height: 100%; object-fit: cover; display: block; }
    .story-tile-foot {
      padding: 5px 4px;
      font-size: 0.68rem;
      color: var(--muted);
    }
    .collabs-grid {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 14px;
      margin-top: 12px;
    }
    .collab-card {
      background: linear-gradient(180deg, #f0f9ff 0%, #ffffff 34%);
      border: 1px solid #bae6fd;
      border-radius: var(--radius);
      overflow: hidden;
      display: flex;
      flex-direction: column;
      box-shadow: var(--shadow);
      transition: transform 0.15s, border-color 0.15s;
    }
    .collab-card:hover { transform: translateY(-2px); border-color: var(--brand); }
    .collab-stats {
      margin-top: auto;
      padding-top: 8px;
      border-top: 1px solid var(--border);
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 4px;
      text-align: center;
    }
    .collab-stats div strong { display: block; font-size: 0.84rem; color: var(--text); font-variant-numeric: tabular-nums; }
    .collab-stats div span { font-size: 0.64rem; color: var(--dim); font-weight: 600; text-transform: uppercase; }

    /* Conclusions & Strategy */
    .headline-banner {
      background: linear-gradient(135deg, #f0f9ff, #ecfdf5);
      border: 1px solid #bae6fd;
      border-left: 5px solid var(--brand);
      border-radius: var(--radius);
      padding: 18px 22px;
      margin-bottom: 18px;
    }
    .headline-banner .eyebrow {
      font-size: 0.72rem;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: var(--brand-dark);
      margin-bottom: 4px;
    }
    .headline-banner h3 {
      font-size: 1.12rem;
      font-weight: 800;
      color: var(--text);
      line-height: 1.35;
    }
    .summary-card h4 {
      font-size: 0.93rem;
      font-weight: 700;
      color: var(--text);
      margin-bottom: 8px;
    }
    .summary-card p {
      font-size: 0.83rem;
      color: var(--text-body);
      line-height: 1.55;
    }
    .bullet-list {
      list-style: none;
      display: flex;
      flex-direction: column;
      gap: 10px;
    }
    .bullet-list li {
      font-size: 0.83rem;
      color: var(--text-body);
      padding-left: 16px;
      position: relative;
      line-height: 1.5;
    }
    .bullet-list li::before {
      content: '▸';
      position: absolute;
      left: 0;
      color: var(--brand);
      font-weight: 700;
    }
    .action-card {
      background: var(--bg-elev);
      border: 1px solid var(--border);
      border-radius: var(--radius-sm);
      padding: 15px 16px;
      display: flex;
      flex-direction: column;
      gap: 7px;
    }
    .prio {
      display: inline-block;
      width: fit-content;
      font-size: 0.68rem;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      padding: 2px 8px;
      border-radius: 999px;
    }
    .prio.alta { background: #ffe4e6; color: #be123c; border: 1px solid #fecdd3; }
    .prio.media { background: #e0f2fe; color: #0369a1; border: 1px solid #bae6fd; }
    .action-card h4 { font-size: 0.9rem; font-weight: 700; color: var(--text); }
    .action-card p { font-size: 0.82rem; color: var(--muted); line-height: 1.5; }

    .empty-box {
      padding: 22px;
      text-align: center;
      color: var(--muted);
      font-size: 0.84rem;
      border: 1px dashed var(--border-strong);
      border-radius: var(--radius-sm);
      background: var(--bg-elev);
    }

    /* Footer */
    footer {
      border-top: 1px solid var(--border);
      background: var(--bg-elev);
      padding: 24px 24px;
    }
    .footer-inner {
      max-width: 1380px;
      margin: 0 auto;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
    }
    .footer-agency {
      display: flex;
      align-items: center;
      gap: 12px;
      font-size: 0.82rem;
      font-weight: 600;
      color: var(--muted);
    }
    .footer-agency img { height: 24px; width: auto; display: block; }
    .footer-note { font-size: 0.77rem; color: var(--dim); }

    /* Responsive */
    @media (max-width: 1120px) {
      .kpi-grid-4, .top-posts-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .grid-12, .grid-2, .grid-3, .kpi-grid-3, .collabs-grid { grid-template-columns: 1fr; }
    }
    @media (max-width: 640px) {
      .kpi-grid-4, .top-posts-grid { grid-template-columns: 1fr; }
      .story-hero { grid-template-columns: 1fr; }
      .story-hero-img { width: 100%; height: 220px; }
      .topbar, .sticky-bar, .container { padding-left: 14px; padding-right: 14px; }
    }

    /* Print / PDF Stylesheet */
    @page {
      size: A4 landscape;
      margin: 10mm;
    }
    @media print {
      * {
        -webkit-print-color-adjust: exact !important;
        print-color-adjust: exact !important;
      }
      body {
        background: #ffffff !important;
        color: #0f172a !important;
        font-size: 11px;
      }
      .sticky-bar, .no-print {
        display: none !important;
      }
      .print-meta {
        display: block !important;
      }
      .topbar {
        padding: 8px 0 12px !important;
        border-bottom: 2px solid #cbd5e1 !important;
      }
      .container {
        max-width: 100% !important;
        padding: 14px 0 10px !important;
      }
      section {
        margin-bottom: 22px !important;
        break-before: auto;
      }
      #instagram, #historias, #facebook, #audiencia, #conclusiones {
        page-break-before: always;
        break-before: page;
      }
      .card, .kpi-card, .post-card, .collab-card, .story-hero, .action-card, .headline-banner, .callout, tr {
        break-inside: avoid !important;
        page-break-inside: avoid !important;
        box-shadow: none !important;
      }
      .collabs-grid { grid-template-columns: repeat(3, minmax(0, 1fr)) !important; gap: 10px !important; }
      .kpi-grid-4 { grid-template-columns: repeat(4, minmax(0, 1fr)) !important; gap: 10px !important; }
      .kpi-grid-3 { grid-template-columns: repeat(3, minmax(0, 1fr)) !important; gap: 10px !important; }
      .top-posts-grid { grid-template-columns: repeat(4, minmax(0, 1fr)) !important; gap: 10px !important; }
      .grid-3 { grid-template-columns: repeat(3, minmax(0, 1fr)) !important; gap: 10px !important; }
      .grid-2 { grid-template-columns: repeat(2, minmax(0, 1fr)) !important; gap: 12px !important; }
      .grid-12 { grid-template-columns: 7fr 5fr !important; gap: 12px !important; }
      .chart-box { height: 210px !important; }
      .chart-box.sm { height: 180px !important; }
      footer {
        margin-top: 14px;
        padding: 12px 0 !important;
        background: #ffffff !important;
      }
      a { color: #00669e !important; text-decoration: none !important; }
      .post-cta, .link-chip { color: #00669e !important; background: #e0f2fe !important; border-color: #bae6fd !important; }
    }
  </style>
</head>
<body>

  <header class="topbar">
    <div class="topbar-inner">
      <div class="brand-group">
        <div class="brand-logo-wrap">
          <img src="assets/baslac-logo.png" alt="baslac" />
        </div>
        <div class="brand-title">
          <h1>baslac Latam · Reporte Social Media Orgánico</h1>
          <p>Instagram (@baslac.latinoamerica) &amp; Facebook (@baslaclatam) · Cortes Mensuales Comparativos</p>
        </div>
      </div>
      <div class="header-right">
        <div class="agency-corner-logo" title="Freehub">
          <img src="assets/freehub-logo-color.png" alt="Freehub" />
        </div>
        <div class="status-pills" id="statusPills"></div>
      </div>
    </div>
    <div class="print-meta" id="printMeta">—</div>
  </header>

  <div class="sticky-bar">
    <div class="sticky-inner">
      <div class="controls">
        <div class="ctrl-group">
          <label for="monthSelect">Mes</label>
          <select id="monthSelect"></select>
        </div>
        <div class="ctrl-group">
          <label class="toggle-btn">
            <input type="checkbox" id="compareToggle" checked />
            Comparar vs.
          </label>
          <select id="compareSelect"></select>
        </div>
        <span class="period-badge" id="periodBadge">—</span>
      </div>
      <div class="right-actions">
        <nav class="nav-links">
          <a href="#resumen">Resumen</a>
          <a href="#instagram">Instagram</a>
          <a href="#historias">Historias IG</a>
          <a href="#facebook">Facebook</a>
          <a href="#audiencia">Audiencia</a>
          <a href="#conclusiones">Conclusiones</a>
        </nav>
        <button type="button" class="btn-pdf no-print" id="btnDownloadPdf" title="Guardar este reporte como PDF (A4 horizontal)">
          <svg viewBox="0 0 24 24"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
          Descargar PDF
        </button>
      </div>
    </div>
  </div>

  <main class="container">

    <!-- 1. RESUMEN GLOBAL -->
    <section id="resumen">
      <div class="section-head">
        <div class="section-title">
          <div class="section-badge"></div>
          <div>
            <h2>Panorama General Orgánico (IG + FB)</h2>
            <p class="section-sub" id="resumenSub">Resultados consolidados del ecosistema orgánico baslac Latam</p>
          </div>
        </div>
      </div>
      <div class="kpi-grid-4" id="blendedKpis"></div>
      <div class="card" style="margin-top:16px;">
        <div class="card-title">
          <span>Evolución Intermensual — Visualizaciones e Interacciones (IG + FB)</span>
          <span class="tag" id="monthsCountTag">—</span>
        </div>
        <div class="chart-box sm"><canvas id="chartMonthlyTrend"></canvas></div>
      </div>
    </section>

    <!-- 2. INSTAGRAM ORGÁNICO -->
    <section id="instagram">
      <div class="section-head">
        <div class="section-title">
          <div class="section-badge ig"></div>
          <div>
            <h2>Instagram Orgánico · @baslac.latinoamerica</h2>
            <p class="section-sub">Métricas oficiales Meta Graph API del 1° al último día del mes</p>
          </div>
        </div>
      </div>

      <div class="kpi-grid-4" id="igKpis"></div>
      <div id="igCallout"></div>

      <div class="grid-3" style="margin-top:16px;">
        <div class="card">
          <div class="card-title"><span>Visualizaciones por Tipo de Contenido</span><span class="tag">IG API</span></div>
          <div id="igViewsByType" class="bar-list"></div>
        </div>
        <div class="card">
          <div class="card-title"><span>Seguidores vs. No Seguidores (Vistas)</span><span class="tag">Descubrimiento</span></div>
          <div class="chart-box sm"><canvas id="chartIgFollowType"></canvas></div>
        </div>
        <div class="card">
          <div class="card-title"><span>Desglose de Interacciones</span><span class="tag">Acciones</span></div>
          <div id="igInteractionsBreakdown" class="bar-list"></div>
        </div>
      </div>

      <div class="card" style="margin-top:16px;">
        <div class="card-title">
          <span>Evolución Diaria de Alcance en Instagram</span>
          <span class="tag">Día a día del mes</span>
        </div>
        <div class="chart-box sm"><canvas id="chartIgDaily"></canvas></div>
      </div>

      <div id="igCollabsSection" style="margin-top:22px;"></div>

      <div style="margin-top:22px;">
        <div class="card-title" style="margin-bottom:4px;">
          <span>Top 3 Mejores Publicaciones de Feed &amp; Publicación de Menor Alcance</span>
          <span class="tag">Clic para abrir en Instagram</span>
        </div>
        <div class="top-posts-grid" id="igTopPosts"></div>
      </div>

      <div class="card" style="margin-top:16px;">
        <div class="card-title">
          <span>Ranking Completo de Publicaciones Propias en Instagram</span>
          <span class="tag" id="igPostsCountTag">—</span>
        </div>
        <div class="table-wrap" id="igPostsTable"></div>
      </div>
    </section>

    <!-- 2B. HISTORIAS INSTAGRAM -->
    <section id="historias">
      <div class="section-head">
        <div class="section-title">
          <div class="section-badge ig"></div>
          <div>
            <h2>Historias de Instagram</h2>
            <p class="section-sub">Ranking individual, retención y pieza destacada del período (Metricool CSV + totales API)</p>
          </div>
        </div>
      </div>
      <div id="igStoriesContainer"></div>
    </section>

    <!-- 3. FACEBOOK ORGÁNICO -->
    <section id="facebook">
      <div class="section-head">
        <div class="section-title">
          <div class="section-badge fb"></div>
          <div>
            <h2>Facebook Orgánico · baslac Latam (@baslaclatam)</h2>
            <p class="section-sub">Insights oficiales de Página Latam + ranking individual de publicaciones</p>
          </div>
        </div>
      </div>

      <div class="kpi-grid-3" id="fbKpis"></div>

      <div class="grid-12" style="margin-top:16px;">
        <div class="card">
          <div class="card-title"><span>Evolución Diaria — Visualizaciones y Alcance FB</span><span class="tag">Meta API</span></div>
          <div class="chart-box"><canvas id="chartFbDaily"></canvas></div>
        </div>
        <div class="card">
          <div class="card-title"><span>Curva Diaria de Seguidores FB Latam</span><span class="tag">Exacto por día</span></div>
          <div class="chart-box"><canvas id="chartFbFollowers"></canvas></div>
        </div>
      </div>

      <div class="card" style="margin-top:16px;display:none;" id="fbReelsCard">
        <div class="card-title">
          <span>Reels en Facebook</span>
          <span class="tag" id="fbReelsTag">—</span>
        </div>
        <div class="table-wrap" id="fbReelsTable"></div>
      </div>

      <div class="card" style="margin-top:16px;">
        <div class="card-title">
          <span>Ranking de Publicaciones en Facebook</span>
          <span class="tag" id="fbPostsTag">—</span>
        </div>
        <div class="table-wrap" id="fbPostsTable"></div>
      </div>

      <div class="card" style="margin-top:16px;" id="fbStoriesCard">
        <div class="card-title">
          <span>Historias Publicadas en Facebook</span>
          <span class="tag" id="fbStoriesTag">—</span>
        </div>
        <div id="fbStoriesStrip"></div>
      </div>
    </section>

    <!-- 4. DEMOGRAFÍA LATAM -->
    <section id="audiencia">
      <div class="section-head">
        <div class="section-title">
          <div class="section-badge geo"></div>
          <div>
            <h2>Audiencia &amp; Presencia Latam</h2>
            <p class="section-sub">Distribución demográfica y geográfica oficial en Instagram y Facebook</p>
          </div>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-title"><span>Instagram · Género de Seguidores</span><span class="tag">IG API</span></div>
          <div class="chart-box sm"><canvas id="chartIgGender"></canvas></div>
        </div>
        <div class="card">
          <div class="card-title"><span>Instagram · Rango Etario</span><span class="tag">IG API</span></div>
          <div class="chart-box sm"><canvas id="chartIgAge"></canvas></div>
        </div>
      </div>

      <div class="grid-2" style="margin-top:16px;">
        <div class="card">
          <div class="card-title"><span>Instagram · Top Países y Ciudades</span><span class="tag">Latam</span></div>
          <div class="grid-2" id="igGeoLists"></div>
        </div>
        <div class="card">
          <div class="card-title"><span>Facebook · Top Países y Ciudades</span><span class="tag">Latam</span></div>
          <div class="grid-2" id="fbGeoLists"></div>
        </div>
      </div>
    </section>

    <!-- 5. CONCLUSIONES Y PASOS ESTRATÉGICOS -->
    <section id="conclusiones">
      <div class="section-head">
        <div class="section-title">
          <div class="section-badge strat"></div>
          <div>
            <h2>Conclusiones Ejecutivas &amp; Pasos Estratégicos</h2>
            <p class="section-sub">Lectura cualitativa y plan de acción del mes seleccionado</p>
          </div>
        </div>
      </div>
      <div id="notesContainer"></div>
    </section>

  </main>

  <footer>
    <div class="footer-inner">
      <div class="footer-agency">
        <span>Desarrollado por</span>
        <img src="assets/freehub-logo-color.png" alt="Freehub" />
      </div>
      <div class="footer-note" id="footerNote">Datos 100% orgánicos · Fuente: Meta Graph API + Metricool CSV</div>
    </div>
  </footer>

  <script>
    const DATA = __DASHBOARD_JSON__;

    const MONTH_NAMES = {
      '01': 'Enero', '02': 'Febrero', '03': 'Marzo', '04': 'Abril',
      '05': 'Mayo', '06': 'Junio', '07': 'Julio', '08': 'Agosto',
      '09': 'Septiembre', '10': 'Octubre', '11': 'Noviembre', '12': 'Diciembre'
    };

    const COUNTRY_NAMES = {
      AR: 'Argentina', CO: 'Colombia', PE: 'Perú', MX: 'México', VE: 'Venezuela',
      CL: 'Chile', BR: 'Brasil', EC: 'Ecuador', UY: 'Uruguay', PY: 'Paraguay',
      BO: 'Bolivia', US: 'Estados Unidos', ES: 'España', CR: 'Costa Rica',
      PA: 'Panamá', GT: 'Guatemala', HN: 'Honduras', DO: 'Rep. Dominicana',
      SV: 'El Salvador', NI: 'Nicaragua', CU: 'Cuba', PR: 'Puerto Rico',
      CA: 'Canadá', IT: 'Italia', PT: 'Portugal', DE: 'Alemania', FR: 'Francia',
      GB: 'Reino Unido', VN: 'Vietnam', EG: 'Egipto'
    };

    const PRODUCT_LABELS = {
      REEL: 'Reels (incl. compartidos / colab)',
      STORY: 'Historias',
      POST: 'Publicaciones estáticas',
      CAROUSEL_CONTAINER: 'Carruseles',
      AD: 'Otros / Promocionados'
    };

    const AXIS_TEXT = '#475569';
    const GRID_COLOR = 'rgba(15, 23, 42, 0.08)';
    const LEGEND_COLOR = '#1e293b';

    const charts = {};

    function fmtMonth(m) {
      if (!m) return '—';
      const [y, mm] = m.split('-');
      return `${MONTH_NAMES[mm] || mm} ${y}`;
    }

    function fmtNum(v, decimals = 0) {
      if (v === null || v === undefined || Number.isNaN(Number(v))) return 'N/D';
      return Number(v).toLocaleString('es-AR', {
        minimumFractionDigits: decimals,
        maximumFractionDigits: decimals
      });
    }

    function fmtPct(v, decimals = 2) {
      if (v === null || v === undefined || Number.isNaN(Number(v))) return 'N/D';
      return `${Number(v).toLocaleString('es-AR', { minimumFractionDigits: decimals, maximumFractionDigits: decimals })}%`;
    }

    function fmtSigned(v) {
      if (v === null || v === undefined) return 'N/D';
      const n = Number(v);
      return (n > 0 ? '+' : '') + fmtNum(n);
    }

    function esc(s) {
      return String(s || '').replace(/[&<>"']/g, c => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
      }[c]));
    }

    function deltaBadge(curr, prev) {
      if (curr === null || curr === undefined || prev === null || prev === undefined) return '';
      const c = Number(curr), p = Number(prev);
      if (!Number.isFinite(c) || !Number.isFinite(p) || p === 0) return '';
      const pct = ((c - p) / Math.abs(p)) * 100;
      const cls = pct > 0.4 ? 'up' : (pct < -0.4 ? 'down' : 'flat');
      const arrow = pct > 0.4 ? '▲' : (pct < -0.4 ? '▼' : '•');
      return `<span class="delta ${cls}" title="vs. ${fmtNum(p)}">${arrow} ${pct > 0 ? '+' : ''}${pct.toLocaleString('es-AR', { maximumFractionDigits: 1 })}%</span>`;
    }

    function thumbHtml(src, fallbackLabel, cls = 'thumb-sm') {
      const fbCls = cls === 'lg' ? 'thumb-fallback lg' : 'thumb-fallback';
      const safeLabel = esc((fallbackLabel || 'IMG').slice(0, 5));
      if (!src) return `<div class="${fbCls}">${safeLabel}</div>`;
      const imgCls = cls === 'lg' ? '' : cls;
      return `<img src="${esc(src)}" class="${imgCls}" alt="" loading="lazy" onerror="this.outerHTML='<div class=\\'${fbCls}\\'>${safeLabel}</div>'" />`;
    }

    function destroyChart(id) {
      if (charts[id]) {
        charts[id].destroy();
        delete charts[id];
      }
    }

    function renderBarList(elId, items, fillClass = '') {
      const el = document.getElementById(elId);
      if (!items || !items.length) {
        el.innerHTML = `<div class="empty-box">Métricas en consolidación para este período.</div>`;
        return;
      }
      const total = items.reduce((a, b) => a + (Number(b.value) || 0), 0) || 1;
      const maxVal = Math.max(...items.map(i => Number(i.value) || 0), 1);
      el.innerHTML = items.map(it => {
        const pctShare = ((it.value / total) * 100).toLocaleString('es-AR', { maximumFractionDigits: 1 });
        const width = Math.max(2, (it.value / maxVal) * 100);
        return `
          <div class="bar-row">
            <div class="bar-meta">
              <span class="bar-name">${esc(it.label)}</span>
              <span class="bar-num">${fmtNum(it.value)} <span style="color:var(--dim);font-weight:500;">(${pctShare}%)</span></span>
            </div>
            <div class="bar-track"><div class="bar-fill ${fillClass}" style="width:${width.toFixed(1)}%"></div></div>
          </div>`;
      }).join('');
    }

    function kpiCard(label, valueStr, metaStr, deltaHtml = '', accent = '') {
      return `
        <div class="kpi-card ${accent}">
          <div class="kpi-label">${label}</div>
          <div class="kpi-val-row">
            <div class="kpi-value">${valueStr}</div>
            ${deltaHtml}
          </div>
          <div class="kpi-meta">${metaStr}</div>
        </div>`;
    }

    function renderMonthlyTrend() {
      const keys = DATA.month_keys;
      document.getElementById('monthsCountTag').textContent = `${keys.length} ${keys.length === 1 ? 'mes cargado' : 'meses cargados'}`;
      destroyChart('trend');
      const labels = keys.map(fmtMonth);
      const igViews = keys.map(k => DATA.months[k].instagram.summary.views || 0);
      const fbViews = keys.map(k => DATA.months[k].facebook.summary.views || 0);
      const totInter = keys.map(k => (DATA.months[k].instagram.summary.total_interactions || 0) + (DATA.months[k].facebook.summary.engagements || 0));

      charts.trend = new Chart(document.getElementById('chartMonthlyTrend'), {
        type: 'bar',
        data: {
          labels,
          datasets: [
            { label: 'Vistas Instagram', data: igViews, backgroundColor: 'rgba(214, 41, 118, 0.85)', borderRadius: 6, yAxisID: 'y' },
            { label: 'Vistas Facebook', data: fbViews, backgroundColor: 'rgba(24, 119, 242, 0.85)', borderRadius: 6, yAxisID: 'y' },
            { label: 'Interacciones Totales', data: totInter, type: 'line', borderColor: '#0089cf', backgroundColor: '#0089cf', tension: 0.3, borderWidth: 3, pointRadius: 5, yAxisID: 'y1' }
          ]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          interaction: { mode: 'index', intersect: false },
          plugins: { legend: { labels: { color: LEGEND_COLOR, font: { size: 11, weight: '600' } } } },
          scales: {
            x: { ticks: { color: AXIS_TEXT }, grid: { color: 'rgba(15,23,42,0.04)' } },
            y: { position: 'left', ticks: { color: AXIS_TEXT }, grid: { color: GRID_COLOR }, title: { display: true, text: 'Visualizaciones', color: AXIS_TEXT, font: { size: 11, weight: '600' } } },
            y1: { position: 'right', ticks: { color: '#00669e' }, grid: { drawOnChartArea: false }, title: { display: true, text: 'Interacciones', color: '#00669e', font: { size: 11, weight: '600' } } }
          }
        }
      });
    }

    function renderDashboard() {
      const mKey = document.getElementById('monthSelect').value;
      const cmpEnabled = document.getElementById('compareToggle').checked;
      const cKey = cmpEnabled ? document.getElementById('compareSelect').value : null;

      const cur = DATA.months[mKey];
      const prev = (cKey && cKey !== mKey) ? DATA.months[cKey] : null;
      const ig = cur.instagram;
      const fb = cur.facebook;
      const mc = cur.metricool || {};
      const pIg = prev ? prev.instagram : null;
      const pFb = prev ? prev.facebook : null;

      const periodTxt = `${fmtMonth(mKey)} (${cur.start_date} al ${cur.end_date})` + (prev ? `  ·  Comparado contra ${fmtMonth(cKey)}` : '');
      document.getElementById('periodBadge').textContent =
        `${cur.start_date} al ${cur.end_date}` + (prev ? `  vs.  ${fmtMonth(cKey)}` : '');
      document.getElementById('printMeta').textContent = `Período del reporte: ${periodTxt}`;

      const hasCsv = (mc.imported_files || []).length > 0;
      document.getElementById('statusPills').innerHTML = `
        <span class="pill ok"><span class="dot"></span>IG Orgánico (API)</span>
        <span class="pill ok"><span class="dot"></span>FB Orgánico (API)</span>
        <span class="pill ${hasCsv ? 'ok' : 'partial'}"><span class="dot"></span>${hasCsv ? 'Cobertura extendida (' + mc.imported_files.length + ' fuentes)' : 'Cobertura oficial Meta API'}</span>
      `;

      // 1. BLENDED KPIs
      const curViews = (ig.summary.views || 0) + (fb.summary.views || 0);
      const prevViews = prev ? ((pIg.summary.views || 0) + (pFb.summary.views || 0)) : null;

      const curInter = (ig.summary.total_interactions || 0) + (fb.summary.engagements || 0);
      const prevInter = prev ? ((pIg.summary.total_interactions || 0) + (pFb.summary.engagements || 0)) : null;

      const igFolDisplay = (mc.ig_followers_override && mc.ig_followers_override.followers_end) || ig.account.followers_snapshot_live;
      const fbFolDisplay = fb.summary.followers_end || 0;
      const commTotal = (igFolDisplay || 0) + fbFolDisplay;

      const netTotal = (ig.summary.net_followers || 0) + (fb.summary.followers_net || 0);
      const prevNetTotal = prev ? ((pIg.summary.net_followers || 0) + (pFb.summary.followers_net || 0)) : null;

      document.getElementById('resumenSub').textContent = `Período analizado: ${periodTxt}`;

      document.getElementById('blendedKpis').innerHTML = [
        kpiCard('Visualizaciones Totales (IG + FB)', fmtNum(curViews), `IG: ${fmtNum(ig.summary.views)} · FB: ${fmtNum(fb.summary.views)}`, deltaBadge(curViews, prevViews)),
        kpiCard('Interacciones Totales (IG + FB)', fmtNum(curInter), `IG: ${fmtNum(ig.summary.total_interactions)} · FB: ${fmtNum(fb.summary.engagements)}`, deltaBadge(curInter, prevInter)),
        kpiCard('Comunidad Latam Activa', fmtNum(commTotal), `IG: ${fmtNum(igFolDisplay)} · FB Latam: ${fmtNum(fbFolDisplay)}`, ''),
        kpiCard('Crecimiento Neto del Mes', fmtSigned(netTotal), `IG: ${fmtSigned(ig.summary.net_followers)} · FB: ${fmtSigned(fb.summary.followers_net)}`, deltaBadge(netTotal, prevNetTotal))
      ].join('');

      // 2. INSTAGRAM KPIs
      const igStoriesCount = (mc.ig_stories || []).length;
      const igCollabs = mc.ig_collabs || [];
      const feedOnlyCount = Math.max(0, (ig.summary.posts_count || 0) - (ig.summary.reels_count || 0));
      const ownReelsCount = ig.summary.reels_count || 0;
      const collabViewsSum = igCollabs.reduce((a, b) => a + (b.views || 0), 0);
      const reelsParts = [];
      if (ownReelsCount > 0) reelsParts.push(`${ownReelsCount} Reels`);
      if (igCollabs.length > 0) reelsParts.push(`${igCollabs.length} Reels Collab`);
      const volumeDetail = [
        `${feedOnlyCount} feed`,
        ...reelsParts,
        igStoriesCount > 0 ? `${igStoriesCount} historias` : 'Historias API'
      ].join(' · ');
      document.getElementById('igKpis').innerHTML = [
        kpiCard('Visualizaciones IG', fmtNum(ig.summary.views), `No seguidores: ${fmtNum((ig.breakdowns.views_by_follow || {}).NON_FOLLOWER || 0)}`, deltaBadge(ig.summary.views, pIg && pIg.summary.views), 'ig'),
        kpiCard('Interacciones Totales', fmtNum(ig.summary.total_interactions), `Likes ${fmtNum(ig.summary.likes)} · Guard. ${fmtNum(ig.summary.saves)} · Comp. ${fmtNum(ig.summary.shares)}`, deltaBadge(ig.summary.total_interactions, pIg && pIg.summary.total_interactions), 'ig'),
        kpiCard('Cuentas con Interacción', fmtNum(ig.summary.accounts_engaged), `Usuarios únicos que interactuaron`, deltaBadge(ig.summary.accounts_engaged, pIg && pIg.summary.accounts_engaged), 'ig'),
        kpiCard('Crecimiento Neto Seguidores', fmtSigned(ig.summary.net_followers), `Altas: +${fmtNum(ig.summary.new_followers)} · Bajas: -${fmtNum(ig.summary.unfollows)}`, deltaBadge(ig.summary.net_followers, pIg && pIg.summary.net_followers), 'ig'),
        kpiCard('Alcance Contenido Feed', fmtNum(ig.summary.reach), `Promedio diario: ${fmtNum(ig.summary.avg_daily_reach, 1)} cuentas/día`, deltaBadge(ig.summary.reach, pIg && pIg.summary.reach), 'ig'),
        kpiCard('Visitas al Perfil', fmtNum(ig.summary.profile_views), `Tráfico orgánico hacia el perfil de marca`, deltaBadge(ig.summary.profile_views, pIg && pIg.summary.profile_views), 'ig'),
        kpiCard('Engagement Feed', fmtPct(ig.summary.engagement_rate_posts), ig.summary.engagement_rate_reels !== null ? `Engagement Reels: ${fmtPct(ig.summary.engagement_rate_reels)}` : (igCollabs.length ? `${igCollabs.length} Reels Collab · ${fmtNum(collabViewsSum)} vistas acum.` : 'Rendimiento de publicaciones del mes'), deltaBadge(ig.summary.engagement_rate_posts, pIg && pIg.summary.engagement_rate_posts), 'ig'),
        kpiCard('Piezas Activas del Mes', `${ig.summary.posts_count + igCollabs.length} piezas`, volumeDetail, '', 'ig')
      ].join('');

      const reelViews = (ig.breakdowns.views_by_type || {}).REEL || 0;
      const calloutEl = document.getElementById('igCallout');
      if (igCollabs.length > 0 || reelViews > 5000) {
        calloutEl.innerHTML = `
          <div class="callout">
            <div>🚀</div>
            <div>
              <strong>Impulso de Reels en Colaboración (Collabs) en ${fmtMonth(mKey)}:</strong>
              Los <strong>Reels en colaboración</strong> impulsaron masivamente el alcance orgánico de la cuenta: el formato Reels concentró <strong>${fmtNum(reelViews)} visualizaciones en cuenta</strong> y <strong>${fmtNum((ig.breakdowns.interactions_by_type || {}).REEL || 0)} interacciones</strong>${igCollabs.length ? `, con <strong>${igCollabs.length} Reels Collab</strong> que superan las <strong>${fmtNum(collabViewsSum)} vistas acumuladas</strong>` : ''}, traccionando <strong>${fmtNum((ig.breakdowns.views_by_follow || {}).NON_FOLLOWER || 0)} vistas de No Seguidores</strong>.
            </div>
          </div>`;
      } else {
        calloutEl.innerHTML = '';
      }

      // Render IG Collabs Section
      const collabsEl = document.getElementById('igCollabsSection');
      if (igCollabs.length) {
        collabsEl.innerHTML = `
          <div class="card-title" style="margin-bottom:4px;">
            <span>Reels en Colaboración (Collabs) Destacados del Mes</span>
            <span class="tag">${igCollabs.length} Collabs · ${fmtNum(collabViewsSum)} visualizaciones acumuladas</span>
          </div>
          <div class="collabs-grid">
            ${igCollabs.map((c, idx) => `
              <a href="${esc(c.permalink)}" target="_blank" rel="noopener" class="collab-card" style="text-decoration:none;">
                <div class="post-thumb-lg">
                  ${thumbHtml(c.thumb, 'REEL', 'lg')}
                  <span class="rank-badge gold">COLLAB #${idx + 1} · @${esc(c.username)}</span>
                </div>
                <div class="post-body">
                  <div class="post-date">
                    <span>${esc((c.date || '').slice(0, 10))}</span>
                    <span class="type-chip reel">${esc(c.type || 'REEL')}</span>
                  </div>
                  <div class="post-caption">${esc(c.caption || 'Reel en colaboración')}</div>
                  <div class="collab-stats">
                    <div><strong>${fmtNum(c.views)}</strong><span>Vistas</span></div>
                    <div><strong>${fmtNum(c.likes)}</strong><span>Likes</span></div>
                    <div><strong>${fmtNum(c.saves)}</strong><span>Guard.</span></div>
                    <div><strong>${fmtNum(c.shares)}</strong><span>Comp.</span></div>
                  </div>
                  <div class="post-cta">Ver Reel en Instagram ↗</div>
                </div>
              </a>`).join('')}
          </div>`;
      } else {
        collabsEl.innerHTML = '';
      }

      const vbt = ig.breakdowns.views_by_type || {};
      const typeItems = Object.entries(vbt)
        .filter(([k, v]) => v > 0 && k !== 'AD')
        .map(([k, v]) => ({ label: PRODUCT_LABELS[k] || k, value: v }))
        .sort((a, b) => b.value - a.value);
      renderBarList('igViewsByType', typeItems, 'ig');

      const vbf = ig.breakdowns.views_by_follow || {};
      destroyChart('igFollowType');
      charts.igFollowType = new Chart(document.getElementById('chartIgFollowType'), {
        type: 'doughnut',
        data: {
          labels: ['No Seguidores', 'Seguidores'],
          datasets: [{
            data: [vbf.NON_FOLLOWER || 0, vbf.FOLLOWER || 0],
            backgroundColor: ['#0089cf', '#d62976'],
            borderColor: '#ffffff',
            borderWidth: 3
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          cutout: '64%',
          plugins: {
            legend: { position: 'bottom', labels: { color: LEGEND_COLOR, font: { size: 12, weight: '600' }, padding: 14 } }
          }
        }
      });

      renderBarList('igInteractionsBreakdown', [
        { label: 'Me gusta (Likes)', value: ig.summary.likes || 0 },
        { label: 'Guardados', value: ig.summary.saves || 0 },
        { label: 'Compartidos', value: ig.summary.shares || 0 },
        { label: 'Comentarios', value: ig.summary.comments || 0 }
      ].sort((a, b) => b.value - a.value), 'em');

      destroyChart('igDaily');
      charts.igDaily = new Chart(document.getElementById('chartIgDaily'), {
        type: 'line',
        data: {
          labels: (ig.daily_reach || []).map(d => d.date.slice(5)),
          datasets: [{
            label: 'Alcance diario (cuentas)',
            data: (ig.daily_reach || []).map(d => d.value),
            borderColor: '#d62976',
            backgroundColor: 'rgba(214, 41, 118, 0.12)',
            fill: true,
            tension: 0.32,
            borderWidth: 2.5,
            pointRadius: 3
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { display: false } },
          scales: {
            x: { ticks: { color: AXIS_TEXT, maxRotation: 0 }, grid: { color: 'rgba(15,23,42,0.04)' } },
            y: { ticks: { color: AXIS_TEXT }, grid: { color: GRID_COLOR } }
          }
        }
      });

      const posts = ig.posts || [];
      const top3 = posts.slice(0, 3);
      const lowest = posts.length >= 4 ? posts[posts.length - 1] : null;
      const showcase = top3.map((p, i) => ({ post: p, badge: `TOP #${i + 1}`, cls: i === 0 ? 'gold' : '', low: false }));
      if (lowest) showcase.push({ post: lowest, badge: 'MENOR ALCANCE', cls: 'low', low: true });

      document.getElementById('igTopPosts').innerHTML = showcase.length ? showcase.map(s => {
        const p = s.post;
        return `
          <a href="${esc(p.permalink)}" target="_blank" rel="noopener" class="post-card ${s.low ? 'low' : ''}" style="text-decoration:none;">
            <div class="post-thumb-lg">
              ${thumbHtml(p.thumb, p.media_type, 'lg')}
              <span class="rank-badge ${s.cls}">${s.badge}</span>
            </div>
            <div class="post-body">
              <div class="post-date">
                <span>${esc(p.date)}</span>
                <span class="type-chip ${p.product_type === 'REELS' ? 'reel' : (p.media_type === 'CAROUSEL_ALBUM' ? 'album' : '')}">${esc(p.product_type === 'REELS' ? 'REEL' : p.media_type.replace('_ALBUM',''))}</span>
              </div>
              <div class="post-caption">${esc(p.caption || 'Publicación en Instagram')}</div>
              <div class="post-stats">
                <div><strong>${fmtNum(p.views)}</strong><span>Vistas</span></div>
                <div><strong>${fmtNum(p.reach)}</strong><span>Alcance</span></div>
                <div><strong>${fmtPct(p.engagement_rate, 1)}</strong><span>Eng.</span></div>
              </div>
              <div class="post-cta">Ver publicación en Instagram ↗</div>
            </div>
          </a>`;
      }).join('') : `<div class="empty-box" style="grid-column:1/-1;">La actividad de ${fmtMonth(mKey)} se concentró en formatos colaborativos e Historias.</div>`;

      document.getElementById('igPostsCountTag').textContent = `${posts.length} publicaciones`;
      document.getElementById('igPostsTable').innerHTML = posts.length ? `
        <table>
          <thead>
            <tr>
              <th>Publicación</th>
              <th>Formato</th>
              <th>Fecha</th>
              <th class="num">Vistas</th>
              <th class="num">Alcance</th>
              <th class="num">Likes</th>
              <th class="num">Com.</th>
              <th class="num">Guard.</th>
              <th class="num">Comp.</th>
              <th class="num">Interacc.</th>
              <th class="num">Eng. %</th>
              <th>Enlace</th>
            </tr>
          </thead>
          <tbody>
            ${posts.map(p => `
              <tr>
                <td>
                  <a href="${esc(p.permalink)}" target="_blank" rel="noopener" class="cell-post" style="text-decoration:none;">
                    ${thumbHtml(p.thumb, p.media_type)}
                    <div class="cap-text">${esc(p.caption || 'Publicación visual')}</div>
                  </a>
                </td>
                <td><span class="type-chip ${p.product_type === 'REELS' ? 'reel' : (p.media_type === 'CAROUSEL_ALBUM' ? 'album' : '')}">${esc(p.product_type === 'REELS' ? 'Reel' : p.media_type.replace('_ALBUM',''))}</span></td>
                <td style="white-space:nowrap;color:var(--muted);">${esc(p.date)}</td>
                <td class="num"><strong>${fmtNum(p.views)}</strong></td>
                <td class="num">${fmtNum(p.reach)}</td>
                <td class="num">${fmtNum(p.likes)}</td>
                <td class="num">${fmtNum(p.comments)}</td>
                <td class="num">${fmtNum(p.saves)}</td>
                <td class="num">${fmtNum(p.shares)}</td>
                <td class="num"><strong>${fmtNum(p.interactions)}</strong></td>
                <td class="num" style="color:var(--brand-dark);font-weight:700;">${fmtPct(p.engagement_rate)}</td>
                <td>${p.permalink ? `<a href="${esc(p.permalink)}" target="_blank" rel="noopener" class="link-chip">Ver ↗</a>` : '—'}</td>
              </tr>`).join('')}
          </tbody>
        </table>` : `<div class="empty-box">Actividad de ${fmtMonth(mKey)} concentrada en Reels colaborativos e Historias.</div>`;

      // 2B. IG STORIES
      const stories = mc.ig_stories || [];
      const stContainer = document.getElementById('igStoriesContainer');
      if (stories.length) {
        const stReach = stories.reduce((a, b) => a + (b.reach || 0), 0);
        const stImpr = stories.reduce((a, b) => a + (b.impressions || 0), 0);
        const stReplies = stories.reduce((a, b) => a + (b.replies || 0), 0);
        const avgRet = stories.reduce((a, b) => a + (b.retention_pct || 0), 0) / stories.length;
        const bestSt = stories[0];

        stContainer.innerHTML = `
          <div class="kpi-grid-4" style="margin-bottom:16px;">
            ${kpiCard('Historias Publicadas', fmtNum(stories.length), 'Archivo Metricool CSV del mes', '', 'ig')}
            ${kpiCard('Impresiones en Historias', fmtNum(stImpr), `Total API historias (incl. reposts): ${fmtNum((ig.breakdowns.views_by_type || {}).STORY || 0)}`, '', 'ig')}
            ${kpiCard('Retención Promedio', fmtPct(avgRet, 1), 'Usuarios que completaron la visualización de la historia', '', 'ig')}
            ${kpiCard('Respuestas Recibidas', fmtNum(stReplies), `Alcance acumulado CSV: ${fmtNum(stReach)}`, '', 'ig')}
          </div>

          <div class="story-hero">
            <div class="story-hero-img">${thumbHtml(bestSt.thumb, bestSt.type, 'lg')}</div>
            <div>
              <span class="type-chip reel" style="margin-bottom:8px;">★ Historia con Mayor Alcance del Mes</span>
              <h3 style="font-size:1.1rem;margin-bottom:6px;color:var(--text);">${esc(bestSt.caption)}</h3>
              <p style="font-size:0.82rem;color:var(--muted);margin-bottom:14px;">Publicada el ${esc(bestSt.date)} · Formato ${esc(bestSt.type)}</p>
              <div class="kpi-grid-4">
                <div class="card" style="padding:10px 12px;"><div class="kpi-label">Alcance</div><div style="font-size:1.25rem;font-weight:800;color:var(--text);">${fmtNum(bestSt.reach)}</div></div>
                <div class="card" style="padding:10px 12px;"><div class="kpi-label">Impresiones</div><div style="font-size:1.25rem;font-weight:800;color:var(--text);">${fmtNum(bestSt.impressions)}</div></div>
                <div class="card" style="padding:10px 12px;"><div class="kpi-label">Retención</div><div style="font-size:1.25rem;font-weight:800;color:var(--pos);">${fmtPct(bestSt.retention_pct, 1)}</div></div>
                <div class="card" style="padding:10px 12px;"><div class="kpi-label">Toques atrás</div><div style="font-size:1.25rem;font-weight:800;color:var(--text);">${fmtNum(bestSt.taps_back)}</div></div>
              </div>
            </div>
          </div>

          <div class="card">
            <div class="card-title"><span>Ranking Completo de Historias de Instagram</span><span class="tag">${stories.length} historias</span></div>
            <div class="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>#</th>
                    <th>Historia</th>
                    <th>Tipo</th>
                    <th>Fecha</th>
                    <th class="num">Alcance</th>
                    <th class="num">Impresiones</th>
                    <th class="num">Retención</th>
                    <th class="num">Respuestas</th>
                    <th class="num">Atrás</th>
                    <th class="num">Adelante</th>
                    <th class="num">Salidas</th>
                  </tr>
                </thead>
                <tbody>
                  ${stories.map((st, idx) => `
                    <tr>
                      <td style="color:var(--dim);font-weight:700;">${idx + 1}</td>
                      <td>
                        <div class="cell-post" style="min-width:190px;">
                          ${thumbHtml(st.thumb, st.type)}
                          <div class="cap-text">${esc(st.caption)}</div>
                        </div>
                      </td>
                      <td><span class="type-chip ${st.type === 'VIDEO' ? 'video' : ''}">${esc(st.type)}</span></td>
                      <td style="white-space:nowrap;color:var(--muted);">${esc(st.date)}</td>
                      <td class="num"><strong>${fmtNum(st.reach)}</strong></td>
                      <td class="num">${fmtNum(st.impressions)}</td>
                      <td class="num" style="color:${(st.retention_pct || 0) >= 85 ? 'var(--pos)' : 'var(--warn)'};font-weight:700;">${fmtPct(st.retention_pct, 1)}</td>
                      <td class="num">${fmtNum(st.replies)}</td>
                      <td class="num">${fmtNum(st.taps_back)}</td>
                      <td class="num">${fmtNum(st.taps_forward)}</td>
                      <td class="num">${fmtNum(st.exits)}</td>
                    </tr>`).join('')}
                </tbody>
              </table>
            </div>
          </div>`;
      } else {
        stContainer.innerHTML = `
          <div class="card">
            <div class="empty-box">
              <strong>Resumen consolidado de Historias de ${fmtMonth(mKey)} (Meta Graph API):</strong><br/>
              <strong>${fmtNum((ig.breakdowns.views_by_type || {}).STORY || 0)} visualizaciones</strong> ·
              <strong>${fmtNum((ig.breakdowns.reach_by_type || {}).STORY || 0)} alcance</strong> ·
              <strong>${fmtNum((ig.breakdowns.interactions_by_type || {}).STORY || 0)} interacciones</strong>.<br/>
              <span style="font-size:0.78rem;color:var(--dim);">El ranking pieza por pieza está disponible en los períodos con archivo extendido de Historias.</span>
            </div>
          </div>`;
      }

      // 3. FACEBOOK KPIs
      document.getElementById('fbKpis').innerHTML = [
        kpiCard('Seguidores FB Latam (Cierre)', fmtNum(fb.summary.followers_end), `Inicio: ${fmtNum(fb.summary.followers_start)} · Neto: ${fmtSigned(fb.summary.followers_net)} (+${fmtNum(fb.summary.new_followers)} / -${fmtNum(fb.summary.unfollows)})`, deltaBadge(fb.summary.followers_end, pFb && pFb.summary.followers_end), 'fb'),
        kpiCard('Visualizaciones FB', fmtNum(fb.summary.views), `Total visualizaciones orgánicas del mes`, deltaBadge(fb.summary.views, pFb && pFb.summary.views), 'fb'),
        kpiCard('Alcance Diario Promedio', fmtNum(fb.summary.avg_daily_reach, 1), `Suma diaria de espectadores únicos: ${fmtNum(fb.summary.daily_reach_sum)}`, deltaBadge(fb.summary.avg_daily_reach, pFb && pFb.summary.avg_daily_reach), 'fb'),
        kpiCard('Interacciones Totales FB', fmtNum(fb.summary.engagements), `Post engagements consolidados del mes`, deltaBadge(fb.summary.engagements, pFb && pFb.summary.engagements), 'fb'),
        kpiCard('Reacciones Totales', fmtNum(fb.summary.reactions), Object.entries(fb.summary.reactions_by_type || {}).map(([k, v]) => `${k}: ${v}`).join(' · ') || 'Reacciones orgánicas', deltaBadge(fb.summary.reactions, pFb && pFb.summary.reactions), 'fb'),
        kpiCard('Visitas a la Página', fmtNum(fb.summary.page_views), `Tráfico directo al perfil de Facebook`, deltaBadge(fb.summary.page_views, pFb && pFb.summary.page_views), 'fb')
      ].join('');

      const fbDaily = fb.daily || [];
      destroyChart('fbDaily');
      charts.fbDaily = new Chart(document.getElementById('chartFbDaily'), {
        type: 'bar',
        data: {
          labels: fbDaily.map(d => d.date.slice(5)),
          datasets: [
            { label: 'Visualizaciones', data: fbDaily.map(d => d.views || 0), backgroundColor: 'rgba(24, 119, 242, 0.78)', borderRadius: 4, yAxisID: 'y' },
            { label: 'Alcance único', data: fbDaily.map(d => d.reach || 0), type: 'line', borderColor: '#0089cf', backgroundColor: '#0089cf', tension: 0.3, borderWidth: 2.5, pointRadius: 2.5, yAxisID: 'y' }
          ]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          interaction: { mode: 'index', intersect: false },
          plugins: { legend: { labels: { color: LEGEND_COLOR, font: { size: 11, weight: '600' } } } },
          scales: {
            x: { ticks: { color: AXIS_TEXT }, grid: { color: 'rgba(15,23,42,0.04)' } },
            y: { ticks: { color: AXIS_TEXT }, grid: { color: GRID_COLOR } }
          }
        }
      });

      destroyChart('fbFollowers');
      charts.fbFollowers = new Chart(document.getElementById('chartFbFollowers'), {
        type: 'line',
        data: {
          labels: fbDaily.map(d => d.date.slice(5)),
          datasets: [{
            label: 'Seguidores FB Latam',
            data: fbDaily.map(d => d.followers || null),
            borderColor: '#059669',
            backgroundColor: 'rgba(5, 150, 105, 0.12)',
            fill: true,
            tension: 0.25,
            borderWidth: 2.5,
            pointRadius: 2
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { display: false } },
          scales: {
            x: { ticks: { color: AXIS_TEXT }, grid: { color: 'rgba(15,23,42,0.04)' } },
            y: { ticks: { color: AXIS_TEXT }, grid: { color: GRID_COLOR } }
          }
        }
      });

      const fbReels = mc.fb_reels || [];
      const fbReelsCard = document.getElementById('fbReelsCard');
      if (fbReels.length) {
        fbReelsCard.style.display = 'block';
        document.getElementById('fbReelsTag').textContent = `${fbReels.length} Reels`;
        document.getElementById('fbReelsTable').innerHTML = `
          <table>
            <thead><tr><th>Reel</th><th>Fecha</th><th class="num">Vistas</th><th class="num">Likes</th><th class="num">Com.</th><th class="num">Tiempo prom.</th><th>Enlace</th></tr></thead>
            <tbody>
              ${fbReels.map(r => `
                <tr>
                  <td><a href="${esc(r.permalink)}" target="_blank" rel="noopener" class="cell-post" style="text-decoration:none;">${thumbHtml(r.thumb, 'REEL')}<div class="cap-text">${esc(r.caption || 'Facebook Reel')}</div></a></td>
                  <td style="white-space:nowrap;color:var(--muted);">${esc((r.date || '').slice(0, 10))}</td>
                  <td class="num"><strong>${fmtNum(r.views)}</strong></td>
                  <td class="num">${fmtNum(r.likes)}</td>
                  <td class="num">${fmtNum(r.comments)}</td>
                  <td class="num" style="color:var(--brand-dark);font-weight:700;">${r.avg_watch_sec !== null ? fmtNum(r.avg_watch_sec, 1) + 's' : '—'}</td>
                  <td>${r.permalink ? `<a href="${esc(r.permalink)}" target="_blank" rel="noopener" class="link-chip">Ver ↗</a>` : '—'}</td>
                </tr>`).join('')}
            </tbody>
          </table>`;
      } else {
        fbReelsCard.style.display = 'none';
      }

      const fbPosts = (mc.fb_posts && mc.fb_posts.length) ? mc.fb_posts : (fb.posts_api || []);
      document.getElementById('fbPostsTag').textContent = fbPosts.length ? `${fbPosts.length} publicaciones` : 'Resumen global de página (Meta API)';
      document.getElementById('fbPostsTable').innerHTML = fbPosts.length ? `
        <table>
          <thead>
            <tr>
              <th>Publicación</th>
              <th>Tipo</th>
              <th>Fecha</th>
              <th class="num">Vistas</th>
              <th class="num">Alcance</th>
              <th class="num">Reacciones</th>
              <th class="num">Com.</th>
              <th class="num">Comp.</th>
              <th class="num">Clics</th>
              <th class="num">Interacc.</th>
              <th class="num">Eng. %</th>
              <th>Enlace</th>
            </tr>
          </thead>
          <tbody>
            ${fbPosts.map(p => `
              <tr>
                <td>
                  <a href="${esc(p.permalink)}" target="_blank" rel="noopener" class="cell-post" style="text-decoration:none;">
                    ${thumbHtml(p.thumb, p.type)}
                    <div class="cap-text">${esc(p.caption || 'Publicación en Facebook')}</div>
                  </a>
                </td>
                <td><span class="type-chip ${p.type === 'album' ? 'album' : ''}">${esc(p.type || 'POST')}</span></td>
                <td style="white-space:nowrap;color:var(--muted);">${esc((p.date || '').slice(0, 10))}</td>
                <td class="num"><strong>${fmtNum(p.views)}</strong></td>
                <td class="num">${fmtNum(p.reach)}</td>
                <td class="num">${fmtNum(p.reactions)}</td>
                <td class="num">${fmtNum(p.comments)}</td>
                <td class="num">${fmtNum(p.shares)}</td>
                <td class="num">${fmtNum(p.clicks)}</td>
                <td class="num"><strong>${fmtNum(p.interactions)}</strong></td>
                <td class="num" style="color:var(--brand-dark);font-weight:700;">${fmtPct(p.engagement_rate)}</td>
                <td>${p.permalink ? `<a href="${esc(p.permalink)}" target="_blank" rel="noopener" class="link-chip">Ver ↗</a>` : '—'}</td>
              </tr>`).join('')}
          </tbody>
        </table>` : `<div class="empty-box">En ${fmtMonth(mKey)} se presentan las métricas globales oficiales de la página de Facebook (Meta API). El desglose individual por publicación está disponible en los períodos con cobertura extendida.</div>`;

      const fbStories = mc.fb_stories || [];
      const fbStoriesCard = document.getElementById('fbStoriesCard');
      if (fbStories.length) {
        fbStoriesCard.style.display = 'block';
        document.getElementById('fbStoriesTag').textContent = `${fbStories.length} historias`;
        document.getElementById('fbStoriesStrip').innerHTML = `
          <div class="story-strip">
            ${fbStories.map(s => `
              <div class="story-tile">
                <div class="story-tile-media">${thumbHtml(s.thumb, s.type, 'lg')}</div>
                <div class="story-tile-foot"><strong>${esc(s.date.slice(5, 10))}</strong> · ${esc(s.type)}</div>
              </div>`).join('')}
          </div>`;
      } else {
        fbStoriesCard.style.display = 'none';
      }

      // 4. DEMOGRAPHICS
      const gMap = { M: 'Hombres', F: 'Mujeres', U: 'No especificado' };
      const igGender = (ig.demographics && ig.demographics.gender) || [];
      destroyChart('igGender');
      charts.igGender = new Chart(document.getElementById('chartIgGender'), {
        type: 'doughnut',
        data: {
          labels: igGender.map(x => gMap[x.label] || x.label),
          datasets: [{
            data: igGender.map(x => x.value),
            backgroundColor: ['#0089cf', '#94a3b8', '#d62976'],
            borderColor: '#ffffff',
            borderWidth: 3
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          cutout: '62%',
          plugins: { legend: { position: 'bottom', labels: { color: LEGEND_COLOR, font: { size: 12, weight: '600' } } } }
        }
      });

      const ageOrder = ['13-17', '18-24', '25-34', '35-44', '45-54', '55-64', '65+'];
      const igAgeRaw = (ig.demographics && ig.demographics.age) || [];
      const igAgeMap = Object.fromEntries(igAgeRaw.map(x => [x.label, x.value]));
      destroyChart('igAge');
      charts.igAge = new Chart(document.getElementById('chartIgAge'), {
        type: 'bar',
        data: {
          labels: ageOrder,
          datasets: [{
            label: 'Seguidores',
            data: ageOrder.map(k => igAgeMap[k] || 0),
            backgroundColor: '#0089cf',
            borderRadius: 6
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { display: false } },
          scales: {
            x: { ticks: { color: AXIS_TEXT }, grid: { display: false } },
            y: { ticks: { color: AXIS_TEXT }, grid: { color: GRID_COLOR } }
          }
        }
      });

      function renderGeoPair(targetId, demo, fillCls) {
        const countries = (demo && demo.country || []).slice(0, 7).map(x => ({
          label: COUNTRY_NAMES[x.label] || x.label,
          value: x.value
        }));
        const cities = (demo && demo.city || []).slice(0, 7).map(x => ({
          label: x.label.split(',').slice(0, 2).join(','),
          value: x.value
        }));
        document.getElementById(targetId).innerHTML = `
          <div><div style="font-size:0.75rem;color:var(--muted);font-weight:700;margin-bottom:10px;text-transform:uppercase;">Top Países</div><div id="${targetId}_c" class="bar-list"></div></div>
          <div><div style="font-size:0.75rem;color:var(--muted);font-weight:700;margin-bottom:10px;text-transform:uppercase;">Top Ciudades</div><div id="${targetId}_ct" class="bar-list"></div></div>`;
        renderBarList(`${targetId}_c`, countries, fillCls);
        renderBarList(`${targetId}_ct`, cities, fillCls);
      }
      renderGeoPair('igGeoLists', ig.demographics, 'ig');
      renderGeoPair('fbGeoLists', fb.demographics, 'fb');

      // 5. CONCLUSIONS & STRATEGY
      const note = DATA.notes[mKey];
      const notesEl = document.getElementById('notesContainer');
      if (note) {
        notesEl.innerHTML = `
          <div class="headline-banner">
            <div class="eyebrow">Síntesis Ejecutiva · ${fmtMonth(mKey)}</div>
            <h3>${esc(note.headline)}</h3>
          </div>
          <div class="grid-3" style="margin-bottom:16px;">
            ${(note.executive_summary || []).map(s => `
              <div class="card summary-card">
                <h4>${esc(s.title)}</h4>
                <p>${esc(s.text)}</p>
              </div>`).join('')}
          </div>
          <div class="grid-2" style="margin-bottom:16px;">
            <div class="card">
              <div class="card-title"><span>Lectura Instagram</span><span class="tag">@baslac.latinoamerica</span></div>
              <ul class="bullet-list">${((note.platform_highlights || {}).instagram || []).map(li => `<li>${esc(li)}</li>`).join('')}</ul>
            </div>
            <div class="card">
              <div class="card-title"><span>Lectura Facebook</span><span class="tag">@baslaclatam</span></div>
              <ul class="bullet-list">${((note.platform_highlights || {}).facebook || []).map(li => `<li>${esc(li)}</li>`).join('')}</ul>
            </div>
          </div>
          <div class="card">
            <div class="card-title"><span>Pasos Estratégicos Recomendados para el Próximo Mes</span><span class="tag">Plan de Acción</span></div>
            <div class="grid-2">
              ${(note.strategic_steps || []).map(st => `
                <div class="action-card">
                  <span class="prio ${(st.priority || '').toLowerCase() === 'alta' ? 'alta' : 'media'}">Prioridad ${esc(st.priority || 'Media')}</span>
                  <h4>${esc(st.title)}</h4>
                  <p>${esc(st.action)}</p>
                </div>`).join('')}
            </div>
          </div>`;
      } else {
        notesEl.innerHTML = `<div class="card"><div class="empty-box">Resumen ejecutivo y plan de acción de ${fmtMonth(mKey)} en preparación.</div></div>`;
      }

      const builtDate = new Date(DATA.built_at).toLocaleString('es-AR', { dateStyle: 'medium', timeStyle: 'short' });
      document.getElementById('footerNote').textContent = `Compilado: ${builtDate} · Datos 100% orgánicos (Meta Graph API + Metricool CSV)`;
    }

    function exportToPdf() {
      const mKey = document.getElementById('monthSelect').value;
      const origTitle = document.title;
      document.title = `Reporte baslac Latam - ${fmtMonth(mKey)}`;
      Object.values(charts).forEach(ch => { try { ch.resize(); } catch (e) {} });
      setTimeout(() => {
        window.print();
        setTimeout(() => {
          document.title = origTitle;
          Object.values(charts).forEach(ch => { try { ch.resize(); } catch (e) {} });
        }, 500);
      }, 150);
    }

    function init() {
      const mSel = document.getElementById('monthSelect');
      const cSel = document.getElementById('compareSelect');
      const keys = [...DATA.month_keys].reverse();

      keys.forEach(k => {
        mSel.add(new Option(fmtMonth(k), k));
        cSel.add(new Option(fmtMonth(k), k));
      });

      if (keys.length >= 1) mSel.value = keys[0];
      if (keys.length >= 2) {
        cSel.value = keys[1];
      } else {
        document.getElementById('compareToggle').checked = false;
        cSel.disabled = true;
      }

      mSel.addEventListener('change', () => {
        const idx = keys.indexOf(mSel.value);
        if (idx >= 0 && idx + 1 < keys.length) {
          cSel.value = keys[idx + 1];
        }
        renderDashboard();
      });
      cSel.addEventListener('change', renderDashboard);
      document.getElementById('compareToggle').addEventListener('change', (e) => {
        cSel.disabled = !e.target.checked;
        renderDashboard();
      });
      document.getElementById('btnDownloadPdf').addEventListener('click', exportToPdf);

      renderMonthlyTrend();
      renderDashboard();
    }

    init();
  </script>
</body>
</html>
"""


def main() -> int:
    data = load_all_data()
    if not data["month_keys"]:
        print("[ERROR] No hay snapshots mensuales en data/months/*.json")
        return 1

    DIST_DIR.mkdir(parents=True, exist_ok=True)
    copy_assets()

    payload = json.dumps(data, ensure_ascii=False)
    payload = payload.replace("</script>", "<\\/script>")
    html = HTML_TEMPLATE.replace("__DASHBOARD_JSON__", payload)

    out_file = DIST_DIR / "index.html"
    out_file.write_text(html, encoding="utf-8")
    print(f"[OK] Dashboard generado: {out_file} ({out_file.stat().st_size:,} bytes)")
    print(f"     Meses incluidos: {', '.join(data['month_keys'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
