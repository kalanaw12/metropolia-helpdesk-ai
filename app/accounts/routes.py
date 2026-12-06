from flask import flash, redirect, render_template, request, url_for

from ..extensions import limiter
from ..i18n import tp
from ..services.accounts import (
    authenticate,
    current_user,
    ensure_demo_accounts,
    log_in,
    log_out,
    login_required,
    safe_next,
)
from . import bp


@bp.route("/login", methods=["GET", "POST"])
@limiter.limit("10 per minute", methods=["POST"])
def login():
    ensure_demo_accounts()
    target = safe_next(request.values.get("next"), url_for("requests.my_requests"))
    error = None
    if request.method == "POST":
        user = authenticate(request.form.get("email"), request.form.get("password"))
        if user is None:
            error = tp("err_login")
        else:
            log_in(user)
            if user.is_staff and target == url_for("requests.my_requests"):
                target = url_for("admin.dashboard")
            return redirect(target, code=303)
    elif current_user() is not None:
        return redirect(target)
    return render_template("accounts/login.html", error=error, next=target,
                           email=request.form.get("email", "")), (401 if error else 200)


@bp.post("/logout")
def logout():
    log_out()
    flash(tp("logged_out"))
    return redirect(url_for("public.home"), code=303)


# --- profile and privacy controls -------------------------------------------------

@bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    """Name, programme, year and interests: recommendations and "Build my semester" use them."""
    from ..extensions import db
    from ..services import catalog

    user = current_user()
    programmes = catalog.filter_options()["programmes"]
    errors = {}
    if request.method == "POST":
        name = " ".join((request.form.get("name") or "").split())
        programme = request.form.get("programme") or ""
        year = request.form.get("year") or ""
        interests = " ".join((request.form.get("interests") or "").split())
        if not 2 <= len(name) <= 100:
            errors["name"] = tp("err_name")
        if programme and programme not in programmes:
            errors["programme"] = tp("err_programme")
        if year and (not year.isdigit() or not 1 <= int(year) <= 6):
            errors["year"] = tp("err_year")
        if len(interests) > 300:
            errors["interests"] = tp("err_long", n=300)
        if not errors:
            user.name, user.programme, user.interests = name, programme, interests
            user.year = int(year) if year else None
            db.session.commit()
            flash(tp("profile_saved"))
            return redirect(url_for("accounts.profile"), code=303)
    return render_template("accounts/profile.html", user=user, programmes=programmes, errors=errors,
                           form=request.form if errors else None), (400 if errors else 200)


@bp.get("/account/data.json")
@login_required
def download_data():
    import json

    from flask import Response

    from ..services.account_data import export

    body = json.dumps(export(current_user()), ensure_ascii=False, indent=2)
    return Response(body, mimetype="application/json",
                    headers={"Content-Disposition": "attachment; filename=my-helpdesk-data.json",
                             "Cache-Control": "no-store"})


@bp.post("/account/delete")
@login_required
@limiter.limit("5 per minute")
def delete_account():
    from ..services.account_data import delete_account as remove

    user = current_user()
    if authenticate(user.email, request.form.get("password")) is None:
        flash(tp("err_delete_password"))
        return redirect(url_for("accounts.profile") + "#delete", code=303)
    remove(user)
    log_out()
    flash(tp("account_deleted"))
    return redirect(url_for("public.home"), code=303)



@bp.post("/walkthrough/seen")
@login_required
def walkthrough_seen():
    """The first-login walkthrough was finished or skipped: do not show it again by itself."""
    from flask import jsonify

    from ..extensions import db
    from ..models import utcnow

    user = current_user()
    if user.walkthrough_seen_at is None:
        user.walkthrough_seen_at = utcnow()
        db.session.commit()
    return jsonify({"ok": True})
