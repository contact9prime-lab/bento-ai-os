"""A stand-in for the AI services' key checks (agentos/brainsetup.py), on the real paths, so setup's
brain step can be walked through with no real key. Point Bento at it with AGENTOS_KEYCHECK_BASE.

    python fake_ai.py PORT

A key containing "good" works, one containing "nocredit" is refused for credit (402), anything
else is refused (401). Every request is kept in `app.state.seen` so a test can check what was sent.
"""
import sys

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

LISTS = {
    "/v1/models": {"data": [{"id": "claude-sonnet-5-5"}, {"id": "claude-haiku-5-5"},
                            {"id": "gpt-6.1-sol"}, {"id": "gpt-6-luna"},
                            {"id": "deepseek-v4-flash"}, {"id": "kimi-k3.1-pro"}]},
    "/v1beta/models": {"models": [{"name": "models/gemini-3.8-flash"}, {"name": "models/gemini-3.6-flash"}]},
    "/api/v1/key": {"data": {"label": "sk-or-…", "usage": 0}},
}


def make_app():
    app = FastAPI()
    app.state.seen = []

    @app.get("/{path:path}")
    async def any_get(path: str, request: Request):
        p = "/" + path
        key = (request.headers.get("x-api-key") or request.headers.get("x-goog-api-key")
               or (request.headers.get("authorization") or "").removeprefix("Bearer ").strip())
        app.state.seen.append({"path": p, "key": key})
        if p not in LISTS:
            return JSONResponse({"error": "not found"}, status_code=404)
        if "good" in key:
            return LISTS[p]
        if "nocredit" in key:
            return JSONResponse({"error": {"message": "insufficient credit"}}, status_code=402)
        return JSONResponse({"error": {"message": "invalid x-api-key"}}, status_code=401)

    return app


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(make_app(), host="127.0.0.1", port=int(sys.argv[1]), log_level="warning")
