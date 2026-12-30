"""Remove the unused AdSense code inherited from the reference pages.

usage: python -I strip_adsense.py <site_dir>     (build.py also calls strip())
"""
import glob, os, re, sys

RULES = [
    # class test inside the ad overlay guard (which stays: it protects Ad Manager anchor ads too)
    (r" \|\|(\r?\n)[ \t]*className\.includes\('adsbygoogle'\)", ""),
    (r"isAdSenseAnchorNode", "isAdAnchorNode"),
    # CSS for AdSense <ins> elements, which no page has
    (r"(?:\._50height |\.quiz-infeed-ad-(?:container|wrapper) )?\.adsbygoogle\s*\{[^}]*\}(?:\r?\n){0,2}", ""),
    # listener for an event only the AdSense loader fired
    (r"if \(requestPreload\(\)\) return;\s*window\.addEventListener\('adsense-ready'.*?\{ once: true \}\);",
     "requestPreload();"),
    # comments
    (r"Google AdSense Standards; ", ""),
    (r"Replacing a filled AdSense", "Replacing a filled ad"),
    (r"AdSense anchor/overlay", "ad anchor/overlay"),
    (r"AdSense (anchor|bottom anchor)", r"ad \1"),
]


def strip(site):
    changed = 0
    for f in glob.glob(os.path.join(site, "**/*"), recursive=True):
        if not f.endswith((".html", ".css", ".json")):
            continue
        with open(f, encoding="utf8", newline="") as fh:
            old = fh.read()
        new = old
        for pattern, repl in RULES:
            new = re.sub(pattern, repl, new, flags=re.S)
        if new != old:
            with open(f, "w", encoding="utf8", newline="") as fh:
                fh.write(new)
            changed += 1
    return changed


if __name__ == "__main__":
    print("files changed:", strip(sys.argv[1]))
