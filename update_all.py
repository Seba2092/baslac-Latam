#!/usr/bin/env python3
"""
update_all.py — Orquestador mensual para el Dashboard baslac Latam.

Uso mensual (cuando agregás un mes nuevo con token temporal en .env):
  python update_all.py --month 2026-12

Solo importar CSVs de un mes y recompilar dashboard (sin token):
  python update_all.py --month 2026-11 --skip-fetch

Solo recompilar dashboard HTML/dist desde los snapshots ya congelados:
  python update_all.py --build-only
"""

import argparse
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def run_step(script: str, extra_args: list) -> int:
    cmd = [sys.executable, str(BASE_DIR / script), *extra_args]
    print(f"\n>>> Ejecutando: {' '.join(cmd)}")
    res = subprocess.run(cmd, cwd=str(BASE_DIR))
    return res.returncode


def main() -> int:
    parser = argparse.ArgumentParser(description="Orquestador mensual Dashboard baslac Latam")
    parser.add_argument("--month", help="Mes objetivo YYYY-MM (ej. 2026-11)")
    parser.add_argument("--skip-fetch", action="store_true", help="Omitir extracción de Meta API")
    parser.add_argument("--build-only", action="store_true", help="Solo compilar dist/index.html")
    args = parser.parse_args()

    if not args.build_only:
        if not args.month:
            print("[ERROR] Indicá --month YYYY-MM o --build-only")
            return 1
        if not args.skip_fetch:
            rc = run_step("fetch_meta_data.py", ["--month", args.month])
            if rc != 0:
                return rc
        rc = run_step("import_metricool.py", ["--month", args.month])
        if rc != 0:
            return rc

    rc = run_step("build_dashboard.py", [])
    if rc != 0:
        return rc

    print("\n[OK] Dashboard compilado en dist/index.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())
