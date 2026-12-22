import os
import sqlite3
import secrets
from functools import wraps
from flask import Flask, request, redirect, url_for, render_template_string, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "store.db")
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", secrets.token_hex(32))
ADMIN_USER = os.environ.get("ADMIN_USER", "admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "GantiPassword123!")
WHATSAPP = os.environ.get("WHATSAPP", "6281234567890")
ALLOWED = {"png", "jpg", "jpeg", "webp"}

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as con:
        con.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            price INTEGER NOT NULL,
            stock INTEGER NOT NULL DEFAULT 0,
            description TEXT DEFAULT '',
            image TEXT DEFAULT ''
        )
        """)

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

STYLE = """
<style>
*{box-sizing:border-box}
body{margin:0;background:#071426;color:#eef6ff;font-family:Arial,sans-serif}
header{padding:22px;background:#102a46;display:flex;justify-content:space-between;align-items:center}
header h1{margin:0;color:#70e8ff;font-size:22px}
main{max-width:1000px;margin:auto;padding:22px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:18px}
.card{background:#102a46;border:1px solid #1b4266;border-radius:16px;padding:16px}
.card img{width:100%;height:170px;object-fit:cover;border-radius:10px}
button,.btn{background:#16bfff;color:#061426;padding:11px 16px;border:0;border-radius:9px;font-weight:bold;text-decoration:none;display:inline-block}
input,textarea{width:100%;padding:12px;margin:7px 0 14px;border-radius:8px;border:1px solid #34516d;background:#071426;color:white}
label{color:#b9d2e8}
.price{color:#70e8ff;font-size:20px;font-weight:bold}
a{color:#70e8ff}
small{color:#9bb2c9}
</style>
"""

@app.route("/")
def home():
    with db() as con:
        products = con.execute("SELECT * FROM products ORDER BY id DESC").fetchall()
    return render_template_string("""
    <!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>My Store</title>""" + STYLE + """</head><body>
    <header><h1>MY STORE</h1><a href="/admin">Admin</a></header>
    <main><h2>Produk Pilihan</h2><div class="grid">
    {% for p in products %}
      <div class="card">
        {% if p.image %}<img src="/uploads/{{p.image}}">{% endif %}
        <h3>{{p.name}}</h3><p>{{p.description}}</p>
        <div class="price">Rp {{ "{:,}".format(p.price).replace(",",".") }}</div>
        <small>Stok: {{p.stock}}</small><p>
        <a class="btn" href="/order/{{p.id}}">Pesan via WhatsApp</a></p>
      </div>
    {% else %}<p>Belum ada produk. Silakan tambah produk melalui Admin.</p>{% endfor %}
    </div></main></body></html>
    """, products=products)

@app.route("/order/<int:product_id>")
def order(product_id):
    with db() as con:
        p = con.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
    if not p:
        return "Produk tidak ditemukan", 404
    from urllib.parse import quote
    message = quote(f"Halo, saya ingin memesan {p['name']} seharga Rp {p['price']:,}")
    return redirect(f"https://wa.me/{WHATSAPP}?text={message}")

@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    from flask import send_from_directory
    return send_from_directory(UPLOAD_DIR, filename)

@app.route("/login", methods=["GET","POST"])
def login():
    error = ""
    if request.method == "POST":
        if request.form.get("username") == ADMIN_USER and check_password_hash(
            generate_password_hash(ADMIN_PASSWORD), request.form.get("password","")
        ):
            session["admin"] = True
            return redirect(url_for("admin"))
        error = "Username atau password salah."
    return render_template_string("""
    <!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1">
    """ + STYLE + """</head><body><main><div class="card"><h2>Admin Login</h2>
    <p>{{error}}</p><form method="post">
    <label>Username</label><input name="username" required>
    <label>Password</label><input type="password" name="password" required>
    <button>Masuk</button></form><a href="/">Kembali ke toko</a>
    </div></main></body></html>""", error=error)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

@app.route("/admin", methods=["GET","POST"])
@admin_required
def admin():
    message = ""
    if request.method == "POST":
        name = request.form.get("name","").strip()
        description = request.form.get("description","").strip()
        try:
            price = int(request.form.get("price","0"))
            stock = int(request.form.get("stock","0"))
        except ValueError:
            price, stock = -1, -1
        if not name or price < 0 or stock < 0:
            message = "Periksa nama, harga, dan stok."
        else:
            image_name = ""
            file = request.files.get("image")
            if file and file.filename:
                original = secure_filename(file.filename)
                ext = original.rsplit(".",1)[-1].lower() if "." in original else ""
                if ext not in ALLOWED:
                    message = "Format gambar harus JPG, PNG, atau WEBP."
                else:
                    image_name = secrets.token_hex(12) + "." + ext
                    file.save(os.path.join(UPLOAD_DIR, image_name))
            if not message:
                with db() as con:
                    con.execute(
                        "INSERT INTO products(name,price,stock,description,image) VALUES(?,?,?,?,?)",
                        (name,price,stock,description,image_name)
                    )
                message = "Produk berhasil ditambahkan."
    with db() as con:
        products = con.execute("SELECT * FROM products ORDER BY id DESC").fetchall()
    return render_template_string("""
    <!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1">
    """ + STYLE + """</head><body><header><h1>ADMIN PANEL</h1><a href="/logout">Keluar</a></header>
    <main><div class="card"><h2>Tambah Produk</h2><p>{{message}}</p>
    <form method="post" enctype="multipart/form-data">
    <label>Nama produk</label><input name="name" required>
    <label>Harga (angka)</label><input type="number" name="price" min="0" required>
    <label>Stok</label><input type="number" name="stock" min="0" required>
    <label>Deskripsi</label><textarea name="description"></textarea>
    <label>Foto produk</label><input type="file" name="image" accept=".jpg,.jpeg,.png,.webp">
    <button>Tambah Produk</button></form></div>
    <h2>Daftar Produk</h2><div class="grid">
    {% for p in products %}<div class="card"><h3>{{p.name}}</h3>
    <p>Rp {{p.price}} | Stok {{p.stock}}</p></div>
    {% else %}<p>Belum ada produk.</p>{% endfor %}
    </div><p><a href="/">Lihat Toko</a></p></main></body></html>
    """, products=products, message=message)

init_db()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
