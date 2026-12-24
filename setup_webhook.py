"""Register this bot's URL as a webhook on your Unlimited Messaging account.

    python setup_webhook.py https://your-server.example.com/webhook

Prints the signing secret once: put it in .env as UM_WEBHOOK_SECRET.
Webhooks are part of the Max plan; without it the bot still works in polling mode.
"""

import sys

from unlimited_messaging.core.api_error import ApiError

from bot import make_client

PRICING_URL = (
    "https://unlimitedmessaging.app/pricing?utm_source=github&utm_medium=examples&utm_campaign=python_whatsapp_bot"
)


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("usage: python setup_webhook.py https://your-server.example.com/webhook")
    try:
        endpoint = make_client().webhooks.create(
            url=sys.argv[1],
            event_types=["message.received"],
            channels=["WHATSAPP"],
            description="python-whatsapp-bot",
        )
    except ApiError as exc:
        if exc.status_code == 403:
            # A PLAN_REQUIRED error carries a ready-to-pay checkout link.
            body = exc.body if isinstance(exc.body, dict) else {}
            url = (body.get("context") or {}).get("upgradeUrl") or PRICING_URL
            sys.exit(f"Webhooks need the Max plan: {url}\nOr run the bot without UM_WEBHOOK_SECRET to use polling.")
        raise
    print(f"Webhook {endpoint.id} created.")
    print(f"Add this line to .env, it is shown only once:\nUM_WEBHOOK_SECRET={endpoint.secret}")


if __name__ == "__main__":
    main()
