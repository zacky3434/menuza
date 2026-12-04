import os
from datetime import date
from functools import wraps

from flask import (
    Flask,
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
app.secret_key = "dapur-nusantara-rahasia-dapur"

KATEGORI_LIST = ["Takjil", "Berkuah", "Tidak Berkuah"]

init_db()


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


def get_next_slot(daily_menus):
    published_slots = {m["waktu_makan"] for m in daily_menus if m["is_published"] == 1}
    for slot in ("Sarapan", "Makan Siang", "Makan Malam"):
        if slot not in published_slots:
            return slot
    return "Sarapan"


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
#                    PANEL CHEF
# =========================================================

@app.route("/chef")
@chef_required
def chef_dashboard():
    today_str = date.today().isoformat()
    kategori_filter = request.args.get("kategori", "").strip()

    conn = get_db_connection()

    daily_menus = conn.execute("""
        SELECT dm.*, r.nama AS recipe_nama, r.kategori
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
               COALESCE(NULLIF(mr.nama_pengusul, ''), u.username) AS pengusul,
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


@app.route("/chef/ganti-slot/<int:menu_id>", methods=["POST"])
@chef_required
def chef_ganti_slot(menu_id):
    waktu_baru = request.form.get("waktu_makan", "").strip()
    if waktu_baru in ("Sarapan", "Makan Siang", "Makan Malam"):
        today_str = date.today().isoformat()
        conn = get_db_connection()
        old_menu = conn.execute("SELECT recipe_id, catatan_chef, status, is_published FROM daily_menu WHERE id = ?",
                                (menu_id,)).fetchone()
        if old_menu:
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

            conn.execute("DELETE FROM daily_menu WHERE id = ? AND waktu_makan != ?", (menu_id, waktu_baru))
            conn.commit()
        conn.close()

        msg = f"Slot dipindahkan ke {waktu_baru}!"
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return jsonify({"success": True, "message": msg, "waktu_makan": waktu_baru})

        flash(msg, "success")
    return redirect(url_for("chef_dashboard"))


@app.route("/chef/ganti-resep-menu/<int:menu_id>", methods=["POST"])
@chef_required
def chef_ganti_resep_menu(menu_id):
    recipe_id = request.form.get("recipe_id", type=int)
    if recipe_id:
        conn = get_db_connection()
        conn.execute("UPDATE daily_menu SET recipe_id = ?, updated_by = ? WHERE id = ?",
                     (recipe_id, session.get("nama_lengkap"), menu_id))
        conn.commit()
        conn.close()
        flash("Resep masakan berhasil diganti!", "success")
    return redirect(url_for("chef_dashboard"))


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
        existing = conn.execute("SELECT waktu_makan, is_published FROM daily_menu WHERE tanggal = ?",
                                (today_str,)).fetchall()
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

    flash(f"'{recipe['nama']}' langsung DIPUBLISH untuk {waktu_makan}!", "success")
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

    flash(f"Menu {menu['waktu_makan']} {'DIPUBLISH ke Santri!' if new_val == 1 else 'ditarik ke Draft.'}",
          "success" if new_val == 1 else "info")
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
    flash("Seluruh menu hari ini berhasil DIPUBLISH!", "success")
    return redirect(url_for("chef_dashboard"))


@app.route("/chef/update-status/<int:menu_id>", methods=["POST"])
@chef_required
def chef_update_status(menu_id):
    status = request.form.get("status")
    if status in ("Direncanakan", "Sedang Dimasak", "Siap Disajikan"):
        conn = get_db_connection()
        conn.execute("UPDATE daily_menu SET status = ?, updated_by = ? WHERE id = ?",
                     (status, session.get("nama_lengkap"), menu_id))
        conn.commit()
        conn.close()

        msg = f"Status diperbarui: {status}."
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return jsonify({"success": True, "message": msg, "status": status})

        flash(msg, "success")
    return redirect(url_for("chef_dashboard"))


@app.route("/chef/quick-note/<int:menu_id>", methods=["POST"])
@chef_required
def chef_quick_note(menu_id):
    catatan = request.form.get("catatan", "").strip()
    conn = get_db_connection()
    conn.execute("UPDATE daily_menu SET catatan_chef = ?, updated_by = ? WHERE id = ?",
                 (catatan, session.get("nama_lengkap"), menu_id))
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
            flash(f"Usulan santri langsung DIPUBLISH ke {req_row['waktu_makan']}!", "success")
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
    deskripsi = request.form.get("deskripsi", "").strip()

    if not nama or kategori not in KATEGORI_LIST:
        flash("Nama masakan dan kategori wajib diisi.", "error")
        return redirect(url_for("chef_dashboard"))

    conn = get_db_connection()
    conn.execute(
        "INSERT INTO recipes (nama, kategori, gambar_url, deskripsi, sumber) VALUES (?, ?, '', ?, 'Dapur')",
        (nama, kategori, deskripsi),
    )
    conn.commit()
    conn.close()

    flash(f"Menu '{nama}' ({kategori}) berhasil ditambahkan ke Daftar Menu Dapur!", "success")
    return redirect(url_for("chef_dashboard"))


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
#                    PORTAL SANTRI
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
        SELECT dm.*, r.nama AS recipe_nama, r.kategori
        FROM daily_menu dm
        JOIN recipes r ON dm.recipe_id = r.id
        WHERE dm.tanggal = ? AND dm.is_published = 1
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
    if search_query:
        query += " AND nama LIKE ?"
        params.append(f"%{search_query}%")
    query += " ORDER BY id DESC"
    recipes = conn.execute(query, params).fetchall()

    santri_requests = conn.execute("""
        SELECT mr.*, r.nama AS recipe_nama, r.kategori,
               COALESCE(NULLIF(mr.nama_pengusul, ''), u.username) AS pengusul,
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
        santri_requests=santri_requests,
        kategori_list=KATEGORI_LIST,
        kategori_filter=kategori_filter,
        search_query=search_query,
    )


@app.route("/santri/request-menu", methods=["POST"])
@santri_required
def santri_request_menu():
    nama_pengusul = request.form.get("nama_pengusul", "").strip()
    nama_masakan = request.form.get("nama_masakan", "").strip()
    kategori = request.form.get("kategori", "Tidak Berkuah")
    waktu_makan = request.form.get("waktu_makan", "Makan Siang")
    alasan = request.form.get("alasan", "").strip()

    if not nama_pengusul:
        flash("Nama santri pengusul wajib diisi.", "error")
        return redirect(url_for("santri_dashboard"))

    if not nama_masakan:
        flash("Nama masakan wajib diisi.", "error")
        return redirect(url_for("santri_dashboard"))

    if waktu_makan not in ("Sarapan", "Makan Siang", "Makan Malam"):
        flash("Waktu makan tidak valid.", "error")
        return redirect(url_for("santri_dashboard"))

    conn = get_db_connection()

    existing = conn.execute("SELECT id FROM recipes WHERE LOWER(nama) = LOWER(?)", (nama_masakan,)).fetchone()
    if existing:
        recipe_id = existing["id"]
    else:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO recipes (nama, kategori, gambar_url, deskripsi, sumber) VALUES (?, ?, '', '', 'Usulan Santri')",
            (nama_masakan, kategori if kategori in KATEGORI_LIST else "Tidak Berkuah"),
        )
        recipe_id = cur.lastrowid

    cur = conn.cursor()
    cur.execute(
        "INSERT INTO menu_requests (recipe_id, user_id, nama_pengusul, waktu_makan, alasan) VALUES (?, ?, ?, ?, ?)",
        (recipe_id, session["user_id"], nama_pengusul, waktu_makan, alasan),
    )
    req_id = cur.lastrowid
    cur.execute("INSERT OR IGNORE INTO request_votes (request_id, user_id) VALUES (?, ?)", (req_id, session["user_id"]))
    conn.commit()
    conn.close()

    flash(f"Usulan masakan '{nama_masakan}' oleh {nama_pengusul} berhasil dikirim ke Chef!", "success")
    return redirect(url_for("santri_dashboard"))


@app.route("/santri/vote/<int:req_id>", methods=["POST"])
@santri_required
def santri_vote_request(req_id):
    uid = session["user_id"]
    conn = get_db_connection()
    existing = conn.execute("SELECT id FROM request_votes WHERE request_id = ? AND user_id = ?",
                            (req_id, uid)).fetchone()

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
               dm.status, r.nama AS recipe_nama, r.kategori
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

    menus = [dict(row) for row in rows]
    return jsonify({"tanggal": today_str, "menus": menus})


if __name__ == "__main__":
    app.run(debug=True)