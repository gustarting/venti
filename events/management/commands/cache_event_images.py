"""Build bounded WebP assets offline; no image processing in visitor requests."""

import hashlib
import json
from io import BytesIO
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

from PIL import Image, ImageOps
from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import close_old_connections
from events.models import Event
from events.services.http import PublicFetcher
from events.services.images import image_url


def encode_variants(content):
    with Image.open(BytesIO(content), formats=["JPEG", "PNG", "WEBP", "AVIF", "GIF"]) as source:
        if source.width * source.height > 20_000_000:
            raise ValueError("Image exceeds 20 megapixels")
        original = ImageOps.exif_transpose(source).convert("RGBA" if source.mode in ("RGBA", "P", "LA") else "RGB")
        result = []
        for width in sorted({min(original.width, 480), min(original.width, 960)}):
            frame = original.copy()
            frame.thumbnail((width, 1920), Image.Resampling.LANCZOS)
            output = BytesIO()
            frame.save(output, "WEBP", quality=80, method=5)
            result.append((frame.width, frame.height, output.getvalue()))
        return result


class Command(BaseCommand):
    help = "Prepara imágenes WebP locales de hasta 480 y 960 px, respetando robots y sin ampliar originales."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=100)

    def handle(self, *args, **options):
        folder = settings.BASE_DIR / "static/event-images"
        folder.mkdir(parents=True, exist_ok=True)
        manifest_path = settings.BASE_DIR / "data/event_image_assets.json"
        manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
        urls = list(dict.fromkeys(url for raw in Event.objects.upcoming().exclude(image_url="").values_list("image_url", flat=True) if (url := image_url(raw))))[:max(0, options["limit"])]

        def fetch(url):
            close_old_connections()
            key = hashlib.sha256(url.encode()).hexdigest()[:20]
            if key in manifest and all((folder / f"{key}-{v['width']}.webp").is_file() for v in manifest[key]):
                return key, None, "cached", 0
            try:
                fetcher = PublicFetcher({urlsplit(url).hostname})
                try:
                    response = fetcher.get(url)
                    if not response.headers.get("Content-Type", "").startswith("image/"):
                        raise ValueError("Not an image response")
                    return key, encode_variants(response.content), "", len(response.content)
                finally:
                    fetcher.session.close()
            except Exception as error:
                return key, None, type(error).__name__, 0
            finally:
                close_old_connections()

        original_bytes = small_bytes = count = 0
        with ThreadPoolExecutor(max_workers=3) as pool:
            for key, variants, error, size in pool.map(fetch, urls):
                if variants:
                    metadata = []
                    for width, height, content in variants:
                        target = folder / f"{key}-{width}.webp"
                        temp = target.with_suffix(".tmp")
                        temp.write_bytes(content)
                        temp.replace(target)
                        metadata.append({"width": width, "height": height, "bytes": len(content)})
                    manifest[key] = metadata
                    original_bytes += size
                    small_bytes += len(variants[0][2])
                    count += 1
                    self.stdout.write(f"{key}: {size // 1024} KB → {len(variants[0][2]) // 1024} KB")
                elif error != "cached":
                    self.stdout.write(f"{key}: se conserva la URL original ({error})")
                self.stdout.flush()
        temp_manifest = manifest_path.with_suffix(".tmp")
        temp_manifest.write_text(json.dumps(manifest, indent=2) + "\n")
        temp_manifest.replace(manifest_path)
        self.stdout.write(f"{count} imágenes optimizadas. Originales: {original_bytes} bytes. Miniaturas: {small_bytes} bytes.")
