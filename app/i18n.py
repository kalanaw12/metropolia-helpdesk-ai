"""English and Finnish interface text.

The student pages are translated; staff pages are English only. The chosen
language is kept in a cookie that stores nothing but "en" or "fi".
Course descriptions themselves stay in English (that is what the data has).
"""

from flask import request
from markupsafe import Markup, escape

LANGS = ("en", "fi")
COOKIE = "lang"

CONTACT_URLS = {
    "en": "https://www.metropolia.fi/en/about-us/contact-information",
    "fi": "https://www.metropolia.fi/fi/metropoliasta/yhteystiedot",
}

STRINGS = {
    # layout
    "skip": ("Skip to content", "Siirry sisältöön"),
    "brand": ("Study Guide Assistant", "Opinto-oppaan avustaja"),
    "nav_main": ("Main", "Päävalikko"),
    "nav_ask": ("Ask", "Kysy"),
    "nav_courses": ("Courses", "Kurssit"),
    "nav_compare": ("Compare", "Vertaa"),
    "nav_planner": ("Planner", "Suunnittelija"),
    "nav_about": ("How it works", "Miten tämä toimii"),
    "nav_privacy": ("Privacy", "Tietosuoja"),
    "nav_staff": ("Staff", "Henkilökunta"),
    "lang_switch": ("Suomeksi", "In English"),
    "lang_switch_label": ("Vaihda kieli suomeksi", "Switch language to English"),
    "banner_sample": (
        "<strong>Sample data.</strong> The real study guide blocks automated access, so this demo "
        "runs on {partly}invented example courses (codes start with SX-). Do not use them to plan "
        "real studies.",
        "<strong>Esimerkkidataa.</strong> Oikea opinto-opas estää automaattisen haun, joten tämä demo "
        "käyttää {partly}keksittyjä esimerkkikursseja (koodit alkavat SX-). Älä suunnittele niiden "
        "perusteella oikeita opintoja."),
    "partly": ("partly ", "osittain "),
    "why": ("Why?", "Miksi?"),
    "footer_sample": (
        "Data: labelled sample dataset ({count} invented courses), not real Metropolia courses.",
        "Data: merkitty esimerkkiaineisto ({count} keksittyä kurssia), ei oikeita Metropolian kursseja."),
    "footer_scraped": (
        "Data: {count} public course descriptions from {link}, last loaded {date}.",
        "Data: {count} julkista kurssikuvausta sivustolta {link}, ladattu viimeksi {date}."),
    "footer_mixed": (
        "Data: {count} courses, of which {sample} are labelled sample data (invented, codes start with SX-).",
        "Data: {count} kurssia, joista {sample} on merkittyä esimerkkidataa (keksittyjä, koodit alkavat SX-)."),
    "footer_none": ("No course data loaded yet.", "Kurssitietoja ei ole vielä ladattu."),
    "footer_unofficial": (
        "Not an official Metropolia service. For anything important, check with {link}.",
        "Ei Metropolian virallinen palvelu. Tarkista tärkeät asiat: {link}."),
    "student_services": ("Metropolia student services", "Metropolian opiskelijapalvelut"),
    "staff_login": ("Staff login", "Henkilökunnan kirjautuminen"),
    # ask page
    "ask_title": ("Ask", "Kysy"),
    "ask_h1": ("Ask about courses", "Kysy kursseista"),
    "ask_lead": (
        "Ask in English or Finnish. Answers come only from course descriptions, and every answer "
        "links to its source. If the assistant is not sure, it says so.",
        "Kysy suomeksi tai englanniksi. Vastaukset tulevat vain kurssikuvauksista, ja jokaisessa "
        "vastauksessa on linkki lähteeseen. Jos avustaja ei ole varma, se sanoo sen."),
    "your_question": ("Your question", "Kysymyksesi"),
    "followup_label": ("Ask a follow-up or a new question", "Kysy jatkokysymys tai uusi kysymys"),
    "placeholder": ("e.g. Which courses teach machine learning?",
                    "esim. Millä kursseilla opetetaan koneoppimista?"),
    "ask_button": ("Ask", "Kysy"),
    "filters": ("Filters", "Rajaukset"),
    "filters_on": ("{n} on", "{n} käytössä"),
    "optional": ("optional", "valinnainen"),
    "try": ("Try", "Kokeile"),
    "conversation": ("This conversation", "Tämä keskustelu"),
    "clear": ("Clear", "Tyhjennä"),
    "not_sure_short": ("not sure", "ei varma"),
    "followup_hint": (
        'Follow-up questions like "and its prerequisites?" refer to the last course mentioned.',
        'Jatkokysymykset, kuten "entä esitiedot?", koskevat viimeksi mainittua kurssia.'),
    "err_empty": ("Please type a question.", "Kirjoita kysymys."),
    "err_long": ("Please keep the question under {n} characters.",
                 "Kysymyksen enimmäispituus on {n} merkkiä."),
    # filters
    "f_programme": ("Degree programme", "Tutkinto-ohjelma"),
    "f_language": ("Language of instruction", "Opetuskieli"),
    "f_term": ("Term", "Lukukausi"),
    "f_min": ("Min credits", "Vähintään op"),
    "f_max": ("Max credits", "Enintään op"),
    "any": ("Any", "Kaikki"),
    # answer
    "answer": ("Answer", "Vastaus"),
    "confidence": ("Confidence", "Varmuus"),
    "badge_high": ("High confidence", "Korkea varmuus"),
    "badge_medium": ("Medium confidence", "Kohtalainen varmuus"),
    "badge_low": ("Low confidence", "Matala varmuus"),
    "descriptions_english": ("Course descriptions are in English.",
                             "Kurssikuvaukset ovat englanniksi."),
    "source": ("Source", "Lähde"),
    "sample_tag": ("sample data", "esimerkkidataa"),
    "compare_these": ("Compare these courses side by side", "Vertaa näitä kursseja rinnakkain"),
    "followup_of": ("Answered as a follow-up about {code}.", "Vastattu jatkokysymyksenä kurssista {code}."),
    "prereq_courses": ("Prerequisite courses", "Esitietokurssit"),
    "not_in_data_verify": ("not in the data, could not verify", "ei datassa, ei voitu tarkistaa"),
    "not_sure": ("I'm not sure", "En ole varma"),
    "ref_unknown_code": ("I could not find a course with the code {codes} in the data I have.",
                         "En löytänyt kurssia koodilla {codes} käytössäni olevasta datasta."),
    "ref_not_in_data": (
        "Course descriptions do not include information about {topic}, so I can't answer this reliably.",
        "Kurssikuvauksissa ei ole tietoa aiheesta {topic}, joten en voi vastata luotettavasti."),
    "ref_no_results": ("No courses match these filters.", "Mikään kurssi ei vastaa näitä rajauksia."),
    "ref_low": ("I could not find a clear answer to this in the course descriptions, so I won't guess.",
                "En löytänyt kurssikuvauksista selvää vastausta, joten en arvaa."),
    "ref_ask": ("Please ask {link}, or try asking with different words.",
                "Kysy {link} tai kokeile kysyä toisin sanoin."),
    "ref_ask_link": ("Metropolia student services", "Metropolian opiskelijapalveluilta"),
    "send_staff": ("Send this question to staff", "Lähetä kysymys henkilökunnalle"),
    "send_staff_hint": ("Anonymous. It helps staff see what the course information is missing.",
                        "Nimetön. Auttaa henkilökuntaa näkemään, mitä kurssitiedoista puuttuu."),
    "why_conf": ("Why this confidence?", "Miksi tämä varmuus?"),
    "why_conf_text": (
        "Confidence {c}. It combines how strongly the best course matches, how clearly it beats the "
        "next one and how many of your words appear in the course text.",
        "Varmuus {c}. Se yhdistää sen, kuinka hyvin paras kurssi vastaa kysymystä, kuinka selvästi se "
        "erottuu seuraavasta ja kuinka moni sanoistasi löytyy kurssin tekstistä."),
    "answered_in": ("Answered in {ms} ms.", "Vastattu {ms} ms:ssa."),
    "helpful_q": ("Was this helpful?", "Oliko tästä apua?"),
    "comment_label": ("Comment (optional)", "Kommentti (valinnainen)"),
    "comment_ph": ("Optional comment. Please don't include personal details.",
                   "Valinnainen kommentti. Älä kirjoita henkilötietoja."),
    "yes": ("Yes", "Kyllä"),
    "no": ("No", "Ei"),
    "ai_summary": ("AI summary", "Tekoälyn tiivistelmä"),
    "ai_checked": ("checked: every course it cites is one of the sources below",
                   "tarkistettu: jokainen mainittu kurssi on alla olevien lähteiden joukossa"),
    "from_descriptions": ("From the course descriptions", "Kurssikuvauksista"),
    "ai_not_used": ("The AI wording was not used because it could not be checked against the sources, "
                    "so the plain answer is shown.",
                    "Tekoälyn muotoilua ei käytetty, koska sitä ei voitu tarkistaa lähteitä vasten. "
                    "Alla on tavallinen vastaus."),
    "ai_unavailable": ("The AI wording was not available, so the plain answer is shown.",
                       "Tekoälyn muotoilu ei ollut saatavilla. Alla on tavallinen vastaus."),
    "flash_feedback": ("Thanks for the feedback.", "Kiitos palautteesta."),
    "flash_sent": (
        "Sent to staff. They use these questions to improve the course information. The question is "
        "anonymous, so they cannot reply to you. For a personal answer, contact student services.",
        "Lähetetty henkilökunnalle. He käyttävät kysymyksiä kurssitietojen parantamiseen. Kysymys on "
        "nimetön, joten he eivät voi vastata sinulle. Henkilökohtaisen vastauksen saat opiskelijapalveluista."),
    "flash_sent_again": ("This question was already sent to staff.",
                         "Tämä kysymys on jo lähetetty henkilökunnalle."),
    # courses / course / compare
    "courses_h1": ("Courses", "Kurssit"),
    "show_courses": ("Show courses", "Näytä kurssit"),
    "reset": ("Reset", "Tyhjennä"),
    "n_courses": ("{n} courses", "{n} kurssia"),
    "one_course": ("1 course", "1 kurssi"),
    "match_filters": ("match the filters", "vastaa rajauksia"),
    "tick_compare": ("Tick two or three to compare them.", "Valitse kaksi tai kolme verrattavaksi."),
    "course_list": ("Course list", "Kurssilista"),
    "col_compare": ("Compare", "Vertaa"),
    "col_course": ("Course", "Kurssi"),
    "col_credits": ("Credits", "Opintopisteet"),
    "col_programme": ("Programme", "Ohjelma"),
    "col_language": ("Language", "Kieli"),
    "col_term": ("Term", "Lukukausi"),
    "compare_label": ("Compare {name}", "Vertaa: {name}"),
    "compare_selected": ("Compare selected", "Vertaa valittuja"),
    "crumb_course": ("Course", "Kurssi"),
    "sample_course": ("Sample data: an invented example course, not a real Metropolia course.",
                      "Esimerkkidataa: keksitty esimerkkikurssi, ei oikea Metropolian kurssi."),
    "last_checked": ("Last checked", "Tarkistettu viimeksi"),
    "objectives": ("Objectives", "Tavoitteet"),
    "content": ("Content", "Sisältö"),
    "prerequisites": ("Prerequisites", "Esitiedot"),
    "assessment": ("Assessment", "Arviointi"),
    "not_stated": ("Not stated.", "Ei mainittu."),
    "builds_on": ("Courses that build on this", "Tähän pohjautuvat kurssit"),
    "builds_on_none": ("No course in the data lists this one as a prerequisite.",
                       "Mikään kurssi datassa ei mainitse tätä esitietona."),
    "compare_with": ("Compare with another course", "Vertaa toiseen kurssiin"),
    "original_page": ("Original page in the study guide", "Alkuperäinen sivu opinto-oppaassa"),
    "compare_h1": ("Compare courses", "Vertaa kursseja"),
    "compare_min": ("Pick at least two courses to compare.", "Valitse vähintään kaksi kurssia."),
    "compare_max": ("You can compare up to {n} courses at a time.", "Voit verrata enintään {n} kurssia kerrallaan."),
    "not_in_data_code": ("{code} is not in the data.", "{code} ei ole datassa."),
    "comparison": ("Course comparison", "Kurssivertailu"),
    "field": ("Field", "Kenttä"),
    "total_ects": ("Total: {n} ECTS.", "Yhteensä: {n} op."),
    "choose_courses": ("Choose courses", "Valitse kurssit"),
    "course_n": ("Course {n}", "Kurssi {n}"),
    # planner
    "planner_title": ("Study planner", "Opintojen suunnittelija"),
    "planner_lead": (
        "Tell me what you are interested in and pick a term. I'll suggest 4 to 6 courses, add up the "
        "credits and check the prerequisites the data lets me check.",
        "Kerro, mistä olet kiinnostunut, ja valitse lukukausi. Ehdotan 4-6 kurssia, lasken "
        "opintopisteet ja tarkistan ne esitiedot, jotka datan perusteella voi tarkistaa."),
    "interests_label": ("What are you interested in?", "Mistä olet kiinnostunut?"),
    "interests_ph": ("e.g. artificial intelligence and data analysis",
                     "esim. tekoäly ja data-analytiikka"),
    "completed_label": ("Courses I have already completed", "Kurssit, jotka olen jo suorittanut"),
    "completed_hint": ("Used only to check prerequisites. Not stored unless you save the plan.",
                       "Käytetään vain esitietojen tarkistamiseen. Ei tallenneta, ellet tallenna suunnitelmaa."),
    "suggest": ("Suggest courses", "Ehdota kursseja"),
    "suggested_for": ("Suggested for {term}", "Ehdotus: {term}"),
    "untick_hint": ("Untick any course you don't want, then save to get a link you can share.",
                    "Poista valinta kursseilta, joita et halua, ja tallenna saadaksesi jaettavan linkin."),
    "save_share": ("Save and share this plan", "Tallenna ja jaa suunnitelma"),
    "err_interests": ("Tell me what you are interested in.", "Kerro, mistä olet kiinnostunut."),
    "err_interests_long": ("Please keep it under {n} characters.", "Enintään {n} merkkiä."),
    "err_term": ("Choose a term.", "Valitse lukukausi."),
    "done": ("Done", "Suoritettu"),
    "missing": ("Missing", "Puuttuu"),
    "cant_verify": ("Can't verify", "Ei voi tarkistaa"),
    "not_marked": ("not marked as completed", "ei merkitty suoritetuksi"),
    "not_in_data": ("not in the data", "ei datassa"),
    "none_listed": ("none listed", "ei mainittu"),
    "total_plan": ("Total: {n} ECTS", "Yhteensä: {n} op"),
    "in_courses": ("in {n} courses", "{n} kurssissa"),
    "plan_h1": ("Study plan: {term}", "Opintosuunnitelma: {term}"),
    "interests": ("Interests", "Kiinnostuksen kohteet"),
    "completed_before": ("Completed before", "Aiemmin suoritettu"),
    "plan_link": ("Link to this plan", "Linkki suunnitelmaan"),
    "copy_link": ("Copy link", "Kopioi linkki"),
    "plan_link_hint": ("Anyone with the link can see the plan. It contains no personal data.",
                       "Kuka tahansa linkin saanut voi nähdä suunnitelman. Siinä ei ole henkilötietoja."),
    "download_pdf": ("Download PDF", "Lataa PDF"),
    "download_text": ("Download text", "Lataa tekstinä"),
    "plan_footer": (
        "Suggested automatically from course descriptions on {date}. Course details shown are the "
        "current ones. Check the plan with your tutor teacher or {link} before enrolling.",
        "Ehdotettu automaattisesti kurssikuvausten perusteella {date}. Kurssitiedot ovat nykyiset. "
        "Tarkista suunnitelma tutoropettajasi tai {link} kanssa ennen ilmoittautumista."),
    "plan_footer_link": ("student services", "opiskelijapalveluiden"),
    "copied": ("Link copied.", "Linkki kopioitu."),
    "copy_fallback": ("Press Ctrl+C to copy the selected link.", "Kopioi valittu linkki painamalla Ctrl+C."),
    # errors
    "err_404": ("Page not found", "Sivua ei löytynyt"),
    "err_404_text": ("There is nothing at this address.", "Tästä osoitteesta ei löydy mitään."),
    "err_429": ("Too many requests", "Liikaa pyyntöjä"),
    "err_429_text": ("Please wait a moment and try again.", "Odota hetki ja yritä uudelleen."),
    "err_400": ("Something was wrong with the request", "Pyynnössä oli virhe"),
    "err_400_text": ("Please go back and try again. If you left the page open for a long time, "
                     "reload it first.",
                     "Palaa takaisin ja yritä uudelleen. Jos sivu oli pitkään auki, lataa se ensin uudelleen."),
    "back_home": ("Back to the start", "Takaisin alkuun"),
}


def get_lang():
    # Cached on the request (not on g, which can outlive a request when an app context is reused).
    lang = request.environ.get("studyguide.lang")
    if lang:
        return lang
    lang = request.cookies.get(COOKIE)
    if lang not in LANGS:
        lang = request.accept_languages.best_match(LANGS) or "en"
    request.environ["studyguide.lang"] = lang
    return lang


def t(key, **kwargs):
    """Translated text. Values are escaped; the string itself may contain trusted markup."""
    en, fi = STRINGS[key]
    text = fi if get_lang() == "fi" else en
    safe = {k: v if isinstance(v, Markup) else escape(v) for k, v in kwargs.items()}
    return Markup(text).format(**safe) if safe else Markup(text)


def tp(key, **kwargs):
    """Plain-text translation (for flash messages and attributes)."""
    return str(t(key, **kwargs).striptags()) if "<" in STRINGS[key][0] else str(t(key, **kwargs))


def contact_url():
    return CONTACT_URLS[get_lang()]
