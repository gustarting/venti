from django import forms
from django.conf import settings
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import get_user_model
from events.models import Topic, Community, EventReport, Event
from events.locations import normalize_city


class FilterForm(forms.Form):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not settings.PUBLIC_ACCOUNTS_ENABLED:
            self.fields.pop("community", None)

    q = forms.CharField(required=False, max_length=150)
    topic = forms.ModelMultipleChoiceField(
        queryset=Topic.objects.all(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    city = forms.CharField(required=False, max_length=100)
    mode = forms.ChoiceField(
        required=False,
        choices=[
            ("", "Todas las modalidades"),
            ("onsite", "Presencial"),
            ("online", "Virtual"),
            ("hybrid", "Híbrido"),
        ],
    )
    price = forms.ChoiceField(
        required=False,
        choices=[("", "Cualquier precio"), ("free", "Gratuito"), ("paid", "De pago")],
    )
    kind = forms.ChoiceField(
        required=False, choices=[("", "Todos los tipos"), *Event.Kind.choices]
    )
    duration = forms.ChoiceField(
        required=False, choices=[("", "Ahora"), ("ongoing", "En curso")]
    )
    currency = forms.ChoiceField(
        required=False,
        choices=[("", "Cualquier moneda"), ("PEN", "Precio publicado en soles")],
    )
    view = forms.ChoiceField(
        required=False, choices=[("month", "Mes"), ("week", "Semana"), ("day", "Día")]
    )
    period = forms.ChoiceField(
        required=False,
        choices=[
            ("", "Eventos en curso y próximos"),
            ("today", "Hoy"),
            ("week", "Próximos 7 días"),
            ("month", "Próximos 30 días"),
        ],
    )
    community = forms.ModelChoiceField(queryset=Community.objects.all(), required=False)

    def clean_city(self):
        return normalize_city(self.cleaned_data["city"])

    def clean_q(self):
        return self.cleaned_data["q"].strip()


class SignupForm(UserCreationForm):
    email = forms.EmailField(label="Correo electrónico")

    class Meta:
        model = get_user_model()
        fields = ["username", "email", "password1", "password2"]

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if get_user_model().objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Este correo ya tiene una cuenta.")
        return email


class ReminderForm(forms.Form):
    hours = forms.TypedChoiceField(
        label="Avisarme antes del evento",
        coerce=int,
        choices=[(1, "1 hora antes"), (24, "1 día antes"), (168, "7 días antes")],
    )


class ReportForm(forms.ModelForm):
    class Meta:
        model = EventReport
        fields = ["message"]
        labels = {"message": "Qué dato debemos revisar"}
        widgets = {
            "message": forms.Textarea(
                attrs={
                    "rows": 4,
                    "placeholder": "Fecha incorrecta, enlace roto, evento cancelado…",
                }
            )
        }
