from django.core.management.base import BaseCommand

from intelligence.services import link_pending_theme_recommendations


class Command(BaseCommand):
    help = "Link high-confidence theme recommendations for articles without themes."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=30)
        parser.add_argument("--min-score", type=int, default=5)

    def handle(self, *args, **options):
        links = link_pending_theme_recommendations(limit=options["limit"], min_score=options["min_score"])
        self.stdout.write(self.style.SUCCESS(f"Linked {len(links)} theme recommendation(s)."))
