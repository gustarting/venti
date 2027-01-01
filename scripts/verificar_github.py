"""Check the Git index without printing file contents or credentials."""

import json
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from events.services.public_schema import public_link, validate_public_fields

PUBLIC_DATA = {"public_events.json", "public_site.json", "event_image_assets.json"}
PRIVATE_PARTS = {
    ".env",
    ".envrc",
    ".dev.vars",
    ".runtime",
    ".venv",
    "node_modules",
    ".wrangler",
    ".cloudflared",
    ".agents",
    ".codex",
    ".claude",
    ".aws",
    ".ssh",
    ".gnupg",
    ".netrc",
    ".npmrc",
    ".pypirc",
    ".git-credentials",
    ".idea",
    ".vscode",
    "id_rsa",
    "id_ed25519",
    "id_ecdsa",
    "dist",
    "dist.zip",
    "staticfiles",
    "__pycache__",
}
PRIVATE_SUFFIXES = {
    ".dump",
    ".sql",
    ".sqlite",
    ".sqlite3",
    ".db",
    ".pem",
    ".key",
    ".pfx",
    ".p12",
    ".bak",
    ".pyc",
    ".log",
    ".har",
}
# Specific to Venti. The separate Gitleaks scan covers other token formats.
CREDENTIAL = re.compile(
    rb"""(?im)^\s*(?:export\s+)?["']?(CLOUDFLARE_API_TOKEN|DJANGO_SECRET_KEY|"""
    rb"""SEARXNG_SECRET|EMAIL_HOST_PASSWORD|POSTGRES_PASSWORD|DATABASE_URL)"""
    rb"""["']?\s*[:=][ \t]*["']?([^"'\s,]+)"""
)
EXAMPLES = {
    b"replace-with-a-long-random-secret",
    b"replace-with-a-random-password",
    b"replace-with-a-random-secret",
    b"tu-secreto",
    b"temporary-build-only",
    b"temporary-public-rendering-only",
    b"postgresql://venti:change-me@127.0.0.1:55432/venti",
    b"postgresql://venti_build:temporary-build-only@127.0.0.1:5432/venti_public_build",
}


def forbidden(name):
    if name == ".env.example":
        return False
    original = name
    name = name.casefold()
    path = PurePosixPath(name)
    return (
        bool(set(path.parts) & PRIVATE_PARTS)
        or path.parts[0] in {"private", "designs"}
        or name.startswith(
            (
                ".impeccable/review/",
                "docs/investigacion_",
                "docs/preview-communities.",
                ".config/gh/",
            )
        )
        or any(part.startswith((".env.", ".dev.vars.")) for part in path.parts)
        or bool(set(path.suffixes) & PRIVATE_SUFFIXES)
        or bool(re.search(r"\.(db|sqlite3?)-", path.name))
        or (
            path.parts[0] == "data"
            and (
                original != name or len(path.parts) != 2 or path.name not in PUBLIC_DATA
            )
        )
    )


def has_credential(content):
    for match in CREDENTIAL.finditer(content):
        value = match[2]
        if value in EXAMPLES or value.startswith((b"$", b"os.environ.", b"#")):
            continue
        if match[1].upper() == b"DATABASE_URL" and (b"@" not in value or b"$" in value):
            continue
        return True
    return False


def check_public_data(name, content):
    data = json.loads(content)
    if name == "data/public_events.json":
        validate_public_fields(data)
    elif name == "data/public_site.json":
        if (
            not isinstance(data, dict)
            or set(data) != {"site_url", "ga4_measurement_id"}
            or not public_link(data["site_url"])
            or not re.fullmatch(r"https://[^/?#]+/?", data["site_url"])
            or not re.fullmatch(r"(?:G-[A-Z0-9]{6,20})?", data["ga4_measurement_id"])
        ):
            raise ValueError("Configuración pública inválida.")
    elif name == "data/event_image_assets.json" and (
        not isinstance(data, dict)
        or not all(
            re.fullmatch(r"[0-9a-f]{20}", key)
            and isinstance(rows, list)
            and all(
                isinstance(row, dict)
                and set(row) == {"width", "height", "bytes"}
                and all(type(x) is int and x > 0 for x in row.values())
                for row in rows
            )
            for key, rows in data.items()
        )
    ):
        raise ValueError("Manifiesto de imágenes inválido.")


def main():
    result = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode or Path(result.stdout.strip()).resolve() != ROOT:
        sys.exit("Ejecuta la comprobación en la raíz del repositorio de Venti.")
    entries = subprocess.check_output(["git", "ls-files", "--stage", "-z"], cwd=ROOT)
    names = set()
    blocked = []
    for entry in entries.split(b"\0"):
        if not entry:
            continue
        metadata, raw = entry.split(b"\t", 1)
        mode, oid, stage = metadata.split()
        name = raw.decode(errors="surrogateescape")
        names.add(name)
        if stage != b"0" or mode not in {b"100644", b"100755"} or forbidden(name):
            blocked.append(
                f"{name!r} (ruta privada, enlace o estado de Git no permitido)"
            )
            continue
        # Read the indexed blob even when the working copy has since been edited.
        content = subprocess.check_output(["git", "cat-file", "blob", oid], cwd=ROOT)
        if b"\0" not in content and has_credential(content):
            blocked.append(f"{name!r} (posible credencial)")
        if name.startswith("data/"):
            try:
                check_public_data(name, content)
            except (ValueError, TypeError):
                blocked.append(f"{name!r} (datos o enlaces no aptos para publicar)")
    if blocked:
        print("\n".join(blocked))
        sys.exit("Revisa estos archivos en el índice antes de hacer el commit.")
    required = {
        *(f"data/{name}" for name in PUBLIC_DATA),
        ".github/workflows/publicar.yml",
        ".gitignore",
        "events/services/public_schema.py",
        "scripts/verificar_flujos.sh",
        "scripts/verificar_secretos.sh",
    }
    if missing := required - names:
        sys.exit(
            "Faltan archivos preparados para el commit: " + ", ".join(sorted(missing))
        )
    print(
        f"Índice revisado. {len(names)} archivos. Ejecuta también bash scripts/verificar_secretos.sh."
    )


if __name__ == "__main__":
    main()
