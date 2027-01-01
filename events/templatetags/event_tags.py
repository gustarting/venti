from django import template
from django.utils import timezone
from django.utils.formats import date_format

from events.services.public_schema import public_href

register = template.Library()
register.filter("public_href", public_href)


@register.simple_tag(takes_context=True)
def query_replace(context, **kwargs):
    query = context["request"].GET.copy()
    query.pop("page", None)
    for k, v in kwargs.items():
        if v == "" and k != "city":
            query.pop(k, None)
        else:
            query[k] = v
    return "?" + query.urlencode()


@register.simple_tag(takes_context=True)
def query_remove(context, name, value):
    query = context["request"].GET.copy()
    remaining = [item for item in query.getlist(name) if item != str(value)]
    if remaining:
        query.setlist(name, remaining)
    elif name == "city":
        query["city"] = ""
    else:
        query.pop(name, None)
    query.pop("page", None)
    return "?" + query.urlencode()


@register.filter
def initials(value):
    return "".join(w[0] for w in str(value).split()[:2]).upper()


KIND_ICONS = {
    "conference",
    "meetup",
    "workshop",
    "hackathon",
    "competition",
    "course",
    "bootcamp",
    "tech_week",
    "webinar",
}


@register.filter
def kind_icon(kind):
    """Sprite symbol for an event kind; a plain calendar when it has no own icon."""
    return f"kind-{kind}" if kind in KIND_ICONS else "calendar"


@register.simple_tag
def event_facts(event):
    """Split an event's facts into stated rows and the names of unconfirmed ones.

    Unknown information stays explicit, but as one line instead of a row each.
    """
    known = [
        (
            "Fecha",
            date_format(event.start_date, "l j \\d\\e F Y")
            + (
                " — " + date_format(event.end_date, "j \\d\\e F")
                if event.end_date and event.end_date != event.start_date
                else ""
            ),
        )
    ]
    unconfirmed = []
    if event.starts_at:
        hours = date_format(timezone.localtime(event.starts_at), "H:i")
        if event.ends_at:
            hours += " — " + date_format(timezone.localtime(event.ends_at), "H:i")
        known.append(("Hora", f"{hours} · America/Lima"))
    else:
        unconfirmed.append("hora")
    if event.location:
        known.append(("Ubicación", event.location))
    elif event.mode != "online":
        unconfirmed.append("ubicación")
    if event.price == "unknown" and event.price_amount is None:
        unconfirmed.append("precio")
    else:
        price = event.price_label
        known.append(
            ("Precio", f"{price} · {event.price_note}" if event.price_note else price)
        )
    if (
        event.registration == "unknown"
        and event.registration_label == event.get_registration_display()
    ):
        unconfirmed.append("inscripción")
    else:
        known.append(("Inscripción", event.registration_label))
    if event.registration_deadline:
        deadline = date_format(
            timezone.localtime(event.registration_deadline), "j M Y, H:i"
        )
        known.append(("Cierre de inscripción", deadline))
    else:
        unconfirmed.append("cierre de inscripción")
    for label, value in (("Nivel", event.level), ("Idioma", event.language)):
        if value and value != "No indicado":
            known.append((label, value))
        else:
            unconfirmed.append(label.lower())
    if event.requirements:
        known.append(("Requisitos", event.requirements))
    else:
        unconfirmed.append("requisitos")
    return {"known": known, "unconfirmed": unconfirmed}
