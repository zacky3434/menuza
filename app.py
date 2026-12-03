import csv
import io
import json
import os
import re
import time
from datetime import date
from functools import wraps
from html import escape

import requests
from flask import (
    Flask,
    Response,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash

from db import get_db_connection, init_db

app = Flask(__name__)
app.secret_key = "dapur-nusantara-rahasia-ganti-di-produksi"

# Hanya 3 kategori
KATEGORI_LIST = ["Takjil", "Berkuah", "Tidak Berkuah"]
TARGET_REFERENSI = 100
REF_CACHE_FILE = "ref_cache.json"

# Konfigurasi API indonesian-food-recipes
GITHUB_DATASET_API = "https://api.github.com/repos/ricotandrio/indonesian-food-recipes/contents/dataset"
LOCAL_FOOD_API_URL = os.environ.get("FOOD_API_URL", "").strip()

# Cache memori
_REF_CACHE = {"ts": 0, "items": [], "source": ""}
_IMAGE_CACHE = {}

WIKI_HEADERS = {
    "User-Agent": "DapurPeTIK-Flask/1.0 (Aplikasi Referensi Masakan; Python Requests)"
}

STOPWORDS_RESEP = {
    "resep", "cara", "membuat", "buat", "bikin", "enak", "lezat", "nikmat",
    "sederhana", "simpel", "simple", "praktis", "mudah", "spesial", "istimewa",
    "ala", "rumahan", "bumbu", "anti", "gagal", "super", "ekonomis", "hemat",
    "viral", "favorit", "keluarga", "khas", "asli", "mantap", "segar", "gurih",
    "pedas", "manis", "empuk", "renyah", "crispy", "krispi", "dan", "yang", "untuk"
}

CORE_FOOD_KEYWORDS = [
    "nasi goreng", "mie goreng", "bihun goreng", "kwetiau", "nasi uduk", "nasi kuning",
    "nasi liwet", "ayam goreng", "ayam bakar", "ayam kecap", "ayam geprek", "ayam rica",
    "opor ayam", "soto ayam", "soto daging", "soto betawi", "soto banjar", "soto",
    "rawon", "rendang", "bakso", "sate", "pempek", "gudeg", "gado-gado", "pecel",
    "sayur asem", "sayur lodeh", "sayur sop", "sup", "sop", "gulai", "tongseng",
    "semur", "balado", "orek tempe", "tempe mendoan", "tempe", "tahu", "telur",
    "ikan bakar", "ikan goreng", "pindang", "pepes", "udang", "cumi", "martabak",
    "bakwan", "risoles", "pastel", "lumpia", "perkedel", "kolak", "es buah",
    "es campur", "es cendol", "es dawet", "bubur kacang hijau", "bubur sumsum",
    "bubur ayam", "bubur", "klepon", "onde-onde", "serabi", "puding", "pisang goreng",
    "pisang", "kurma", "seblak", "coto", "laksa", "papeda"
]

MENU_CADANGAN_100 = [
    # 25 Takjil
    "Kolak Pisang Ubi", "Kolak Biji Salak", "Kolak Labu Kuning", "Es Buah Segar",
    "Es Campur Susu", "Es Cendol Dawet", "Es Cincau Gula Aren", "Es Kelapa Muda Jeruk",
    "Es Timun Suri", "Es Blewah Selasih", "Es Pisang Ijo", "Es Kuwut Melon",
    "Bubur Kacang Hijau", "Bubur Ketan Hitam", "Bubur Sumsum Gula Merah", "Bubur Mutiara Santan",
    "Puding Cokelat Vla", "Puding Lumut Pandan", "Kurma Susu Hangat", "Bakwan Sayur Renyah",
    "Bakwan Jagung Manis", "Tahu Isi Sayuran", "Pisang Goreng Crispy", "Risoles Sayur Mayo",
    "Pastel Isi Bihun",
    # 35 Berkuah
    "Soto Ayam Koya", "Soto Daging Bening", "Soto Santan Daging", "Soto Kikil Sapi",
    "Rawon Daging Sapi", "Sayur Sop Bakso", "Sayur Sop Ayam", "Sayur Sop Ceker",
    "Sayur Sop Makaroni", "Sayur Asem Segar", "Sayur Lodeh Labu Siam", "Sayur Lodeh Terong",
    "Sayur Bayam Jagung", "Sayur Bobor Bayam", "Sayur Daun Singkong Santan", "Opor Ayam Kuning",
    "Opor Ayam Putih", "Opor Telur Tahu", "Gulai Ayam Santan", "Gulai Nangka Muda",
    "Gulai Daging Sapi", "Gulai Ikan Kakap", "Kari Ayam Kentang", "Tongseng Daging Sapi",
    "Tongseng Ayam Kubis", "Bakso Sapi Kuah", "Bakso Ayam Kuah", "Sop Buntut Sapi",
    "Sop Iga Sapi", "Sop Ikan Kemangi", "Pindang Ikan Patin", "Garang Asem Ayam",
    "Seblak Kerupuk Kuah", "Mie Kuah Telur Sawi", "Tekwan Ikan Kuah",
    # 40 Tidak Berkuah
    "Rendang Daging Sapi", "Semur Daging Kecap", "Semur Tahu Tempe", "Empal Daging Goreng",
    "Dendeng Balado Kering", "Ayam Goreng Lengkuas", "Ayam Goreng Serundeng", "Ayam Goreng Mentega",
    "Ayam Bakar Kecap", "Ayam Bakar Madu", "Ayam Kecap Manis", "Ayam Geprek Sambal Bawang",
    "Ayam Rica Kemangi", "Ayam Suwir Pedas", "Sate Ayam Bumbu Kacang", "Nasi Goreng Kampung",
    "Nasi Goreng Telur Sosis", "Nasi Liwet Teri", "Nasi Uduk Gurih", "Nasi Kuning Komplit",
    "Mie Goreng Sayur", "Bihun Goreng Ayam", "Kwetiau Goreng Ayam", "Telur Balado Merah",
    "Telur Dadar Tebal", "Telur Ceplok Kecap", "Telur Orak-Arik Sayur", "Orek Tempe Basah",
    "Kering Tempe Kacang", "Tempe Bacem Manis", "Tempe Mendoan Hangat", "Tahu Bacem Gurih",
    "Tahu Goreng Tepung", "Perkedel Kentang Daging", "Ikan Goreng Sambal Tomat", "Ikan Bakar Kecap",
    "Ikan Tongkol Suwir Pedas", "Ikan Kembung Balado", "Tumis Kangkung Terasi", "Capcay Goreng Sayuran",
]

init_db()


# ================= HELPER FOTO OTOMATIS (CACHE SQLITE) =================

def bersihkan_nama_makanan(nama):
    teks = re.sub(r"\([^)]*\)", " ", str(nama or ""))
    teks = re.sub(r"[^a-zA-Z0-9\s-]", " ", teks)
    kata = [w for w in teks.split() if w.lower() not in STOPWORDS_RESEP and len(w) > 1]
    return " ".join(kata[:4]).strip()


def _valid_image_url(url):
    if not url:
        return False
    low = url.lower()
    if any(ext in low for ext in (".svg", ".gif", ".pdf", ".tif", ".webm", ".ogv")):
        return False
    if any(bad in low for bad in ("flag_of", "locator_map", "coat_of_arms", "logo", "icon", "blank")):
        return False
    return True


def _cari_wikipedia_id(query):
    try:
        resp = requests.get(
            "https://id.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "generator": "search",
                "gsrsearch": query,
                "gsrlimit": 3,
                "prop": "pageimages",
                "piprop": "thumbnail",
                "pithumbsize": 600,
                "format": "json",
            },
            headers=WIKI_HEADERS,
            timeout=5,
        )
        resp.raise_for_status()
        pages = resp.json().get("query", {}).get("pages", {})
        for page in sorted(pages.values(), key=lambda p: p.get("index", 99)):
            thumb = page.get("thumbnail", {}).get("source", "")
            if _valid_image_url(thumb):
                return thumb
    except Exception:
        pass
    return ""


def _cari_wikimedia_commons(query):
    try:
        resp = requests.get(
            "https://commons.wikimedia.org/w/api.php",
            params={
                "action": "query",
                "generator": "search",
                "gsrnamespace": 6,
                "gsrsearch": f"filetype:bitmap {query}",
                "gsrlimit": 3,
                "prop": "imageinfo",
                "iiprop": "url",
                "iiurlwidth": 600,
                "format": "json",
            },
            headers=WIKI_HEADERS,
            timeout=5,
        )
        resp.raise_for_status()
        pages = resp.json().get("query", {}).get("pages", {})
        for page in sorted(pages.values(), key=lambda p: p.get("index", 99)):
            info = (page.get("imageinfo") or [{}])[0]
            img_url = info.get("thumburl") or info.get("url") or ""
            if _valid_image_url(img_url):
                return img_url
    except Exception:
        pass
    return ""


def cari_foto_makanan_otomatis(nama):
    key = " ".join(str(nama or "").lower().split())
    if not key:
        return ""
    if key in _IMAGE_CACHE:
        return _IMAGE_CACHE[key]

    # 1. Cek cache permanen di SQLite
    conn = get_db_connection()
    cached = conn.execute(
        "SELECT gambar_url FROM photo_cache WHERE nama_key = ?", (key,)
    ).fetchone()
    if cached is not None:
        conn.close()
        _IMAGE_CACHE[key] = cached["gambar_url"]
        return cached["gambar_url"]

    # 2. Cari ke Wikipedia ID / Wikimedia Commons
    bersih = bersihkan_nama_makanan(nama)
    kata_list = bersih.split()

    kandidat = []
    if bersih:
        kandidat.append(bersih)
    if len(kata_list) > 2:
        kandidat.append(" ".join(kata_list[:2]))

    for kw in CORE_FOOD_KEYWORDS:
        if kw in key and kw not in [k.lower() for k in kandidat]:
            kandidat.append(kw)
            break

    hasil = ""
    for q in kandidat:
        hasil = _cari_wikipedia_id(q)
        if hasil:
            break

    if not hasil and kandidat:
        hasil = _cari_wikimedia_commons(kandidat[0])

    # 3. Simpan ke SQLite agar kunjungan berikutnya instan
    conn.execute(
        "INSERT OR REPLACE INTO photo_cache (nama_key, gambar_url) VALUES (?, ?)",
        (key, hasil),
    )
    conn.commit()
    conn.close()

    _IMAGE_CACHE[key] = hasil
    return hasil


# ================= HELPER KATEGORI & API GITHUB =================

def deteksi_kategori(nama_menu):
    teks = (nama_menu or "").lower()
    kata_takjil = (
        "kolak", "es ", "bubur", "takjil", "kurma", "puding", "pudding", "dawet",
        "cendol", "cincau", "klepon", "pisang", "onde", "kue", "bolu", "dadar gulung",
        "martabak manis", "ketan", "serabi", "kacang hijau", "biji salak", "setup",
        "wedang", "bajigur", "bandrek", "gorengan", "risol", "pastel", "bakwan", "tahu isi"
    )
    kata_berkuah = (
        "soto", "sup ", "sop ", "rawon", "sayur sop", "sayur asem", "sayur lodeh",
        "sayur bayam", "sayur bobor", "sayur daun", "sayur bening", "sayur santan",
        "kuah", "gulai", "gule", "kare", "kari", "coto", "laksa", "asem", "lodeh",
        "tongseng", "tekwan", "seblak", "mi rebus", "mie rebus", "sarden",
        "pindang ikan", "tomyam", "tom yam", "kimlo", "garang asem", "brongkos",
        "tengkleng", "opor"
    )
    if any(k in teks for k in kata_takjil):
        return "Takjil"
    if any(k in teks for k in kata_berkuah):
        return "Berkuah"
    return "Tidak Berkuah"


def parse_resep_list(raw):
    if not raw:
        return []
    if isinstance(raw, list):
        items = [str(x).strip() for x in raw]
    else:
        text = str(raw).replace("\\n", "\n").replace("--", "\n")
        items = [line.strip(" -•\t\r") for line in text.splitlines()]
    return [x for x in items if x]


def fetch_referensi_from_api(force_refresh=False):
    now = time.time()
    if not force_refresh and _REF_CACHE["items"] and (now - _REF_CACHE["ts"] < 1800):
        return _REF_CACHE["items"], _REF_CACHE["source"]

    # Cek cache file lokal (berlaku 24 jam agar cepat dan tahan restart)
    if not force_refresh and os.path.exists(REF_CACHE_FILE):
        try:
            if now - os.path.getmtime(REF_CACHE_FILE) < 86400:
                with open(REF_CACHE_FILE, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                if saved.get("items"):
                    _REF_CACHE.update({"ts": now, "items": saved["items"], "source": saved["source"]})
                    return saved["items"], saved["source"]
        except Exception:
            pass

    items = []
    source_label = ""
    seen_names = set()

    def add_item(nama, gambar="", deskripsi="", bahan=None, langkah=None):
        if len(items) >= TARGET_REFERENSI:
            return False
        nama_clean = " ".join(str(nama or "").split()).strip()
        if not nama_clean or nama_clean.lower() in seen_names:
            return False
        seen_names.add(nama_clean.lower())
        items.append({
            "nama": nama_clean,
            "kategori": deteksi_kategori(nama_clean),
            "gambar_url": str(gambar or "").strip(),
            "deskripsi": str(deskripsi or "").strip()[:140],
            "bahan": bahan or [],
            "langkah": langkah or [],
        })
        return True

    # Prioritas 1: Server API lokal (Bun) jika FOOD_API_URL diset
    if LOCAL_FOOD_API_URL:
        try:
            resp = requests.get(LOCAL_FOOD_API_URL, timeout=6)
            resp.raise_for_status()
            payload = resp.json()
            rows = payload.get("data", payload) if isinstance(payload, dict) else payload
            if isinstance(rows, list):
                for row in rows:
                    if len(items) >= TARGET_REFERENSI:
                        break
                    if isinstance(row, dict):
                        nama = row.get("title") or row.get("Title") or row.get("name") or row.get("nama")
                        img = row.get("image") or row.get("image_url") or row.get("thumb") or ""
                        desc = row.get("description") or row.get("deskripsi") or ""
                        bahan = parse_resep_list(
                            row.get("ingredients") or row.get("Ingredients") or row.get("bahan")
                        )
                        langkah = parse_resep_list(
                            row.get("steps") or row.get("Steps") or row.get("langkah") or row.get("directions")
                        )
                        add_item(nama, img, desc, bahan, langkah)
            if items:
                source_label = f"API Lokal ({LOCAL_FOOD_API_URL})"
        except Exception:
            pass

    # Prioritas 2: GitHub Contents API (ricotandrio/indonesian-food-recipes/dataset)
    if len(items) < TARGET_REFERENSI:
        try:
            headers = {"Accept": "application/vnd.github+json", "User-Agent": "DapurPeTIK-Flask"}
            resp = requests.get(GITHUB_DATASET_API, headers=headers, timeout=8)
            resp.raise_for_status()
            files = resp.json()

            if isinstance(files, list):
                data_files = [
                    f for f in files
                    if f.get("type") == "file"
                    and f.get("download_url")
                    and f.get("name", "").lower().endswith((".csv", ".json"))
                ]

                if data_files:
                    per_file_quota = max(15, (TARGET_REFERENSI // len(data_files)) + 5)

                    for df in data_files:
                        if len(items) >= TARGET_REFERENSI:
                            break
                        f_resp = requests.get(df["download_url"], headers=headers, timeout=10)
                        f_resp.raise_for_status()
                        fname = df["name"].lower()
                        added_from_file = 0

                        if fname.endswith(".json"):
                            parsed = f_resp.json()
                            rows = parsed.get("data", parsed) if isinstance(parsed, dict) else parsed
                            if isinstance(rows, list):
                                for row in rows:
                                    if added_from_file >= per_file_quota or len(items) >= TARGET_REFERENSI:
                                        break
                                    if isinstance(row, dict):
                                        nama = (
                                            row.get("Title") or row.get("title")
                                            or row.get("name") or row.get("nama")
                                            or row.get("Title Cleaned")
                                        )
                                        img = row.get("image") or row.get("Image") or row.get("image_url") or ""
                                        bahan = parse_resep_list(
                                            row.get("Ingredients") or row.get("ingredients")
                                            or row.get("Ingredients Cleaned") or row.get("bahan")
                                        )
                                        langkah = parse_resep_list(
                                            row.get("Steps") or row.get("steps")
                                            or row.get("langkah") or row.get("directions")
                                        )
                                        if add_item(nama, img, f"Referensi dari {df['name']}", bahan, langkah):
                                            added_from_file += 1

                        elif fname.endswith(".csv"):
                            reader = csv.DictReader(io.StringIO(f_resp.text))
                            for row in reader:
                                if added_from_file >= per_file_quota or len(items) >= TARGET_REFERENSI:
                                    break
                                nama = (
                                    row.get("Title") or row.get("title")
                                    or row.get("Title Cleaned") or row.get("name")
                                    or row.get("nama") or next(iter(row.values()), "")
                                )
                                img = row.get("Image") or row.get("image") or row.get("URL") or ""
                                if img and not img.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
                                    img = ""
                                bahan = parse_resep_list(
                                    row.get("Ingredients") or row.get("ingredients")
                                    or row.get("Ingredients Cleaned") or row.get("bahan")
                                )
                                langkah = parse_resep_list(
                                    row.get("Steps") or row.get("steps")
                                    or row.get("langkah") or row.get("directions")
                                )
                                if add_item(nama, img, f"Referensi dari {df['name']}", bahan, langkah):
                                    added_from_file += 1

            if items and not source_label:
                source_label = "GitHub: ricotandrio/indonesian-food-recipes"
        except Exception:
            pass

    # Lengkapi hingga tepat 100 menu bila data API kurang atau sedang offline
    if len(items) < TARGET_REFERENSI:
        api_count = len(items)
        for nama in MENU_CADANGAN_100:
            if len(items) >= TARGET_REFERENSI:
                break
            add_item(nama, "", "Menu referensi dapur.")
        if api_count == 0:
            source_label = "100 Menu Cadangan Offline (GitHub tidak terjangkau)"
        else:
            source_label = f"{source_label} + Pelengkap"

    _REF_CACHE["ts"] = now
    _REF_CACHE["items"] = items
    _REF_CACHE["source"] = source_label

    try:
        with open(REF_CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump({"items": items, "source": source_label}, f, ensure_ascii=False)
    except Exception:
        pass

    return items, source_label


def get_next_slot(daily_menus):
    published_slots = {m["waktu_makan"] for m in daily_menus if m["is_published"] == 1}
    for slot in ("Sarapan", "Makan Siang", "Makan Malam"):
        if slot not in published_slots:
            return slot
    return "Sarapan"


# ================= DECORATOR PEMISAH ROLE =================

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


def chef_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        if session.get("role") != "chef":
            flash("Halaman ini khusus untuk role Chef.", "error")
            return redirect(url_for("santri_dashboard"))
        return f(*args, **kwargs)
    return decorated


def santri_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        if session.get("role") != "santri":
            flash("Halaman ini khusus untuk role Santri.", "error")
            return redirect(url_for("chef_dashboard"))
        return f(*args, **kwargs)
    return decorated


# ================= AUTENTIKASI =================

@app.route("/")
@login_required
def index():
    if session.get("role") == "chef":
        return redirect(url_for("chef_dashboard"))
    return redirect(url_for("santri_dashboard"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        conn = get_db_connection()
        user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        conn.close()

        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["nama_lengkap"] = user["nama_lengkap"]
            session["role"] = user["role"]
            flash(f"Selamat datang, {user['nama_lengkap']}!", "success")
            return redirect(url_for("index"))
        flash("Username atau password salah.", "error")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Anda telah keluar dari aplikasi.", "info")
    return redirect(url_for("login"))


# =========================================================
#      NAVBAR: REFERENSI MENU (API GITHUB + FOTO AUTO)
# =========================================================

@app.route("/referensi")
@login_required
def referensi_menu():
    kategori_filter = request.args.get("kategori", "").strip()
    search_query = request.args.get("q", "").strip()
    search_lower = search_query.lower()
    force_refresh = request.args.get("refresh") == "1"
    page = request.args.get("page", 1, type=int)
    per_page = 12

    all_refs, source_label = fetch_referensi_from_api(force_refresh=force_refresh)

    searched = [
        item for item in all_refs
        if not search_lower or search_lower in item["nama"].lower()
    ]

    kategori_counts = {k: 0 for k in KATEGORI_LIST}
    for item in searched:
        if item["kategori"] in kategori_counts:
            kategori_counts[item["kategori"]] += 1

    if kategori_filter in KATEGORI_LIST:
        filtered = [item for item in searched if item["kategori"] == kategori_filter]
    else:
        filtered = searched

    total_filtered = len(filtered)
    total_pages = max(1, (total_filtered + per_page - 1) // per_page)
    page = max(1, min(page, total_pages))
    start_idx = (page - 1) * per_page
    paginated_refs = filtered[start_idx : start_idx + per_page]

    return render_template(
        "referensi_menu.html",
        referensi_list=paginated_refs,
        total_semua=len(searched),
        total_filtered=total_filtered,
        kategori_counts=kategori_counts,
        page=page,
        total_pages=total_pages,
        source_label=source_label,
        kategori_list=KATEGORI_LIST,
        kategori_filter=kategori_filter,
        search_query=search_query,
    )


@app.route("/api/foto-makanan")
@login_required
def api_foto_makanan():
    nama = request.args.get("nama", "").strip()
    kategori = request.args.get("kategori", "Tidak Berkuah").strip()
    foto_url = cari_foto_makanan_otomatis(nama)
    resp = jsonify({
        "nama": nama,
        "gambar_url": foto_url,
        "fallback_url": url_for("poster_preview", nama=nama, kategori=kategori),
    })
    resp.headers["Cache-Control"] = "public, max-age=86400"
    return resp


@app.route("/referensi/pakai", methods=["POST"])
@chef_required
def chef_pakai_referensi():
    nama = request.form.get("nama", "").strip()
    kategori = request.form.get("kategori", "Tidak Berkuah")
    gambar_url = request.form.get("gambar_url", "").strip()
    deskripsi = request.form.get("deskripsi", "").strip()
    waktu_makan = request.form.get("waktu_makan", "").strip()

    if kategori not in KATEGORI_LIST:
        kategori = "Tidak Berkuah"
    if not nama:
        flash("Nama masakan tidak valid.", "error")
        return redirect(url_for("referensi_menu"))

    if not gambar_url:
        gambar_url = cari_foto_makanan_otomatis(nama)

    conn = get_db_connection()
    existing = conn.execute("SELECT id, gambar_url FROM recipes WHERE LOWER(nama) = LOWER(?)", (nama,)).fetchone()
    if existing:
        recipe_id = existing["id"]
        if gambar_url and not existing["gambar_url"]:
            conn.execute("UPDATE recipes SET gambar_url = ? WHERE id = ?", (gambar_url, recipe_id))
    else:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO recipes (nama, kategori, gambar_url, deskripsi, sumber) VALUES (?, ?, ?, ?, 'GitHub API')",
            (nama, kategori, gambar_url, deskripsi),
        )
        recipe_id = cur.lastrowid

    if waktu_makan in ("Sarapan", "Makan Siang", "Makan Malam"):
        today_str = date.today().isoformat()
        conn.execute("""
            INSERT INTO daily_menu
            (tanggal, waktu_makan, recipe_id, catatan_chef, status, is_published, published_at, updated_by)
            VALUES (?, ?, ?, '', 'Direncanakan', 1, CURRENT_TIMESTAMP, ?)
            ON CONFLICT(tanggal, waktu_makan) DO UPDATE SET
                recipe_id = excluded.recipe_id,
                status = 'Direncanakan',
                is_published = 1,
                published_at = CURRENT_TIMESTAMP,
                updated_by = excluded.updated_by
        """, (today_str, waktu_makan, recipe_id, session.get("nama_lengkap")))
        conn.commit()
        conn.close()
        flash(f"📢 '{nama}' langsung DIPUBLISH ke {waktu_makan} untuk Santri!", "success")
        return redirect(url_for("chef_dashboard"))

    conn.commit()
    conn.close()
    flash(f"'{nama}' berhasil ditambahkan ke daftar menu Chef.", "success")
    return redirect(url_for("referensi_menu"))


@app.route("/referensi/usulkan", methods=["POST"])
@santri_required
def santri_usulkan_referensi():
    nama = request.form.get("nama", "").strip()
    kategori = request.form.get("kategori", "Tidak Berkuah")
    gambar_url = request.form.get("gambar_url", "").strip()
    waktu_makan = request.form.get("waktu_makan", "Makan Siang")

    if kategori not in KATEGORI_LIST:
        kategori = "Tidak Berkuah"
    if not nama or waktu_makan not in ("Sarapan", "Makan Siang", "Makan Malam"):
        flash("Data usulan tidak valid.", "error")
        return redirect(url_for("referensi_menu"))

    if not gambar_url:
        gambar_url = cari_foto_makanan_otomatis(nama)

    conn = get_db_connection()
    existing = conn.execute("SELECT id, gambar_url FROM recipes WHERE LOWER(nama) = LOWER(?)", (nama,)).fetchone()
    if existing:
        recipe_id = existing["id"]
        if gambar_url and not existing["gambar_url"]:
            conn.execute("UPDATE recipes SET gambar_url = ? WHERE id = ?", (gambar_url, recipe_id))
    else:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO recipes (nama, kategori, gambar_url, deskripsi, sumber) VALUES (?, ?, ?, '', 'GitHub API')",
            (nama, kategori, gambar_url),
        )
        recipe_id = cur.lastrowid

    cur = conn.cursor()
    cur.execute(
        "INSERT INTO menu_requests (recipe_id, user_id, waktu_makan, alasan) VALUES (?, ?, ?, 'Dari Referensi Menu')",
        (recipe_id, session["user_id"], waktu_makan),
    )
    req_id = cur.lastrowid
    cur.execute("INSERT OR IGNORE INTO request_votes (request_id, user_id) VALUES (?, ?)", (req_id, session["user_id"]))
    conn.commit()
    conn.close()

    flash(f"Usulan '{nama}' untuk {waktu_makan} berhasil dikirim ke Chef!", "success")
    return redirect(url_for("santri_dashboard"))


# =========================================================
#                   AREA KHUSUS ROLE CHEF
# =========================================================

@app.route("/chef")
@chef_required
def chef_dashboard():
    today_str = date.today().isoformat()
    kategori_filter = request.args.get("kategori", "").strip()

    conn = get_db_connection()

    daily_menus = conn.execute("""
        SELECT dm.*, r.nama AS recipe_nama, r.kategori, r.gambar_url
        FROM daily_menu dm
        JOIN recipes r ON dm.recipe_id = r.id
        WHERE dm.tanggal = ?
        ORDER BY CASE dm.waktu_makan
            WHEN 'Sarapan' THEN 1
            WHEN 'Makan Siang' THEN 2
            WHEN 'Makan Malam' THEN 3
        END
    """, (today_str,)).fetchall()

    query = "SELECT * FROM recipes WHERE 1=1"
    params = []
    if kategori_filter in KATEGORI_LIST:
        query += " AND kategori = ?"
        params.append(kategori_filter)
    query += " ORDER BY id DESC"
    recipes = conn.execute(query, params).fetchall()

    santri_requests = conn.execute("""
        SELECT mr.*, r.nama AS recipe_nama, r.kategori,
               u.nama_lengkap AS pengusul,
               COUNT(rv.id) AS total_vote
        FROM menu_requests mr
        JOIN recipes r ON mr.recipe_id = r.id
        JOIN users u ON mr.user_id = u.id
        LEFT JOIN request_votes rv ON rv.request_id = mr.id
        GROUP BY mr.id
        ORDER BY
            CASE mr.status WHEN 'Menunggu' THEN 1 WHEN 'Disetujui' THEN 2 ELSE 3 END,
            total_vote DESC,
            mr.created_at DESC
    """).fetchall()

    conn.close()

    draft_count = sum(1 for m in daily_menus if m["is_published"] == 0)
    next_slot = get_next_slot(daily_menus)

    return render_template(
        "chef_dashboard.html",
        today_str=today_str,
        daily_menus=daily_menus,
        draft_count=draft_count,
        next_slot=next_slot,
        recipes=recipes,
        santri_requests=santri_requests,
        kategori_list=KATEGORI_LIST,
        kategori_filter=kategori_filter,
    )


@app.route("/chef/quick-publish/<int:recipe_id>", methods=["POST"])
@chef_required
def chef_quick_publish(recipe_id):
    today_str = date.today().isoformat()
    waktu_makan = request.form.get("waktu_makan", "").strip()

    conn = get_db_connection()
    recipe = conn.execute("SELECT nama FROM recipes WHERE id = ?", (recipe_id,)).fetchone()
    if not recipe:
        conn.close()
        flash("Menu tidak ditemukan.", "error")
        return redirect(url_for("chef_dashboard"))

    if waktu_makan not in ("Sarapan", "Makan Siang", "Makan Malam"):
        existing = conn.execute(
            "SELECT waktu_makan, is_published FROM daily_menu WHERE tanggal = ?", (today_str,)
        ).fetchall()
        waktu_makan = get_next_slot(existing)

    conn.execute("""
        INSERT INTO daily_menu
        (tanggal, waktu_makan, recipe_id, catatan_chef, status, is_published, published_at, updated_by)
        VALUES (?, ?, ?, '', 'Direncanakan', 1, CURRENT_TIMESTAMP, ?)
        ON CONFLICT(tanggal, waktu_makan) DO UPDATE SET
            recipe_id = excluded.recipe_id,
            status = 'Direncanakan',
            is_published = 1,
            published_at = CURRENT_TIMESTAMP,
            updated_by = excluded.updated_by
    """, (today_str, waktu_makan, recipe_id, session.get("nama_lengkap")))
    conn.commit()
    conn.close()

    flash(f"📢 {recipe['nama']} langsung DIPUBLISH untuk {waktu_makan} ke Portal Santri!", "success")
    return redirect(url_for("chef_dashboard"))


@app.route("/chef/toggle-publish/<int:menu_id>", methods=["POST"])
@chef_required
def chef_toggle_publish(menu_id):
    conn = get_db_connection()
    menu = conn.execute("SELECT waktu_makan, is_published FROM daily_menu WHERE id = ?", (menu_id,)).fetchone()
    if not menu:
        conn.close()
        return redirect(url_for("chef_dashboard"))

    new_val = 0 if menu["is_published"] == 1 else 1
    conn.execute("""
        UPDATE daily_menu
        SET is_published = ?,
            published_at = CASE WHEN ? = 1 THEN CURRENT_TIMESTAMP ELSE NULL END,
            updated_by = ?
        WHERE id = ?
    """, (new_val, new_val, session.get("nama_lengkap"), menu_id))
    conn.commit()
    conn.close()

    flash(
        f"Menu {menu['waktu_makan']} {'DIPUBLISH ke Santri!' if new_val == 1 else 'ditarik ke Draft.'}",
        "success" if new_val == 1 else "info",
    )
    return redirect(url_for("chef_dashboard"))


@app.route("/chef/publish-all", methods=["POST"])
@chef_required
def chef_publish_all():
    today_str = date.today().isoformat()
    conn = get_db_connection()
    conn.execute("""
        UPDATE daily_menu
        SET is_published = 1, published_at = CURRENT_TIMESTAMP, updated_by = ?
        WHERE tanggal = ?
    """, (session.get("nama_lengkap"), today_str))
    conn.commit()
    conn.close()
    flash("Seluruh menu hari ini berhasil DIPUBLISH ke Portal Santri!", "success")
    return redirect(url_for("chef_dashboard"))


@app.route("/chef/update-status/<int:menu_id>", methods=["POST"])
@chef_required
def chef_update_status(menu_id):
    status = request.form.get("status")
    if status in ("Direncanakan", "Sedang Dimasak", "Siap Disajikan"):
        conn = get_db_connection()
        conn.execute(
            "UPDATE daily_menu SET status = ?, updated_by = ? WHERE id = ?",
            (status, session.get("nama_lengkap"), menu_id),
        )
        conn.commit()
        conn.close()
        flash(f"Status diperbarui: {status}.", "success")
    return redirect(url_for("chef_dashboard"))


@app.route("/chef/quick-note/<int:menu_id>", methods=["POST"])
@chef_required
def chef_quick_note(menu_id):
    catatan = request.form.get("catatan", "").strip()
    conn = get_db_connection()
    conn.execute(
        "UPDATE daily_menu SET catatan_chef = ?, updated_by = ? WHERE id = ?",
        (catatan, session.get("nama_lengkap"), menu_id),
    )
    conn.commit()
    conn.close()
    flash("Pesan cepat diperbarui.", "success")
    return redirect(url_for("chef_dashboard"))


@app.route("/chef/request/<int:req_id>/<action>", methods=["POST"])
@chef_required
def chef_handle_request(req_id, action):
    conn = get_db_connection()
    req_row = conn.execute("SELECT * FROM menu_requests WHERE id = ?", (req_id,)).fetchone()
    if req_row:
        if action == "publish_langsung":
            conn.execute("UPDATE menu_requests SET status = 'Disetujui' WHERE id = ?", (req_id,))
            today_str = date.today().isoformat()
            conn.execute("""
                INSERT INTO daily_menu
                (tanggal, waktu_makan, recipe_id, catatan_chef, status, is_published, published_at, updated_by)
                VALUES (?, ?, ?, 'Dipilih dari usulan santri', 'Direncanakan', 1, CURRENT_TIMESTAMP, ?)
                ON CONFLICT(tanggal, waktu_makan) DO UPDATE SET
                    recipe_id = excluded.recipe_id,
                    catatan_chef = excluded.catatan_chef,
                    status = 'Direncanakan',
                    is_published = 1,
                    published_at = CURRENT_TIMESTAMP,
                    updated_by = excluded.updated_by
            """, (today_str, req_row["waktu_makan"], req_row["recipe_id"], session.get("nama_lengkap")))
            flash(f"📢 Usulan santri langsung DIPUBLISH ke {req_row['waktu_makan']}!", "success")
        elif action == "tolak":
            conn.execute("UPDATE menu_requests SET status = 'Ditolak' WHERE id = ?", (req_id,))
            flash("Usulan ditolak.", "info")
        conn.commit()
    conn.close()
    return redirect(url_for("chef_dashboard"))


@app.route("/chef/resep/tambah", methods=["POST"])
@chef_required
def tambah_resep():
    nama = request.form.get("nama", "").strip()
    kategori = request.form.get("kategori", "Tidak Berkuah")
    gambar_url = request.form.get("gambar_url", "").strip()
    deskripsi = request.form.get("deskripsi", "").strip()

    if not nama or kategori not in KATEGORI_LIST:
        flash("Nama masakan dan kategori yang valid wajib diisi.", "error")
        return redirect(url_for("chef_dashboard"))

    if not gambar_url:
        gambar_url = cari_foto_makanan_otomatis(nama)

    conn = get_db_connection()
    conn.execute(
        "INSERT INTO recipes (nama, kategori, gambar_url, deskripsi) VALUES (?, ?, ?, ?)",
        (nama, kategori, gambar_url, deskripsi),
    )
    conn.commit()
    conn.close()

    flash(f"Menu '{nama}' ({kategori}) berhasil ditambahkan!", "success")
    return redirect(url_for("chef_dashboard"))

# =========================================================
#             RUTE DELETE & DETAIL RESEP
# =========================================================

@app.route("/chef/resep/hapus/<int:recipe_id>", methods=["POST"])
@chef_required
def hapus_resep(recipe_id):
    conn = get_db_connection()
    conn.execute("DELETE FROM recipes WHERE id = ?", (recipe_id,))
    conn.commit()
    conn.close()
    flash("Menu berhasil dihapus.", "info")
    return redirect(url_for("chef_dashboard"))


# =========================================================
#             RUTE CRUD DETAIL, EDIT, & HAPUS RESEP
# =========================================================

@app.route("/resep/<int:recipe_id>")
@login_required
def detail_resep(recipe_id):
    conn = get_db_connection()
    recipe = conn.execute("SELECT * FROM recipes WHERE id = ?", (recipe_id,)).fetchone()
    if not recipe:
        conn.close()
        flash("Menu masakan tidak ditemukan.", "error")
        return redirect(url_for("chef_dashboard" if session.get("role") == "chef" else "santri_dashboard"))

    scheduled = conn.execute("""
        SELECT waktu_makan, status, is_published, catatan_chef 
        FROM daily_menu 
        WHERE recipe_id = ? AND tanggal = ?
    """, (recipe_id, date.today().isoformat())).fetchall()
    conn.close()

    recipe_dict = dict(recipe)
    recipe_dict.setdefault("pulau", "Nusantara")
    recipe_dict.setdefault("daerah", "Indonesia")
    recipe_dict.setdefault("waktu_masak", "30 Menit")
    recipe_dict.setdefault("porsi", "5 Porsi")

    deskripsi_teks = recipe_dict.get("deskripsi", "")
    bahan_list = parse_resep_list(deskripsi_teks) if deskripsi_teks else ["Bahan masakan standar dapur"]
    langkah_list = [
        "Siapkan seluruh bahan baku yang diperlukan.",
        "Olah dan bumbui masakan sesuai porsi santri.",
        "Masak hingga matang dan sajikan pada jam makan."
    ]

    return render_template(
        "resep_detail.html",
        recipe=recipe_dict,
        scheduled=scheduled,
        base_porsi=5,
        bahan_list=bahan_list,
        langkah_list=langkah_list,
        pulau_list=["Jawa", "Sumatera", "Kalimantan", "Sulawesi", "Bali & Nusa Tenggara", "Maluku & Papua"],
        kategori_list=KATEGORI_LIST,
    )


@app.route("/chef/resep/edit/<int:recipe_id>", methods=["POST"])
@chef_required
def edit_resep(recipe_id):
    nama = request.form.get("nama", "").strip()
    kategori = request.form.get("kategori", "Tidak Berkuah")
    gambar_url = request.form.get("gambar_url", "").strip()
    deskripsi = request.form.get("deskripsi", "").strip()

    if not nama or kategori not in KATEGORI_LIST:
        flash("Nama masakan dan kategori valid wajib diisi.", "error")
        return redirect(url_for("detail_resep", recipe_id=recipe_id))

    if not gambar_url:
        gambar_url = cari_foto_makanan_otomatis(nama)

    conn = get_db_connection()
    conn.execute("""
        UPDATE recipes 
        SET nama = ?, kategori = ?, gambar_url = ?, deskripsi = ?
        WHERE id = ?
    """, (nama, kategori, gambar_url, deskripsi, recipe_id))
    conn.commit()
    conn.close()

    flash(f"Resep '{nama}' berhasil diperbarui!", "success")
    return redirect(url_for("detail_resep", recipe_id=recipe_id))

# =========================================================
#                   AREA KHUSUS ROLE SANTRI
# =========================================================

@app.route("/santri")
@santri_required
def santri_dashboard():
    today_str = date.today().isoformat()
    kategori_filter = request.args.get("kategori", "").strip()
    search_query = request.args.get("q", "").strip()
    uid = session["user_id"]

    conn = get_db_connection()

    published_menus = conn.execute("""
        SELECT dm.*, r.nama AS recipe_nama, r.kategori, r.gambar_url
        FROM daily_menu dm
        JOIN recipes r ON dm.recipe_id = r.id
        WHERE dm.tanggal = ? AND dm.is_published = 1
        ORDER BY CASE dm.waktu_makan
            WHEN 'Sarapan' THEN 1
            WHEN 'Makan Siang' THEN 2
            WHEN 'Makan Malam' THEN 3
        END
    """, (today_str,)).fetchall()

    all_recipes = conn.execute("SELECT id, nama, kategori FROM recipes ORDER BY kategori, nama").fetchall()

    query = "SELECT * FROM recipes WHERE 1=1"
    params = []
    if kategori_filter in KATEGORI_LIST:
        query += " AND kategori = ?"
        params.append(kategori_filter)
    if search_query:
        query += " AND nama LIKE ?"
        params.append(f"%{search_query}%")
    query += " ORDER BY id DESC"
    recipes = conn.execute(query, params).fetchall()

    santri_requests = conn.execute("""
        SELECT mr.*, r.nama AS recipe_nama, r.kategori,
               u.nama_lengkap AS pengusul,
               COUNT(rv.id) AS total_vote,
               MAX(CASE WHEN rv.user_id = ? THEN 1 ELSE 0 END) AS sudah_vote
        FROM menu_requests mr
        JOIN recipes r ON mr.recipe_id = r.id
        JOIN users u ON mr.user_id = u.id
        LEFT JOIN request_votes rv ON rv.request_id = mr.id
        GROUP BY mr.id
        ORDER BY
            CASE mr.status WHEN 'Menunggu' THEN 1 WHEN 'Disetujui' THEN 2 ELSE 3 END,
            total_vote DESC,
            mr.created_at DESC
    """, (uid,)).fetchall()

    conn.close()

    return render_template(
        "santri_dashboard.html",
        today_str=today_str,
        published_menus=published_menus,
        recipes=recipes,
        all_recipes=all_recipes,
        santri_requests=santri_requests,
        kategori_list=KATEGORI_LIST,
        kategori_filter=kategori_filter,
        search_query=search_query,
    )


@app.route("/santri/request-menu", methods=["POST"])
@santri_required
def santri_request_menu():
    recipe_id = request.form.get("recipe_id")
    nama_custom = request.form.get("nama_custom", "").strip()
    kategori = request.form.get("kategori", "Tidak Berkuah")
    waktu_makan = request.form.get("waktu_makan", "Makan Siang")
    alasan = request.form.get("alasan", "").strip()

    if waktu_makan not in ("Sarapan", "Makan Siang", "Makan Malam"):
        flash("Pilihan waktu makan tidak valid.", "error")
        return redirect(url_for("santri_dashboard"))

    conn = get_db_connection()

    # Jika santri mengetik nama masakan sendiri secara manual
    if nama_custom:
        existing = conn.execute(
            "SELECT id FROM recipes WHERE LOWER(nama) = LOWER(?)", (nama_custom,)
        ).fetchone()
        if existing:
            recipe_id = existing["id"]
        else:
            gambar_url = cari_foto_makanan_otomatis(nama_custom)
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO recipes (nama, kategori, gambar_url, deskripsi, sumber) VALUES (?, ?, ?, '', 'Usulan Santri')",
                (nama_custom, kategori if kategori in KATEGORI_LIST else "Tidak Berkuah", gambar_url),
            )
            recipe_id = cur.lastrowid
    elif not recipe_id:
        conn.close()
        flash("Silakan ketik nama masakan atau pilih dari daftar menu.", "error")
        return redirect(url_for("santri_dashboard"))

    cur = conn.cursor()
    cur.execute(
        "INSERT INTO menu_requests (recipe_id, user_id, waktu_makan, alasan) VALUES (?, ?, ?, ?)",
        (recipe_id, session["user_id"], waktu_makan, alasan),
    )
    req_id = cur.lastrowid
    cur.execute(
        "INSERT OR IGNORE INTO request_votes (request_id, user_id) VALUES (?, ?)",
        (req_id, session["user_id"]),
    )
    conn.commit()
    conn.close()

    flash("Usulan masakan berhasil dikirim ke Chef!", "success")
    return redirect(url_for("santri_dashboard"))


@app.route("/santri/vote/<int:req_id>", methods=["POST"])
@santri_required
def santri_vote_request(req_id):
    uid = session["user_id"]
    conn = get_db_connection()
    existing = conn.execute(
        "SELECT id FROM request_votes WHERE request_id = ? AND user_id = ?", (req_id, uid)
    ).fetchone()

    if existing:
        conn.execute("DELETE FROM request_votes WHERE id = ?", (existing["id"],))
        flash("Vote dibatalkan.", "info")
    else:
        conn.execute("INSERT INTO request_votes (request_id, user_id) VALUES (?, ?)", (req_id, uid))
        flash("Dukungan Anda tercatat!", "success")

    conn.commit()
    conn.close()
    return redirect(url_for("santri_dashboard"))


@app.route("/api/santri/menu-hari-ini")
@santri_required
def api_santri_menu_hari_ini():
    today_str = date.today().isoformat()
    conn = get_db_connection()
    rows = conn.execute("""
        SELECT dm.id, dm.waktu_makan, dm.recipe_id, dm.catatan_chef,
               dm.status, r.nama AS recipe_nama, r.kategori, r.gambar_url
        FROM daily_menu dm
        JOIN recipes r ON dm.recipe_id = r.id
        WHERE dm.tanggal = ? AND dm.is_published = 1
        ORDER BY CASE dm.waktu_makan
            WHEN 'Sarapan' THEN 1
            WHEN 'Makan Siang' THEN 2
            WHEN 'Makan Malam' THEN 3
        END
    """, (today_str,)).fetchall()
    conn.close()

    menus = []
    for row in rows:
        menus.append({
            "id": row["id"],
            "waktu_makan": row["waktu_makan"],
            "recipe_id": row["recipe_id"],
            "recipe_nama": row["recipe_nama"],
            "kategori": row["kategori"],
            "catatan_chef": row["catatan_chef"] or "",
            "status": row["status"],
            "gambar_url": row["gambar_url"] or "",
            "poster_url": url_for("recipe_poster", recipe_id=row["recipe_id"]),
        })

    return jsonify({"tanggal": today_str, "menus": menus})


# ================= POSTER SVG OTOMATIS =================

def build_poster_svg(nama, kategori):
    palettes = {
        "Takjil": ("#9333EA", "#EC4899"),
        "Berkuah": ("#0284C7", "#0D9488"),
        "Tidak Berkuah": ("#D97706", "#EA580C"),
    }
    c1, c2 = palettes.get(kategori, ("#059669", "#0D9488"))
    nama_safe = escape(nama or "Menu Masakan")
    kat_safe = escape(kategori or "Menu")

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="500" viewBox="0 0 800 500">
      <defs>
        <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stop-color="{c1}"/>
          <stop offset="100%" stop-color="{c2}"/>
        </linearGradient>
      </defs>
      <rect width="800" height="500" fill="url(#bg)"/>
      <circle cx="680" cy="90" r="130" fill="white" fill-opacity="0.08"/>
      <circle cx="120" cy="430" r="150" fill="white" fill-opacity="0.07"/>
      <circle cx="400" cy="195" r="88" fill="white" fill-opacity="0.16"/>
      <path d="M355 210 Q400 150 445 210 Z" fill="white" fill-opacity="0.92"/>
      <rect x="342" y="214" width="116" height="10" rx="5" fill="white"/>
      <circle cx="400" cy="172" r="7" fill="white"/>
      <rect x="290" y="305" width="220" height="34" rx="17" fill="black" fill-opacity="0.28"/>
      <text x="400" y="328" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="16" font-weight="700" fill="#FEF3C7">{kat_safe}</text>
      <text x="400" y="388" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif" font-size="32" font-weight="800" fill="white">{nama_safe}</text>
    </svg>"""


@app.route("/poster/<int:recipe_id>")
def recipe_poster(recipe_id):
    conn = get_db_connection()
    r = conn.execute("SELECT nama, kategori FROM recipes WHERE id = ?", (recipe_id,)).fetchone()
    conn.close()
    svg = build_poster_svg(r["nama"] if r else "Menu", r["kategori"] if r else "Tidak Berkuah")
    return Response(svg, mimetype="image/svg+xml")


@app.route("/poster-preview")
def poster_preview():
    nama = request.args.get("nama", "Menu")
    kategori = request.args.get("kategori", "Tidak Berkuah")
    return Response(build_poster_svg(nama, kategori), mimetype="image/svg+xml")


# =========================================================
#            RUTE INSTAN GANTI SLOT WAKTU MAKAN
# =========================================================

@app.route("/chef/ganti-slot/<int:menu_id>", methods=["POST"])
@chef_required
def chef_ganti_slot(menu_id):
    waktu_baru = request.form.get("waktu_makan", "").strip()
    if waktu_baru in ("Sarapan", "Makan Siang", "Makan Malam"):
        today_str = date.today().isoformat()
        conn = get_db_connection()

        # Ambil data menu saat ini
        old_menu = conn.execute("SELECT recipe_id, catatan_chef, status, is_published FROM daily_menu WHERE id = ?",
                                (menu_id,)).fetchone()
        if old_menu:
            # Pindahkan masakan ke slot waktu baru (Gunakan UPSERT jika slot sudah terisi)
            conn.execute("""
                INSERT INTO daily_menu
                (tanggal, waktu_makan, recipe_id, catatan_chef, status, is_published, published_at, updated_by)
                VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, ?)
                ON CONFLICT(tanggal, waktu_makan) DO UPDATE SET
                    recipe_id = excluded.recipe_id,
                    catatan_chef = excluded.catatan_chef,
                    status = excluded.status,
                    is_published = excluded.is_published,
                    updated_by = excluded.updated_by
            """, (today_str, waktu_baru, old_menu["recipe_id"], old_menu["catatan_chef"], old_menu["status"],
                  old_menu["is_published"], session.get("nama_lengkap")))

            # Hapus record lama jika berpindah slot
            conn.execute("DELETE FROM daily_menu WHERE id = ? AND waktu_makan != ?", (menu_id, waktu_baru))
            conn.commit()

        conn.close()
        flash(f"Slot waktu makan berhasil dipindahkan ke {waktu_baru}!", "success")
    return redirect(url_for("chef_dashboard"))

if __name__ == "__main__":
    app.run(debug=True)