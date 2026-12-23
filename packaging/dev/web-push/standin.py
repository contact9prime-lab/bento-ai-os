"""A push service and the browsers on it, for the tests and the live run.

Real enough to be wrong at: it checks the VAPID signature with the key the request names, keeps
the bytes it was sent, and each `Browser` opens its own the way a browser does (RFC 8291). The
machine reaches it only because AGENTOS_PUSH_HOSTS names its host and port."""
import base64
import http.server
import json
import os
import sys
import threading
import time
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from agentos import webpush  # noqa: E402


def vapid_claims(header: str) -> dict:
    """The claims of an Authorization header whose signature holds, or raises."""
    parts = dict(p.strip().split("=", 1) for p in header.removeprefix("vapid ").split(","))
    head, claims, sig = parts["t"].split(".")
    raw = webpush.unb64(sig)
    key = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), webpush.unb64(parts["k"]))
    key.verify(encode_dss_signature(int.from_bytes(raw[:32], "big"), int.from_bytes(raw[32:], "big")),
               f"{head}.{claims}".encode(), ec.ECDSA(hashes.SHA256()))
    return {**json.loads(webpush.unb64(claims)), "_alg": json.loads(webpush.unb64(head))["alg"], "_k": parts["k"]}


class Browser:
    def __init__(self, service, name):
        self.service, self.path = service, f"/push/{name}"
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.auth = base64.urlsafe_b64encode(os.urandom(16)).rstrip(b"=").decode()

    @property
    def subscription(self) -> dict:
        return {"endpoint": self.service.base + self.path,
                "keys": {"p256dh": webpush.b64(webpush._raw_public(self.key.public_key())), "auth": self.auth}}

    @property
    def id(self) -> str:
        return webpush.device_id(self.service.base + self.path)

    def got(self) -> list[dict]:
        return [json.loads(webpush.decrypt(r["body"], self.key, self.auth))
                for r in list(self.service.requests) if r["path"] == self.path]

    def wait(self, n: int, seconds: float = 8.0) -> list[dict]:
        end = time.time() + seconds
        while time.time() < end and len(self.got()) < n:
            time.sleep(.05)
        return self.got()


class PushService:
    def __init__(self, port: int = 0):
        self.requests, self.answer = [], {}          # path -> the status to give instead of 201
        me = self

        class H(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                status = me.answer.get(self.path, 201)
                try:
                    claims = vapid_claims(self.headers.get("Authorization", ""))
                except (InvalidSignature, KeyError, ValueError):
                    claims, status = {}, 403
                me.requests.append({"path": self.path, "body": body, "headers": dict(self.headers), "claims": claims})
                self.send_response(status)
                if 300 <= status < 400:
                    self.send_header("Location", me.base + "/elsewhere")
                self.send_header("Content-Length", "0")
                self.end_headers()

            def log_message(self, *a):
                pass
        self.http = http.server.ThreadingHTTPServer(("127.0.0.1", port), H)
        self.port = self.http.server_address[1]
        self.base = f"http://127.0.0.1:{self.port}"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def browser(self, name: str) -> Browser:
        return Browser(self, name)

    def close(self):
        self.http.shutdown()
        self.http.server_close()
