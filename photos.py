#!/usr/bin/env python3
"""Download a free-to-use photo from Wikimedia Commons for an issue.

Usage: python3 photos.py 2026-12-19-lead "File:First choice.jpg" "File:Second choice.jpg"

Find candidate file names with a web search limited to commons.wikimedia.org. The
first one whose licence allows reuse is saved as images/NAME.jpg, and its "image"
block for the issue file is printed. Look at the photo, then fill in "alt", and
"caption" if it shows a different place or thing from the story.
Exit code 1 means no photo: publish that story without one.
No dependencies beyond the Python standard library.
"""
import html, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
API = "https://commons.wikimedia.org/w/api.php"
# Wikimedia asks automated clients to say who they are.
AGENT = "TheMorningAI/1.0 (https://themorningai.com)"
FREE = re.compile(r"^(CC0|Public domain|CC BY(-SA)? \d\.\d)$", re.I)
BUDGET = 240  # seconds to keep trying one request; Wikimedia limits shared addresses


def fetch(url):
    end = time.time() + BUDGET
    while True:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": AGENT})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except urllib.error.HTTPError as err:
            if err.code not in (429, 503):
                raise SystemExit("no photo: HTTP %d" % err.code)
            after = err.headers.get("Retry-After", "")
            wait = max(12, int(after) + 1 if after.isdigit() else 0)
            if time.time() + wait > end:
                raise SystemExit("no photo: Wikimedia is limiting requests, giving up")
            time.sleep(wait)
        except OSError as err:
            raise SystemExit("no photo: %s" % err)


def lookup(titles):
    """Return the Commons pages for the titles, in the order given."""
    data = json.loads(fetch(API + "?" + urllib.parse.urlencode(dict(
        action="query", format="json", formatversion=2, titles="|".join(titles), prop="imageinfo",
        iiurlwidth=1280, iiprop="url|size|mime|extmetadata"))))
    if "query" not in data:
        raise SystemExit("no photo: Wikimedia said %s" % data.get("error", {}).get("info", "nothing"))
    names = {n["from"]: n["to"] for n in data["query"].get("normalized", [])}
    pages = {p["title"]: p for p in data["query"]["pages"] if p.get("imageinfo")}
    return [pages[names.get(t, t)] for t in titles if names.get(t, t) in pages]


def details(page):
    info = page["imageinfo"][0]

    def meta(key):
        raw = info["extmetadata"].get(key, {}).get("value", "")
        return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", str(raw))).split())
    return info, meta


def usable(info, meta):
    return (bool(FREE.match(meta("LicenseShortName"))) and info["mime"] == "image/jpeg"
            and info["width"] >= 1200 and info["width"] > info["height"])


def get(name, titles):
    if not re.fullmatch(r"[a-z0-9-]+", name):
        raise SystemExit("name may only use a-z, 0-9 and -")
    for page in lookup(titles):
        info, meta = details(page)
        if usable(info, meta):
            break
        print("skipped %s: %s, %s, %dx%d" % (page["title"], meta("LicenseShortName") or "no licence",
                                            info["mime"], info["width"], info["height"]), file=sys.stderr)
    else:
        raise SystemExit("no photo: none of the files can be used")
    thumb = info["thumburl"].split("?")[0].replace("https://thumb.wikimedia.org/", "https://upload.wikimedia.org/")
    data = fetch(thumb)
    if data[:3] != b"\xff\xd8\xff":
        raise SystemExit("no photo: download was not a JPEG")
    os.makedirs(os.path.join(ROOT, "images"), exist_ok=True)
    with open(os.path.join(ROOT, "images", name + ".jpg"), "wb") as f:
        f.write(data)
    image = {"src": "images/%s.jpg" % name, "alt": "", "caption": "",
             "credit": "%s / Wikimedia Commons" % (meta("Artist") or "Unknown author"),
             "credit_url": info["descriptionurl"], "license": meta("LicenseShortName"),
             "license_url": meta("LicenseUrl"), "changes": "cropped"}
    print(json.dumps({"image": image}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    get(sys.argv[1], sys.argv[2:])
