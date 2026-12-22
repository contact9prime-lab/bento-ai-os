"""One page somebody designed: a flyer, a poster, an invitation, a menu, a certificate, a post.

Measured: asked for a yard sale flyer, an agent that draws its own page made a good one, and the
same agent given only documents and decks made four dull ones. So here the agent draws (HTML, CSS
and SVG) and Bento does what it can't: puts it on paper of the exact size, says when it doesn't fit,
and gives a PDF to print and a picture to send.

What it drew is a model's markup, so it is rebuilt from a closed set before anything opens it: no
script, no frame, no form, no link to a file, nothing fetched. The page's own CSP says the same again."""
from __future__ import annotations

import base64
import html
import re
from html.parser import HTMLParser

#: name: (width, height) in CSS pixels, 96 to an inch
SIZES = {"a4": (794, 1123), "a5": (559, 794), "a3": (1123, 1587), "letter": (816, 1056), "square": (1080, 1080), "story": (1080, 1920), "wide": (1920, 1080), "card": (336, 192)}
CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:; base-uri 'none'; form-action 'none'"
TAGS = set("div span p h1 h2 h3 h4 h5 h6 ul ol li dl dt dd table thead tbody tfoot tr td th caption colgroup col br hr b strong i em u s small sup sub mark "
           "blockquote q cite figure figcaption header footer main section article aside img a address time abbr code pre "
           "svg g path rect circle ellipse line polyline polygon text tspan textpath defs lineargradient radialgradient stop clippath mask pattern use symbol title desc "
           "filter feturbulence fedisplacementmap fegaussianblur feoffset feblend fecolormatrix fecomposite feflood femerge femergenode".split())
CASED = {"lineargradient": "linearGradient", "radialgradient": "radialGradient", "clippath": "clipPath", "textpath": "textPath", "feturbulence": "feTurbulence",
         "fedisplacementmap": "feDisplacementMap", "fegaussianblur": "feGaussianBlur", "feoffset": "feOffset", "feblend": "feBlend", "fecolormatrix": "feColorMatrix",
         "fecomposite": "feComposite", "feflood": "feFlood", "femerge": "feMerge", "femergenode": "feMergeNode"}
ATTRS = {a.lower(): a for a in ("viewBox", "preserveAspectRatio", "gradientUnits", "gradientTransform", "patternUnits", "patternContentUnits", "patternTransform", "clipPathUnits",
                                "maskUnits", "maskContentUnits", "stdDeviation", "baseFrequency", "numOctaves", "xChannelSelector", "yChannelSelector", "textLength", "lengthAdjust",
                                "startOffset", "spreadMethod", "filterUnits", "primitiveUnits", "stitchTiles", "tableValues")}
VOID = {"br", "hr", "img", "col"}
WHOLE = {"script", "iframe", "object", "embed", "form", "noscript", "template", "video", "audio", "canvas", "foreignobject", "select", "textarea", "button", "applet", "frameset", "math"}
MAX = 400_000


def size_of(name) -> tuple[str, int, int]:
    """('A4', 794, 1123) from 'A4', 'a5 landscape', 'instagram'…"""
    s = str(name or "a4").lower()
    said = {"status": "story", "reel": "story", "instagram": "square", "post": "square", "slide": "wide", "banner": "wide"}
    k = next((k for k in SIZES if k in s), None) or next((v for w, v in said.items() if w in s), "a4")
    w, h = SIZES[k]
    if "landscape" in s and h > w:
        w, h = h, w
    return (k.upper() if len(k) == 2 else k) + (" landscape" if "landscape" in s else ""), w, h


class _Clean(HTMLParser):
    def __init__(self, pic, said):
        super().__init__(convert_charrefs=True)
        self.out, self.css, self.skip, self.style, self.pic, self.said, self.open, self.dropped = [], [], 0, False, pic, said, [], set()
        self.body = ""

    def handle_starttag(self, tag, attrs):
        if tag in WHOLE:
            self.dropped.add(tag)
            self.skip += tag not in ("embed",)
            return
        if self.skip:
            return
        if tag == "style":
            self.style = True
            return
        got = self._attrs(tag, attrs)
        if tag == "body":
            self.body = "".join(got)
            return
        if tag not in TAGS or got is None:
            return
        t = CASED.get(tag, tag)
        self.out.append(f"<{t}{''.join(got)}>")
        if tag not in VOID:
            self.open.append(tag)

    def _attrs(self, tag, attrs):
        got = []
        for k, v in attrs:
            v = "" if v is None else v
            if k.startswith("on") or k in ("srcset", "srcdoc", "action", "formaction", "ping", "target", "download"):
                continue
            if k in ("src", "href", "xlink:href"):
                if tag == "img" and k == "src":
                    v = self.pic(v)
                    if not v:
                        return None
                elif tag == "a":
                    if not re.match(r"(?i)^(https?:|mailto:|tel:)", v.strip()):
                        continue
                elif not v.startswith("#"):                       # inside a drawing: only its own parts
                    continue
            if not re.match(r"^[a-zA-Z_:][\w:.-]*$", k):
                continue
            got.append(f' {ATTRS.get(k, k)}="{html.escape(v, quote=True)}"')
        return got

    def handle_startendtag(self, tag, attrs):
        n = len(self.open)
        if tag in WHOLE:
            self.dropped.add(tag)
            return
        self.handle_starttag(tag, attrs)
        if len(self.open) > n:
            self.out.append(f"</{CASED.get(tag, tag)}>")
            self.open.pop()

    def handle_endtag(self, tag):
        if tag in WHOLE:
            self.skip = max(0, self.skip - (tag != "embed"))
        elif tag == "style":
            self.style = False
        elif not self.skip and tag in self.open:
            while self.open:                                      # close what was left open inside it
                t = self.open.pop()
                self.out.append(f"</{CASED.get(t, t)}>")
                if t == tag:
                    break

    def handle_data(self, data):
        if self.skip:
            return
        if self.style:
            self.css.append(data)
        else:
            self.out.append(html.escape(data, quote=False))


class Page:
    def __init__(self, title: str, raw: str, size: str, read, said: list):
        self.title, self.said = title, said
        self.size, self.w, self.h = size_of(size)
        self.shots: dict | None = None

        def pic(src: str) -> str:
            if re.match(r"^data:image/(png|jpeg|jpg|webp|gif);base64,[A-Za-z0-9+/=\s]+$", src):
                return src
            if re.match(r"(?i)^(https?:|data:|javascript:)", src.strip()):
                said.append(f"the picture {src[:60]} wasn't used: save it to the workspace first, then use its path")
                return ""
            from . import pic_size
            try:
                data = read(src)
            except (OSError, ValueError) as e:
                said.append(f"the picture “{src[-60:]}” wasn't used: {e}")
                return ""
            if not data or not pic_size(data)[0]:
                said.append(f"the picture “{src[-60:]}” wasn't used: it has to be a PNG or a JPEG")
                return ""
            return f"data:image/{'png' if data[:1] == bytes([0x89]) else 'jpeg'};base64," + base64.b64encode(data).decode()
        if len(raw) > MAX:
            raise ValueError("the page is too long: draw one page")
        c = _Clean(pic, said)
        c.feed(raw)
        c.close()
        while c.open:
            t = c.open.pop()
            c.out.append(f"</{CASED.get(t, t)}>")
        if c.dropped:
            said.append("a page to print has no " + ", ".join(sorted(c.dropped)) + "; left out")
        self.attrs = c.body
        # the page's own rules after ours, so it decides everything but the paper; </style> can't end it early
        self.style = re.sub(r"(?i)</|@import[^;]*;?|expression\s*\(", " ", "\n".join(c.css))
        self.markup = "".join(c.out)
        if not re.sub(r"<[^>]+>|\s", "", self.markup) and "<svg" not in self.markup and "<img" not in self.markup:
            raise ValueError("draw the page in `html`: a <style> block and the markup, sized for the paper")

    def css(self) -> str:
        return (f"@page{{size:{self.w}px {self.h}px;margin:0}}*{{box-sizing:border-box}}html,body{{margin:0;padding:0;width:{self.w}px;height:{self.h}px;background:#fff;"
                f"-webkit-print-color-adjust:exact;print-color-adjust:exact;overflow-wrap:break-word}}\n{self.style}")

    def doc(self) -> str:
        return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{CSP}"><title>{html.escape(self.title)}</title>'
                f"<style>{self.css()}</style></head><body{self.attrs}>{self.markup}</body></html>")

    def blanks(self) -> list[str]:
        from . import doc
        return list(dict.fromkeys(m.group(0) for m in doc.BLANK.finditer(html.unescape(re.sub(r"<[^>]+>", " ", self.markup)))))[:12]

    async def draw(self, cfg) -> dict:
        """{pdf, png} from one opening of the page, {} with no browser. What doesn't fit the paper is said."""
        if self.shots is None:
            from .. import bpdoc
            self.shots = await bpdoc.with_page(self.doc(), cfg, self._draw) or {}
        return self.shots

    async def _draw(self, cdp, url: str) -> dict:
        tgt = (await cdp.send("Target.createTarget", {"url": "about:blank"}))["targetId"]
        s = (await cdp.send("Target.attachToTarget", {"targetId": tgt, "flatten": True}))["sessionId"]
        await cdp.send("Page.enable", session=s)
        await cdp.send("Emulation.setScriptExecutionDisabled", {"value": True}, session=s)
        big = 1 if self.w >= 1080 else 2
        await cdp.send("Emulation.setDeviceMetricsOverride", {"width": self.w, "height": self.h, "deviceScaleFactor": big, "mobile": False}, session=s)
        await cdp.send("Page.navigate", {"url": url}, session=s)

        async def ev(x):
            return ((await cdp.send("Runtime.evaluate", {"expression": x, "returnByValue": True, "awaitPromise": True}, session=s)).get("result") or {}).get("value")
        import asyncio
        for _ in range(60):
            if await ev("document.readyState==='complete'&&location.href!=='about:blank'"):
                break
            await asyncio.sleep(.1)
        await asyncio.sleep(.25)
        # how far past the paper its words run: a decoration may bleed off the edge, a sentence may not
        got = await ev("""(()=>{let r=0,b=0,what='',small=99;const W=%d,H=%d,w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
          while(w.nextNode()){const n=w.currentNode;if(!n.data.trim())continue;const g=document.createRange();g.selectNodeContents(n);
            for(const q of g.getClientRects()){if(!q.width)continue;const x=Math.max(q.right-W,-q.left),y=Math.max(q.bottom-H,-q.top);
              if(x>r||y>b)what=n.data.trim().slice(0,40);r=Math.max(r,x);b=Math.max(b,y)}
            small=Math.min(small,parseFloat(getComputedStyle(n.parentElement).fontSize)||99)}
          return [Math.round(r),Math.round(b),what,small]})()""" % (self.w, self.h)) or [0, 0, "", 99]
        if got[0] > 2 or got[1] > 2:
            self.said.append(f"“{got[2]}” runs {max(got[0], got[1])}px off the {self.size} page ({self.w} x {self.h} px). Make it smaller or give it room")
        if got[3] < (18 if self.w >= 1080 else 9 if self.w > 400 else 6):
            self.said.append(f"some words are {got[3]:g}px, too small to read on {self.size}")
        png = (await cdp.send("Page.captureScreenshot", {"format": "png", "clip": {"x": 0, "y": 0, "width": self.w, "height": self.h, "scale": 1}}, session=s))["data"]
        pdf = (await cdp.send("Page.printToPDF", {"printBackground": True, "preferCSSPageSize": True, "pageRanges": "1", "marginTop": 0, "marginBottom": 0, "marginLeft": 0, "marginRight": 0}, session=s))["data"]
        return {"pdf": base64.b64decode(pdf), "png": base64.b64decode(png)}
