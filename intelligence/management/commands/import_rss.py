from django.core.management.base import BaseCommand

from intelligence.models import Category, FeedSource
from intelligence.services import import_feed_source, import_feed_url


class Command(BaseCommand):
    help = "Import articles from one RSS/Atom URL or all enabled registered feed sources."

    def add_arguments(self, parser):
        parser.add_argument("feed_url", nargs="?")
        parser.add_argument("--source", default="")
        parser.add_argument("--category", choices=[choice[0] for choice in Category.choices], default=Category.OTHER)
        parser.add_argument("--limit", type=int, default=30)
        parser.add_argument("--all", action="store_true", dest="fetch_all")

    def handle(self, *args, **options):
        if options["fetch_all"]:
            total_created = 0
            total_skipped = 0
            for source in FeedSource.objects.filter(enabled=True):
                result = import_feed_source(source, limit=options["limit"])
                total_created += result["created"]
                total_skipped += result["skipped"]
            self.stdout.write(self.style.SUCCESS(f"Imported {total_created} new articles; skipped {total_skipped}."))
            return

        if not options["feed_url"]:
            self.stderr.write("feed_url is required unless --all is used.")
            return

        result = import_feed_url(
            options["feed_url"],
            source_name=options["source"],
            category_hint=options["category"],
            limit=options["limit"],
        )
        self.stdout.write(self.style.SUCCESS(f"Imported {result['created']} new articles; skipped {result['skipped']}."))
