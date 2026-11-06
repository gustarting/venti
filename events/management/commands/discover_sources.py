from django.core.management.base import BaseCommand, CommandError

from events.services.discovery import (
    canonical_url,
    discover,
    probe_links,
    remember_link,
    seed_queries,
)


class Command(BaseCommand):
    help = "Descubre enlaces con SearXNG; valida páginas originales antes de publicar eventos."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=8)
        parser.add_argument("--family")
        parser.add_argument("--crawl", type=int, default=16)
        parser.add_argument("--pages", type=int, default=3)
        parser.add_argument(
            "--sources", type=int, default=None,
            help="Agendas conocidas que revisar antes de los candidatos (8 por defecto; 0 solo candidatos).",
        )
        parser.add_argument(
            "--url",
            action="append",
            help="Revisar una URL concreta (repetible), manteniendo validación y esperas.",
        )
        parser.add_argument("--seed-only", action="store_true")

    def handle(self, **options):
        urls = []
        for value in options.get("url") or []:
            url = canonical_url(value)
            if not url:
                raise CommandError(
                    "--url debe ser un enlace HTTP(S) público sin credenciales."
                )
            urls.append(url)
            remember_link(
                url, "", {"url": url, "text": "Enlace indicado para revisión"}
            )
        if options["seed_only"]:
            self.stdout.write(f"{seed_queries()} consultas bilingües preparadas.")
            return
        found_urls = []
        try:
            result = discover(
                options["limit"], options["family"], progress=self.stdout.write,
                on_link=found_urls.append,
            )
        except ValueError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(str(result))
        # Keep the existing command useful when a search provider fails. A
        # targeted --url check remains a targeted check unless sources is explicit.
        sources = options["sources"]
        if sources is None:
            sources = 0 if urls or not options["crawl"] else 8
        if sources:
            from events.services.refresh import refresh_sources

            self.stdout.write(str(refresh_sources(
                sources, options["pages"], progress=self.stdout.write,
            )))
        if options["crawl"]:
            self.stdout.write(
                str(
                    probe_links(
                        options["crawl"],
                        pages=options["pages"],
                        progress=self.stdout.write,
                        urls=urls,
                        preferred_urls=found_urls,
                    )
                )
            )
        if result["errors"] or result["engine_errors"]:
            self.stderr.write(
                "Búsqueda limitada: revisa los motores y sus tiempos de espera indicados arriba. Los enlaces guardados sí se revisan."
            )
        self.stdout.write(
            "Para la actualización habitual: .venv/bin/python manage.py refresh_events"
        )
        from events.services.private_directory import refresh_private_after_commit

        refresh_private_after_commit()
