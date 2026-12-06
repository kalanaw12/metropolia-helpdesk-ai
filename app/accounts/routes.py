from flask import flash, redirect, render_template, request, url_for

from ..extensions import limiter
from ..i18n import tp
from ..services.accounts import authenticate, current_user, ensure_demo_accounts, log_in, log_out, safe_next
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
