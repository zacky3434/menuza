import sqlite3
from werkzeug.security import generate_password_hash

DB_NAME = "dapur_nusantara.db"

REFERENSI_100_MENU = [
    # --- TAKJIL ---
    ("Kolak Pisang", "Takjil", "Kolak pisang kepok manis dengan kuah santan gula merah."),
    ("Kolak Biji Salak", "Takjil", "Biji salak dari ubi jalar disajikan dalam kuah gula merah manis."),
    ("Es Cendol", "Takjil", "Minuman manis cendol hijau disiram santan dan gula aren."),
    ("Es Teler", "Takjil", "Perpaduan alpukat, nangka, kelapa muda, dan susu kental manis."),
    ("Es Oyen", "Takjil", "Es campur khas Bandung dengan mutiara, alpukat, dan kelapa muda."),
    ("Es Buah", "Takjil", "Campuran buah-buahan segar dengan sirup manis dan es serut."),
    ("Es Campur", "Takjil", "Es serut berisikan cincau, tape, mutiara, dan syrup merah."),
    ("Bubur Sumsum", "Takjil", "Bubur tepung beras lembut disiram juruh gula merah."),
    ("Bubur Ketan Hitam", "Takjil", "Ketan hitam legit disajikan hangat dengan santan gurih."),
    ("Es Pisang Ijo", "Takjil", "Pisang dibalut adonan hijau khas Makassar dengan sirup merah."),
    ("Bubur Kacang Hijau", "Takjil", "Kacang hijau rebus empuk disajikan dengan santan dan jahe."),
    ("Es Doger", "Takjil", "Es serut merah muda dengan ketan hitam, tape, dan susu."),
    ("Es Kuwut", "Takjil", "Minuman kelapa muda khas Bali dipadu perasan jeruk nipis dan selasih."),
    ("Es Kopyor", "Takjil", "Minuman es dengan tekstur daging kelapa kopyor yang gurih."),
    ("Es Dawet Ayu", "Takjil", "Dawet khas Banjarnegara dengan aroma nangka dan gula aren."),
    ("Kolak Singkong", "Takjil", "Olahan singkong empuk dengan kuah santan gula merah."),
    ("Es Selasih", "Takjil", "Minuman dingin penyegar dengan biji selasih dan sirup melon."),
    ("Bubur Mutiara", "Takjil", "Sagu mutiara merah muda disajikan bersama kuah santan kental."),
    ("Puding Cokelat", "Takjil", "Puding cokelat lembut disajikan dengan fla vanila."),
    ("Kolak Ubi", "Takjil", "Potongan ubi manis dipadukan dengan kuah santan gurih."),

    # --- BERKUAH ---
    ("Soto Ayam Lamongan", "Berkuah", "Soto ayam khas Lamongan dengan taburan koya gurih."),
    ("Soto Daging Madura", "Berkuah", "Soto daging sapi kaya rempah dengan kuah bening gurih."),
    ("Soto Betawi", "Berkuah", "Soto daging dan jeroan dengan kuah santan susu yang kaya rasa."),
    ("Rawon Daging Sapi", "Berkuah", "Sup daging sapi khas Jawa Timur berkuah hitam kluwek."),
    ("Bakso Sapi Kuah", "Berkuah", "Bakso daging sapi kenyal disajikan dengan tahu dan kuah kaldu hangat."),
    ("Sayur Asem", "Berkuah", "Sayuran segar dengan kuah asam manis penyegar khas Sunda."),
    ("Sayur Lodeh", "Berkuah", "Sayuran komplit berkuah santan gurih dengan irisan cabai."),
    ("Sup Ayam Bening", "Berkuah", "Sup ayam empuk dengan kentang, wortel, dan bumbu rempah bening."),
    ("Sop Buntut", "Berkuah", "Buntut sapi empuk dipadu kuah rempah bening nan segar."),
    ("Tongseng Sapi", "Berkuah", "Gulai sapi kaya rempah dengan irisan kubis dan kecap manis."),
    ("Gulai Ayam", "Berkuah", "Ayam dimasak dalam kuah bumbu gulai santan kaya rempah."),
    ("Kare Ayam", "Berkuah", "Olahan ayam berkuah kare kuning khas Nusantara."),
    ("Sop Iga Sapi", "Berkuah", "Iga sapi rebus empuk berkaldu kaya rempah-rempah."),
    ("Sop Kambing", "Berkuah", "Daging kambing dimasak sup rempah bening harum dan hangat."),
    ("Soto Kudus", "Berkuah", "Soto khas Kudus berkuah bening disajikan dalam mangkuk kecil."),
    ("Soto Banjar", "Berkuah", "Soto khas Banjar beraroma kayu manis dan rempah rempah."),
    ("Soto Mie Bogor", "Berkuah", "Soto berisikan mie kuning, kikil, risol, dan kuah merah gurih."),
    ("Empal Gentong", "Berkuah", "Daging sapi khas Cirebon dimasak dalam gentong tanah liat."),
    ("Laksa Betawi", "Berkuah", "Olahan ketupat dan bihun berkuah santan kuning kaya rempah."),
    ("Tengkleng Sapi", "Berkuah", "Olahan tulang dan daging sapi berkuah gurih rempah kecap."),
    ("Tekwan Palembang", "Berkuah", "Olahan ikan tenggiri berbentuk kecil disajikan dalam kuah kaldu udang."),
    ("Model Palembang", "Berkuah", "Olahan tahu dibalut adonan ikan dipadu kuah kaldu bening."),
    ("Coto Makassar", "Berkuah", "Soto khas Makassar dengan kuah rempah kacang nan gurih."),
    ("Mie Kocok Bandung", "Berkuah", "Mie kuning dengan kikil sapi empuk dipadu kuah kaldu gurih."),
    ("Sayur Bening Bayam", "Berkuah", "Sayur bayam dan jagung manis berkuah kunci segar."),
    ("Sop Saudara", "Berkuah", "Sup daging khas Pangkep Makassar disajikan dengan perkedel."),
    ("Soto Padang", "Berkuah", "Soto daging garing garing berkuah rempah khas Minang."),
    ("Sop Seafood", "Berkuah", "Sup aneka hasil laut berkaldu gurih dan kaya nutrisi."),
    ("Soto Triwindu", "Berkuah", "Soto daging bening khas Solo dengan irisan paru garing."),
    ("Sop Senerek", "Berkuah", "Sup kacang merah dan daging sapi khas Magelang."),
    ("Soto Sokaraja", "Berkuah", "Soto daging sapi berkuah rempah dengan bumbu kacang gurih."),
    ("Gulai Kambing", "Berkuah", "Gulai daging kambing empuk berkuah santan rempah padat."),
    ("Sup Tomat Telur", "Berkuah", "Sup hangat campuran buah tomat segar dan kocokan telur."),
    ("Garang Asem Ayam", "Berkuah", "Olahan ayam kukus belimbing wuluh berkuah segar santan."),
    ("Soto Medan", "Berkuah", "Soto ayam/daging dengan kuah santan kuning gurih beraroma."),

    # --- TIDAK BERKUAH ---
    ("Nasi Goreng Spesial", "Tidak Berkuah", "Nasi goreng kecap dengan campuran telur, ayam, dan bakso."),
    ("Mie Goreng Jawa", "Tidak Berkuah", "Mie goreng basah khas Jawa dengan bumbu kemiri manis gurih."),
    ("Ayam Goreng Lengkuas", "Tidak Berkuah", "Ayam goreng dengan taburan serundeng lengkuas gurih garing."),
    ("Ayam Bakar Kecap", "Tidak Berkuah", "Ayam bakar dibumbui kecap manis dan rempah pilihan."),
    ("Ayam Geprek Sambal Bawang", "Tidak Berkuah", "Ayam krispi digeprek dengan sambal bawang segar pedas."),
    ("Rendang Daging Sapi", "Tidak Berkuah", "Daging sapi dimasak santan dan rempah khas Minang hingga legit."),
    ("Empal Gepuk", "Tidak Berkuah", "Daging sapi pipih bumbu manis gurih digoreng empuk."),
    ("Telur Balado", "Tidak Berkuah", "Telur rebus digoreng lalu ditumis dengan bumbu balado merah."),
    ("Perkedel Kentang", "Tidak Berkuah", "Olahan kentang lumat berbumbu digoreng celup telur."),
    ("Tempe Goreng Tepung", "Tidak Berkuah", "Tempe dibalut tepung bumbu daun bawang garing renyah."),
    ("Tahu Isi Goreng", "Tidak Berkuah", "Tahu goreng berisikan tumisan sayur renyah."),
    ("Tumis Kangkung Terasi", "Tidak Berkuah", "Kangkung segar ditumis dengan bumbu terasi gurih pedas."),
    ("Tumis Buncis Wortel", "Tidak Berkuah", "Buncis dan wortel ditumis dengan bumbu bawang sederhana."),
    ("Capcay Goreng", "Tidak Berkuah", "Aneka sayuran ditumis dengan saus tiram dan bakso."),
    ("Ayam Pop", "Tidak Berkuah", "Ayam rebus bumbu rempah khas Minang digoreng sebentar."),
    ("Dendeng Balado", "Tidak Berkuah", "Dendeng daging sapi renyah disiram sambal balado merah."),
    ("Ikan Bakar Jimbaran", "Tidak Berkuah", "Ikan segar dibakar dengan racikan bumbu khas Bali."),
    ("Ayam Goreng Kalasan", "Tidak Berkuah", "Ayam goreng bumbu air kelapa manis gurih aromatik."),
    ("Ayam Betutu", "Tidak Berkuah", "Ayam khas Bali dibumbui basa genep lalu dikukus empuk."),
    ("Bihun Goreng Spesial", "Tidak Berkuah", "Bihun ditumis dengan sayur, telur, dan irisan bakso."),
    ("Kwetiau Goreng Sapi", "Tidak Berkuah", "Kwetiau beras ditumis bumbu manis gurih dengan daging sapi."),
    ("Fu Yung Hai", "Tidak Berkuah", "Dadar telur tebal isi sayur dan daging disiram saus asam manis."),
    ("Nasi Uduk Gurih", "Tidak Berkuah", "Nasi dimasak santan aromatik dengan telur iris dan kering tempe."),
    ("Nasi Kuning Nusantara", "Tidak Berkuah", "Nasi gurih wangi kunyit disajikan dengan abon dan balado."),
    ("Nasi Liwet Sunda", "Tidak Berkuah", "Nasi berbumbu rempah dan ikan asin teri gurih."),
    ("Ayam Rica-Rica", "Tidak Berkuah", "Daging ayam ditumis bumbu pedas rica kemangi khas Manado."),
    ("Udang Balado Pedas", "Tidak Berkuah", "Udang segar tumis bumbu balado pedas manis."),
    ("Sambal Goreng Ati Kentang", "Tidak Berkuah", "Ati sapi dan kentang dadu ditumis bumbu balado santan."),
    ("Cumi Hitam Manado", "Tidak Berkuah", "Cumi segar dimasak dengan tinta alami dan bumbu rempah."),
    ("Ikan Asam Manis", "Tidak Berkuah", "Ikan garing disiram saus asam manis nan segar."),
    ("Pepes Tahu Kemangi", "Tidak Berkuah", "Tahu lumat dibumbui rempah dan kemangi dikukus dalam daun pisang."),
    ("Pepes Ikan Mas", "Tidak Berkuah", "Ikan mas bumbu rempah melimpah dikukus hingga duri lunak."),
    ("Telur Dadar Padang", "Tidak Berkuah", "Dadar telur tebal gurih berisi daun bawang dan kelapa sangrai."),
    ("Tumis Kacang Panjang", "Tidak Berkuah", "Kacang panjang iris ditumis dengan tempe dan cabai merah."),
    ("Tumis Tauge Tahu", "Tidak Berkuah", "Tauge segar ditumis bersama tahu putih dan daun bawang."),
    ("Ayam Penyet Sambal Terasi", "Tidak Berkuah", "Ayam goreng dimemarkan di atas sambal terasi pedas."),
    ("Bebek Goreng Madura", "Tidak Berkuah", "Daging bebek gurih disajikan bersama bumbu hitam khas Madura."),
    ("Orek Tempe Manis", "Tidak Berkuah", "Tempe potong kecil dimasak karamel kecap dan rempah."),
    ("Kentang Balado Mustofa", "Tidak Berkuah", "Stik kentang garing dibumbui balado manis pedas renyah."),
    ("Semur Daging Sapi", "Tidak Berkuah", "Daging sapi empuk dimasak kuah kecap pekat gurih."),
    ("Ayam Woku Belanga", "Tidak Berkuah", "Olahan ayam harum kemangi dan daun jeruk khas Manado."),
    ("Tumis Terong Balado", "Tidak Berkuah", "Terong ungu digoreng lalu ditumis bumbu sambal balado."),
    ("Sate Ayam Madura", "Tidak Berkuah", "Sate daging ayam bakar disiram bumbu kacang kental manis."),
    ("Sate Daging Maranggi", "Tidak Berkuah", "Sate sapi bumbu ketumbar manis dibakar harum."),
    ("Mie Goreng Aceh", "Tidak Berkuah", "Mie tebal dibumbui kari pekat nan gurih khas Aceh.")
]

def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    c = conn.cursor()

    c.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        nama_lengkap TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('chef', 'santri')),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS recipes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nama TEXT UNIQUE NOT NULL,
        kategori TEXT NOT NULL,
        gambar_url TEXT DEFAULT '',
        deskripsi TEXT DEFAULT '',
        sumber TEXT DEFAULT 'Dapur',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS daily_menu (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tanggal DATE NOT NULL,
        waktu_makan TEXT NOT NULL CHECK(waktu_makan IN ('Sarapan', 'Makan Siang', 'Makan Malam')),
        recipe_id INTEGER NOT NULL,
        catatan_chef TEXT DEFAULT '',
        status TEXT DEFAULT 'Direncanakan' CHECK(status IN ('Direncanakan', 'Sedang Dimasak', 'Siap Disajikan')),
        is_published INTEGER DEFAULT 0,
        published_at TIMESTAMP,
        updated_by TEXT DEFAULT '',
        FOREIGN KEY (recipe_id) REFERENCES recipes(id) ON DELETE CASCADE,
        UNIQUE(tanggal, waktu_makan)
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS menu_requests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        recipe_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        nama_pengusul TEXT DEFAULT '',
        waktu_makan TEXT NOT NULL CHECK(waktu_makan IN ('Sarapan', 'Makan Siang', 'Makan Malam')),
        alasan TEXT DEFAULT '',
        status TEXT DEFAULT 'Menunggu' CHECK(status IN ('Menunggu', 'Disetujui', 'Ditolak')),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (recipe_id) REFERENCES recipes(id) ON DELETE CASCADE,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    """)

    # Migrasi otomatis jika kolom nama_pengusul belum ada
    try:
        c.execute("ALTER TABLE menu_requests ADD COLUMN nama_pengusul TEXT DEFAULT ''")
    except sqlite3.OperationalError:
        pass

    c.execute("""
    CREATE TABLE IF NOT EXISTS request_votes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        request_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (request_id) REFERENCES menu_requests(id) ON DELETE CASCADE,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
        UNIQUE(request_id, user_id)
    )
    """)

    # Default Users
    users_data = [
        ("chef", generate_password_hash("chef123"), "Miftah (Chef PeTIK)", "chef"),
        ("santri", generate_password_hash("santri123"), "Santri PeTIK", "santri")
    ]
    for u, p, n, r in users_data:
        c.execute("""
            INSERT INTO users (username, password_hash, nama_lengkap, role)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(username) DO UPDATE SET nama_lengkap = excluded.nama_lengkap
        """, (u, p, n, r))

    current_count = c.execute("SELECT COUNT(*) FROM recipes").fetchone()[0]
    if current_count < 100:
        for nama, kat, desk in REFERENSI_100_MENU:
            c.execute("""
                INSERT OR IGNORE INTO recipes (nama, kategori, gambar_url, deskripsi, sumber)
                VALUES (?, ?, '', ?, 'Referensi 100 Menu')
            """, (nama, kat, desk))

    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    print("Database diperbarui dengan fitur nama pengusul manual!")