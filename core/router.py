"""Intent router. Regex-first, LLM fallback. Conservative — defaults to chat."""
from __future__ import annotations

import re
from dataclasses import dataclass

INTENTS = {
    "exit": [r"^\s*(exit|quit|bye|goodbye)\s*!?\s*$"],
    "open_app": [
        r"^\s*(?:please\s+|hey\s+\w+[, ]+)?(?:can you\s+|could you\s+|i want you to\s+|i want to\s+)?"
        r"(?:open|launch|start|run)\s+(?P<arg>[\w\s\-\.\:]{1,60}?)\s*[.!?]?$"
    ],
    "browser_task": [
        r"\b(?:search|google|look up|browse)\s+(?:for\s+)?(?P<arg>.+)",
        r"\b(?:open url|go to)\s+(?P<arg>.+)",
    ],
    "reminder": [
        r"\bremind me\b(?P<arg>.*)",
        r"\bset (?:a )?reminder\b(?P<arg>.*)",
    ],
    "memory_save": [
        r"\bremember (?:that\s+)?(?P<arg>.+)",
        r"\bnote that\s+(?P<arg>.+)",
        r"\bsave this[:\- ]\s*(?P<arg>.+)",
    ],
    "recall": [
        r"\bwhat do you (?:know|remember) about\s+(?P<arg>.+)",
        r"\brecall\s+(?P<arg>.+)",
        r"\bwhat did i (?:say|tell you) about\s+(?P<arg>.+)",
    ],
    "file_task": [
        r"\b(?:open|find|search)\s+(?:folder|file|directory|docs?)\b(?P<arg>.*)",
    ],
    "system_task": [
        r"\b(shutdown|restart|lock|battery|cpu|memory usage|system status)\b(?P<arg>.*)",
    ],
}

# Phrases that strongly suggest a question/conversation, not a command.
QUESTION_MARKERS = (
    "what are", "what is", "what's", "what can", "what do",
    "why", "how do", "how does", "how can", "tell me", "explain",
    "are you capable", "do you know", "who are you", "your name",
)


@dataclass
class Intent:
    name: str
    arg: str
    raw: str


class Router:
    def __init__(self, llm=None) -> None:
        self.llm = llm
        self._compiled = {
            name: [re.compile(p, re.IGNORECASE) for p in pats]
            for name, pats in INTENTS.items()
        }

    def route(self, text: str) -> Intent:
        text = text.strip()
        text_l = text.lower()

        # Strong question markers always go to chat (overrides regex)
        if any(m in text_l for m in QUESTION_MARKERS):
            return Intent(name="chat", arg=text, raw=text)

        for name, patterns in self._compiled.items():
            for pat in patterns:
                m = pat.search(text)
                if not m:
                    continue
                arg = ""
                try:
                    arg = (m.groupdict().get("arg") or "").strip(" ,.:-!?")
                except IndexError:
                    pass
                # Reject open_app args that are too long / questiony
                if name == "open_app" and self._looks_like_question(arg):
                    continue
                return Intent(name=name, arg=arg, raw=text)

        # LLM fallback (conservative)
        if self.llm is not None:
            try:
                label = self.llm.classify_intent(text)
                if label in INTENTS:
                    return Intent(name=label, arg=text, raw=text)
            except Exception:
                pass
        return Intent(name="chat", arg=text, raw=text)

    @staticmethod
    def _looks_like_question(arg: str) -> bool:
        if not arg:
            return False
        if len(arg.split()) > 6:
            return True
        bad = {"what", "why", "how", "who", "capable", "things", "anything", "everything"}
        return any(w in arg.lower().split() for w in bad)
