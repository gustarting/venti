from django.contrib.auth import views as auth
from django.urls import path

from events import views
from events.services.presence import presence

urlpatterns = [
    path("presencia/", presence, name="presence"),
    path("", views.home, name="home"),
    path("eventos.json", views.public_catalog, name="public_catalog"),
    path("busqueda.json", views.search_suggestions, name="search_suggestions"),
    path("eventos/<slug:slug>/", views.detail, name="event"),
    path("eventos/<slug:slug>/calendario.ics", views.ical, name="ical"),
    path("comunidades/", views.sources, name="sources"),
    path("guardados/", views.saved, name="saved"),
    path("eventos/<int:pk>/guardar/", views.toggle_saved, name="toggle_saved"),
    path("eventos/<int:pk>/recordatorio/", views.add_reminder, name="add_reminder"),
    path(
        "recordatorios/<int:pk>/eliminar/",
        views.delete_reminder,
        name="delete_reminder",
    ),
    path("eventos/<int:pk>/reportar/", views.report, name="report"),
    path("crear-cuenta/", views.signup, name="signup"),
    path(
        "login/",
        auth.LoginView.as_view(template_name="registration/login.html"),
        name="login",
    ),
    path("logout/", auth.LogoutView.as_view(), name="logout"),
    path("health/", views.health, name="health"),
]
