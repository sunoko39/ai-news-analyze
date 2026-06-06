from django.core.management.base import BaseCommand

from intelligence.models import Article
from intelligence.services import analyze_articles


class Command(BaseCommand):
    help = "Analyze articles locally and persist category, importance, companies, and why-it-matters notes."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=30)
        parser.add_argument("--all", action="store_true", dest="analyze_all")

    def handle(self, *args, **options):
        queryset = Article.objects.order_by("-created_at")
        if not options["analyze_all"]:
            queryset = queryset.filter(analyzed_at__isnull=True)

        articles = list(queryset[: options["limit"]])
        analyzed = analyze_articles(articles)
        self.stdout.write(self.style.SUCCESS(f"Analyzed {len(analyzed)} article(s)."))
