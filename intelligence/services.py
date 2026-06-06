import datetime as dt
import json
import re

import feedparser
from django.conf import settings
from django.utils import timezone

from .models import Article, Category, FeedSource, Theme, ThemeLink


def parsed_time_to_datetime(parsed_time):
    if not parsed_time:
        return None
    return timezone.make_aware(dt.datetime(*parsed_time[:6]), dt.timezone.utc)


def import_feed_source(source: FeedSource, limit=30):
    parsed = feedparser.parse(source.url)
    created = 0
    skipped = 0
    created_articles = []

    for entry in parsed.entries[:limit]:
        title = getattr(entry, "title", "").strip()
        url = getattr(entry, "link", "").strip()
        if not title or not url:
            skipped += 1
            continue

        published_at = parsed_time_to_datetime(getattr(entry, "published_parsed", None))
        summary = getattr(entry, "summary", "") or getattr(entry, "description", "") or ""
        article, was_created = Article.objects.get_or_create(
            url=url,
            defaults={
                "title": title[:300],
                "source": source.name,
                "source_feed": source,
                "published_at": published_at,
                "summary": summary[:1200],
                "category": source.category_hint,
            },
        )
        if was_created:
            created += 1
            created_articles.append(article)
        else:
            skipped += 1

    source.last_fetched_at = timezone.now()
    source.save(update_fields=["last_fetched_at", "updated_at"])
    return {
        "created": created,
        "skipped": skipped,
        "feed_title": parsed.feed.get("title", source.name),
        "created_articles": created_articles,
    }


def import_feed_url(feed_url, source_name="", category_hint="other", limit=30):
    source, _ = FeedSource.objects.get_or_create(
        url=feed_url,
        defaults={"name": source_name or feed_url[:120], "category_hint": category_hint},
    )
    if source_name and source.name != source_name:
        source.name = source_name
        source.save(update_fields=["name", "updated_at"])
    return import_feed_source(source, limit=limit)


def _keywords(value):
    return [word.lower() for word in re.findall(r"[\w一-龥ぁ-んァ-ヶー]+", value or "") if len(word) >= 2]


def recommend_themes_for_article(article: Article, limit=5):
    article_text = " ".join([article.title, article.summary, article.source]).lower()
    linked_theme_ids = set(article.theme_links.values_list("theme_id", flat=True))
    recommendations = []

    for theme in Theme.objects.exclude(id__in=linked_theme_ids):
        score = 0
        reasons = []

        if theme.name.lower() in article_text:
            score += 4
            reasons.append("テーマ名が記事に含まれています")

        theme_keywords = set(
            _keywords(
                " ".join(
                    [
                        theme.description,
                        theme.current_hypothesis,
                        theme.related_companies,
                    ]
                )
            )
        )
        matched = sorted(keyword for keyword in theme_keywords if keyword in article_text)
        if matched:
            score += min(len(matched), 4)
            reasons.append("関連語: " + ", ".join(matched[:4]))

        if article.category != "other" and _category_matches_theme(article.category, theme):
            score += 2
            reasons.append("カテゴリが近いです")

        if score:
            recommendations.append({"theme": theme, "score": score, "reasons": reasons})

    return sorted(recommendations, key=lambda item: (-item["score"], item["theme"].name))[:limit]


def analyze_article(article: Article):
    if settings.OPENAI_ANALYSIS_ENABLED and settings.OPENAI_API_KEY:
        try:
            result = request_openai_article_analysis(article)
            return apply_article_analysis(
                article,
                result,
                provider="openai",
                model=settings.OPENAI_ANALYSIS_MODEL,
            )
        except Exception as exc:
            return analyze_article_locally(article, analysis_error=str(exc)[:1000])
    return analyze_article_locally(article)


def analyze_article_locally(article: Article, analysis_error=""):
    text = " ".join([article.title, article.summary, article.source]).lower()
    category, category_reason = _guess_category(text)
    companies = _extract_related_companies(article)
    importance_score = _guess_importance_score(text, companies)

    return apply_article_analysis(
        article,
        {
            "summary": article.summary,
            "category": category,
            "importance_score": importance_score,
            "related_companies": companies,
            "why_it_matters": _build_why_it_matters(article, category_reason, companies),
        },
        provider="local",
        model="rules",
        analysis_error=analysis_error,
    )


def apply_article_analysis(article: Article, result, provider, model="", analysis_error=""):
    article.summary = _clean_text(result.get("summary", article.summary))[:1200]
    article.category = _valid_category(result.get("category", article.category))
    article.importance_score = _valid_importance_score(result.get("importance_score", article.importance_score))
    article.related_companies = ", ".join(_valid_string_list(result.get("related_companies", [])))[:300]
    article.why_it_matters = _clean_text(result.get("why_it_matters", article.why_it_matters))[:1200]
    article.analysis_provider = provider
    article.analysis_model = model
    article.analysis_error = analysis_error
    article.analyzed_at = timezone.now()
    article.save(
        update_fields=[
            "summary",
            "category",
            "importance_score",
            "related_companies",
            "why_it_matters",
            "analysis_provider",
            "analysis_model",
            "analysis_error",
            "analyzed_at",
        ]
    )
    return article


def analyze_articles(articles):
    analyzed = []
    for article in articles:
        analyzed.append(analyze_article(article))
    return analyzed


def request_openai_article_analysis(article: Article):
    try:
        from openai import OpenAI
    except ImportError as exc:
        raise RuntimeError("openai package is not installed") from exc

    categories = ", ".join(choice[0] for choice in Category.choices)
    themes = list(Theme.objects.values("name", "current_hypothesis", "related_companies")[:20])
    prompt = {
        "title": article.title,
        "url": article.url,
        "source": article.source,
        "published_at": article.published_at.isoformat() if article.published_at else "",
        "existing_summary": article.summary[:1200],
        "allowed_categories": categories,
        "tracked_themes": themes,
    }
    client = OpenAI(api_key=settings.OPENAI_API_KEY)
    response = client.responses.create(
        model=settings.OPENAI_ANALYSIS_MODEL,
        reasoning={"effort": "low"},
        text={"format": {"type": "json_object"}},
        input=[
            {
                "role": "developer",
                "content": (
                    "You analyze news for a personal hypothesis-tracking OS. "
                    "Return only JSON with keys: summary, category, importance_score, "
                    "related_companies, why_it_matters, related_themes. "
                    "category must be one of the allowed category values. "
                    "importance_score must be an integer from 1 to 5. "
                    "Write summary and why_it_matters in Japanese."
                ),
            },
            {
                "role": "user",
                "content": "Analyze this article JSON:\n" + json.dumps(prompt, ensure_ascii=False),
            },
        ],
    )
    output_text = getattr(response, "output_text", "")
    if not output_text:
        raise RuntimeError("OpenAI response did not include output_text")
    result = json.loads(output_text)
    if not isinstance(result, dict):
        raise RuntimeError("OpenAI response JSON was not an object")
    return result


def analyze_pending_articles(limit=30):
    articles = Article.objects.filter(analyzed_at__isnull=True).order_by("-created_at")[:limit]
    return analyze_articles(articles)


def link_recommended_themes(article: Article, min_score=5, max_links=2):
    created_links = []
    recommendations = recommend_themes_for_article(article, limit=max_links)
    for recommendation in recommendations:
        if recommendation["score"] < min_score:
            continue
        link, was_created = ThemeLink.objects.get_or_create(
            article=article,
            theme=recommendation["theme"],
            defaults={
                "relevance_score": min(recommendation["score"], 5),
                "note": ", ".join(recommendation["reasons"])[:240],
            },
        )
        if was_created:
            created_links.append(link)
    return created_links


def link_pending_theme_recommendations(limit=30, min_score=5):
    articles = Article.objects.filter(theme_links__isnull=True).order_by("-importance_score", "-created_at")[:limit]
    created_links = []
    for article in articles:
        created_links.extend(link_recommended_themes(article, min_score=min_score))
    return created_links


def _guess_category(text):
    category_keywords = {
        Category.AI: ["ai", "人工知能", "生成ai", "推論", "llm", "claude", "openai"],
        Category.SEMICONDUCTOR: ["半導体", "tsmc", "nvidia", "チップ", "gpu", "製造"],
        Category.DEFENSE: ["防衛", "安全保障", "軍事", "ミサイル"],
        Category.ENERGY: ["電力", "エネルギー", "原発", "再エネ", "送電"],
        Category.ECONOMY: ["経済", "金利", "円安", "円高", "賃上げ", "インフレ"],
        Category.POLITICS: ["政府", "選挙", "政策", "議会", "米中"],
        Category.GAME: ["ゲーム", "任天堂", "sony", "playstation"],
        Category.VR_AR: ["vr", "ar", "xr", "vision pro"],
        Category.TRAVEL: ["旅行", "観光", "ホテル", "航空"],
        Category.AV: ["テレビ", "家電", "av", "オーディオ"],
    }
    for category, keywords in category_keywords.items():
        matched = [keyword for keyword in keywords if keyword in text]
        if matched:
            return category, "カテゴリ語: " + ", ".join(matched[:3])
    return Category.OTHER, "明確なカテゴリ語は未検出"


def _extract_related_companies(article):
    text = " ".join([article.title, article.summary]).lower()
    candidates = set()

    known_companies = [
        "Apple",
        "AMD",
        "Anthropic",
        "Arm",
        "ASML",
        "Google",
        "Intel",
        "Meta",
        "Microsoft",
        "NVIDIA",
        "OpenAI",
        "Qualcomm",
        "Samsung",
        "Sony",
        "TSMC",
    ]
    for company in known_companies:
        if company.lower() in text:
            candidates.add(company)

    for theme in Theme.objects.exclude(related_companies=""):
        for company in [item.strip() for item in theme.related_companies.split(",") if item.strip()]:
            if company.lower() in text:
                candidates.add(company)

    return sorted(candidates)[:8]


def _guess_importance_score(text, companies):
    score = 3
    if companies:
        score += 1
    high_impact_terms = ["規制", "提携", "買収", "決算", "投資", "量産", "政府", "急増", "撤退"]
    if any(term in text for term in high_impact_terms):
        score += 1
    return min(score, 5)


def _build_why_it_matters(article, category_reason, companies):
    parts = [category_reason]
    if companies:
        parts.append("関連企業: " + ", ".join(companies))
    parts.append("追跡テーマとの紐づけや仮説更新の判断材料になります。")
    return " / ".join(parts)


def _clean_text(value):
    return str(value or "").strip()


def _valid_category(value):
    allowed = {choice[0] for choice in Category.choices}
    return value if value in allowed else Category.OTHER


def _valid_importance_score(value):
    try:
        return min(max(int(value), 1), 5)
    except (TypeError, ValueError):
        return 3


def _valid_string_list(value):
    if isinstance(value, str):
        value = [item.strip() for item in value.split(",")]
    if not isinstance(value, list):
        return []
    return [_clean_text(item)[:80] for item in value if _clean_text(item)][:8]


def _category_matches_theme(category, theme):
    category_terms = {
        "politics": ["政治", "米中", "政府"],
        "economy": ["経済", "円安", "円高", "賃上げ", "需要"],
        "ai": ["ai", "AI", "人工知能", "推論"],
        "semiconductor": ["半導体", "製造", "チップ"],
        "defense": ["防衛", "安全保障"],
        "energy": ["電力", "エネルギー"],
        "game": ["ゲーム"],
        "vr_ar": ["vr", "ar", "VR", "AR"],
        "travel": ["旅行", "観光"],
        "av": ["AV", "家電", "テレビ"],
    }
    haystack = " ".join([theme.name, theme.description, theme.current_hypothesis]).lower()
    return any(term.lower() in haystack for term in category_terms.get(category, []))
