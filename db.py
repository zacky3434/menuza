import sqlite3
from datetime import date
from werkzeug.security import generate_password_hash

DB_NAME = "dapur_nusantara.db"


def get_db_connection():
    conn = sqlite3.connect(DB_NAME, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    conn.execute("PRAGMA busy_timeout = 30000;")
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db():
    conn = get_db_connection()
    cur = conn.cursor()

    # 1. Tabel Pengguna (chef & santri)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            nama_lengkap TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('chef', 'santri'))
        )
    """)

    # 2. Tabel Menu Masakan (Hanya 3 kategori: Takjil, Berkuah, Tidak Berkuah)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS recipes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nama TEXT NOT NULL,
            kategori TEXT NOT NULL CHECK(kategori IN ('Takjil', 'Berkuah', 'Tidak Berkuah')),
            gambar_url TEXT DEFAULT '',
            deskripsi TEXT DEFAULT '',
            sumber TEXT DEFAULT 'Lokal',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # 3. Tabel Jadwal Masak Harian
    cur.execute("""
        CREATE TABLE IF NOT EXISTS daily_menu (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tanggal TEXT NOT NULL,
            waktu_makan TEXT NOT NULL CHECK(waktu_makan IN ('Sarapan', 'Makan Siang', 'Makan Malam')),
            recipe_id INTEGER NOT NULL,
            catatan_chef TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'Direncanakan'
                CHECK(status IN ('Direncanakan', 'Sedang Dimasak', 'Siap Disajikan')),
            is_published INTEGER NOT NULL DEFAULT 0,
            published_at TIMESTAMP,
            updated_by TEXT DEFAULT 'Chef',
            UNIQUE(tanggal, waktu_makan),
            FOREIGN KEY (recipe_id) REFERENCES recipes(id) ON DELETE CASCADE
        )
    """)

    # 4. Tabel Usulan Menu Santri
    cur.execute("""
        CREATE TABLE IF NOT EXISTS menu_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            recipe_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            waktu_makan TEXT NOT NULL CHECK(waktu_makan IN ('Sarapan', 'Makan Siang', 'Makan Malam')),
            alasan TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'Menunggu'
                CHECK(status IN ('Menunggu', 'Disetujui', 'Ditolak')),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (recipe_id) REFERENCES recipes(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    # 5. Tabel Voting Santri
    cur.execute("""
        CREATE TABLE IF NOT EXISTS request_votes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            request_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            UNIQUE(request_id, user_id),
            FOREIGN KEY (request_id) REFERENCES menu_requests(id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    """)

    # 6. Tabel Cache Foto Otomatis (Dibagi ke semua worker Gunicorn)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS photo_cache (
            nama_key TEXT PRIMARY KEY,
            gambar_url TEXT DEFAULT '',
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Seed Akun Default
    cur.execute("SELECT COUNT(*) FROM users")
    if cur.fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO users (username, password_hash, nama_lengkap, role) VALUES (?, ?, ?, ?)",
            [
                ("chef", generate_password_hash("chef123"), "Chef Hendra (Kepala Dapur)", "chef"),
                ("santri", generate_password_hash("santri123"), "Ahmad (Santri Piket)", "santri"),
                ("santri2", generate_password_hash("santri123"), "Fajar (Santri Asrama)", "santri"),
            ],
        )

    # Seed Menu Awal
    cur.execute("SELECT COUNT(*) FROM recipes")
    if cur.fetchone()[0] == 0:
        menu_awal = [
            ("Kolak Pisang Ubi", "Takjil", "", "Sajian manis hangat berkuah santan dan gula aren."),
            ("Es Buah Segar", "Takjil", "", "Campuran buah segar dengan sirup dan susu dingin."),
            ("Bubur Kacang Hijau", "Takjil", "", "Bubur kacang hijau lembut dengan santan gurih."),
            ("Soto Ayam Koya", "Berkuah", "", "Kuah kuning segar dengan ayam suwir dan taburan koya."),
            ("Rawon Daging", "Berkuah", "", "Sup daging berkuah hitam gurih dengan tauge pendek."),
            ("Sayur Sop Bakso", "Berkuah", "", "Sup bening berisi wortel, kentang, buncis, dan bakso."),
            ("Rendang Daging", "Tidak Berkuah", "", "Olahan daging berbumbu rempah kering yang kaya rasa."),
            ("Ayam Goreng Lengkuas", "Tidak Berkuah", "", "Ayam goreng gurih dengan serundeng lengkuas renyah."),
            ("Nasi Liwet Teri", "Tidak Berkuah", "", "Nasi gurih aromatik dengan taburan ikan teri goreng."),
        ]
        cur.executemany(
            "INSERT INTO recipes (nama, kategori, gambar_url, deskripsi) VALUES (?, ?, ?, ?)",
            menu_awal,
        )

    # Seed Jadwal Hari Ini
    today_str = date.today().isoformat()
    cur.execute("SELECT COUNT(*) FROM daily_menu WHERE tanggal = ?", (today_str,))
    if cur.fetchone()[0] == 0:
        rows = {row["nama"]: row["id"] for row in cur.execute("SELECT id, nama FROM recipes").fetchall()}
        default_schedule = [
            (today_str, "Sarapan", rows.get("Bubur Kacang Hijau", 3), "Siap diambil di ruang makan.", "Siap Disajikan", 1, "Chef Hendra"),
            (today_str, "Makan Siang", rows.get("Soto Ayam Koya", 4), "Koya tersedia di meja sebelah.", "Sedang Dimasak", 1, "Chef Hendra"),
            (today_str, "Makan Malam", rows.get("Ayam Goreng Lengkuas", 8), "", "Direncanakan", 0, "Chef Hendra"),
        ]
        cur.executemany("""
            INSERT OR IGNORE INTO daily_menu
            (tanggal, waktu_makan, recipe_id, catatan_chef, status, is_published, published_at, updated_by)
            VALUES (?, ?, ?, ?, ?, ?, CASE WHEN ? = 1 THEN CURRENT_TIMESTAMP ELSE NULL END, ?)
        """, [(t, w, r, c, s, p, p, u) for (t, w, r, c, s, p, u) in default_schedule])

    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()
    print("Database dapur_nusantara.db siap (WAL aktif).")