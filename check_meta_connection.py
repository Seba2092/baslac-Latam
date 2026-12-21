#!/usr/bin/env python3
"""
check_meta_connection.py — Fase 2 (baslac Latam Dashboard)
Verifica el token temporal en .env, lista los permisos activos, detecta Páginas de
Facebook y cuentas de Instagram Business vinculadas, y hace un sondeo rápido de
disponibilidad de endpoints orgánicos (IG + FB) sin exponer credenciales.

Solo usa librería estándar de Python (0 dependencias externas).
"""

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
GRAPH_VERSION = "v21.0"
GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_VERSION}"


def load_dotenv(env_path: Path) -> None:
    if not env_path.exists():
        return
    for raw in env_path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


def graph_get(path: str, params: dict, token: str, retries: int = 3) -> dict:
    q = dict(params)
    q["access_token"] = token
    url = f"{GRAPH_BASE}/{path.lstrip('/')}?{urllib.parse.urlencode(q)}"
    delays = [3, 8, 16]
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Freehub-Baslac-Check/1.0"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            try:
                err_json = json.loads(body)
            except Exception:
                err_json = {"error": {"message": body, "code": e.code}}
            err_obj = err_json.get("error", {})
            is_transient = err_obj.get("is_transient", False) or err_obj.get("code") in (1, 2, 4, 17, 32, 613, 80004)
            if (e.code in (429, 500, 502, 503, 504) or (e.code == 400 and is_transient)) and attempt < retries:
                time.sleep(delays[min(attempt, len(delays) - 1)])
                continue
            return {"_http_error": e.code, "error": err_obj}
        except Exception as exc:
            if attempt < retries:
                time.sleep(delays[min(attempt, len(delays) - 1)])
                continue
            return {"_http_error": 0, "error": {"message": str(exc)}}
    return {"_http_error": 0, "error": {"message": "Unknown error"}}


def main() -> int:
    load_dotenv(BASE_DIR / ".env")
    token = os.environ.get("META_ACCESS_TOKEN", "").strip()
    if not token:
        print("[ERROR] No se encontró META_ACCESS_TOKEN en .env.")
        print(f"        Abrí {BASE_DIR / '.env'} y pegá tu token temporal después de META_ACCESS_TOKEN=")
        return 1

    print("=" * 72)
    print("  BASLAC LATAM — VERIFICACIÓN DE CONEXIÓN META GRAPH API (ORGÁNICO)")
    print("=" * 72)

    # 1. Identidad del token
    me = graph_get("me", {"fields": "id,name"}, token)
    if "_http_error" in me:
        print(f"[ERROR] Token inválido o vencido (HTTP {me['_http_error']}): {me['error'].get('message')}")
        return 1
    print(f"\n[OK] Token activo para: {me.get('name')} (ID: {me.get('id')})")

    # 2. Permisos concedidos
    perms = graph_get("me/permissions", {}, token)
    granted = []
    if "data" in perms:
        granted = sorted([p["permission"] for p in perms["data"] if p.get("status") == "granted"])
        print(f"\nPermisos concedidos ({len(granted)}):")
        print("  " + ", ".join(granted))
        needed = [
            "pages_show_list",
            "pages_read_engagement",
            "read_insights",
            "instagram_basic",
            "instagram_manage_insights",
        ]
        missing = [p for p in needed if p not in granted]
        if missing:
            print(f"\n[AVISO] Faltan permisos recomendados: {', '.join(missing)}")
        else:
            print("\n[OK] Todos los permisos orgánicos clave de IG + FB están presentes.")
    else:
        print("\n[AVISO] No se pudo listar /me/permissions (puede ser un Page Token directo).")

    # 3. Páginas de Facebook y cuentas de Instagram Business vinculadas
    fields = (
        "id,name,username,fan_count,followers_count,access_token,"
        "instagram_business_account{id,username,name,followers_count,follows_count,media_count}"
    )
    pages = []
    seen_ids = set()
    pages_resp = graph_get("me/accounts", {"fields": fields, "limit": 100}, token)
    for p in pages_resp.get("data", []):
        pages.append(p)
        seen_ids.add(p.get("id"))

    # Consultar también Page IDs pasados por argumento (ej. páginas de Business Manager)
    extra_ids = sys.argv[1:]
    for pid in extra_ids:
        if pid in seen_ids:
            continue
        direct = graph_get(pid, {"fields": fields}, token)
        if "_http_error" in direct:
            print(f"\n[AVISO] Consulta directa a Page ID {pid} falló (HTTP {direct['_http_error']}): {direct['error'].get('message')}")
            # Reintentar sin access_token en fields (algunos tokens no devuelven page token sin business_management)
            direct2 = graph_get(
                pid,
                {
                    "fields": (
                        "id,name,username,fan_count,followers_count,"
                        "instagram_business_account{id,username,name,followers_count,follows_count,media_count}"
                    )
                },
                token,
            )
            if "_http_error" not in direct2 and direct2.get("id"):
                direct2["_no_page_token"] = True
                pages.append(direct2)
                seen_ids.add(direct2.get("id"))
            else:
                print(f"        Reintento sin page_token también falló: {direct2.get('error', {}).get('message')}")
        elif direct.get("id"):
            pages.append(direct)
            seen_ids.add(direct.get("id"))

    if not pages:
        # Fallback: tal vez el token es directamente un Page Token
        page_self = graph_get(
            "me",
            {
                "fields": (
                    "id,name,username,fan_count,followers_count,"
                    "instagram_business_account{id,username,name,followers_count,follows_count,media_count}"
                )
            },
            token,
        )
        if page_self.get("fan_count") is not None or page_self.get("instagram_business_account"):
            pages = [page_self]

    print(f"\nPáginas de Facebook detectadas: {len(pages)}")
    print("-" * 72)
    for idx, p in enumerate(pages, 1):
        ig = p.get("instagram_business_account") or {}
        has_pt = "Sí" if p.get("access_token") else "No"
        print(f"  [{idx}] FB Page: {p.get('name')} (@{p.get('username') or '-'})")
        print(f"      Page ID        : {p.get('id')} (Page Token: {has_pt})")
        print(f"      Seguidores FB  : {p.get('followers_count', p.get('fan_count', 'N/D'))}")
        if ig:
            print(f"      IG Business    : @{ig.get('username')} ({ig.get('name')})")
            print(f"      IG ID          : {ig.get('id')}")
            print(f"      Seguidores IG  : {ig.get('followers_count', 'N/D')} | Media total: {ig.get('media_count', 'N/D')}")
        else:
            print("      IG Business    : (Sin cuenta IG Business vinculada)")
        print("-" * 72)

    if not pages:
        print("[AVISO] No se encontraron páginas. Verificá que el token tenga permiso 'pages_show_list' y acceso a baslac.")
        return 1

    print("\nListo. Confirmá cuál es el Page ID y el IG ID de baslac Latam para configurar la extracción.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
