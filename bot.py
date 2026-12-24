"""A WhatsApp bot on your own number, with Unlimited Messaging.

Two ways to receive messages:

- polling (default, works on every plan, the free one included): the bot asks
  the API for new incoming messages every few seconds;
- webhook (Max plan): Unlimited Messaging POSTs each incoming message to
  /webhook as it arrives. Set UM_WEBHOOK_SECRET to switch to this mode.

Replies go out with replyToMessageId, so they leave from the number the
message came in on, quoting it, without having to pass the recipient.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from collections import OrderedDict
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv
from flask import Flask, Response, request
from unlimited_messaging import UnlimitedMessagingApi

import replies
from webhook_signature import InvalidSignature, verify

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("bot")

POLL_INTERVAL_SECONDS = float(os.environ.get("POLL_INTERVAL_SECONDS", "5"))


def make_client() -> UnlimitedMessagingApi:
    # UM_API_BASE_URL is only for local tests against a mock server.
    return UnlimitedMessagingApi(
        token=os.environ["UM_API_KEY"],
        base_url=os.environ.get("UM_API_BASE_URL") or None,
    )


class Seen:
    """Remembers the last ids handled, so a retried delivery is answered once."""

    def __init__(self, size: int = 1000) -> None:
        self._ids: "OrderedDict[str, None]" = OrderedDict()
        self._size = size
        self._lock = threading.Lock()

    def first_time(self, key: str) -> bool:
        with self._lock:
            if key in self._ids:
                return False
            self._ids[key] = None
            if len(self._ids) > self._size:
                self._ids.popitem(last=False)
            return True


seen = Seen()


def handle_message(
    client: UnlimitedMessagingApi, message_id: str, text, sender_name, is_group: bool, from_me: bool
) -> None:
    """Answer one incoming message, if replies.answer() has something to say."""
    if from_me or is_group:
        return  # never answer ourselves, and stay out of groups
    if not seen.first_time(message_id):
        return
    reply = replies.answer(text, sender_name)
    if reply is None:
        log.info("message %s left for a human", message_id)
        return
    sent = client.messages.send(reply_to_message_id=message_id, text=reply)
    log.info("replied to %s with %s", message_id, sent.id)


# --- Webhook mode (Max plan) -------------------------------------------------


def create_app(client: UnlimitedMessagingApi, secret: str) -> Flask:
    app = Flask(__name__)

    @app.post("/webhook")
    def webhook() -> Response:
        body = request.get_data()
        try:
            verify(secret, request.headers, body)
        except InvalidSignature as exc:
            log.warning("rejected a webhook: %s", exc)
            return Response("invalid signature", status=401)

        event = json.loads(body)
        if event.get("type") == "message.received" and event["data"]["channel"]["type"] == "WHATSAPP":
            data = event["data"]
            message = data["message"]
            # Answer within 10 seconds: do the work in the background.
            threading.Thread(
                target=handle_message,
                args=(
                    client,
                    message["id"],
                    message.get("content"),
                    message.get("senderName"),
                    data["channel"]["conversation"]["isGroup"],
                    message.get("fromMe", False),
                ),
                daemon=True,
            ).start()
        return Response(status=204)

    @app.get("/")
    def health() -> str:
        return "ok"

    return app


# --- Polling mode (every plan) -----------------------------------------------


def poll_forever(client: UnlimitedMessagingApi) -> None:
    since = datetime.now(timezone.utc) - timedelta(seconds=30)
    log.info("polling for new messages every %.0f s (Ctrl+C to stop)", POLL_INTERVAL_SECONDS)
    while True:
        try:
            page = client.messages.list(
                channel="WHATSAPP",
                direction="IN",
                is_group=False,
                after=since.isoformat().replace("+00:00", "Z"),
                sort="asc",
                limit=50,
            )
            for message in page.data:
                handle_message(client, message.id, message.content, message.sender_name, False, False)
                # Move the window forward; Seen absorbs the overlap on equal timestamps.
                if message.sent_at and message.sent_at > since:
                    since = message.sent_at
        except Exception:  # keep polling through a network hiccup
            log.exception("polling failed, retrying")
        time.sleep(POLL_INTERVAL_SECONDS)


def main() -> None:
    client = make_client()
    secret = os.environ.get("UM_WEBHOOK_SECRET")
    if secret:
        port = int(os.environ.get("PORT", "8000"))
        log.info("webhook mode: listening on http://0.0.0.0:%d/webhook", port)
        create_app(client, secret).run(host="0.0.0.0", port=port)
    else:
        poll_forever(client)


if __name__ == "__main__":
    main()
