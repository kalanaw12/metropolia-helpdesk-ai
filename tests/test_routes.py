def test_home_page(client):
    r = client.get("/")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert "Student services helpdesk" in html
    assert "Demo: answers come from sample data" in html  # labelled in the banner
    assert "invented courses" in html  # and in the footer
    assert "Student project demo, not an official Metropolia service." in html


def test_course_finder_page(client):
    assert b"Ask about courses" in client.get("/ask").data


def test_ask_returns_answer_with_source_link(client):
    r = client.post("/ask", data={"question": "Which courses teach machine learning?"})
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert "confidence" in html
    assert "/course/SX-DAT210" in html


def test_ask_refusal_shows_contact_link(client):
    r = client.post("/ask", data={"question": "What is the weather tomorrow?"})
    html = r.get_data(as_text=True)
    assert "I&#39;m not sure" in html or "I'm not sure" in html
    assert "metropolia.fi/en/about-us/contact-information" in html


def test_ask_validates_input(client):
    assert client.post("/ask", data={"question": ""}).status_code == 400
    assert client.post("/ask", data={"question": "x" * 501}).status_code == 400


def test_course_page(client):
    r = client.get("/course/SX-DAT220")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert "Deep Learning and Neural Networks" in html
    assert "/course/SX-DAT210" in html  # prerequisite is a link


def test_course_page_lowercase_and_missing(client):
    assert client.get("/course/sx-dat220").status_code == 200
    assert client.get("/course/NOPE123").status_code == 404


def test_about_page(client):
    assert b"About the data" in client.get("/about").data


def test_request_id_header(client):
    r = client.get("/", headers={"X-Request-ID": "abc-123"})
    assert r.headers["X-Request-ID"] == "abc-123"
    r = client.get("/", headers={"X-Request-ID": "bad id with spaces"})
    assert r.headers["X-Request-ID"] != "bad id with spaces"
