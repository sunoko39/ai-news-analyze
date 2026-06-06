from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Article, Category, FeedSource, Theme, ThemeLink
from .services import analyze_article, analyze_article_locally, analyze_articles, link_pending_theme_recommendations, link_recommended_themes, recommend_themes_for_article


class ThemeRecommendationTests(TestCase):
    def test_recommends_themes_from_article_text(self):
        article = Article.objects.create(
            title="エッジAI向け半導体の推論需要が拡大",
            url="https://example.com/articles/edge-ai",
            category=Category.AI,
            summary="QualcommやAppleの端末側AI処理が注目されている。",
        )
        theme = Theme.objects.create(
            name="エッジAI",
            current_hypothesis="端末側推論需要が伸びる",
            related_companies="Qualcomm, Apple",
        )
        Theme.objects.create(name="旅行需要", current_hypothesis="インバウンドが伸びる")

        recommendations = recommend_themes_for_article(article)

        self.assertEqual(recommendations[0]["theme"], theme)
        self.assertGreaterEqual(recommendations[0]["score"], 4)

    def test_excludes_already_linked_themes(self):
        article = Article.objects.create(
            title="エッジAI向け半導体の推論需要が拡大",
            url="https://example.com/articles/linked",
            category=Category.AI,
        )
        theme = Theme.objects.create(name="エッジAI")
        ThemeLink.objects.create(article=article, theme=theme)

        recommendations = recommend_themes_for_article(article)

        self.assertEqual(recommendations, [])


@override_settings(OPENAI_API_KEY="", OPENAI_ANALYSIS_ENABLED=False)
class ArticleDetailTests(TestCase):
    def test_quick_link_creates_theme_link(self):
        article = Article.objects.create(
            title="AI推論需要がデータセンター外にも広がる",
            url="https://example.com/articles/inference",
            category=Category.AI,
        )
        theme = Theme.objects.create(name="AI推論需要")

        response = self.client.post(
            reverse("article_detail", args=[article.id]),
            {
                "action": "quick_link",
                "theme_id": theme.id,
                "relevance_score": 5,
                "note": "テーマ名が記事に含まれています",
            },
        )

        self.assertRedirects(response, reverse("article_detail", args=[article.id]))
        self.assertTrue(ThemeLink.objects.filter(article=article, theme=theme, relevance_score=5).exists())

    def test_analyze_action_updates_article_analysis_fields(self):
        article = Article.objects.create(
            title="NVIDIAがAI推論向けGPUの量産投資を拡大",
            url="https://example.com/articles/nvidia-inference",
            category=Category.OTHER,
        )

        response = self.client.post(
            reverse("article_detail", args=[article.id]),
            {"action": "analyze"},
        )

        article.refresh_from_db()
        self.assertRedirects(response, reverse("article_detail", args=[article.id]))
        self.assertEqual(article.category, Category.AI)
        self.assertEqual(article.importance_score, 5)
        self.assertIn("NVIDIA", article.related_companies)
        self.assertTrue(article.why_it_matters)
        self.assertIsNotNone(article.analyzed_at)


@override_settings(OPENAI_API_KEY="", OPENAI_ANALYSIS_ENABLED=False)
class ArticleAnalysisTests(TestCase):
    def test_analyze_article_locally_persists_category_companies_and_reason(self):
        article = Article.objects.create(
            title="Appleが端末AIの推論機能を強化",
            url="https://example.com/articles/apple-ai",
            category=Category.OTHER,
        )

        analyze_article_locally(article)

        article.refresh_from_db()
        self.assertEqual(article.category, Category.AI)
        self.assertIn("Apple", article.related_companies)
        self.assertIn("追跡テーマ", article.why_it_matters)
        self.assertEqual(article.analysis_provider, "local")

    @override_settings(OPENAI_API_KEY="test-key", OPENAI_ANALYSIS_ENABLED=True, OPENAI_ANALYSIS_MODEL="gpt-5.5")
    def test_analyze_article_uses_openai_result_when_available(self):
        article = Article.objects.create(
            title="OpenAIがAIニュース分析を強化",
            url="https://example.com/articles/openai-analysis",
            category=Category.OTHER,
        )
        result = {
            "summary": "OpenAIの分析能力強化に関するニュース。",
            "category": Category.AI,
            "importance_score": 4,
            "related_companies": ["OpenAI"],
            "why_it_matters": "AIニュース分類の精度に関わるため。",
        }

        with patch("intelligence.services.request_openai_article_analysis", return_value=result):
            analyze_article(article)

        article.refresh_from_db()
        self.assertEqual(article.analysis_provider, "openai")
        self.assertEqual(article.analysis_model, "gpt-5.5")
        self.assertEqual(article.category, Category.AI)
        self.assertEqual(article.importance_score, 4)
        self.assertEqual(article.related_companies, "OpenAI")
        self.assertEqual(article.analysis_error, "")

    @override_settings(OPENAI_API_KEY="test-key", OPENAI_ANALYSIS_ENABLED=True)
    def test_analyze_article_falls_back_to_local_on_openai_error(self):
        article = Article.objects.create(
            title="NVIDIAがAI推論投資を拡大",
            url="https://example.com/articles/openai-fallback",
            category=Category.OTHER,
        )

        with patch("intelligence.services.request_openai_article_analysis", side_effect=RuntimeError("API unavailable")):
            analyze_article(article)

        article.refresh_from_db()
        self.assertEqual(article.analysis_provider, "local")
        self.assertIn("API unavailable", article.analysis_error)
        self.assertIn("NVIDIA", article.related_companies)


class ThemeLinkRecommendationTests(TestCase):
    def test_link_recommended_themes_creates_high_confidence_links(self):
        article = Article.objects.create(
            title="エッジAI向け半導体の推論需要が拡大",
            url="https://example.com/articles/auto-link",
            category=Category.AI,
            summary="Qualcommの端末側AI処理が注目されている。",
        )
        theme = Theme.objects.create(
            name="エッジAI",
            current_hypothesis="端末側推論需要が伸びる",
            related_companies="Qualcomm",
        )

        links = link_recommended_themes(article)

        self.assertEqual(len(links), 1)
        self.assertTrue(ThemeLink.objects.filter(article=article, theme=theme).exists())

    def test_link_pending_theme_recommendations_batches_unlinked_articles(self):
        article = Article.objects.create(
            title="AI推論需要が急増",
            url="https://example.com/articles/batch-link",
            category=Category.AI,
        )
        theme = Theme.objects.create(name="AI推論需要")

        links = link_pending_theme_recommendations()

        self.assertEqual(len(links), 1)
        self.assertTrue(ThemeLink.objects.filter(article=article, theme=theme).exists())


@override_settings(OPENAI_API_KEY="", OPENAI_ANALYSIS_ENABLED=False)
class TodayWorkflowTests(TestCase):
    def test_analyze_pending_action_analyzes_unanalyzed_articles(self):
        article = Article.objects.create(
            title="TSMCがAI半導体の量産投資を拡大",
            url="https://example.com/articles/tsmc-ai",
            category=Category.OTHER,
        )

        response = self.client.post(reverse("today"), {"action": "analyze_pending"})

        article.refresh_from_db()
        self.assertRedirects(response, reverse("today"))
        self.assertIsNotNone(article.analyzed_at)
        self.assertIn("TSMC", article.related_companies)


@override_settings(OPENAI_API_KEY="", OPENAI_ANALYSIS_ENABLED=False)
class FeedImportWorkflowTests(TestCase):
    def test_import_feed_source_returns_created_articles_for_auto_analysis(self):
        source = FeedSource.objects.create(
            name="AI Feed",
            url="https://example.com/feed.xml",
            category_hint=Category.AI,
        )
        article = Article.objects.create(
            title="OpenAIが新しい推論モデルを発表",
            url="https://example.com/articles/openai-model",
            source=source.name,
            source_feed=source,
            category=Category.AI,
        )
        result = {"created_articles": [article]}

        analyzed = analyze_articles(result["created_articles"])

        self.assertEqual(len(analyzed), 1)
        article.refresh_from_db()
        self.assertIn("OpenAI", article.related_companies)


@override_settings(OPENAI_API_KEY="", OPENAI_ANALYSIS_ENABLED=False)
class AnalyzeArticlesCommandTests(TestCase):
    def test_analyze_articles_command_analyzes_pending_articles(self):
        article = Article.objects.create(
            title="MicrosoftがAI投資を拡大",
            url="https://example.com/articles/microsoft-ai",
            category=Category.OTHER,
        )
        out = StringIO()

        call_command("analyze_articles", stdout=out)

        article.refresh_from_db()
        self.assertIn("Analyzed 1 article", out.getvalue())
        self.assertIn("Microsoft", article.related_companies)

    def test_link_theme_recommendations_command_links_pending_articles(self):
        article = Article.objects.create(
            title="エッジAI向け半導体の推論需要が拡大",
            url="https://example.com/articles/command-link",
            category=Category.AI,
        )
        theme = Theme.objects.create(name="エッジAI")
        out = StringIO()

        call_command("link_theme_recommendations", stdout=out)

        self.assertIn("Linked 1 theme recommendation", out.getvalue())
        self.assertTrue(ThemeLink.objects.filter(article=article, theme=theme).exists())
