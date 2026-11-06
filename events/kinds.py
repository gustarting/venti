import re
from events.locations import plain


def classify_kind(title, format=""):
    text = plain(format + " " + title)
    pairs = [
        ("hackathon", ("hackathon", "hackaton", "hackatón")),
        (
            "competition",
            (
                "concurso",
                "competition",
                "ctf",
                "challenge",
                "rumble",
                "contitronic",
                "decanatron",
            ),
        ),
        ("tech_week", ("tech week", "semana", "week")),
        ("bootcamp", ("bootcamp",)),
        (
            "course",
            ("curso", "diplomado", "certificacion", "programa de especializacion"),
        ),
        (
            "conference",
            ("conferencia", "conference", "congreso", "summit", "devfest", "codeon"),
        ),
        ("workshop", ("workshop", "taller", "lab")),
        ("webinar", ("webinar",)),
        ("meetup", ("meetup", "build night", "encuentro")),
    ]
    return next(
        (
            kind
            for kind, tokens in pairs
            if any(
                re.search(r"(?<![a-z])" + re.escape(t) + r"(?![a-z])", text)
                for t in tokens
            )
        ),
        "other",
    )
