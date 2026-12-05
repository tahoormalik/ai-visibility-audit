#!/usr/bin/env python3
"""Daily batch: audit leads, find the on-site email, queue drafts for YOUR approval. Never sends.
  python3 batch.py                 -> audits up to DAILY_CAP leads with a website, writes queue.csv + drafts
  python3 batch.py --mark-sent d   -> record that you emailed domain d (it is never queued again)
"""
import csv, json, os, sys, re
from urllib.parse import urljoin
import audit as A

DAILY_CAP = 15
def load(path):
    return list(csv.DictReader(open(path))) if os.path.exists(path) else []

def find_email(a):
    if a["emails"]:
        return a["emails"][0]
    for p in ("/contact", "/contact-us", "/about"):
        r = A.get(urljoin(a["url"], p))
        if r and r.status_code == 200:
            found = [e for e in set(re.findall(r"[\w.+-]+@[\w-]+\.[\w.-]+", r.text))
                     if not e.lower().endswith(("png", "jpg", "webp", "svg", "gif"))]
            if found:
                return sorted(found)[0]
    return ""

if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--mark-sent":
        with open("sent.csv", "a") as f: f.write(sys.argv[2].lower() + "\n")
        sys.exit("marked sent: " + sys.argv[2])
    cfg = json.load(open("config.json"))
    sent = {l.strip() for l in open("sent.csv")} if os.path.exists("sent.csv") else set()
    rows, done = [], 0
    for lead in load("leads.csv"):
        site = (lead.get("website") or "").strip()
        if not site or done >= DAILY_CAP:
            continue
        a = A.audit(site)
        if "error" in a:
            rows.append([lead["clinic"], site, "", "", "site did not load", ""]); continue
        if a["domain"] in sent:
            continue
        email = find_email(a)
        draft = A.email_txt(a, cfg)
        path = f"reports/{a['domain']}.email.txt"
        os.makedirs("reports", exist_ok=True)
        open(f"reports/{a['domain']}.md", "w").write(A.report_md(a))
        status = "READY - review then send manually" if (email and draft) else ("no on-site email - skip" if not email else "score too high - nothing to pitch")
        if draft: open(path, "w").write(draft)
        rows.append([lead["clinic"], a["domain"], a["score"], email, status, path if draft else ""])
        done += 1
    with open("queue.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["clinic", "domain", "score", "email", "status", "draft_file"]); w.writerows(rows)
    print(f"queued {len(rows)} rows -> queue.csv")
