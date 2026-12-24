"""What the bot answers. Edit this file to make the bot yours.

answer() gets the text of an incoming message and returns the reply, or None
to stay silent (the message is left for a human to answer from the phone).
"""

from __future__ import annotations

from typing import Optional

MENU = "Hi{name}! I am an automated assistant. Reply with a number:\n1. Opening hours\n2. Prices\n3. Talk to a human"

KEYWORDS = {
    "1": "We are open Monday to Friday, 9:00 to 18:00.",
    "hours": "We are open Monday to Friday, 9:00 to 18:00.",
    "2": "Our prices are on https://example.com/pricing",
    "price": "Our prices are on https://example.com/pricing",
    "prices": "Our prices are on https://example.com/pricing",
    "3": "Got it, someone from the team will answer you here shortly.",
    "human": "Got it, someone from the team will answer you here shortly.",
}

GREETINGS = {"hi", "hello", "hey", "menu", "start", "help"}


def answer(text: Optional[str], sender_name: Optional[str] = None) -> Optional[str]:
    if not text:
        # A photo, a voice note or a sticker without caption: show the menu.
        return MENU.format(name=f" {sender_name}" if sender_name else "")

    word = text.strip().lower().rstrip("!.?")
    if word in KEYWORDS:
        return KEYWORDS[word]
    if word in GREETINGS:
        return MENU.format(name=f" {sender_name}" if sender_name else "")
    # Anything else is probably a real question: let a human take it.
    return None
