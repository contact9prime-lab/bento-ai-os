"""A stand-in for the Cloudflare relay (relay/cloudflare/src/index.js), speaking the same protocol,
so the Bento side can be tested on one machine. Same paths, same refusals, same limits that matter.

    python packaging/dev/cf-relay/standin.py PORT
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import secrets
import sys

from fastapi import FastAPI, Request, WebSocket
from fastapi.responses import JSONResponse
from starlette.websockets import WebSocketDisconnect

MAX_STREAMS, OPEN_WAIT = 32, 20.0


def make_app():
    app = FastAPI()
    st = {"owner": "", "door": "", "host": None, "streams": {}, "opened": 0}

    def h(s):
        return hashlib.sha256(str(s).encode()).hexdigest()

    def is_owner(headers) -> bool:
        got = (headers.get("authorization") or "").removeprefix("Bearer ").strip()
        return bool(st["owner"] and got and hmac.compare_digest(h(got), st["owner"]))

    @app.get("/status")
    async def status():
        return {"bento_relay": 1, "claimed": bool(st["owner"])}

    @app.post("/claim")
    async def claim(body: dict):
        if st["owner"]:
            return JSONResponse({"error": "already claimed"}, status_code=409)
        st.update(owner=body.get("owner", ""), door=body.get("door", ""))
        return {"ok": True}

    @app.post("/door")
    async def door(request: Request, body: dict):
        if not is_owner(request.headers):
            return JSONResponse({"error": "not the owner"}, status_code=401)
        st["door"] = body.get("door", "")
        return {"ok": True}

    @app.get("/usage")
    async def usage(request: Request):
        if not is_owner(request.headers):
            return JSONResponse({"error": "not the owner"}, status_code=401)
        return {"host": st["host"] is not None, "streams": len(st["streams"]), "opened_today": st["opened"],
                "day": "today"}

    async def pipe(a: WebSocket, b_ready: asyncio.Future):
        b = await b_ready
        try:
            while True:
                msg = await a.receive()
                if msg["type"] == "websocket.disconnect":
                    break
                if msg.get("bytes") is not None:
                    await b.send_bytes(msg["bytes"])
        except Exception:
            pass
        finally:
            for s in (a, b):
                try:
                    await s.close()
                except Exception:
                    pass

    @app.websocket("/host")
    async def host(ws: WebSocket):
        if not is_owner(ws.headers):
            await ws.close(code=4401)
            return
        await ws.accept()
        st["host"] = ws
        try:
            while True:
                await ws.receive_text()
        except (WebSocketDisconnect, Exception):
            pass
        finally:
            if st["host"] is ws:
                st["host"] = None

    @app.websocket("/dial")
    async def dial(ws: WebSocket):
        if not st["door"] or not hmac.compare_digest(h(ws.query_params.get("door", "")), st["door"]):
            await ws.close(code=4403)
            return
        if st["host"] is None or len(st["streams"]) >= MAX_STREAMS:
            await ws.close(code=4503)
            return
        await ws.accept()
        sid = secrets.token_hex(16)
        fut = asyncio.get_running_loop().create_future()
        st["streams"][sid] = fut
        st["opened"] += 1
        await st["host"].send_text(json.dumps({"open": sid, "from": ws.client.host if ws.client else ""}))
        try:
            await asyncio.wait_for(asyncio.shield(fut), OPEN_WAIT)
        except asyncio.TimeoutError:
            st["streams"].pop(sid, None)
            await ws.close(code=4008)
            return
        mine = asyncio.get_running_loop().create_future()
        mine.set_result(fut.result())
        back = asyncio.get_running_loop().create_future()
        back.set_result(ws)
        fut.result().state.back = back
        await pipe(ws, mine)
        st["streams"].pop(sid, None)

    @app.websocket("/accept")
    async def accept(ws: WebSocket):
        sid = ws.query_params.get("sid", "")
        if not is_owner(ws.headers) or sid not in st["streams"]:
            await ws.close(code=4404)
            return
        await ws.accept()
        st["streams"][sid].set_result(ws)
        while not hasattr(ws.state, "back"):
            await asyncio.sleep(0.01)
        await pipe(ws, ws.state.back)

    app.state.st = st
    return app


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(make_app(), host="127.0.0.1", port=int(sys.argv[1]), log_level="warning")
