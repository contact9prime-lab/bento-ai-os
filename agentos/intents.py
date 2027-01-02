"""Start from what you want: one sentence in, one plan back, one yes (docs/design/intent-first.md).

Asked for as "it all starts with the intent: who are you, what do you want to do, where do you want
to go with it … we have built the building blocks, now integrate them based on the user's intent",
and "nothing underlying should be compromised; they can only get better".

A template is a ready answer to "what do you want to do?" for one kind of work. It stores nothing
of its own and makes nothing by itself:

- the company, its people and its missions are an industry pack, made by `industries.install`
  (so through companypack and company.apply, switched off, with no grant);
- the goal is `goals.create`, with steps the person saw on the card;
- the rules are the company's principles (`company.update_profile`);
- services, projects and apps are NAMED on the card and made later through their own doors
  (Connectors, Projects, App Studio). This module connects, builds and permits nothing.

What it adds is the matching (plain code, whole words), at most three questions with answers to
tap, the goal for those answers, and the card. `plan()` is what `start()` makes: one computation.

The intent itself is kept on the company (`cfg["company"]["intent"]`), so it parks and comes back
with it, and the person's own words are the company's objective, which every agent working for
that company already hears.

No HTTP and no asyncio: `bento intent` works with the server down. No AI is asked anywhere here.
"""
from __future__ import annotations

import re
import time

from . import company as companymod
from . import goals as goalsmod
from . import industries
from . import office as officemod

#: How the person stands in the work. It shapes the goal and the words; it never adds a permission.
ROLES = {
    "owner": {"label": "It's my own business",
              "words": r"\b(my (own )?(shop|store|business|company|brand|restaurant|cafe|clinic|practice|factory|startup)|"
                       r"i (run|own|started|have) (a|an|my)|we (run|sell|make))\b"},
    "consultant": {"label": "I work for clients",
                   "words": r"\b(freelanc\w*|consultan\w*|my clients?|for clients?|self[- ]employed|contractor|"
                            r"independent|solo)\b"},
    "lead": {"label": "I lead a team",
             "words": r"\b(my team|i (lead|manage|head)|team lead|manager (at|of|for)|head of)\b"},
    "learner": {"label": "I'm new to this",
                "words": r"\b(new to|just (moved|started|switched)|learning|career change|laid off|"
                         r"getting into|want to become|beginner)\b"},
}
ROLE_ORDER = ("consultant", "lead", "learner", "owner")      # the more specific reading first
TEXT_MAX = 400
MAX_ASKS = 3
#: Two templates this close are shown as a choice rather than guessed between.
CLOSE = 0.7


def _ask(aid, ask, *options, default=""):
    return {"id": aid, "ask": ask, "options": [list(o) for o in options], "default": default or options[0][0]}


def _you(title, detail="", needs=()):
    return {"kind": "step", "title": title, "detail": detail, "needs": list(needs)}


def _work(title, by, detail="", needs=()):
    return {"kind": "work", "title": title, "detail": detail, "by": by, "needs": list(needs)}


_TELL = "Tell Bento about your first client"
_FILES = "A line in this goal's chat is enough: who they are, what they sell and which channels you run for them."

#: One row per industry pack (the test checks the two lists are the same). `services` are ids from
#: company.KIT_MCP, or one of ACCOUNTS. `when` adds to a list for an answer ("ask=value").
T: dict[str, dict] = {
    "marketer": {
        "name": "My marketing practice", "role": "consultant",
        "words": ("marketing", "marketer", "social", "ads", "adverts", "advertising", "campaign", "campaigns",
                  "content", "seo", "newsletter", "instagram", "branding", "copywriting", "influencer", "reels"),
        "phrases": (r"freelance market\w*", r"marketing (consultant|freelancer|manager)", r"social media",
                    r"digital market\w*", r"performance market\w*", r"(run|running|manage|managing) ads"),
        "asks": (
            _ask("channels", "What do you run for clients?", ("all", "A bit of everything"), ("social", "Social media"),
                 ("ads", "Paid ads"), ("email", "Email")),
            _ask("clients", "How many clients do you have now?", ("few", "One to three"), ("none", "None yet"),
                 ("many", "Four or more")),
            _ask("first", "What would help most first?", ("time", "Less time on reports and admin"),
                 ("clients", "More clients"), ("results", "Better results to show")),
        ),
        "goals": {
            "first=clients": {
                "title": "Sign the next client",
                "target": "One new client has said yes and paid their first invoice.",
                "steps": (
                    _you("Say what you sell and who it's for",
                         "Two lines in this goal's chat: the service, the kind of business it suits, and your price."),
                    _work("Find ten small businesses that fit, with a link and why", "New business",
                          needs=("Say what you sell and who it's for",)),
                    _work("Write a one-page offer and a short first message", "New business",
                          needs=("Say what you sell and who it's for",)),
                    _you("Send the first five messages",
                         "Bento drafts them. You send them, from your own account.",
                         needs=("Write a one-page offer and a short first message",)),
                    {"kind": "checkpoint", "title": "Has anybody replied?", "needs": ["Send the first five messages"]},
                )},
            "first=results": {
                "title": "Show each client what their money returned",
                "target": "Every client has a monthly report with spend, sales counted once, and what one new customer cost.",
                "steps": (
                    _you(_TELL, _FILES),
                    _you("Put last month's numbers where Bento can read them",
                         "Drop the exports in the client's folder, or connect the service they come from."),
                    _work("Make the client's folder and a one-page brief", "Campaigns", needs=(_TELL,)),
                    _work("Write last month's report: spend, what it returned, what to stop and what to test",
                          "Campaigns", needs=("Put last month's numbers where Bento can read them",)),
                    {"kind": "checkpoint", "title": "Would you send this report to the client as it is?",
                     "needs": ["Write last month's report: spend, what it returned, what to stop and what to test"]},
                )},
            "": {
                "title": "Every client report out by Friday noon",
                "target": "Four Fridays in a row with every client's report sent by noon.",
                "steps": (
                    _you(_TELL, _FILES),
                    _work("Make the client's folder and a one-page brief", "Campaigns", needs=(_TELL,)),
                    _work("Plan the client's week and draft three posts, each with a picture", "Campaigns",
                          needs=("Make the client's folder and a one-page brief",)),
                    _work("Draft this week's report from what is in the folder", "Campaigns",
                          needs=("Make the client's folder and a one-page brief",)),
                    {"kind": "checkpoint", "title": "Was the first report good enough to send?",
                     "needs": ["Draft this week's report from what is in the folder"]},
                )},
        },
        "services": ("canva", "google-files", "mail"),
        "when": {"channels=all": ("supermetrics", "meta-ads", "google-ads", "higgsfield"),
                 "channels=ads": ("supermetrics", "meta-ads", "google-ads"),
                 "channels=social": ("higgsfield",)},
        "uses": {"supermetrics": ("Campaigns",), "meta-ads": ("Campaigns",), "google-ads": ("Campaigns",),
                 "canva": ("Campaigns",), "higgsfield": ("Campaigns",)},
        "projects": ("One project for each client, with its own brief and folder",),
        "apps": (("Client tracker", "Every client, their fee, what is due this week and what is late."),
                 ("Client report page", "One page per client that you can send them: what was done and what it returned.")),
        "rules": ("Compare a client with its own past weeks, never with an industry average.",
                  "Count each sale once across channels, and say when a return still loses money on the margin.",
                  "A paid partnership is said to be paid, in the post itself. A made-up or AI-made person is said to be one.",
                  "Nothing is posted, sent or spent for a client without the person's yes."),
        "first": "One client's week planned, three posts drafted with a picture each, and a first report.",
    },
    "ecommerce": {
        "name": "My online store", "role": "owner",
        "words": ("shop", "store", "stock", "inventory", "orders", "products", "ecommerce", "retail", "kirana",
                  "boutique", "sell", "selling", "seller", "shopify", "catalogue", "catalog"),
        "phrases": (r"online (shop|store)", r"e-?commerce", r"(run|have|own|open) (a|my) (shop|store)", r"shop owner"),
        "asks": (_ask("where", "Where do you sell today?", ("both", "A shop and online"), ("shop", "A shop"),
                      ("online", "Online"), ("none", "Nowhere yet")),
                 _ask("first", "What matters most first?", ("stock", "Keeping stock right"), ("sales", "More sales"),
                      ("site", "Getting a website up"))),
        "goals": {
            "first=site": {"title": "A website that takes orders",
                           "target": "A page for the shop is online, with the products, prices and a way to order.",
                           "steps": (_you("List what you sell", "Names and prices in this goal's chat, or a file in the workspace."),
                                     _work("Write the product lines and a short page about the shop", "Catalogue",
                                           needs=("List what you sell",)),
                                     _you("Start a project for the website",
                                          "In Projects, pick Landing page. Bento's team builds it from what you listed.",
                                          needs=("List what you sell",)))},
            "first=sales": {"title": "Sell more of what already sells",
                            "target": "This month's orders are higher than last month's.",
                            "steps": (_you("Put your recent orders where Bento can read them",
                                           "An export in the workspace, or connect the store."),
                                      _work("Say what sells, what doesn't, and three things to try this week", "Growth",
                                            needs=("Put your recent orders where Bento can read them",)))},
            "": {"title": "Never run out of what sells",
                 "target": "Four weeks with no bestseller out of stock.",
                 "steps": (_you("Put your stock list where Bento can read it",
                                "A sheet or an export in the workspace: product, how many, and how fast it sells."),
                           _work("Say what will run out in the next four weeks and what to reorder", "Supply",
                                 needs=("Put your stock list where Bento can read it",)))},
        },
        "services": ("shopify", "google-files", "mail"),
        "projects": ("A website for the shop (Landing page)",),
        "apps": (("Stock counter", "What is in stock, what is low, and what to reorder."),),
        "rules": ("A price, a stock figure or a delivery date is only said when it was read from the shop's own data.",),
        "first": "What will run out in the next four weeks, and the reorder list.",
    },
    "d2c": {
        "name": "My brand", "role": "owner",
        "words": ("brand", "d2c", "dtc", "skincare", "apparel", "supplier", "sourcing", "manufacturer", "launch"),
        "phrases": (r"d2c brand", r"direct[- ]to[- ]consumer", r"(start|build|launch) (a|my) brand", r"my own brand"),
        "asks": (_ask("stage", "Where is the brand today?", ("selling", "Selling already"), ("idea", "An idea"),
                      ("product", "A product, not selling yet")),),
        "goals": {
            "stage=idea": {"title": "A first product ready to sell",
                           "target": "One product with a supplier, a cost, a price and a page to sell it on.",
                           "steps": (_you("Say what the product is and who it's for", "Two lines in this goal's chat."),
                                     _work("Find three suppliers and compare price, minimum order and lead time", "Operations",
                                           needs=("Say what the product is and who it's for",)),
                                     _work("Work out the cost, the price and the margin per order", "Finance",
                                           needs=("Find three suppliers and compare price, minimum order and lead time",)))},
            "": {"title": "Know the margin on every order",
                 "target": "Each week you see what an order earned after ads and shipping, for every product.",
                 "steps": (_you("Put your costs, prices and last month's orders where Bento can read them",
                                "Files in the workspace, or connect the store."),
                           _work("Work out the contribution margin of each product", "Finance",
                                 needs=("Put your costs, prices and last month's orders where Bento can read them",)))},
        },
        "services": ("shopify", "meta-ads", "supermetrics", "google-files"),
        "projects": ("The store and its launch page",),
        "apps": (("Margin per order", "What each product earns after ads, shipping and returns."),),
        "rules": ("Nobody changes a live advert budget or places an order with a supplier without the person's yes.",),
        "first": "The margin on each product, and which one loses money.",
    },
    "restaurant": {
        "name": "My restaurant", "role": "owner",
        "words": ("restaurant", "cafe", "kitchen", "menu", "bakery", "food", "catering", "diner", "bar", "takeaway"),
        "phrases": (r"(run|have|own|open) (a|my) (restaurant|cafe|bakery|bar)", r"cloud kitchen", r"food (truck|business)"),
        "asks": (_ask("first", "What matters most first?", ("costs", "Food costs and waste"), ("guests", "More guests"),
                      ("reviews", "Reviews and replies")),),
        "goals": {"": {"title": "Know what every dish costs to make",
                       "target": "Each dish on the menu has a cost and a margin, checked every week.",
                       "steps": (_you("Put the menu and what you pay suppliers where Bento can read them",
                                      "Photos or files in the workspace are fine."),
                                 _work("Cost each dish and say which ones lose money", "Kitchen",
                                       needs=("Put the menu and what you pay suppliers where Bento can read them",)))}},
        "services": ("google-files", "mail"),
        "apps": (("Dish costs", "What each dish costs to make and what it earns."),),
        "rules": ("An allergen, a price or an opening time is only said when it was read from the restaurant's own files.",),
        "first": "The cost and margin of each dish.",
    },
    "healthcare": {
        "name": "My clinic", "role": "owner",
        "words": ("clinic", "patients", "doctor", "dentist", "physio", "medical", "hospital", "pharmacy", "appointments"),
        "phrases": (r"(run|have|own) (a|my) (clinic|practice)", r"dental (clinic|practice)", r"health ?care"),
        "asks": (_ask("first", "What matters most first?", ("noshow", "Fewer missed appointments"),
                      ("billing", "Billing that doesn't slip"), ("reach", "More new patients")),),
        "goals": {"": {"title": "Fewer missed appointments",
                       "target": "Missed appointments are down by a third over two months.",
                       "steps": (_you("Say how appointments are booked today", "A line in this goal's chat."),
                                 _work("Write the reminder messages and when each should go", "Front desk",
                                       needs=("Say how appointments are booked today",)))}},
        "services": ("calendar", "mail", "google-files"),
        "rules": ("No patient's name or details go into a message, a file or a post unless the person put them there.",
                  "Nothing here is medical advice. A clinical question goes to the clinician."),
        "first": "The reminder messages, ready to use.",
    },
    "saas": {
        "name": "My software company", "role": "owner",
        "words": ("saas", "software", "startup", "app", "users", "churn", "product", "developers", "subscription"),
        "phrases": (r"saas (company|startup|product)", r"software (company|startup|product)", r"(build|building) (a|an|my) (app|product)"),
        "asks": (_ask("first", "What matters most first?", ("ship", "Shipping faster"), ("keep", "Keeping customers"),
                      ("grow", "More sign-ups")),),
        "goals": {"": {"title": "Know why customers leave",
                       "target": "Each month you see who left, why, and the one thing that would have kept them.",
                       "steps": (_you("Point Bento at the product", "The repository, or a line about what it does and who uses it."),
                                 _work("Read what customers asked for and complained about, and rank it", "Product",
                                       needs=("Point Bento at the product",)))}},
        "services": ("github", "linear", "stripe", "google-files"),
        "projects": ("The product's repository",),
        "rules": ("Nobody pushes to the main branch or changes a customer's data without the person's yes.",),
        "first": "What customers ask for most, ranked.",
    },
    "realestate": {
        "name": "My real estate agency", "role": "owner",
        "words": ("property", "properties", "listings", "listing", "realtor", "broker", "homes", "tenants", "buyers",
                  "lettings", "rentals"),
        "phrases": (r"real estate", r"estate agent\w*", r"property (dealer|agent|consultant|manager)"),
        "asks": (_ask("first", "What matters most first?", ("leads", "Answering leads quickly"), ("listings", "Better listings"),
                      ("deals", "No missed deadline")),),
        "goals": {"": {"title": "Every lead answered the same day",
                       "target": "Four weeks in which no lead waited more than a day for a first reply.",
                       "steps": (_you("Put your current listings where Bento can read them", "Files in the workspace, or links."),
                                 _work("Write a clear description for each listing, and say which ones need work", "Listings",
                                       needs=("Put your current listings where Bento can read them",)))}},
        "services": ("mail", "calendar", "google-files", "canva"),
        "rules": ("A price, a size or a date for a property is only said when it was read from the listing itself.",),
        "first": "A clear description for each listing.",
    },
    "agency": {
        "name": "My consultancy", "role": "consultant",
        "words": ("agency", "consultancy", "consulting", "consultant", "clients", "proposals", "engagements",
                  "advisory", "freelance", "freelancer"),
        "phrases": (r"(run|have|own|start) (a|an|my) (agency|consultancy)", r"consult(ing|ancy) (firm|business|practice)",
                    r"work with clients"),
        "asks": (_ask("first", "What would help most first?", ("clients", "More clients"), ("deliver", "Delivering on time"),
                      ("money", "Invoices and margins")),),
        "goals": {
            "first=clients": {"title": "Sign the next client",
                              "target": "One new client has said yes and paid their first invoice.",
                              "steps": (_you("Say what you do and who it's for", "Two lines in this goal's chat, and your price."),
                                        _work("Find ten prospects that fit, with a link and why", "New business",
                                              needs=("Say what you do and who it's for",)),
                                        _work("Write a one-page proposal to start from", "New business",
                                              needs=("Say what you do and who it's for",)))},
            "": {"title": "Every engagement on time",
                 "target": "A month with no client deliverable late.",
                 "steps": (_you("List your active engagements", "Client, what is due and when, in this goal's chat."),
                           _work("Write a status note for each: done, next and at risk", "Delivery",
                                 needs=("List your active engagements",)))},
        },
        "services": ("mail", "calendar", "google-files", "notion"),
        "projects": ("One project for each client",),
        "apps": (("Client tracker", "Every client, what is due and what is late."),),
        "rules": ("A proposal never promises a result nobody can check.",),
        "first": "A status note for each engagement.",
    },
    "manufacturing": {
        "name": "My factory", "role": "owner",
        "words": ("factory", "manufacturing", "production", "plant", "machines", "defects", "supply", "workshop"),
        "phrases": (r"(run|have|own) (a|my) (factory|plant|workshop)", r"manufactur\w+ (unit|business|company)"),
        "asks": (_ask("first", "What matters most first?", ("output", "Hitting the production plan"),
                      ("quality", "Fewer defects"), ("supply", "Materials on time")),),
        "goals": {"": {"title": "See every day whether production is on plan",
                       "target": "A daily note of planned against made, with the reason for any gap.",
                       "steps": (_you("Put this week's plan and output where Bento can read them", "A sheet or files in the workspace."),
                                 _work("Compare plan and output and say where the gap is and why", "Production",
                                       needs=("Put this week's plan and output where Bento can read them",)))}},
        "services": ("google-files", "mail"),
        "rules": ("Nobody changes a machine, a setting or an order to a supplier without the person's yes.",),
        "first": "Planned against made, with the reason for the gap.",
    },
}

#: Services that are a sign-in Bento has itself, not a connector.
ACCOUNTS = {"mail": ("Mail", "drafts and the threads that are waiting"),
            "calendar": ("Calendar", "meetings and deadlines"),
            "google-files": ("Google Drive and Sheets", "the files and trackers you already keep")}
_WORD = re.compile(r"[a-z0-9][a-z0-9'-]*")
_RUNS = r"\b(?:run|runs|running|own|owns|opened|opening|started|starting|manage|manages|managing)"


def _plain(text, n: int = TEXT_MAX) -> str:
    return officemod._plain(text, n)


def role_of(text: str, default: str = "owner") -> str:
    """How the person stands in the work, read from their words; the template's own otherwise."""
    low = str(text or "").lower()
    return next((r for r in ROLE_ORDER if re.search(ROLES[r]["words"], low)), default)


def match(text: str) -> list[dict]:
    """The templates that fit these words, best first: [{id, label, line, score, role}]. Plain code,
    whole words, and a phrase counts for three. Nothing fits is an empty list, never a guess."""
    low = " ".join(str(text or "").lower().split())
    words = set(_WORD.findall(low))
    out = []
    for tid in industries.ORDER:
        t = T[tid]
        said = sum(1 for p in t["phrases"] if re.search(r"\b" + p, low))
        # "I own a small factory": running or owning one of the template's own things is a phrase too
        said += bool(re.search(_RUNS + r"(?: [a-z'-]+){0,3} (?:" + "|".join(map(re.escape, t["words"])) + r")\b", low))
        score = sum(1 for w in t["words"] if w in words) + 3 * said
        if score >= 2:
            p = industries.PACKS[tid]
            out.append({"id": tid, "label": p["label"], "line": p["line"], "score": score,
                        "role": role_of(low, t["role"])})
    out.sort(key=lambda m: -m["score"])
    return out


def choose(text: str) -> dict:
    """{template, close, matches}: the one to use, or '' with the near ones to pick between."""
    ms = match(text)
    if not ms:
        return {"template": "", "close": [], "matches": []}
    near = [m for m in ms[1:3] if m["score"] >= CLOSE * ms[0]["score"]]
    return {"template": "" if near else ms[0]["id"], "close": [ms[0]] + near if near else [], "matches": ms}


def _t(tid: str) -> dict:
    t = T.get(str(tid or "").strip().lower())
    if not t:
        raise ValueError(f"there is no template called '{_plain(tid, 30)}'. There are: {', '.join(industries.ORDER)}")
    return t


#: Words that answer a question before it is asked, by (template, question, answer). Beside these, an
#: answer whose own label is said in the sentence ("more clients", "paid ads") is heard too.
HEAR = {
    ("marketer", "first", "clients"): r"\b(more|new|next|first|find|get|win|sign|land)\w* (\w+ )?(clients?|customers?|work)\b",
    ("marketer", "first", "time"): r"\b(reports?|reporting|admin|paperwork|less time|too (much|long)|hours)\b",
    ("marketer", "first", "results"): r"\b(results|roi|prove|proof|performance)\b",
    ("marketer", "clients", "none"): r"\b(no clients|first client|starting out|just start\w*|laid off|new to)\b",
    ("agency", "first", "clients"): r"\b(more|new|next|find|get|win|sign|land)\w* (\w+ )?(clients?|customers?|work)\b",
}
_SMALL = {"a", "an", "the", "and", "or", "of", "to", "on", "in", "for", "my", "bit", "one", "yet", "now", "more", "most"}


def heard(tid: str, text: str) -> dict:
    """The answers the person's own sentence already gave: {question: answer}. Plain code, whole words.
    Only a starting point: every question is still shown, with this one chosen, and a tap changes it."""
    said = " ".join(re.findall(r"[a-z0-9']+", str(text or "").lower()))
    out = {}
    if not said:
        return out
    for q in _t(tid)["asks"][:MAX_ASKS]:
        best, most = "", 0
        for value, label in q["options"]:
            rx = HEAR.get((tid, q["id"], value))
            if rx and re.search(rx, said):
                best, most = value, 99
                break
            lab = " ".join(re.findall(r"[a-z0-9']+", label.lower()))
            words = [w for w in lab.split() if w not in _SMALL]
            whole = len(lab.split()) > 1 and re.search(rf"\b{re.escape(lab)}\b", said)
            loose = words and (len(words) > 1 or len(lab.split()) == 1)     # "More clients" isn't said by "clients"
            if whole or (loose and all(re.search(rf"\b{re.escape(w)}\b", said) for w in words) and len(words) > most):
                best, most = value, 50 if whole else len(words)
        if best:
            out[q["id"]] = best
    return out


def questions(tid: str, text: str = "") -> list[dict]:
    """The few things this kind of work can't start without, each with answers to tap. With the person's
    sentence, an answer it already gave is the one chosen to begin with (`heard` says so)."""
    got = heard(tid, text) if text else {}
    return [{**q, "default": got.get(q["id"]) or q["default"], "heard": q["id"] in got}
            for q in _t(tid)["asks"]][:MAX_ASKS]


def clean_answers(tid: str, answers, text: str = "") -> dict:
    """Each answer is one of its question's own options, or the default. Anything else is dropped."""
    got = answers if isinstance(answers, dict) else {}
    return {q["id"]: (str(got.get(q["id"])) if str(got.get(q["id"])) in {o[0] for o in q["options"]} else q["default"])
            for q in questions(tid, text)}


def _goal(tid: str, ans: dict) -> dict:
    goals = _t(tid)["goals"]
    key = next((k for k in goals if k and k.split("=")[0] in ans and ans[k.split("=")[0]] == k.split("=")[1]), "")
    g = goals[key]
    return {"title": g["title"], "target": g["target"], "steps": [dict(s) for s in g["steps"]]}


def _service(cfg: dict, sid: str, accounts: dict | None) -> dict:
    if sid in ACCOUNTS:
        name, why = ACCOUNTS[sid]
        ready = bool((accounts or {}).get(sid)) if sid != "google-files" else bool(companymod.kit_server(cfg, "google-drive"))
        return {"id": sid, "name": name, "why": why, "ready": ready,
                "how": "sign in under Settings → Accounts" if sid != "google-files" else "connect it in the Store's Connectors"}
    m = companymod.KIT_MCP.get(sid) or {}
    return {"id": sid, "name": m.get("name") or sid, "why": m.get("why") or "", "ready": bool(companymod.kit_server(cfg, sid)),
            "how": "connect it in the Store's Connectors"}


def services(cfg: dict, tid: str, ans: dict, accounts: dict | None = None) -> list[dict]:
    """The services this work usually runs on, by name, and whether each is set up here. Read only."""
    t = _t(tid)
    ids = list(t.get("services") or ())
    for k, more in (t.get("when") or {}).items():
        q, _, v = k.partition("=")
        if ans.get(q) == v:
            ids += [m for m in more if m not in ids]
    return [_service(cfg, s, accounts) for s in ids if s in ACCOUNTS or s in companymod.KIT_MCP]


def who_uses(tid: str, sid: str, departments) -> list[str]:
    """The departments whose people work with a service: the ones the setup names, else all of them."""
    names = [str(d.get("name") or "") for d in departments or [] if isinstance(d, dict)]
    want = (_t(tid).get("uses") or {}).get(sid)
    return [n for n in names if not want or n in want]


def lend(cfg: dict, store, tid: str, service_ids) -> list[dict]:
    """Put each service on the card in the hands of the people who work with it, as `mcp:<id>` on their own
    tool list (projects._equip's way). It is sight and no permission: the entry turns into that server's tools
    only while it is connected (flows.expand_mcp), and every call is still the gate's to decide. Found by the
    test run: with Supermetrics connected, Campaigns answered that nobody had been given its tool."""
    out = []
    ids = [s for s in service_ids if s in companymod.KIT_MCP]
    for d in (cfg.get("office") or {}).get("departments") or []:
        if not isinstance(d, dict):
            continue
        mine = [s for s in ids if d.get("name") in who_uses(tid, s, [d])]
        for m in d.get("members") or []:
            a = store.get_subagent(m)
            if not a or not mine:
                continue
            tools = list(a.get("tools") or [])
            new = tools + [f"mcp:{s}" for s in mine if f"mcp:{s}" not in tools]
            if new != tools:
                store.save_subagent({**a, "tools": new})
                out.append({"agent": m, "department": d.get("name"), "services": mine})
    return out


def site_for(company: str, text: str) -> dict:
    """The website every setup offers to start: what the card asks, and the message a tick sends to Bento in Chat,
    as the person's own. Nothing is made by this: the lead's project card is still theirs to agree to."""
    name = _plain(company, 48) or "my company"
    return {"title": f"A website for {name}",
            "what": "A landing page project with a team of its own. Bento asks what goes on it and for pictures before it builds.",
            "say": f"Start a landing page project: a website for {name}. What it is for: {_plain(text, 300)}"}


def plan(cfg: dict, store, text: str, template: str = "", answers=None, name: str = "",
         accounts: dict | None = None, tools: list[str] | None = None) -> dict:
    """The card: exactly what `start` would make from these words and answers. Writes nothing."""
    text = _plain(text)
    tid = str(template or "").strip().lower() or choose(text)["template"]
    if not tid:
        raise ValueError("no ready setup fits that yet. Name one with its id, or say a little more about the work.")
    t, ans = _t(tid), clean_answers(tid, answers, text)
    co_name = _plain(name, 48) or t["name"]
    pv = industries.preview(cfg, store, tid, co_name, "", accounts, tools, objective=text)
    goal = _goal(tid, ans)
    steps, dropped = goalsmod.clean_plan(goal["steps"])
    twin = next((g for g in goalsmod.listing(store) if g["state"] in ("active", "paused")
                 and g["title"].lower() == goal["title"].lower()), None)
    notes = list(pv.get("notes") or []) + dropped
    if twin:
        notes.append(f"“{goal['title']}” is already one of your goals, so this setup would use that name twice.")
    return {
        "template": {"id": tid, "label": industries.PACKS[tid]["label"], "line": industries.PACKS[tid]["line"]},
        "role": role_of(text, t["role"]), "role_label": ROLES[role_of(text, t["role"])]["label"],
        "text": text, "questions": questions(tid, text), "answers": ans,
        "company": pv["company"], "departments": pv["departments"], "people": pv["people"],
        "missions": [{"title": m["title"], "department": m.get("department") or "", "when": m.get("when") or m.get("every") or ""}
                     for m in ((pv.get("work") or {}).get("missions") or [])],
        "goal": {"title": goal["title"], "target": goal["target"],
                 "steps": [{"title": s["title"], "detail": s.get("detail") or "",
                            "by": "you" if s["kind"] != "work" else (s.get("owner") or "Bento"), "kind": s["kind"]} for s in steps]},
        "services": [{**sv, "who": who_uses(tid, sv["id"], pv["departments"]) if sv["id"] in companymod.KIT_MCP else []}
                     for sv in services(cfg, tid, ans, accounts)],
        "projects": list(t.get("projects") or ()),
        "site": site_for(pv["company"]["name"], text),
        "apps": [{"name": a, "what": w} for a, w in (t.get("apps") or ())],
        "rules": list(t.get("rules") or ()), "first": t["first"],
        "lands": "A yes sets this up. The missions start switched off, no service is connected, and nothing is posted, "
                 "sent or spent. Every permission is still asked where it is used.",
        "notes": notes, "fits": bool(pv.get("fits")) and not twin,
    }


def start(cfg: dict, store, text: str, template: str = "", answers=None, name: str = "",
          accounts: dict | None = None, tools: list[str] | None = None, surface: str = "gui") -> dict:
    """Make what the card showed: the company (switched off, no grant), its rules, and the goal.
    Re-derives `plan`, so what was agreed to is what is made. The caller saves cfg."""
    p = plan(cfg, store, text, template, answers, name, accounts, tools)
    if not p["fits"]:
        raise ValueError(p["notes"][-1] if p["notes"] else "this setup doesn't fit here")
    tid = p["template"]["id"]
    made = industries.install(cfg, store, tid, p["company"]["name"], "", accounts, surface=surface, tools=tools,
                              objective=p["text"])
    if p["rules"]:
        companymod.update_profile(cfg, "", {"principles": p["rules"]})
    lent = lend(cfg, store, tid, [sv["id"] for sv in p["services"]])
    cfg["company"]["intent"] = {"text": p["text"], "template": tid, "role": p["role"], "answers": p["answers"],
                                "at": time.time()}
    g = _goal(tid, p["answers"])
    got = goalsmod.create(cfg, store, g["title"], target=g["target"], why=p["text"], plan=g["steps"],
                          company=cfg["company"].get("id") or made["company"]["name"])
    companymod.record(store, f"set up from “{p['text'][:160]}”: the {p['template']['label']} setup as "
                             f"{made['company']['name']}, with the goal “{g['title']}”", "company.intent")
    return {"company": made["company"], "made": made.get("made") or [], "desks": made.get("desks") or [],
            "goal": {"id": got["goal"]["id"], "title": got["goal"]["title"]}, "dropped": got["dropped"],
            "asks": made.get("asks") or [], "services": p["services"], "projects": p["projects"], "apps": p["apps"], "site": p["site"],
            "first": p["first"], "lands": p["lands"], "lent": lent}


def view(cfg: dict) -> dict:
    """What the open company was set up for, or {} when it wasn't set up this way."""
    it = ((cfg or {}).get("company") or {}).get("intent")
    if not isinstance(it, dict) or it.get("template") not in T:
        return {}
    tid = it["template"]
    return {"text": _plain(it.get("text")), "template": tid, "label": industries.PACKS[tid]["label"],
            "role": it.get("role") if it.get("role") in ROLES else T[tid]["role"],
            "answers": clean_answers(tid, it.get("answers")), "at": float(it.get("at") or 0)}


def catalogue() -> list[dict]:
    return [{"id": tid, "label": industries.PACKS[tid]["label"], "line": industries.PACKS[tid]["line"],
             "role": T[tid]["role"], "first": T[tid]["first"]} for tid in industries.ORDER]


def text_list() -> str:
    rows = [f"  {c['id']:<14} {c['label']}: {c['first']}" for c in catalogue()]
    return "Ready setups. Say what you want to do and Bento picks one:\n" + "\n".join(rows)


def text_plan(p: dict) -> str:
    """The card in words, for the terminal."""
    out = [f"{p['template']['label']}: {p['role_label']}", "",
           f"Goal: {p['goal']['title']}", f"  Done when: {p['goal']['target']}"]
    for i, s in enumerate(p["goal"]["steps"], 1):
        who = "you" if s["by"] == "you" else s["by"].replace("department:", "").replace("agent:", "")
        out.append(f"  {i}. {s['title']}  [{who}]")
    out += ["", f"Company: {p['company']['name']}, {p['people']} people in {len(p['departments'])} departments"]
    out += [f"  {d['name']}: " + ", ".join(x["title"] for x in d["people"]) for d in p["departments"]]
    if p["missions"]:
        out += ["", "Regular work, each switched off until you switch it on:"]
        out += [f"  {m['title']} ({m['department']})" for m in p["missions"]]
    if p["services"]:
        out += ["", "Services this work usually runs on:"]
        out += [f"  {'✓' if s['ready'] else '·'} {s['name']}: {s['why']}" + (f", for {', '.join(s['who'])}" if s.get("who") else "")
                + ("" if s["ready"] else f" ({s['how']})")
                for s in p["services"]]
    if p["projects"] or p["apps"]:
        out += ["", "Can be built when you want it:"]
        out += [f"  {x}" for x in p["projects"]] + [f"  {a['name']}: {a['what']}" for a in p["apps"]]
    if p["rules"]:
        out += ["", "Rules everybody in this company works by:"] + [f"  {r}" for r in p["rules"]]
    out += ["", f"First result: {p['first']}", "", p["lands"]]
    if p["notes"]:
        out += [""] + [f"Note: {n}" for n in p["notes"]]
    return "\n".join(out)
