"""A stand-in for the AI services' key checks (agentos/brainsetup.py), on the real paths, so setup's
brain step can be walked through with no real key. Point Bento at it with AGENTOS_KEYCHECK_BASE.

    python fake_ai.py PORT

A key containing "good" works, one containing "nocredit" is refused for credit (402), anything
else is refused (401). It also hears: Groq's /openai/v1/audio/transcriptions and Gemini's
generateContent answer a recording with HEARD, for packaging/dev/hear-free. An OpenRouter key containing "free" is a free-tier key, and OpenRouter's model
list answers anybody, as the real one does. Every request is kept in `app.state.seen` so a test can check what was sent.
"""
import sys

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

LISTS = {
    "/v1/models": {"data": [{"id": "claude-sonnet-5-5"}, {"id": "claude-haiku-5-5"},
                            {"id": "gpt-6.1-sol"}, {"id": "gpt-6-luna"},
                            {"id": "deepseek-v4-flash"}, {"id": "kimi-k3.1-pro"}]},
    "/v1beta/models": {"models": [{"name": "models/gemini-3.8-flash"}, {"name": "models/gemini-3.6-flash"},
                                  {"name": "models/gemini-3.5-flash-lite"}]},
    "/api/v1/key": {"data": {"label": "sk-or-…", "usage": 0, "is_free_tier": False}},
    "/openai/v1/models": {"data": [{"id": "openai/gpt-oss-120b"}, {"id": "openai/gpt-oss-20b"}]},
}
# OpenRouter's public list: a free model with tools, a free one without, and a paid one
OR_MODELS = {"data": [
    {"id": "acme/small:free", "context_length": 8000, "pricing": {"prompt": "0", "completion": "0"},
     "supported_parameters": ["tools", "temperature"]},
    {"id": "acme/big:free", "context_length": 128000, "pricing": {"prompt": "0", "completion": "0"},
     "supported_parameters": ["temperature"]},
    {"id": "acme/wide:free", "context_length": 64000, "pricing": {"prompt": "0", "completion": "0"},
     "supported_parameters": ["tools"]},
    {"id": "google/gemini-3.8-flash", "context_length": 1000000,
     "pricing": {"prompt": "0.0000003", "completion": "0.0000025"}, "supported_parameters": ["tools"]},
]}


HEARD = "Bento, what time is it"


def make_app():
    app = FastAPI()
    app.state.seen = []

    @app.post("/{path:path}")
    async def any_post(path: str, request: Request):
        p = "/" + path
        key = (request.headers.get("x-goog-api-key")
               or (request.headers.get("authorization") or "").removeprefix("Bearer ").strip())
        body = await request.body()
        app.state.seen.append({"path": p, "key": key, "bytes": len(body)})
        if "good" not in key:
            return JSONResponse({"error": {"message": "invalid api key"}}, status_code=401)
        if p == "/openai/v1/audio/transcriptions" and b"RIFF" in body:
            return {"text": HEARD}
        if p.startswith("/v1beta/models/") and p.endswith(":generateContent") and b"audio/wav" in body:
            return {"candidates": [{"content": {"parts": [{"text": HEARD}]}}]}
        return JSONResponse({"error": "not found"}, status_code=404)

    @app.get("/{path:path}")
    async def any_get(path: str, request: Request):
        p = "/" + path
        key = (request.headers.get("x-api-key") or request.headers.get("x-goog-api-key")
               or (request.headers.get("authorization") or "").removeprefix("Bearer ").strip())
        app.state.seen.append({"path": p, "key": key})
        if p == "/api/v1/models":
            return OR_MODELS
        if p == "/api/v1/key" and "good" in key and "free" in key:
            return {"data": {"label": "sk-or-…", "usage": 0, "is_free_tier": True}}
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
