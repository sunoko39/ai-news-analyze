from datetime import date

from django.core.management.base import BaseCommand

from intelligence.models import HypothesisLog, Theme


SEED_THEMES = [
    ("エッジAI", "クラウドAI依存は一部減り、端末側推論需要が伸びる", "Qualcomm, Intel, AMD, Apple", 30),
    ("AI推論需要", "学習需要よりも推論需要の伸びが企業収益を左右する", "NVIDIA, AMD, Broadcom, TSMC", 35),
    ("半導体製造", "先端製造能力は地政学とAI需要の両方で希少性が増す", "TSMC, ASML, Samsung, Intel", 35),
    ("米中対立", "技術規制はAI・半導体・防衛の投資テーマを長期化させる", "TSMC, NVIDIA, ASML, Tokyo Electron", 40),
    ("防衛テック", "安全保障支出はソフトウェア・ドローン・センサー領域へ広がる", "Palantir, RTX, Lockheed Martin", 30),
    ("電力需要", "AIデータセンター増加で電力・冷却・送電網への投資が増える", "GE Vernova, Siemens Energy, Eaton", 35),
    ("日本の賃上げ", "賃上げ定着なら内需企業と金融政策の見方が変わる", "三菱UFJ, リクルート, イオン", 25),
    ("為替", "円安/円高は日本株のセクター選好を大きく変える", "Toyota, Sony, Fast Retailing", 30),
    ("VR/AR復活", "軽量デバイスとAI UIが重なるとXR市場が再加速する", "Meta, Apple, Sony, Qualcomm", 25),
    ("旅行需要", "体験消費とインバウンド需要は景気変動を受けつつも構造的に残る", "JAL, ANA, HIS, Booking", 30),
]


class Command(BaseCommand):
    help = "Seed the first 10 themes for AI News OS."

    def handle(self, *args, **options):
        review_due_at = date(2026, 9, 30)
        created = 0
        for name, hypothesis, companies, confidence in SEED_THEMES:
            theme, was_created = Theme.objects.get_or_create(
                name=name,
                defaults={
                    "current_hypothesis": hypothesis,
                    "related_companies": companies,
                    "confidence": confidence,
                    "review_due_at": review_due_at,
                },
            )
            if was_created:
                HypothesisLog.objects.create(theme=theme, hypothesis=hypothesis, confidence=confidence, review_due_at=review_due_at)
                created += 1
        self.stdout.write(self.style.SUCCESS(f"Seeded {created} themes."))
