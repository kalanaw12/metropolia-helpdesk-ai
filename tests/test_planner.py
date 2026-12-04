import json
import re

from app.models import SavedPlan
from app.services.plan_export import plan_pdf, plan_text
from app.services.planner import (
    FULL_TIME_TERM_CREDITS,
    MAX_COURSES,
    check_prerequisites,
    make_plan,
    plan_from_codes,
)


def course(engine, code):
    return engine.courses[engine.course_index(code)]


def test_plan_has_4_to_6_relevant_courses_in_the_term(engine):
    plan = make_plan(engine, "web development, databases and security", "Autumn")
    assert 4 <= len(plan.courses) <= MAX_COURSES
    assert {"SX-ICT120", "SX-ICT110", "SX-ICT131"} <= set(plan.codes)
    assert all("autumn" in c.term.lower() for c in plan.courses)
    assert plan.total_credits == sum(c.credits for c in plan.courses)
    assert plan.total_credits <= FULL_TIME_TERM_CREDITS


def test_split_interests_each_find_courses(engine):
    plan = make_plan(engine, "artificial intelligence and data analysis", "Spring")
    assert {"SX-DAT210", "SX-DAT230"} <= set(plan.codes)
    assert "SX-BUS111" not in plan.codes  # "break-even analysis" is not data analysis


def test_unrelated_courses_are_not_used_as_filler(engine):
    plan = make_plan(engine, "underwater basket weaving", "Autumn")
    assert plan.courses == []
    assert "No courses" in plan.notes[0]
    plan = make_plan(engine, "nursing and patient care", "Autumn")
    assert len(plan.courses) == 3
    assert any("Only 3" in n for n in plan.notes)


def test_completed_courses_are_left_out_and_count_as_met(engine):
    plan = make_plan(engine, "machine learning and data", "Spring",
                     completed=["SX-DAT200", "SX-GEN221", "SX-ICT101", "SX-GEN230"])
    ml = next(c for c in plan.courses if c.code == "SX-DAT210")
    assert [ch.status for ch in ml.checks] == ["met", "met"]
    assert "SX-DAT200" not in plan.codes


def test_prerequisite_checks(engine):
    checks = check_prerequisites(course(engine, "SX-DAT220"), engine, set())
    assert [(c.code, c.status) for c in checks] == [("SX-DAT210", "missing")]
    # Free-text condition that the data cannot check
    checks = check_prerequisites(course(engine, "SX-GEN260"), engine, set())
    assert checks[0].status == "unverifiable" and "60 credits" in checks[0].note
    # Code plus an extra condition: the code is checked AND the condition is flagged
    checks = check_prerequisites(course(engine, "SX-GEN270"), engine, {"SX-GEN240"})
    assert [c.status for c in checks] == ["met", "unverifiable"]
    # Nothing required
    assert check_prerequisites(course(engine, "SX-ICT101"), engine, set()) == []


def test_unknown_prerequisite_code_is_unverifiable(engine):
    c = dict(course(engine, "SX-ICT101"), prerequisite_codes=["TX99ZZ99"],
             prerequisites_text="TX99ZZ99")
    checks = check_prerequisites(c, engine, set())
    assert checks[0].status == "unverifiable" and checks[0].code == "TX99ZZ99"


def test_plan_from_codes_flags_changes(engine):
    plan = plan_from_codes(engine, "x", "Autumn", [], ["SX-ICT101", "SX-ICT102", "GONE123"])
    assert plan.codes == ["SX-ICT101", "SX-ICT102"]
    assert any("GONE123 is no longer" in n for n in plan.notes)
    assert any("Spring, not Autumn" in n for n in plan.notes)  # SX-ICT102 runs in spring


def test_text_and_pdf_export(engine):
    plan = make_plan(engine, "tekoäly ja ohjelmointi", "Autumn")
    text = plan_text(plan, sample_data=True, share_url="http://x/plan/abc")
    assert text.startswith("STUDY PLAN")
    assert "SAMPLE DATA" in text
    assert f"Total: {plan.total_credits:g} ECTS" in text
    assert "http://x/plan/abc" in text
    pdf = plan_pdf(plan, sample_data=True)
    assert pdf.startswith(b"%PDF") and len(pdf) > 1000


# --- routes --------------------------------------------------------------

def test_planner_flow_save_share_export(client):
    r = client.get("/planner")
    assert r.status_code == 200 and b"Study planner" in r.data
    r = client.post("/planner", data={"interests": "web development and databases",
                                      "term": "Autumn", "completed": ["SX-ICT101"]})
    html = r.get_data(as_text=True)
    assert r.status_code == 200
    assert "Save and share this plan" in html
    codes = re.findall(r'name="code" value="([A-Z0-9-]+)"', html)
    assert "SX-ICT120" in codes

    r = client.post("/plan/save", data={"interests": "web development and databases",
                                        "term": "Autumn", "completed": ["SX-ICT101"],
                                        "code": codes[:2]})
    assert r.status_code == 303
    token = r.headers["Location"].rsplit("/", 1)[1]
    saved = SavedPlan.query.filter_by(token=token).one()
    assert json.loads(saved.codes_json) == codes[:2]
    assert len(token) >= 16

    page = client.get(f"/plan/{token}").get_data(as_text=True)
    assert "Link to this plan" in page and f"/plan/{token}" in page
    assert "Done" in page  # SX-ICT101 marked completed, so the prerequisite is met

    txt = client.get(f"/plan/{token}.txt")
    assert txt.mimetype == "text/plain" and b"STUDY PLAN" in txt.data
    pdf = client.get(f"/plan/{token}.pdf")
    assert pdf.mimetype == "application/pdf" and pdf.data.startswith(b"%PDF")


def test_planner_validation(client):
    assert client.post("/planner", data={"interests": "", "term": "Autumn"}).status_code == 400
    assert client.post("/planner", data={"interests": "ai", "term": "Winter"}).status_code == 400
    assert client.post("/planner", data={"interests": "a" * 301, "term": "Autumn"}).status_code == 400


def test_save_rejects_unknown_codes_and_terms(client):
    assert client.post("/plan/save", data={"term": "Autumn", "code": ["FAKE1"]}).status_code == 400
    assert client.post("/plan/save", data={"term": "Nope", "code": ["SX-ICT101"]}).status_code == 400


def test_unknown_plan_is_404(client):
    assert client.get("/plan/doesnotexist").status_code == 404
    assert client.get("/plan/doesnotexist.pdf").status_code == 404
