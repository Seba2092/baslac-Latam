#!/usr/bin/env python3
"""
fetch_meta_data.py — Extractor orgánico mensual (Instagram + Facebook) para baslac Latam.
Congela un mes completo (del día 1 al último día del mes) en:
  - data/months/YYYY-MM.json
  - assets/thumbs/YYYY-MM/*.jpg  (miniaturas descargadas localmente para que nunca venzan)

Preserva automáticamente datos complementarios ya importados desde Metricool CSV
(ej. ig_stories, fb_posts_metricool, overrides de cierre de seguidores) si el mes ya existe.

0 dependencias externas (solo librería estándar de Python).
Uso:
  python fetch_meta_data.py --month 2026-11
"""

import argparse
import calendar
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"
ENV_PATH = BASE_DIR / ".env"

BACKOFF_DELAYS = [5, 12, 25]
TRANSIENT_CODES = {1, 2, 4, 17, 32, 613, 80004}


def load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


def load_config() -> dict:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def graph_get(base_url: str, path: str, params: dict, token: str) -> dict:
    q = dict(params)
    q["access_token"] = token
    url = f"{base_url}/{path.lstrip('/')}?{urllib.parse.urlencode(q)}"
    return fetch_json_with_retry(url)


def fetch_json_with_retry(url: str) -> dict:
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Freehub-Baslac-ETL/1.0"})
            with urllib.request.urlopen(req, timeout=35) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            try:
                err_json = json.loads(body)
            except Exception:
                err_json = {"error": {"message": body, "code": e.code}}
            err_obj = err_json.get("error", {})
            is_transient = err_obj.get("is_transient", False) or err_obj.get("code") in TRANSIENT_CODES
            if (e.code in (429, 500, 502, 503, 504) or (e.code == 400 and is_transient)) and attempt < 3:
                wait = BACKOFF_DELAYS[attempt]
                print(f"    [RETRY {attempt+1}/3] HTTP {e.code} ({err_obj.get('code')}), esperando {wait}s...")
                time.sleep(wait)
                continue
            return {"_http_error": e.code, "error": err_obj}
        except Exception as exc:
            if attempt < 3:
                wait = BACKOFF_DELAYS[attempt]
                print(f"    [RETRY {attempt+1}/3] Error de red ({exc}), esperando {wait}s...")
                time.sleep(wait)
                continue
            return {"_http_error": 0, "error": {"message": str(exc)}}
    return {"_http_error": 0, "error": {"message": "Max retries exceeded"}}


def download_thumb(url: str, dest: Path) -> bool:
    if not url:
        return False
    if dest.exists() and dest.stat().st_size > 200:
        return True
    dest.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Freehub-Baslac-ETL/1.0"})
            with urllib.request.urlopen(req, timeout=25) as resp:
                ctype = (resp.headers.get("Content-Type") or "").lower()
                if not ctype.startswith("image/"):
                    return False
                data = resp.read()
                if len(data) < 200:
                    return False
                dest.write_bytes(data)
                return True
        except Exception:
            if attempt < 2:
                time.sleep(2)
    return False


def month_bounds(month_str: str):
    y, m = map(int, month_str.split("-"))
    last_day = calendar.monthrange(y, m)[1]
    start_d = date(y, m, 1)
    end_d = date(y, m, last_day)
    next_d = end_d + timedelta(days=1)
    return start_d, end_d, next_d


def to_utc_ts(d: date) -> int:
    return int(datetime(d.year, d.month, d.day, 0, 0, 0, tzinfo=timezone.utc).timestamp())


def date_chunks(start_d: date, next_d: date, max_days: int = 28):
    chunks = []
    cur = start_d
    while cur < next_d:
        nxt = min(cur + timedelta(days=max_days), next_d)
        chunks.append((cur, nxt))
        cur = nxt
    return chunks


def fetch_ig_total_metric(base_url: str, ig_id: str, token: str, metric: str, start_d: date, next_d: date, breakdown: str = None, prefer_single_window: bool = False):
    """
    Consulta total_value en IG Insights respetando el límite de <=28/30 días.
    Para métricas únicas (reach, accounts_engaged) intenta primero ventana única si <=30 días,
    y si falla o supera 30 días pagina en bloques de <=28 días sumando resultados.
    """
    total_days = (next_d - start_d).days
    if prefer_single_window and total_days <= 30:
        windows = [(start_d, next_d)]
    else:
        windows = date_chunks(start_d, next_d, max_days=28)

    def run_windows(win_list):
        scalar_sum = 0
        has_scalar = False
        bd_map = {}
        for ws, we in win_list:
            params = {
                "metric": metric,
                "period": "day",
                "metric_type": "total_value",
                "since": to_utc_ts(ws),
                "until": to_utc_ts(we),
            }
            if breakdown:
                params["breakdown"] = breakdown
            res = graph_get(base_url, f"{ig_id}/insights", params, token)
            if "_http_error" in res:
                return None, res["error"].get("message", "API error")
            items = res.get("data", [])
            if not items:
                continue
            tv = items[0].get("total_value", {})
            if "value" in tv and tv["value"] is not None:
                scalar_sum += int(tv["value"])
                has_scalar = True
            for b in tv.get("breakdowns", []):
                for r in b.get("results", []):
                    key = "|".join(str(x) for x in r.get("dimension_values", []))
                    bd_map[key] = bd_map.get(key, 0) + int(r.get("value", 0))
        if breakdown:
            return bd_map, None
        return (scalar_sum if has_scalar else None), None

    val, err = run_windows(windows)
    if err and len(windows) == 1 and total_days > 28:
        val, err = run_windows(date_chunks(start_d, next_d, max_days=28))
    return val, err


def fetch_ig_daily_series(base_url: str, ig_id: str, token: str, metric: str, start_d: date, next_d: date):
    by_day = {}
    for ws, we in date_chunks(start_d, next_d, max_days=28):
        res = graph_get(base_url, f"{ig_id}/insights", {
            "metric": metric,
            "period": "day",
            "metric_type": "time_series",
            "since": to_utc_ts(ws),
            "until": to_utc_ts(we),
        }, token)
        if "_http_error" in res:
            return [], res["error"].get("message", "API error")
        for item in res.get("data", []):
            for pt in item.get("values", []):
                dstr = (pt.get("end_time") or "")[:10]
                if dstr:
                    by_day[dstr] = int(pt.get("value", 0))
    series = [{"date": k, "value": by_day[k]} for k in sorted(by_day.keys()) if start_d.isoformat() <= k < next_d.isoformat()]
    return series, None


def fetch_ig_demographics(base_url: str, ig_id: str, token: str) -> dict:
    out = {}
    for bd in ("gender", "age", "country", "city"):
        res = graph_get(base_url, f"{ig_id}/insights", {
            "metric": "follower_demographics",
            "period": "lifetime",
            "timeframe": "this_month",
            "metric_type": "total_value",
            "breakdown": bd,
        }, token)
        if "_http_error" in res:
            out[bd] = []
            continue
        rows = []
        for item in res.get("data", []):
            for b in item.get("total_value", {}).get("breakdowns", []):
                for r in b.get("results", []):
                    label = ", ".join(str(x) for x in r.get("dimension_values", []))
                    rows.append({"label": label, "value": int(r.get("value", 0))})
        rows.sort(key=lambda x: x["value"], reverse=True)
        out[bd] = rows
    return out


def fetch_ig_media_for_month(base_url: str, ig_id: str, token: str, month_str: str, start_d: date, end_d: date) -> list:
    print(f"  [IG] Paginando publicaciones para {month_str}...")
    posts = []
    params = {
        "fields": "id,caption,media_type,media_product_type,timestamp,permalink,like_count,comments_count,thumbnail_url,media_url,username",
        "limit": 50,
    }
    url = f"{base_url}/{ig_id}/media?{urllib.parse.urlencode(dict(params, access_token=token))}"
    stop = False
    pages_read = 0

    while url and not stop and pages_read < 25:
        pages_read += 1
        resp = fetch_json_with_retry(url)
        if "_http_error" in resp:
            print(f"    [WARN] Error leyendo /media: {resp['error'].get('message')}")
            break
        data = resp.get("data", [])
        if not data:
            break
        for item in data:
            ts_str = (item.get("timestamp") or "")[:10]
            if not ts_str:
                continue
            if ts_str > end_d.isoformat():
                continue
            if ts_str < start_d.isoformat():
                stop = True
                break
            posts.append(item)
        url = (resp.get("paging") or {}).get("next")

    print(f"  [IG] Publicaciones propias/collab encontradas en {month_str}: {len(posts)}")
    thumbs_dir = BASE_DIR / "assets" / "thumbs" / month_str
    enriched = []

    for p in posts:
        mid = p["id"]
        ins_res = graph_get(base_url, f"{mid}/insights", {
            "metric": "views,reach,saved,shares,total_interactions,likes,comments",
        }, token)
        metrics = {}
        if "_http_error" not in ins_res:
            for m in ins_res.get("data", []):
                vals = m.get("values") or []
                metrics[m["name"]] = int(vals[0].get("value", 0)) if vals else 0
        else:
            # Fallback individual por métrica
            for mname in ("views", "reach", "saved", "shares", "total_interactions", "likes", "comments"):
                r1 = graph_get(base_url, f"{mid}/insights", {"metric": mname}, token)
                if "_http_error" not in r1 and r1.get("data"):
                    vals = r1["data"][0].get("values") or []
                    metrics[mname] = int(vals[0].get("value", 0)) if vals else 0

        thumb_url = p.get("thumbnail_url") or p.get("media_url") or ""
        local_rel = ""
        if thumb_url:
            dest = thumbs_dir / f"ig_{mid}.jpg"
            if download_thumb(thumb_url, dest):
                local_rel = f"assets/thumbs/{month_str}/ig_{mid}.jpg"

        likes = metrics.get("likes", int(p.get("like_count", 0) or 0))
        comments = metrics.get("comments", int(p.get("comments_count", 0) or 0))
        saves = metrics.get("saved", 0)
        shares = metrics.get("shares", 0)
        interactions = metrics.get("total_interactions", likes + comments + saves + shares)
        reach = metrics.get("reach", 0)
        views = metrics.get("views", 0)
        eng_rate = round((interactions / reach) * 100, 2) if reach > 0 else 0.0

        enriched.append({
            "id": mid,
            "date": (p.get("timestamp") or "")[:10],
            "timestamp": p.get("timestamp", ""),
            "media_type": p.get("media_type", ""),
            "product_type": p.get("media_product_type", "FEED"),
            "username": p.get("username", ""),
            "caption": (p.get("caption") or "").strip(),
            "permalink": p.get("permalink", ""),
            "thumb": local_rel,
            "views": views,
            "reach": reach,
            "likes": likes,
            "comments": comments,
            "saves": saves,
            "shares": shares,
            "interactions": interactions,
            "engagement_rate": eng_rate,
        })

    enriched.sort(key=lambda x: (x["views"], x["reach"]), reverse=True)
    return enriched


def fetch_fb_insights_for_month(base_url: str, page_id: str, page_token: str, start_d: date, next_d: date) -> dict:
    print(f"  [FB] Consultando insights diarios de Página {page_id}...")
    since_str = start_d.isoformat()
    until_str = next_d.isoformat()

    def get_series(metric: str):
        res = graph_get(base_url, f"{page_id}/insights", {
            "metric": metric,
            "period": "day",
            "since": since_str,
            "until": until_str,
        }, page_token)
        if "_http_error" in res:
            return [], res["error"].get("message", "API error")
        data = res.get("data", [])
        if not data:
            return [], None
        out = []
        for pt in data[0].get("values", []):
            # FB end_time está en PST/UTC al día siguiente ~08:00Z -> restamos 1 día para alinear fecha real
            et = pt.get("end_time", "")
            d_label = et[:10]
            try:
                dt = datetime.strptime(et[:19], "%Y-%m-%dT%H:%M:%S") - timedelta(hours=12)
                d_label = dt.strftime("%Y-%m-%d")
            except Exception:
                pass
            if since_str <= d_label < until_str:
                out.append({"date": d_label, "value": pt.get("value", 0)})
        return out, None

    views_s, _ = get_series("page_media_view")
    reach_s, _ = get_series("page_total_media_view_unique")
    eng_s, _ = get_series("page_post_engagements")
    pviews_s, _ = get_series("page_views_total")
    follows_s, _ = get_series("page_follows")
    new_f_s, _ = get_series("page_daily_follows_unique")
    un_f_s, _ = get_series("page_daily_unfollows_unique")
    react_s, _ = get_series("page_actions_post_reactions_total")
    country_s, _ = get_series("page_follows_country")
    city_s, _ = get_series("page_follows_city")

    # Combinar serie diaria
    daily_map = {}
    def merge_scalar(series, key):
        for pt in series:
            d = pt["date"]
            daily_map.setdefault(d, {"date": d})
            daily_map[d][key] = int(pt["value"] or 0)

    merge_scalar(views_s, "views")
    merge_scalar(reach_s, "reach")
    merge_scalar(eng_s, "engagements")
    merge_scalar(pviews_s, "page_views")
    merge_scalar(follows_s, "followers")
    merge_scalar(new_f_s, "new_followers")
    merge_scalar(un_f_s, "unfollows")

    reactions_total = 0
    reactions_by_type = {}
    for pt in react_s:
        d = pt["date"]
        val = pt.get("value") or {}
        if isinstance(val, dict):
            day_sum = 0
            for rk, rv in val.items():
                rv_i = int(rv or 0)
                reactions_by_type[rk] = reactions_by_type.get(rk, 0) + rv_i
                day_sum += rv_i
            reactions_total += day_sum
            daily_map.setdefault(d, {"date": d})
            daily_map[d]["reactions"] = day_sum

    daily = [daily_map[k] for k in sorted(daily_map.keys())]

    followers_start = follows_s[0]["value"] if follows_s else None
    followers_end = follows_s[-1]["value"] if follows_s else None
    new_followers_sum = sum(int(x["value"] or 0) for x in new_f_s)
    unfollows_sum = sum(int(x["value"] or 0) for x in un_f_s)
    net_followers = (followers_end - followers_start) if (followers_start is not None and followers_end is not None) else (new_followers_sum - unfollows_sum)

    # Demografía de último día disponible del mes
    def latest_dict_to_list(series):
        for pt in reversed(series):
            v = pt.get("value")
            if isinstance(v, dict) and v:
                rows = [{"label": k, "value": int(val)} for k, val in v.items()]
                rows.sort(key=lambda x: x["value"], reverse=True)
                return rows
        return []

    # Intentar leer posts de FB si el token tiene permiso (si no, queda listo para CSV Metricool)
    fb_posts_api = []
    fb_posts_error = None
    posts_res = graph_get(base_url, f"{page_id}/posts", {
        "fields": "id,message,created_time,permalink_url,full_picture,shares,reactions.summary(true).limit(0),comments.summary(true).limit(0)",
        "since": to_utc_ts(start_d),
        "until": to_utc_ts(next_d),
        "limit": 50,
    }, page_token)
    if "_http_error" in posts_res:
        fb_posts_error = posts_res["error"].get("message", "Permission required")
    else:
        for p in posts_res.get("data", []):
            dstr = (p.get("created_time") or "")[:10]
            if since_str <= dstr < until_str:
                fb_posts_api.append({
                    "id": p.get("id", ""),
                    "date": dstr,
                    "caption": (p.get("message") or "").strip(),
                    "permalink": p.get("permalink_url", ""),
                    "reactions": int(((p.get("reactions") or {}).get("summary") or {}).get("total_count", 0)),
                    "comments": int(((p.get("comments") or {}).get("summary") or {}).get("total_count", 0)),
                    "shares": int((p.get("shares") or {}).get("count", 0)),
                })

    return {
        "summary": {
            "followers_start": followers_start,
            "followers_end": followers_end,
            "followers_net": net_followers,
            "new_followers": new_followers_sum,
            "unfollows": unfollows_sum,
            "views": sum(int(x["value"] or 0) for x in views_s),
            "daily_reach_sum": sum(int(x["value"] or 0) for x in reach_s),
            "avg_daily_reach": round(sum(int(x["value"] or 0) for x in reach_s) / max(len(reach_s), 1), 1),
            "engagements": sum(int(x["value"] or 0) for x in eng_s),
            "page_views": sum(int(x["value"] or 0) for x in pviews_s),
            "reactions": reactions_total,
            "reactions_by_type": reactions_by_type,
        },
        "daily": daily,
        "demographics": {
            "country": latest_dict_to_list(country_s),
            "city": latest_dict_to_list(city_s),
        },
        "posts_api": fb_posts_api,
        "posts_api_available": fb_posts_error is None,
        "posts_api_note": fb_posts_error,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Extractor mensual orgánico IG + FB para baslac Latam")
    parser.add_argument("--month", required=True, help="Mes a extraer en formato YYYY-MM (ej. 2026-11)")
    args = parser.parse_args()

    month_str = args.month.strip()
    start_d, end_d, next_d = month_bounds(month_str)

    load_dotenv(ENV_PATH)
    cfg = load_config()
    token = os.environ.get("META_ACCESS_TOKEN", "").strip()
    if not token:
        print("[ERROR] Falta META_ACCESS_TOKEN en .env")
        return 1

    base_url = f"https://graph.facebook.com/{cfg['meta']['graph_version']}"
    page_id = cfg["meta"]["page_id"]
    ig_id = cfg["meta"]["ig_id"]

    print("=" * 72)
    print(f"  BASLAC LATAM — EXTRACCIÓN MENSUAL: {month_str} ({start_d} a {end_d})")
    print("=" * 72)

    # 1. Info de página + Page Token + Info IG actual
    page_info = graph_get(base_url, page_id, {
        "fields": "id,name,username,fan_count,followers_count,access_token,global_brand_page_name"
    }, token)
    if "_http_error" in page_info:
        print(f"[ERROR] No se pudo consultar Page {page_id}: {page_info['error'].get('message')}")
        return 1
    page_token = page_info.get("access_token") or token

    ig_info = graph_get(base_url, ig_id, {
        "fields": "id,username,name,followers_count,follows_count,media_count,profile_picture_url"
    }, token)
    if "_http_error" in ig_info:
        print(f"[ERROR] No se pudo consultar IG {ig_id}: {ig_info['error'].get('message')}")
        return 1

    # 2. Instagram Account Insights del mes
    print(f"  [IG] Consultando insights de cuenta @{ig_info.get('username')}...")
    ig_views, _ = fetch_ig_total_metric(base_url, ig_id, token, "views", start_d, next_d)
    ig_reach, _ = fetch_ig_total_metric(base_url, ig_id, token, "reach", start_d, next_d, prefer_single_window=True)
    ig_acc_eng, _ = fetch_ig_total_metric(base_url, ig_id, token, "accounts_engaged", start_d, next_d, prefer_single_window=True)
    ig_inter, _ = fetch_ig_total_metric(base_url, ig_id, token, "total_interactions", start_d, next_d)
    ig_likes, _ = fetch_ig_total_metric(base_url, ig_id, token, "likes", start_d, next_d)
    ig_comments, _ = fetch_ig_total_metric(base_url, ig_id, token, "comments", start_d, next_d)
    ig_shares, _ = fetch_ig_total_metric(base_url, ig_id, token, "shares", start_d, next_d)
    ig_saves, _ = fetch_ig_total_metric(base_url, ig_id, token, "saves", start_d, next_d)
    ig_pviews, _ = fetch_ig_total_metric(base_url, ig_id, token, "profile_views", start_d, next_d)
    ig_links, _ = fetch_ig_total_metric(base_url, ig_id, token, "profile_links_taps", start_d, next_d)

    views_by_type, _ = fetch_ig_total_metric(base_url, ig_id, token, "views", start_d, next_d, breakdown="media_product_type")
    views_by_follow, _ = fetch_ig_total_metric(base_url, ig_id, token, "views", start_d, next_d, breakdown="follow_type")
    reach_by_type, _ = fetch_ig_total_metric(base_url, ig_id, token, "reach", start_d, next_d, breakdown="media_product_type", prefer_single_window=True)
    reach_by_follow, _ = fetch_ig_total_metric(base_url, ig_id, token, "reach", start_d, next_d, breakdown="follow_type", prefer_single_window=True)
    inter_by_type, _ = fetch_ig_total_metric(base_url, ig_id, token, "total_interactions", start_d, next_d, breakdown="media_product_type")
    follows_bd, _ = fetch_ig_total_metric(base_url, ig_id, token, "follows_and_unfollows", start_d, next_d, breakdown="follow_type")

    ig_daily_reach, _ = fetch_ig_daily_series(base_url, ig_id, token, "reach", start_d, next_d)
    ig_daily_followers, ig_f_err = fetch_ig_daily_series(base_url, ig_id, token, "follower_count", start_d, next_d)
    ig_demo = fetch_ig_demographics(base_url, ig_id, token)
    ig_posts = fetch_ig_media_for_month(base_url, ig_id, token, month_str, start_d, end_d)

    # Calcular engagement sobre publicaciones propias y reels del mes
    posts_reach = sum(p["reach"] for p in ig_posts)
    posts_inter = sum(p["interactions"] for p in ig_posts)
    reels = [p for p in ig_posts if p["product_type"] == "REELS"]
    reels_reach = sum(p["reach"] for p in reels)
    reels_inter = sum(p["interactions"] for p in reels)

    ig_eng_posts = round((posts_inter / posts_reach) * 100, 2) if posts_reach > 0 else None
    ig_eng_reels = round((reels_inter / reels_reach) * 100, 2) if reels_reach > 0 else None

    new_f_ig = (follows_bd or {}).get("FOLLOWER")
    un_f_ig = (follows_bd or {}).get("NON_FOLLOWER")
    net_f_ig = (new_f_ig - un_f_ig) if (new_f_ig is not None and un_f_ig is not None) else None

    # 3. Facebook Insights del mes
    fb_data = fetch_fb_insights_for_month(base_url, page_id, page_token, start_d, next_d)

    # 4. Preservar datos complementarios de Metricool si ya existían para este mes
    out_path = BASE_DIR / "data" / "months" / f"{month_str}.json"
    existing = {}
    if out_path.exists():
        try:
            existing = json.loads(out_path.read_text(encoding="utf-8"))
        except Exception:
            existing = {}

    snapshot = {
        "month": month_str,
        "start_date": start_d.isoformat(),
        "end_date": end_d.isoformat(),
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "client": cfg["client_name"],
        "instagram": {
            "account": {
                "id": ig_id,
                "username": ig_info.get("username", ""),
                "name": ig_info.get("name", ""),
                "followers_snapshot_live": ig_info.get("followers_count"),
                "follows_count": ig_info.get("follows_count"),
                "media_count_total": ig_info.get("media_count"),
            },
            "summary": {
                "views": ig_views,
                "reach": ig_reach,
                "accounts_engaged": ig_acc_eng,
                "total_interactions": ig_inter,
                "likes": ig_likes,
                "comments": ig_comments,
                "shares": ig_shares,
                "saves": ig_saves,
                "profile_views": ig_pviews,
                "profile_links_taps": ig_links,
                "new_followers": new_f_ig,
                "unfollows": un_f_ig,
                "net_followers": net_f_ig,
                "posts_count": len(ig_posts),
                "reels_count": len(reels),
                "engagement_rate_posts": ig_eng_posts,
                "engagement_rate_reels": ig_eng_reels,
                "avg_daily_reach": round(sum(x["value"] for x in ig_daily_reach) / max(len(ig_daily_reach), 1), 1) if ig_daily_reach else None,
            },
            "breakdowns": {
                "views_by_type": views_by_type or {},
                "views_by_follow": views_by_follow or {},
                "reach_by_type": reach_by_type or {},
                "reach_by_follow": reach_by_follow or {},
                "interactions_by_type": inter_by_type or {},
            },
            "daily_reach": ig_daily_reach,
            "daily_followers": ig_daily_followers,
            "daily_followers_note": ig_f_err,
            "demographics": ig_demo,
            "posts": ig_posts,
        },
        "facebook": {
            "page": {
                "id": page_id,
                "name": page_info.get("name", ""),
                "username": page_info.get("username", ""),
                "global_brand_page_name": page_info.get("global_brand_page_name", ""),
                "global_followers_live": page_info.get("followers_count"),
            },
            **fb_data,
        },
        "metricool": existing.get("metricool", {
            "imported_files": [],
            "ig_stories": [],
            "ig_followers_override": None,
            "fb_posts": [],
            "fb_reels": [],
            "fb_stories": [],
            "third_party_shared": [],
        }),
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")

    # Resumen en consola
    print("\n" + "=" * 72)
    print(f"  [OK] SNAPSHOT GUARDADO: {out_path}")
    print("=" * 72)
    ig_s = snapshot["instagram"]["summary"]
    fb_s = snapshot["facebook"]["summary"]
    print(f"  INSTAGRAM (@{ig_info.get('username')}) — {month_str}:")
    print(f"    Visualizaciones      : {ig_s['views']:,}" if ig_s['views'] is not None else "    Visualizaciones      : N/D")
    print(f"    Personas alcanzadas  : {ig_s['reach']:,}" if ig_s['reach'] is not None else "    Personas alcanzadas  : N/D")
    print(f"    Cuentas c/interacc.  : {ig_s['accounts_engaged']:,}" if ig_s['accounts_engaged'] is not None else "    Cuentas c/interacc.  : N/D")
    print(f"    Interacciones tot.   : {ig_s['total_interactions']:,} (Likes {ig_s['likes']} | Com {ig_s['comments']} | Guard {ig_s['saves']} | Comp {ig_s['shares']})")
    print(f"    Visitas al perfil    : {ig_s['profile_views']} | Clics enlace: {ig_s['profile_links_taps']}")
    print(f"    Altas / Bajas seg.   : +{ig_s['new_followers']} / -{ig_s['unfollows']} (Neto: {ig_s['net_followers']})")
    print(f"    Publicaciones mes    : {ig_s['posts_count']} ({ig_s['reels_count']} Reels) | Seguidores hoy: {ig_info.get('followers_count'):,}")
    print(f"    Vistas por tipo      : {snapshot['instagram']['breakdowns']['views_by_type']}")
    print(f"    Vistas Seg vs NoSeg  : {snapshot['instagram']['breakdowns']['views_by_follow']}")
    print("-" * 72)
    print(f"  FACEBOOK (@{page_info.get('username')}) — {month_str}:")
    print(f"    Seguidores cierre    : {fb_s['followers_end']:,} (Inicio: {fb_s['followers_start']:,} | Neto: {fb_s['followers_net']:+d})" if fb_s['followers_end'] else "    Seguidores           : N/D")
    print(f"    Visualizaciones      : {fb_s['views']:,}")
    print(f"    Alcance diario prom. : {fb_s['avg_daily_reach']}")
    print(f"    Interacciones tot.   : {fb_s['engagements']:,} (Reacciones: {fb_s['reactions']:,})")
    print(f"    Visitas a página     : {fb_s['page_views']:,}")
    print(f"    Demografía FB        : {len(snapshot['facebook']['demographics']['country'])} países | {len(snapshot['facebook']['demographics']['city'])} ciudades")
    print(f"    Posts FB vía API     : {'Sí (' + str(len(snapshot['facebook']['posts_api'])) + ')' if snapshot['facebook']['posts_api_available'] else 'No (requiere pages_read_user_content o CSV Metricool)'}")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    sys.exit(main())
