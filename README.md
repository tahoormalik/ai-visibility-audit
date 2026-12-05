# AI Visibility Audit

Can ChatGPT, Claude and Perplexity actually read a local business's website? This tool checks, then writes a plain-language report and an email draft for the business owner.

More people now ask an AI assistant "best dentist near me" instead of searching Google. If a site blocks AI crawlers or doesn't describe itself in structured data, it can be left out of those answers. Many small business sites do this by accident (security plugins, template defaults).

## What it checks

- **AI crawler access:** reads `robots.txt` and flags rules that block `GPTBot`, `ClaudeBot`, `PerplexityBot`, `Google-Extended`, `OAI-SearchBot` and `CCBot`
- **Structured data:** parses schema.org JSON-LD for business types such as `Dentist`, `MedicalClinic` or `LocalBusiness`, and for `FAQPage` markup
- **Score and fixes:** combines the checks into a score and a short list of what to fix

## Output per website

| File | What it is |
|---|---|
| `reports/<domain>.md` | Audit report with findings and fixes |
| `reports/<domain>.email.txt` | Email draft for the owner. **Never sent automatically** |

## Usage

```bash
pip3 install requests beautifulsoup4

# One site
python3 audit.py https://example-clinic.com

# Batch: copy the examples, fill in leads.csv (columns: clinic, website)
cp leads.example.csv leads.csv
cp config.example.json config.json
python3 batch.py                          # -> queue.csv + drafts in reports/
python3 batch.py --mark-sent example.com  # never queue that domain again
```

## Outreach rules built in

- The contact email must come from the business's own website
- Every draft is reviewed and sent by hand, a few per day
- A business is never queued twice

## Stack

Python, `requests`, BeautifulSoup, JSON-LD parsing, CSV pipeline.

---

Built by [Tahoor Naveed](https://www.linkedin.com/in/tahoor-naveed-b40b4321a/). Portfolio: https://claude.ai/artifact/AsfXPJMk2cJodhZrGTpDTq
