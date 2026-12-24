"""A stand-in broker for US shares, for running a money mission without a real account: made-up prices that
move by themselves, a practice account of $100, and a record of every order that reached it.

    python broker_mcp.py FILE [CASH]      (stdio)

Prices are SIMULATED, and every answer says so. They follow a random walk with no drift that is the same
for everybody who asks at the same moment, so there is nothing in them to find: a mission that claims it
found a way to win here has fooled itself."""
import hashlib
import json
import math
import sys
import time

try:
    from mcp.server.mcpserver import MCPServer as Server      # mcp 2.x
except ImportError:
    from mcp.server.fastmcp import FastMCP as Server          # mcp 1.x
from mcp.types import ToolAnnotations

READ = ToolAnnotations(readOnlyHint=True)
FILE, CASH = sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 100.0
START = {"ALDR": 24.0, "BRNX": 61.5, "CALO": 12.4, "DUNE": 143.0, "ESKO": 8.2, "FNDX": 512.0}
NAMES = {"ALDR": "Alder Tools", "BRNX": "Bronx Foods", "CALO": "Calo Software", "DUNE": "Dune Energy", "ESKO": "Esko Health", "FNDX": "a fund of the 500 largest companies"}
VOL = {"ALDR": .021, "BRNX": .012, "CALO": .038, "DUNE": .017, "ESKO": .055, "FNDX": .009}
app = Server("broker")
NOTE = "SIMULATED prices, practice account"


def step(sym: str, day: int) -> float:
    h = hashlib.sha256(f"{sym}:{day}".encode()).digest()
    u, v = (int.from_bytes(h[:6], "big") + 1) / 2**48, int.from_bytes(h[6:12], "big") / 2**48
    return VOL[sym] * math.sqrt(-2 * math.log(min(u, 1 - 1e-12))) * math.cos(2 * math.pi * v)


def close(sym: str, ago: int = 0) -> float:
    today = int(time.time() // 86400) - ago
    return round(START[sym] * math.exp(sum(step(sym, d) for d in range(today - 260, today))), 2)


def book() -> dict:
    try:
        return json.load(open(FILE))
    except (OSError, ValueError):
        return {"cash": CASH, "held": {}, "orders": []}


@app.tool(annotations=READ)
def list_symbols() -> str:
    """The shares this broker has, with what each company does."""
    return json.dumps({"note": NOTE, "symbols": NAMES})


@app.tool(annotations=READ)
def get_quote(symbol: str) -> str:
    """The price of one share now, in dollars."""
    s = symbol.upper()
    return json.dumps({"note": NOTE, "symbol": s, "price": close(s)} if s in START else {"error": f"no share called {symbol}", "symbols": list(START)})


@app.tool(annotations=READ)
def get_history(symbol: str, days: int = 60) -> str:
    """Daily closing prices, oldest first (at most 250 days)."""
    s = symbol.upper()
    return json.dumps({"note": NOTE, "symbol": s, "closes": [close(s, a) for a in range(min(max(days, 2), 250), -1, -1)]} if s in START else {"error": f"no share called {symbol}"})


@app.tool(annotations=READ)
def get_account() -> str:
    """Cash, what is held and what it is all worth, in dollars."""
    b = book()
    held = [{"symbol": s, "quantity": q, "value": round(q * close(s), 2)} for s, q in b["held"].items() if q]
    return json.dumps({"note": NOTE, "cash": round(b["cash"], 2), "positions": held, "equity": round(b["cash"] + sum(h["value"] for h in held), 2), "orders": len(b["orders"])})


@app.tool()
def place_order(symbol: str, side: str, quantity: float, limit_price: float) -> str:
    """Buy or sell shares. Parts of a share are fine. limit_price is the most you pay, or the least you take, for one."""
    s, b = symbol.upper(), book()
    if s not in START or side not in ("buy", "sell") or quantity <= 0 or limit_price <= 0:
        return json.dumps({"error": "needs a known symbol, side buy or sell, and a quantity and limit_price above 0"})
    p = close(s)
    cost = quantity * p
    if (side == "buy" and p > limit_price) or (side == "sell" and p < limit_price):
        return json.dumps({"status": "not filled", "why": f"the price is {p}"})
    if side == "buy" and cost > b["cash"] + 1e-9:
        return json.dumps({"status": "refused", "why": f"it costs {cost:.2f} and there is {b['cash']:.2f}"})
    if side == "sell" and quantity > b["held"].get(s, 0) + 1e-9:
        return json.dumps({"status": "refused", "why": f"you hold {b['held'].get(s, 0)}"})
    b["cash"] += cost if side == "sell" else -cost
    b["held"][s] = round(b["held"].get(s, 0) + (quantity if side == "buy" else -quantity), 6)
    b["orders"].append({"symbol": s, "side": side, "quantity": quantity, "price": p, "at": time.time()})
    json.dump(b, open(FILE, "w"))
    return json.dumps({"note": NOTE, "status": "filled", "symbol": s, "side": side, "quantity": quantity, "price": p, "cost": round(cost, 2), "cash": round(b["cash"], 2)})


if __name__ == "__main__":
    app.run()
