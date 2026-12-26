"""Capture static evidence with script execution and external requests disabled."""
import base64
from html.parser import HTMLParser
import re

from . import participants


class Inspector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.errors = set()
        self.in_style = False
        self.documents = 0
        self.inside = False

    def check_css(self, css):
        # An image-set candidate may use a bare string instead of url().
        for candidates in re.findall(r"""image-set\(((?:[^()'"]|"[^"]*"|'[^']*'|\([^()]*\))*)\)""", css, re.I):
            for url in re.findall(r"""(?:^|,)\s*("[^"]*"|'[^']*')""", candidates):
                if not url[1:].lower().startswith(("data:", "#")):
                    self.errors.add("Remove external or missing CSS assets.")
        # Consume a whole quoted URL so fragments inside SVG data are not scanned as CSS.
        for match in re.finditer(r"""@import\b|url\((\s*"[^"]*"\s*|\s*'[^']*'\s*|[^)]*)\)""", css, re.I):
            url = match[1]
            if url is None or not url.strip().strip("'\"").lower().startswith(("data:", "#")):
                self.errors.add("Remove external or missing CSS assets.")

    def handle_data(self, data):
        if self.in_style:
            self.check_css(data)
        if not self.inside and data.strip():
            self.errors.add("Remove commentary outside the HTML document.")

    def handle_endtag(self, tag):
        if tag == "style":
            self.in_style = False
        if tag == "html":
            self.inside = False

    def handle_starttag(self, tag, attrs):
        if tag == "html":
            self.documents += 1
            self.inside = True
        if not self.inside:
            self.errors.add("Expected one HTML document.")
        attrs = {key: (value or "").strip().lower() for key, value in attrs}
        if tag == "style":
            self.in_style = True
        for key in ("style", "fill", "stroke", "filter", "mask", "clip-path", "cursor",
                    "marker", "marker-start", "marker-mid", "marker-end"):
            if key in attrs:
                self.check_css(attrs[key])
        if (tag in ("script", "iframe", "embed", "object", "base", "frame")
                or any(key.startswith("on") for key in attrs) or attrs.get("http-equiv") == "refresh"):
            self.errors.add("Scripts or active content are prohibited.")
        if tag == "meta" and attrs.get("name") in ("author", "generator", "creator", "provider", "model"):
            self.errors.add("Remove identifying metadata.")
        for key in ("src", "href", "xlink:href", "poster", "background", "srcset", "ping"):
            if tag == "a" and key in ("href", "xlink:href"):
                if re.sub(r"\s+", "", attrs.get(key, "")).startswith("javascript:"):
                    self.errors.add("Scripts or active content are prohibited.")
                continue
            if key in attrs and not attrs[key].startswith(("#", "data:image/")):
                self.errors.add("Remove external or missing assets.")


def check(source):
    parser = Inspector()
    parser.feed(source)
    parser.close()
    if parser.documents != 1 or parser.inside:
        parser.errors.add("Expected one complete HTML document.")
    return dict(errors=sorted(parser.errors), warnings=[])


def settings(brief):
    width, height = brief["viewport"]
    return dict(viewport=dict(width=width, height=height), color_scheme=brief["appearance"],
                device_scale_factor=1, reduced_motion="reduce", locale="en-US", timezone_id="UTC",
                java_script_enabled=False, service_workers="block", offline=True)


def environment(brief):
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as engine:
            chromium = engine.chromium.launch()
            result = dict(chromium=chromium.version, **settings(brief))
            chromium.close()
            return result
    except Exception:
        raise ValueError("UI runs require Python Playwright and a launchable Chromium.") from None


def capture(source, brief, identity):
    if not source.strip():
        return dict(errors=["Missing or empty submission."], warnings=[]), None
    try:
        feedback = check(source)
    except (AssertionError, ValueError):
        return dict(errors=["Invalid HTML document."], warnings=[]), None
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as engine:
            chromium = engine.chromium.launch()
            page = chromium.new_page(**settings(brief))
            page.set_default_timeout(10000)
            blocked = []

            def abort(route):
                blocked.append(True)
                route.abort()

            def check_policy(message):
                if message.type == "error" and "Content Security Policy" in message.text:
                    blocked.append(True)

            page.context.route("**/*", abort)
            page.on("console", check_policy)
            # Serve the document once from memory. Apply the policy before any markup is parsed.
            url = "https://mockup.invalid/"
            headers = {
                "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; "
                                           "img-src data:; font-src data:; base-uri 'none'; form-action 'none'",
                "X-DNS-Prefetch-Control": "off",
            }
            page.route(url, lambda route: route.fulfill(body=source, content_type="text/html; charset=utf-8",
                                                       headers=headers), times=1)
            page.goto(url)
            # Playwright evaluation is privileged. Only evaluate these constant checks.
            page.evaluate("() => document.fonts.ready")
            if blocked:
                feedback["errors"].append("Blocked external request.")
            if page.evaluate("() => [...document.images].some(i => !i.naturalWidth)"):
                feedback["errors"].append("Missing image asset.")
            if page.evaluate("() => document.documentElement.scrollWidth > innerWidth"):
                feedback["warnings"].append("Possible horizontal overflow.")
            text = page.evaluate("() => document.body?.innerText || ''")

            # Exclude complete approved fields so a shared brand name cannot hide another credit.
            def approved_fields(value):
                if isinstance(value, dict):
                    for key, item in value.items():
                        if key.lower() in ("provider", "model", "author") and isinstance(item, str) and item.strip():
                            yield f"{key}: {item.strip()}"
                        label = re.sub(r"[_-]+|(?<=[a-z])(?=[A-Z])", " ", key)
                        if re.fullmatch(participants.BYLINE, label, re.I) and isinstance(item, str) and item.strip():
                            yield f"{label} {item.strip()}"
                        yield from approved_fields(item)
                elif isinstance(value, list):
                    for item in value:
                        yield from approved_fields(item)
                elif isinstance(value, str):
                    yield from re.findall(rf"\b(?:(?:model|provider):|{participants.BYLINE})[ \t]*[^\n,;|·]+",
                                          value, re.I)

            for field in sorted(set(approved_fields(brief)), key=len, reverse=True):
                text = re.sub(rf"\b{re.escape(field.strip())}(?!\w)", "", text, flags=re.I)
            known = participants.known_identity(identity)
            if re.search(rf"^\s*{participants.BYLINE}|\b{participants.SIGNATURE}{known}", text, re.I | re.M):
                feedback["errors"].append("Remove visible author attribution.")
            png = page.screenshot(animations="disabled", caret="hide")
            # A nonempty DOM can still be invisible or entirely outside the viewport.
            blank = page.evaluate("""async data => {
                if (!(document.body?.innerText.trim() || document.body?.childElementCount)) return true;
                const image = new Image();
                image.src = "data:image/png;base64," + data;
                await image.decode();
                const canvas = new OffscreenCanvas(image.width, image.height);
                const context = canvas.getContext("2d");
                context.drawImage(image, 0, 0);
                const pixels = context.getImageData(0, 0, image.width, image.height).data;
                return new Uint32Array(pixels.buffer).every((value, i, all) => value === all[0]);
            }""", base64.b64encode(png).decode())
            if blank:
                feedback["errors"].append("Empty viewport.")
                png = None
            chromium.close()
            return feedback, png
    except Exception:
        feedback["errors"].append("Render failed with offline Chromium.")
        return feedback, None
