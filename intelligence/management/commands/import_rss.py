from django.core.management.base import BaseCommand

from intelligence.models import Category, FeedSource
from intelligence.services import analyze_articles, import_feed_source, import_feed_url


class Command(BaseCommand):
    help = "Import articles from one RSS/Atom URL or all enabled registered feed sources."

    def add_arguments(self, parser):
        parser.add_argument("feed_url", nargs="?")
        parser.add_argument("--source", default="")
        parser.add_argument("--category", choices=[choice[0] for choice in Category.choices], default=Category.OTHER)
        parser.add_argument("--limit", type=int, default=30)
        parser.add_argument("--all", action="store_true", dest="fetch_all")
        parser.add_argument("--no-analyze", action="store_true")

    def handle(self, *args, **options):
        if options["fetch_all"]:
            total_created = 0
            total_skipped = 0
            total_analyzed = 0
            for source in FeedSource.objects.filter(enabled=True):
                result = import_feed_source(source, limit=options["limit"])
                total_created += result["created"]
                total_skipped += result["skipped"]
                if not options["no_analyze"]:
                    total_analyzed += len(analyze_articles(result["created_articles"]))
            self.stdout.write(self.style.SUCCESS(f"Imported {total_created} new articles; analyzed {total_analyzed}; skipped {total_skipped}."))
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
        analyzed = 0
        if not options["no_analyze"]:
            analyzed = len(analyze_articles(result["created_articles"]))
        self.stdout.write(self.style.SUCCESS(f"Imported {result['created']} new articles; analyzed {analyzed}; skipped {result['skipped']}."))
