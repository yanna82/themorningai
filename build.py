#!/usr/bin/env python3
"""Render The Morning AI from issues/*.json.

Usage: python3 build.py
Writes: index.html (latest issue), issues/YYYY-MM-DD.html (one per issue), archive/index.html, privacy/index.html.
No dependencies beyond the Python standard library.
"""
import json, glob, os, html, datetime

ROOT = os.path.dirname(os.path.abspath(__file__))
CSS = open(os.path.join(ROOT, "template.css"), encoding="utf-8").read()
TAGLINE = "Everything in AI worth knowing before your coffee gets cold."
DISCLAIMER = ("The Morning AI is an independent daily AI brief. Summaries are written with AI assistance "
              "and link to their sources. Always check the source before you rely on it.")

# Address of waitlist/waitlist.php on Hostinger. Leave empty to hide the waitlist.
WAITLIST_URL = "https://waitlist.themorningai.com/waitlist.php"

# Most words each part may have, so the front page stays short and its columns balance.
LIMITS = {"lead.dek": 80, "lead.why": 50, "stories.text": 40, "stories.why": 25,
          "tool.text": 50, "fact.text": 45, "click.text": 30, "number.context": 30}


def too_long(issue):
    """List the parts of an issue that go over LIMITS."""
    found = []
    for key, limit in LIMITS.items():
        part, field = key.split(".")
        items = issue.get(part) or []
        for n, item in enumerate(items if isinstance(items, list) else [items], start=1):
            words = len(str(item.get(field, "")).split())
            if words > limit:
                where = "story %d" % n if part == "stories" else part
                found.append("too long: %s %s has %d words, limit %d" % (where, field, words, limit))
    return found


def e(s):
    return html.escape(str(s), quote=True)


def long_date(iso):
    d = datetime.date.fromisoformat(iso)
    return d.strftime("%A, ") + str(d.day) + d.strftime(" %B %Y")


def sources_html(sources):
    links = " &middot; ".join(
        '<a href="%s" rel="noopener">%s</a>' % (e(s["url"]), e(s["label"])) for s in sources)
    return '<div class="src">Source: %s</div>' % links


def fig_html(img, base):
    """Optional image: {"src": "images/x.jpg", "alt": "...", "caption": "optional", "credit": "Name / Unsplash", "credit_url": "...", "license": "CC BY 2.0", "license_url": "...", "changes": "cropped", "ai": false}"""
    if not img:
        return ""
    credit = e(img.get("credit", ""))
    if img.get("credit_url"):
        credit = '<a href="%s" rel="noopener">%s</a>' % (e(img["credit_url"]), credit)
    bits = [e(img["caption"])] if img.get("caption") else []
    if credit:
        bits.append(credit)
    if img.get("license"):
        lic = e(img["license"])
        if img.get("license_url"):
            lic = '<a href="%s" rel="license noopener">%s</a>' % (e(img["license_url"]), lic)
        bits.append(lic)
    if img.get("changes"):
        bits.append(e(img["changes"]))
    if img.get("ai"):
        bits.append("AI-generated illustration")
    return ('<figure class="pic"><img src="%s%s" alt="%s" loading="lazy"><figcaption>%s</figcaption></figure>'
            % (base, e(img["src"]), e(img.get("alt", "")), " &middot; ".join(bits)))


def why_html(text):
    return '<div class="why"><b>Why it matters</b>%s</div>' % e(text)


def tool_html(t):
    meta = []
    if t.get("good_for"):
        meta.append("Good for: " + e(t["good_for"]))
    if t.get("price"):
        meta.append("Price: " + e(t["price"]))
    meta = ('<p class="meta">%s</p>' % " &middot; ".join(meta)) if meta else ""
    link = ('<p class="go"><a href="%s" rel="noopener">%s</a></p>'
            % (e(t["url"]), e(t.get("label") or "Take a look"))) if t.get("url") else ""
    return ('<section class="tool">\n<h4>Tool of the day</h4>\n<h3>%s</h3>\n<p>%s</p>\n%s\n%s\n%s\n</section>'
            % (e(t["name"]), e(t["text"]), meta, link, sources_html(t["sources"])))


def fact_html(f):
    return ('<section class="fact">\n<h4>Small but true</h4>\n<p>%s</p>\n%s\n</section>'
            % (e(f["text"]), sources_html(f["sources"])))


WAITLIST_CSS = """  .waitlist { grid-column:1 / -1; border:1px solid var(--ink); background:#fff; padding:24px; margin:24px 0; text-align:center; }
  .waitlist h3 { font:700 28px/1.2 Georgia, serif; margin:0 0 8px; }
  .waitlist p { margin:0 auto; font-size:17px; max-width:620px; }
  .waitlist form { display:flex; gap:10px; max-width:520px; margin:16px auto 10px; }
  .waitlist input[type=email] { flex:1; min-width:0; padding:11px 12px; border:1px solid var(--ink); border-radius:0; background:var(--paper); color:var(--ink); font:16px system-ui, sans-serif; }
  .waitlist button { padding:11px 18px; border:0; background:var(--ink); color:var(--paper); font:600 15px system-ui, sans-serif; cursor:pointer; }
  .waitlist button:disabled { opacity:.6; cursor:default; }
  .waitlist .trap { position:absolute; left:-9999px; }
  .waitlist .status { font:600 15px/1.5 system-ui, sans-serif; }
  .waitlist .small { font:13px/1.5 system-ui, sans-serif; color:var(--muted); }
  @media (max-width:480px) { .waitlist form { flex-direction:column; } }
"""


def waitlist_html():
    """Signup box for the front page; empty until WAITLIST_URL is set."""
    if not WAITLIST_URL:
        return ""
    return """<section class="waitlist" id="waitlist">
<h3>Something new is coming</h3>
<p>We are working on a new product. Leave your email and we will tell you when it is ready.</p>
<form action="%s" method="post">
<input type="email" name="email" required maxlength="254" autocomplete="email" placeholder="you@example.com" aria-label="Email address">
<span class="trap" aria-hidden="true"><input type="text" name="website" tabindex="-1" autocomplete="off"></span>
<button type="submit">Join the waitlist</button>
</form>
<p class="status" role="status"></p>
<p class="small">We use your email only for news about this product. <a href="privacy/">Privacy</a></p>
<script>
(function () {
  var box = document.getElementById("waitlist"), form = box.querySelector("form");
  var button = form.querySelector("button"), status = box.querySelector(".status");
  form.addEventListener("submit", function (event) {
    event.preventDefault();
    button.disabled = true;
    status.textContent = "Adding you...";
    fetch(form.action, { method: "POST", body: new URLSearchParams(new FormData(form)) })
      .then(function (reply) { return reply.json(); })
      .then(function (result) {
        if (!result.ok) throw new Error("not saved");
        form.style.display = "none";
        status.textContent = "You are on the list. Thank you!";
      })
      .catch(function () {
        button.disabled = false;
        status.textContent = "That did not work. Please check the address and try again.";
      });
  });
})();
</script>
</section>""" % e(WAITLIST_URL)


def page(issue, base):
    """base is the relative path back to the site root ('' for index, '../' for issues/)."""
    lead = issue["lead"]
    out = []
    out.append('<article class="lead">\n<div class="kicker">Top story</div>\n%s<h2>%s</h2>\n<p class="dek">%s</p>\n%s\n%s\n</article>'
               % (fig_html(lead.get("image"), base), e(lead["headline"]), e(lead["dek"]), why_html(lead["why"]), sources_html(lead["sources"])))
    cards = []
    for i, s in enumerate(issue["stories"], start=2):
        kick = e(s["tag"]) if s.get("tag") else "%02d" % i
        cards.append('<article class="story">\n<div class="kicker">%s</div>\n%s<h3>%s</h3>\n<p>%s</p>\n%s\n%s\n</article>'
                     % (kick, fig_html(s.get("image"), base), e(s["headline"]), e(s["text"]), why_html(s["why"]), sources_html(s["sources"])))
    # Two columns of stories; on wide screens they sit left and right of the lead.
    half = (len(cards) + 1) // 2
    cols = "\n".join('<div class="col">\n%s\n</div>' % "\n".join(c) for c in (cards[:half], cards[half:]))
    out.append('<section class="grid">\n%s\n</section>' % cols)
    c, n = issue["click"], issue["number"]
    out.append('<section class="extras">\n<div class="extra">\n<h4>Worth a click</h4>\n<p><a href="%s" rel="noopener">%s</a>. %s</p>\n</div>\n'
               '<div class="extra">\n<h4>Number of the day</h4>\n<div class="big">%s</div>\n<p>%s</p>%s\n</div>\n</section>'
               % (e(c["url"]), e(c["label"]), e(c["text"]), e(n["value"]), e(n["context"]),
                  sources_html(n["sources"]) if n.get("sources") else ""))
    if issue.get("tool"):
        out.append(tool_html(issue["tool"]))
    if issue.get("fact"):
        out.append(fact_html(issue["fact"]))
    waitlist = waitlist_html() if base == "" else ""
    if waitlist:
        out.append(waitlist)
    body = "\n".join(out)
    title = "The Morning AI: " + lead["headline"]
    desc = lead["dek"][:155]
    return """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%(title)s</title>
<meta name="description" content="%(desc)s">
<link rel="canonical" href="https://themorningai.com/%(canon)s">
<style>
%(css)s</style>
<script data-goatcounter="https://tmai.goatcounter.com/count"
        async src="//gc.zgo.at/count.js"></script>
</head>
<body>
<div class="wrap">
  <div class="topbar"><span>%(date)s</span><span>Five stories. Two minutes.</span></div>
  <header class="masthead">
    <h1><a href="%(base)s./" style="color:inherit;text-decoration:none">The Morning <em>AI</em></a></h1>
    <p>%(tag)s</p>
  </header>
  <main%(cls)s>
%(body)s
    <div class="coming">A new issue every morning. Bookmark this page.</div>
    <nav class="archive"><a href="%(base)sarchive/">Past issues</a></nav>
  </main>
  <footer>%(disc)s<br>Contact: <a href="mailto:netyanna@proton.me" style="color:inherit">netyanna@proton.me</a> &middot; <a href="%(base)sprivacy/" style="color:inherit">Privacy</a></footer>
</div>
</body>
</html>
""" % dict(title=e(title), desc=e(desc), canon=("" if base == "" else "issues/%s.html" % issue["date"]),
           css=CSS + (WAITLIST_CSS if waitlist else ""), date=e(long_date(issue["date"])), base=base,
           cls="" if lead.get("image") else ' class="nophoto"', tag=e(TAGLINE), body=body, disc=e(DISCLAIMER))


def archive(issues):
    items = "\n".join(
        '<li><a href="../issues/%s.html"><span class="d">%s</span> %s</a></li>'
        % (i["date"], e(long_date(i["date"])), e(i["lead"]["headline"])) for i in issues)
    return """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Past issues | The Morning AI</title>
<style>
%(css)s
  main { display:block; }
  ul.list { list-style:none; padding:0; margin:24px 0; }
  ul.list li { padding:14px 0; border-bottom:1px solid var(--line); }
  ul.list a { color:var(--ink); text-decoration:none; font:700 20px/1.3 Georgia, serif; }
  ul.list a:hover { color:var(--accent); }
  ul.list .d { display:block; font:600 12px system-ui, sans-serif; letter-spacing:.1em; text-transform:uppercase; color:var(--muted); margin-bottom:2px; }
</style>
<script data-goatcounter="https://tmai.goatcounter.com/count"
        async src="//gc.zgo.at/count.js"></script>
</head>
<body>
<div class="wrap">
  <header class="masthead">
    <h1><a href="../" style="color:inherit;text-decoration:none">The Morning <em>AI</em></a></h1>
    <p>Past issues</p>
  </header>
  <main><ul class="list">
%(items)s
  </ul></main>
  <footer>%(disc)s<br>Contact: <a href="mailto:netyanna@proton.me" style="color:inherit">netyanna@proton.me</a> &middot; <a href="../privacy/" style="color:inherit">Privacy</a></footer>
</div>
</body>
</html>
""" % dict(css=CSS, items=items, disc=e(DISCLAIMER))


WAITLIST_PRIVACY = """    <h2>Waitlist</h2>
    <p>If you join the waitlist, we store your email address and the time you signed up, on our web host, Hostinger. We use them only to send you news about the product. To be removed from the list, write to the contact address below and we will delete your entry.</p>
"""


def privacy():
    return """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Privacy | The Morning AI</title>
<link rel="canonical" href="https://themorningai.com/privacy/">
<style>
%(css)s
  main { display:block; max-width:720px; margin:0 auto; padding:30px 0; }
  main h2 { font:700 28px/1.2 Georgia, serif; margin:0 0 10px; }
  main p { margin:0 0 26px; }
</style>
<script data-goatcounter="https://tmai.goatcounter.com/count"
        async src="//gc.zgo.at/count.js"></script>
</head>
<body>
<div class="wrap">
  <header class="masthead">
    <h1><a href="../" style="color:inherit;text-decoration:none">The Morning <em>AI</em></a></h1>
    <p>Privacy</p>
  </header>
  <main>
    <h2>Visitor statistics</h2>
    <p>We use <a href="https://www.goatcounter.com/help/privacy" rel="noopener">GoatCounter</a> to count visits. It records which pages are viewed, the site you came from, and your browser, operating system, screen size, language and approximate location. It uses no cookies and doesn't store your IP address.</p>
%(waitlist)s  </main>
  <footer>%(disc)s<br>Contact: <a href="mailto:netyanna@proton.me" style="color:inherit">netyanna@proton.me</a></footer>
</div>
</body>
</html>
""" % dict(css=CSS, disc=e(DISCLAIMER), waitlist=WAITLIST_PRIVACY if WAITLIST_URL else "")


def main():
    issues = []
    for p in sorted(glob.glob(os.path.join(ROOT, "issues", "*.json")), reverse=True):
        issues.append(json.load(open(p, encoding="utf-8")))
    if not issues:
        raise SystemExit("no issues found")
    for i in issues:
        open(os.path.join(ROOT, "issues", i["date"] + ".html"), "w", encoding="utf-8").write(page(i, "../"))
    open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8").write(page(issues[0], ""))
    os.makedirs(os.path.join(ROOT, "archive"), exist_ok=True)
    open(os.path.join(ROOT, "archive", "index.html"), "w", encoding="utf-8").write(archive(issues))
    os.makedirs(os.path.join(ROOT, "privacy"), exist_ok=True)
    open(os.path.join(ROOT, "privacy", "index.html"), "w", encoding="utf-8").write(privacy())
    for line in too_long(issues[0]):
        print(line)
    print("built %d issue(s); latest %s" % (len(issues), issues[0]["date"]))


if __name__ == "__main__":
    main()
