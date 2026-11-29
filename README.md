# 名取のお買い物（チラシ＆買い物リスト PWA）

宮城県名取市・岩沼市の地元店舗の最新チラシを自動取得して一覧表示し、店舗別の買い物リストを管理できる個人用 Web アプリ（PWA）です。  
有料 API や API キーを一切使わず、**GitHub Pages + GitHub Actions** の無料枠だけで運用できます。

## 主な機能

- **最新チラシ一覧**
  - `data/sales.json` を読み込み、店舗ごとにチラシのタイトル・掲載期間・サムネイル（または PDF バッジ）・画像/PDF リンク・参照元リンクを表示します。
  - 掲載期間が終了したチラシは自動で薄く表示されます。
- **店舗別買い物リスト（localStorage 保存）**
  - 以下の店舗ごとに品目をグループ表示し、タップで購入済みにチェックオフできます。
    - ヨークベニマル名取愛島店
    - ドラッグストアモリ名取愛島店
    - フレスコキクチ岩沼西店
    - フレスコキクチ岩沼東店
    - トライアル名取店
    - 伊藤チェーン
    - その他
  - 各品目に単価（任意）を設定でき、全体の概算合計と未購入分の概算合計をリアルタイム計算します。
- **スマホ片手操作・PWA 対応**
  - 深い森の緑（`#1F3D36`）を基調とした和モダン・ミニマルデザイン。
  - 下部固定タブバーと大きめのタップ領域（48px 以上）で片手操作しやすく、スマホのホーム画面に追加してアプリのように使えます。

## チラシ自動取得の対象店舗

| 店舗名 | チラシ自動取得 | 備考 |
| --- | :---: | --- |
| ヨークベニマル名取愛島店 | 対応 | くふうトクバイ店舗ページ（ID: `192752`）から取得 |
| ドラッグストアモリ名取愛島店 | 対応 | くふうトクバイ名取市チラシ一覧から店舗を特定して取得 |
| フレスコキクチ岩沼西店 | 対応 | くふうトクバイ店舗ページ（ID: `14075`）を確認し、未掲載時は公式 WEB チラシ（`fresco-k.com`）から PDF チラシを取得 |
| フレスコキクチ岩沼東店 | 対応 | くふうトクバイ岩沼市チラシ一覧を確認し、未掲載時は公式 WEB チラシ（`fresco-k.com`）から PDF チラシを取得 |
| トライアル名取店 | 未対応 | 買い物リストの店舗グループとして利用可能 |
| 伊藤チェーン | 未対応 | 買い物リストの店舗グループとして利用可能 |

※ 現時点ではくふうトクバイ上にフレスコキクチ岩沼西店（外部誘導ダミー表示のみ）・岩沼東店（未掲載）の実チラシがないため、両店はフレスコキクチ公式 WEB チラシページから実 PDF チラシを自動取得しています。  
※ 対象サイトの HTML 構造変更等により取得に失敗した場合は、既存の `data/sales.json` を壊さずエラー終了します。

## ディレクトリ構成

```text
.
├── index.html                  # PWA メインHTML
├── style.css                   # 和モダン・ミニマルスタイルシート
├── app.js                      # チラシ表示・買い物リスト・概算合計ロジック
├── manifest.webmanifest        # PWA マニフェスト
├── sw.js                       # 簡易 Service Worker（オフラインキャッシュ）
├── icons/
│   ├── icon.svg                # アプリアイコン（SVG）
│   ├── icon-192.png            # アプリアイコン（192x192）
│   └── icon-512.png            # アプリアイコン（512x512）
├── data/
│   └── sales.json              # 自動取得された最新チラシデータ
├── scripts/
│   └── fetch_flyers.py         # くふうトクバイ・店舗公式サイトからチラシを取得する Python スクリプト
├── .github/
│   └── workflows/
│       └── update.yml          # 月・水・土 6:30(JST) に自動更新する GitHub Actions
└── README.md
```

## ローカルでの実行方法

### 1. チラシ取得スクリプトの実行

Python 3.10 以上があれば、**追加パッケージのインストール不要**（標準ライブラリのみ）で実行できます。

```bash
python3 scripts/fetch_flyers.py
```

成功すると `data/sales.json` が最新のチラシ情報で更新されます。

### 2. ローカルで画面を確認する

`fetch()` で `data/sales.json` を読み込むため、簡易 HTTP サーバー経由で開いてください。

```bash
python3 -m http.server 8000
```

ブラウザで `http://localhost:8000/` を開くと動作確認できます。

## GitHub Pages で無料公開する手順

### 1. GitHub にリポジトリを作成して push する

1. GitHub にログインし、新しいリポジトリを作成します（例：`natori-shopping-list`）。  
   ※ 無料プランで GitHub Pages を使う場合は、リポジトリの公開設定を **Public** にしてください。
2. このディレクトリで以下を実行し、GitHub へ push します（`<ユーザー名>` はご自身の GitHub ID に置き換えてください）。

```bash
git init -b main
git add .
git commit -m "feat: 名取のお買い物PWAを新規作成"
git remote add origin https://github.com/<ユーザー名>/natori-shopping-list.git
git push -u origin main
```

### 2. GitHub Pages を有効化する

1. GitHub のリポジトリページで **Settings** → 左メニューの **Pages** を開きます。
2. **Build and deployment** の **Source** で **Deploy from a branch** を選択します。
3. **Branch** に `main`、フォルダに `/ (root)` を選び、**Save** を押します。
4. 1〜2 分ほど待つと、ページ上部に公開 URL が表示されます。  
   `https://<ユーザー名>.github.io/natori-shopping-list/`

### 3. 自動更新（GitHub Actions）の確認

- `.github/workflows/update.yml` により、**毎週 月・水・土の朝 6:30（JST）** に自動でチラシが取得され、差分があれば `data/sales.json` がコミット＆プッシュされます。
- 今すぐ手動で更新したい場合は、リポジトリの **Actions** タブ → **チラシデータ自動更新** → **Run workflow** をクリックして実行できます。
- もし Actions 実行時に権限エラーが出る場合は、**Settings** → **Actions** → **General** の **Workflow permissions** が `Read and write permissions` になっているか確認してください（ワークフロー側にも `permissions: contents: write` を設定済みです）。

### 4. スマホのホーム画面に追加する（PWA）

- **iPhone（Safari）**：公開 URL を開き、共有ボタン（↑）→「ホーム画面に追加」をタップ。
- **Android（Chrome）**：公開 URL を開き、右上メニュー（︙）→「アプリをインストール」または「ホーム画面に追加」をタップ。
