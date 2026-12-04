"""Plain text and PDF versions of a study plan."""

from fpdf import FPDF

STATUS_TEXT = {"met": "completed", "missing": "MISSING", "unverifiable": "cannot verify"}


def _check_line(check):
    label = f"{check.name} ({check.code})" if check.code and check.name else (check.code or "")
    if check.status == "unverifiable" and not check.code:
        return f"cannot verify: {check.note}"
    return f"{label}: {STATUS_TEXT[check.status]}"


def plan_lines(plan, sample_data, share_url=None):
    """The plan as a list of lines; the text export and the PDF both use it."""
    lines = ["STUDY PLAN", ""]
    if sample_data:
        lines += ["SAMPLE DATA: these are invented example courses, not real Metropolia courses.", ""]
    lines += [f"Term: {plan.term}", f"Interests: {plan.interests or '-'}"]
    if plan.completed:
        lines.append(f"Completed before: {', '.join(plan.completed)}")
    lines.append("")
    for i, c in enumerate(plan.courses, 1):
        lines.append(f"{i}. {c.name} ({c.code}), {c.credits:g} ECTS, {c.term}")
        lines.append(f"   {c.reason}")
        if c.checks:
            for check in c.checks:
                lines.append(f"   Prerequisite - {_check_line(check)}")
        else:
            lines.append("   Prerequisites: none listed")
        lines.append("")
    lines.append(f"Total: {plan.total_credits:g} ECTS in {len(plan.courses)} courses")
    if plan.notes:
        lines.append("")
        lines += [f"Note: {n}" for n in plan.notes]
    lines += ["", "This plan was suggested automatically from course descriptions.",
              "Check it with your tutor teacher or Metropolia student services before enrolling."]
    if share_url:
        lines += ["", f"Online: {share_url}"]
    return lines


def plan_text(plan, sample_data, share_url=None):
    return "\n".join(plan_lines(plan, sample_data, share_url)) + "\n"


def _latin1(text):
    # The built-in PDF fonts only cover Latin-1. Finnish letters (ä, ö, å) are in it.
    replacements = {"–": "-", "—": "-", "’": "'", "“": '"', "”": '"',
                    "→": "->", "…": "..."}
    for k, v in replacements.items():
        text = text.replace(k, v)
    return text.encode("latin-1", "replace").decode("latin-1")


def plan_pdf(plan, sample_data, share_url=None):
    pdf = FPDF(format="A4")
    pdf.set_title("Study plan")
    pdf.set_author("Metropolia Study Guide Assistant")
    pdf.set_auto_page_break(True, margin=15)
    pdf.add_page()
    width = pdf.w - pdf.l_margin - pdf.r_margin
    for line in plan_lines(plan, sample_data, share_url):
        if line == "STUDY PLAN":
            pdf.set_font("Helvetica", "B", 18)
            pdf.cell(width, 10, "Study plan", new_x="LMARGIN", new_y="NEXT")
            continue
        if line.startswith("SAMPLE DATA"):
            pdf.set_font("Helvetica", "B", 10)
        elif line[:2].rstrip(".").isdigit() or line.startswith("Total:"):
            pdf.set_font("Helvetica", "B", 11)
        else:
            pdf.set_font("Helvetica", "", 10)
        if not line:
            pdf.ln(3)
            continue
        pdf.multi_cell(width, 5.5, _latin1(line), new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())
