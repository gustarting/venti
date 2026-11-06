"""Check the Git index without printing file contents or credentials."""

import subprocess
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
PUBLIC_DATA = {"public_events.json", "public_site.json", "event_image_assets.json"}
PRIVATE_PARTS = {
    ".env",
    ".runtime",
    ".venv",
    "node_modules",
    ".wrangler",
    ".agents",
    ".codex",
    ".aws",
    "dist",
    "staticfiles",
    "__pycache__",
}


def forbidden(name):
    path = PurePosixPath(name)
    return (
        bool(set(path.parts) & PRIVATE_PARTS)
        or name == "private"
        or name.startswith(("private/", ".impeccable/review/"))
        or any(
            part.startswith(".env.") and part != ".env.example" for part in path.parts
        )
        or path.suffix.lower()
        in {".dump", ".sql", ".sqlite3", ".pem", ".key", ".bak", ".pyc"}
        or name == "dist.zip"
        or (
            name.startswith("data/")
            and (len(path.parts) != 2 or path.name not in PUBLIC_DATA)
        )
    )


def main():
    result = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode or Path(result.stdout.strip()).resolve() != ROOT:
        sys.exit("Inicia Git dentro de peru_eventos: git init -b main")
    result = subprocess.run(
        ["git", "ls-files", "--cached", "-z"], cwd=ROOT, check=True, capture_output=True
    )
    names = [name.decode() for name in result.stdout.split(b"\0") if name]
    blocked = [name for name in names if forbidden(name)]
    if blocked:
        print("Estos archivos locales no deben incluirse en el commit:")
        print("\n".join(blocked))
        sys.exit(
            "Retíralos del índice de Git antes de continuar; conserva tus copias locales."
        )
    required = {
        "data/public_events.json",
        ".github/workflows/publicar.yml",
        ".gitignore",
    }
    if missing := required - set(names):
        sys.exit(
            "Faltan archivos preparados para el commit: " + ", ".join(sorted(missing))
        )
    print(
        f"Índice revisado: {len(names)} archivos; datos privados y entornos locales excluidos."
    )


if __name__ == "__main__":
    main()
