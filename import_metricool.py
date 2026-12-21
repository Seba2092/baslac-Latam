#!/usr/bin/env python3
"""
import_metricool.py — Importador flexible de CSVs de Metricool (o Meta Business Suite)
para complementar los snapshots mensuales de baslac Latam en data/months/YYYY-MM.json.

Descarga además todas las miniaturas (FB posts, IG stories, FB stories) localmente a
assets/thumbs/YYYY-MM/ para evitar vencimientos de CDN.

0 dependencias externas (solo librería estándar de Python).
Uso:
  python import_metricool.py --month 2026-11
"""

import argparse
import csv
import io
import json
import re
import sys
import time
import unicodedata
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def norm_key(s: str) -> str:
    s = unicodedata.normalize("NFKD", (s or "").strip().lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    return s


def parse_num(raw):
    if raw is None:
        return None
    s = str(raw).strip().lower()
    if not s or s in ("-", "n/a", "na", "null", "none"):
        return None
    s = s.replace("%", "").replace(" ", "")
    mult = 1.0
    if s.endswith("k") or s.endswith("mil"):
        mult = 1000.0
        s = re.sub(r"(mil|k)$", "", s)
    elif s.endswith("m"):
        mult = 1000000.0
        s = s[:-1]
    if "." in s and "," in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        parts = s.split(",")
        if len(parts) == 2 and len(parts[1]) <= 2:
            s = s.replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "." in s:
        parts = s.split(".")
        if len(parts) == 2 and len(parts[1]) == 3 and mult == 1.0:
            s = s.replace(".", "")
    try:
        val = float(s) * mult
        return int(round(val)) if abs(val - round(val)) < 1e-6 else round(val, 2)
    except ValueError:
        return None


def download_thumb(url: str, dest: Path) -> str:
    if not url or not url.startswith("http"):
        return ""
    if dest.exists() and dest.stat().st_size > 200:
        return dest.relative_to(BASE_DIR).as_posix()
    dest.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(2):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Freehub-Baslac-ETL/1.0"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                ctype = (resp.headers.get("Content-Type") or "").lower()
                if not ctype.startswith("image/"):
                    return ""
                data = resp.read()
                if len(data) < 200:
                    return ""
                dest.write_bytes(data)
                return dest.relative_to(BASE_DIR).as_posix()
        except Exception:
            if attempt == 0:
                time.sleep(1.5)
    return ""


def read_csv_rows(path: Path):
    raw_bytes = path.read_bytes()
    text = None
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            text = raw_bytes.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        return [], []
    first_line = text.splitlines()[0] if text.splitlines() else ""
    delim = ";" if first_line.count(";") >= first_line.count(",") else ","
    reader = csv.DictReader(io.StringIO(text), delimiter=delim)
    headers = [norm_key(h) for h in (reader.fieldnames or [])]
    rows = []
    for r in reader:
        nr = {norm_key(k): (v.strip() if isinstance(v, str) else v) for k, v in r.items() if k is not None}
        if any(str(v or "").strip() for v in nr.values()):
            rows.append(nr)
    return headers, rows


def pick(row: dict, candidates: list, default=None):
    for c in candidates:
        if c in row and str(row[c] or "").strip() != "":
            return row[c]
    for c in candidates:
        for k, v in row.items():
            if c in k and str(v or "").strip() != "":
                return v
    return default


def classify_csv(path: Path, headers: list) -> str:
    fname = norm_key(path.stem)
    hset = set(headers)
    if any(w in fname for w in ("tercero", "repost", "compartid", "third_party", "ugc")):
        return "third_party"
    if any(w in fname for w in ("histor", "stor")):
        if "fb" in fname or "facebook" in fname:
            return "fb_stories"
        return "ig_stories"
    if any(w in fname for w in ("seguid", "follow", "crecim", "growth")):
        if "fb" in fname or "facebook" in fname:
            return "fb_followers"
        return "ig_followers"
    if any(w in fname for w in ("facebook", "fb")):
        if "reel" in fname:
            return "fb_reels"
        return "fb_posts"
    if any(w in fname for w in ("instagram", "ig")) and "reel" in fname:
        return "ig_reels"
    if any("exits" in h or "salidas" in h or "taps_forward" in h for h in hset):
        return "ig_stories"
    if any("reactions" in h or "reacciones" in h or "postlink" in h for h in hset):
        return "fb_posts"
    if any("seguidores" in h or "followers" in h for h in hset) and len(hset) <= 6:
        return "ig_followers"
    return "unknown"


def parse_ig_stories(rows: list, month_str: str) -> list:
    thumbs_dir = BASE_DIR / "assets" / "thumbs" / month_str
    out = []
    for idx, r in enumerate(rows, 1):
        dt = str(pick(r, ["timestamp", "fecha", "date", "created_time"], "") or "")
        stype = str(pick(r, ["type", "tipo"], "STORY") or "STORY").upper()
        reach = parse_num(pick(r, ["reach_organic", "alcance_organico", "reach", "alcance"])) or 0
        impr = parse_num(pick(r, ["impressions_organic", "impresiones_organicas", "impressions", "impresiones", "views", "visualizaciones"])) or reach
        replies = parse_num(pick(r, ["replies", "respuestas"])) or 0
        taps_fwd = parse_num(pick(r, ["taps_forward", "toques_siguiente", "siguientes"])) or 0
        taps_back = parse_num(pick(r, ["taps_back", "toques_atras", "atras"])) or 0
        exits = parse_num(pick(r, ["exits", "salidas"])) or 0
        shares = parse_num(pick(r, ["shares", "compartidos"])) or 0
        caption = str(pick(r, ["content", "texto", "caption", "titulo"], "") or "").strip()
        url = str(pick(r, ["post_url", "url", "link", "permalink"], "") or "")
        media_url = str(pick(r, ["media_url", "thumbnail", "image", "imagen"], "") or "")
        local_thumb = download_thumb(media_url, thumbs_dir / f"ig_story_{idx:02d}.jpg")
        completion = round(max(0.0, (1.0 - (exits / reach)) * 100), 1) if reach > 0 else None
        out.append({
            "id": f"ig_story_{month_str}_{idx:02d}",
            "date": dt[:16],
            "type": stype,
            "caption": caption or f"Historia ({stype.lower()}) — {dt[:10]}",
            "reach": int(reach),
            "impressions": int(impr),
            "replies": int(replies),
            "shares": int(shares),
            "taps_forward": int(taps_fwd),
            "taps_back": int(taps_back),
            "exits": int(exits),
            "retention_pct": completion,
            "permalink": url,
            "thumb": local_thumb,
        })
    out.sort(key=lambda x: (x["reach"], x["impressions"]), reverse=True)
    return out


def parse_fb_stories(rows: list, month_str: str) -> list:
    thumbs_dir = BASE_DIR / "assets" / "thumbs" / month_str
    out = []
    for idx, r in enumerate(rows, 1):
        dt = str(pick(r, ["date", "timestamp", "fecha"], "") or "")
        stype = str(pick(r, ["type", "tipo"], "STORY") or "STORY").upper()
        thumb_url = str(pick(r, ["thumbnail", "media_url", "image"], "") or "")
        local_thumb = download_thumb(thumb_url, thumbs_dir / f"fb_story_{idx:02d}.jpg")
        out.append({
            "id": f"fb_story_{month_str}_{idx:02d}",
            "date": dt[:16],
            "type": stype,
            "thumb": local_thumb,
        })
    out.sort(key=lambda x: x["date"], reverse=True)
    return out


def parse_fb_posts(rows: list, month_str: str) -> list:
    thumbs_dir = BASE_DIR / "assets" / "thumbs" / month_str
    out = []
    for idx, r in enumerate(rows, 1):
        dt = str(pick(r, ["date", "fecha", "timestamp", "created_time"], "") or "")
        caption = str(pick(r, ["content", "texto", "posts", "post", "mensaje", "message"], "") or "").strip()
        ptype = str(pick(r, ["type", "tipo", "formato"], "POST") or "POST")
        reach_all = parse_num(pick(r, ["reach", "alcance"])) or 0
        reach_org = parse_num(pick(r, ["reach_organic", "alcance_organico"])) or 0
        reach = max(int(reach_all), int(reach_org))
        views_all = parse_num(pick(r, ["impressions", "visualizaciones", "impresiones", "views"])) or 0
        views_org = parse_num(pick(r, ["impressions_organic", "impresiones_organicas"])) or 0
        views = max(int(views_all), int(views_org)) or reach
        reactions = parse_num(pick(r, ["reactions", "reacciones", "likes"])) or 0
        comments = parse_num(pick(r, ["comments", "comentarios"])) or 0
        shares = parse_num(pick(r, ["shared", "shares", "compartidos"])) or 0
        clicks = parse_num(pick(r, ["clicks", "clics"])) or 0
        link_clicks = parse_num(pick(r, ["linkclicks", "link_clicks", "clics_en_el_link"])) or 0
        video_views = parse_num(pick(r, ["videoviews_organic", "videoviews", "reproducciones"])) or 0
        inter = int(reactions) + int(comments) + int(shares) + int(clicks)
        eng = parse_num(pick(r, ["engagement", "tasa_de_engagement", "engagement_rate"]))
        if eng is None and reach > 0:
            eng = round((float(inter) / float(reach)) * 100, 2)
        url = str(pick(r, ["postlink", "post_link", "url", "link", "permalink"], "") or "")
        img_url = str(pick(r, ["image", "thumbnail", "imagen"], "") or "")
        local_thumb = download_thumb(img_url, thumbs_dir / f"fb_post_{idx:02d}.jpg")
        out.append({
            "id": f"fb_post_{month_str}_{idx:02d}",
            "date": dt[:16],
            "type": ptype,
            "caption": caption,
            "reach": int(reach),
            "views": int(views),
            "reactions": int(reactions),
            "comments": int(comments),
            "shares": int(shares),
            "clicks": int(clicks),
            "link_clicks": int(link_clicks),
            "video_views": int(video_views),
            "interactions": int(inter),
            "engagement_rate": float(eng) if eng is not None else 0.0,
            "permalink": url,
            "thumb": local_thumb,
        })
    out.sort(key=lambda x: (x["views"], x["reach"]), reverse=True)
    return out


def parse_followers(rows: list) -> dict:
    pts = []
    for r in rows:
        dt = str(pick(r, ["fecha", "date", "timestamp"], "") or "")[:10]
        val = parse_num(pick(r, ["seguidores", "followers", "valor", "value", "total"]))
        if dt and val is not None:
            pts.append({"date": dt, "value": int(val)})
    pts.sort(key=lambda x: x["date"])
    if not pts:
        return {}
    return {
        "followers_start": pts[0]["value"],
        "followers_end": pts[-1]["value"],
        "followers_net": pts[-1]["value"] - pts[0]["value"],
        "daily": pts,
    }


def parse_third_party(rows: list) -> list:
    out = []
    for r in rows:
        out.append({
            "date": str(pick(r, ["fecha", "date"], "") or ""),
            "platform": str(pick(r, ["red", "plataforma", "platform"], "Instagram") or "Instagram"),
            "format": str(pick(r, ["formato", "tipo", "format", "type"], "Historia / Reel compartido") or ""),
            "author": str(pick(r, ["autor", "usuario", "cuenta", "author", "username"], "") or ""),
            "description": str(pick(r, ["descripcion", "contenido", "texto", "caption", "notas"], "") or ""),
            "views": int(parse_num(pick(r, ["visualizaciones", "views", "alcance", "reach"])) or 0),
            "interactions": int(parse_num(pick(r, ["interacciones", "interactions", "likes"])) or 0),
            "permalink": str(pick(r, ["url", "link", "enlace", "permalink"], "") or ""),
        })
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Importar CSVs opcionales de Metricool al mes indicado")
    parser.add_argument("--month", required=True, help="Mes objetivo YYYY-MM (ej. 2026-11)")
    args = parser.parse_args()
    month_str = args.month.strip()

    month_path = BASE_DIR / "data" / "months" / f"{month_str}.json"
    if not month_path.exists():
        print(f"[ERROR] Primero ejecutá fetch_meta_data.py --month {month_str} (no existe {month_path})")
        return 1

    imp_dir = BASE_DIR / "imports" / month_str
    if not imp_dir.exists():
        print(f"[INFO] No existe carpeta {imp_dir}; nada para importar.")
        return 0

    csv_files = sorted(imp_dir.glob("*.csv"))
    if not csv_files:
        print(f"[INFO] No se encontraron CSV en {imp_dir}.")
        return 0

    snap = json.loads(month_path.read_text(encoding="utf-8"))
    mc = snap.setdefault("metricool", {
        "imported_files": [],
        "ig_stories": [],
        "ig_followers_override": None,
        "fb_posts": [],
        "fb_reels": [],
        "fb_stories": [],
        "third_party_shared": [],
    })
    imported = []

    for f in csv_files:
        headers, rows = read_csv_rows(f)
        kind = classify_csv(f, headers)
        print(f"  [CSV] {f.name} -> '{kind}' ({len(rows)} filas)")
        if kind == "ig_stories":
            mc["ig_stories"] = parse_ig_stories(rows, month_str)
        elif kind == "fb_stories":
            mc["fb_stories"] = parse_fb_stories(rows, month_str)
        elif kind == "fb_posts":
            mc["fb_posts"] = parse_fb_posts(rows, month_str)
        elif kind == "fb_reels":
            mc["fb_reels"] = parse_fb_posts(rows, month_str)
        elif kind == "ig_followers":
            mc["ig_followers_override"] = parse_followers(rows)
        elif kind == "third_party":
            mc["third_party_shared"] = parse_third_party(rows)
        else:
            print(f"    [AVISO] No se reconoció el tipo de '{f.name}'. Encabezados: {headers[:8]}")
            continue
        imported.append({"file": f.name, "kind": kind, "rows": len(rows)})

    mc["imported_files"] = imported
    month_path.write_text(json.dumps(snap, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] Snapshot {month_path.name} actualizado con {len(imported)} archivo(s) CSV.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
