"""Read public course cohorts and pricing from WE's server-rendered HTML."""

import json
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from events.locations import plain
from events.services.extractors import Candidate
from events.services.images import page_image

MONTHS = dict(
    enumerate(
        [
            "enero",
            "febrero",
            "marzo",
            "abril",
            "mayo",
            "junio",
            "julio",
            "agosto",
            "septiembre",
            "octubre",
            "noviembre",
            "diciembre",
        ],
        1,
    )
)
MONTH_NUMBER = {name: number for number, name in MONTHS.items()}
WEEKDAYS = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]


def cohort_start(label, weekday, raw_installments):
    """Keep a payment date separate; use its year only as tentative cohort context.

    Never choose the current year. A contextual year needs a payment in the same
    cohort within 31 days AFTER the announced opening, plus a matching weekday.
    It remains tentative until WE publishes the year in the opening-date field.
    """
    match = re.fullmatch(
        r"\s*(\d{1,2})\s*-?\s*([a-z]+)(?:\s*-?\s*(20\d{2}))?\s*", plain(label)
    )
    if not match or match[2] not in MONTH_NUMBER:
        return None, False
    day, month = int(match[1]), MONTH_NUMBER[match[2]]
    try:
        if match[3]:
            result = date(int(match[3]), month, day)
            return (
                (result, False)
                if weekday is None or result.weekday() == weekday
                else (None, False)
            )
        if weekday is None:
            return None, False
        payments = json.loads(raw_installments)
        options = set()
        for entry in payments:
            if (
                not isinstance(entry, list)
                or len(entry) < 2
                or not isinstance(entry[1], str)
            ):
                continue
            payment = datetime.strptime(entry[1], "%d/%m/%Y").date()
            for year in (payment.year - 1, payment.year):
                candidate = date(year, month, day)
                if (
                    0 <= (payment - candidate).days <= 31
                    and candidate.weekday() == weekday
                ):
                    options.add(candidate)
        return (options.pop(), True) if len(options) == 1 else (None, False)
    except (ValueError, TypeError, KeyError):
        return None, False


def published_prices(container):
    try:
        rows = json.loads(container.get("data-pricing", "[]"))
    except (ValueError, TypeError):
        return None, []
    if not isinstance(rows, list):
        return None, []
    rows = [row for row in rows if isinstance(row, dict)]
    general = next((row for row in rows if row.get("type_buyer") == "general"), None)
    if not general:
        return None, rows
    currency = general.get("currency_id", [])
    try:
        amount = Decimal(str(general["total_contado"]))
        if (
            len(currency) < 2
            or not str(currency[1]).startswith("PEN ")
            or not amount.is_finite()
            or amount < 0
        ):
            return None, rows
    except (KeyError, InvalidOperation, TypeError):
        return None, rows
    return format(amount, ".2f"), rows


def courses(soup, url):
    if (urlsplit(url).hostname or "").removeprefix("www.") != "we-educacion.com":
        return
    container = soup.select_one("#container_pricing[data-pricing]")
    title = next(
        (
            h.get_text(" ", strip=True)
            for h in soup.select("main h4")
            if "presencial" in plain(h.get_text(" ", strip=True))
            and len(h.get_text(" ", strip=True)) <= 200
        ),
        "",
    )
    if container is None or not title:
        return
    main = soup.select_one("main") or soup
    text = main.get_text("\n", strip=True)
    location = re.search(r"u\s*bicaci[oó]n\s*:?\s*([^\n]+)", text, re.IGNORECASE)
    if not location or "san isidro" not in plain(location[1]):
        return
    amount, price_rows = published_prices(container)
    for group in container.select(".box-option-horario"):
        control = group.select_one('input[name="horario"][data-slide_group_id]')
        opening = next(
            (
                box.select_one("h5")
                for box in group.select(".box-horario")
                if box.select_one("h6")
                and plain(box.select_one("h6").get_text(strip=True)) == "inicio"
            ),
            None,
        )
        if control is None or opening is None:
            continue
        group_text = group.get_text(" ", strip=True)
        weekday = next(
            (
                i
                for i, name in enumerate(WEEKDAYS)
                if re.search(r"\b" + name + r"\b", plain(group_text))
            ),
            None,
        )
        start, tentative = cohort_start(
            opening.get_text(" ", strip=True),
            weekday,
            control.get("data-installments_date", "[]"),
        )
        if start is None:
            continue
        hours = re.search(
            r"(\d{1,2}):(\d{2})\s*([ap]m)\s*[-–]\s*(\d{1,2}):(\d{2})\s*([ap]m)",
            group_text,
            re.IGNORECASE,
        )
        starts_at = None
        if hours and 1 <= int(hours[1]) <= 12 and 0 <= int(hours[2]) < 60:
            starts_at = datetime.combine(
                start, datetime.min.time(), ZoneInfo("America/Lima")
            ).replace(
                hour=int(hours[1]) % 12 + (12 if hours[3].lower() == "pm" else 0),
                minute=int(hours[2]),
            )
        duration = re.search(r"\b\d+\s+sesiones\b", group_text, re.IGNORECASE)
        teacher = group.select_one(".box-instructor")
        note = [
            "Curso por sesiones. El calendario completo y la fecha de la última sesión no están publicados; no se calcula una fecha final.",
            "Horario publicado del grupo: "
            + (hours.group() if hours else "por confirmar")
            + ".",
        ]
        if teacher:
            note.append(teacher.get_text(" ", strip=True) + ".")
        if tentative:
            note.append(
                f"Inicio por reconfirmar: la web muestra {opening.get_text(' ', strip=True)} sin año en el campo Inicio. "
                f"El año {start.year} se obtiene del calendario de cuotas del mismo grupo y coincide con el día de la semana; no es una fecha de inicio completa publicada."
            )
        if amount:
            for row in price_rows:
                if row.get("type_buyer") == "student":
                    note.append(
                        f"Tarifa estudiantil al contado publicada: S/ {row.get('total_contado')}; requiere acreditar estudios vigentes."
                    )
            general = next(
                row for row in price_rows if row.get("type_buyer") == "general"
            )
            if general.get("total_credito"):
                note.append(
                    f"Total general en cuotas publicado: S/ {general['total_credito']}. La cuota inicial no es el precio total."
                )
        yield Candidate(
            title=title,
            start_date=start,
            starts_at=starts_at,
            url=url,
            organizer="WE Educación Ejecutiva",
            city="Lima",
            country="PE",
            location=location[1].strip() + ", Lima",
            mode="onsite",
            kind="course",
            format="Curso presencial · "
            + (duration.group() if duration else "duración por confirmar"),
            status="tentative" if tentative else "announced",
            registration="unknown",
            price="paid"
            if amount and Decimal(amount) > 0
            else "free"
            if amount
            else "unknown",
            price_amount=amount or "",
            price_currency="PEN" if amount else "",
            price_note="Tarifa general al contado publicada; confirmar vigencia con WE."
            if amount
            else "",
            description=f"{title}. Formación presencial de WE Educación Ejecutiva en San Isidro, Lima. "
            + (duration.group() + "." if duration else ""),
            requirements="La tarifa estudiantil requiere carné vigente o boleta de matrícula. Consultar requisitos y vacantes con WE.",
            notes="\n".join(note),
            image_url=page_image(soup, url),
            original_text=text[:100000],
            extraction_method="we_course_html",
            field_evidence={
                "start_date": {
                    "displayed": opening.get_text(" ", strip=True),
                    "weekday": WEEKDAYS[weekday] if weekday is not None else "",
                    "cohort": control["data-slide_group_id"],
                    "year_basis": "explicit_start_year"
                    if not tentative
                    else "same_cohort_payment_year_tentative",
                    "payment_schedule": control.get("data-installments_date", "[]"),
                },
                "schedule": group_text,
                "price": price_rows,
                "organizer": "WE EDUCACION EJECUTIVA S.A.C. · pie de la página oficial",
                "location": location.group(),
                "registration_url": url,
            },
        )
