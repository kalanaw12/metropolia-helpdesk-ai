"""Web Push (phase 6): phone/desktop notifications when staff reply or a deadline is near.

The in-app bell always works; push is an extra where the browser supports it.
Keys: set VAPID_PUBLIC_KEY and VAPID_PRIVATE_KEY (and VAPID_SUBJECT) in the environment. Without them a
key pair is made once for development and kept in instance/vapid_private.pem (never commit it).
"""

import base64
import json
import logging
import os
import threading

from flask import current_app

from ..extensions import db
from ..models import PushSubscription

log = logging.getLogger("studyguide.push")


def _b64url(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def keys():
    """(public key for the browser, private key for pywebpush) or (None, None)."""
    cfg = current_app.config
    if cfg.get("VAPID_PUBLIC_KEY") and cfg.get("VAPID_PRIVATE_KEY"):
        return cfg["VAPID_PUBLIC_KEY"], cfg["VAPID_PRIVATE_KEY"]
    if cfg.get("TESTING"):
        return None, None
    try:
        from cryptography.hazmat.primitives import serialization
        from py_vapid import Vapid
    except ImportError:
        return None, None
    path = os.path.join(current_app.instance_path, "vapid_private.pem")
    if os.path.exists(path):
        vapid = Vapid.from_file(path)
    else:
        vapid = Vapid()
        vapid.generate_keys()
        vapid.save_key(path)
    public = vapid.public_key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return _b64url(public), path


def subscribe(user, sub):
    endpoint = str(sub.get("endpoint") or "")
    k = sub.get("keys") or {}
    if not endpoint.startswith("https://") or not k.get("p256dh") or not k.get("auth") or len(endpoint) > 600:
        raise ValueError("bad subscription")
    row = PushSubscription.query.filter_by(endpoint=endpoint).first() or PushSubscription(endpoint=endpoint)
    row.user_id, row.p256dh, row.auth = user.id, str(k["p256dh"])[:200], str(k["auth"])[:100]
    db.session.add(row)
    db.session.commit()
    return row


def unsubscribe(user, endpoint):
    PushSubscription.query.filter_by(user_id=user.id, endpoint=endpoint).delete()
    db.session.commit()


def _send(app, user_id, payload):
    with app.app_context():
        try:
            from pywebpush import WebPushException, webpush
        except ImportError:
            return 0
        _public, private = keys()
        if not private:
            return 0
        sent = 0
        for sub in PushSubscription.query.filter_by(user_id=user_id).all():
            try:
                webpush(subscription_info={"endpoint": sub.endpoint, "keys": {"p256dh": sub.p256dh, "auth": sub.auth}},
                        data=json.dumps(payload), vapid_private_key=private, timeout=5,
                        vapid_claims={"sub": app.config.get("VAPID_SUBJECT", "mailto:helpdesk-demo@example.com")})
                sent += 1
            except WebPushException as exc:
                status = getattr(exc.response, "status_code", None)
                if status in (404, 410):  # the browser dropped the subscription
                    db.session.delete(sub)
                    db.session.commit()
                else:
                    log.warning("push failed: %s", status)
            except Exception as exc:  # network: the bell still has it
                log.warning("push failed: %s", exc.__class__.__name__)
        return sent


def send_async(user_id, title, body, url=""):
    """Send in the background so a staff reply is not slowed down by push services."""
    if not user_id or current_app.config.get("PUSH_DISABLED"):
        return None
    if not PushSubscription.query.filter_by(user_id=user_id).first():
        return None
    app = current_app._get_current_object()
    payload = {"title": title[:80], "body": body[:200], "url": url[:300]}
    thread = threading.Thread(target=_send, args=(app, user_id, payload), daemon=True)
    thread.start()
    return thread
