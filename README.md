# ShareScope

ブラウザ・OS・検索エンジン・SNS・端末メーカー・端末（PC／スマホ）の
利用率ランキング。日本と世界、PCとスマホで比べられます。

- 本番: https://daigorou-addon.github.io/sharescope/
- データ出典: [StatCounter Global Stats](https://gs.statcounter.com/)
  （[CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/deed.ja)）
- 本リポジトリのデータ（`data/latest.json`）も CC BY-SA 3.0 です。
- ShareScope は個人運営のサイトで、StatCounter とは関係ありません。

## 仕組み

- `scripts/update.py` が StatCounter の CSV ダウンロードを取得して
  `data/latest.json` を作ります（APIキー不要、1回あたり小さなCSVを約44件）。
- 月間ランキング（前月の確定分、前月比・順位変動つき）が中心です。
  日次は速報扱いで、後から修正されることがあります。
- 更新は GitHub Actions（`update.yml`）で毎日12:37（日本時間）頃。
  時計役（Cloudflare Worker `github-cron-trigger`）から起こされ、
  GitHub側の定期実行は保険です。
- 画面は GitHub Pages の静的ページ＋生成JSONだけです。6言語対応
  （日本語・英語・韓国語・簡体中文・繁體中文・スペイン語）。

## 注意

- 利用率はページビューの割合で、人数や台数の割合ではありません。
- 端末の「スマホ」にはタブレットも含まれます。
- 端末メーカーの「不明（主にPC）」は、メーカーが判定できない分で、主にPCです
  （StatCounterの「Unknown」。PCだけでは99.99%）。
- SNSの「X(Twitter)」はStatCounterでは「Twitter」と表記されています。
  取得時に `scripts/update.py` で読み替えています。
- ブラウザのバージョン別は扱いません。

---

# ShareScope (English)

Usage share rankings for browsers, OS, search engines, social media, device
vendors and devices (PC / mobile), split by Japan vs
worldwide and PC vs mobile.

- Site: https://daigorou-addon.github.io/sharescope/
- Data source: [StatCounter Global Stats](https://gs.statcounter.com/)
  ([CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/))
- The data in this repository (`data/latest.json`) is also CC BY-SA 3.0.
- ShareScope is personally run and is not affiliated with StatCounter.
