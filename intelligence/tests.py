from django.test import TestCase
from django.urls import reverse

from .models import Article, Category, Theme, ThemeLink
from .services import recommend_themes_for_article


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
