import os
import httpx
from fastapi import FastAPI, Request, Response, HTTPException

AUTH = os.getenv("AUTH_URL", "http://localhost:8001")
OFFER = os.getenv("OFFER_URL", "http://localhost:8002")
ASSIGN = os.getenv("ASSIGNMENT_URL", "http://localhost:8003")
FOLLOW = os.getenv("FOLLOWUP_URL", "http://localhost:8004")
GRADES = os.getenv("GRADES_URL", "http://localhost:8005")
WELLBEING = os.getenv("WELLBEING_URL", "http://localhost:8006")

ROUTES = {
    "auth": AUTH, "offers": OFFER,
    "applications": ASSIGN, "assignments": ASSIGN,
    "followups": FOLLOW,
    "grades": GRADES,
    "wellbeing": WELLBEING,
}

app = FastAPI(title="API Gateway")
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(CORSMiddleware, allow_origins=["*"],
                   allow_methods=["*"], allow_headers=["*"])

@app.api_route("/{full_path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def proxy(full_path: str, request: Request):
    base = ROUTES.get(full_path.split("/")[0])
    if not base:
        raise HTTPException(404, "Route inconnue")
    headers = {k: v for k, v in request.headers.items()
               if k.lower() not in ("host", "content-length")}
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            r = await client.request(request.method, f"{base}/{full_path}",
                                     params=request.query_params,
                                     content=await request.body(), headers=headers)
    except httpx.HTTPError:
        raise HTTPException(503, "Service indisponible")
    return Response(r.content, r.status_code, media_type=r.headers.get("content-type"))