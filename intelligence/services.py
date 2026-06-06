import datetime as dt
import re

import feedparser
from django.utils import timezone

from .models import Article, FeedSource, Theme


def parsed_time_to_datetime(parsed_time):
    if not parsed_time:
        return None
    return timezone.make_aware(dt.datetime(*parsed_time[:6]), dt.timezone.utc)


def import_feed_source(source: FeedSource, limit=30):
    parsed = feedparser.parse(source.url)
    created = 0
    skipped = 0

    for entry in parsed.entries[:limit]:
        title = getattr(entry, "title", "").strip()
        url = getattr(entry, "link", "").strip()
        if not title or not url:
            skipped += 1
            continue

        published_at = parsed_time_to_datetime(getattr(entry, "published_parsed", None))
        summary = getattr(entry, "summary", "") or getattr(entry, "description", "") or ""
        _, was_created = Article.objects.get_or_create(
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
        else:
            skipped += 1

    source.last_fetched_at = timezone.now()
    source.save(update_fields=["last_fetched_at", "updated_at"])
    return {"created": created, "skipped": skipped, "feed_title": parsed.feed.get("title", source.name)}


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
