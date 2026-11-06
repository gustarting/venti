"""Read the existing production branch so Direct Upload projects update in place."""

import json
import os
import re
import sys
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen


def production_branch(account, project, token):
    if not re.fullmatch(r"[a-fA-F0-9]{32}", account):
        raise ValueError(
            "CLOUDFLARE_ACCOUNT_ID debe ser el identificador de 32 caracteres de tu cuenta."
        )
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", project) or not token:
        raise ValueError("Falta el nombre válido de Pages o el token de publicación.")
    request = Request(
        f"https://api.cloudflare.com/client/v4/accounts/{account}/pages/projects/{project}",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
    )
    try:
        with urlopen(request, timeout=20) as response:
            payload = json.load(response)
    except (URLError, TimeoutError, OSError, ValueError) as error:
        raise ValueError(
            "No se pudo consultar Pages. Revisa el proyecto, la cuenta y el permiso Pages/Edit del token."
        ) from error
    result = payload.get("result") or {}
    branch = result.get("production_branch", "")
    if (
        payload.get("success") is not True
        or result.get("name") != project
        or not isinstance(branch, str)
        or not re.fullmatch(r"[-a-zA-Z0-9._/]+", branch)
    ):
        raise ValueError(
            "Cloudflare no devolvió una rama de producción válida para este proyecto."
        )
    return branch


def main():
    try:
        branch = production_branch(
            os.environ.get("CLOUDFLARE_ACCOUNT_ID", ""),
            os.environ.get("VENTI_PAGES_PROJECT", ""),
            os.environ.get("CLOUDFLARE_API_TOKEN", ""),
        )
    except ValueError as error:
        sys.exit(str(error))
    with Path(os.environ["GITHUB_OUTPUT"]).open("a") as output:
        output.write(f"production_branch={branch}\n")
    print(f"Rama de producción del proyecto existente: {branch}")


if __name__ == "__main__":
    main()
