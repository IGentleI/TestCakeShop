import html
import os
import sqlite3
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, quote_plus, urlparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "dessert_shop.db"


def init_db(db_path=DB_PATH):
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS desserts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT NOT NULL,
            price REAL NOT NULL CHECK(price > 0),
            quantity INTEGER NOT NULL CHECK(quantity >= 0),
            seller TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()


def list_desserts(db_path=DB_PATH):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT id, name, description, price, quantity, seller FROM desserts ORDER BY created_at DESC"
    ).fetchall()
    conn.close()
    return rows


def add_dessert(form, db_path=DB_PATH):
    name = form.get("name", [""])[0].strip()
    description = form.get("description", [""])[0].strip()
    seller = form.get("seller", [""])[0].strip()

    try:
        price = float(form.get("price", ["0"])[0])
        quantity = int(form.get("quantity", ["0"])[0])
    except ValueError:
        return "error", "Цена и количество должны быть числами."

    if not all([name, description, seller]):
        return "error", "Заполните все поля формы."
    if price <= 0 or quantity <= 0:
        return "error", "Цена и количество должны быть больше нуля."

    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        INSERT INTO desserts (name, description, price, quantity, seller, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (name, description, price, quantity, seller, datetime.utcnow().isoformat()),
    )
    conn.commit()
    conn.close()
    return "success", "Десерт добавлен в магазин!"


def buy_dessert(dessert_id, form, db_path=DB_PATH):
    try:
        amount = int(form.get("quantity", ["1"])[0])
    except ValueError:
        return "error", "Количество покупки должно быть числом."

    if amount <= 0:
        return "error", "Количество покупки должно быть больше нуля."

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    dessert = conn.execute(
        "SELECT id, name, quantity FROM desserts WHERE id = ?", (dessert_id,)
    ).fetchone()
    if dessert is None:
        conn.close()
        return "error", "Десерт не найден."
    if dessert["quantity"] < amount:
        conn.close()
        return "error", "Недостаточно товара на складе."

    conn.execute(
        "UPDATE desserts SET quantity = quantity - ? WHERE id = ?", (amount, dessert_id)
    )
    conn.commit()
    conn.close()
    return "success", f"Покупка успешна: {amount} шт. «{dessert['name']}»."


def render_index(message="", message_type="", db_path=DB_PATH):
    desserts = list_desserts(db_path)
    cards = ""
    for dessert in desserts:
        cards += f"""
        <article class='dessert-card'>
            <h3>{html.escape(dessert['name'])}</h3>
            <p>{html.escape(dessert['description'])}</p>
            <p><strong>Продавец:</strong> {html.escape(dessert['seller'])}</p>
            <p><strong>Цена:</strong> {dessert['price']:.2f} ₽</p>
            <p><strong>Остаток:</strong> {dessert['quantity']} шт.</p>
            <form class='buy-form' action='/buy/{dessert['id']}' method='post'>
                <input type='number' name='quantity' min='1' max='{dessert['quantity']}' value='1' required>
                <button type='submit'>Купить</button>
            </form>
        </article>
        """

    if not cards:
        cards = "<p>Пока нет десертов — добавьте первый лот!</p>"

    flash = (
        f"<div class='flash {message_type}'>{html.escape(message)}</div>" if message else ""
    )

    return f"""<!doctype html>
<html lang='ru'>
<head>
<meta charset='UTF-8'>
<meta name='viewport' content='width=device-width, initial-scale=1.0'>
<title>Sweet Market</title>
<link rel='stylesheet' href='/static/styles.css'>
</head>
<body>
<header>
<h1>🍰 Sweet Market</h1>
<p>Сайт для продажи и покупки десертов на Python</p>
</header>
<main>
{flash}
<section class='card'>
<h2>Продать десерт</h2>
<form class='grid-form' action='/sell' method='post'>
<input name='name' placeholder='Название десерта' required>
<input name='seller' placeholder='Имя продавца' required>
<input name='price' type='number' min='0.01' step='0.01' placeholder='Цена (₽)' required>
<input name='quantity' type='number' min='1' placeholder='Количество' required>
<textarea name='description' rows='3' placeholder='Описание' required></textarea>
<button type='submit'>Опубликовать</button>
</form>
</section>
<section>
<h2>Доступные десерты</h2>
<div class='dessert-grid'>
{cards}
</div>
</section>
</main>
</body>
</html>"""


class DessertHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        init_db()
        parsed = urlparse(self.path)
        if parsed.path == "/":
            params = parse_qs(parsed.query)
            msg = params.get("msg", [""])[0]
            mtype = params.get("type", [""])[0]
            body = render_index(msg, mtype).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if parsed.path == "/static/styles.css":
            css = (BASE_DIR / "static" / "styles.css").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/css; charset=utf-8")
            self.send_header("Content-Length", str(len(css)))
            self.end_headers()
            self.wfile.write(css)
            return

        self.send_error(404)

    def do_POST(self):
        init_db()
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8")
        form = parse_qs(raw)

        if self.path == "/sell":
            mtype, msg = add_dessert(form)
            self._redirect_with_message(mtype, msg)
            return

        if self.path.startswith("/buy/"):
            try:
                dessert_id = int(self.path.split("/buy/")[1])
            except ValueError:
                self._redirect_with_message("error", "Некорректный ID десерта.")
                return
            mtype, msg = buy_dessert(dessert_id, form)
            self._redirect_with_message(mtype, msg)
            return

        self.send_error(404)

    def _redirect_with_message(self, message_type, message):
        location = f"/?type={quote_plus(message_type)}&msg={quote_plus(message)}"
        self.send_response(303)
        self.send_header("Location", location)
        self.end_headers()


def run(host="0.0.0.0", port=5000):
    init_db()
    server = ThreadingHTTPServer((host, port), DessertHandler)
    print(f"Server started at http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    os.makedirs(BASE_DIR / "static", exist_ok=True)
    run()
