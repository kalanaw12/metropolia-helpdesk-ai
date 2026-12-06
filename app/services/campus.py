"""Campus services from SAMPLE data (data/campus.json, data/checklist.json): the map, opening hours,
study room booking, appointments, lunch menus, events and the new student checklist."""

import json
from datetime import date, datetime, timedelta
from functools import lru_cache
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError

from ..config import BASE_DIR
from ..extensions import db
from ..models import Appointment, ChecklistDone, RoomBooking

HELSINKI = ZoneInfo("Europe/Helsinki")
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
ROOM_HOURS = range(8, 20)  # bookable start hours
BOOK_DAYS = 14
MAX_ROOM_HOURS_A_DAY = 2
LIBRARY_SEARCH = "https://metropolia.finna.fi/Search/Results?lookfor={q}&type=AllFields"


@lru_cache(maxsize=2)
def _json(name):
    return json.loads((BASE_DIR / "data" / name).read_text(encoding="utf-8"))


def data():
    return _json("campus.json")


def now():
    return datetime.now(HELSINKI).replace(tzinfo=None)


def places(kind=None):
    return [p for p in data()["places"] if kind is None or p["type"] == kind]


def place(place_id):
    return next((p for p in data()["places"] if p["id"] == place_id), None)


def study_rooms():
    return places("study_room")


# --- opening hours ---------------------------------------------------------------

def opening_status(hours_id, at=None):
    """{"open": bool, "today": (start, end) or None, "next": text} in Helsinki time."""
    at = at or now()
    week = data()["hours"][hours_id]["week"]
    day = WEEKDAYS[at.weekday()]
    today = week.get(day)
    hhmm = at.strftime("%H:%M")
    is_open = bool(today) and today[0] <= hhmm < today[1]
    nxt = None
    if not is_open:
        for i in range(0, 8):
            d = at + timedelta(days=i)
            span = week.get(WEEKDAYS[d.weekday()])
            if span and (i > 0 or hhmm < span[0]):
                nxt = {"day": WEEKDAYS[d.weekday()], "time": span[0], "today": i == 0}
                break
    return {"open": is_open, "today": today, "next": nxt, "closes": today[1] if is_open else None}


def all_hours(at=None):
    return [dict(id=k, name=v, status=opening_status(k, at), week=v["week"]) for k, v in data()["hours"].items()]


# --- study rooms -----------------------------------------------------------------

def booking_days(start=None):
    start = start or now().date()
    return [start + timedelta(days=i) for i in range(BOOK_DAYS) if (start + timedelta(days=i)).weekday() < 6]


def room_grid(day):
    """{room_id: {hour: booking or None}} for one day."""
    taken = {(b.room_id, b.hour): b for b in RoomBooking.query.filter_by(day=day)}
    return {r["id"]: {h: taken.get((r["id"], h)) for h in ROOM_HOURS} for r in study_rooms()}


class BookingError(ValueError):
    pass


def book_room(user, room_id, day, hour):
    if room_id not in {r["id"] for r in study_rooms()}:
        raise BookingError("err_room")
    if hour not in ROOM_HOURS or day not in booking_days():
        raise BookingError("err_slot")
    if day == now().date() and hour <= now().hour:
        raise BookingError("err_slot_past")
    if RoomBooking.query.filter_by(user_id=user.id, day=day).count() >= MAX_ROOM_HOURS_A_DAY:
        raise BookingError("err_room_limit")
    booking = RoomBooking(user_id=user.id, room_id=room_id, day=day, hour=hour)
    db.session.add(booking)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise BookingError("err_slot_taken") from None
    return booking


# --- appointments ---------------------------------------------------------------

def services():
    return data()["services"]


def appointment_slots(service_id, days=14, start=None):
    """{date: [time, ...]} free slots for a service, from tomorrow on."""
    svc = services()[service_id]
    start = start or now().date()
    taken = {(a.day, a.time) for a in Appointment.query.filter(Appointment.service == service_id,
                                                               Appointment.day >= start)}
    out = {}
    for i in range(1, days + 1):
        d = start + timedelta(days=i)
        if WEEKDAYS[d.weekday()] not in svc["days"]:
            continue
        t = datetime.combine(d, datetime.strptime(svc["start"], "%H:%M").time())
        end = datetime.combine(d, datetime.strptime(svc["end"], "%H:%M").time())
        free = []
        while t < end:
            if (d, t.strftime("%H:%M")) not in taken:
                free.append(t.strftime("%H:%M"))
            t += timedelta(minutes=svc["minutes"])
        if free:
            out[d] = free
    return out


def book_appointment(user, service_id, day, time, mode, topic):
    if service_id not in services():
        raise BookingError("err_service")
    if time not in appointment_slots(service_id).get(day, []):
        raise BookingError("err_slot_taken")
    appt = Appointment(user_id=user.id, service=service_id, day=day, time=time,
                       mode="online" if mode == "online" else "campus", topic=topic.strip()[:300])
    db.session.add(appt)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise BookingError("err_slot_taken") from None
    return appt


def my_bookings(user):
    today = now().date()
    rooms = RoomBooking.query.filter(RoomBooking.user_id == user.id, RoomBooking.day >= today).order_by(
        RoomBooking.day, RoomBooking.hour).all()
    appts = Appointment.query.filter(Appointment.user_id == user.id, Appointment.day >= today).order_by(
        Appointment.day, Appointment.time).all()
    return rooms, appts


# --- menus, events, checklist ------------------------------------------------------

def menu(day_name):
    return data()["menus"]["week"].get(day_name, [])


def events(start=None, limit=20):
    start = start or now().date()
    items = [dict(e, when=date.fromisoformat(e["date"])) for e in data()["events"]]
    return sorted([e for e in items if e["when"] >= start], key=lambda e: e["when"])[:limit]


def checklist():
    return _json("checklist.json")["items"]


def checklist_done(user):
    return {c.item_id for c in ChecklistDone.query.filter_by(user_id=user.id)} if user else set()


def toggle_checklist(user, item_id):
    if item_id not in {i["id"] for i in checklist()}:
        raise BookingError("err_item")
    row = ChecklistDone.query.filter_by(user_id=user.id, item_id=item_id).first()
    if row:
        db.session.delete(row)
        done = False
    else:
        db.session.add(ChecklistDone(user_id=user.id, item_id=item_id))
        done = True
    db.session.commit()
    return done
