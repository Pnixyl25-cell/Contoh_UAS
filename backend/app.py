"""Zero-dependency HTTP server for AI Prediktif: Rekomendasi Barang Serupa."""

from __future__ import annotations

import json
import mimetypes
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from backend.database import (
    add_to_cart,
    clear_cart,
    delete_cart_item,
    fetch_all_products,
    fetch_cart,
    fetch_categories,
    init_db,
    update_cart_item_qty,
)
from backend.recommender import (
    DEFAULT_CONTENT_WEIGHT,
    DEFAULT_PRICE_WEIGHT,
    SubstitutionRecommender,
)

STATIC_DIR = BASE_DIR / "static"


class AppHandler(BaseHTTPRequestHandler):
    """Handles REST API endpoints and static web UI files."""

    recommender: SubstitutionRecommender

    def log_message(self, format: str, *args: Any) -> None:
        sys.stdout.write(f"[SERVER] {self.address_string()} - {format % args}\n")

    def _send_json(self, payload: Any, status: int = HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw) if raw.strip() else {}

    def _serve_static(self, req_path: str) -> None:
        rel = req_path.lstrip("/") or "index.html"
        target = (STATIC_DIR / rel).resolve()
        if not str(target).startswith(str(STATIC_DIR.resolve())) or not target.is_file():
            target = STATIC_DIR / "index.html"
        if not target.is_file():
            self._send_json({"error": "File tidak ditemukan."}, HTTPStatus.NOT_FOUND)
            return

        mime, _ = mimetypes.guess_type(str(target))
        content = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", f"{mime or 'application/octet-stream'}; charset=utf-8" if (mime or "").startswith("text/") or mime == "application/javascript" else (mime or "application/octet-stream"))
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        params = parse_qs(parsed.query)

        if path == "/api/products":
            query = params.get("q", [""])[0]
            category = params.get("category", [""])[0]
            out_of_stock = params.get("out_of_stock", ["false"])[0].lower() in {"1", "true", "yes"}
            sort_by = params.get("sort_by", ["default"])[0]
            products = fetch_all_products(
                query=query,
                category=category,
                out_of_stock_only=out_of_stock,
                sort_by=sort_by,
            )
            self._send_json({"products": products, "total": len(products)})
            return

        if path == "/api/categories":
            categories = fetch_categories()
            self._send_json({"categories": categories})
            return

        if path == "/api/cart":
            self._send_json(fetch_cart())
            return

        if path.startswith("/api/recommend/"):
            raw_id = path.removeprefix("/api/recommend/").strip("/")
            if not raw_id.isdigit():
                self._send_json({"error": "ID produk tidak valid."}, HTTPStatus.BAD_REQUEST)
                return
            product_id = int(raw_id)
            try:
                top_k = int(params.get("top_k", ["5"])[0])
                cw = float(params.get("content_weight", [str(DEFAULT_CONTENT_WEIGHT)])[0])
                pw = float(params.get("price_weight", [str(DEFAULT_PRICE_WEIGHT)])[0])
            except ValueError:
                self._send_json({"error": "Parameter rekomendasi tidak valid."}, HTTPStatus.BAD_REQUEST)
                return

            result = self.recommender.recommend(
                product_id=product_id,
                top_k=top_k,
                content_weight=cw,
                price_weight=pw,
                current_products=fetch_all_products(),
            )
            if not result:
                self._send_json({"error": "Produk tidak ditemukan."}, HTTPStatus.NOT_FOUND)
                return
            self._send_json(result)
            return

        if path == "/api/health":
            self._send_json({"status": "ok", "products_indexed": len(self.recommender.products)})
            return

        if path.startswith("/api/"):
            self._send_json({"error": "Endpoint tidak ditemukan."}, HTTPStatus.NOT_FOUND)
            return

        self._serve_static(path)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path != "/api/cart":
            self._send_json({"error": "Endpoint tidak ditemukan."}, HTTPStatus.NOT_FOUND)
            return

        try:
            body = self._read_json_body()
            product_id = int(body.get("product_id"))
            qty = int(body.get("qty", 1))
            is_ai = bool(body.get("is_ai_substitution", False))
            from_name = str(body.get("substituted_from_name", "") or "")
            sim_score = body.get("similarity_score")
            sim_score_val = float(sim_score) if sim_score is not None else None
        except (TypeError, ValueError, json.JSONDecodeError):
            self._send_json({"error": "Payload keranjang tidak valid."}, HTTPStatus.BAD_REQUEST)
            return

        ok, message, cart, unfulfilled_qty = add_to_cart(
            product_id=product_id,
            qty=qty,
            is_ai_substitution=is_ai,
            substituted_from_name=from_name,
            similarity_score=sim_score_val,
        )
        self._send_json(
            {
                "ok": ok,
                "message": message,
                "cart": cart,
                "unfulfilled_qty": unfulfilled_qty,
            },
            HTTPStatus.OK if ok else HTTPStatus.BAD_REQUEST,
        )

    def do_PATCH(self) -> None:
        parsed = urlparse(self.path)
        if not parsed.path.startswith("/api/cart/"):
            self._send_json({"error": "Endpoint tidak ditemukan."}, HTTPStatus.NOT_FOUND)
            return
        raw_id = parsed.path.removeprefix("/api/cart/").strip("/")
        if not raw_id.isdigit():
            self._send_json({"error": "ID item keranjang tidak valid."}, HTTPStatus.BAD_REQUEST)
            return

        try:
            body = self._read_json_body()
            qty = int(body.get("qty", 1))
        except (TypeError, ValueError, json.JSONDecodeError):
            self._send_json({"error": "Jumlah tidak valid."}, HTTPStatus.BAD_REQUEST)
            return

        ok, message, cart = update_cart_item_qty(int(raw_id), qty)
        self._send_json(
            {"ok": ok, "message": message, "cart": cart},
            HTTPStatus.OK if ok else HTTPStatus.BAD_REQUEST,
        )

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/cart":
            cart = clear_cart()
            self._send_json({"ok": True, "message": "Keranjang dikosongkan.", "cart": cart})
            return

        if parsed.path.startswith("/api/cart/"):
            raw_id = parsed.path.removeprefix("/api/cart/").strip("/")
            if not raw_id.isdigit():
                self._send_json({"error": "ID item keranjang tidak valid."}, HTTPStatus.BAD_REQUEST)
                return
            ok, message, cart = delete_cart_item(int(raw_id))
            self._send_json({"ok": ok, "message": message, "cart": cart})
            return

        self._send_json({"error": "Endpoint tidak ditemukan."}, HTTPStatus.NOT_FOUND)


def create_server(host: str = "127.0.0.1", port: int = 8000, force_reseed: bool = False) -> ThreadingHTTPServer:
    init_db(force_reseed=force_reseed)
    products = fetch_all_products()
    AppHandler.recommender = SubstitutionRecommender(products)
    return ThreadingHTTPServer((host, port), AppHandler)


if __name__ == "__main__":
    force = "--reseed" in sys.argv
    port = 8000
    for arg in sys.argv[1:]:
        if arg.startswith("--port="):
            port = int(arg.split("=", 1)[1])

    server = create_server(host="127.0.0.1", port=port, force_reseed=force)
    print(f"AI Prediktif berjalan di http://127.0.0.1:{port}")
    print(f"Total produk diindeks: {len(AppHandler.recommender.products)}")
    print("Tekan Ctrl+C untuk menghentikan server.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer dihentikan.")
        server.server_close()
