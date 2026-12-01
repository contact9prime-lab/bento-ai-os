// The Bento relay. It pairs two outbound WebSockets and copies bytes between them; the bytes are
// the two Bentos' own TLS, so this code never sees what they say. One Durable Object ("hub") holds
// the owner's control socket and every stream. Protocol 1 (agentos/cfrelay.py is the other side):
//   GET  /status                      {bento_relay:1, claimed}
//   POST /claim   {owner, door}        first caller wins; both are SHA-256 hex of secrets it keeps
//   POST /door    {door}   (owner)     a new door code: old addresses stop working
//   GET  /usage            (owner)     {host, streams, opened_today, day}
//   WS   /host             (owner)     control: the relay sends {"open": sid, "from": ip}
//   WS   /accept?sid=      (owner)     the owner's side of one stream
//   WS   /dial?door=                   anyone holding the door code: the other side of one stream
import { DurableObject } from "cloudflare:workers";

const PROTOCOL = 1;
const MAX_STREAMS = 32;         // open at once
const MAX_FRAME = 256 * 1024;   // bytes in one message
const MAX_BUFFER = 512 * 1024;  // bytes held for a stream whose other side hasn't arrived
const OPEN_WAIT_MS = 20000;     // a dial nobody accepts is closed after this
const MAX_DIALS_A_DAY = 20000;  // a ceiling under the free plan, so a flood can't spend all of it

export default {
  async fetch(request, env) {
    const hub = env.HUB.get(env.HUB.idFromName("hub"));
    return hub.fetch(request);
  },
};

async function sha256(s) {
  const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(String(s)));
  return [...new Uint8Array(d)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

function same(a, b) {                          // constant time for equal lengths
  if (typeof a !== "string" || typeof b !== "string" || a.length !== b.length) return false;
  let x = 0;
  for (let i = 0; i < a.length; i++) x |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return x === 0;
}

const json = (body, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

const hex = (n) => [...crypto.getRandomValues(new Uint8Array(n))].map((b) => b.toString(16).padStart(2, "0")).join("");

export class Hub extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.held = new Map();                      // sid -> [chunks] from the dialler before accept
    this.timers = new Map();
  }

  async owner(request) {
    const want = await this.ctx.storage.get("owner");
    const got = (request.headers.get("Authorization") || "").replace(/^Bearer\s+/i, "");
    return !!want && !!got && same(await sha256(got), want);
  }

  async day() {
    const today = new Date().toISOString().slice(0, 10);
    const d = (await this.ctx.storage.get("day")) || { day: today, n: 0 };
    return d.day === today ? d : { day: today, n: 0 };
  }

  async fetch(request) {
    const url = new URL(request.url);
    const path = url.pathname.replace(/\/+$/, "") || "/";
    const ws = request.headers.get("Upgrade") === "websocket";

    if (path === "/status" && !ws) {
      return json({ bento_relay: PROTOCOL, claimed: !!(await this.ctx.storage.get("owner")) });
    }
    if (path === "/claim" && request.method === "POST") {
      if (await this.ctx.storage.get("owner")) return json({ error: "already claimed" }, 409);
      const b = await request.json().catch(() => ({}));
      if (!/^[0-9a-f]{64}$/.test(b.owner || "") || !/^[0-9a-f]{64}$/.test(b.door || ""))
        return json({ error: "a claim carries two SHA-256 hashes" }, 400);
      await this.ctx.storage.put({ owner: b.owner, door: b.door });
      return json({ ok: true });
    }
    if (path === "/door" && request.method === "POST") {
      if (!(await this.owner(request))) return json({ error: "not the owner" }, 401);
      const b = await request.json().catch(() => ({}));
      if (!/^[0-9a-f]{64}$/.test(b.door || "")) return json({ error: "a door is a SHA-256 hash" }, 400);
      await this.ctx.storage.put("door", b.door);
      return json({ ok: true });
    }
    if (path === "/usage" && !ws) {
      if (!(await this.owner(request))) return json({ error: "not the owner" }, 401);
      const d = await this.day();
      return json({ host: this.ctx.getWebSockets("host").length > 0,
                    streams: this.ctx.getWebSockets("dial").length, opened_today: d.n, day: d.day });
    }
    if (!ws) return json({ error: "not found" }, 404);

    if (path === "/host") {
      if (!(await this.owner(request))) return new Response("not the owner", { status: 401 });
      for (const old of this.ctx.getWebSockets("host")) old.close(4000, "replaced by a newer connection");
      return this.accept(["host"]);
    }
    if (path === "/accept") {
      if (!(await this.owner(request))) return new Response("not the owner", { status: 401 });
      const sid = url.searchParams.get("sid") || "";
      const dial = this.ctx.getWebSockets("d:" + sid)[0];
      if (!/^[0-9a-f]{32}$/.test(sid) || !dial) return new Response("no such stream", { status: 404 });
      const res = this.accept(["acc", "a:" + sid]);
      const sock = this.ctx.getWebSockets("a:" + sid)[0];
      for (const chunk of this.held.get(sid) || []) sock.send(chunk);
      this.held.delete(sid);
      clearTimeout(this.timers.get(sid));
      this.timers.delete(sid);
      return res;
    }
    if (path === "/dial") {
      const want = await this.ctx.storage.get("door");
      if (!want || !same(await sha256(url.searchParams.get("door") || ""), want))
        return new Response("wrong code", { status: 403 });
      const host = this.ctx.getWebSockets("host")[0];
      if (!host) return new Response("the Bento isn't connected", { status: 503 });
      const d = await this.day();
      if (this.ctx.getWebSockets("dial").length >= MAX_STREAMS || d.n >= MAX_DIALS_A_DAY)
        return new Response("busy", { status: 429 });
      await this.ctx.storage.put("day", { day: d.day, n: d.n + 1 });
      const sid = hex(16);
      const res = this.accept(["dial", "d:" + sid]);
      this.held.set(sid, []);
      this.timers.set(sid, setTimeout(() => this.drop(sid, 4008, "nobody answered"), OPEN_WAIT_MS));
      host.send(JSON.stringify({ open: sid, from: request.headers.get("CF-Connecting-IP") || "" }));
      return res;
    }
    return new Response("not found", { status: 404 });
  }

  accept(tags) {
    const pair = new WebSocketPair();
    this.ctx.acceptWebSocket(pair[1], tags);
    return new Response(null, { status: 101, webSocket: pair[0] });
  }

  partner(ws) {
    const tags = this.ctx.getTags(ws);
    for (const t of tags) {
      if (t.startsWith("d:")) return { sid: t.slice(2), other: this.ctx.getWebSockets("a:" + t.slice(2))[0], dialler: true };
      if (t.startsWith("a:")) return { sid: t.slice(2), other: this.ctx.getWebSockets("d:" + t.slice(2))[0], dialler: false };
    }
    return null;
  }

  drop(sid, code, why) {
    for (const s of [...this.ctx.getWebSockets("d:" + sid), ...this.ctx.getWebSockets("a:" + sid)])
      try { s.close(code, why); } catch (e) {}
    this.held.delete(sid);
    clearTimeout(this.timers.get(sid));
    this.timers.delete(sid);
  }

  async webSocketMessage(ws, msg) {
    const p = this.partner(ws);
    if (!p) return;                               // the host's control socket: pings only
    const size = typeof msg === "string" ? msg.length : msg.byteLength;
    if (size > MAX_FRAME) return this.drop(p.sid, 1009, "too big");
    if (p.other) return p.other.send(msg);
    if (p.dialler) {                              // the owner's side hasn't arrived yet: hold it
      const held = this.held.get(p.sid) || [];
      held.push(msg);
      if (held.reduce((n, c) => n + (typeof c === "string" ? c.length : c.byteLength), 0) > MAX_BUFFER)
        return this.drop(p.sid, 1009, "too much before the other side arrived");
      this.held.set(p.sid, held);
    }
  }

  async webSocketClose(ws) {
    const p = this.partner(ws);
    if (p) this.drop(p.sid, 1000, "the other side closed");
  }

  async webSocketError(ws) {
    await this.webSocketClose(ws);
  }
}
