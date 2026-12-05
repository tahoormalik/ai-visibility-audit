#!/usr/bin/env python3
"""AI-search visibility audit for a local business website.
Usage: python3 audit.py https://example-clinic.com [--out reports]
Outputs: reports/<domain>.md (report) and reports/<domain>.email.txt (draft, never auto-sent).
"""
import sys, re, json, argparse, os
from urllib.parse import urlparse, urljoin
import requests
from bs4 import BeautifulSoup

UA = {"User-Agent": "Mozilla/5.0 (compatible; VisibilityAudit/0.1)"}
AI_BOTS = ["GPTBot", "ClaudeBot", "PerplexityBot", "Google-Extended", "CCBot", "OAI-SearchBot"]
LOCAL_TYPES = {"LocalBusiness", "Dentist", "MedicalClinic", "Physician", "MedicalBusiness",
               "HealthAndBeautyBusiness", "BeautySalon", "HairSalon", "Restaurant",
               "Store", "ProfessionalService", "HomeAndConstructionBusiness", "Plumber"}

def get(url, timeout=15):
    try:
        return requests.get(url, headers=UA, timeout=timeout, allow_redirects=True)
    except requests.RequestException:
        return None

def jsonld_types(soup):
    types, has_faq = set(), False
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or "")
        except Exception:
            continue
        stack = data if isinstance(data, list) else [data]
        while stack:
            d = stack.pop()
            if isinstance(d, dict):
                t = d.get("@type")
                for x in (t if isinstance(t, list) else [t]):
                    if x:
                        types.add(x)
                        has_faq |= (x == "FAQPage")
                stack.extend(v for v in d.values() if isinstance(v, (dict, list)))
            elif isinstance(d, list):
                stack.extend(d)
    return types, has_faq

def robots_blocks(base):
    r = get(urljoin(base, "/robots.txt"))
    if not r or r.status_code != 200:
        return None, []
    blocked, agent = [], None
    for line in r.text.splitlines():
        line = line.split("#")[0].strip()
        if line.lower().startswith("user-agent:"):
            agent = line.split(":", 1)[1].strip()
        elif line.lower().startswith("disallow:") and agent:
            path = line.split(":", 1)[1].strip()
            if path == "/" and (agent in AI_BOTS or agent == "*"):
                blocked.append(agent)
    return True, sorted(set(blocked))

def audit(url):
    if not url.startswith("http"):
        url = "https://" + url
    r = get(url)
    if not r or r.status_code >= 400:
        return {"url": url, "error": "site did not load"}
    soup = BeautifulSoup(r.text, "html.parser")
    text = soup.get_text(" ", strip=True)
    base = f"{urlparse(r.url).scheme}://{urlparse(r.url).netloc}"
    types, has_faq = jsonld_types(soup)
    has_robots, blocked = robots_blocks(base)
    emails = sorted(set(re.findall(r"[\w.+-]+@[\w-]+\.[\w.-]+", r.text)))
    emails = [e for e in emails if not e.lower().endswith(("png", "jpg", "webp", "svg", "gif"))]
    q_heads = [h.get_text(" ", strip=True) for h in soup.find_all(["h2", "h3"])
               if h.get_text().strip().endswith("?")]
    checks = []  # (name, passed, weight, fix)
    def chk(name, ok, w, fix): checks.append((name, bool(ok), w, fix))
    chk("Loads over HTTPS", r.url.startswith("https"), 5, "Serve the site over HTTPS.")
    title = soup.title.string.strip() if soup.title and soup.title.string else ""
    chk("Has a descriptive title", 15 <= len(title) <= 70, 5, "Write a 15-70 character title with service + city.")
    md = soup.find("meta", attrs={"name": "description"})
    chk("Has meta description", md and md.get("content", "").strip(), 5, "Add a clear meta description.")
    chk("Single H1 heading", len(soup.find_all("h1")) == 1, 5, "Use exactly one H1 that names the service and location.")
    chk("LocalBusiness structured data", types & LOCAL_TYPES, 20,
        "Add LocalBusiness JSON-LD (name, address, phone, hours, services) so AI tools can read the facts.")
    chk("FAQ structured data", has_faq, 10, "Add an FAQ section with FAQPage schema answering common patient/customer questions.")
    chk("Question-style headings", len(q_heads) >= 3, 10, "Add 3+ headings phrased as real customer questions, answered directly beneath.")
    chk("Phone number on page", re.search(r"\+?\d[\d\s().-]{8,}\d", text), 5, "Show the phone number as plain text.")
    chk("Address / location on page", re.search(r"\b(street|st\.|road|rd\.|avenue|ave|suite|floor)\b", text, re.I), 5,
        "Show the full street address as plain text, matching Google Business Profile exactly.")
    chk("AI crawlers allowed (robots.txt)", has_robots is not None and not blocked, 10,
        f"robots.txt blocks: {', '.join(blocked) or 'n/a'}. Allow AI crawlers or answers will not cite you." if blocked else "Add a robots.txt that allows AI crawlers.")
    chk("Sitemap present", (get(urljoin(base, "/sitemap.xml")) or type("x", (), {"status_code": 0})).status_code == 200, 5, "Publish /sitemap.xml.")
    chk("Mobile viewport tag", soup.find("meta", attrs={"name": "viewport"}), 5, "Add a mobile viewport meta tag.")
    gmaps = any("google.com/maps" in (a.get("href") or "") or "g.page" in (a.get("href") or "") for a in soup.find_all("a"))
    chk("Links to Google Business Profile", gmaps, 5, "Link to your Google Business Profile and reviews page.")
    total = sum(w for _, _, w, _ in checks)
    score = round(100 * sum(w for _, ok, w, _ in checks if ok) / total)
    return {"url": r.url, "domain": urlparse(r.url).netloc.replace("www.", ""), "title": title,
            "score": score, "checks": checks, "emails": emails[:3]}

def report_md(a):
    out = [f"# AI Search Visibility Audit: {a['domain']}", "", f"**Score: {a['score']}/100**", "",
           "| Check | Result |", "|---|---|"]
    out += [f"| {n} | {'Pass' if ok else 'FAIL'} |" for n, ok, _, _ in a["checks"]]
    fails = sorted([c for c in a["checks"] if not c[1]], key=lambda c: -c[2])
    out += ["", "## Fix first"] + [f"{i}. **{n}**: {fix}" for i, (n, _, _, fix) in enumerate(fails[:5], 1)]
    return "\n".join(out)

def email_txt(a, cfg):
    fails = sorted([c for c in a["checks"] if not c[1]], key=lambda c: -c[2])[:3]
    if not fails:
        return None
    issues = "\n".join(f"- {n}: {fix}" for n, _, _, fix in fails)
    return f"""Subject: Quick note on how AI search sees {a['domain']}

Hi,

People now ask ChatGPT, Gemini and Perplexity who to book instead of only using Google. I ran a quick check on {a['domain']} and it scored {a['score']}/100 on what those tools need to recommend a business.

The top 3 things holding it back:
{issues}

These are all fixable in a few days. If you'd like, I can send the full list or fix them for you at a fixed price. If not, no worries and I won't email again.

{cfg.get('name','[Your name]')}
{cfg.get('country','[Country]')} | {cfg.get('contact','[contact]')}
"""

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("url"); ap.add_argument("--out", default="reports")
    args = ap.parse_args()
    cfg = json.load(open("config.json")) if os.path.exists("config.json") else {}
    a = audit(args.url)
    if "error" in a:
        sys.exit(f"{a['url']}: {a['error']}")
    os.makedirs(args.out, exist_ok=True)
    open(f"{args.out}/{a['domain']}.md", "w").write(report_md(a))
    e = email_txt(a, cfg)
    if e:
        open(f"{args.out}/{a['domain']}.email.txt", "w").write(e)
    print(f"{a['domain']}: {a['score']}/100  contact emails: {a['emails'] or 'none found'}")
