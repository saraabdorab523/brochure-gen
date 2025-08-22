# main.py
import os
import json
from typing import List, Dict
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from openai import OpenAI

# --- Setup --------------------------------------------------------------------
load_dotenv(override=True)
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
MODEL = "gpt-4o-mini"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/117.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

# --- Scraper ------------------------------------------------------------------
class Website:
    """
    Represents a scraped web page. Cleans scripts/styles and resolves links.
    """
    def __init__(self, url: str):
        self.url = url
        self.title = "No title found"
        self.text = ""
        self.links: List[str] = []
        self._fetch()

    def _fetch(self):
        try:
            resp = requests.get(self.url, headers=HEADERS, timeout=20)
            resp.raise_for_status()
        except Exception as e:
            self.text = f"[Error fetching {self.url}: {e}]"
            self.links = []
            return

        soup = BeautifulSoup(resp.content, "html.parser")

        if soup.title and soup.title.string:
            self.title = soup.title.string.strip()

        # Clean body text
        body = soup.body or soup
        for tag in body(["script", "style", "noscript", "img", "input", "svg", "picture", "source"]):
            tag.decompose()
        self.text = body.get_text(separator="\n", strip=True)

        # Collect links and absolutize
        raw_links = [a.get("href") for a in soup.find_all("a")]
        full_links: List[str] = []
        for link in raw_links:
            if not link:
                continue
            if link.startswith(("#", "mailto:", "tel:")):
                continue
            absolute = urljoin(self.url, link)
            if absolute.startswith("http"):
                full_links.append(absolute)

        # Filter common non-brochure pages
        blacklist = ("privacy", "terms", "cookie", "legal", "signin", "login")
        full_links = [l for l in full_links if not any(b in l.lower() for b in blacklist)]

        # Deduplicate while preserving order
        seen = set()
        deduped = []
        for l in full_links:
            if l not in seen:
                deduped.append(l)
                seen.add(l)

        self.links = deduped[:150]

    def get_contents(self) -> str:
        return f"Webpage Title:\n{self.title}\nWebpage Contents:\n{self.text}\n\n"

# --- Link selection via OpenAI -----------------------------------------------
LINK_SYSTEM_PROMPT = (
    "You are provided with a list of links from a company website. "
    "Select the most relevant links for a brochure: About page, Company page, "
    "Products/Services, Customers/Case Studies, and Careers/Jobs.\n"
    "Return ONLY valid JSON like:\n"
    "{\n"
    '  "links": [\n'
    '    {"type": "about page", "url": "https://full.url/about"},\n'
    '    {"type": "careers page", "url": "https://full.url/careers"}\n'
    "  ]\n"
    "}\n"
)

def get_links_user_prompt(website: Website) -> str:
    subset = website.links[:120]
    listed = "\n".join(subset) if subset else "(no links found)"
    return (
        f"Base URL: {website.url}\n"
        "From these links, pick the best for a brochure (full https URLs). "
        "Exclude Terms, Privacy, mailto, tel, login/sign-in.\n"
        "Links:\n"
        f"{listed}\n"
    )

def choose_relevant_links(url: str) -> Dict:
    website = Website(url)
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": LINK_SYSTEM_PROMPT},
            {"role": "user", "content": get_links_user_prompt(website)},
        ],
        response_format={"type": "json_object"},
    )
    content = resp.choices[0].message.content
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        return {"links": []}

# --- Gather details for brochure ---------------------------------------------
def get_all_details(url: str) -> str:
    result = "Landing page:\n"
    result += Website(url).get_contents()
    chosen = choose_relevant_links(url)
    for item in chosen.get("links", []):
        link_url = item.get("url")
        link_type = item.get("type", "related page")
        if not link_url:
            continue
        result += f"\n\n{link_type}\n"
        result += Website(link_url).get_contents()
    return result

# --- Brochure generation ------------------------------------------------------
BROCHURE_SYSTEM_PROMPT = (
    "You analyze several relevant pages from a company website and create a short, clear, "
    "professional brochure in Markdown for prospective customers, investors, and recruits. "
    "If information about culture, customers/case studies, or careers exists, include brief bullets. "
    "Avoid fluff; be factual and concise."
)

def get_brochure_user_prompt(company_name: str, url: str) -> str:
    body = get_all_details(url)
    body = body[:12_000]  # keep token usage reasonable
    return (
        f"You are looking at a company called: {company_name}\n"
        "Here are contents from its landing page and relevant pages. "
        "Use this to build a short brochure (Markdown):\n\n"
        f"{body}"
    )

def create_brochure(company_name: str, url: str) -> str:
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": BROCHURE_SYSTEM_PROMPT},
            {"role": "user", "content": get_brochure_user_prompt(company_name, url)},
        ],
    )
    return resp.choices[0].message.content
