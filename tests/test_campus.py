"""Campus: map, opening hours, study rooms, appointments, lunch, events, library, checklist."""

from datetime import datetime, timedelta

from app.models import Appointment, ChecklistDone, RoomBooking
from app.services import campus
from app.services.accounts import ensure_demo_accounts
from tests.test_requests import login


def next_weekday(name, after=None):
    d = (after or campus.now().date()) + timedelta(days=1)
    while campus.WEEKDAYS[d.weekday()] != name:
        d += timedelta(days=1)
    return d


def test_pages_render_without_login(client):
    for path in ["/campus/", "/campus/map", "/campus/map?place=library", "/campus/hours", "/campus/lunch?day=Tue",
                 "/campus/events", "/campus/rooms", "/campus/appointments", "/campus/checklist"]:
        assert client.get(path).status_code == 200, path
    assert "Opening hours" in client.get("/campus/hours").get_data(as_text=True)
    assert client.get("/campus/lunch?day=Sun").status_code == 404


def test_open_now_badge():
    st = campus.opening_status("library", at=datetime(2026, 12, 7, 10, 0))  # a Monday morning
    assert st["open"] and st["closes"] == "20:00"
    st = campus.opening_status("library", at=datetime(2026, 12, 7, 21, 0))
    assert not st["open"] and st["next"] == {"day": "Tue", "time": "08:00", "today": False}
    st = campus.opening_status("info", at=datetime(2026, 12, 7, 7, 0))
    assert not st["open"] and st["next"]["today"] is True


def test_map_lists_tappable_places(client):
    html = client.get("/campus/map?place=it-help").get_data(as_text=True)
    assert html.count('class="map-place') == len(campus.places()) and "Passwords, laptops" in html


def test_library_shortcut_goes_to_finna(client):
    r = client.get("/campus/library?q=machine learning")
    assert r.status_code == 302 and r.headers["Location"].startswith("https://metropolia.finna.fi/Search/Results?lookfor=machine+learning")


def test_room_booking_rules(app, client):
    ensure_demo_accounts()
    login(client)
    day = next_weekday("Wed")
    ok = client.post("/campus/rooms/book", data={"room": "room-a", "day": day.isoformat(), "hour": "10"})
    assert ok.status_code == 303 and RoomBooking.query.count() == 1
    client.post("/campus/rooms/book", data={"room": "room-a", "day": day.isoformat(), "hour": "11"})
    client.post("/campus/rooms/book", data={"room": "room-b", "day": day.isoformat(), "hour": "12"})  # 3rd: no
    assert RoomBooking.query.count() == 2
    client.post("/logout")
    login(client, "student2@demo")
    client.post("/campus/rooms/book", data={"room": "room-a", "day": day.isoformat(), "hour": "10"})  # taken
    assert RoomBooking.query.count() == 2
    mine = RoomBooking.query.first()
    assert client.post(f"/campus/rooms/{mine.id}/cancel").status_code == 404  # not hers


def test_appointment_booking_and_my_bookings(app, client):
    ensure_demo_accounts()
    login(client)
    day = next_weekday("Mon")
    slots = campus.appointment_slots("counsellor")
    assert slots[day][0] == "10:00"
    r = client.post("/campus/appointments/book", data={"service": "counsellor", "slot": f"{day.isoformat()}|10:00",
                                                       "mode": "online", "topic": "Choosing electives"})
    assert r.status_code == 303 and Appointment.query.one().mode == "online"
    assert "10:00" not in campus.appointment_slots("counsellor")[day]
    page = client.get("/campus/bookings").get_data(as_text=True)
    assert "Study counsellor" in page and "Choosing electives" in page
    again = client.post("/campus/appointments/book", data={"service": "counsellor", "slot": f"{day.isoformat()}|10:00",
                                                           "topic": "Again"})
    assert again.status_code == 303 and Appointment.query.count() == 1


def test_checklist_is_saved_per_student(app, client):
    ensure_demo_accounts()
    login(client)
    r = client.post("/campus/checklist/kela", headers={"Accept": "application/json"})
    assert r.get_json()["done"] is True and ChecklistDone.query.count() == 1
    assert "1 of 9 done" in client.get("/campus/checklist").get_data(as_text=True)
    client.post("/logout")
    login(client, "student2@demo")
    assert "0 of 9 done" in client.get("/campus/checklist").get_data(as_text=True)
    assert client.post("/campus/checklist/nope").status_code == 404
