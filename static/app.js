const state = {
  allProducts: [],
  products: [],
  currentPage: 1,
  categories: [],
  selectedCategory: "Semua",
  searchQuery: "",
  expirySort: "default",
  cart: { items: [], total_qty: 0, total_price: 0, ai_substitution_count: 0 },
  activeTargetId: null,
  pendingProduct: null,
  replacementQty: 1,
  pendingSubstitution: null,
  contentWeight: 65,
};

const PRODUCTS_PER_PAGE = 20;

const CATEGORY_ICONS = {
  "Beras & Bahan Pokok": `<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M4 12h16v6a3 3 0 0 1-3 3H7a3 3 0 0 1-3-3v-6Z"/><path d="M6 12a6 6 0 0 1 12 0"/></svg>`,
  "Minyak & Bumbu": `<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M12 2s6 7.2 6 12a6 6 0 0 1-12 0c0-4.8 6-12 6-12Z"/></svg>`,
  "Mie & Makanan Instan": `<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M3 11h18a8 8 0 0 1-8 8h-2a8 8 0 0 1-8-8Z"/><path d="M7 11V5m5 6V4m5 7V6"/></svg>`,
  "Susu & Produk Dairy": `<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M8 3h8l2 5v12a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1V8l2-5Z"/><path d="M6 12h12"/></svg>`,
  "Kopi & Teh": `<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M4 8h13v7a4 4 0 0 1-4 4H8a4 4 0 0 1-4-4V8Z"/><path d="M17 10h2a2 2 0 0 1 0 4h-2"/><path d="M8 3v2m4-2v2"/></svg>`,
  "Minuman Kemasan": `<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M9 2h6v3l2 3v12a2 2 0 0 1-2 2H9a2 2 0 0 1-2-2V8l2-3V2Z"/><path d="M7 13h10"/></svg>`,
  "Snack & Biskuit": `<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="9"/><circle cx="9" cy="10" r="1"/><circle cx="15" cy="9" r="1"/><circle cx="13" cy="15" r="1"/></svg>`,
  "Perawatan & Kebersihan": `<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M12 3l1.8 4.2L18 9l-4.2 1.8L12 15l-1.8-4.2L6 9l4.2-1.8L12 3Z"/><path d="M5 17l.9 2.1L8 20l-2.1.9L5 23l-.9-2.1L2 20l2.1-.9L5 17Z"/></svg>`,
};

function formatRp(num) {
  return "Rp" + Number(num || 0).toLocaleString("id-ID");
}

function formatExpiry(value) {
  if (!value) return "Data kedaluwarsa belum tersedia";
  const parsed = new Date(`${value}T00:00:00`);
  const dateText = Number.isNaN(parsed.getTime())
    ? `Tanggal: ${value}`
    : parsed.toLocaleDateString("id-ID");
  return dateText;
}

function escapeHtml(text) {
  return String(text ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

let toastTimer = null;
function showToast(message, isError = false) {
  const el = document.getElementById("toast");
  el.textContent = message;
  el.classList.toggle("error", isError);
  el.classList.remove("hidden");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.add("hidden"), 2800);
}

async function fetchJson(url, options = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.message || data.error || "Terjadi kesalahan.");
  }
  return data;
}

async function loadInitialData() {
  try {
    const [catData, allProdData, cartData] = await Promise.all([
      fetchJson("/api/categories"),
      fetchJson("/api/products"),
      fetchJson("/api/cart"),
    ]);
    state.categories = catData.categories || [];
    state.allProducts = allProdData.products || [];
    state.products = state.allProducts;
    state.cart = cartData;

    renderStats();
    renderCategories();
    renderProducts();
    renderCart();
  } catch (err) {
    showToast("Gagal memuat data server: " + err.message, true);
  }
}

function renderStats() {
  const total = state.allProducts.length;
  const out = state.allProducts.filter((p) => p.stok === 0).length;
  const avail = total - out;
  document.getElementById("statTotal").textContent = total;
  document.getElementById("statAvailable").textContent = avail;
  document.getElementById("statOutOfStock").textContent = out;
}

function renderCategories() {
  const bar = document.getElementById("categoryBar");
  const chips = [
    { name: "Semua", label: "Semua Kategori" },
    ...state.categories.map((c) => ({
      name: c.kategori,
      label: `${c.kategori} (${c.total})`,
    })),
  ];

  bar.innerHTML = chips
    .map(
      (chip) =>
        `<button type="button" class="cat-chip ${state.selectedCategory === chip.name ? "active" : ""}" data-cat="${escapeHtml(chip.name)}">${escapeHtml(chip.label)}</button>`
    )
    .join("");

  bar.querySelectorAll(".cat-chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.selectedCategory = btn.dataset.cat;
      state.currentPage = 1;
      renderCategories();
      refreshProducts();
    });
  });
}

async function refreshProducts() {
  state.currentPage = 1;
  const params = new URLSearchParams();
  if (state.searchQuery.trim()) params.set("q", state.searchQuery.trim());
  if (state.selectedCategory !== "Semua") params.set("category", state.selectedCategory);
  if (state.expirySort !== "default") params.set("sort_by", state.expirySort);

  try {
    const data = await fetchJson(`/api/products?${params.toString()}`);
    state.products = data.products || [];
    renderProducts();
  } catch (err) {
    showToast(err.message, true);
  }
}

async function refreshInventory() {
  try {
    const data = await fetchJson("/api/products");
    state.allProducts = data.products || [];
    renderStats();
    await refreshProducts();
  } catch (err) {
    showToast("Gagal memperbarui stok katalog: " + err.message, true);
  }
}

function renderProducts() {
  const grid = document.getElementById("productGrid");
  const countEl = document.getElementById("catalogCount");
  const totalProducts = state.products.length;
  const totalPages = Math.ceil(totalProducts / PRODUCTS_PER_PAGE);
  state.currentPage = Math.min(state.currentPage, Math.max(totalPages, 1));
  const startIndex = (state.currentPage - 1) * PRODUCTS_PER_PAGE;
  const endIndex = Math.min(startIndex + PRODUCTS_PER_PAGE, totalProducts);
  countEl.textContent =
    `Menampilkan ${totalProducts ? `${startIndex + 1}–${endIndex} dari ` : ""}${totalProducts} produk`;
  renderPagination(totalPages);

  if (state.products.length === 0) {
    grid.innerHTML = `<div class="empty-state">Tidak ada produk yang cocok dengan filter saat ini.</div>`;
    return;
  }

  grid.innerHTML = state.products.slice(startIndex, endIndex)
    .map((p) => {
      const isOut = p.stok === 0;
      const icon = CATEGORY_ICONS[p.kategori] || CATEGORY_ICONS["Beras & Bahan Pokok"];
      return `
        <article class="product-card ${isOut ? "is-out" : ""}">
          <div class="card-visual">
            ${icon}
            <span class="card-cat-tag">${escapeHtml(p.subkategori)}</span>
          </div>
          <span class="stock-badge ${isOut ? "out" : "ok"}">
            ${isOut ? "Stok Habis" : `Tersedia (${p.stok})`}
          </span>
          <p class="product-sub">${escapeHtml(p.brand)} · ${escapeHtml(p.ukuran)}</p>
          <h3 class="product-name">${escapeHtml(p.nama)}</h3>
          <p class="product-desc">${escapeHtml(p.deskripsi)}</p>
          <p class="product-expiry">Kedaluwarsa: ${escapeHtml(formatExpiry(p.tanggal_kedaluwarsa))}</p>
          <div class="card-footer">
            <div class="product-price">${formatRp(p.harga)}</div>
            ${
              isOut
                ? `<button type="button" class="btn btn-ai btn-full js-open-ai" data-id="${p.id}">Lihat Pengganti AI</button>`
                : `<button type="button" class="btn btn-primary btn-full js-open-details" data-id="${p.id}">Lihat Rincian &amp; Jumlah</button>`
            }
          </div>
        </article>
      `;
    })
    .join("");

  grid.querySelectorAll(".js-open-ai").forEach((btn) => {
    btn.addEventListener("click", () => openAiModal(Number(btn.dataset.id)));
  });

  grid.querySelectorAll(".js-open-details").forEach((btn) => {
    btn.addEventListener("click", () => {
      const product = state.products.find((item) => item.id === Number(btn.dataset.id));
      if (product) openProductDetail(product);
    });
  });
}

function renderPagination(totalPages) {
  const pagination = document.getElementById("pagination");
  const previousButton = document.getElementById("previousPageBtn");
  const nextButton = document.getElementById("nextPageBtn");

  pagination.classList.toggle("hidden", totalPages <= 1);
  previousButton.disabled = state.currentPage <= 1;
  nextButton.disabled = state.currentPage >= totalPages;
  document.getElementById("pageIndicator").textContent =
    `Halaman ${state.currentPage} dari ${totalPages}`;
}

function changePage(page) {
  state.currentPage = page;
  renderProducts();
}

function syncBodyScroll() {
  const hasOpenOverlay = ["productDetailBackdrop", "aiModalBackdrop", "cartDrawer"].some(
    (id) => !document.getElementById(id).classList.contains("hidden")
  );
  document.body.style.overflow = hasOpenOverlay ? "hidden" : "";
}

async function openAiModal(productId, requestedQty = 1) {
  state.activeTargetId = productId;
  state.replacementQty = requestedQty;
  state.contentWeight = 65;
  const slider = document.getElementById("weightSlider");
  slider.value = "65";
  updateWeightLabel();
  document.getElementById("aiModalBackdrop").classList.remove("hidden");
  syncBodyScroll();
  await loadRecommendations(productId);
}

function closeAiModal() {
  document.getElementById("aiModalBackdrop").classList.add("hidden");
  state.activeTargetId = null;
  syncBodyScroll();
}

function openProductDetail(product, substitution = null) {
  if (!document.getElementById("aiModalBackdrop").classList.contains("hidden")) {
    closeAiModal();
  }
  state.pendingProduct = product;
  state.pendingSubstitution = substitution;

  const stockIsEmpty = product.stok <= 0;
  const substitutionNote = substitution
    ? `<span class="ai-sub-tag">Pengganti AI untuk ${escapeHtml(substitution.name)}</span>`
    : "";
  document.getElementById("detailProductContent").innerHTML = `
    <div class="detail-product-heading">
      <div>
        <p class="product-sub">${escapeHtml(product.brand)} · ${escapeHtml(product.kategori)} · ${escapeHtml(product.subkategori)} · ${escapeHtml(product.ukuran)}</p>
        <h3>${escapeHtml(product.nama)}</h3>
      </div>
      <span class="stock-badge ${stockIsEmpty ? "out" : "ok"}">${stockIsEmpty ? "Stok Habis" : `Stok tersedia (${product.stok})`}</span>
    </div>
    ${substitutionNote}
    <p class="detail-description">${escapeHtml(product.deskripsi)}</p>
    <div class="detail-attributes">
      <div><span>Harga satuan</span><strong>${formatRp(product.harga)}</strong></div>
      <div><span>Komposisi</span><p>${product.komposisi ? escapeHtml(product.komposisi) : "Belum ada data komposisi"}</p></div>
      <div><span>Tanggal kedaluwarsa</span><p>${escapeHtml(formatExpiry(product.tanggal_kedaluwarsa))}</p></div>
    </div>
  `;

  const qtyInput = document.getElementById("detailQuantityInput");
  qtyInput.value = substitution ? state.replacementQty : 1;
  document.getElementById("detailAddBtn").disabled = stockIsEmpty;
  updateDetailSubtotal();
  document.getElementById("productDetailBackdrop").classList.remove("hidden");
  syncBodyScroll();
  qtyInput.focus();
}

function closeProductDetail() {
  document.getElementById("productDetailBackdrop").classList.add("hidden");
  state.pendingProduct = null;
  state.pendingSubstitution = null;
  syncBodyScroll();
}

function updateDetailSubtotal() {
  const qty = Number(document.getElementById("detailQuantityInput").value);
  const price = state.pendingProduct?.harga || 0;
  document.getElementById("detailSubtotal").textContent =
    Number.isInteger(qty) && qty > 0 ? formatRp(price * qty) : "—";
}

function updateWeightLabel() {
  const cw = state.contentWeight;
  const pw = 100 - cw;
  document.getElementById("weightLabel").textContent = `Konten ${cw}% · Harga ${pw}%`;
}

async function loadRecommendations(productId) {
  const listEl = document.getElementById("recommendationList");
  listEl.innerHTML = `<div class="empty-state">Menghitung skor AI (TF-IDF + Cosine Similarity + Price Proximity)...</div>`;

  const cw = (state.contentWeight / 100).toFixed(2);
  const pw = ((100 - state.contentWeight) / 100).toFixed(2);

  try {
    const data = await fetchJson(`/api/recommend/${productId}?top_k=5&content_weight=${cw}&price_weight=${pw}`);
    renderAiModal(data);
  } catch (err) {
    listEl.innerHTML = `<div class="empty-state">Gagal memuat rekomendasi: ${escapeHtml(err.message)}</div>`;
  }
}

function renderAiModal(data) {
  const t = data.target;
  document.getElementById("targetProductCard").innerHTML = `
    <div class="target-info">
      <span class="stock-badge ${t.stok === 0 ? "out" : "ok"}">${t.stok === 0 ? "Stok Habis" : `Stok tersedia ${t.stok}`}</span>
      <h3>${escapeHtml(t.nama)}</h3>
      <p>${escapeHtml(t.kategori)} · ${escapeHtml(t.subkategori)} · ${escapeHtml(t.brand)} · ${escapeHtml(t.ukuran)}</p>
      <p class="target-metadata">Rekomendasi untuk ${state.replacementQty} unit yang belum terpenuhi.</p>
      <p class="target-metadata">${t.komposisi ? `Komposisi: ${escapeHtml(t.komposisi)}` : "Komposisi belum tersedia"} · Kedaluwarsa: ${escapeHtml(formatExpiry(t.tanggal_kedaluwarsa))}</p>
    </div>
    <div class="target-price">
      <strong>${formatRp(t.harga)}</strong>
      <small>Harga produk awal</small>
    </div>
  `;

  const aiCmp = data.comparison.ai;
  const rndCmp = data.comparison.random;
  document.getElementById("comparisonCard").innerHTML = `
    <div class="cmp-title">Evaluasi AI vs Acak (RQ 02)</div>
    <table class="cmp-table">
      <thead>
        <tr>
          <th>Metrik</th>
          <th>AI Prediktif</th>
          <th>Acak</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td>Satu Kategori</td>
          <td class="cmp-ai">${aiCmp.same_category_rate}%</td>
          <td class="cmp-rand">${rndCmp.same_category_rate}%</td>
        </tr>
        <tr>
          <td>Dalam Harga ±25%</td>
          <td class="cmp-ai">${aiCmp.within_budget_rate}%</td>
          <td class="cmp-rand">${rndCmp.within_budget_rate}%</td>
        </tr>
        <tr>
          <td>Rata² Deviasi Harga</td>
          <td class="cmp-ai">${aiCmp.avg_price_dev_pct}%</td>
          <td class="cmp-rand">${rndCmp.avg_price_dev_pct}%</td>
        </tr>
        <tr>
          <td>Kemiripan Komposisi</td>
          <td class="cmp-ai">${aiCmp.avg_composition_score === null ? "Belum ada data" : `${aiCmp.avg_composition_score}%`}</td>
          <td class="cmp-rand">${rndCmp.avg_composition_score === null ? "Belum ada data" : `${rndCmp.avg_composition_score}%`}</td>
        </tr>
        <tr>
          <td>Kualitas Kedaluwarsa</td>
          <td class="cmp-ai">${aiCmp.avg_expiry_score === null ? "Belum ada data" : `${aiCmp.avg_expiry_score}%`}</td>
          <td class="cmp-rand">${rndCmp.avg_expiry_score === null ? "Belum ada data" : `${rndCmp.avg_expiry_score}%`}</td>
        </tr>
      </tbody>
    </table>
  `;

  const listEl = document.getElementById("recommendationList");
  const filterNote =
    data.filtered_expensive_or_far_count > 0
      ? `<div class="rec-reason" style="background:#e8f3fa;color:#003f66;margin-bottom:12px;">
           Filter AI aktif: <strong>${data.filtered_expensive_or_far_count} produk</strong> di kategori sama disaring otomatis karena selisih harga terlalu jauh (&gt;±${data.weights.max_price_gap_pct}%).
         </div>`
      : "";
  listEl.innerHTML = filterNote + data.recommendations
    .map((rec, idx) => {
      const p = rec.product;
      const diffClass = rec.price_diff < 0 ? "save" : rec.within_budget ? "near" : "high";
      const diffText =
        rec.price_diff === 0
          ? "Harga sama"
          : rec.price_diff < 0
          ? `Hemat ${formatRp(Math.abs(rec.price_diff))} (${rec.price_diff_pct}%)`
          : `+${formatRp(rec.price_diff)} (+${rec.price_diff_pct}%)`;

      return `
        <div class="rec-card ${idx === 0 ? "rank-1" : ""}">
          <div>
            <div class="rec-top">
              <span class="rank-badge">#${idx + 1}${idx === 0 ? " Terbaik" : ""}</span>
              <span class="score-pill">${rec.similarity_score}% Cocok</span>
              <span class="price-diff-pill ${diffClass}">${escapeHtml(diffText)}</span>
            </div>
            <h4 class="rec-name">${escapeHtml(p.nama)}</h4>
            <div class="rec-meta">${escapeHtml(p.brand)} · ${escapeHtml(p.subkategori)} · ${escapeHtml(p.ukuran)}</div>
            <div class="rec-reason">${escapeHtml(rec.reason)}</div>
            <div class="score-bars">
              <div class="bar-row">
                <div class="bar-label"><span>Kemiripan Konten</span><span>${rec.content_score}%</span></div>
                <div class="bar-track"><div class="bar-fill" style="width:${rec.content_score}%"></div></div>
              </div>
              <div class="bar-row">
                <div class="bar-label"><span>Kesesuaian Harga</span><span>${rec.price_score}%</span></div>
                <div class="bar-track"><div class="bar-fill price" style="width:${rec.price_score}%"></div></div>
              </div>
              ${
                rec.composition_score !== null
                  ? `<div class="bar-row">
                      <div class="bar-label"><span>Kemiripan Komposisi</span><span>${rec.composition_score}%</span></div>
                      <div class="bar-track"><div class="bar-fill" style="width:${rec.composition_score}%"></div></div>
                    </div>`
                  : ""
              }
            </div>
          </div>

          <div class="rec-side">
            <div>
              <div class="rec-price">${formatRp(p.harga)}</div>
              <div class="rec-stock">Tersedia (${p.stok})</div>
            </div>
            <button type="button" class="btn btn-primary btn-full js-select-rec" data-index="${idx}">Lihat Rincian &amp; Jumlah</button>
          </div>
        </div>
      `;
    })
    .join("");

  listEl.querySelectorAll(".js-select-rec").forEach((btn) => {
    btn.addEventListener("click", () => {
      const rec = data.recommendations[Number(btn.dataset.index)];
      openProductDetail(rec.product, {
        name: t.nama,
        similarity_score: rec.similarity_score,
      });
    });
  });
}

async function addToCart(payload) {
  if (!Number.isInteger(payload.qty) || payload.qty < 1) {
    showToast("Jumlah harus bilangan bulat minimal 1.", true);
    return;
  }
  try {
    const res = await fetchJson("/api/cart", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    closeProductDetail();
    state.cart = res.cart;
    renderCart();
    showToast(res.message);
    await refreshInventory();
    if (res.unfulfilled_qty > 0) {
      await openAiModal(payload.product_id, res.unfulfilled_qty);
    }
  } catch (err) {
    showToast(err.message, true);
  }
}

async function updateCartQty(itemId, qty) {
  try {
    const res = await fetchJson(`/api/cart/${itemId}`, {
      method: "PATCH",
      body: JSON.stringify({ qty }),
    });
    state.cart = res.cart;
    renderCart();
    await refreshInventory();
  } catch (err) {
    showToast(err.message, true);
  }
}

async function removeCartItem(itemId) {
  try {
    const res = await fetchJson(`/api/cart/${itemId}`, { method: "DELETE" });
    state.cart = res.cart;
    renderCart();
    showToast(res.message);
    await refreshInventory();
  } catch (err) {
    showToast(err.message, true);
  }
}

async function clearCartAll() {
  if (!state.cart.items.length) return;
  try {
    const res = await fetchJson("/api/cart", { method: "DELETE" });
    state.cart = res.cart;
    renderCart();
    showToast(res.message);
    await refreshInventory();
  } catch (err) {
    showToast(err.message, true);
  }
}

function renderCart() {
  document.getElementById("cartBadge").textContent = state.cart.total_qty;
  document.getElementById("cartTotalPrice").textContent = formatRp(state.cart.total_price);

  const aiCount = state.cart.ai_substitution_count || 0;
  document.getElementById("cartSubSummary").textContent =
    aiCount > 0
      ? `${state.cart.total_qty} barang (${aiCount} substitusi AI)`
      : `${state.cart.total_qty} barang dipilih`;

  const container = document.getElementById("cartItemsContainer");
  if (!state.cart.items.length) {
    container.innerHTML = `<div class="empty-state">Keranjang masih kosong. Tambahkan produk dari katalog atau dari rekomendasi AI.</div>`;
    return;
  }

  container.innerHTML = state.cart.items
    .map(
      (item) => `
      <div class="cart-item">
        <div class="cart-item-top">
          <div>
            <h4 class="cart-item-name">${escapeHtml(item.nama)}</h4>
            <p class="cart-item-meta">${escapeHtml(item.brand)} · ${escapeHtml(item.ukuran)} · ${formatRp(item.harga)}</p>
          </div>
          <button type="button" class="remove-btn js-remove-item" data-id="${item.item_id}">Hapus</button>
        </div>
        ${
          item.is_ai_substitution
            ? `<span class="ai-sub-tag">Substitusi AI${item.similarity_score ? ` (${item.similarity_score}%)` : ""}${item.substituted_from_name ? ` untuk ${escapeHtml(item.substituted_from_name)}` : ""}</span>`
            : ""
        }
        <div class="cart-item-bottom">
          <div class="qty-controls">
            <button type="button" class="qty-btn js-qty-minus" data-id="${item.item_id}" data-qty="${item.qty - 1}">−</button>
            <span class="qty-val">${item.qty}</span>
            <button type="button" class="qty-btn js-qty-plus" data-id="${item.item_id}" data-qty="${item.qty + 1}">+</button>
          </div>
          <span class="cart-subtotal">${formatRp(item.subtotal)}</span>
        </div>
      </div>
    `
    )
    .join("");

  container.querySelectorAll(".js-qty-minus, .js-qty-plus").forEach((btn) => {
    btn.addEventListener("click", () => updateCartQty(Number(btn.dataset.id), Number(btn.dataset.qty)));
  });

  container.querySelectorAll(".js-remove-item").forEach((btn) => {
    btn.addEventListener("click", () => removeCartItem(Number(btn.dataset.id)));
  });
}

function openCartDrawer() {
  document.getElementById("cartBackdrop").classList.remove("hidden");
  document.getElementById("cartDrawer").classList.remove("hidden");
  syncBodyScroll();
}

function closeCartDrawer() {
  document.getElementById("cartBackdrop").classList.add("hidden");
  document.getElementById("cartDrawer").classList.add("hidden");
  syncBodyScroll();
}

let searchDebounce = null;
document.getElementById("searchInput").addEventListener("input", (e) => {
  state.searchQuery = e.target.value;
  clearTimeout(searchDebounce);
  searchDebounce = setTimeout(refreshProducts, 180);
});

document.getElementById("expirySortSelect").addEventListener("change", (e) => {
  state.expirySort = e.target.value;
  refreshProducts();
});

document.getElementById("previousPageBtn").addEventListener("click", () => {
  if (state.currentPage > 1) changePage(state.currentPage - 1);
});
document.getElementById("nextPageBtn").addEventListener("click", () => {
  const totalPages = Math.ceil(state.products.length / PRODUCTS_PER_PAGE);
  if (state.currentPage < totalPages) changePage(state.currentPage + 1);
});

document.getElementById("closeAiModalBtn").addEventListener("click", closeAiModal);
document.getElementById("aiModalBackdrop").addEventListener("click", (e) => {
  if (e.target.id === "aiModalBackdrop") closeAiModal();
});
document.getElementById("closeProductDetailBtn").addEventListener("click", closeProductDetail);
document.getElementById("cancelProductDetailBtn").addEventListener("click", closeProductDetail);
document.getElementById("productDetailBackdrop").addEventListener("click", (e) => {
  if (e.target.id === "productDetailBackdrop") closeProductDetail();
});
document.getElementById("detailQuantityInput").addEventListener("input", updateDetailSubtotal);
document.getElementById("detailAddBtn").addEventListener("click", async () => {
  const product = state.pendingProduct;
  if (!product) return;
  const substitution = state.pendingSubstitution;
  await addToCart({
    product_id: product.id,
    qty: Number(document.getElementById("detailQuantityInput").value),
    is_ai_substitution: Boolean(substitution),
    substituted_from_name: substitution ? substitution.name : "",
    similarity_score: substitution ? substitution.similarity_score : null,
  });
});

let sliderDebounce = null;
document.getElementById("weightSlider").addEventListener("input", (e) => {
  state.contentWeight = Number(e.target.value);
  updateWeightLabel();
  if (state.activeTargetId !== null) {
    clearTimeout(sliderDebounce);
    sliderDebounce = setTimeout(() => loadRecommendations(state.activeTargetId), 120);
  }
});

document.getElementById("openCartBtn").addEventListener("click", openCartDrawer);
document.getElementById("closeCartBtn").addEventListener("click", closeCartDrawer);
document.getElementById("cartBackdrop").addEventListener("click", closeCartDrawer);
document.getElementById("clearCartBtn").addEventListener("click", clearCartAll);

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    closeProductDetail();
    closeAiModal();
    closeCartDrawer();
  }
});

loadInitialData();
