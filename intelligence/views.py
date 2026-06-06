from django.contrib import messages
from django.db import IntegrityError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import ArticleForm, FeedSourceForm, HypothesisLogForm, ThemeForm, ThemeLinkForm
from .models import Article, FeedSource, HypothesisLog, Theme, ThemeLink
from .services import analyze_article_locally, import_feed_source, recommend_themes_for_article


def today(request):
    if request.method == "POST":
        form = ArticleForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "記事を追加しました。")
            return redirect("today")
    else:
        form = ArticleForm()

    context = {
        "form": form,
        "articles": Article.objects.select_related("source_feed").prefetch_related("theme_links__theme")[:30],
        "themes": Theme.objects.all()[:12],
        "feed_sources": FeedSource.objects.filter(enabled=True)[:8],
    }
    return render(request, "intelligence/today.html", context)


def article_detail(request, article_id):
    article = get_object_or_404(Article.objects.prefetch_related("theme_links__theme"), pk=article_id)
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "analyze":
            analyze_article_locally(article)
            messages.success(request, "記事を分析しました。")
            return redirect("article_detail", article_id=article.id)
        if action == "quick_link":
            theme = get_object_or_404(Theme, pk=request.POST.get("theme_id"))
            try:
                ThemeLink.objects.create(
                    article=article,
                    theme=theme,
                    relevance_score=request.POST.get("relevance_score", 3),
                    note=request.POST.get("note", ""),
                )
                messages.success(request, "テーマに紐づけました。")
            except IntegrityError:
                messages.warning(request, "そのテーマは既に紐づいています。")
            return redirect("article_detail", article_id=article.id)
        form = ThemeLinkForm(request.POST)
        if form.is_valid():
            link = form.save(commit=False)
            link.article = article
            try:
                link.save()
                messages.success(request, "テーマに紐づけました。")
            except IntegrityError:
                messages.warning(request, "そのテーマは既に紐づいています。")
            return redirect("article_detail", article_id=article.id)
    else:
        form = ThemeLinkForm()
    return render(
        request,
        "intelligence/article_detail.html",
        {
            "article": article,
            "form": form,
            "recommendations": recommend_themes_for_article(article),
        },
    )


def feeds(request):
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "create":
            form = FeedSourceForm(request.POST)
            if form.is_valid():
                form.save()
                messages.success(request, "RSSソースを追加しました。")
                return redirect("feeds")
        elif action == "fetch":
            source = get_object_or_404(FeedSource, pk=request.POST.get("source_id"))
            result = import_feed_source(source)
            messages.success(request, f"{source.name}: 新規{result['created']}件、既存/スキップ{result['skipped']}件")
            return redirect("feeds")
        elif action == "fetch_all":
            total_created = 0
            total_skipped = 0
            for source in FeedSource.objects.filter(enabled=True):
                result = import_feed_source(source)
                total_created += result["created"]
                total_skipped += result["skipped"]
            messages.success(request, f"有効RSSを取得しました。新規{total_created}件、既存/スキップ{total_skipped}件")
            return redirect("feeds")
    else:
        form = FeedSourceForm()

    return render(request, "intelligence/feeds.html", {"form": form, "sources": FeedSource.objects.all()})


def themes(request):
    if request.method == "POST":
        form = ThemeForm(request.POST)
        if form.is_valid():
            theme = form.save()
            if theme.current_hypothesis:
                HypothesisLog.objects.create(
                    theme=theme,
                    hypothesis=theme.current_hypothesis,
                    confidence=theme.confidence,
                    review_due_at=theme.review_due_at,
                )
            messages.success(request, "テーマを追加しました。")
            return redirect("themes")
    else:
        form = ThemeForm()
    return render(request, "intelligence/themes.html", {"form": form, "themes": Theme.objects.prefetch_related("hypothesis_logs").all()})


def theme_detail(request, theme_id):
    theme = get_object_or_404(Theme.objects.prefetch_related("hypothesis_logs", "theme_links__article"), pk=theme_id)
    if request.method == "POST":
        form = HypothesisLogForm(request.POST)
        if form.is_valid():
            log = form.save(commit=False)
            log.theme = theme
            log.save()
            theme.current_hypothesis = log.hypothesis
            theme.confidence = log.confidence
            theme.review_due_at = log.review_due_at
            theme.save(update_fields=["current_hypothesis", "confidence", "review_due_at", "updated_at"])
            messages.success(request, "仮説ログを追加しました。")
            return redirect("theme_detail", theme_id=theme.id)
    else:
        form = HypothesisLogForm(initial={"confidence": theme.confidence, "review_due_at": theme.review_due_at})
    return render(request, "intelligence/theme_detail.html", {"theme": theme, "form": form})


def weekly_review(request):
    since = timezone.now() - timezone.timedelta(days=7)
    articles = Article.objects.filter(created_at__gte=since).order_by("-importance_score", "-created_at")[:10]
    active_themes = Theme.objects.filter(status="active").order_by("review_due_at", "name")[:10]
    logs = HypothesisLog.objects.filter(created_at__gte=since).select_related("theme")[:20]
    return render(request, "intelligence/weekly_review.html", {"articles": articles, "active_themes": active_themes, "logs": logs})
