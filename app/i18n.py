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


STRINGS.update({
    # helpdesk layout
    "home_title": ("Student services helpdesk", "Opiskelijapalvelujen helpdesk"),
    "meta_description": ("Ask the AI assistant about your studies or send a request to staff. A student project demo.",
                         "Kysy tekoälyavustajalta opinnoistasi tai lähetä pyyntö henkilökunnalle. Opiskelijaprojektin demo."),
    "student_demo": ("student demo", "opiskelijademo"),
    "nav_home": ("Home", "Etusivu"),
    "nav_faq": ("Find answers", "Etsi vastauksia"),
    "nav_course_finder": ("Course finder", "Kurssihaku"),
    "menu": ("Menu", "Valikko"),
    "menu_courses": ("Courses and planning", "Kurssit ja suunnittelu"),
    "menu_more": ("More", "Lisää"),
    "send_request": ("Send a request to staff", "Lähetä pyyntö henkilökunnalle"),
    "ask_ai": ("Ask the AI assistant", "Kysy tekoälyavustajalta"),
    "banner_demo": ("Demo: answers come from sample data, not from Metropolia's real systems.",
                    "Demo: vastaukset perustuvat esimerkkidataan, eivät Metropolian oikeisiin järjestelmiin."),
    "footer_disclaimer": ("Student project demo, not an official Metropolia service.",
                          "Opiskelijaprojektin demo, ei Metropolian virallinen palvelu."),
    "footer_faq_sample": ("The helpdesk FAQ is sample text.", "Helpdeskin UKK on esimerkkitekstiä."),
    "footer_official": ("For real help, use {link}.", "Oikeaa apua saat täältä: {link}."),
    "breadcrumbs": ("Breadcrumbs", "Murupolku"),
    "crumb_home": ("Home", "Etusivu"),
    "crumb_services": ("Student services", "Opiskelijapalvelut"),
    # assistant
    "greeting": ("Hi! I'm your AI assistant. Ask me anything about your studies.",
                 "Hei! Olen tekoälyavustajasi. Kysy mitä tahansa opinnoistasi."),
    "greeting_hint": ("Tap anywhere to start", "Napauta aloittaaksesi"),
    "open_chat": ("Open the AI assistant chat", "Avaa tekoälyavustajan keskustelu"),
    "close_chat": ("Close the chat", "Sulje keskustelu"),
    "ai_assistant": ("AI assistant", "Tekoälyavustaja"),
    "chat_subtitle": ("Courses, study planning and student services. It can be wrong.",
                      "Kurssit, opintojen suunnittelu ja opiskelijapalvelut. Se voi olla väärässä."),
    "chat_label": ("Your question", "Kysymyksesi"),
    "chat_placeholder": ("Type your question", "Kirjoita kysymyksesi"),
    "send_message": ("Send", "Lähetä"),
    "chat_disclaimer": ("Don't share passwords or health details.", "Älä kerro salasanoja tai terveystietoja."),
    "chat_reset": ("Start a new conversation", "Aloita uusi keskustelu"),
    "rate_q": ("How was this chat? Rate it:", "Millainen keskustelu oli? Arvioi se:"),
    "rate_title": ("Before you go", "Ennen kuin lähdet"),
    "rate_skip": ("Not now", "Ei nyt"),
    "rate_close": ("Close the chat", "Sulje keskustelu"),
    "chip_password": ("Reset my password", "Vaihda salasana"),
    "chip_it": ("Find IT courses", "Etsi IT-kursseja"),
    "chip_permit": ("Residence permit letter", "Oleskelulupatodistus"),
    "chip_room": ("Book a study room", "Varaa opiskelutila"),
    "chip_q_password": ("How do I reset my password?", "Miten vaihdan salasanani?"),
    "chip_q_it": ("What IT courses can I take?", "Mitä IT-kursseja voin käydä?"),
    "chip_q_permit": ("How do I get a letter for my residence permit?", "Miten saan todistuksen oleskelulupaa varten?"),
    "chip_q_room": ("How do I book a study room?", "Miten varaan opiskelutilan?"),
    "course_card": ("{credits} cr · {term} · {language}", "{credits} op · {term} · {language}"),
    "see_all": ("See all in Course Finder", "Näytä kaikki kurssihaussa"),
    "see_all_n": ("See all {n} in Course Finder", "Näytä kaikki {n} kurssihaussa"),
    "sources": ("Sources", "Lähteet"),
    "official_pages": ("Check the official page", "Tarkista virallinen sivu"),
    "this_helped": ("This helped", "Tästä oli apua"),
    "hd_send_staff": ("Send to staff", "Lähetä henkilökunnalle"),
    "hd_status_courses": ("Searching courses…", "Haen kursseja…"),
    "hd_status_web": ("Searching Metropolia and the web…", "Haen Metropolian sivuilta ja verkosta…"),
    "hd_escalate_title": ("Send this chat to staff", "Lähetä keskustelu henkilökunnalle"),
    "hd_escalate_note": ("Staff will see this chat with a short summary and reply by email.",
                         "Henkilökunta näkee keskustelun ja lyhyen yhteenvedon ja vastaa sähköpostilla."),
    "hd_name": ("Your name", "Nimesi"),
    "hd_email": ("Email", "Sähköposti"),
    "hd_send": ("Send", "Lähetä"),
    "hd_cancel": ("Cancel", "Peruuta"),
    "hd_ticket": ("Sent! Your ticket number is {ticket}. Staff will reply to {email}.",
                  "Lähetetty! Tikettisi numero on {ticket}. Henkilökunta vastaa osoitteeseen {email}."),
    "hd_hello": ("Hi! Ask me about courses, your studies or student services.",
                 "Hei! Kysy minulta kursseista, opinnoista tai opiskelijapalveluista."),
    "chat_lang": ("Chat language", "Keskustelun kieli"),
    "safety_text": ("I'm really sorry you're going through this. You don't have to handle it alone. "
                    "If you are in danger right now, call 112. You can talk to someone at any time, and a "
                    "staff member can contact you too.",
                    "Olen pahoillani, että sinulla on näin raskasta. Sinun ei tarvitse jäädä tämän kanssa yksin. "
                    "Jos olet nyt vaarassa, soita 112. Voit puhua jonkun kanssa milloin vain, ja myös "
                    "henkilökunta voi ottaa sinuun yhteyttä."),
    "safety_112": ("Call 112 (emergency)", "Soita 112 (hätänumero)"),
    "safety_mieli": ("MIELI Crisis Helpline, 24/7", "MIELI Kriisipuhelin, 24/7"),
    "safety_yths": ("Student health services (YTHS)", "Opiskelijaterveydenhuolto (YTHS)"),
    "safety_title": ("Help right now", "Apua heti"),
    "hd_no_image": ("I can't read screenshots right now because the AI isn't available. Please send it to staff instead.",
                    "En pysty lukemaan kuvakaappauksia juuri nyt, koska tekoäly ei ole käytössä. Lähetä se henkilökunnalle."),
    "err_image": ("Attach a PNG, JPEG or WebP image.", "Liitä PNG-, JPEG- tai WebP-kuva."),
    "err_image_size": ("The image is too big. Try a smaller screenshot.", "Kuva on liian suuri. Kokeile pienempää kuvakaappausta."),
    "hd_mic": ("Speak your question", "Sano kysymyksesi"),
    "hd_mic_stop": ("Stop listening", "Lopeta kuuntelu"),
    "hd_listening": ("Listening…", "Kuuntelen…"),
    "hd_attach": ("Attach a screenshot", "Liitä kuvakaappaus"),
    "hd_remove_image": ("Remove the screenshot", "Poista kuvakaappaus"),
    "hd_screenshot": ("Screenshot", "Kuvakaappaus"),
    "hd_read": ("Read aloud", "Lue ääneen"),
    "hd_stop_read": ("Stop reading", "Lopeta lukeminen"),
    "hd_simpler": ("Explain simpler", "Selitä helpommin"),
    "hd_translate": ("Translate", "Käännä"),
    "hd_copy": ("Copy", "Kopioi"),
    "hd_copied": ("Copied", "Kopioitu"),
    "hd_share": ("Share", "Jaa"),
    "hd_sure": ("Sure", "Varma"),
    "hd_unsure": ("Not sure, check with staff", "En ole varma, tarkista henkilökunnalta"),
    "hd_urgent": ("This sounds urgent. A person can help you straight away.",
                  "Tämä kuulostaa kiireelliseltä. Ihminen voi auttaa sinua heti."),
    "hd_summary": ("Summary for staff", "Yhteenveto henkilökunnalle"),
    "hd_priority": ("Priority", "Kiireellisyys"),
    "prio_low": ("Low", "Matala"),
    "prio_normal": ("Normal", "Normaali"),
    "prio_high": ("High", "Korkea"),
    "hd_drafting": ("The AI is drafting your request…", "Tekoäly luonnostelee pyyntöäsi…"),
    "hd_chats": ("Your chats", "Keskustelusi"),
    "hd_chats_empty": ("No saved chats yet. Chats are saved on this device.",
                       "Ei tallennettuja keskusteluja. Keskustelut tallentuvat tälle laitteelle."),
    "hd_continue": ("Continue", "Jatka"),
    "hd_delete_chat": ("Delete chat", "Poista keskustelu"),
    "hd_back": ("Back to the chat", "Takaisin keskusteluun"),
    "hd_ai_note": ("AI can be wrong. A person is always one tap away.", "Tekoäly voi olla väärässä. Ihminen on aina yhden napautuksen päässä."),
    "hd_courses_intro": ("The AI isn't answering right now, but these courses match your question:",
                         "Tekoäly ei vastaa juuri nyt, mutta nämä kurssit sopivat kysymykseesi:"),
    "hd_bye": ("You're welcome! Come back any time.", "Ole hyvä! Tervetuloa uudelleen milloin vain."),
    "rate_star": ("{n} of 5 stars", "{n}/5 tähteä"),
    "err_rating": ("Pick 1 to 5 stars.", "Valitse 1–5 tähteä."),
    "send_instead": ("Send to staff instead", "Lähetä henkilökunnalle"),
    "hd_thinking": ("Thinking…", "Mietin…"),
    "hd_thanks": ("Thanks for your rating!", "Kiitos arviostasi!"),
    "hd_network_error": ("I couldn't reach the server. Check your connection, or send your question to staff.",
                         "En saanut yhteyttä palvelimeen. Tarkista yhteys tai lähetä kysymys henkilökunnalle."),
    "hd_faq_intro_nokey": ("The AI isn't connected in this demo, so here is the closest answer from the sample FAQ:",
                           "Tekoäly ei ole käytössä tässä demossa, joten tässä lähin vastaus esimerkki-UKK:sta:"),
    "hd_faq_intro_error": ("The AI didn't answer just now, so here is the closest answer from the sample FAQ:",
                           "Tekoäly ei vastannut juuri nyt, joten tässä lähin vastaus esimerkki-UKK:sta:"),
    "hd_unavailable_nokey": ("The AI isn't connected in this demo and I couldn't find this in the FAQ. "
                             "Please send your question to staff and they'll help you.",
                             "Tekoäly ei ole käytössä tässä demossa, enkä löytänyt tätä UKK:sta. "
                             "Lähetä kysymys henkilökunnalle, niin he auttavat."),
    "hd_unavailable_error": ("Sorry, the AI assistant isn't working right now. Please send your question to staff instead.",
                             "Valitettavasti tekoälyavustaja ei toimi juuri nyt. Lähetä kysymys henkilökunnalle."),
    "hd_no_answer": ("I couldn't find an answer to that. Please send your question to staff.",
                     "En löytänyt tähän vastausta. Lähetä kysymys henkilökunnalle."),
    "hd_sample_note": ("From the sample FAQ, not the AI.", "Esimerkki-UKK:sta, ei tekoälyltä."),
    "category": ("Category", "Aihe"),
    "conf_high": ("Sure", "Varma"),
    "conf_medium": ("Fairly sure", "Melko varma"),
    "conf_low": ("Not sure", "Epävarma"),
    "cat_it": ("IT", "IT"),
    "cat_study": ("Study Affairs", "Opintoasiat"),
    "cat_library": ("Library", "Kirjasto"),
    "cat_international": ("International Office", "Kansainväliset palvelut"),
    "cat_wellbeing": ("Student Wellbeing", "Opiskelijan hyvinvointi"),
    # home
    "home_fact": ("Five service areas · answers in English and Finnish", "Viisi palvelualuetta · vastaukset suomeksi ja englanniksi"),
    "home_h1": ("Student services helpdesk", "Opiskelijapalvelujen helpdesk"),
    "home_lead": ("Get a quick answer from the AI assistant, or send a request to staff when you need a person "
                  "to look at your case.",
                  "Saat nopean vastauksen tekoälyavustajalta. Lähetä pyyntö henkilökunnalle, kun tarvitset ihmisen "
                  "katsomaan asiaasi."),
    "home_options": ("How can we help?", "Miten voimme auttaa?"),
    "option_ai_h": ("AI assistant", "Tekoälyavustaja"),
    "option_staff_h": ("Service request to staff", "Palvelupyyntö henkilökunnalle"),
    "option_ai_text": ("Passwords, transcripts, loans, exchange, wellbeing: short answers in seconds.",
                       "Salasanat, opintosuoritusote, lainat, vaihto, hyvinvointi: lyhyet vastaukset hetkessä."),
    "option_staff_text": ("A person from the right team reads it. Takes two minutes to fill in.",
                          "Oikean tiimin työntekijä lukee pyynnön. Täyttäminen vie kaksi minuuttia."),
    "find_answers": ("Find answers", "Etsi vastauksia"),
    "find_answers_text": ("Common questions in each service area, all on one page.",
                          "Yleisimmät kysymykset palvelualueittain, kaikki yhdellä sivulla."),
    "n_questions": ("{n} questions", "{n} kysymystä"),
    "how_h2": ("How a request works", "Näin pyyntö etenee"),
    "how_text": ("The assistant answers first. When it can't, staff take over, and you don't have to type it all again.",
                 "Avustaja vastaa ensin. Kun se ei osaa, henkilökunta jatkaa, eikä sinun tarvitse kirjoittaa kaikkea uudelleen."),
    "how_1": ("Ask the assistant", "Kysy avustajalta"),
    "how_1_text": ("Write your question in English or Finnish.", "Kirjoita kysymys suomeksi tai englanniksi."),
    "how_2": ("Not solved? Tap “Send to staff instead”", "Ei ratkennut? Napauta ”Lähetä henkilökunnalle”"),
    "how_2_text": ("The form opens with your question and its category filled in.",
                   "Lomake aukeaa kysymys ja aihe valmiiksi täytettyinä."),
    "how_3": ("Staff see it in their queue", "Henkilökunta näkee sen jonossa"),
    "how_3_text": ("In this demo, requests appear on the staff page.", "Tässä demossa pyynnöt näkyvät henkilökunnan sivulla."),
    "looking_for": ("Looking for these?", "Etsitkö näitä?"),
    "tool_finder": ("Search course descriptions, with a source for every answer.",
                    "Hae kurssikuvauksista, jokaiselle vastaukselle lähde."),
    "tool_planner": ("Get 4 to 6 courses for a term, with prerequisites checked.",
                     "Saat 4-6 kurssia lukukaudelle, esitiedot tarkistettuina."),
    "tool_courses": ("Browse and filter every course by term, language and credits.",
                     "Selaa ja rajaa kursseja lukukauden, kielen ja opintopisteiden mukaan."),
    "tool_compare": ("Put two or three courses side by side.", "Vertaa kahta tai kolmea kurssia rinnakkain."),
    "close_h2": ("Still stuck?", "Jäikö jokin auki?"),
    "close_big": ("Still stuck? A person can look at your own case.", "Jäikö jokin auki? Ihminen voi katsoa juuri sinun asiaasi."),
    "close_text": ("Staff can see what the assistant can't: your study record, your loans, your case.",
                   "Henkilökunta näkee sen, mitä avustaja ei näe: opintorekisterisi, lainasi, oman tilanteesi."),
    # faq
    "faq_lead": ("Quick answers grouped by service area. If yours isn't here, ask the assistant or send a request.",
                 "Nopeat vastaukset palvelualueittain. Jos omaasi ei löydy, kysy avustajalta tai lähetä pyyntö."),
    "faq_sample": ("These are sample questions for a student project demo, written in English. Real procedures may differ.",
                   "Nämä ovat englanninkielisiä esimerkkikysymyksiä opiskelijaprojektin demoon. Oikeat käytännöt voivat poiketa."),
    "faq_ask_staff": ("Ask {cat} staff", "Kysy henkilökunnalta: {cat}"),
    # request form
    "request_h1": ("Send a request to staff", "Lähetä pyyntö henkilökunnalle"),
    "request_lead": ("Tell us what you need. Choose the area that fits best; staff can move it if needed.",
                     "Kerro, mitä tarvitset. Valitse sopivin aihe; henkilökunta voi siirtää pyynnön tarvittaessa."),
    "request_prefilled": ("We filled in your question and its category from the chat. Check them before sending.",
                          "Täytimme kysymyksen ja aiheen keskustelusta. Tarkista ne ennen lähettämistä."),
    "request_errors": ("{n} field(s) need a look before we can send this.", "{n} kenttää pitää korjata ennen lähettämistä."),
    "f_name": ("Name", "Nimi"),
    "f_email": ("Student email", "Opiskelijasähköposti"),
    "f_email_hint": ("Demo: please use a made-up address, for example name@student.example.",
                     "Demo: käytä keksittyä osoitetta, esimerkiksi nimi@student.example."),
    "f_message": ("Message", "Viesti"),
    "choose": ("Choose…", "Valitse…"),
    "request_after": ("You'll see a reference number next. In this demo nobody replies by email.",
                      "Näet seuraavaksi viitenumeron. Tässä demossa kukaan ei vastaa sähköpostilla."),
    "err_name": ("Write your name.", "Kirjoita nimesi."),
    "err_email": ("Write an email address with an @, like name@student.example.",
                  "Kirjoita sähköpostiosoite, jossa on @, esim. nimi@student.example."),
    "err_category": ("Choose a category.", "Valitse aihe."),
    "err_message": ("Write a few words about what you need.", "Kirjoita muutama sana siitä, mitä tarvitset."),
    "sent_h1": ("Your request is in", "Pyyntösi on vastaanotettu"),
    "sent_ref": ("Reference {ref}", "Viite {ref}"),
    "sent_text": ("It is in the {cat} queue.", "Se on jonossa: {cat}."),
    "sent_demo": ("This is a demo: staff see the request on the staff page, but nobody will email you.",
                  "Tämä on demo: henkilökunta näkee pyynnön omalla sivullaan, mutta kukaan ei lähetä sinulle sähköpostia."),
})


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
