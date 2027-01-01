import itertools
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from urllib.parse import urlencode
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.db.models import Q, Count, Func, Value, TextField
from django.db.models.functions import Concat, Lower
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.utils.formats import date_format
from django.views.decorators.http import require_POST
from events.locations import CITIES
from events.forms import FilterForm, SignupForm, ReminderForm, ReportForm
from events.services.public_catalog import long_duration_filter, search_index
from events.services.public_schema import public_href
from events.models import (
    Event,
    Topic,
    Community,
    Source,
    SavedEvent,
    Reminder,
    CrawlRun,
    CommunityPartner,
)


def in_city(events, city):
    # National online events remain accessible from the selected city, while
    # retaining their published location instead of assigning a fictitious venue.
    return events.filter(Q(city=city) | Q(city="", mode="online"))


def filtered_events(request):
    events = Event.objects.upcoming().select_related("community").prefetch_related("topics")
    query = request.GET.copy()
    if "city" not in query:
        query["city"] = "Lima"
    form = FilterForm(query)
    mode = "month"
    if form.is_valid():
        d = form.cleaned_data
        if d["q"]:
            # PostgreSQL TRANSLATE keeps search accent-insensitive without an extension.
            accented = "áàäâéèëêíìïîóòöôúùüûñ"
            plain = "aaaaeeeeiiiioooouuuun"
            searchable = Concat(
                "title", Value(" "), "organizer", Value(" "), "description",
                Value(" "), "community__name", Value(" "), "city", Value(" "),
                "location", Value(" "), "notes", Value(" "),
                "topics__name", output_field=TextField(),
            )
            # Keep the joined topic text out of SELECT so DISTINCT collapses
            # multiple topic matches into one event and pagination stays correct.
            events = events.alias(search_text=Func(
                Lower(searchable), Value(accented), Value(plain),
                function="TRANSLATE", output_field=TextField(),
            ))
            for word in d["q"].lower().translate(str.maketrans(accented, plain)).split():
                events = events.filter(search_text__contains=word)
            events = events.distinct()
        if d["topic"]:
            events = events.filter(topics__in=d["topic"]).distinct()
        if d["city"]:
            events = in_city(events, d["city"])
        for field in ["mode", "price", "community", "kind"]:
            if d.get(field):
                events = events.filter(**{field: d[field]})
        if d["currency"]:
            events = events.filter(price_currency=d["currency"])
        long_event = long_duration_filter()
        events = events.filter(long_event if d["duration"] == "ongoing" else ~long_event)
        days = {"today": 1, "week": 7, "month": 30}.get(d["period"])
        if days:
            events = events.filter(
                start_date__lt=timezone.localdate() + timedelta(days=days)
            )
        mode = d["view"] or "month"
    else:
        events = events.none()
    return events, form, mode


def home(request):
    events, form, mode = filtered_events(request)
    # Render the complete filtered agenda; artwork remains lazy-loaded.
    event_list = list(events)
    total = len(event_list)
    today = timezone.localdate()

    def key(e):
        # An ongoing event belongs to the current day/week/month, even when
        # its opening date is in a previous calendar group.
        day = max(e.start_date, today)
        return (
            day.replace(day=1)
            if mode == "month"
            else day - timedelta(days=day.weekday())
            if mode == "week"
            else day
        )

    groups = []
    for day, items in itertools.groupby(event_list, key):
        label = (
            date_format(day, "F Y").capitalize()
            if mode == "month"
            else "Semana del " + date_format(day, "j \\d\\e F")
            if mode == "week"
            else date_format(day, "l j \\d\\e F").capitalize()
        )
        groups.append({"label": label, "date": day, "events": list(items)})
    all_events = Event.objects.upcoming()
    selected_city = form.cleaned_data.get("city", "") if form.is_valid() else ""
    city_events = in_city(all_events, selected_city) if selected_city else all_events
    topics = list(Topic.objects.all())
    active_filters = []
    labels = {"q": "Búsqueda", "city": "Ciudad", "period": "Fecha", "duration": "Duración", "mode": "Modalidad", "price": "Precio", "kind": "Tipo", "currency": "Moneda", "community": "Comunidad"}
    if not settings.PUBLIC_ACCOUNTS_ENABLED:
        labels.pop("community")
    for name, label in labels.items():
        value = form.cleaned_data.get(name)
        if value and not (name == "city" and "city" not in request.GET):
            field = form.fields[name]
            display = dict(field.choices).get(value, value) if hasattr(field, "choices") and name != "community" else str(value)
            active_filters.append({"name": name, "value": str(value), "label": f"{label}: {display}"})
    for topic in topics:
        if str(topic.pk) in request.GET.getlist("topic"):
            active_filters.append({"name": "topic", "value": str(topic.pk), "label": topic.name})
    has_filters = any(request.GET.getlist(k) and any(request.GET.getlist(k)) for k in [*labels, "topic"])
    totals = city_events.aggregate(
        upcoming=Count("pk"),
        week=Count("pk", filter=Q(start_date__lt=today + timedelta(days=7))),
        free=Count("pk", filter=Q(price="free")),
    )
    query = request.GET.copy()
    query.pop("page", None)
    saved = (
        set(
            SavedEvent.objects.filter(user=request.user).values_list(
                "event_id", flat=True
            )
        )
        if request.user.is_authenticated
        else set()
    )
    ctx = {
        "groups": groups,
        "events": event_list,
        "total": total,
        "form": form,
        "view_mode": mode,
        "topics": topics,
        "active_filters": active_filters,
        "has_filters": has_filters,
        "advanced_open": any(request.GET.get(k) for k in ["topic", "mode", "price", "kind", "currency", "community"]),
        "featured_event": (city_events.exclude(image_url="").select_related("community").first() or city_events.select_related("community").first()) if not has_filters else None,
        "selected_topics": request.GET.getlist("topic"),
        "selected_city": selected_city,
        "cities": list(CITIES)
        + sorted(
            set(all_events.exclude(city="").values_list("city", flat=True))
            - set(CITIES)
        ),
        "kinds": Event.Kind.choices,
        "today": today,
        "saved_ids": saved,
        "querystring": query.urlencode(),
        "upcoming_total": totals["upcoming"],
        "week_total": totals["week"],
        "free_total": totals["free"],
        "closing": events.filter(
            registration_deadline__gte=timezone.now(),
            registration_deadline__lt=timezone.now() + timedelta(days=7),
        ).order_by("registration_deadline")[:3],
        "last_scan": CrawlRun.objects.filter(status__in=["ok", "empty"])
        .order_by("-finished_at")
        .first(),
    }
    return render(request, "events/home.html", ctx)


def visible_events():
    # An old slug may redirect, but only to a published, canonical event.
    return Event.objects.select_related("superseded_by").filter(
        Q(is_published=True, superseded_by__isnull=True)
        | Q(superseded_by__is_published=True, superseded_by__superseded_by__isnull=True)
    )


def detail(request, slug):
    event = get_object_or_404(
        visible_events().with_related().prefetch_related("sponsors"), slug=slug
    )
    if event.superseded_by_id:
        return redirect(event.superseded_by.get_absolute_url(), permanent=True)
    saved = (
        SavedEvent.objects.filter(user=request.user, event=event).exists()
        if request.user.is_authenticated
        else False
    )
    reminders = (
        Reminder.objects.filter(user=request.user, event=event)
        if request.user.is_authenticated
        else []
    )
    return render(
        request,
        "events/detail.html",
        {
            "event": event,
            "is_saved": saved,
            "reminders": reminders,
            "reminder_form": ReminderForm(),
            "report_form": ReportForm(),
        },
    )


@login_required
@require_POST
def toggle_saved(request, pk):
    event = get_object_or_404(Event, pk=pk)
    saved = SavedEvent.objects.filter(user=request.user, event=event)
    if saved.exists():
        saved.delete()
        messages.success(request, "Evento eliminado de tus guardados.")
    else:
        SavedEvent.objects.get_or_create(user=request.user, event=event)
        messages.success(request, "Evento guardado.")
    return redirect(event.get_absolute_url())


def saved(request):
    if settings.PUBLIC_ACCOUNTS_ENABLED:
        return account_saved(request)
    return render(request, "events/saved.html")


@login_required
def account_saved(request):
    events = Event.objects.filter(saves__user=request.user).with_related()
    return render(
        request,
        "events/account_saved.html",
        {
            "events": events,
            "saved_ids": set(
                SavedEvent.objects.filter(user=request.user).values_list(
                    "event_id", flat=True
                )
            ),
            "reminders": Reminder.objects.filter(user=request.user)
            .select_related("event")
            .order_by("due_at"),
        },
    )


def search_suggestions(request):
    return JsonResponse(search_index(), safe=False, json_dumps_params={"ensure_ascii": False})


def public_catalog(request):
    from events.services.public_catalog import catalog

    response = JsonResponse(catalog())
    response["Cache-Control"] = "public, max-age=0, must-revalidate"
    return response


@login_required
@require_POST
def add_reminder(request, pk):
    event = get_object_or_404(Event, pk=pk)
    form = ReminderForm(request.POST)
    if event.status in ["cancelled", "postponed"]:
        messages.error(
            request,
            "Este evento no tiene una fecha confirmada disponible para recordar.",
        )
    elif not event.starts_at:
        messages.error(
            request,
            "Falta la hora del evento. Podrás crear el recordatorio cuando se publique.",
        )
    elif form.is_valid():
        due = event.starts_at - timedelta(hours=form.cleaned_data["hours"])
        if due <= timezone.now():
            messages.error(request, "Ese momento ya pasó; elige otro aviso.")
        else:
            Reminder.objects.get_or_create(
                user=request.user,
                event=event,
                hours_before=form.cleaned_data["hours"],
                defaults={"due_at": due},
            )
            SavedEvent.objects.get_or_create(user=request.user, event=event)
            messages.success(request, "Recordatorio programado para tu correo.")
    else:
        messages.error(request, "Elige una anticipación válida.")
    return redirect(event.get_absolute_url())


@login_required
@require_POST
def delete_reminder(request, pk):
    get_object_or_404(Reminder, pk=pk, user=request.user).delete()
    messages.success(request, "Recordatorio eliminado.")
    return redirect("saved")


@login_required
@require_POST
def report(request, pk):
    event = get_object_or_404(Event, pk=pk)
    form = ReportForm(request.POST)
    if form.is_valid():
        item = form.save(commit=False)
        item.user = request.user
        item.event = event
        item.save()
        messages.success(request, "Gracias. Tu aviso está disponible para revisión.")
    else:
        messages.error(request, "Escribe un aviso de hasta 2.000 caracteres.")
    return redirect(event.get_absolute_url())


def signup(request):
    form = SignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(
            request, "Tu cuenta está lista. Guarda tus próximos encuentros."
        )
        return redirect("saved")
    return render(request, "registration/signup.html", {"form": form})


def sources(request):
    from events.services.research import research_registry
    from events.locations import normalize_city, plain

    registry = research_registry()
    city = normalize_city(request.GET.get("city", "")[:100])
    city = city if city in CITIES else ""
    counts = dict(
        Event.objects.upcoming()
        .filter(mode__in=["onsite", "hybrid"])
        .values("city")
        .annotate(n=Count("pk"))
        .values_list("city", "n")
    )
    coverage = [{"city": c, "count": counts.get(c, 0)} for c in CITIES]
    pending = registry.get("pending", [])
    if city:
        pending = [r for r in pending if normalize_city(r.get("city", "")) == city]
    query = request.GET.get("q", "")[:150]
    if query:
        pending = [
            r for r in pending if plain(query) in plain(r["title"] + " " + r["reason"])
        ]
    items = Source.objects.select_related("community").annotate(
        event_count=Count("evidence__event", distinct=True)
    )
    if city:
        urls = [
            r["url"] for r in registry.get("sources", []) if normalize_city(r.get("city", "")) == city
        ]
        locations = Q(community__location__icontains=city)
        if city == "Lima":
            locations |= Q(community__location__icontains="Callao")
        items = items.filter(locations | Q(url__in=urls))
    if query:
        items = items.filter(
            Q(name__icontains=query)
            | Q(community__category__icontains=query)
            | Q(community__description__icontains=query)
        )
    return render(
        request,
        "events/sources.html",
        {
            "sources": items,
            "query": query,
            "cities": CITIES,
            "selected_city": city,
            "coverage": coverage,
            "pending_findings": pending,
            "research_date": registry.get("researched_at", "")[:10],
            "runs": CrawlRun.objects.select_related("source")[:8],
            "source_count": Source.objects.count(),
            "checked_count": Source.objects.filter(last_success__isnull=False).count(),
            "active_count": Source.objects.filter(enabled=True).count(),
            "partners": CommunityPartner.objects.select_related("source"),
        },
    )


def ical(request, slug):
    event = get_object_or_404(visible_events(), slug=slug)
    if event.superseded_by_id:
        return redirect("ical", slug=event.superseded_by.slug, permanent=True)
    registration_url = public_href(event.registration_url)

    def escape(s):
        return (
            str(s)
            .replace("\\", "\\\\")
            .replace("\n", "\\n")
            .replace(",", "\\,")
            .replace(";", "\\;")
            .replace("\r", "")
        )

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Venti//Peru Tech Events//ES",
        "CALSCALE:GREGORIAN",
        "BEGIN:VEVENT",
        f"UID:{event.fingerprint}@venti",
        f"DTSTAMP:{timezone.now().strftime('%Y%m%dT%H%M%SZ')}",
    ]
    if event.starts_at:
        lines.append(
            "DTSTART:"
            + event.starts_at.astimezone(ZoneInfo("UTC")).strftime("%Y%m%dT%H%M%SZ")
        )
        if event.ends_at:
            lines.append(
                "DTEND:"
                + event.ends_at.astimezone(ZoneInfo("UTC")).strftime("%Y%m%dT%H%M%SZ")
            )
    else:
        lines.extend(
            [
                "DTSTART;VALUE=DATE:" + event.start_date.strftime("%Y%m%d"),
                "DTEND;VALUE=DATE:"
                + ((event.end_date or event.start_date) + timedelta(days=1)).strftime(
                    "%Y%m%d"
                ),
            ]
        )
    lines.extend(
        [
            "SUMMARY:" + escape(event.title),
            "DESCRIPTION:" + escape("Convocatoria publicada. " + registration_url),
            "LOCATION:" + escape(event.location),
            *(["URL:" + registration_url] if registration_url else []),
            "STATUS:"
            + (
                "CANCELLED"
                if event.status == "cancelled"
                else "TENTATIVE"
                if event.status == "tentative"
                else "CONFIRMED"
            ),
            "END:VEVENT",
            "END:VCALENDAR",
        ]
    )
    # RFC 5545: fold UTF-8 lines without splitting a codepoint.
    folded = []
    for line in lines:
        chunk = ""
        width = 0
        for char in line:
            size = len(char.encode("utf-8"))
            if width + size > 73:
                folded.append(chunk)
                chunk = " "
                width = 1
            chunk += char
            width += size
        folded.append(chunk)
    response = HttpResponse(
        "\r\n".join(folded) + "\r\n", content_type="text/calendar; charset=utf-8"
    )
    response["Content-Disposition"] = 'attachment; filename="venti-evento.ics"'
    return response


def health(request):
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return JsonResponse({"status": "ok"})
