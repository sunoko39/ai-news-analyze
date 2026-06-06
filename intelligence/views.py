from django.contrib import messages
from django.db import IntegrityError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import ArticleForm, FeedSourceForm, HypothesisLogForm, ThemeForm, ThemeLinkForm
from .models import Article, FeedSource, HypothesisLog, Theme, ThemeLink
from .services import analyze_article_locally, analyze_articles, analyze_pending_articles, import_feed_source, link_pending_theme_recommendations, link_recommended_themes, recommend_themes_for_article


def today(request):
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "analyze_pending":
            analyzed = analyze_pending_articles(limit=30)
            messages.success(request, f"未分析記事を{len(analyzed)}件分析しました。")
            return redirect("today")
        if action == "link_pending":
            links = link_pending_theme_recommendations(limit=30)
            messages.success(request, f"高確度候補を{len(links)}件紐づけました。")
            return redirect("today")
        form = ArticleForm(request.POST)
        if form.is_valid():
            article = form.save()
            if request.POST.get("analyze_now"):
                analyze_article_locally(article)
                messages.success(request, "記事を追加して分析しました。")
            else:
                messages.success(request, "記事を追加しました。")
            return redirect("today")
    else:
        form = ArticleForm()

    unlinked_articles = Article.objects.filter(theme_links__isnull=True).order_by("-importance_score", "-created_at")[:10]
    context = {
        "form": form,
        "articles": Article.objects.select_related("source_feed").prefetch_related("theme_links__theme")[:30],
        "unlinked_articles": unlinked_articles,
        "pending_analysis_count": Article.objects.filter(analyzed_at__isnull=True).count(),
        "unlinked_count": Article.objects.filter(theme_links__isnull=True).count(),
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
        if action == "link_recommendations":
            links = link_recommended_themes(article)
            messages.success(request, f"高確度候補を{len(links)}件紐づけました。")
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
            analyzed = analyze_articles(result["created_articles"])
            messages.success(request, f"{source.name}: 新規{result['created']}件、分析{len(analyzed)}件、既存/スキップ{result['skipped']}件")
            return redirect("feeds")
        elif action == "fetch_all":
            total_created = 0
            total_skipped = 0
            total_analyzed = 0
            for source in FeedSource.objects.filter(enabled=True):
                result = import_feed_source(source)
                total_created += result["created"]
                total_skipped += result["skipped"]
                total_analyzed += len(analyze_articles(result["created_articles"]))
            messages.success(request, f"有効RSSを取得しました。新規{total_created}件、分析{total_analyzed}件、既存/スキップ{total_skipped}件")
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
    articles = Article.objects.filter(created_at__gte=since).prefetch_related("theme_links__theme").order_by("-importance_score", "-created_at")[:10]
    unlinked_articles = Article.objects.filter(created_at__gte=since, theme_links__isnull=True).order_by("-importance_score", "-created_at")[:10]
    active_themes = Theme.objects.filter(status="active").order_by("review_due_at", "name")[:10]
    logs = HypothesisLog.objects.filter(created_at__gte=since).select_related("theme")[:20]
    return render(
        request,
        "intelligence/weekly_review.html",
        {
            "articles": articles,
            "unlinked_articles": unlinked_articles,
            "active_themes": active_themes,
            "logs": logs,
        },
    )
