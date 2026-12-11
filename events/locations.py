"""Public city names; districts are grouped into their urban destination."""

import re
import unicodedata

CITIES = (
    "Lima",
    "Arequipa",
    "Trujillo",
    "Chiclayo",
    "Piura",
    "Cusco",
    "Huancayo",
    "Tacna",
    "Ica",
    "Pucallpa",
    "Juliaca",
    "Iquitos",
    "Chimbote",
    "Cajamarca",
    "Huánuco",
    "Sullana",
    "Chincha",
    "Ayacucho",
    "Tarapoto",
    "Puno",
)


def plain(value):
    return (
        unicodedata.normalize("NFKD", value.lower()).encode("ascii", "ignore").decode()
    )


def normalize_city(value, location=""):
    explicit = plain(value.strip())
    for city in CITIES:
        if explicit == plain(city) or (city == "Cusco" and explicit == "cuzco"):
            return city
    text = plain(value + " " + location)
    # Callao remains a locality/search term, grouped under Lima in the agenda.
    aliases = {
        "Cusco": ("cusco", "cuzco"),
        "Chincha": ("chincha", "chincha alta"),
        "Ayacucho": ("ayacucho", "huamanga"),
        "Chimbote": ("chimbote", "nuevo chimbote"),
        "Lima": (
            "lima",
            "callao",
            "bellavista",
            "ventanilla",
            "la perla",
            "la punta",
            "carmen de la legua",
            "mi peru",
            "barranco",
            "miraflores",
            "san isidro",
            "san miguel",
            "la molina",
            "surco",
            "los olivos",
            "san borja",
            "san martin de porres",
            "rimac",
            "jesus maria",
            "magdalena del mar",
            "pueblo libre",
            "lince",
            "san juan de lurigancho",
            "ate",
            "santa anita",
            "surquillo",
            "chorrillos",
            "villa el salvador",
            "villa maria del triunfo",
            "san juan de miraflores",
            "chaclacayo",
            "lurin",
        ),
    }
    for city in CITIES:
        for token in aliases.get(city, (plain(city),)):
            if re.search(r"(?<![a-z])" + re.escape(token) + r"(?![a-z])", text):
                return city
    return value.strip()[:100]
