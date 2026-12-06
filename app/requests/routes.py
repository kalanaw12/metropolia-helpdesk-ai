from flask import abort, flash, jsonify, redirect, render_template, request, send_file, url_for

from ..admin.auth import is_admin
from ..extensions import db, limiter
from ..i18n import tp
from ..models import Attachment, Notification, StaffRequest
from ..services import tickets
from ..services.accounts import current_user, login_required
from . import bp


def _own_request(req_id):
    req = db.get_or_404(StaffRequest, req_id)
    if not tickets.can_see(current_user(), req):
        abort(404)  # not 403: do not reveal that the ticket exists
    return req


@bp.get("/requests")
@login_required
def my_requests():
    return render_template("requests/list.html", items=tickets.requests_for(current_user()))


@bp.get("/requests/<int:req_id>")
@login_required
def detail(req_id):
    req = _own_request(req_id)
    # Opening the ticket reads its notifications.
    Notification.query.filter_by(user_id=current_user().id, read=False).filter(
        Notification.url == url_for("requests.detail", req_id=req.id)).update({"read": True})
    db.session.commit()
    return render_template("requests/detail.html", req=req, errors={})


@bp.post("/requests/<int:req_id>/reply")
@login_required
@limiter.limit("20 per minute")
def reply(req_id):
    req = _own_request(req_id)
    body = (request.form.get("message") or "").strip()
    files = request.files.getlist("files")
    if len(body) < 2 and not any(f.filename for f in files):
        return render_template("requests/detail.html", req=req, errors={"message": tp("err_message")}), 400
    user = current_user()
    msg = tickets.add_message(req, "student", user.name, body or "")
    try:
        tickets.save_attachments(req, files, msg)
    except tickets.AttachmentError as exc:
        db.session.rollback()
        return render_template("requests/detail.html", req=req, errors={"files": tp(str(exc))}), 400
    if req.status == "resolved":  # a reply reopens a solved ticket
        tickets.set_status(req, "open", user.name, by_role="student")
    db.session.commit()
    flash(tp("reply_sent"))
    return redirect(url_for("requests.detail", req_id=req.id) + "#latest", code=303)


@bp.post("/requests/<int:req_id>/rate")
@login_required
def rate(req_id):
    req = _own_request(req_id)
    try:
        stars = int(request.form.get("rating", 0))
    except ValueError:
        stars = 0
    if req.status != "resolved" or not 1 <= stars <= 5:
        abort(400)
    req.staff_rating = stars
    req.staff_rating_comment = (request.form.get("comment") or "").strip()[:500]
    db.session.commit()
    flash(tp("rating_thanks"))
    return redirect(url_for("requests.detail", req_id=req.id), code=303)


@bp.get("/attachments/<int:att_id>")
def attachment(att_id):
    att = db.get_or_404(Attachment, att_id)
    if not tickets.can_see(current_user(), att.request, staff=is_admin()):
        abort(404)
    inline = att.mime.startswith("image/") or att.mime == "application/pdf"
    resp = send_file(tickets.attachment_path(att), mimetype=att.mime, as_attachment=not inline,
                     download_name=att.filename, max_age=0)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Content-Security-Policy"] = "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'"
    resp.headers["Cache-Control"] = "private, no-store"
    return resp


@bp.get("/notifications")
@login_required
def notifications():
    items = Notification.query.filter_by(user_id=current_user().id).order_by(
        Notification.created_at.desc()).limit(50).all()
    return render_template("requests/notifications.html", items=items)


@bp.get("/notifications/count")
def notification_count():
    user = current_user()
    if user is None:
        return jsonify({"unread": 0})
    unread = Notification.query.filter_by(user_id=user.id, read=False).count()
    latest = Notification.query.filter_by(user_id=user.id, read=False).order_by(
        Notification.created_at.desc()).first()
    return jsonify({"unread": unread, "latest": {"id": latest.id, "text": latest.text, "url": latest.url}
                    if latest else None})


@bp.post("/notifications/read")
@login_required
def notifications_read():
    Notification.query.filter_by(user_id=current_user().id, read=False).update({"read": True})
    db.session.commit()
    if request.is_json:
        return jsonify({"ok": True})
    return redirect(url_for("requests.notifications"), code=303)


@bp.get("/notifications/<int:note_id>")
@login_required
def open_notification(note_id):
    note = db.get_or_404(Notification, note_id)
    if note.user_id != current_user().id:
        abort(404)
    note.read = True
    db.session.commit()
    return redirect(note.url or url_for("requests.notifications"))


@bp.get("/requests/similar")
@limiter.limit("60 per minute")
def similar():
    """Solved questions like the one being typed ("Did one of these help?")."""
    from ..services.engine import get_embedder
    from ..services.helpdesk import similar_faq

    q = (request.args.get("q") or "").strip()[:500]
    items = similar_faq(q, get_embedder())
    return jsonify({"items": [{"q": i["q"], "a": i["a"], "category": i["category"]} for i in items]})



@bp.get("/push/key")
def push_key():
    from ..services import push

    public, _private = push.keys()
    return jsonify({"key": public})


@bp.post("/push/subscribe")
@login_required
@limiter.limit("10 per minute")
def push_subscribe():
    from ..services import push

    try:
        push.subscribe(current_user(), request.get_json(silent=True) or {})
    except ValueError:
        return jsonify({"ok": False}), 400
    return jsonify({"ok": True})


@bp.post("/push/unsubscribe")
@login_required
def push_unsubscribe():
    from ..services import push

    push.unsubscribe(current_user(), str((request.get_json(silent=True) or {}).get("endpoint") or ""))
    return jsonify({"ok": True})
