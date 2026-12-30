"""Build the static quizvoro site from the saved reference pages.

usage: python -I build.py <ref_dir> <out_dir>
"""
import glob, html, json, os, re, shutil, sys, urllib.request
from PIL import Image, ImageDraw, ImageFont

sys.path.append(os.path.dirname(os.path.abspath(__file__)))  # -I leaves it out
from strip_adsense import strip

REF, OUT = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__))
BRAND, DOMAIN = "quizvoro", "quizvoro.org"


def read(p):
    return open(p, encoding="utf8", errors="replace").read()


# the source site's address and name are read from the saved pages, not written here
ORIGIN = re.search(r'<meta property="og:url" content="(https://[^/"]+)', read(os.path.join(REF, "intro_question.html"))).group(1)
HOST = ORIGIN.split("//")[1]
APEX = ".".join(HOST.split(".")[-2:])
OLD = APEX.split(".")[0]


def write(rel, text):
    p = os.path.join(OUT, rel)
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    open(p, "w", encoding="utf8", newline="\n").write(text)


def ref(name):
    return read(os.path.join(REF, name))


# ---------------------------------------------------------------- quiz data
quizzes = {}
for f in glob.glob(os.path.join(REF, "assets/storage/quizzes/quiz_*.json")):
    q = json.loads(read(f))
    quizzes[q["id"]] = q

# every "load more" card on the home page (fetched once, then cached)
cache = os.path.join(REF, "more_all.json")
if not os.path.exists(cache):
    cards, offset = [], 2
    for _ in range(60):
        req = urllib.request.Request(f"{ORIGIN}/home/load-more?offset={offset}&limit=5&category_id=all",
                                     headers={"X-Requested-With": "XMLHttpRequest", "User-Agent": "Mozilla/5.0"})
        d = json.load(urllib.request.urlopen(req, timeout=60))
        cards.append(d.get("html", ""))
        if not d.get("has_more"):
            break
        offset = d["next_offset"]
    json.dump(cards, open(cache, "w", encoding="utf8"))
more_html = "".join(json.load(open(cache, encoding="utf8")))

# encrypted quiz URLs -> numeric ids
url_ids = {}
for text in [read(f) for f in glob.glob(os.path.join(REF, "*.html"))] + [more_html]:
    for url, qid in re.findall(r'href="(%s/quiz/[^"]+/entry)"[^>]*?data-quiz-id="(\d+)"' % re.escape(ORIGIN), text):
        url_ids[url] = int(qid)


# cards without an id (result page): match them by the quiz title above the link
by_title = {q["title"].strip(): i for i, q in quizzes.items()}
for text in [read(f) for f in glob.glob(os.path.join(REF, "*.html"))]:
    for m in re.finditer(r'href="(%s/quiz/[^"]+/entry)"' % re.escape(ORIGIN), text):
        heads = re.findall(r"<h\d[^>]*>\s*([^<]+?)\s*</h\d>", text[max(0, m.start() - 2500):m.start()])
        if heads and m.group(1) not in url_ids and html.unescape(heads[-1]) in by_title:
            url_ids[m.group(1)] = by_title[html.unescape(heads[-1])]

# ---------------------------------------------------------------- transforms
def rebrand(t):
    t = t.replace("| Qu... ", "").replace("| Qu...", "")
    t = t.replace("https:\\/\\/" + HOST + "\\/", "\\/")
    t = t.replace("\\/\\/" + HOST, "\\/\\/" + DOMAIN).replace("\\/\\/" + APEX, "\\/\\/" + DOMAIN)
    # same-site links become root-relative so the site works on any host
    t = re.sub(r'((?:href|src|action)=")%s/?' % re.escape(ORIGIN), r"\1/", t)
    t = re.sub(r"(['\"])%s/" % re.escape(ORIGIN), r"\1/", t)
    t = re.sub(r"https://(?:www\.)?(?:twitter|facebook|instagram)\.com/%s|https://(?:www\.)?linkedin\.com/company/%s" % (OLD, OLD), "#", t)
    t = t.replace(HOST, DOMAIN).replace(APEX, DOMAIN)
    t = t.replace(OLD.upper(), BRAND.upper()).replace(OLD.capitalize(), BRAND).replace(OLD, "quizvoro")
    # the original operator's company details must not appear as yours
    t = re.sub(r"Prince IT Solutions?", "[Your company name]", t)
    t = t.replace("Surat, Gujarat", "[Your city, state]").replace("Surat", "[Your city]")
    return t


DROP_SCRIPTS = ("AW-17257662048", "loadAdSense", "window.adBreak = window.adBreak ||", "loadAnalytics",
                "firebase-messaging-sw", "window.adsenseClientId")
ADS_TXT_PUB = "pub-7790317802162689"
# Ad Manager display units: name: fixed 300x250?
AD_UNITS = {"bfg_quiz_home": False, "bfg_quiz_start": True, "bfg_top": False, "bfg_result": True,
            "bfg_content": False}
LOADER = '<script async src="https://securepubads.g.doubleclick.net/tag/js/gpt.js" crossorigin="anonymous"></script>\n'
OLD_SLOT = re.compile(r'<div class="google-ad-container[^"]*"[^>]*>.*?</label>\s*</div>\s*</div>', re.S)


def unit(name):
    if AD_UNITS[name]:
        box = f'<div data-gam-unit="{name}" data-gam-fixed style="display:inline-block;width:300px;height:250px"></div>'
    else:
        box = f'<div data-gam-unit="{name}" style="display:block;min-height:50px"></div>'
    return (f'<div class="bfg-ad" style="width:100%;margin:12px auto;text-align:center">\n<!-- {name} -->\n{box}\n'
            '<div style="letter-spacing:3px;color:rgba(100,116,139,.6);font:400 9px Arial,sans-serif">ADVERTISEMENT</div>\n</div>')


def insert(text, pattern, block, nth=0, after=False):
    m = list(re.finditer(pattern, text, re.S))[nth]
    at = m.end() if after else m.start()
    return text[:at] + block + "\n" + text[at:]


def place_ads(rel, text):
    last = rel.split("/")[-1]
    had_slot = bool(OLD_SLOT.search(text))
    if rel in ("home", "intro/question"):
        name = "bfg_top"
    elif last == "entry":
        name = "bfg_quiz_start"
    elif last == "result" or rel == "intro/success":
        name = "bfg_result"
    else:
        name = "bfg_content"

    if last == "play":
        text = OLD_SLOT.sub("", text)
        return insert(text, r'<section class="dashboard-page"[^>]*>', unit("bfg_top"), after=True)
    text = OLD_SLOT.sub(lambda m: unit(name), text)
    if rel.startswith("games/") and not had_slot:
        end = text.index('<div class="desktop-right-panel"')
        at = text.rindex("</section>", 0, end)
        text = text[:at] + unit("bfg_content") + "\n" + text[at:]
    if rel == "home":
        card = r'<div class="col-12">\s*<div class="quiz-card fade-in most-playing-quiz"'
        text = insert(text, card, '<div class="col-12">' + unit("bfg_quiz_home") + "</div>", nth=4)
        text = insert(text, card, '<div class="col-12">' + unit("bfg_quiz_home") + "</div>", nth=2)
        text = insert(text, r'<section class="quiz-listings-section"', unit("bfg_result"))
        text = insert(text, r'<div id="noMoreQuizzes".*?</div>', unit("bfg_quiz_home"), after=True)
    return text


HEAD_SCRIPTS = (LOADER +
                '<script src="/js/site-config.js"></script>\n'
                '<script src="/js/mock-api.js"></script>\n'
                '<script src="/js/ads.js"></script>\n')


def clean(t):
    for url, qid in url_ids.items():
        t = t.replace(url, f"/quiz/{qid}/entry")

    def script(m):
        attrs, body = m.group(1), m.group(2)
        if "googletagmanager" in attrs or any(k in body for k in DROP_SCRIPTS):
            return ""
        return m.group(0)

    t = re.sub(r"<script([^>]*)>(.*?)</script>", script, t, flags=re.S)
    t = re.sub(r'<meta[^>]+http-equiv="origin-trial"[^>]*>', "", t)
    t = re.sub(r'(<meta name="csrf-token" content=")[^"]*', r"\1", t)
    t = re.sub(r'<input type="hidden" name="_token"[^>]*>', "", t)
    t = re.sub(r"('X-CSRF-TOKEN': ')[^']*", r"\1", t)
    t = re.sub(r"(csrfToken: ')[^']*", r"\1", t)
    t = re.sub(r'data-ad-client="[^"]*"', 'data-ad-client=""', t)
    t = re.sub(r'data-ad-slot="[^"]*"', 'data-ad-slot=""', t)
    t = t.replace("ca-pub-3550495048419194", "")
    t = re.sub(r'<link rel="(?:preconnect|dns-prefetch)" href="(?:https:)?//(?:pagead2|tpc)\.googlesyndication\.com"[^>]*>', "", t)
    t = re.sub(r'<script src="[^"]*performance-core\.js[^"]*"[^>]*></script>', "", t)
    t = t.replace("<head>", "<head>\n" + HEAD_SCRIPTS, 1)
    t = rebrand(t)
    return re.sub(r'href="(?:https://%s)?/oauth/google"' % re.escape(DOMAIN),
                  'href="#" data-not-connected="Google sign-in"', t)


def page(rel, text):
    text = place_ads(rel, text)
    own = f"https://{DOMAIN}/{rel}"
    text = re.sub(r"(?:https://[\w.]+)?/quiz/eyJ[\w=]+/(?:entry|result|play|question/\d+)", own, text)
    # the Snake board measures its box before the page is revealed
    text = text.replace("container.offsetWidth - 32;", "(container.offsetWidth || Math.min(window.innerWidth, 420)) - 32;")
    text = re.sub(r'(<link rel="canonical" href=")[^"]*', lambda m: m.group(1) + own, text)
    text = re.sub(r'(<meta (?:property|name)="(?:og|twitter):url" content=")[^"]*', lambda m: m.group(1) + own, text)
    write(rel.strip("/") + "/index.html" if rel else "index.html", text)


shutil.rmtree(OUT, ignore_errors=True)
shutil.copytree(os.path.join(REF, "assets"), OUT)

# ---------------------------------------------------------------- simple pages
for f in glob.glob(os.path.join(REF, "*.html")):
    name = os.path.basename(f)[:-5]
    if name.startswith("quiz_") and name[5:].isdigit() or name in ("play", "result", "login"):
        continue
    route = name
    for prefix in ("intro_", "blog_", "games_"):
        if name.startswith(prefix):
            route = prefix[:-1] + "/" + name[len(prefix):]
    t = read(f)
    if route == "home":
        # hidden tab of third-party news headlines: not part of the visible UI
        t = re.sub(r'(<div class="tab-pane fade" id="editors"[^>]*>).*?(?=\s*</div>\s*</section>|\s*<!-- )',
                   r"\1</div>", t, count=1, flags=re.S) if "timesofindia" in t else t
        t = re.sub(r'<div class="article-card">.*?READ MORE\s*</a>\s*</div>\s*</div>', "", t, flags=re.S)
        modal = re.search(r'<div[^>]*id="insufficientCoinsModal".*?(?=<script|<style)', ref("quiz_2.html"), re.S)
        if modal and 'id="insufficientCoinsModal"' not in t[t.find("<body"):]:
            tpl = '<template id="insufficientTpl">' + modal.group(0) + "</template>\n"
            t = t.replace("<body", "<body", 1)
            t = re.sub(r"(<body[^>]*>)", lambda m: m.group(1) + tpl, t, count=1)
    page(route, clean(t))
shutil.copy(os.path.join(OUT, "intro/question/index.html"), os.path.join(OUT, "index.html"))

# ---------------------------------------------------------------- quiz pages
entry_tpl, play_tpl, result_tpl = ref("quiz_1.html"), ref("play.html"), ref("result.html")
SAMPLE_TITLE = "Software Development"
SAMPLE_DESC = "Code, databases, and APIs - test your software knowledge."

for qid, q in quizzes.items():
    title, desc = html.escape(q["title"]), html.escape(q.get("description") or "")
    cat = html.escape(q.get("category") or "")
    fee = int(q.get("entry_fee") or 0)

    e = entry_tpl
    e = re.sub(r'(<h1 class="section-title">)[^<]*', lambda m: m.group(1) + title, e)
    e = e.replace(SAMPLE_DESC, desc)
    if fee:
        e = e.replace('<span class="text-success">FREE</span>', str(fee)).replace("Start Quiz (FREE)", f"Start Quiz ({fee} coins)")
    e = re.sub(r"<span>\d+ Qs</span>", f"<span>{q['question_count']} Qs</span>", e)
    e = re.sub(r'<form action="[^"]+/start" method="POST">',
               f'<form action="/quiz/{qid}/play/" method="get" data-entry-fee="{fee}">', e)
    page(f"quiz/{qid}/entry", clean(e))

    data = {"quizId": qid, "attemptId": 1, "encodedQuizId": str(qid), "quizTitle": q["title"], "questions": [],
            "totalQuestions": q["question_count"], "startQuestion": 1, "rightAnswers": 0, "wrongAnswers": 0,
            "submitUrl": f"/quiz/{qid}/submit-answers", "resultUrl": f"/quiz/{qid}/result/",
            "quizJsonUrl": f"/storage/quizzes/quiz_{qid}.json"}
    p = re.sub(r'(<script[^>]*id="quizQuestionsData"[^>]*>).*?(</script>)',
               lambda m: m.group(1) + json.dumps(data).replace("</", "<\\/") + m.group(2), play_tpl, flags=re.S)
    p = p.replace(SAMPLE_TITLE, title)
    page(f"quiz/{qid}/play", clean(p))

    r = result_tpl
    r = re.sub(r'(<h2 class="result-category-name[^>]*>)[^<]*', lambda m: m.group(1) + cat, r)
    r = r.replace('<span class="score-value text-warning fw-bold">1040</span>',
                  '<span class="score-value text-warning fw-bold" data-result="score">0</span>')
    r = re.sub(r'<span class="reward-amount text-warning fw-bold">\d+</span>',
               '<span class="reward-amount text-warning fw-bold" data-result="coins">0</span>', r)
    r = re.sub(r'(style="font-size: 1\.25rem;">)\d+', r'\1<span data-result="balance">0</span>', r)
    for cls, key in (("stat-correct", "correct"), ("stat-wrong", "wrong")):
        r = re.sub(r'(%s.*?<div class="stat-value">)\d+' % cls, r'\1<span data-result="%s">0</span>' % key, r, count=1, flags=re.S)
    page(f"quiz/{qid}/result", clean(r))

# ---------------------------------------------------------------- shared data and scripts
write("data/quiz-cards.json", json.dumps({"html": clean(more_html).replace('<head>', '')}))
for f in glob.glob(os.path.join(HERE, "js/*.js")):
    shutil.copy(f, os.path.join(OUT, "js", os.path.basename(f)))
for f in glob.glob(os.path.join(OUT, "**/*"), recursive=True):
    own = os.path.basename(f) in ("mock-api.js", "ads.js", "site-config.js", "game-interstitial-ads.min.js")
    if os.path.isfile(f) and f.endswith((".js", ".css")) and "bootstrap" not in f and not own:
        t = read(f).replace("ca-pub-3550495048419194", "")
        write(os.path.relpath(f, OUT), rebrand(t))
write("ads.txt", "google.com, %s, DIRECT, f08c47fec0942fa0\n" % ADS_TXT_PUB)
os.remove(os.path.join(OUT, "js/performance-core.js"))

strip(OUT)

# ---------------------------------------------------------------- images
for f in glob.glob(os.path.join(OUT, "img/categories/*.webp")):
    im = Image.open(f)
    im.thumbnail((800, 800))
    im.save(f, "WEBP", quality=80)


def font(size):
    return ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", size)


def mark(size):
    im = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, 511, 511), 112, fill="#8b5cf6")
    d.text((256, 262), "Q", font=font(300), fill="#ffffff", anchor="mm")
    d.ellipse((366, 58, 446, 138), fill="#fbbf24")
    return im.resize((size, size), Image.LANCZOS)


mark(512).save(os.path.join(OUT, "img/image.png"))
mark(96).save(os.path.join(OUT, "img/favicon/favicon-96x96.png"))
mark(180).save(os.path.join(OUT, "img/favicon/apple-touch-icon.png"))
mark(48).save(os.path.join(OUT, "img/favicon/favicon.ico"), sizes=[(16, 16), (32, 32), (48, 48)])
write("img/favicon/favicon.svg",
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512"><rect width="512" height="512" rx="112" fill="#8b5cf6"/>'
      '<text x="256" y="362" font-family="Arial" font-weight="700" font-size="300" fill="#fff" text-anchor="middle">Q</text>'
      '<circle cx="406" cy="98" r="40" fill="#fbbf24"/></svg>')
seo = Image.new("RGB", (1200, 630), "#0c0a1a")
seo.paste(mark(220), (490, 110), mark(220))
d = ImageDraw.Draw(seo)
d.text((600, 420), BRAND, font=font(96), fill="#ffffff", anchor="mm")
d.text((600, 510), "Play Quizzes & Win Coins", font=font(44), fill="#fbbf24", anchor="mm")
seo.save(os.path.join(OUT, "landingpage/img/seo.webp"), "WEBP", quality=88)

# desktop side panel artwork: our own, replaces the original
S = 1000
art = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(art)
d.ellipse((150, 90, 850, 790), fill=(139, 92, 246, 38))
d.text((500, 120), BRAND, font=font(104), fill="#ffffff", anchor="mm")
for x, y, r in ((190, 330, 44), (820, 290, 34), (850, 570, 48), (160, 620, 30)):
    d.ellipse((x - r, y - r, x + r, y + r), fill="#fbbf24", outline="#f59e0b", width=8)
    d.ellipse((x - r // 2, y - r // 2, x + r // 2, y + r // 2), outline="#fff3c4", width=5)
# quiz card with a ticked answer
d.rounded_rectangle((270, 240, 730, 700), 48, fill="#1e1b3a", outline="#8b5cf6", width=8)
d.ellipse((440, 270, 560, 390), fill="#8b5cf6")
d.text((500, 332), "?", font=font(84), fill="#ffffff", anchor="mm")
for i, on in enumerate((False, True, False)):
    top = 430 + i * 84
    d.rounded_rectangle((320, top, 680, top + 60), 30, fill="#10b981" if on else "#312e5a")
    d.ellipse((336, top + 12, 372, top + 48), fill="#ffffff" if on else "#6d67a8")
    if on:
        d.line((344, top + 31, 352, top + 39, 365, top + 22), fill="#10b981", width=7, joint="curve")
    d.rounded_rectangle((394, top + 23, 610 - i * 30, top + 37), 7, fill="#ffffff" if on else "#8c86c4")
d.text((500, 815), "Play Quizzes & Win Coins", font=font(58), fill="#fbbf24", anchor="mm")
d.text((500, 895), DOMAIN, font=font(40), fill="#a5a0d6", anchor="mm")
art.save(os.path.join(OUT, "img/monetization.webp"), "WEBP", quality=90)

print("quizzes:", len(quizzes), "| pages:", len(glob.glob(os.path.join(OUT, "**/index.html"), recursive=True)))
left = [f for f in glob.glob(os.path.join(OUT, "**/*"), recursive=True)
        if f.endswith((".html", ".js", ".css", ".json", ".svg")) and re.search(OLD + "|3550495048419194|17257662048|6CSKDVW4MP", read(f), re.I)]
print("files still mentioning the old brand or IDs:", left[:10], len(left))
