"""Tickets (requests to staff): timeline messages, status changes, attachments, notifications."""

import os
import uuid

from flask import current_app, url_for
from werkzeug.utils import secure_filename

from ..extensions import db
from ..models import Attachment, Notification, StaffRequest, TicketMessage, utcnow

STATUSES = ("open", "in_progress", "resolved")
MAX_FILE = 5 * 1024 * 1024
MAX_FILES = 3
# Accepted files, recognised by their first bytes (the browser's type and the name are not trusted).
SIGNATURES = (
    (b"\x89PNG\r\n\x1a\n", "image/png", ".png"),
    (b"\xff\xd8\xff", "image/jpeg", ".jpg"),
    (b"%PDF-", "application/pdf", ".pdf"),
)


class AttachmentError(ValueError):
    pass


def upload_dir():
    path = current_app.config.get("UPLOAD_DIR") or os.path.join(current_app.instance_path, "uploads")
    os.makedirs(path, exist_ok=True)
    return path


def _kind_of(head):
    for magic, mime, ext in SIGNATURES:
        if head.startswith(magic):
            return mime, ext
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp", ".webp"
    return None, None


def save_attachments(req, files, message=None):
    """Check and store uploaded files. Raises AttachmentError with a message key."""
    files = [f for f in files if f and f.filename]
    if len(files) > MAX_FILES:
        raise AttachmentError("err_files_count")
    saved = []
    for f in files:
        data = f.read(MAX_FILE + 1)
        if len(data) > MAX_FILE:
            raise AttachmentError("err_file_size")
        mime, ext = _kind_of(data[:16])
        if mime is None:
            raise AttachmentError("err_file_type")
        stored = uuid.uuid4().hex + ext
        with open(os.path.join(upload_dir(), stored), "wb") as out:
            out.write(data)
        name = secure_filename(f.filename)[:100] or f"file{ext}"
        if not name.lower().endswith(ext) and not (ext == ".jpg" and name.lower().endswith(".jpeg")):
            name = os.path.splitext(name)[0][:90] + ext
        att = Attachment(request=req, message=message, filename=name, stored_name=stored, mime=mime, size=len(data))
        db.session.add(att)
        saved.append(att)
    return saved


def attachment_path(att):
    return os.path.join(upload_dir(), att.stored_name)


def add_message(req, author_role, author_name, body, kind="message"):
    msg = TicketMessage(request=req, author_role=author_role, author_name=author_name[:100],
                        body=body.strip()[:5000], kind=kind)
    db.session.add(msg)
    req.updated_at = utcnow()
    if author_role == "staff" and kind == "message" and req.first_reply_at is None:
        req.first_reply_at = utcnow()
    return msg


def notify(user_id, text, url=""):
    """In-app notification (the bell), plus a push message where the student turned them on."""
    if user_id:
        db.session.add(Notification(user_id=user_id, text=text[:300], url=url[:300]))
        from . import push

        push.send_async(user_id, "Helpdesk AI", text, url)


def set_status(req, status, by_name, by_role="staff"):
    if status not in STATUSES or status == req.status:
        return False
    req.status = status
    req.resolved_at = utcnow() if status == "resolved" else None
    if by_role == "staff" and req.first_reply_at is None:
        req.first_reply_at = utcnow()
    add_message(req, by_role, by_name, status, kind="status")
    from ..i18n import tp

    notify(req.user_id, tp("notif_status", ref=req.ref, status=tp("status_" + status)),
           url_for("requests.detail", req_id=req.id))
    return True


def staff_reply(req, staff_name, body, status=None):
    """A staff message (and optional status change); the student gets a notification."""
    from ..i18n import tp

    msg = add_message(req, "staff", staff_name, body)
    if req.status == "open":
        req.status = "in_progress"
        add_message(req, "staff", staff_name, "in_progress", kind="status")
    notify(req.user_id, tp("notif_reply", ref=req.ref), url_for("requests.detail", req_id=req.id))
    if status:
        set_status(req, status, staff_name)
    return msg


def requests_for(user):
    return StaffRequest.query.filter_by(user_id=user.id).order_by(StaffRequest.created_at.desc()).all()


def can_see(user, req, staff=False):
    return staff or (user is not None and req.user_id == user.id)
