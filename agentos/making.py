"""What somebody asked Bento to MAKE, when Bento has a place that makes it: an app (App Studio) or a reel (the Stage).

Reported as "when I tell bento to build an app it builds an html app rather than an App Studio app, and when I ask it to build a
reel it should make a reel on the stage. It needs to be intuitive". Measured with a company open: "build a web app to track my
trades" and "a trading journal app" were read as the Trading department's by the word, so the lead lost its own tools and somebody
who can only write files made an HTML file. No wording at all was read as a reel: "make a reel" went to the Content department for a
script, and needs.py sent the lead looking for a paid video service first.

One reading, plain code, used by dispatch.py (who does it), needs.py (does it need an outside service) and the chat's own line that
says where the thing is being made. The rule is the FIRST thing named after the verb: "an app that makes reels" is an app, "a reel
about my app" is a reel, "a script for a reel" and "a landing page for my app" are neither. Stdlib only.
"""
from __future__ import annotations

import re

_VERB = re.compile(r"\b(?:make|build|create|design|code|write|develop|generate|produce|knock up|put together|whip up|film|turn|convert|prepare|do)\b", re.I)
#: "I want an app that…": an article is needed, or "I want the app to be blue" would be a new one.
_WANT = re.compile(r"\b(?:i(?:'d| would)? (?:want|need|like)|we (?:want|need)|give (?:me|us)|get me|can (?:i|we) (?:have|get)|let'?s have)\b(?=[^.?!]{0,40}?\b(?:an?|some|my own|our own|another|one)\b)", re.I)
#: Said the other way round: "app bana do", "reel on monsoon".
_BARE_REEL = re.compile(r"^\W*(?:an? |another |new )?(?:\w+[- ]){0,3}?(?:reel|tiktok|youtube short)\b(?= (?:on|about|for|of|explaining|showing)\b)", re.I)
_BANAO = re.compile(r"\b(app|reel|video)\b\W+(?:\w+\W+){0,2}?bana(?:o|a|do|de|iye)?\b", re.I)

#: The things a request can be about, in one pattern so the first one named wins. `other` is work Bento makes elsewhere.
_THING = re.compile(
    r"\b(?:(?P<other>scripts?|captions?|ideas?|hashtags?|storyboards?|hooks?|titles?|thumbnails?|posts?|emails?|mails?|letters?|messages?|plans?|game plans?|"
    r"calendars?|strategy|proposals?|pitch(?:es)?|decks?|slides?|presentations?|documents?|docs?|reports?|articles?|blogs?|reviews?|"
    r"descriptions?|copy|logos?|icons?|images?|pictures?|posters?|spreadsheets?|sheets?|lists?|websites?|web ?sites?|sites?|landing pages?|"
    r"home ?pages?|stores?|mission|goals?|company|compan(?:y|ies)|agents?|specialists?|skills?|schedules?|songs?|podcasts?|sure)"
    r"|(?P<reel>reels?|tik ?toks?|youtube shorts?|shorts (?:video|clip)|videos?|clips?)"
    r"|(?P<app>app(?:lication)?s?|trackers?|calculators?|timers?|stopwatch|widgets?|dashboards?|checklists?|counters?|planners?|screeners?|"
    r"simulators?|converters?|kanban(?: board)?|(?:small |mini |little |browser |card |board |word |puzzle )?games?|"
    r"(?:pages?|screens?|something|tools?|utility) (?:where|that|to|for|which)))\b", re.I)
_USE = re.compile(r"\b(?:track|count|time|log|calculat|split|compare|convert|keep|record|check|watch|plan|remind|show|list|i can|we can|lets? (?:me|us))", re.I)

#: A product with its own users, shops and releases is a project's, not a small app on this desktop.
_PRODUCT = re.compile(r"\b(?:mobile|ios|iphone|ipad|android|native|saas|flutter|react native|app store|play store|"
                      r"next\.?js|django|rails|laravel|electron)\b|\b(?:my|our|paying) (?:customers|clients|users|subscribers) (?:can |to )?(?:sign|log|pay|book|order|subscribe)|"
                      r"\b(?:sign[- ]?ups?|subscriptions?|user accounts?|multi[- ]tenant)\b|\bin (?:a|my|the|our) (?:repo|repository|github)\b", re.I)
#: Real footage, a person's likeness, or cutting something already filmed: a video model's or an editor's work.
_FOOTAGE = re.compile(r"\b(?:realistic|photo ?real\w*|cinematic|live[- ]action|footage|avatar|lip[- ]?sync|deepfake|character|actors?|"
                      r"ai video|(?:text|image|photo)[- ]to[- ]video|animate (?:this|that|my|the|an?) (?:photo|picture|image|drawing)|"
                      r"runway|higgsfield|kling|sora|veo|seedance|pika|luma|heygen|replicate)\b", re.I)
_EDIT = re.compile(r"\b(?:from|of|with) (?:this|that|my|the|these) (?:footage|video|clip|recording|file)s?\b|\b(?:trim|crop|compress|subtitle|download|transcribe)\b", re.I)
#: Asking about it, not for it.
_ASKING = re.compile(r"^\W*(?:how|why|what|when|which|who|where|is|are|was|does|did|do you know|has|have you|should|tell me (?:about|how))\b", re.I)
_NOT = re.compile(r"\b(?:don'?t|do not|never|without|instead of|not)\s+(?:\w+\s+){0,2}$", re.I)

WHERE = {"app": "App Studio", "reel": "the Stage"}
#: The line the chat shows while it starts, so where the thing will be is known before it is there.
SAYS = {"app": "making this as an app, in App Studio", "reel": "making this as a reel, on the Stage"}


def thing(text: str) -> str:
    """'app', 'reel' or ''."""
    t = " ".join(str(text or "").split())
    if not t or _ASKING.match(t):
        return ""
    if m := _BANAO.search(t):
        return "app" if m.group(1).lower() == "app" else "reel"
    if _BARE_REEL.match(t):
        return "reel"
    starts = sorted([m.end() for m in _VERB.finditer(t) if not _NOT.search(t[:m.start()])] + [m.end() for m in _WANT.finditer(t)])
    for at in starts:
        rest = re.split(r"[.!?;](?:\s|$)", t[at:], maxsplit=1)[0]
        if t[:at].split()[-1].lower() in ("turn", "convert"):         # what it becomes, never what it was
            into = re.search(r"\b(?:in)?to (.*)$", rest)
            if not into:
                continue
            rest = into.group(1)
        m = _THING.search(rest)
        if not m or m.start() > 70:
            continue
        got = m.lastgroup
        if got == "app":
            if _PRODUCT.search(t):
                return ""
            if re.search(r" (?:where|that|to|for|which)$", m.group(0), re.I) and not _USE.search(rest[m.end():m.end() + 40]):
                return ""                                             # "something for dinner", "a page for the brochure"
            if re.search(r"\b(?:the|this|that|my|our|your)\s+(?:\w+\s+)?$", rest[:m.start()], re.I) and not re.search(r"\bnew\b", rest[:m.start()], re.I):
                return ""                                             # "make the app blue": a change to one that is there
            return "app"
        if got == "reel":
            named = re.search(r"reel|tik ?tok|short|insta", rest[:m.end()], re.I)
            if _EDIT.search(t) or (_FOOTAGE.search(t) and not named):
                return ""
            if re.search(r"\b(?:the|this|that|your)\s+(?:\w+\s+)?$", rest[:m.start()], re.I):
                return ""                                             # "make the reel shorter"
            return "reel"
        return ""
    return ""
