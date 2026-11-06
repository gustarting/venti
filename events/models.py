from django.conf import settings
from django.db import models
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone
from django.utils.functional import cached_property

from events.services.images import image_sources, validate_image_url


class ActiveVisitor(models.Model):
    """Short-lived browser presence, independent of accounts and visited routes."""

    key = models.CharField(max_length=64, primary_key=True, editable=False)
    last_seen = models.DateTimeField(db_index=True)


class Topic(models.Model):
    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(unique=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "name"]

    def __str__(self):
        return self.name


class Community(models.Model):
    name = models.CharField(max_length=240, unique=True)
    slug = models.SlugField(max_length=250, unique=True)
    website = models.URLField(max_length=1200, blank=True)
    description = models.TextField(blank=True)
    location = models.CharField(max_length=300, blank=True)
    category = models.CharField(max_length=120, blank=True)
    legacy_id = models.CharField(max_length=30, blank=True)
    topics = models.ManyToManyField(Topic, blank=True)
    social_links = models.JSONField(default=list, blank=True)
    universities = models.JSONField(default=list, blank=True)
    research_notes = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Source(models.Model):
    class State(models.TextChoices):
        PENDING = "pending", "Pendiente"
        OK = "ok", "Consultada"
        EMPTY = "empty", "Sin fechas extraíbles"
        BLOCKED = "blocked", "Acceso limitado"
        ERROR = "error", "Error de consulta"

    community = models.ForeignKey(
        Community, on_delete=models.CASCADE, related_name="sources"
    )
    name = models.CharField(max_length=240)
    url = models.URLField(max_length=1200, unique=True)
    adapter = models.CharField(max_length=40, default="jsonld")
    enabled = models.BooleanField(default=True)
    priority = models.PositiveSmallIntegerField(default=50)
    state = models.CharField(
        max_length=20, choices=State.choices, default=State.PENDING
    )
    last_attempt = models.DateTimeField(null=True, blank=True)
    last_success = models.DateTimeField(null=True, blank=True)
    note = models.TextField(blank=True)
    etag = models.CharField(max_length=250, blank=True)
    modified = models.CharField(max_length=250, blank=True)
    lease_until = models.DateTimeField(null=True, blank=True)
    allowed_hosts = models.JSONField(default=list, blank=True)
    failure_count = models.PositiveIntegerField(default=0)
    next_attempt_at = models.DateTimeField(null=True, blank=True, db_index=True)
    last_http_status = models.PositiveSmallIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["priority", "name"]
        indexes = [models.Index(fields=["enabled", "last_attempt"])]

    def __str__(self):
        return self.name


class EventQuerySet(models.QuerySet):
    def upcoming(self, today=None):
        today = today or timezone.localdate()
        return self.filter(
            Q(end_date__gte=today)
            | Q(end_date__isnull=True, start_date__gte=today),
            is_published=True,
        ).exclude(status__in=["cancelled", "postponed"])

    def with_related(self):
        return self.select_related("community").prefetch_related(
            "topics", "evidence__source"
        )


class Event(models.Model):
    class Mode(models.TextChoices):
        ONSITE = "onsite", "Presencial"
        ONLINE = "online", "Virtual"
        HYBRID = "hybrid", "Híbrido"
        UNKNOWN = "unknown", "Por confirmar"

    class Status(models.TextChoices):
        ANNOUNCED = "announced", "Convocatoria publicada"
        TENTATIVE = "tentative", "Fecha tentativa"
        CANCELLED = "cancelled", "Cancelado"
        POSTPONED = "postponed", "Reprogramado / por confirmar"

    class Registration(models.TextChoices):
        UNKNOWN = "unknown", "Inscripción por confirmar"
        OPEN = "open", "Inscripciones abiertas"
        CLOSED = "closed", "Inscripciones cerradas"
        SOLDOUT = "soldout", "Cupos agotados"
        WAITLIST = "waitlist", "Lista de espera"

    class Price(models.TextChoices):
        UNKNOWN = "unknown", "Precio por confirmar"
        FREE = "free", "Gratuito"
        PAID = "paid", "De pago"

    class Kind(models.TextChoices):
        CONFERENCE = "conference", "Conferencia"
        MEETUP = "meetup", "Meetup"
        WORKSHOP = "workshop", "Taller"
        HACKATHON = "hackathon", "Hackathon"
        COMPETITION = "competition", "Concurso / CTF"
        COURSE = "course", "Curso / diplomado"
        BOOTCAMP = "bootcamp", "Bootcamp"
        TECH_WEEK = "tech_week", "Semana tecnológica"
        WEBINAR = "webinar", "Webinar"
        OTHER = "other", "Otro encuentro"

    kind = models.CharField(
        max_length=20, choices=Kind.choices, default=Kind.OTHER, db_index=True
    )
    price_amount = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    price_currency = models.CharField(max_length=3, blank=True)
    is_published = models.BooleanField(default=True)
    superseded_by = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="alternate_records",
    )
    title = models.CharField(max_length=400)
    slug = models.SlugField(max_length=220, unique=True)
    fingerprint = models.CharField(max_length=64, unique=True)
    community = models.ForeignKey(
        Community, on_delete=models.PROTECT, related_name="events"
    )
    organizer = models.CharField(max_length=400, blank=True)
    description = models.TextField(blank=True)
    start_date = models.DateField(db_index=True)
    image_url = models.URLField(
        "Imagen del evento",
        max_length=1200,
        blank=True,
        validators=[validate_image_url],
        help_text="URL HTTPS de una imagen publicada para este evento. Déjala vacía si no existe.",
    )
    end_date = models.DateField(null=True, blank=True)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    timezone_name = models.CharField(max_length=60, default="America/Lima")
    location = models.CharField(max_length=500, blank=True)
    city = models.CharField(max_length=100, blank=True)
    mode = models.CharField(max_length=20, choices=Mode.choices, default=Mode.UNKNOWN)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.ANNOUNCED
    )
    registration = models.CharField(
        max_length=20, choices=Registration.choices, default=Registration.UNKNOWN
    )
    registration_url = models.URLField(max_length=1200, blank=True)
    registration_deadline = models.DateTimeField(null=True, blank=True)
    published_date = models.DateField(null=True, blank=True)
    audience = models.TextField(blank=True)
    price = models.CharField(
        max_length=20, choices=Price.choices, default=Price.UNKNOWN
    )
    price_note = models.CharField(max_length=200, blank=True)
    level = models.CharField(max_length=80, default="No indicado")
    language = models.CharField(max_length=80, default="No indicado")
    format = models.CharField(max_length=100, blank=True)
    requirements = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    topics = models.ManyToManyField(Topic, related_name="events", blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    objects = EventQuerySet.as_manager()

    class Meta:
        ordering = ["start_date", "starts_at", "title"]
        indexes = [
            models.Index(fields=["status", "start_date"]),
            models.Index(fields=["mode", "start_date"]),
            models.Index(fields=["city", "start_date"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(price_amount__isnull=True) | Q(price_amount__gte=0),
                name="nonnegative_event_price",
            ),
            models.CheckConstraint(
                condition=Q(end_date__isnull=True)
                | Q(end_date__gte=models.F("start_date")),
                name="valid_event_date_range",
            ),
        ]

    def get_absolute_url(self):
        return reverse("event", kwargs={"slug": self.slug})

    @property
    def display_image_url(self):
        return self.image_sources["full"]

    @cached_property
    def image_sources(self):
        return image_sources(self.image_url)

    @property
    def price_label(self):
        if self.price == self.Price.FREE:
            return "Gratuito"
        if self.price_amount is not None and self.price_currency:
            prefix = "S/" if self.price_currency == "PEN" else self.price_currency
            return f"{prefix} {self.price_amount:,.2f}"
        return self.get_price_display()

    @property
    def days_until(self):
        return (self.start_date - timezone.localdate()).days

    @property
    def is_multiday(self):
        return self.end_date is not None and self.end_date > self.start_date

    @property
    def date_range_label(self):
        if not self.is_multiday:
            return ""
        fmt = "%d/%m/%Y" if self.start_date.year != self.end_date.year else "%d/%m"
        return f"de {self.start_date.strftime(fmt)} - {self.end_date.strftime(fmt)}"

    @property
    def is_happening_today(self):
        return (
            self.status not in {"cancelled", "postponed"}
            and self.start_date <= timezone.localdate() <= (self.end_date or self.start_date)
        )

    @property
    def registration_label(self):
        if self.registration_deadline and self.registration_deadline < timezone.now():
            return "Inscripciones cerradas"
        return self.get_registration_display()

    @property
    def can_register(self):
        return (
            self.registration_url
            and self.registration not in ["closed", "soldout"]
            and self.registration_label != "Inscripciones cerradas"
            and self.status not in ["cancelled", "postponed"]
        )

    def __str__(self):
        return self.title


class Evidence(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="evidence")
    source = models.ForeignKey(
        Source, on_delete=models.PROTECT, related_name="evidence"
    )
    url = models.URLField(max_length=1200)
    extracted = models.JSONField(default=dict)
    checked_at = models.DateTimeField(default=timezone.now)
    live = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["event", "source", "url"], name="unique_event_evidence"
            )
        ]


class Sponsor(models.Model):
    name = models.CharField(max_length=240)
    url = models.URLField(max_length=1200, blank=True)
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="sponsors")
    evidence_url = models.URLField(max_length=1200)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["name", "event"], name="unique_event_sponsor"
            )
        ]


class CrawlRun(models.Model):
    source = models.ForeignKey(Source, on_delete=models.CASCADE, related_name="runs")
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True)
    status = models.CharField(max_length=20, default="running")
    discovered = models.PositiveIntegerField(default=0)
    created = models.PositiveIntegerField(default=0)
    updated = models.PositiveIntegerField(default=0)
    error = models.TextField(blank=True)

    class Meta:
        ordering = ["-started_at"]


class SavedEvent(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="saves")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "event"], name="unique_saved_event")
        ]


class Reminder(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    event = models.ForeignKey(Event, on_delete=models.CASCADE)
    hours_before = models.PositiveSmallIntegerField(default=24)
    due_at = models.DateTimeField(db_index=True)
    state = models.CharField(max_length=20, default="pending")
    sent_at = models.DateTimeField(null=True, blank=True)
    claimed_at = models.DateTimeField(null=True, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    error = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "event", "hours_before"], name="unique_reminder"
            )
        ]
        indexes = [models.Index(fields=["state", "due_at"])]


class EventReport(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="reports")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    message = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved = models.BooleanField(default=False)


class RateLimitBucket(models.Model):
    key = models.CharField(max_length=64, unique=True)
    count = models.PositiveIntegerField(default=0)
    expires_at = models.DateTimeField(db_index=True)


class CommunityPartner(models.Model):
    source = models.ForeignKey(
        Source, on_delete=models.CASCADE, related_name="partners"
    )
    name = models.CharField(max_length=240)
    website = models.URLField(max_length=1200, blank=True)
    evidence_url = models.URLField(max_length=1200)
    checked_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["source", "name"], name="unique_community_partner"
            )
        ]


class SearchQuery(models.Model):
    query = models.CharField(max_length=500, unique=True)
    family = models.CharField(max_length=60, blank=True)
    city = models.CharField(max_length=100, blank=True)
    community = models.ForeignKey(
        Community, null=True, blank=True, on_delete=models.SET_NULL
    )
    last_attempt = models.DateTimeField(null=True, blank=True)
    state = models.CharField(max_length=20, default="pending")
    result_count = models.PositiveIntegerField(default=0)
    error = models.TextField(blank=True)
    priority = models.PositiveSmallIntegerField(default=50)
    next_attempt_at = models.DateTimeField(null=True, blank=True, db_index=True)


class SearchEngineState(models.Model):
    """Persistent cooldown per engine and configured SearXNG instance."""

    key = models.CharField(max_length=64, primary_key=True)
    name = models.CharField(max_length=80)
    last_attempt = models.DateTimeField(null=True, blank=True)
    next_attempt_at = models.DateTimeField(null=True, blank=True)
    failures = models.PositiveIntegerField(default=0)
    error = models.CharField(max_length=1000, blank=True)


class DiscoveredLink(models.Model):
    """Search hits and outbound links are leads, never event confirmations."""

    url = models.URLField(max_length=1200, unique=True)
    title = models.CharField(max_length=400, blank=True)
    kind = models.CharField(max_length=30, default="page")
    community = models.ForeignKey(
        Community, null=True, blank=True, on_delete=models.SET_NULL
    )
    source = models.ForeignKey(Source, null=True, blank=True, on_delete=models.SET_NULL)
    state = models.CharField(max_length=20, default="pending", db_index=True)
    evidence = models.JSONField(default=list)
    first_seen = models.DateTimeField(default=timezone.now)
    last_seen = models.DateTimeField(default=timezone.now)
    last_checked = models.DateTimeField(null=True, blank=True)
    priority = models.PositiveSmallIntegerField(default=0, db_index=True)
    review_reason = models.CharField(max_length=500, blank=True)
    next_attempt_at = models.DateTimeField(null=True, blank=True, db_index=True)
    failure_count = models.PositiveIntegerField(default=0)
    lease_until = models.DateTimeField(null=True, blank=True)


class PageSnapshot(models.Model):
    source = models.ForeignKey(
        Source,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="snapshots",
    )
    lead = models.ForeignKey(
        DiscoveredLink,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="snapshots",
    )
    url = models.URLField(max_length=1200)
    method = models.CharField(max_length=30)
    content_hash = models.CharField(max_length=64)
    text = models.TextField(blank=True)
    metadata = models.JSONField(default=dict)
    checked_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["source", "url", "method", "content_hash"],
                name="unique_page_snapshot",
            ),
            models.UniqueConstraint(
                fields=["lead", "url", "method", "content_hash"],
                condition=Q(source__isnull=True),
                name="unique_lead_snapshot",
            ),
            models.CheckConstraint(
                condition=Q(source__isnull=False) | Q(lead__isnull=False),
                name="snapshot_has_origin",
            ),
        ]


class SourceRelationship(models.Model):
    class Role(models.TextChoices):
        ORGANIZER = "organizer", "Organizador"
        PARTNER = "partner", "Comunidad aliada"
        SPONSOR = "sponsor", "Auspiciador"
        VENUE = "venue", "Sede"
        UNIVERSITY = "university", "Universidad vinculada"
        SOCIAL = "social", "Canal oficial"

    key = models.CharField(max_length=64, unique=True)
    source = models.ForeignKey(
        Source, on_delete=models.CASCADE, related_name="relationships"
    )
    event = models.ForeignKey(
        Event,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="relationships",
    )
    role = models.CharField(max_length=20, choices=Role.choices)
    name = models.CharField(max_length=240)
    url = models.URLField(max_length=1200, blank=True)
    evidence_url = models.URLField(max_length=1200)
    evidence_text = models.TextField()
    field_path = models.CharField(max_length=250, blank=True)
    checked_at = models.DateTimeField(default=timezone.now)


class EventRevision(models.Model):
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="revisions")
    source = models.ForeignKey(Source, on_delete=models.PROTECT)
    evidence_url = models.URLField(max_length=1200)
    changes = models.JSONField()
    checked_at = models.DateTimeField(default=timezone.now)
