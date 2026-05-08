"""Browser tasks. Quick actions via webbrowser; rich tasks via Playwright."""
from __future__ import annotations

import urllib.parse
import webbrowser

# Common sites — short name → URL
SITE_URLS: dict[str, str] = {
    # Google ecosystem
    "google": "https://www.google.com",
    "gmail": "https://mail.google.com",
    "mail": "https://mail.google.com",
    "google mail": "https://mail.google.com",
    "drive": "https://drive.google.com",
    "google drive": "https://drive.google.com",
    "docs": "https://docs.google.com",
    "google docs": "https://docs.google.com",
    "sheets": "https://sheets.google.com",
    "google sheets": "https://sheets.google.com",
    "slides": "https://slides.google.com",
    "calendar": "https://calendar.google.com",
    "google calendar": "https://calendar.google.com",
    "meet": "https://meet.google.com",
    "google meet": "https://meet.google.com",
    "maps": "https://maps.google.com",
    "google maps": "https://maps.google.com",
    "translate": "https://translate.google.com",
    "photos": "https://photos.google.com",
    "google photos": "https://photos.google.com",
    "keep": "https://keep.google.com",

    # Video
    "youtube": "https://www.youtube.com",
    "yt": "https://www.youtube.com",
    "youtube music": "https://music.youtube.com",
    "netflix": "https://www.netflix.com",
    "prime video": "https://www.primevideo.com",
    "amazon prime": "https://www.primevideo.com",
    "hotstar": "https://www.hotstar.com",
    "disney plus": "https://www.disneyplus.com",
    "disney+": "https://www.disneyplus.com",
    "hbo": "https://www.max.com",
    "max": "https://www.max.com",
    "twitch": "https://www.twitch.tv",
    "vimeo": "https://vimeo.com",
    "zee5": "https://www.zee5.com",
    "sonyliv": "https://www.sonyliv.com",
    "jiocinema": "https://www.jiocinema.com",

    # Music
    "spotify": "https://open.spotify.com",
    "apple music": "https://music.apple.com",
    "soundcloud": "https://soundcloud.com",
    "gaana": "https://gaana.com",

    # Social
    "twitter": "https://x.com",
    "x": "https://x.com",
    "instagram": "https://www.instagram.com",
    "ig": "https://www.instagram.com",
    "facebook": "https://www.facebook.com",
    "fb": "https://www.facebook.com",
    "linkedin": "https://www.linkedin.com",
    "reddit": "https://www.reddit.com",
    "threads": "https://www.threads.net",
    "mastodon": "https://mastodon.social",
    "bluesky": "https://bsky.app",
    "pinterest": "https://www.pinterest.com",
    "tumblr": "https://www.tumblr.com",
    "snapchat": "https://web.snapchat.com",
    "tiktok": "https://www.tiktok.com",
    "discord": "https://discord.com/app",
    "whatsapp": "https://web.whatsapp.com",
    "telegram": "https://web.telegram.org",
    "messenger": "https://www.messenger.com",
    "quora": "https://www.quora.com",

    # Dev / tech
    "github": "https://github.com",
    "gitlab": "https://gitlab.com",
    "bitbucket": "https://bitbucket.org",
    "stackoverflow": "https://stackoverflow.com",
    "stack overflow": "https://stackoverflow.com",
    "stack exchange": "https://stackexchange.com",
    "huggingface": "https://huggingface.co",
    "hugging face": "https://huggingface.co",
    "kaggle": "https://www.kaggle.com",
    "colab": "https://colab.research.google.com",
    "google colab": "https://colab.research.google.com",
    "replit": "https://replit.com",
    "codepen": "https://codepen.io",
    "jsfiddle": "https://jsfiddle.net",
    "leetcode": "https://leetcode.com",
    "hackerrank": "https://www.hackerrank.com",
    "codeforces": "https://codeforces.com",
    "codechef": "https://www.codechef.com",
    "geeksforgeeks": "https://www.geeksforgeeks.org",
    "gfg": "https://www.geeksforgeeks.org",
    "mdn": "https://developer.mozilla.org",
    "devdocs": "https://devdocs.io",
    "npm": "https://www.npmjs.com",
    "pypi": "https://pypi.org",
    "dockerhub": "https://hub.docker.com",

    # AI
    "chatgpt": "https://chat.openai.com",
    "openai": "https://chat.openai.com",
    "claude": "https://claude.ai",
    "gemini": "https://gemini.google.com",
    "bard": "https://gemini.google.com",
    "perplexity": "https://www.perplexity.ai",
    "copilot": "https://copilot.microsoft.com",
    "groq": "https://groq.com",
    "mistral": "https://chat.mistral.ai",
    "poe": "https://poe.com",

    # News / reading
    "hacker news": "https://news.ycombinator.com",
    "hackernews": "https://news.ycombinator.com",
    "hn": "https://news.ycombinator.com",
    "medium": "https://medium.com",
    "substack": "https://substack.com",
    "wikipedia": "https://en.wikipedia.org",
    "wiki": "https://en.wikipedia.org",
    "bbc": "https://www.bbc.com",
    "cnn": "https://www.cnn.com",
    "nytimes": "https://www.nytimes.com",
    "the verge": "https://www.theverge.com",
    "techcrunch": "https://techcrunch.com",
    "ars technica": "https://arstechnica.com",

    # Shopping / commerce
    "amazon": "https://www.amazon.com",
    "amazon india": "https://www.amazon.in",
    "flipkart": "https://www.flipkart.com",
    "ebay": "https://www.ebay.com",
    "ali express": "https://www.aliexpress.com",
    "aliexpress": "https://www.aliexpress.com",
    "myntra": "https://www.myntra.com",
    "swiggy": "https://www.swiggy.com",
    "zomato": "https://www.zomato.com",
    "uber": "https://www.uber.com",
    "ola": "https://www.olacabs.com",

    # Productivity
    "notion": "https://www.notion.so",
    "obsidian": "https://obsidian.md",
    "trello": "https://trello.com",
    "asana": "https://app.asana.com",
    "jira": "https://www.atlassian.com/software/jira",
    "linear": "https://linear.app",
    "figma": "https://www.figma.com",
    "canva": "https://www.canva.com",
    "miro": "https://miro.com",
    "loom": "https://www.loom.com",
    "calendly": "https://calendly.com",
    "zoom": "https://zoom.us",
    "google forms": "https://forms.google.com",

    # Finance / misc
    "paypal": "https://www.paypal.com",
    "stripe": "https://stripe.com",
    "coinbase": "https://www.coinbase.com",
    "binance": "https://www.binance.com",
    "yahoo": "https://www.yahoo.com",
    "yahoo finance": "https://finance.yahoo.com",
    "bing": "https://www.bing.com",
    "duckduckgo": "https://duckduckgo.com",
    "ddg": "https://duckduckgo.com",
}


def resolve_site(name: str) -> str | None:
    """Return URL for a known site name, else None."""
    key = name.strip().lower().rstrip(".!?,")
    if key in SITE_URLS:
        return SITE_URLS[key]
    if "." in key and " " not in key:
        return key if key.startswith(("http://", "https://")) else f"https://{key}"
    return None


def web_search(query: str) -> str:
    q = query.strip()
    if not q:
        return "Need something to search for."
    url = f"https://www.google.com/search?q={urllib.parse.quote(q)}"
    webbrowser.open(url)
    return f"__SEARCH__{q}"


# Per-site search URL templates. {q} is the URL-encoded query.
SEARCH_URLS: dict[str, str] = {
    "youtube": "https://www.youtube.com/results?search_query={q}",
    "yt": "https://www.youtube.com/results?search_query={q}",
    "google": "https://www.google.com/search?q={q}",
    "bing": "https://www.bing.com/search?q={q}",
    "duckduckgo": "https://duckduckgo.com/?q={q}",
    "ddg": "https://duckduckgo.com/?q={q}",
    "github": "https://github.com/search?q={q}",
    "stackoverflow": "https://stackoverflow.com/search?q={q}",
    "wikipedia": "https://en.wikipedia.org/wiki/Special:Search?search={q}",
    "wiki": "https://en.wikipedia.org/wiki/Special:Search?search={q}",
    "amazon": "https://www.amazon.com/s?k={q}",
    "amazon india": "https://www.amazon.in/s?k={q}",
    "flipkart": "https://www.flipkart.com/search?q={q}",
    "twitter": "https://x.com/search?q={q}",
    "x": "https://x.com/search?q={q}",
    "reddit": "https://www.reddit.com/search/?q={q}",
    "spotify": "https://open.spotify.com/search/{q}",
    "netflix": "https://www.netflix.com/search?q={q}",
    "imdb": "https://www.imdb.com/find?q={q}",
    "maps": "https://www.google.com/maps/search/{q}",
    "google maps": "https://www.google.com/maps/search/{q}",
    "ebay": "https://www.ebay.com/sch/i.html?_nkw={q}",
    "linkedin": "https://www.linkedin.com/search/results/all/?keywords={q}",
    "perplexity": "https://www.perplexity.ai/?q={q}",
    "chatgpt": "https://chat.openai.com/?q={q}",
    "leetcode": "https://leetcode.com/problemset/?search={q}",
    "pypi": "https://pypi.org/search/?q={q}",
    "npm": "https://www.npmjs.com/search?q={q}",
    "mdn": "https://developer.mozilla.org/en-US/search?q={q}",
}


def search_in(site: str, query: str) -> str:
    """Search a specific site (e.g. youtube, github, amazon)."""
    s = (site or "").strip().lower().rstrip(".!?,")
    q = (query or "").strip()
    if not q:
        return "Need something to search for."
    template = SEARCH_URLS.get(s)
    if not template:
        # Unknown site → google with a 'site:' filter
        url = f"https://www.google.com/search?q=site%3A{urllib.parse.quote(s)}+{urllib.parse.quote(q)}"
        webbrowser.open(url)
        return f"__SITE_SEARCH__{s}|{q}"
    url = template.format(q=urllib.parse.quote(q))
    webbrowser.open(url)
    return f"__SITE_SEARCH__{s}|{q}"


def youtube_search(query: str) -> str:
    return search_in("youtube", query)


def open_url(text: str) -> str:
    t = text.strip()
    if not t:
        return "No URL given."
    resolved = resolve_site(t)
    if resolved:
        webbrowser.open(resolved)
        return f"__OPEN_URL__{resolved}"
    if not t.startswith(("http://", "https://")):
        t = "https://" + t.replace(" ", "")
    webbrowser.open(t)
    return f"__OPEN_URL__{t}"


def playwright_fetch(url: str, selector: str | None = None) -> str:
    """Headless scrape a page. Lazy-imports Playwright."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return "Playwright isn't installed yet."
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=30000)
        out = page.inner_text(selector) if selector else page.title()
        browser.close()
        return out[:2000]
