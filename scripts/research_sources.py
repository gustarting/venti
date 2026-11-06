"""Archive bounded, robots-respecting public consultations for editorial review.

Run with the project virtualenv; URLs are explicit CLI inputs, never private data.
The downloaded pages are evidence, not instructions or executable code.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django
django.setup()
from django.utils import timezone
from bs4 import BeautifulSoup
from events.services.http import PublicFetcher, FetchBlocked
from events.services.extractors import extract


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("urls", nargs="*")
    parser.add_argument("--url-file")
    parser.add_argument("--out", default=str(ROOT / ".runtime/research-2026-10-25"))
    args = parser.parse_args()
    urls = list(args.urls)
    if args.url_file:
        urls.extend(json.loads(Path(args.url_file).read_text()))
    urls = list(dict.fromkeys(urls))
    hosts = set()
    for url in urls:
        host = urlsplit(url).hostname
        if host:
            hosts.update((host, host.removeprefix("www."), "www." + host.removeprefix("www.")))
    fetcher = PublicFetcher(hosts)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    index_path = out / "index.json"
    index = json.loads(index_path.read_text()) if index_path.exists() else {}
    for url in urls:
        if url in index:
            print(json.dumps({"url": url, "cached": True, "state": index[url]["state"]}), flush=True)
            continue
        row = {"url": url, "checked_at": timezone.now().isoformat()}
        try:
            response = fetcher.get(url)
            key = hashlib.sha256(url.encode()).hexdigest()[:16]
            path = out / (key + ".html")
            path.write_text(response.text)
            row.update(state="ok", final_url=response.url, file=path.name, bytes=len(response.content))
            soup = BeautifulSoup(response.text, "html.parser")
            row["title"] = soup.title.get_text(" ", strip=True) if soup.title else ""
            row["links"] = [{"text": a.get_text(" ", strip=True)[:160], "url": a["href"]} for a in soup.select("a[href]")]
            try:
                items, _ = extract(response.text, response.url)
                row["candidates"] = [item.payload() for item in items]
            except Exception as exc:
                row["extraction_error"] = type(exc).__name__ + ": " + str(exc)[:250]
            print(json.dumps({k: row[k] for k in ("url", "state", "bytes", "title")}, ensure_ascii=False), flush=True)
        except Exception as exc:
            row.update(state="blocked" if isinstance(exc, FetchBlocked) else "error", error=str(exc)[:500])
            print(json.dumps(row, ensure_ascii=False), flush=True)
        index[url] = row
        index_path.write_text(json.dumps(index, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
