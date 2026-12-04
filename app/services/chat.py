"""Short chat memory kept in the signed session cookie.

Nothing is stored on the server, and the cookie holds only the last five
questions with the courses they were answered with.
"""

from flask import session

MAX_TURNS = 5
KEY = "chat"


def history():
    return session.get(KEY, [])


def context_code():
    """The main course of the most recent answered turn, if any."""
    for turn in reversed(history()):
        if turn.get("codes"):
            return turn["codes"][0]
    return None


def add_turn(answer):
    turns = history()
    turns.append({
        "q": answer.question[:200],
        "status": answer.status,
        "codes": [i.code for i in answer.items][:3],
        "names": [i.name for i in answer.items][:3],
    })
    session[KEY] = turns[-MAX_TURNS:]


def clear():
    session.pop(KEY, None)
