"""My plan: recommendations, prerequisites, credits, timetable, clashes, deadlines, .ics, reviews, favourites."""

import json
from datetime import date

from app.models import CourseReview, Favourite, Notification, PlannedCourse, User
from app.services import my_plan
from app.services.accounts import ensure_demo_accounts
from app.services.engine import get_engine
from tests.test_helpdesk import FakeGemini, use
from tests.test_requests import login


def student():
    ensure_demo_accounts()
    return User.query.filter_by(email="student@demo").one()


def test_my_plan_needs_login_and_planner_redirects(app, client):
    assert "/login" in client.get("/my-plan").headers["Location"]
    student()
    login(client)
    assert client.get("/planner").headers["Location"].endswith("/my-plan")
    assert client.get("/planner?form=1").status_code == 200  # the interest form is still there


def test_add_complete_and_credit_tracker(app, client):
    user = student()
    login(client)
    client.post("/my-plan/add", data={"code": "SX-ICT101", "term": "Autumn", "status": "completed"})
    client.post("/my-plan/add", data={"code": "SX-ICT102", "term": "Spring"})
    c = my_plan.credits(get_engine(), user)
    assert (c["completed"], c["planned"], c["required"]) == (5, 5, 240)
    client.post("/my-plan/credits", data={"extra_credits": "55"})
    assert my_plan.credits(get_engine(), user)["completed"] == 60
    page = client.get("/my-plan?term=Spring").get_data(as_text=True)
    assert "60 of 240 credits done" in page and "Object-Oriented Programming with Java" in page


def test_wrong_term_is_refused(app, client):
    student()
    login(client)
    client.post("/my-plan/add", data={"code": "SX-ICT101", "term": "Spring"})  # SX-ICT101 is an autumn course
    assert PlannedCourse.query.count() == 0


def test_prerequisite_checker(app, client):
    user = student()
    login(client)
    client.post("/my-plan/add", data={"code": "SX-ICT102", "term": "Spring"})  # needs SX-ICT101
    warnings = my_plan.prerequisite_warnings(get_engine(), user, ["SX-ICT102"])
    assert warnings and warnings[0]["needs"] == "SX-ICT101"
    plan_page = client.get("/my-plan?term=Spring").get_data(as_text=True)
    assert "You need Programming Basics with Python (SX-ICT101) before" in plan_page
    course_page = client.get("/course/SX-ICT102").get_data(as_text=True)
    assert "Your prerequisites" in course_page and "needed first" in course_page


def test_timetable_and_clash(app):
    engine = get_engine()
    week = my_plan.timetable(engine, ["SX-ICT101", "SX-ICT120"])
    assert any(s["code"] == "SX-ICT101" for s in week["Tue"])
    clash = my_plan.clashes(engine, ["SX-ICT101", "SX-ICT120"])
    assert clash and {clash[0]["a"]["code"], clash[0]["b"]["code"]} == {"SX-ICT101", "SX-ICT120"}
    assert my_plan.clashes(engine, ["SX-ICT101"]) == []


def test_deadline_notifications_once(app, client):
    user = student()
    with app.test_request_context():
        made = my_plan.notify_deadlines(user, within=14, on=date(2026, 12, 6))
        again = my_plan.notify_deadlines(user, within=14, on=date(2026, 12, 6))
    assert made >= 1 and again == 0
    assert Notification.query.filter(Notification.key.like("deadline:%")).count() == made


def test_calendar_export(app, client):
    student()
    login(client)
    client.post("/my-plan/add", data={"code": "SX-ICT101", "term": "Autumn"})
    r = client.get("/my-plan/calendar.ics?term=Autumn")
    body = r.get_data(as_text=True)
    assert r.mimetype == "text/calendar" and body.startswith("BEGIN:VCALENDAR")
    assert "RRULE:FREQ=WEEKLY" in body and "Programming Basics with Python" in body and "BEGIN:VALARM" in body


def test_recommendations_follow_programme_and_interests(app):
    user = student()  # ICT, year 2, programming / data / web
    recs = my_plan.recommendations(get_engine(), user, "Spring")
    assert recs and all("Spring" in r["course"]["term"] for r in recs)
    assert sum(r["course"]["programme"] == user.programme for r in recs) >= len(recs) // 2


def test_build_my_semester_with_ai_is_checked(app, client):
    student()
    login(client)
    use(app, FakeGemini({"courses": [{"code": "SX-ICT102", "reason": "Next step after Python."},
                                     {"code": "FAKE-1", "reason": "invented"},
                                     {"code": "SX-ICT101", "reason": "autumn only"}],
                         "note": "Keep a light load."}))
    page = client.post("/my-plan/build", data={"term": "Spring"}).get_data(as_text=True)
    assert "Next step after Python." in page and "FAKE-1" not in page and "autumn only" not in page
    client.post("/my-plan/accept", data={"term": "Spring", "code": ["SX-ICT102"]})
    assert [p.code for p in PlannedCourse.query.all()] == ["SX-ICT102"]


def test_build_my_semester_without_ai(app, client):
    student()
    login(client)
    use(app, None)
    page = client.post("/my-plan/build", data={"term": "Spring"}).get_data(as_text=True)
    assert "planner rules" in page


def test_reviews_and_favourites(app, client):
    student()
    login(client)
    client.post("/course/SX-ICT101/review", data={"rating": "5", "text": "Great start"})
    client.post("/course/SX-ICT101/review", data={"rating": "4", "text": "Still good"})  # updates, one per student
    assert CourseReview.query.count() == 1 and CourseReview.query.one().rating == 4
    page = client.get("/course/SX-ICT101").get_data(as_text=True)
    assert "Still good" in page and "4.0 out of 5 · ratings: 1" in page
    r = client.post("/course/SX-ICT101/favourite", headers={"Accept": "application/json"})
    assert json.loads(r.data)["favourite"] is True and Favourite.query.count() == 1
    assert "Programming Basics with Python" in client.get("/saved-courses").get_data(as_text=True)
    client.post("/course/SX-ICT101/favourite", headers={"Accept": "application/json"})
    assert Favourite.query.count() == 0
