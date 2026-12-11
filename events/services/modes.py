"""Infer an event's modality from what its organizer publishes."""

import re

FLAG = r"[\U0001F1E6-\U0001F1FF]{2}"
# Country flags followed by an hour: "🇲🇽 6:00 p. m. | 🇵🇪 🇨🇴 7:00 p. m."
SCHEDULE = re.compile(
    rf"((?:{FLAG}\s*)+)\s*\d{{1,2}}[:.]\d{{2}}\s*(?:[ap]\.?\s?m\.?)?", re.IGNORECASE
)
NOTE = "Modalidad virtual deducida: la fuente publica el horario para varios países."
VERIFIED = "Modalidad virtual verificada en Luma ({platform})."


def multi_country_schedule(text):
    """True when a text lists hours for two or more countries (a remote event)."""
    flags = set()
    for match in SCHEDULE.finditer(text or ""):
        flags.update(re.findall(FLAG, match.group(1)))
    return len(flags) >= 2


def mark_online(item):
    """Make an in-person or unknown candidate virtual, recording why."""
    if item.mode not in {"onsite", "unknown"}:
        return
    item.mode = "online"
    if NOTE not in item.notes:
        item.notes = f"{item.notes}\n{NOTE}" if item.notes else NOTE


def describe_luma(location):
    """One line for reports: what Luma says about where the event is held."""
    kind = location.get("kind")
    if kind == "online":
        return f"virtual ({location.get('platform') or 'en línea'})"
    if kind == "onsite":
        return f"presencial ({location.get('city') or 'sin ciudad'})"
    if kind == "error":
        return f"no se pudo leer ({location.get('error')})"
    return f"sin dato de ubicación ({location.get('platform') or 'ausente'})"


def _replace_note(notes, new):
    """Drop the 'deduced' note and add `new` (if any), keeping the rest."""
    lines = [line for line in notes.splitlines() if line != NOTE]
    if new and new not in lines:
        lines.append(new)
    return "\n".join(lines)


def apply_luma(target, location):
    """Apply what Luma's own page says about where the event is held.

    `target` is a Candidate or an Event. Luma comes from the organizer, so it
    outranks the hours rule and what an aggregator declares; hybrid events are
    never changed. Returns the set of fields that changed.
    """
    changed = set()
    kind = location.get("kind")
    if kind == "online":
        note = VERIFIED.format(platform=location.get("platform") or "en línea")
        if target.mode in {"onsite", "unknown"}:
            target.mode = "online"
            changed.add("mode")
        if target.mode == "online" and ("mode" in changed or NOTE in target.notes):
            notes = _replace_note(target.notes, note)
            if notes != target.notes:
                target.notes = notes
                changed.add("notes")
    elif kind == "onsite":
        if target.mode == "online" and NOTE in target.notes:
            # Hours for several countries suggested a remote event; Luma says no.
            target.mode = "onsite"
            target.notes = _replace_note(target.notes, "")
            changed |= {"mode", "notes"}
        elif target.mode == "unknown":
            target.mode = "onsite"
            changed.add("mode")
        if not target.city and location.get("city"):
            target.city = location["city"]
            changed.add("city")
        if not target.location and location.get("address"):
            target.location = location["address"]
            changed.add("location")
    return changed
