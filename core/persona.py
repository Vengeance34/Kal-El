"""Human-sounding response templates."""
from __future__ import annotations

import random

OPEN_APP = [
    "Done — {x} is up.",
    "There you go, {x} is open.",
    "{x} coming right up.",
    "On it. Opened {x}.",
    "Sure thing — {x} is ready.",
    "{x} is open for you.",
    "Got it, launching {x}.",
]

OPEN_URL = [
    "Pulling up {x} now.",
    "There you go — {x} is loading.",
    "Heading over to {x}.",
    "On it, opening {x}.",
    "{x} coming up in your browser.",
]

SEARCH = [
    "Searching for '{x}' now.",
    "Looking up '{x}' for you.",
    "On it — googling '{x}'.",
    "Pulling up results for '{x}'.",
]

SITE_SEARCH = [
    "Searching {site} for '{q}'.",
    "On it — looking up '{q}' on {site}.",
    "Pulling '{q}' from {site}.",
    "{site} results for '{q}' coming up.",
]

REMINDER_OK = [
    "Got it, I'll remind you.",
    "Sure — reminder set.",
    "Noted, I'll ping you.",
    "On it. I won't let you forget.",
]

NOTED = [
    "Got it.",
    "Noted.",
    "Filed away.",
    "Locked in. I'll remember that.",
    "Done — I've saved it.",
]

NOTHING_FOUND = [
    "Nothing on that yet.",
    "I don't have anything saved about that.",
    "Drawing a blank — nothing in memory.",
]

GOODBYE = [
    "See you later.",
    "Take care.",
    "Catch you next time.",
    "Bye for now.",
]


def pick(bucket: list[str], **kw) -> str:
    return random.choice(bucket).format(**kw)


def humanize_action(raw: str) -> str:
    """Translate __TAG__payload sentinels from automation modules into warm prose."""
    if not raw:
        return raw
    if raw.startswith("__OK__"):
        return pick(OPEN_APP, x=raw[len("__OK__"):])
    if raw.startswith("__OPEN_URL__"):
        return pick(OPEN_URL, x=raw[len("__OPEN_URL__"):])
    if raw.startswith("__SEARCH__"):
        return pick(SEARCH, x=raw[len("__SEARCH__"):])
    if raw.startswith("__SITE_SEARCH__"):
        body = raw[len("__SITE_SEARCH__"):]
        site, _, q = body.partition("|")
        return pick(SITE_SEARCH, site=site or "the site", q=q)
    return raw
