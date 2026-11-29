"""Lance toute la plateforme en une seule commande (sans Docker).

    python scripts/run_all.py            # 6 services + gateway + console Streamlit
    python scripts/run_all.py --no-ui    # uniquement l'API
    python scripts/run_all.py --seed     # + données de démonstration

Sans fichier .env, la plateforme démarre en « mode démo » : chaque service garde
sa base en mémoire (mongomock). Aucune installation de MongoDB n'est nécessaire,
mais les données sont perdues à l'arrêt. Avec un MONGO_URI dans .env, les
services utilisent MongoDB (Atlas ou local) comme en production.
"""
import argparse
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
SERVICES = [("auth-service", 8001), ("offer-service", 8002), ("assignment-service", 8003),
            ("followup-service", 8004), ("grades-service", 8005), ("wellbeing-service", 8006),
            ("api-gateway", 8000)]
COLORS = ["\033[94m", "\033[93m", "\033[95m", "\033[96m", "\033[92m", "\033[91m", "\033[97m"]
RESET = "\033[0m"


def env() -> dict:
    load_dotenv(ROOT / ".env")
    e = dict(os.environ)
    e.setdefault("MONGO_URI", "mongomock://localhost")
    e.setdefault("JWT_SECRET", "dev-secret-a-changer-en-production")
    e.setdefault("SERVICE_KEY", "dev-service-key-a-changer")
    e.setdefault("PYTHONUNBUFFERED", "1")
    for name, port in SERVICES[:-1]:
        key = name.split("-")[0].upper()  # AUTH, OFFER, ASSIGNMENT, ...
        e.setdefault(f"{key}_URL", f"http://localhost:{port}")
    return e


def wait_ready(timeout: float = 40) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        try:
            if httpx.get("http://localhost:8000/health", timeout=2).json()["status"] == "ok":
                return True
        except Exception:
            pass
        time.sleep(0.5)
    return False


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--no-ui", action="store_true", help="ne pas lancer la console Streamlit")
    ap.add_argument("--seed", action="store_true", help="injecter les données de démonstration")
    ap.add_argument("--quiet", action="store_true", help="masquer les logs des services")
    args = ap.parse_args()

    def stop(*_):
        raise KeyboardInterrupt
    # un arrêt « poli » (kill, CI, pytest) arrête aussi les services lancés
    signal.signal(signal.SIGTERM, stop)

    e = env()
    demo = e["MONGO_URI"].startswith("mongomock://")
    print(f"\n🎓 IDL-DOS Campus · mode {'démo (base en mémoire)' if demo else 'MongoDB'}\n")

    procs = []
    out = subprocess.DEVNULL if args.quiet else None
    for i, (name, port) in enumerate(SERVICES):
        print(f"  {COLORS[i]}▶ {name:<20}{RESET} http://localhost:{port}")
        procs.append(subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "main:app", "--port", str(port), "--log-level", "warning"],
            cwd=ROOT / "services" / name, env=e, stdout=out, stderr=out))

    try:
        if not wait_ready():
            print("\n❌ La gateway ne répond pas : vérifiez les logs ci-dessus.")
            raise KeyboardInterrupt
        print("\n✅ Les 7 services sont prêts · Swagger : http://localhost:8001/docs (un par port)")

        if args.seed:
            subprocess.run([sys.executable, str(ROOT / "scripts" / "seed_demo.py")], env=e, check=False)

        if not args.no_ui:
            print("🖥️  Console : http://localhost:8501\n")
            procs.append(subprocess.Popen(
                [sys.executable, "-m", "streamlit", "run", str(ROOT / "ui" / "app.py"),
                 "--server.headless", "true", "--server.port", "8501"],
                cwd=ROOT, env=e, stdout=out, stderr=out))
        print("Ctrl+C pour tout arrêter.\n")
        while all(p.poll() is None for p in procs):
            time.sleep(1)
        print("\n⚠️  Un service s'est arrêté, arrêt de la plateforme.")
    except KeyboardInterrupt:
        pass
    finally:
        for p in procs:
            if p.poll() is None:
                p.terminate()
        for p in procs:
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()
        print("Plateforme arrêtée.")


if __name__ == "__main__":
    main()
