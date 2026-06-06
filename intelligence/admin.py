from django.contrib import admin

from .models import Article, FeedSource, HypothesisLog, Theme, ThemeLink


@admin.register(FeedSource)
class FeedSourceAdmin(admin.ModelAdmin):
    list_display = ("name", "category_hint", "enabled", "last_fetched_at")
    list_filter = ("enabled", "category_hint")
    search_fields = ("name", "url")


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ("title", "source", "category", "importance_score", "analysis_provider", "analysis_model", "related_companies", "analyzed_at", "published_at")
    list_filter = ("category", "source", "source_feed", "analysis_provider", "analyzed_at")
    search_fields = ("title", "summary", "url", "related_companies", "why_it_matters")


class ThemeLinkInline(admin.TabularInline):
    model = ThemeLink
    extra = 0


class HypothesisLogInline(admin.TabularInline):
    model = HypothesisLog
    extra = 0


@admin.register(Theme)
class ThemeAdmin(admin.ModelAdmin):
    list_display = ("name", "confidence", "status", "review_due_at")
    search_fields = ("name", "description", "current_hypothesis", "related_companies")
    inlines = [ThemeLinkInline, HypothesisLogInline]


@admin.register(ThemeLink)
class ThemeLinkAdmin(admin.ModelAdmin):
    list_display = ("theme", "article", "relevance_score")
    list_filter = ("theme",)


@admin.register(HypothesisLog)
class HypothesisLogAdmin(admin.ModelAdmin):
    list_display = ("theme", "confidence", "review_due_at", "created_at")
    search_fields = ("hypothesis", "result_note")
