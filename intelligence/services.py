import datetime as dt

import feedparser
from django.utils import timezone

from .models import Article, FeedSource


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
