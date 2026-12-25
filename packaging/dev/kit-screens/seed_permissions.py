"""What a few weeks of deciding leaves behind, for the pictures of Permissions and Oversight: remembered
yeses, what was asked and refused, a mission's own rules, an app waiting for its review, and one held.
Run by shots.py in the throwaway home, after its own seed and before the server starts."""
import json
import random
import time

from agentos import config, fabric
from agentos.memory import Store

st, cfg, now = Store(), config.load_config(), time.time()
fabric.seed_builtins(cfg, st)
chat = next((c["id"] for c in st.list_conversations() if c["title"].startswith("Prices")), "")
apps = {a["name"]: a["id"] for a in st.list_apps()}
ids = list(apps.values())
W = cfg["workspace"]


def grant(kind, pid, action, res, days=0.0, **kw):
    gid = st.add_grant(kind, pid, action, res, **kw)
    st.db.execute("UPDATE grants SET created_at=? WHERE id=?", (now - days * 86400, gid))


card = {"source_ref": "card", "note": "allowed until revoked from the desktop"}
grant("user", "", "tool.use", "tool:run_command git status*", 9, **card)
grant("user", "", "tool.use", "tool:run_command npm test*", 4, **card)
grant("user", "", "net.fetch", "net:https://paperlane.example/*", 2, **card)
grant("user", "", "fs.write", f"fs:{W}/notes/*", .1, source_ref="conv:" + chat, expires_at=now + 7 * 3600)
grant("subagent", "researcher", "tool.use", "tool:browser_click*", 1, **card)
grant("user", "", "mail.send", "mail:*", 12, effect="deny", note="written by hand")
grant("subagent", "researcher", "agent.message", "agent:subagent/writer", 6, source="matrix")
grant("subagent", "writer", "agent.message", "agent:subagent/researcher", 6, source="matrix")
for a, r in (("net.fetch", "net:https://rival.example/pricing*"), ("tool.use", "tool:remember*"), ("memory.write", "memory:*"), ("agent.invoke", "agent:subagent/researcher")):
    grant("flow", "price-watch", a, r, 20, source="definition", source_ref="flow:price-watch")
grant("flow", "price-watch", "fs.write", "fs:*", 20, effect="deny", source="definition", source_ref="flow:price-watch")
if len(ids) > 2:
    for r in ("tool:llm_generate*", "tool:notify*"):
        grant("app", ids[0], "tool.use", r, 15, source="manifest")
    grant("app", ids[0], "app.data.*", f"app:{ids[0]}", 15, source="manifest")
    st.set_app_manifest(ids[0], json.dumps({"name": list(apps)[0], "permissions": []}), "approved")
    st.set_app_manifest(ids[1], json.dumps({"name": list(apps)[1], "description": "Keeps a list of what to post and when.", "permissions": [
        {"action": "tool.use", "resource": "tool:llm_generate*", "reason": "Writes the first draft", "required": True},
        {"action": "net.fetch", "resource": "net:https://calendar.example/*", "reason": "Reads the holidays", "required": False}],
        "database": {"tables": {"posts": {"title": "text", "day": "date"}}}}), "proposed")
    st.quarantine_add("app", ids[2], "too many calls in a short time", label=list(apps)[2], evidence={"count": 74, "class": "llm", "window": 60, "allowed": 30, "tool": "llm_generate"})
    old = st.quarantine_add("subagent", "writer", "asked for the same file again and again", label="writer")
    st.quarantine_release(old, "once")

rnd = random.Random(7)
ALLOW = [("user", "", "fs.read", f"fs:{W}/prices.csv"), ("user", "", "tool.use", "tool:recall"), ("user", "", "fs.write", f"fs:{W}/documents/proposal.docx"),
         ("subagent", "researcher", "net.fetch", "net:https://rival.example/pricing"), ("subagent", "writer", "fs.read", f"fs:{W}/notes/courier.md"),
         ("flow", "price-watch-master", "agent.invoke", "agent:subagent/researcher"), ("app", ids[0] if ids else "", "tool.use", "tool:llm_generate"),
         ("user", "", "tool.use", "tool:run_command git status --short"), ("user", "", "memory.write", "memory:")]
ASK = [("user", "", "tool.use", "tool:run_command npm install sharp", "ok", "It downloads a package and runs its install step."),
       ("user", "", "mail.send", "mail:dana@cornershop.example", "ok", "Sending a message is always asked."),
       ("subagent", "researcher", "browser.commit", "site:rival.example", "denied", "It would press “Book a demo” on a page."),
       ("user", "", "fs.write", f"fs:{W}/prices.csv", "ok", "It read a web page in this turn, so a change is asked.")]
DENY = [("subagent", "researcher", "fs.write", "fs:/etc/hosts", "hard-block", "A system file. Nothing in Bento may write there."),
        ("app", ids[2] if len(ids) > 2 else "", "tool.use", "tool:llm_generate", "quarantined", "It is held until you decide."),
        ("flow", "price-watch-master", "fs.write", f"fs:{W}/prices.csv", "rule", "The mission was not given this.")]
rows = []
for d in range(14):
    for _ in range(rnd.randint(4, 22)):
        rows.append((now - d * 86400 - rnd.randint(600, 60000), rnd.choice(ALLOW) + ("ok", ""), "allow"))
for i, a in enumerate(ASK):
    rows.append((now - 1500 - i * 9000, a, "ask"))
for i, a in enumerate(DENY):
    for k in range(3 - i):
        rows.append((now - 4000 - i * 14000 - k * 300, (*a[:4], "", a[5], a[4]), "deny"))
rows.sort(key=lambda r: r[0])
real = time.time
for ts, r, eff in rows:                    # the ledger is chained, so each row is written at its own moment
    time.time = lambda t=ts: t
    aid = st.audit_add(principal_kind=r[0], principal_id=r[1], surface="api" if r[0] == "app" else "task" if r[0] == "flow" else "gui", action=r[2], resource=r[3], effect=eff,
                       rule=r[6] if len(r) > 6 else "default", risk="safe" if eff == "allow" else "risky", reason=r[5], conversation_id=chat if r[0] == "user" else "")
    if r[4]:
        st.audit_finish(aid, r[4], duration_ms=rnd.randint(20, 900))
time.time = real
st.db.commit()
