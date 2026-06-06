from django.db import models
from django.utils import timezone


class Category(models.TextChoices):
    POLITICS = "politics", "政治"
    ECONOMY = "economy", "経済"
    AI = "ai", "AI"
    SEMICONDUCTOR = "semiconductor", "半導体"
    DEFENSE = "defense", "防衛"
    ENERGY = "energy", "エネルギー"
    GAME = "game", "ゲーム"
    VR_AR = "vr_ar", "VR/AR"
    TRAVEL = "travel", "旅行"
    AV = "av", "AV/家電"
    OTHER = "other", "その他"


class FeedSource(models.Model):
    name = models.CharField(max_length=120, unique=True)
    url = models.URLField(unique=True)
    category_hint = models.CharField(max_length=40, choices=Category.choices, default=Category.OTHER)
    enabled = models.BooleanField(default=True)
    last_fetched_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Article(models.Model):
    title = models.CharField(max_length=300)
    url = models.URLField(unique=True)
    source = models.CharField(max_length=120, blank=True)
    source_feed = models.ForeignKey(FeedSource, null=True, blank=True, on_delete=models.SET_NULL, related_name="articles")
    published_at = models.DateTimeField(null=True, blank=True)
    summary = models.TextField(blank=True)
    category = models.CharField(max_length=40, choices=Category.choices, default=Category.OTHER)
    importance_score = models.PositiveSmallIntegerField(default=3)
    related_companies = models.CharField(max_length=300, blank=True)
    why_it_matters = models.TextField(blank=True)
    analyzed_at = models.DateTimeField(null=True, blank=True)
    analysis_provider = models.CharField(max_length=40, default="local")
    analysis_model = models.CharField(max_length=80, blank=True)
    analysis_error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-published_at", "-created_at"]

    def __str__(self):
        return self.title


class Theme(models.Model):
    name = models.CharField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    current_hypothesis = models.TextField(blank=True)
    related_companies = models.CharField(max_length=300, blank=True)
    confidence = models.PositiveSmallIntegerField(default=30)
    status = models.CharField(max_length=40, default="active")
    review_due_at = models.DateField(null=True, blank=True)
    articles = models.ManyToManyField(Article, through="ThemeLink", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class ThemeLink(models.Model):
    article = models.ForeignKey(Article, on_delete=models.CASCADE, related_name="theme_links")
    theme = models.ForeignKey(Theme, on_delete=models.CASCADE, related_name="theme_links")
    relevance_score = models.PositiveSmallIntegerField(default=3)
    note = models.CharField(max_length=240, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("article", "theme")]
        ordering = ["theme__name"]

    def __str__(self):
        return f"{self.article} -> {self.theme}"


class HypothesisLog(models.Model):
    theme = models.ForeignKey(Theme, on_delete=models.CASCADE, related_name="hypothesis_logs")
    hypothesis = models.TextField()
    confidence = models.PositiveSmallIntegerField(default=30)
    review_due_at = models.DateField(null=True, blank=True)
    result_note = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.theme.name}: {self.confidence}%"
