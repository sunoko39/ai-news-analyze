from django.urls import path

from . import views

urlpatterns = [
    path("", views.today, name="today"),
    path("articles/<int:article_id>/", views.article_detail, name="article_detail"),
    path("feeds/", views.feeds, name="feeds"),
    path("themes/", views.themes, name="themes"),
    path("themes/<int:theme_id>/", views.theme_detail, name="theme_detail"),
    path("weekly-review/", views.weekly_review, name="weekly_review"),
]
