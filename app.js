(() => {
  "use strict";

  const STORAGE_KEY = "natori_shopping_list_v1";
  const LAST_STORE_KEY = "natori_last_store_v1";
  const SALES_DATA_URL = "./data/sales.json";

  const STORES = [
    "ヨークベニマル名取愛島店",
    "ドラッグストアモリ名取愛島店",
    "フレスコキクチ岩沼西店",
    "フレスコキクチ岩沼東店",
    "トライアル名取店",
    "伊藤チェーン",
    "その他",
  ];

  // DOM要素
  const headerMetaEl = document.getElementById("header-meta");
  const flyersUpdatedAtEl = document.getElementById("flyers-updated-at");
  const flyersStatusEl = document.getElementById("flyers-status");
  const flyersContainerEl = document.getElementById("flyers-container");
  const reloadFlyersBtn = document.getElementById("btn-reload-flyers");

  const summaryCountsEl = document.getElementById("summary-counts");
  const summaryTotalEl = document.getElementById("summary-total");
  const summaryRemainingEl = document.getElementById("summary-remaining");
  const addItemForm = document.getElementById("add-item-form");
  const itemNameInput = document.getElementById("item-name");
  const itemStoreSelect = document.getElementById("item-store");
  const itemPriceInput = document.getElementById("item-price");
  const listToolbarEl = document.getElementById("list-toolbar");
  const clearCheckedBtn = document.getElementById("btn-clear-checked");
  const shoppingGroupsEl = document.getElementById("shopping-groups");
  const navShoppingBadgeEl = document.getElementById("nav-shopping-badge");

  const priceModalEl = document.getElementById("price-modal");
  const priceModalItemNameEl = document.getElementById("price-modal-item-name");
  const priceModalForm = document.getElementById("price-modal-form");
  const priceModalInput = document.getElementById("price-modal-input");
  const priceModalCancelBtn = document.getElementById("price-modal-cancel");

  const tabButtons = document.querySelectorAll(".nav-tab");
  const viewFlyers = document.getElementById("view-flyers");
  const viewShopping = document.getElementById("view-shopping");

  let shoppingItems = loadItems();
  let editingPriceItemId = null;

  // --- 日付・書式ユーティリティ ---

  function getTodayYmdJst() {
    const formatter = new Intl.DateTimeFormat("sv-SE", {
      timeZone: "Asia/Tokyo",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    });
    return formatter.format(new Date());
  }

  function formatHeaderToday() {
    const formatter = new Intl.DateTimeFormat("ja-JP", {
      timeZone: "Asia/Tokyo",
      month: "numeric",
      day: "numeric",
      weekday: "short",
    });
    return formatter.format(new Date());
  }

  function formatUpdatedAt(isoString) {
    if (!isoString) return "更新日時不明";
    const date = new Date(isoString);
    if (Number.isNaN(date.getTime())) return `更新: ${isoString}`;
    const formatted = new Intl.DateTimeFormat("ja-JP", {
      timeZone: "Asia/Tokyo",
      year: "numeric",
      month: "numeric",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    }).format(date);
    return `最終更新: ${formatted}`;
  }

  function formatYmdJa(ymd) {
    if (!ymd || !/^\d{4}-\d{2}-\d{2}$/.test(ymd)) return "";
    const [, m, d] = ymd.split("-");
    return `${Number(m)}月${Number(d)}日`;
  }

  function formatPeriod(period) {
    const from = period?.from || "";
    const to = period?.to || "";
    if (!from && !to) return "掲載期間未記載";
    if (from && to && from === to) {
      return `${formatYmdJa(from)}限り`;
    }
    if (from && to) {
      return `${formatYmdJa(from)}〜${formatYmdJa(to)}`;
    }
    if (from) return `${formatYmdJa(from)}〜`;
    return `〜${formatYmdJa(to)}`;
  }

  function formatYen(amount) {
    return `¥${Number(amount || 0).toLocaleString("ja-JP")}`;
  }

  function parseOptionalPrice(rawValue) {
    const trimmed = String(rawValue ?? "").trim();
    if (trimmed === "") return null;
    const num = Math.floor(Number(trimmed));
    if (!Number.isFinite(num) || num < 0) return null;
    return num;
  }

  // --- タブ切り替え ---

  function switchTab(tabName) {
    const isFlyers = tabName === "flyers";
    viewFlyers.hidden = !isFlyers;
    viewFlyers.classList.toggle("is-active", isFlyers);
    viewShopping.hidden = isFlyers;
    viewShopping.classList.toggle("is-active", !isFlyers);

    tabButtons.forEach((btn) => {
      const active = btn.dataset.tab === tabName;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-selected", String(active));
    });

    window.scrollTo({ top: 0, behavior: "instant" });
  }

  tabButtons.forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });

  // --- チラシ一覧 ---

  function showFlyersStatus(message, isError = false) {
    flyersStatusEl.textContent = message;
    flyersStatusEl.classList.toggle("is-error", isError);
    flyersStatusEl.hidden = false;
  }

  function hideFlyersStatus() {
    flyersStatusEl.hidden = true;
    flyersStatusEl.classList.remove("is-error");
  }

  function createFlyerCard(flyer, todayYmd) {
    const toDate = flyer.period?.to || "";
    const fromDate = flyer.period?.from || "";
    const isExpired = Boolean(toDate && toDate < todayYmd);
    const isTodayOnly = Boolean(!isExpired && fromDate === todayYmd && toDate === todayYmd);

    const card = document.createElement("article");
    card.className = "flyer-card";
    if (isExpired) card.classList.add("is-expired");

    const body = document.createElement("div");
    body.className = "flyer-card-body";

    const isPdf = /\.pdf(?:[?#].*)?$/i.test(flyer.imageUrl || "");
    const isTokubai = (flyer.sourceUrl || "").includes("tokubai.co.jp");

    // サムネイル兼画像・PDFリンク
    const thumbLink = document.createElement("a");
    thumbLink.className = "flyer-thumb-link";
    thumbLink.href = flyer.imageUrl || flyer.sourceUrl || "#";
    thumbLink.target = "_blank";
    thumbLink.rel = "noopener noreferrer";
    thumbLink.setAttribute(
      "aria-label",
      `${flyer.title || "チラシ"}の${isPdf ? "PDF" : "画像"}を開く`
    );

    if (flyer.imageUrl && !isPdf) {
      const img = document.createElement("img");
      img.className = "flyer-thumb";
      img.src = flyer.imageUrl;
      img.alt = flyer.title || `${flyer.store}のチラシ`;
      img.loading = "lazy";
      img.referrerPolicy = "no-referrer";
      img.addEventListener("error", () => {
        img.style.display = "none";
      });
      thumbLink.appendChild(img);
    } else if (isPdf) {
      thumbLink.classList.add("is-pdf");
      thumbLink.innerHTML =
        '<span class="flyer-pdf-badge" aria-hidden="true">' +
        '<svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">' +
        '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>' +
        '<polyline points="14 2 14 8 20 8"/>' +
        '<line x1="8" y1="13" x2="16" y2="13"/>' +
        '<line x1="8" y1="17" x2="13" y2="17"/>' +
        "</svg>" +
        "<span>PDF</span>" +
        "</span>";
    }

    // テキスト情報
    const info = document.createElement("div");
    info.className = "flyer-info";

    const badges = document.createElement("div");
    badges.className = "flyer-badges";
    const statusBadge = document.createElement("span");
    if (isExpired) {
      statusBadge.className = "badge badge-expired";
      statusBadge.textContent = "掲載終了";
    } else if (isTodayOnly) {
      statusBadge.className = "badge badge-today";
      statusBadge.textContent = "本日限り";
    } else {
      statusBadge.className = "badge badge-active";
      statusBadge.textContent = "掲載中";
    }
    badges.appendChild(statusBadge);

    const title = document.createElement("h4");
    title.className = "flyer-title";
    title.textContent = flyer.title || "チラシ";

    const period = document.createElement("p");
    period.className = "flyer-period";
    period.textContent = formatPeriod(flyer.period);

    info.append(badges, title, period);
    body.append(thumbLink, info);

    // アクションリンク行（大きめのタップ領域）
    const actions = document.createElement("div");
    actions.className = "flyer-actions";

    const imageLink = document.createElement("a");
    imageLink.className = "flyer-action-link";
    imageLink.href = flyer.imageUrl || flyer.sourceUrl || "#";
    imageLink.target = "_blank";
    imageLink.rel = "noopener noreferrer";
    imageLink.textContent = isPdf ? "チラシPDFを開く" : "チラシ画像を開く";

    const sourceLink = document.createElement("a");
    sourceLink.className = "flyer-action-link";
    sourceLink.href = flyer.sourceUrl || flyer.imageUrl || "#";
    sourceLink.target = "_blank";
    sourceLink.rel = "noopener noreferrer";
    sourceLink.textContent = isTokubai ? "トクバイで見る" : "公式サイトで見る";

    actions.append(imageLink, sourceLink);
    card.append(body, actions);

    return card;
  }

  function renderFlyers(data) {
    flyersContainerEl.innerHTML = "";
    flyersUpdatedAtEl.textContent = formatUpdatedAt(data.updatedAt);

    const flyers = Array.isArray(data.flyers) ? data.flyers : [];
    if (flyers.length === 0) {
      showFlyersStatus("現在表示できるチラシはありません。");
      return;
    }

    hideFlyersStatus();
    const todayYmd = getTodayYmdJst();

    // 店舗ごとにグループ化
    const grouped = new Map();
    for (const flyer of flyers) {
      const store = flyer.store || "その他";
      if (!grouped.has(store)) grouped.set(store, []);
      grouped.get(store).push(flyer);
    }

    // 定義済み店舗順を優先して並べる
    const storeOrder = [
      ...STORES.filter((s) => grouped.has(s)),
      ...[...grouped.keys()].filter((s) => !STORES.includes(s)),
    ];

    for (const storeName of storeOrder) {
      const storeFlyers = grouped.get(storeName).slice();
      // 掲載中を上に、期間終了を下に並べる
      storeFlyers.sort((a, b) => {
        const aExpired = Boolean(a.period?.to && a.period.to < todayYmd);
        const bExpired = Boolean(b.period?.to && b.period.to < todayYmd);
        if (aExpired !== bExpired) return aExpired ? 1 : -1;
        return (a.period?.to || "9999-99-99").localeCompare(b.period?.to || "9999-99-99");
      });

      const section = document.createElement("section");
      section.className = "store-section";

      const header = document.createElement("div");
      header.className = "store-section-header";

      const h3 = document.createElement("h3");
      h3.className = "store-section-title";
      h3.textContent = storeName;

      const countPill = document.createElement("span");
      countPill.className = "store-count-pill";
      countPill.textContent = `${storeFlyers.length}件`;

      header.append(h3, countPill);

      const list = document.createElement("div");
      list.className = "flyer-list";
      for (const flyer of storeFlyers) {
        list.appendChild(createFlyerCard(flyer, todayYmd));
      }

      section.append(header, list);
      flyersContainerEl.appendChild(section);
    }
  }

  async function loadFlyers(bustCache = false) {
    showFlyersStatus("チラシ情報を読み込んでいます...");
    try {
      const url = bustCache ? `${SALES_DATA_URL}?t=${Date.now()}` : SALES_DATA_URL;
      const response = await fetch(url, { cache: bustCache ? "no-store" : "default" });
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }
      const data = await response.json();
      renderFlyers(data);
    } catch (err) {
      console.error("Failed to load sales.json:", err);
      flyersUpdatedAtEl.textContent = "取得エラー";
      showFlyersStatus(
        "チラシデータ（data/sales.json）を読み込めませんでした。通信状態を確認して再度お試しください。",
        true
      );
    }
  }

  reloadFlyersBtn.addEventListener("click", () => loadFlyers(true));

  // --- 買い物リスト（localStorage永続化） ---

  function loadItems() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return [];
      const parsed = JSON.parse(raw);
      if (!Array.isArray(parsed)) return [];
      return parsed.filter((item) => item && typeof item.name === "string");
    } catch {
      return [];
    }
  }

  function saveItems() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(shoppingItems));
    } catch (err) {
      console.error("Failed to save shopping list:", err);
    }
  }

  function generateId() {
    if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
      return crypto.randomUUID();
    }
    return `item_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
  }

  function renderShoppingList() {
    // 合計計算
    let totalAll = 0;
    let totalRemaining = 0;
    let uncheckedCount = 0;
    let checkedCount = 0;

    for (const item of shoppingItems) {
      const price = typeof item.price === "number" ? item.price : 0;
      totalAll += price;
      if (item.checked) {
        checkedCount += 1;
      } else {
        uncheckedCount += 1;
        totalRemaining += price;
      }
    }

    summaryCountsEl.textContent = `残り ${uncheckedCount} 品 ／ 全 ${shoppingItems.length} 品`;
    summaryTotalEl.textContent = formatYen(totalAll);
    summaryRemainingEl.textContent = `未購入 ${formatYen(totalRemaining)}`;

    // 下部タブの未購入バッジ
    if (uncheckedCount > 0) {
      navShoppingBadgeEl.textContent = uncheckedCount > 99 ? "99+" : String(uncheckedCount);
      navShoppingBadgeEl.hidden = false;
    } else {
      navShoppingBadgeEl.hidden = true;
    }

    // ツールバー表示
    listToolbarEl.hidden = shoppingItems.length === 0;
    clearCheckedBtn.hidden = checkedCount === 0;

    shoppingGroupsEl.innerHTML = "";

    if (shoppingItems.length === 0) {
      const empty = document.createElement("div");
      empty.className = "empty-state";
      empty.textContent = "買い物リストはまだ空です。上のフォームから品目を追加してください。";
      shoppingGroupsEl.appendChild(empty);
      return;
    }

    // 店舗ごとにグループ化
    for (const storeName of STORES) {
      const items = shoppingItems.filter((item) => {
        const normalized = STORES.includes(item.store) ? item.store : "その他";
        return normalized === storeName;
      });
      if (items.length === 0) continue;

      // 未購入を上に、購入済みを下に
      const sorted = [
        ...items.filter((i) => !i.checked),
        ...items.filter((i) => i.checked),
      ];

      const groupSum = items.reduce(
        (acc, i) => acc + (typeof i.price === "number" ? i.price : 0),
        0
      );
      const groupRemaining = items.filter((i) => !i.checked).length;

      const groupEl = document.createElement("section");
      groupEl.className = "shop-group";

      const headerEl = document.createElement("div");
      headerEl.className = "shop-group-header";

      const titleEl = document.createElement("h3");
      titleEl.className = "shop-group-title";
      titleEl.textContent = storeName;

      const metaEl = document.createElement("div");
      metaEl.className = "shop-group-meta";
      const countText = `残り${groupRemaining}/${items.length}`;
      metaEl.textContent = groupSum > 0 ? `${countText} ・ ${formatYen(groupSum)}` : countText;

      headerEl.append(titleEl, metaEl);

      const ul = document.createElement("ul");
      ul.className = "shop-items";

      for (const item of sorted) {
        ul.appendChild(createShoppingItemElement(item));
      }

      groupEl.append(headerEl, ul);
      shoppingGroupsEl.appendChild(groupEl);
    }
  }

  function createShoppingItemElement(item) {
    const li = document.createElement("li");
    li.className = "shop-item";
    if (item.checked) li.classList.add("is-checked");

    // チェックトグル領域
    const checkBtn = document.createElement("button");
    checkBtn.type = "button";
    checkBtn.className = "item-check-btn";
    checkBtn.setAttribute("aria-pressed", String(Boolean(item.checked)));

    const box = document.createElement("span");
    box.className = "check-box";
    box.setAttribute("aria-hidden", "true");
    if (item.checked) {
      box.innerHTML =
        '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>';
    }

    const text = document.createElement("span");
    text.className = "item-text";
    text.textContent = item.name;

    checkBtn.append(box, text);
    checkBtn.addEventListener("click", () => {
      item.checked = !item.checked;
      saveItems();
      renderShoppingList();
    });

    // 単価編集ボタン
    const priceBtn = document.createElement("button");
    priceBtn.type = "button";
    priceBtn.className = "item-price-btn";
    if (typeof item.price === "number") {
      priceBtn.textContent = formatYen(item.price);
    } else {
      priceBtn.classList.add("is-empty");
      priceBtn.textContent = "単価";
    }
    priceBtn.setAttribute("aria-label", `${item.name}の単価を編集`);
    priceBtn.addEventListener("click", () => openPriceModal(item));

    // 削除ボタン
    const deleteBtn = document.createElement("button");
    deleteBtn.type = "button";
    deleteBtn.className = "item-delete-btn";
    deleteBtn.setAttribute("aria-label", `${item.name}を削除`);
    deleteBtn.innerHTML =
      '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>';
    deleteBtn.addEventListener("click", () => {
      shoppingItems = shoppingItems.filter((i) => i.id !== item.id);
      saveItems();
      renderShoppingList();
    });

    li.append(checkBtn, priceBtn, deleteBtn);
    return li;
  }

  // 品目追加
  addItemForm.addEventListener("submit", (event) => {
    event.preventDefault();
    const name = itemNameInput.value.trim();
    if (!name) {
      itemNameInput.focus();
      return;
    }

    const store = STORES.includes(itemStoreSelect.value) ? itemStoreSelect.value : "その他";
    const price = parseOptionalPrice(itemPriceInput.value);

    shoppingItems.unshift({
      id: generateId(),
      name,
      store,
      price,
      checked: false,
      createdAt: new Date().toISOString(),
    });

    saveItems();
    try {
      localStorage.setItem(LAST_STORE_KEY, store);
    } catch {
      // ignore storage errors
    }

    itemNameInput.value = "";
    itemPriceInput.value = "";
    renderShoppingList();
    itemNameInput.focus();
  });

  // 購入済みをまとめて削除
  clearCheckedBtn.addEventListener("click", () => {
    const checkedCount = shoppingItems.filter((i) => i.checked).length;
    if (checkedCount === 0) return;
    if (!window.confirm(`購入済みの ${checkedCount} 品をリストから削除しますか？`)) {
      return;
    }
    shoppingItems = shoppingItems.filter((i) => !i.checked);
    saveItems();
    renderShoppingList();
  });

  // --- 単価編集モーダル ---

  function openPriceModal(item) {
    editingPriceItemId = item.id;
    priceModalItemNameEl.textContent = `${item.name}（${item.store}）`;
    priceModalInput.value = typeof item.price === "number" ? String(item.price) : "";
    priceModalEl.hidden = false;
    setTimeout(() => priceModalInput.focus(), 40);
  }

  function closePriceModal() {
    editingPriceItemId = null;
    priceModalEl.hidden = true;
  }

  priceModalCancelBtn.addEventListener("click", closePriceModal);
  priceModalEl.addEventListener("click", (event) => {
    if (event.target === priceModalEl) closePriceModal();
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !priceModalEl.hidden) {
      closePriceModal();
    }
  });

  priceModalForm.addEventListener("submit", (event) => {
    event.preventDefault();
    if (!editingPriceItemId) return;
    const target = shoppingItems.find((i) => i.id === editingPriceItemId);
    if (target) {
      target.price = parseOptionalPrice(priceModalInput.value);
      saveItems();
      renderShoppingList();
    }
    closePriceModal();
  });

  // --- Service Worker 登録 ---

  function registerServiceWorker() {
    if ("serviceWorker" in navigator) {
      window.addEventListener("load", () => {
        navigator.serviceWorker.register("./sw.js").catch((err) => {
          console.warn("Service Worker registration failed:", err);
        });
      });
    }
  }

  // --- 初期化 ---

  function init() {
    headerMetaEl.textContent = formatHeaderToday();

    try {
      const savedStore = localStorage.getItem(LAST_STORE_KEY);
      if (savedStore && STORES.includes(savedStore)) {
        itemStoreSelect.value = savedStore;
      }
    } catch {
      // ignore
    }

    renderShoppingList();
    loadFlyers(false);
    registerServiceWorker();
  }

  init();
})();
