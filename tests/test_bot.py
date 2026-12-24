import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import bot  # noqa: E402
import replies  # noqa: E402
from webhook_signature import InvalidSignature, sign, verify  # noqa: E402

SECRET = "whsec_" + "MfKQ9r8GKYqrTwjUPD8ILPZIo2LaLaSw"  # test value, not a real secret


class FakeMessages:
    def __init__(self):
        self.sent = []

    def send(self, **kwargs):
        self.sent.append(kwargs)
        return type("Sent", (), {"id": "msg_out_1"})()


class FakeClient:
    def __init__(self):
        self.messages = FakeMessages()


def event(content="hi", from_me=False, is_group=False, channel="WHATSAPP", message_id="msg_in_1"):
    return {
        "type": "message.received",
        "eventId": "whd_1",
        "occurredAt": "2026-12-21T10:00:00.000Z",
        "data": {
            "message": {
                "id": message_id,
                "externalId": "3EB0ABC",
                "direction": "IN",
                "fromMe": from_me,
                "content": content,
                "sender": "+33639980001",
                "senderId": "33639980001@s.whatsapp.net",
                "senderName": "Jane",
                "participant": None,
                "replyTo": None,
                "transcript": None,
                "sentAt": "2026-12-21T10:00:00.000Z",
                "receivedAt": "2026-12-21T10:00:01.000Z",
            },
            "channel": {
                "type": channel,
                "account": {"id": "acc_1", "name": "Shop"},
                "conversation": {"id": "33639980001@s.whatsapp.net", "isGroup": is_group, "address": "+33639980001"},
            },
        },
    }


def post(app, payload, secret=SECRET):
    body = json.dumps(payload).encode()
    ts = str(int(time.time()))
    headers = {
        "webhook-id": payload["eventId"],
        "webhook-timestamp": ts,
        "webhook-signature": sign(secret, payload["eventId"], ts, body),
        "content-type": "application/json",
    }
    return app.test_client().post("/webhook", data=body, headers=headers)


def wait_for(predicate, timeout=2.0):
    end = time.time() + timeout
    while time.time() < end:
        if predicate():
            return True
        time.sleep(0.01)
    return False


def setup_function():
    bot.seen = bot.Seen()


def test_signature_roundtrip_and_rotation():
    body = b'{"a":1}'
    ts = str(int(time.time()))
    good = sign(SECRET, "whd_1", ts, body)
    verify(SECRET, {"webhook-id": "whd_1", "webhook-timestamp": ts, "webhook-signature": f"v1,AAAA {good}"}, body)


def test_signature_rejects_tampered_body_and_old_timestamp():
    ts = str(int(time.time()))
    sig = sign(SECRET, "whd_1", ts, b"{}")
    headers = {"webhook-id": "whd_1", "webhook-timestamp": ts, "webhook-signature": sig}
    try:
        verify(SECRET, headers, b'{"x":1}')
        raise AssertionError("tampered body accepted")
    except InvalidSignature:
        pass
    old = str(int(time.time()) - 3600)
    headers = {"webhook-id": "whd_1", "webhook-timestamp": old, "webhook-signature": sign(SECRET, "whd_1", old, b"{}")}
    try:
        verify(SECRET, headers, b"{}")
        raise AssertionError("old timestamp accepted")
    except InvalidSignature:
        pass


def test_webhook_replies_once_to_a_greeting():
    client = FakeClient()
    app = bot.create_app(client, SECRET)
    assert post(app, event("Hi!")).status_code == 204
    assert post(app, event("Hi!")).status_code == 204  # retried delivery
    assert wait_for(lambda: len(client.messages.sent) == 1)
    time.sleep(0.05)
    assert len(client.messages.sent) == 1
    sent = client.messages.sent[0]
    assert sent["reply_to_message_id"] == "msg_in_1"
    assert "Jane" in sent["text"]


def test_webhook_ignores_groups_own_messages_email_and_bad_signatures():
    client = FakeClient()
    app = bot.create_app(client, SECRET)
    post(app, event("hi", is_group=True, message_id="g"))
    post(app, event("hi", from_me=True, message_id="me"))
    post(app, event("hi", channel="EMAIL", message_id="mail"))
    assert post(app, event("hi", message_id="forged"), secret="whsec_" + "AAAAAAAAAAAAAAAAAAAAAAAA").status_code == 401
    time.sleep(0.1)
    assert client.messages.sent == []


def test_unknown_question_is_left_for_a_human():
    assert replies.answer("Can I book for Saturday?") is None
    assert replies.answer("2").startswith("Our prices")
    assert replies.answer(None, "Jane").startswith("Hi Jane")
