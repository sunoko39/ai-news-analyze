# AI News OS

Djangoで作る個人用ニュース・仮説データベースです。ニュースを読むだけではなく、テーマごとの仮説を残してあとから検証することを目的にします。

## プロジェクト場所

WSL側の正パス:

```bash
/home/hiroshi-sunohara/projects/ai-news-os
```

Windows側から見る場合:

```text
\\wsl.localhost\Ubuntu\home\hiroshi-sunohara\projects\ai-news-os
```

## 起動方法

WSL Ubuntuで実行します。

```bash
cd /home/hiroshi-sunohara/projects/ai-news-os
source .venv/bin/activate
python manage.py runserver 0.0.0.0:8010
```

ブラウザで開くURL:

```text
http://localhost:8010
```

現在は `8000` ではなく `8010` を使います。ほかのローカルアプリとの競合を避けるためです。

## 停止方法

通常は起動中のターミナルで `Ctrl+C` です。

バックグラウンドで残っている場合:

```bash
cd /home/hiroshi-sunohara/projects/ai-news-os
kill $(cat server.pid)
```

またはDjango開発サーバーをまとめて止めます。

```bash
pkill -f "manage.py runserver"
```

## 管理画面

URL:

```text
http://localhost:8010/admin/
```

## パスワード・ユーザー設定

現時点では管理ユーザーは未作成です。

つまり、まだ管理画面ログイン用のユーザー名・パスワードは設定していません。

管理ユーザーを作る場合:

```bash
cd /home/hiroshi-sunohara/projects/ai-news-os
source .venv/bin/activate
python manage.py createsuperuser
```

既存ユーザーのパスワードを変更する場合:

```bash
python manage.py changepassword <username>
```

セキュリティ上、READMEには実パスワードを書かない運用にします。必要ならパスワード管理ツール側に保存します。

## DB

現在はSQLiteです。

```text
/home/hiroshi-sunohara/projects/ai-news-os/db.sqlite3
```

DBに主に残るもの:

- Article: 記事
- FeedSource: RSSソース
- Theme: 追跡テーマ
- ThemeLink: 記事とテーマの紐づけ
- HypothesisLog: 仮説履歴

## 初期テーマ投入

初期テーマ10件を入れるコマンドです。すでに投入済みの場合は重複作成されません。

```bash
python manage.py seed_themes
```

## RSS取り込み

RSSを1つ取り込む場合:

```bash
python manage.py import_rss "https://example.com/feed.xml" --source "Source Name"
```

登録済みの有効RSSをまとめて取り込む場合:

```bash
python manage.py import_rss --all
```

新規記事は取り込み後にローカル分析されます。分析を止めたい場合:

```bash
python manage.py import_rss --all --no-analyze
```

画面からも `/feeds/` でRSSソース登録・取得ができます。

## 記事分析とテーマ紐づけ

OpenAI APIを使う場合は `.env` に以下を設定します。

```bash
OPENAI_API_KEY=<your-api-key>
OPENAI_ANALYSIS_MODEL=gpt-5.5
OPENAI_ANALYSIS_ENABLED=True
```

`OPENAI_API_KEY` が未設定の場合やAPI分析に失敗した場合は、ローカルルール分析へフォールバックします。

未分析の記事をまとめて分析する場合:

```bash
python manage.py analyze_articles
```

未紐づけ記事に対して、高確度の候補テーマをまとめて紐づける場合:

```bash
python manage.py link_theme_recommendations
```

画面では `/` の「今日の処理キュー」から、未分析の一括分析と高確度候補の一括紐づけができます。

## 主な画面

- `/` Today: 記事の手動追加と最近の記事
- `/feeds/` Feeds: RSSソース登録・取得
- `/articles/<id>/` Article Detail: 記事詳細とテーマ紐づけ
- `/themes/` Themes: テーマと仮説の管理
- `/themes/<id>/` Theme Detail: 仮説ログと関連ニュース
- `/weekly-review/` Weekly Review: 直近7日の振り返り入口
- `/admin/` Django管理画面

## 動作確認

```bash
python manage.py check
```

主要画面の確認:

```bash
curl -I http://127.0.0.1:8010/
curl -I http://127.0.0.1:8010/feeds/
curl -I http://127.0.0.1:8010/themes/
```
