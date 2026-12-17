import json, os, sys, urllib.request
from html.parser import HTMLParser
from urllib.parse import urljoin

BASE = "https://dgma.gov.in/nautical-wing/"
PAGES = [BASE + p for p in ("nw-monthly-examination-schedule",
                            "nw-examination-notices",
                            "nautical-examinations")]
TOPIC = os.environ["NTFY_TOPIC"]
STATE = "seen.json"

class Rows(HTMLParser):
    """Collects (title, link) for each table row that has a download link."""
    def __init__(self):
        super().__init__()
        self.rows, self.text, self.link = [], [], None
    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.text, self.link = [], None
        href = dict(attrs).get("href") or ""
        if tag == "a" and "/download/" in href:
            self.link = self.link or href
    def handle_data(self, data):
        self.text.append(data)
    def handle_endtag(self, tag):
        if tag == "tr" and self.link:
            title = " ".join(" ".join(self.text).split())
            self.rows.append((title, urljoin(BASE, self.link)))

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "ignore")

def notify(message, link):
    req = urllib.request.Request(
        "https://ntfy.sh/" + TOPIC, data=message.encode(),
        headers={"Title": "DGMA exam alert", "Priority": "urgent", "Click": link})
    urllib.request.urlopen(req, timeout=30)

def main():
    first = not os.path.exists(STATE)
    seen = set() if first else set(json.load(open(STATE)))
    found, errors = {}, []
    for page in PAGES:
        try:
            p = Rows()
            p.feed(fetch(page))
            if not p.rows:
                raise ValueError("no notices found (page layout changed?)")
            found.update({link: title for title, link in p.rows})
        except Exception as e:
            errors.append(f"{page}: {e}")
    if not found:
        sys.exit("\n".join(errors))
    if first:
        notify("Monitoring started. You'll be alerted about new booking notices.", PAGES[0])
    else:
        for link, title in found.items():
            if link not in seen and "booking" in title.lower():
                notify(title[:500], link)
    json.dump(sorted(seen | set(found)), open(STATE, "w"), indent=1)
    if errors:
        sys.exit("\n".join(errors))

if __name__ == "__main__":
    main()
