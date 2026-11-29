import asyncio
import os
import time
import uuid
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request, Response, HTTPException
from fastapi.middleware.cors import CORSMiddleware

SERVICES = {
    "auth-service": os.getenv("AUTH_URL", "http://localhost:8001"),
    "offer-service": os.getenv("OFFER_URL", "http://localhost:8002"),
    "assignment-service": os.getenv("ASSIGNMENT_URL", "http://localhost:8003"),
    "followup-service": os.getenv("FOLLOWUP_URL", "http://localhost:8004"),
    "grades-service": os.getenv("GRADES_URL", "http://localhost:8005"),
    "wellbeing-service": os.getenv("WELLBEING_URL", "http://localhost:8006"),
}

# premier segment du chemin -> service
ROUTES = {
    "auth": SERVICES["auth-service"], "offers": SERVICES["offer-service"],
    "applications": SERVICES["assignment-service"], "assignments": SERVICES["assignment-service"],
    "followups": SERVICES["followup-service"],
    "grades": SERVICES["grades-service"],
    "wellbeing": SERVICES["wellbeing-service"],
}

# en-têtes de réponse relayés au client (les autres sont propres à la connexion interne)
PASS_HEADERS = ("content-type", "cache-control", "content-disposition", "location")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # un seul client HTTP réutilisé : connexions persistantes, moins de latence
    app.state.client = httpx.AsyncClient(timeout=15)
    yield
    await app.state.client.aclose()


app = FastAPI(title="API Gateway", description="Point d'entrée unique de la plateforme.",
              lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("CORS_ORIGINS", "*").split(","),
                   allow_methods=["*"], allow_headers=["*"],
                   expose_headers=["X-Request-ID", "X-Response-Time", "X-Upstream"])


@app.get("/health")
async def health():
    """État de chaque microservice, interrogé en parallèle."""
    async def probe(name: str, url: str):
        t = time.perf_counter()
        try:
            r = await app.state.client.get(f"{url}/health", timeout=3)
            body = r.json() if r.status_code == 200 else {}
            return {"service": name, "status": body.get("status", "down"), "db": body.get("db"),
                    "latency_ms": round((time.perf_counter() - t) * 1000, 1)}
        except (httpx.HTTPError, ValueError):
            return {"service": name, "status": "down", "db": None, "latency_ms": None}

    results = await asyncio.gather(*(probe(n, u) for n, u in SERVICES.items()))
    up = sum(r["status"] == "ok" for r in results)
    return {"gateway": "ok", "services_up": up, "services_total": len(results),
            "status": "ok" if up == len(results) else "degraded", "services": results}


@app.api_route("/{full_path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def proxy(full_path: str, request: Request):
    segments = full_path.strip("/").split("/")
    # défense en profondeur : aucune route interne n'est jamais exposée
    if "internal" in segments:
        raise HTTPException(404, "Route inconnue")
    base = ROUTES.get(segments[0])
    if not base:
        raise HTTPException(404, "Route inconnue")

    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    headers = {k: v for k, v in request.headers.items()
               if k.lower() not in ("host", "content-length", "x-service-key")}
    headers["X-Request-ID"] = request_id
    started = time.perf_counter()
    try:
        r = await app.state.client.request(request.method, f"{base}/{full_path}",
                                           params=request.query_params,
                                           content=await request.body(), headers=headers)
    except httpx.HTTPError:
        raise HTTPException(503, "Service indisponible")
    elapsed = f"{(time.perf_counter() - started) * 1000:.1f}ms"

    out_headers = {k: v for k, v in r.headers.items() if k.lower() in PASS_HEADERS}
    out_headers.update({"X-Request-ID": request_id, "X-Response-Time": elapsed,
                        "X-Upstream": segments[0]})
    return Response(r.content, r.status_code, headers=out_headers)
