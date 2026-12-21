"""Launch the app server and open the catalog in the default browser."""

from __future__ import annotations

import webbrowser

from backend.app import AppHandler, create_server


def main() -> None:
    server = create_server(port=0)
    host, port = server.server_address[:2]
    url = f"http://{host}:{port}"

    print(f"Murah Murih Mart berjalan di {url}", flush=True)
    print(f"Total produk: {len(AppHandler.recommender.products)}", flush=True)
    print("Tekan Ctrl+C untuk menghentikan aplikasi.")
    if not webbrowser.open_new_tab(url):
        print(f"Browser tidak terbuka otomatis. Kunjungi {url}")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nAplikasi dihentikan.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
