#!/usr/bin/env python3
"""宮城県名取市・岩沼市の対象店舗のチラシ情報を自動取得し data/sales.json に保存するスクリプト。

標準ライブラリのみで動作するため、追加パッケージのインストール不要で実行できる。
"""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import re
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

BASE_URL = "https://tokubai.co.jp"
YORK_BENIMARU_STORE_NAME = "ヨークベニマル名取愛島店"
YORK_BENIMARU_URL = f"{BASE_URL}/{urllib.parse.quote('ヨークベニマル')}/192752/"

DRUGSTORE_MORI_STORE_NAME = "ドラッグストアモリ名取愛島店"
NATORI_LEAFLET_LIST_URL = (
    f"{BASE_URL}/prefectures/4/cities/{urllib.parse.quote('名取市')}/leaflet"
)

FRESCO_IWANUMA_NISHI_STORE_NAME = "フレスコキクチ岩沼西店"
FRESCO_IWANUMA_NISHI_TOKUBAI_URL = f"{BASE_URL}/{urllib.parse.quote('フレスコキクチ')}/14075/"
FRESCO_IWANUMA_HIGASHI_STORE_NAME = "フレスコキクチ岩沼東店"
IWANUMA_LEAFLET_LIST_URL = (
    f"{BASE_URL}/prefectures/4/cities/{urllib.parse.quote('岩沼市')}/leaflet"
)
FRESCO_OFFICIAL_FLYER_URL = "https://fresco-k.com/flyer.html"

REQUEST_INTERVAL_SECONDS = 1.5
REQUEST_TIMEOUT_SECONDS = 20
MAX_CITY_LIST_PAGES = 5

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ja,en-US;q=0.9,en;q=0.8",
}

JST = dt.timezone(dt.timedelta(hours=9))
_last_request_ts = 0.0


class FetchError(RuntimeError):
    """チラシ取得・解析時のエラー。"""


def fetch_html(url: str) -> str:
    """低頻度・通常ブラウザ相当のUAでHTMLを取得する。"""
    global _last_request_ts
    elapsed = time.monotonic() - _last_request_ts
    if _last_request_ts > 0 and elapsed < REQUEST_INTERVAL_SECONDS:
        time.sleep(REQUEST_INTERVAL_SECONDS - elapsed)

    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT_SECONDS) as resp:
            _last_request_ts = time.monotonic()
            charset = resp.headers.get_content_charset() or "utf-8"
            return resp.read().decode(charset, errors="replace")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise FetchError(f"ページ取得に失敗しました ({url}): {exc}") from exc


def to_absolute_url(href: str, strip_query: bool = False) -> str:
    """相対URLを絶対URLに変換する。必要に応じてクエリ文字列を除去する。"""
    joined = urllib.parse.urljoin(BASE_URL, html.unescape(href))
    parsed = urllib.parse.urlsplit(joined)
    # パス部に未エンコードの日本語が含まれる場合も安全に正規化する
    encoded_path = urllib.parse.quote(urllib.parse.unquote(parsed.path), safe="/:@!$&'()*+,;=-._~")
    query = "" if strip_query else parsed.query
    return urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, encoded_path, query, ""))


def strip_tags(raw: str) -> str:
    """HTMLタグを除去し、空白を正規化する。"""
    text = re.sub(r"<[^>]+>", "", raw)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def parse_period(text: str, today: dt.date) -> dict[str, str]:
    """トクバイや公式チラシの期間表記（例: '2026年11月27日〜30日まで', '11月27日(金)から11月30日(月)まで'）を解析する。"""
    cleaned = text.strip()
    dow = r"(?:\s*[（(][月火水木金土日][）)])?"
    sep = r"\s*(?:[〜～~\-]|から)\s*"

    def infer_year(month: int) -> int:
        if month == 12 and today.month == 1:
            return today.year - 1
        if month == 1 and today.month == 12:
            return today.year + 1
        return today.year

    # パターン1: YYYY年M月D日 〜 YYYY年M月D日
    m = re.search(
        rf"(\d{{4}})年(\d{{1,2}})月(\d{{1,2}})日{dow}{sep}(\d{{4}})年(\d{{1,2}})月(\d{{1,2}})日",
        cleaned,
    )
    if m:
        start = dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        end = dt.date(int(m.group(4)), int(m.group(5)), int(m.group(6)))
        return {"from": start.isoformat(), "to": end.isoformat()}

    # パターン2: YYYY年M月D日 〜 M月D日
    m = re.search(
        rf"(\d{{4}})年(\d{{1,2}})月(\d{{1,2}})日{dow}{sep}(\d{{1,2}})月(\d{{1,2}})日",
        cleaned,
    )
    if m:
        y1, m1, d1 = int(m.group(1)), int(m.group(2)), int(m.group(3))
        m2, d2 = int(m.group(4)), int(m.group(5))
        y2 = y1 + 1 if (m2, d2) < (m1, d1) else y1
        return {
            "from": dt.date(y1, m1, d1).isoformat(),
            "to": dt.date(y2, m2, d2).isoformat(),
        }

    # パターン3: YYYY年M月D日 〜 D日
    m = re.search(
        rf"(\d{{4}})年(\d{{1,2}})月(\d{{1,2}})日{dow}{sep}(\d{{1,2}})日",
        cleaned,
    )
    if m:
        y1, m1, d1 = int(m.group(1)), int(m.group(2)), int(m.group(3))
        d2 = int(m.group(4))
        start = dt.date(y1, m1, d1)
        if d2 >= d1:
            end = dt.date(y1, m1, d2)
        else:
            # 翌月に跨ぐケース
            next_month_y = y1 + (1 if m1 == 12 else 0)
            next_month_m = 1 if m1 == 12 else m1 + 1
            end = dt.date(next_month_y, next_month_m, d2)
        return {"from": start.isoformat(), "to": end.isoformat()}

    # パターン4: YYYY年M月D日限り / 単日表記
    m = re.search(r"(\d{4})年(\d{1,2})月(\d{1,2})日", cleaned)
    if m:
        day = dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        return {"from": day.isoformat(), "to": day.isoformat()}

    # パターン5: 年省略 M月D日〜M月D日 / M月D日(金)からM月D日(月)まで
    m = re.search(
        rf"(\d{{1,2}})月(\d{{1,2}})日{dow}{sep}(\d{{1,2}})月(\d{{1,2}})日",
        cleaned,
    )
    if m:
        m1, d1, m2, d2 = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))
        y1 = infer_year(m1)
        y2 = y1 + 1 if (m2, d2) < (m1, d1) else y1
        return {
            "from": dt.date(y1, m1, d1).isoformat(),
            "to": dt.date(y2, m2, d2).isoformat(),
        }

    # パターン6: 年省略 M月D日〜D日
    m = re.search(
        rf"(\d{{1,2}})月(\d{{1,2}})日{dow}{sep}(\d{{1,2}})日",
        cleaned,
    )
    if m:
        m1, d1, d2 = int(m.group(1)), int(m.group(2)), int(m.group(3))
        y1 = infer_year(m1)
        start = dt.date(y1, m1, d1)
        if d2 >= d1:
            end = dt.date(y1, m1, d2)
        else:
            next_month_y = y1 + (1 if m1 == 12 else 0)
            next_month_m = 1 if m1 == 12 else m1 + 1
            end = dt.date(next_month_y, next_month_m, d2)
        return {"from": start.isoformat(), "to": end.isoformat()}

    # パターン7: 年省略 M月D日
    m = re.search(r"(\d{1,2})月(\d{1,2})日", cleaned)
    if m:
        m1, d1 = int(m.group(1)), int(m.group(2))
        day = dt.date(infer_year(m1), m1, d1)
        return {"from": day.isoformat(), "to": day.isoformat()}

    # フォールバック（期間が取得できない場合）
    return {"from": "", "to": ""}


def parse_leaflet_page(store_name: str, page_html: str, page_url: str, today: dt.date) -> list[dict[str, Any]]:
    """トクバイのチラシ詳細ページから、その店舗の全チラシ情報を抽出する。"""
    m_state = re.search(r"data-view-state='([^']+)'", page_html)
    if not m_state:
        m_state = re.search(r'data-view-state="([^"]+)"', page_html)
    if not m_state:
        raise FetchError(f"{store_name}: チラシページから data-view-state を抽出できませんでした ({page_url})")

    try:
        view_state = json.loads(html.unescape(m_state.group(1)))
    except json.JSONDecodeError as exc:
        raise FetchError(f"{store_name}: data-view-state のJSON解析に失敗しました: {exc}") from exc

    # 下部ナビゲーションから各チラシIDのタイトル・期間テキストを補完マップとして収集
    nav_meta: dict[str, dict[str, str]] = {}
    for block in re.finditer(
        r'<a\s+[^>]*class="[^"]*other_leaflet_link[^"]*"[^>]*data-leaflet-id="(\d+)"[^>]*>(.*?)</a>',
        page_html,
        re.S,
    ):
        leaflet_id = block.group(1)
        inner = block.group(2)
        m_title = re.search(r"class=['\"]container_title['\"][^>]*>(.*?)</div>", inner, re.S)
        m_desc = re.search(r"class=['\"]container_description['\"][^>]*>(.*?)</div>", inner, re.S)
        nav_meta[leaflet_id] = {
            "title": strip_tags(m_title.group(1)) if m_title else "",
            "description": strip_tags(m_desc.group(1)) if m_desc else "",
        }

    raw_leaflets = view_state.get("leaflets")
    if not raw_leaflets and view_state.get("current_leaflet"):
        raw_leaflets = [view_state["current_leaflet"]]
    if not isinstance(raw_leaflets, list):
        raise FetchError(f"{store_name}: チラシ配列が見つかりませんでした")

    flyers: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for lf in raw_leaflets:
        leaflet_id = str(lf.get("id", ""))
        if leaflet_id and leaflet_id in seen_ids:
            continue
        if leaflet_id:
            seen_ids.add(leaflet_id)

        image_url = (lf.get("high_resolution_image_url") or "").strip()
        if not image_url:
            continue

        alt = (lf.get("alt") or "").strip()
        meta = nav_meta.get(leaflet_id, {})
        title = meta.get("title") or alt or f"{store_name}のチラシ"
        period_source = meta.get("description") or alt
        period = parse_period(period_source, today)

        raw_url = lf.get("url") or page_url
        source_url = to_absolute_url(raw_url, strip_query=True)

        flyers.append(
            {
                "store": store_name,
                "title": title,
                "period": period,
                "imageUrl": image_url,
                "sourceUrl": source_url,
            }
        )

    return flyers


def find_first_leaflet_url(shop_html: str) -> str | None:
    """店舗トップページのHTMLから最初のチラシ詳細ページURLを探す。"""
    # チラシセクション内を優先して探す
    m_sec = re.search(r"<section[^>]*id=['\"]leaflet['\"].*?</section>", shop_html, re.S)
    search_target = m_sec.group(0) if m_sec else shop_html

    m_href = re.search(r'href="([^"]*/leaflets/\d+[^"]*)"', search_target)
    if not m_href:
        m_href = re.search(r"href='([^']*/leaflets/\d+[^']*)'", search_target)
    if not m_href:
        return None
    return to_absolute_url(m_href.group(1), strip_query=True)


def fetch_york_benimaru(today: dt.date) -> list[dict[str, Any]]:
    """ヨークベニマル名取愛島店（店舗ID: 192752）のチラシを取得する。"""
    shop_html = fetch_html(YORK_BENIMARU_URL)
    leaflet_url = find_first_leaflet_url(shop_html)
    if not leaflet_url:
        # 掲載中チラシがない場合
        return []
    leaflet_html = fetch_html(leaflet_url)
    return parse_leaflet_page(YORK_BENIMARU_STORE_NAME, leaflet_html, leaflet_url, today)


def find_mori_urls_in_city_page(city_html: str) -> tuple[str | None, str | None]:
    """名取市のチラシ一覧HTMLからドラッグストアモリ名取愛島店の店舗URLとチラシURLを探す。"""
    cards = re.split(r"<div\s+class=['\"]shop_leaflet_index_card_wrapper['\"]>", city_html)
    for card in cards[1:]:
        m_name = re.search(r"class=['\"]name_text['\"]>(.*?)</div>", card, re.S)
        if not m_name:
            continue
        name = re.sub(r"\s+", "", strip_tags(m_name.group(1)))
        if "ドラッグストアモリ" in name and "名取愛島" in name:
            m_shop = re.search(r'class="shop_leaflet_index_card_header[^"]*"\s+href="([^"]+)"', card)
            shop_url = to_absolute_url(m_shop.group(1), strip_query=True) if m_shop else None
            m_leaf = re.search(r'href="([^"]*/leaflets/\d+[^"]*)"', card)
            leaf_url = to_absolute_url(m_leaf.group(1), strip_query=True) if m_leaf else None
            return shop_url, leaf_url
    return None, None


def fetch_drugstore_mori(today: dt.date) -> list[dict[str, Any]]:
    """名取市のチラシ一覧からドラッグストアモリ名取愛島店を特定してチラシを取得する。"""
    shop_url: str | None = None
    leaflet_url: str | None = None

    for page in range(1, MAX_CITY_LIST_PAGES + 1):
        url = NATORI_LEAFLET_LIST_URL if page == 1 else f"{NATORI_LEAFLET_LIST_URL}?page={page}"
        city_html = fetch_html(url)
        shop_url, leaflet_url = find_mori_urls_in_city_page(city_html)
        if shop_url or leaflet_url:
            break
        if f"page={page + 1}" not in city_html:
            break

    if not leaflet_url and shop_url:
        shop_html = fetch_html(shop_url)
        leaflet_url = find_first_leaflet_url(shop_html)

    if not shop_url and not leaflet_url:
        raise FetchError(
            f"{DRUGSTORE_MORI_STORE_NAME}: 名取市のチラシ一覧 ({NATORI_LEAFLET_LIST_URL}) から店舗を特定できませんでした"
        )

    if not leaflet_url:
        return []

    leaflet_html = fetch_html(leaflet_url)
    return parse_leaflet_page(DRUGSTORE_MORI_STORE_NAME, leaflet_html, leaflet_url, today)


def find_store_urls_in_city_page(
    city_html: str,
    keywords: tuple[str, ...],
) -> tuple[str | None, str | None]:
    """市区町村のチラシ一覧HTMLから指定キーワードを全て含む店舗URLとチラシURLを探す。"""
    cards = re.split(r"<div\s+class=['\"]shop_leaflet_index_card_wrapper['\"]>", city_html)
    for card in cards[1:]:
        m_name = re.search(r"class=['\"]name_text['\"]>(.*?)</div>", card, re.S)
        if not m_name:
            continue
        name = re.sub(r"\s+", "", strip_tags(m_name.group(1)))
        if all(kw in name for kw in keywords):
            m_shop = re.search(r'class="shop_leaflet_index_card_header[^"]*"\s+href="([^"]+)"', card)
            shop_url = to_absolute_url(m_shop.group(1), strip_query=True) if m_shop else None
            m_leaf = re.search(r'href="([^"]*/leaflets/\d+[^"]*)"', card)
            leaf_url = to_absolute_url(m_leaf.group(1), strip_query=True) if m_leaf else None
            return shop_url, leaf_url
    return None, None


def try_fetch_tokubai_by_shop_url(
    store_name: str,
    shop_url: str,
    today: dt.date,
) -> list[dict[str, Any]]:
    """トクバイ店舗ページからチラシ取得を試みる。未掲載・外部誘導のみの場合は空リストを返す。"""
    shop_html = fetch_html(shop_url)
    leaflet_url = find_first_leaflet_url(shop_html)
    if not leaflet_url:
        return []
    leaflet_html = fetch_html(leaflet_url)
    return parse_leaflet_page(store_name, leaflet_html, leaflet_url, today)


def try_fetch_tokubai_by_city_list(
    store_name: str,
    city_list_url: str,
    keywords: tuple[str, ...],
    today: dt.date,
) -> list[dict[str, Any]]:
    """トクバイ市区町村チラシ一覧から対象店舗を探してチラシ取得を試みる。見つからない場合は空リストを返す。"""
    shop_url: str | None = None
    leaflet_url: str | None = None

    for page in range(1, MAX_CITY_LIST_PAGES + 1):
        url = city_list_url if page == 1 else f"{city_list_url}?page={page}"
        city_html = fetch_html(url)
        shop_url, leaflet_url = find_store_urls_in_city_page(city_html, keywords)
        if shop_url or leaflet_url:
            break
        if f"page={page + 1}" not in city_html:
            break

    if not leaflet_url and shop_url:
        shop_html = fetch_html(shop_url)
        leaflet_url = find_first_leaflet_url(shop_html)

    if not leaflet_url:
        return []

    leaflet_html = fetch_html(leaflet_url)
    return parse_leaflet_page(store_name, leaflet_html, leaflet_url, today)


def resolve_fresco_pdf_url(redirect_url: str) -> str | None:
    """フレスコキクチ公式の店舗別リダイレクトページ（r_leaflets.php）から実PDF URLを抽出する。"""
    global _last_request_ts
    elapsed = time.monotonic() - _last_request_ts
    if _last_request_ts > 0 and elapsed < REQUEST_INTERVAL_SECONDS:
        time.sleep(REQUEST_INTERVAL_SECONDS - elapsed)

    req = urllib.request.Request(redirect_url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT_SECONDS) as resp:
            _last_request_ts = time.monotonic()
            content_type = (resp.headers.get("Content-Type") or "").lower()
            if "application/pdf" in content_type:
                return resp.geturl()
            charset = resp.headers.get_content_charset() or "utf-8"
            body = resp.read().decode(charset, errors="replace")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise FetchError(f"フレスコキクチ公式チラシURL解決に失敗しました ({redirect_url}): {exc}") from exc

    m_meta = re.search(
        r'<meta[^>]*http-equiv=["\']?refresh["\']?[^>]*content=["\'][^"\']*url\s*=\s*["\']?([^"\'\s>]+)',
        body,
        re.I,
    )
    if m_meta:
        return urllib.parse.urljoin(redirect_url, html.unescape(m_meta.group(1)))

    m_link = re.search(r'<a[^>]*href=["\']([^"\']+\.pdf[^"\']*)["\']', body, re.I)
    if m_link:
        return urllib.parse.urljoin(redirect_url, html.unescape(m_link.group(1)))

    return None


def fetch_fresco_from_official(
    today: dt.date,
    store_targets: list[tuple[str, str]],
) -> dict[str, list[dict[str, Any]]]:
    """フレスコキクチ公式WEBチラシページ（fresco-k.com/flyer.html）から対象店舗のPDFチラシを取得する。"""
    flyer_html = fetch_html(FRESCO_OFFICIAL_FLYER_URL)

    m_term = re.search(r'class=["\']termDay["\'][^>]*>(.*?)</p>', flyer_html, re.S)
    term_text = strip_tags(m_term.group(1)) if m_term else ""
    period = parse_period(term_text, today) if term_text else {"from": "", "to": ""}

    # 店舗名 -> r_leaflets.php?id=... の対応表を抽出
    label_to_href: dict[str, str] = {}
    for m in re.finditer(
        r'<a\s+[^>]*class=["\'][^"\']*flyerLink[^"\']*["\'][^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>',
        flyer_html,
        re.S,
    ):
        label = re.sub(r"\s+", "", strip_tags(m.group(2)))
        if label:
            label_to_href[label] = urllib.parse.urljoin(
                FRESCO_OFFICIAL_FLYER_URL, html.unescape(m.group(1))
            )

    results: dict[str, list[dict[str, Any]]] = {}
    for store_name, official_label in store_targets:
        redirect_url = label_to_href.get(official_label)
        if not redirect_url:
            raise FetchError(
                f"{store_name}: フレスコキクチ公式WEBチラシ ({FRESCO_OFFICIAL_FLYER_URL}) に"
                f" '{official_label}' のリンクが見つかりませんでした"
            )
        pdf_url = resolve_fresco_pdf_url(redirect_url)
        if not pdf_url:
            results[store_name] = []
            continue

        title = f"WEBチラシ（{term_text}）" if term_text else f"{store_name}のWEBチラシ"
        results[store_name] = [
            {
                "store": store_name,
                "title": title,
                "period": period,
                "imageUrl": pdf_url,
                "sourceUrl": FRESCO_OFFICIAL_FLYER_URL,
            }
        ]

    return results


def fetch_fresco_iwanuma_stores(
    today: dt.date,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """フレスコキクチ岩沼西店・岩沼東店のチラシを取得する。

    まずくふうトクバイ（岩沼西店は店舗ID 14075、岩沼東店は岩沼市チラシ一覧）を確認し、
    トクバイ上に実チラシが掲載されていない場合はフレスコキクチ公式WEBチラシページから取得する。
    """
    nishi_flyers: list[dict[str, Any]] = []
    higashi_flyers: list[dict[str, Any]] = []

    try:
        nishi_flyers = try_fetch_tokubai_by_shop_url(
            FRESCO_IWANUMA_NISHI_STORE_NAME,
            FRESCO_IWANUMA_NISHI_TOKUBAI_URL,
            today,
        )
    except FetchError as exc:
        print(
            f"[WARN] {FRESCO_IWANUMA_NISHI_STORE_NAME}: トクバイ確認に失敗したため公式サイトへフォールバックします: {exc}",
            file=sys.stderr,
        )

    try:
        higashi_flyers = try_fetch_tokubai_by_city_list(
            FRESCO_IWANUMA_HIGASHI_STORE_NAME,
            IWANUMA_LEAFLET_LIST_URL,
            ("フレスコキクチ", "岩沼東"),
            today,
        )
    except FetchError as exc:
        print(
            f"[WARN] {FRESCO_IWANUMA_HIGASHI_STORE_NAME}: トクバイ確認に失敗したため公式サイトへフォールバックします: {exc}",
            file=sys.stderr,
        )

    fallback_targets: list[tuple[str, str]] = []
    if not nishi_flyers:
        fallback_targets.append((FRESCO_IWANUMA_NISHI_STORE_NAME, "岩沼西店"))
    if not higashi_flyers:
        fallback_targets.append((FRESCO_IWANUMA_HIGASHI_STORE_NAME, "岩沼東店"))

    if fallback_targets:
        official_results = fetch_fresco_from_official(today, fallback_targets)
        if not nishi_flyers:
            nishi_flyers = official_results.get(FRESCO_IWANUMA_NISHI_STORE_NAME, [])
        if not higashi_flyers:
            higashi_flyers = official_results.get(FRESCO_IWANUMA_HIGASHI_STORE_NAME, [])

    return nishi_flyers, higashi_flyers


def write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    """既存ファイルを壊さないよう一時ファイルへ書き出してからアトミックに置換する。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"

    fd, tmp_name = tempfile.mkstemp(prefix=".sales_", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as tmp_file:
            tmp_file.write(serialized)
            tmp_file.flush()
            os.fsync(tmp_file.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    output_path = repo_root / "data" / "sales.json"

    now_jst = dt.datetime.now(JST).replace(microsecond=0)
    today = now_jst.date()

    try:
        york_flyers = fetch_york_benimaru(today)
        mori_flyers = fetch_drugstore_mori(today)
        fresco_nishi_flyers, fresco_higashi_flyers = fetch_fresco_iwanuma_stores(today)
    except FetchError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"[ERROR] 予期しないエラーが発生しました: {exc}", file=sys.stderr)
        return 1

    all_flyers = york_flyers + mori_flyers + fresco_nishi_flyers + fresco_higashi_flyers
    payload = {
        "updatedAt": now_jst.isoformat(),
        "flyers": all_flyers,
    }

    try:
        write_json_atomic(output_path, payload)
    except Exception as exc:
        print(f"[ERROR] {output_path} の書き込みに失敗しました: {exc}", file=sys.stderr)
        return 1

    print(
        f"取得完了: 計 {len(all_flyers)} 件 "
        f"({YORK_BENIMARU_STORE_NAME}: {len(york_flyers)} 件, "
        f"{DRUGSTORE_MORI_STORE_NAME}: {len(mori_flyers)} 件, "
        f"{FRESCO_IWANUMA_NISHI_STORE_NAME}: {len(fresco_nishi_flyers)} 件, "
        f"{FRESCO_IWANUMA_HIGASHI_STORE_NAME}: {len(fresco_higashi_flyers)} 件) -> {output_path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
