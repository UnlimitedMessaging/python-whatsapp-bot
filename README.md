# Python WhatsApp bot on your own number

[![CI](https://github.com/UnlimitedMessaging/python-whatsapp-bot/actions/workflows/ci.yml/badge.svg)](https://github.com/UnlimitedMessaging/python-whatsapp-bot/actions/workflows/ci.yml)

A small WhatsApp auto-responder in Python: someone writes to your WhatsApp number, the bot answers with a menu, opening hours or prices, and leaves every real question for you to answer from your phone.

It runs on **your own WhatsApp number**, linked like WhatsApp Web with a QR code, through [Unlimited Messaging](https://unlimitedmessaging.app?utm_source=github&utm_medium=examples&utm_campaign=python_whatsapp_bot). No Meta Business verification, no template approval, no per-message fee.

```text
customer: hi
bot:      Hi Jane! I am an automated assistant. Reply with a number:
          1. Opening hours
          2. Prices
          3. Talk to a human
customer: 1
bot:      We are open Monday to Friday, 9:00 to 18:00.
customer: Can I book for Saturday?
          (no answer from the bot: you reply yourself from WhatsApp)
```

## What you need

- Python 3.10 or newer
- A free [Unlimited Messaging account](https://app.unlimitedmessaging.app?utm_source=github&utm_medium=examples&utm_campaign=python_whatsapp_bot) with your WhatsApp number linked (scan a QR code, about one minute)
- An API key from the [API page](https://app.unlimitedmessaging.app/api?utm_source=github&utm_medium=examples&utm_campaign=python_whatsapp_bot)

## Run it

```bash
git clone https://github.com/UnlimitedMessaging/python-whatsapp-bot.git
cd python-whatsapp-bot
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # then paste your API key into UM_API_KEY
python bot.py
```

Send "hi" to your number from another phone: the bot answers within a few seconds.

## Two ways to receive messages

| Mode | Plan | How it works | Start it |
| ---- | ---- | ------------ | -------- |
| Polling | every plan, free included | the bot asks the API for new incoming messages every 5 seconds | leave `UM_WEBHOOK_SECRET` empty |
| Webhook | Max | Unlimited Messaging POSTs each message to `/webhook` the moment it arrives, signed with HMAC-SHA256 | `python setup_webhook.py https://your-server/webhook`, then put the printed secret in `UM_WEBHOOK_SECRET` |

Polling is the quickest way to try it on your laptop. Webhooks are instant and need a public URL (a server, or a tunnel such as `cloudflared tunnel --url http://localhost:8000` while testing).

Webhook deliveries follow [Standard Webhooks](https://www.standardwebhooks.com): `webhook_signature.py` checks the signature and the timestamp, and the bot remembers the ids it handled so a retried delivery is answered once.

## Make it yours

Everything the bot says is in [`replies.py`](replies.py). `answer()` gets the text of the incoming message and returns the reply, or `None` to stay silent and leave the conversation to you.

Replies are sent with `replyToMessageId`: they leave from the number the message came in on and quote it, so the code never has to handle phone numbers. The same call works for an email or an SMS received on Unlimited Messaging.

Want answers written by ChatGPT or Claude instead of keywords? See [chatgpt-claude-whatsapp-bot](https://github.com/UnlimitedMessaging/chatgpt-claude-whatsapp-bot).

## Tests

```bash
pip install -r requirements-dev.txt
UM_API_KEY=test pytest
```

The tests sign fake deliveries and never call the real API.

CI runs these tests, the linter, and `scripts/check_api_contract.py`, which checks every week that each endpoint and field this code uses (listed in `api-contract.json`) is still in the [public OpenAPI spec](https://github.com/UnlimitedMessaging/unlimited-messaging-sdk/blob/main/openapi.yaml).

## Good to know

- The bot never answers groups or messages you sent yourself.
- WhatsApp does not like unsolicited bulk messages: an auto-responder that only answers people who wrote first is the safe use.
- One API call can also send email and SMS: see the [Python SDK](https://pypi.org/project/unlimited-messaging/) and the [API reference](https://docs.unlimitedmessaging.app).

## Links

- [Unlimited Messaging](https://unlimitedmessaging.app?utm_source=github&utm_medium=examples&utm_campaign=python_whatsapp_bot): website and pricing
- [Python SDK on PyPI](https://pypi.org/project/unlimited-messaging/) and [SDK repository](https://github.com/UnlimitedMessaging/unlimited-messaging-sdk)
- [Node.js version of this bot](https://github.com/UnlimitedMessaging/node-whatsapp-bot)

## License

MIT
