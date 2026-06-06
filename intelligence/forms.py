from django import forms

from .models import Article, FeedSource, HypothesisLog, Theme, ThemeLink


class ArticleForm(forms.ModelForm):
    class Meta:
        model = Article
        fields = ["title", "url", "source", "published_at", "summary", "category", "importance_score"]
        widgets = {
            "published_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "summary": forms.Textarea(attrs={"rows": 3}),
        }


class FeedSourceForm(forms.ModelForm):
    class Meta:
        model = FeedSource
        fields = ["name", "url", "category_hint", "enabled"]


class ThemeForm(forms.ModelForm):
    class Meta:
        model = Theme
        fields = ["name", "description", "current_hypothesis", "related_companies", "confidence", "review_due_at"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
            "current_hypothesis": forms.Textarea(attrs={"rows": 4}),
            "review_due_at": forms.DateInput(attrs={"type": "date"}),
        }


class ThemeLinkForm(forms.ModelForm):
    class Meta:
        model = ThemeLink
        fields = ["theme", "relevance_score", "note"]


class HypothesisLogForm(forms.ModelForm):
    class Meta:
        model = HypothesisLog
        fields = ["hypothesis", "confidence", "review_due_at", "result_note"]
        widgets = {
            "hypothesis": forms.Textarea(attrs={"rows": 4}),
            "review_due_at": forms.DateInput(attrs={"type": "date"}),
            "result_note": forms.Textarea(attrs={"rows": 3}),
        }
