from datetime import date
from urllib.parse import quote_plus

from flask import abort, flash, jsonify, redirect, render_template, request, url_for

from ..extensions import db, limiter
from ..i18n import get_lang, tp
from ..models import Appointment, RoomBooking
from ..services import campus
from ..services.accounts import current_user, login_required
from . import bp


def _day(value, default=None):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return default


@bp.get("/")
def hub():
    now = campus.now()
    day = campus.WEEKDAYS[now.weekday()]
    return render_template("campus/hub.html", hours=campus.all_hours(), lunch=campus.menu(day), day=day,
                           events=campus.events(limit=3), menus=campus.data()["menus"])


@bp.get("/map")
def campus_map():
    selected = campus.place(request.args.get("place", "")) if request.args.get("place") else None
    statuses = {p["id"]: campus.opening_status(p["hours"]) for p in campus.places() if p.get("hours")}
    return render_template("campus/map.html", data=campus.data(), places=campus.places(), selected=selected,
                           statuses=statuses)


@bp.get("/hours")
def hours():
    return render_template("campus/hours.html", hours=campus.all_hours(), weekdays=campus.WEEKDAYS,
                           today=campus.WEEKDAYS[campus.now().weekday()])


@bp.get("/lunch")
def lunch():
    today = campus.WEEKDAYS[campus.now().weekday()]
    day = request.args.get("day") or (today if today in campus.data()["menus"]["week"] else "Mon")
    if day not in campus.data()["menus"]["week"]:
        abort(404)
    return render_template("campus/lunch.html", day=day, today=today, items=campus.menu(day),
                           menus=campus.data()["menus"], status=campus.opening_status("restaurant"))


@bp.get("/events")
def events():
    return render_template("campus/events.html", events=campus.events())


@bp.get("/library")
def library():
    q = (request.args.get("q") or "").strip()[:200]
    if not q:
        return redirect(url_for("campus.hub") + "#library")
    return redirect(campus.LIBRARY_SEARCH.format(q=quote_plus(q)))


# --- study rooms ----------------------------------------------------------------

@bp.get("/rooms")
def rooms():
    days = campus.booking_days()
    day = _day(request.args.get("day"), days[0])
    if day not in days:
        day = days[0]
    user = current_user()
    return render_template("campus/rooms.html", rooms=campus.study_rooms(), days=days, day=day,
                           grid=campus.room_grid(day), hours=list(campus.ROOM_HOURS), user=user,
                           now=campus.now())


@bp.post("/rooms/book")
@login_required
@limiter.limit("20 per minute")
def book_room():
    day = _day(request.form.get("day"))
    try:
        hour = int(request.form.get("hour", -1))
    except ValueError:
        hour = -1
    try:
        b = campus.book_room(current_user(), request.form.get("room", ""), day, hour)
    except campus.BookingError as exc:
        flash(tp(str(exc)))
    else:
        name = campus.place(b.room_id)["name"]
        flash(tp("room_booked", room=name[get_lang()],
                 when=f"{b.day.strftime('%d.%m.')} {b.hour:02d}:00"))
    return redirect(url_for("campus.rooms", day=day.isoformat() if day else None), code=303)


@bp.post("/rooms/<int:booking_id>/cancel")
@login_required
def cancel_room(booking_id):
    b = db.get_or_404(RoomBooking, booking_id)
    if b.user_id != current_user().id:
        abort(404)
    db.session.delete(b)
    db.session.commit()
    flash(tp("booking_cancelled"))
    return redirect(request.form.get("next") or url_for("campus.bookings"), code=303)


# --- appointments ---------------------------------------------------------------

@bp.get("/appointments")
def appointments():
    services = campus.services()
    service = request.args.get("service") or next(iter(services))
    if service not in services:
        abort(404)
    return render_template("campus/appointments.html", services=services, service=service,
                           slots=campus.appointment_slots(service), user=current_user())


@bp.post("/appointments/book")
@login_required
@limiter.limit("10 per minute")
def book_appointment():
    service = request.form.get("service", "")
    topic = (request.form.get("topic") or "").strip()
    if len(topic) < 3:
        flash(tp("err_topic"))
        return redirect(url_for("campus.appointments", service=service), code=303)
    day_text, _, time = (request.form.get("slot") or "").partition("|")
    day_text, time = day_text or request.form.get("day"), time or request.form.get("time", "")
    try:
        a = campus.book_appointment(current_user(), service, _day(day_text), time,
                                    request.form.get("mode", "campus"), topic)
    except campus.BookingError as exc:
        flash(tp(str(exc)))
        return redirect(url_for("campus.appointments", service=service), code=303)
    flash(tp("appt_booked", when=f"{a.day.strftime('%d.%m.')} {a.time}"))
    return redirect(url_for("campus.bookings"), code=303)


@bp.post("/appointments/<int:appt_id>/cancel")
@login_required
def cancel_appointment(appt_id):
    a = db.get_or_404(Appointment, appt_id)
    if a.user_id != current_user().id:
        abort(404)
    db.session.delete(a)
    db.session.commit()
    flash(tp("booking_cancelled"))
    return redirect(url_for("campus.bookings"), code=303)


@bp.get("/bookings")
@login_required
def bookings():
    rooms, appts = campus.my_bookings(current_user())
    return render_template("campus/bookings.html", rooms=rooms, appts=appts, place=campus.place,
                           services=campus.services())


# --- new student checklist --------------------------------------------------------

@bp.get("/checklist")
def checklist():
    user = current_user()
    return render_template("campus/checklist.html", items=campus.checklist(), done=campus.checklist_done(user),
                           user=user)


@bp.post("/checklist/<item_id>")
@login_required
def tick(item_id):
    try:
        done = campus.toggle_checklist(current_user(), item_id)
    except campus.BookingError:
        abort(404)
    if request.is_json or request.accept_mimetypes.best == "application/json":
        return jsonify({"ok": True, "done": done})
    return redirect(url_for("campus.checklist") + f"#item-{item_id}", code=303)
