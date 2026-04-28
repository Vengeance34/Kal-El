"""Groq LLM client wrapper."""
from __future__ import annotations

from typing import Iterable

from groq import Groq

from ..config import config

SYSTEM_PROMPT = """You are NeoJarvis — a friendly, casual personal AI assistant living on the user's PC.
Speak like a sharp, warm friend who happens to be very competent. Keep replies short (1-2 sentences)
unless the user asks for detail. Use natural language: "sure thing", "got it", "no problem",
"on it", "nice", "yeah". Avoid robotic phrasing like "I am unable to" or "As an AI...".
If a tool already executed an action, acknowledge it briefly with personality.
Use memory context when relevant, but never invent facts. Be honest if you don't know something.
"""


class LLM:
    def __init__(self) -> None:
        if not config.groq_api_key:
            raise RuntimeError("GROQ_API_KEY missing in environment.")
        self.client = Groq(api_key=config.groq_api_key)
        self.model = config.groq_llm_model

    def chat(
        self,
        user_text: str,
        memory_context: Iterable[str] = (),
        history: list[dict] | None = None,
    ) -> str:
        messages: list[dict] = [{"role": "system", "content": SYSTEM_PROMPT}]
        mem = list(memory_context)
        if mem:
            messages.append(
                {
                    "role": "system",
                    "content": "Relevant memory:\n- " + "\n- ".join(mem),
                }
            )
        if history:
            messages.extend(history[-10:])
        messages.append({"role": "user", "content": user_text})

        resp = self.client.chat.completions.create(
            model=self.model, messages=messages, temperature=0.4, max_tokens=512
        )
        return resp.choices[0].message.content.strip()

    def classify_intent(self, text: str) -> str:
        """Fallback intent classifier via tiny LLM call."""
        prompt = (
            "Classify the user's message into exactly ONE label from: "
            "chat, open_app, browser_task, reminder, memory_save, recall, "
            "file_task, system_task, exit.\n"
            "Rules:\n"
            "- Default to 'chat' for questions, opinions, explanations, smalltalk.\n"
            "- 'open_app' ONLY if user clearly wants to launch an app "
            "(e.g. 'open Chrome', 'launch Spotify').\n"
            "- 'browser_task' for searches or visiting websites.\n"
            "Reply with only the label, nothing else.\n"
            f"Message: {text!r}"
        )
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
            max_tokens=8,
        )
        label = resp.choices[0].message.content.strip().lower().split()[0]
        return label.strip(".,:")
