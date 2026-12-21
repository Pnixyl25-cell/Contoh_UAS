"""AI Prediktif: Substitution Demand Predictor.

Menggunakan pendekatan Hybrid Content-Based Filtering:
1. Content Similarity: TF-IDF Vectorization (smoothed IDF, L2 normalization)
   + Cosine Similarity pada fitur teks produk (nama, kategori, subkategori,
   ukuran, deskripsi, dan tags).
2. Price Proximity Score: Mengukur kedekatan harga kandidat terhadap harga
   produk yang habis agar pembeli tidak direkomendasikan barang jauh lebih mahal.
3. Hybrid Final Score:
   final_score = (content_weight * content_score) + (price_weight * price_score)

Catatan: Bobot default dapat diubah langsung di konstanta di bawah atau lewat
parameter API (?content_weight=0.65&price_weight=0.35) untuk eksperimen RQ 03.
"""

from __future__ import annotations

import math
import random
import re
from collections import Counter
from typing import Any

# Konfigurasi default model (mudah disesuaikan untuk penelitian/eksperimen)
DEFAULT_CONTENT_WEIGHT = 0.65
DEFAULT_PRICE_WEIGHT = 0.35
BUDGET_TOLERANCE_PCT = 25.0  # Toleransi rentang harga ±25% dianggap sebanding
MAX_PRICE_GAP_PCT = 50.0     # Batas keras selisih harga untuk mencegah produk terlalu mahal
MIN_CONTENT_SIMILARITY = 0.25  # Ambang minimal kemiripan fungsi/konten

STOPWORDS_ID = {
    "dan",
    "yang",
    "untuk",
    "dengan",
    "di",
    "ke",
    "dari",
    "ini",
    "itu",
    "atau",
    "pada",
    "rasa",
    "tanpa",
    "tidak",
    "mudah",
    "pas",
    "pilihan",
    "kebutuhan",
    "cocok",
    "dalam",
    "saat",
    "bisa",
    "lebih",
    "sangat",
}

TOKEN_PATTERN = re.compile(r"[a-z0-9]+")


def _tokenize(text: str) -> list[str]:
    """Tokenize Indonesian product text into informative unigrams and bigrams."""
    raw_tokens = [
        t for t in TOKEN_PATTERN.findall(text.lower()) if len(t) > 1 and t not in STOPWORDS_ID
    ]
    bigrams = [f"{raw_tokens[i]}_{raw_tokens[i + 1]}" for i in range(len(raw_tokens) - 1)]
    return raw_tokens + bigrams


def _build_feature_document(product: dict[str, Any]) -> str:
    """Build weighted text document representing a product's functional identity.

    Pengulangan subkategori dan tags memberi penekanan alami pada kesamaan fungsi
    produk dibanding sekadar kemiripan merek.
    """
    subkategori = product.get("subkategori", "")
    kategori = product.get("kategori", "")
    tags = product.get("tags", "")
    ukuran = product.get("ukuran", "")
    nama = product.get("nama", "")
    deskripsi = product.get("deskripsi", "")
    return f"{subkategori} {subkategori} {subkategori} {kategori} {kategori} {tags} {tags} {ukuran} {nama} {deskripsi}"


def _format_rp(amount: int) -> str:
    return f"Rp{abs(amount):,}".replace(",", ".")


class SubstitutionRecommender:
    """TF-IDF + Cosine Similarity + Price Proximity recommender."""

    def __init__(self, products: list[dict[str, Any]]) -> None:
        self.products = products
        self.by_id: dict[int, dict[str, Any]] = {p["id"]: p for p in products}
        self.idf: dict[str, float] = {}
        self.vectors: dict[int, dict[str, float]] = {}
        self._fit(products)

    def _fit(self, products: list[dict[str, Any]]) -> None:
        """Compute smoothed IDF and L2-normalized TF-IDF vector for every product."""
        n_docs = len(products)
        if n_docs == 0:
            return

        doc_tokens: dict[int, list[str]] = {}
        df_counter: Counter[str] = Counter()

        for product in products:
            tokens = _tokenize(_build_feature_document(product))
            doc_tokens[product["id"]] = tokens
            for term in set(tokens):
                df_counter[term] += 1

        # Rumus smoothed IDF standar scikit-learn: log((1 + N) / (1 + df)) + 1
        self.idf = {
            term: math.log((1 + n_docs) / (1 + df)) + 1.0
            for term, df in df_counter.items()
        }

        for product_id, tokens in doc_tokens.items():
            tf_counter = Counter(tokens)
            raw_vec = {
                term: count * self.idf[term]
                for term, count in tf_counter.items()
                if term in self.idf
            }
            norm = math.sqrt(sum(v * v for v in raw_vec.values())) or 1.0
            self.vectors[product_id] = {term: val / norm for term, val in raw_vec.items()}

    def _cosine_similarity(self, id_a: int, id_b: int) -> float:
        """Dot product of two L2-normalized TF-IDF vectors."""
        vec_a = self.vectors.get(id_a, {})
        vec_b = self.vectors.get(id_b, {})
        if len(vec_a) > len(vec_b):
            vec_a, vec_b = vec_b, vec_a
        dot = sum(val * vec_b.get(term, 0.0) for term, val in vec_a.items())
        return max(0.0, min(1.0, dot))

    @staticmethod
    def _price_proximity(target_price: int, candidate_price: int) -> float:
        """Score price closeness in [0, 1] using symmetric-clamped relative difference."""
        if target_price <= 0:
            return 0.0
        rel_diff = abs(candidate_price - target_price) / target_price
        return max(0.0, 1.0 - rel_diff)

    @staticmethod
    def _build_reason(
        target: dict[str, Any],
        candidate: dict[str, Any],
        price_diff: int,
        price_diff_pct: float,
        content_score: float,
    ) -> str:
        """Create concise Indonesian explanation to support buyer trust (RQ 01)."""
        parts: list[str] = []

        if candidate["subkategori"] == target["subkategori"]:
            parts.append(f"Jenis serupa ({candidate['subkategori']})")
        elif candidate["kategori"] == target["kategori"]:
            parts.append(f"Satu kategori ({candidate['kategori']})")
        elif content_score >= 0.35:
            parts.append("Fungsi & atribut relevan")
        else:
            parts.append("Alternatif terdekat yang tersedia")

        if candidate["ukuran"].lower() == target["ukuran"].lower():
            parts.append(f"ukuran sama ({candidate['ukuran']})")

        if price_diff == 0:
            parts.append("harga sama persis")
        elif price_diff < 0:
            parts.append(f"lebih hemat {_format_rp(price_diff)} ({abs(price_diff_pct):.1f}%)")
        elif price_diff_pct <= BUDGET_TOLERANCE_PCT:
            parts.append(f"selisih hanya +{_format_rp(price_diff)} (+{price_diff_pct:.1f}%)")
        else:
            parts.append(f"lebih mahal +{_format_rp(price_diff)} (+{price_diff_pct:.1f}%)")

        return ", ".join(parts) + "."

    def recommend(
        self,
        product_id: int,
        top_k: int = 5,
        content_weight: float = DEFAULT_CONTENT_WEIGHT,
        price_weight: float = DEFAULT_PRICE_WEIGHT,
    ) -> dict[str, Any] | None:
        """Return top-K available substitutes for a target product plus RQ 02/03 metrics."""
        target = self.by_id.get(product_id)
        if not target:
            return None

        # Normalisasi bobot agar total selalu 1.0
        cw = max(0.0, float(content_weight))
        pw = max(0.0, float(price_weight))
        total_w = cw + pw
        if total_w == 0:
            cw, pw = DEFAULT_CONTENT_WEIGHT, DEFAULT_PRICE_WEIGHT
        else:
            cw, pw = cw / total_w, pw / total_w

        candidates = [p for p in self.products if p["id"] != product_id and p["stok"] > 0]
        scored: list[dict[str, Any]] = []

        for cand in candidates:
            content_sim = self._cosine_similarity(product_id, cand["id"])
            price_sim = self._price_proximity(target["harga"], cand["harga"])
            final_score = (cw * content_sim) + (pw * price_sim)

            price_diff = cand["harga"] - target["harga"]
            price_diff_pct = (price_diff / target["harga"]) * 100.0 if target["harga"] > 0 else 0.0
            within_budget = abs(price_diff_pct) <= BUDGET_TOLERANCE_PCT

            scored.append(
                {
                    "product": cand,
                    "similarity_score": round(final_score * 100, 1),
                    "content_score": round(content_sim * 100, 1),
                    "price_score": round(price_sim * 100, 1),
                    "price_diff": price_diff,
                    "price_diff_pct": round(price_diff_pct, 1),
                    "within_budget": within_budget,
                    "same_subcategory": cand["subkategori"] == target["subkategori"],
                    "same_category": cand["kategori"] == target["kategori"],
                    "reason": self._build_reason(target, cand, price_diff, price_diff_pct, content_sim),
                }
            )

        scored.sort(key=lambda item: (item["similarity_score"], item["content_score"]), reverse=True)

        # Saring kandidat yang terlalu jauh harganya (> ±50%) atau tidak relevan secara fungsi
        # agar sistem tidak merekomendasikan barang mewah/acak saat pengganti relevan tersedia.
        qualified = [
            item
            for item in scored
            if abs(item["price_diff_pct"]) <= MAX_PRICE_GAP_PCT
            and item["content_score"] >= MIN_CONTENT_SIMILARITY * 100.0
        ]
        filtered_outliers = len([item for item in scored if item["same_category"] and abs(item["price_diff_pct"]) > MAX_PRICE_GAP_PCT])

        active_pool = qualified if qualified else scored
        top_recs = active_pool[: max(1, min(top_k, 10))]

        # Perbandingan baseline acak (deterministik berdasarkan product_id agar konsisten saat demo)
        rng = random.Random(4200 + product_id)
        sample_size = min(len(top_recs), len(candidates))
        random_sample = rng.sample(candidates, sample_size) if sample_size > 0 else []

        def _metrics_for_items(items: list[dict[str, Any]], is_scored: bool) -> dict[str, Any]:
            if not items:
                return {
                    "avg_price_dev_pct": 0.0,
                    "same_category_rate": 0.0,
                    "within_budget_rate": 0.0,
                }
            devs = []
            same_cat = 0
            in_budget = 0
            for entry in items:
                prod = entry["product"] if is_scored else entry
                dev = abs(prod["harga"] - target["harga"]) / target["harga"] * 100.0 if target["harga"] > 0 else 0.0
                devs.append(dev)
                if prod["kategori"] == target["kategori"]:
                    same_cat += 1
                if dev <= BUDGET_TOLERANCE_PCT:
                    in_budget += 1
            count = len(items)
            return {
                "avg_price_dev_pct": round(sum(devs) / count, 1),
                "same_category_rate": round(same_cat / count * 100.0, 1),
                "within_budget_rate": round(in_budget / count * 100.0, 1),
            }

        return {
            "target": target,
            "weights": {
                "content_weight": round(cw, 2),
                "price_weight": round(pw, 2),
                "budget_tolerance_pct": BUDGET_TOLERANCE_PCT,
                "max_price_gap_pct": MAX_PRICE_GAP_PCT,
            },
            "recommendations": top_recs,
            "filtered_expensive_or_far_count": filtered_outliers,
            "used_fallback_pool": len(qualified) == 0,
            "comparison": {
                "ai": _metrics_for_items(top_recs, is_scored=True),
                "random": _metrics_for_items(random_sample, is_scored=False),
            },
            "total_candidates_available": len(candidates),
        }
