#!/usr/bin/env python3
"""
import_metricool.py — Importador flexible de CSVs de Metricool para baslac Brasil.
Complementa data/months/YYYY-MM.json con:
  - Historias de Instagram (instagram-stories_*.csv)
  - Colaboraciones de Instagram (instagram-collabs_*.csv)
  - Publicaciones de Facebook (facebook-posts_*.csv)
  - Reels de Facebook (facebook-reels_*.csv)
  - Historias de Facebook (facebook-stories_*.csv)
  - Métricas extra de Reels IG (instagram-reels_*.csv -> avg_watch_time, view_rate_3s, reposts)

Descarga todas las miniaturas localmente en assets/thumbs/YYYY-MM/.
0 dependencias externas (solo librería estándar de Python).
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
            req = urllib.request.Request(url, headers={"User-Agent": "Freehub-BaslacBR-ETL/1.0"})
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
    if "collab" in fname:
        return "ig_collabs"
    if any(w in fname for w in ("histor", "stor")):
        return "fb_stories" if ("fb" in fname or "facebook" in fname) else "ig_stories"
    if any(w in fname for w in ("seguid", "follow", "crecim", "growth")):
        return "fb_followers" if ("fb" in fname or "facebook" in fname) else "ig_followers"
    if "facebook" in fname or fname.startswith("fb_"):
        return "fb_reels" if "reel" in fname else "fb_posts"
    if "instagram" in fname or fname.startswith("ig_"):
        if "reel" in fname:
            return "ig_reels_extra"
        if "post" in fname:
            return "ig_posts_skip"
    if any("exits" in h or "salidas" in h for h in hset):
        return "ig_stories"
    if any("reel_link" in h for h in hset):
        return "fb_reels"
    if any("reactions" in h or "postlink" in h for h in hset):
        return "fb_posts"
    return "unknown"


def parse_ig_stories(rows: list, month_str: str) -> list:
    thumbs_dir = BASE_DIR / "assets" / "thumbs" / month_str
    out = []
    for idx, r in enumerate(rows, 1):
        dt = str(pick(r, ["timestamp", "fecha", "date"], "") or "")
        stype = str(pick(r, ["type", "tipo"], "STORY") or "STORY").upper()
        reach = parse_num(pick(r, ["reach_organic", "reach", "alcance"])) or 0
        impr = parse_num(pick(r, ["impressions_organic", "impressions", "visualizaciones"])) or reach
        replies = parse_num(pick(r, ["replies", "respuestas"])) or 0
        taps_fwd = parse_num(pick(r, ["taps_forward"])) or 0
        taps_back = parse_num(pick(r, ["taps_back"])) or 0
        exits = parse_num(pick(r, ["exits", "salidas"])) or 0
        caption = str(pick(r, ["content", "texto", "caption"], "") or "").strip()
        url = str(pick(r, ["post_url", "url", "permalink"], "") or "")
        media_url = str(pick(r, ["media_url", "thumbnail", "image"], "") or "")
        local_thumb = download_thumb(media_url, thumbs_dir / f"ig_story_{idx:02d}.jpg")
        completion = round(max(0.0, (1.0 - (exits / reach)) * 100), 1) if reach > 0 else None
        out.append({
            "id": f"ig_story_{month_str}_{idx:02d}",
            "date": dt[:16],
            "type": stype,
            "caption": caption or f"Story ({stype.lower()}) — {dt[:10]}",
            "reach": int(reach),
            "impressions": int(impr),
            "replies": int(replies),
            "taps_forward": int(taps_fwd),
            "taps_back": int(taps_back),
            "exits": int(exits),
            "retention_pct": completion,
            "permalink": url,
            "thumb": local_thumb,
        })
    out.sort(key=lambda x: (x["reach"], x["impressions"]), reverse=True)
    return out


def parse_ig_collabs(rows: list, month_str: str) -> list:
    thumbs_dir = BASE_DIR / "assets" / "thumbs" / month_str
    out = []
    for idx, r in enumerate(rows, 1):
        dt = str(pick(r, ["published", "date", "timestamp"], "") or "")
        user = str(pick(r, ["username", "usuario"], "") or "")
        ctype = str(pick(r, ["content_type", "type"], "COLLAB") or "COLLAB")
        caption = str(pick(r, ["caption", "content", "texto"], "") or "").strip()
        views = int(parse_num(pick(r, ["views", "visualizaciones"])) or 0)
        likes = int(parse_num(pick(r, ["likes"])) or 0)
        comments = int(parse_num(pick(r, ["comments"])) or 0)
        reposts = int(parse_num(pick(r, ["reposts"])) or 0)
        saved = int(parse_num(pick(r, ["saved"])) or 0)
        shares = int(parse_num(pick(r, ["shares"])) or 0)
        url = str(pick(r, ["permalink", "url"], "") or "")
        thumb_url = str(pick(r, ["thumbnail", "image"], "") or "")
        local_thumb = download_thumb(thumb_url, thumbs_dir / f"ig_collab_{idx:02d}.jpg")
        out.append({
            "id": str(pick(r, ["id"], f"collab_{idx:02d}")),
            "date": dt[:16],
            "username": user,
            "type": ctype,
            "caption": caption,
            "views": views,
            "likes": likes,
            "comments": comments,
            "reposts": reposts,
            "saves": saved,
            "shares": shares,
            "interactions": likes + comments + saved + shares,
            "permalink": url,
            "thumb": local_thumb,
        })
    out.sort(key=lambda x: x["views"], reverse=True)
    return out


def parse_fb_stories(rows: list, month_str: str) -> list:
    thumbs_dir = BASE_DIR / "assets" / "thumbs" / month_str
    out = []
    for idx, r in enumerate(rows, 1):
        dt = str(pick(r, ["date", "timestamp"], "") or "")
        stype = str(pick(r, ["type"], "STORY") or "STORY").upper()
        thumb_url = str(pick(r, ["thumbnail", "media_url"], "") or "")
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
        dt = str(pick(r, ["date", "fecha", "timestamp"], "") or "")
        caption = str(pick(r, ["content", "texto", "mensaje"], "") or "").strip()
        ptype = str(pick(r, ["type", "tipo"], "POST") or "POST")
        reach_all = parse_num(pick(r, ["reach", "alcance"])) or 0
        reach_org = parse_num(pick(r, ["reach_organic", "alcance_organico"])) or 0
        reach = max(int(reach_all), int(reach_org))
        views_all = parse_num(pick(r, ["impressions", "visualizaciones", "views"])) or 0
        views_org = parse_num(pick(r, ["impressions_organic"])) or 0
        views = max(int(views_all), int(views_org)) or reach
        reactions = int(parse_num(pick(r, ["reactions", "reacciones", "likes"])) or 0)
        comments = int(parse_num(pick(r, ["comments", "comentarios"])) or 0)
        shares = int(parse_num(pick(r, ["shared", "shares", "compartidos"])) or 0)
        clicks = int(parse_num(pick(r, ["clicks", "clics"])) or 0)
        link_clicks = int(parse_num(pick(r, ["linkclicks", "link_clicks"])) or 0)
        video_views = int(parse_num(pick(r, ["videoviews_organic", "videoviews"])) or 0)
        inter = reactions + comments + shares + clicks
        eng = parse_num(pick(r, ["engagement"]))
        if eng is None and reach > 0:
            eng = round((float(inter) / float(reach)) * 100, 2)
        url = str(pick(r, ["postlink", "post_link", "url", "permalink"], "") or "")
        img_url = str(pick(r, ["image", "thumbnail"], "") or "")
        local_thumb = download_thumb(img_url, thumbs_dir / f"fb_post_{idx:02d}.jpg")
        out.append({
            "id": f"fb_post_{month_str}_{idx:02d}",
            "date": dt[:16],
            "type": ptype,
            "caption": caption,
            "reach": int(reach),
            "views": int(views),
            "reactions": reactions,
            "comments": comments,
            "shares": shares,
            "clicks": clicks,
            "link_clicks": link_clicks,
            "video_views": video_views,
            "interactions": inter,
            "engagement_rate": float(eng) if eng is not None else 0.0,
            "permalink": url,
            "thumb": local_thumb,
        })
    out.sort(key=lambda x: (x["views"], x["reach"]), reverse=True)
    return out


def parse_fb_reels(rows: list, month_str: str) -> list:
    thumbs_dir = BASE_DIR / "assets" / "thumbs" / month_str
    out = []
    for idx, r in enumerate(rows, 1):
        dt = str(pick(r, ["date", "timestamp"], "") or "")
        caption = str(pick(r, ["content", "caption", "title"], "") or "").strip()
        views = int(parse_num(pick(r, ["video_views", "views"])) or 0)
        reach = int(parse_num(pick(r, ["reach"])) or 0)
        likes = int(parse_num(pick(r, ["likes", "reactions"])) or 0)
        comments = int(parse_num(pick(r, ["comments"])) or 0)
        eng = parse_num(pick(r, ["engagement"]))
        avg_watch = parse_num(pick(r, ["avg_time_watched_seconds", "avg_time_watched"]))
        total_watch = parse_num(pick(r, ["video_view_time_seconds", "video_view_time"]))
        url = str(pick(r, ["reel_link", "url", "permalink"], "") or "")
        thumb_url = str(pick(r, ["thumbnail_url", "thumbnail", "image"], "") or "")
        local_thumb = download_thumb(thumb_url, thumbs_dir / f"fb_reel_{idx:02d}.jpg")
        out.append({
            "id": f"fb_reel_{month_str}_{idx:02d}",
            "date": dt[:16],
            "type": "reel",
            "caption": caption,
            "views": views,
            "reach": reach,
            "likes": likes,
            "comments": comments,
            "avg_watch_sec": float(avg_watch) if avg_watch is not None else None,
            "total_watch_sec": float(total_watch) if total_watch is not None else None,
            "engagement_rate": float(eng) if eng is not None else 0.0,
            "permalink": url,
            "thumb": local_thumb,
        })
    out.sort(key=lambda x: (x["views"], x["reach"]), reverse=True)
    return out


def enrich_ig_reels_extra(snap: dict, rows: list) -> int:
    """Agrega avg_watch_sec, view_rate_3s y reposts a los Reels de IG ya extraídos por API."""
    by_url = {}
    for r in rows:
        u = str(pick(r, ["url", "permalink"], "") or "").rstrip("/")
        if u:
            by_url[u] = r
    enriched = 0
    for p in snap.get("instagram", {}).get("posts", []):
        pu = (p.get("permalink") or "").rstrip("/")
        match = by_url.get(pu)
        if not match:
            continue
        awt_ms = parse_num(pick(match, ["avg_watch_time_organic"]))
        vr3 = parse_num(pick(match, ["view_rate_3_secs", "view_rate"]))
        rep = parse_num(pick(match, ["reposts"]))
        if awt_ms is not None:
            p["avg_watch_sec"] = round(float(awt_ms) / 1000.0, 1) if float(awt_ms) > 100 else round(float(awt_ms), 1)
        if vr3 is not None:
            p["view_rate_3s"] = float(vr3)
        if rep is not None:
            p["reposts"] = int(rep)
        enriched += 1
    return enriched


def main() -> int:
    parser = argparse.ArgumentParser(description="Importar CSVs opcionales de Metricool al mes indicado")
    parser.add_argument("--month", required=True, help="Mes objetivo YYYY-MM (ej. 2026-11)")
    args = parser.parse_args()
    month_str = args.month.strip()

    month_path = BASE_DIR / "data" / "months" / f"{month_str}.json"
    if not month_path.exists():
        print(f"[ERROR] Primero ejecutá fetch_meta_data.py --month {month_str}")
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
        "ig_collabs": [],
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
        elif kind == "ig_collabs":
            mc["ig_collabs"] = parse_ig_collabs(rows, month_str)
        elif kind == "fb_stories":
            mc["fb_stories"] = parse_fb_stories(rows, month_str)
        elif kind == "fb_posts":
            mc["fb_posts"] = parse_fb_posts(rows, month_str)
        elif kind == "fb_reels":
            mc["fb_reels"] = parse_fb_reels(rows, month_str)
        elif kind == "ig_reels_extra":
            n = enrich_ig_reels_extra(snap, rows)
            print(f"        Enriquecidos {n} Reels IG con tiempo de reproducción / reposts.")
        elif kind == "ig_posts_skip":
            print("        Omitido (los posts propios de IG ya se extraen directo de Meta Graph API).")
            continue
        else:
            print(f"    [AVISO] No se reconoció el tipo de '{f.name}'.")
            continue
        imported.append({"file": f.name, "kind": kind, "rows": len(rows)})

    mc["imported_files"] = imported
    month_path.write_text(json.dumps(snap, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] Snapshot {month_path.name} actualizado con {len(imported)} archivo(s) CSV.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
