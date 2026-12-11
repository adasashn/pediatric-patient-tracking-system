import datetime
import tkinter as tk
from tkinter import messagebox, ttk

import bcrypt
import pyodbc

SERVER   = "localhost"
DATABASE = "PediatricPatientTracking"

# ─── Bağlantı ────────────────────────────────
def get_conn(database=DATABASE):
    return pyodbc.connect(
        f"DRIVER={{ODBC Driver 17 for SQL Server}};"
        f"SERVER={SERVER};"
        f"DATABASE={database};"
        "Trusted_Connection=yes;"
        "TrustServerCertificate=yes;",
        autocommit=True,
    )


def execute_sql(query, params=(), database=DATABASE):
    """INSERT / UPDATE / DELETE için — sonuç döndürmez."""
    with get_conn(database) as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)


def run_sql(script, database=DATABASE):
    """Parametresiz DDL / toplu SQL çalıştırır."""
    with get_conn(database) as conn:
        cursor = conn.cursor()
        cursor.execute(script)


def fetch_sql(query, params=(), database=DATABASE):
    """SELECT sorguları için satır listesi döndürür."""
    with get_conn(database) as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        if cursor.description is None:
            return []
        return [list(row) for row in cursor.fetchall()]


# ─── Şifreleme (bcrypt) ──────────────────────
def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


def check_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())


# ─── ID üreteci ──────────────────────────────
def next_id(prefix: str, table: str) -> str:
    rows = fetch_sql(f"SELECT id FROM dbo.{table} WHERE id LIKE ?", (f"{prefix}%",))
    nums = []
    for row in rows:
        try:
            nums.append(int(str(row[0]).replace(prefix, "")))
        except ValueError:
            pass
    return f"{prefix}{(max(nums) + 1 if nums else 1):03d}"


# ─────────────────────────────────────────────
#  VERİTABANI KURULUMU
# ─────────────────────────────────────────────
def initialize_database():
    run_sql(
        f"IF DB_ID(N'{DATABASE}') IS NULL CREATE DATABASE [{DATABASE}];",
        database="master",
    )

    run_sql("""
IF OBJECT_ID('dbo.users', 'U') IS NULL
CREATE TABLE dbo.users (
    id            INT IDENTITY(1,1) PRIMARY KEY,
    username      NVARCHAR(100)  NOT NULL UNIQUE,
    password_hash NVARCHAR(255)  NOT NULL,
    full_name     NVARCHAR(200)  NOT NULL,
    role          NVARCHAR(50)   NOT NULL DEFAULT N'admin',
    is_active     BIT            NOT NULL DEFAULT 1
);

IF OBJECT_ID('dbo.doctors', 'U') IS NULL
CREATE TABLE dbo.doctors (
    id          NVARCHAR(10)  PRIMARY KEY,
    first_name  NVARCHAR(100) NOT NULL,
    last_name   NVARCHAR(100) NOT NULL,
    gender      NVARCHAR(20),
    birth_date  DATE,
    specialty   NVARCHAR(100) NOT NULL,
    phone       NVARCHAR(30),
    email       NVARCHAR(100),
    title       NVARCHAR(60),
    start_date  DATE,
    school      NVARCHAR(200),
    status      NVARCHAR(20)  NOT NULL DEFAULT N'Aktif'
);

IF OBJECT_ID('dbo.guardians', 'U') IS NULL
CREATE TABLE dbo.guardians (
    id                NVARCHAR(10)  PRIMARY KEY,
    first_name        NVARCHAR(100) NOT NULL,
    last_name         NVARCHAR(100) NOT NULL,
    relation          NVARCHAR(30),
    national_id       NVARCHAR(20)  NOT NULL,
    phone             NVARCHAR(30)  NOT NULL,
    email             NVARCHAR(100),
    address           NVARCHAR(300),
    emergency_contact NVARCHAR(200),
    emergency_phone   NVARCHAR(30)
);

IF OBJECT_ID('dbo.patients', 'U') IS NULL
CREATE TABLE dbo.patients (
    id                NVARCHAR(10)  PRIMARY KEY,
    first_name        NVARCHAR(100) NOT NULL,
    last_name         NVARCHAR(100) NOT NULL,
    birth_date        DATE,
    gender            NVARCHAR(20),
    blood_type        NVARCHAR(10),
    guardian_id       NVARCHAR(10)  NOT NULL,
    allergy           NVARCHAR(300) NOT NULL DEFAULT N'Yok',
    chronic_disease   NVARCHAR(300) NOT NULL DEFAULT N'Yok',
    registration_date DATE,
    CONSTRAINT FK_patients_guardians
        FOREIGN KEY (guardian_id) REFERENCES dbo.guardians(id)
);

IF OBJECT_ID('dbo.assignments', 'U') IS NULL
CREATE TABLE dbo.assignments (
    id              NVARCHAR(10)  PRIMARY KEY,
    doctor_id       NVARCHAR(10)  NOT NULL,
    patient_id      NVARCHAR(10)  NOT NULL,
    assignment_date DATE,
    is_active       NVARCHAR(10)  NOT NULL DEFAULT N'Evet',
    notes           NVARCHAR(500),
    CONSTRAINT FK_assignments_doctors
        FOREIGN KEY (doctor_id) REFERENCES dbo.doctors(id),
    CONSTRAINT FK_assignments_patients
        FOREIGN KEY (patient_id) REFERENCES dbo.patients(id)
);

IF OBJECT_ID('dbo.examinations', 'U') IS NULL
CREATE TABLE dbo.examinations (
    id           NVARCHAR(10)  PRIMARY KEY,
    patient_id   NVARCHAR(10)  NOT NULL,
    doctor_id    NVARCHAR(10)  NOT NULL,
    exam_date    DATE,
    exam_time    NVARCHAR(10),
    complaint    NVARCHAR(500) NOT NULL,
    diagnosis    NVARCHAR(500) NOT NULL,
    treatment    NVARCHAR(500) NOT NULL,
    control_date DATE,
    status       NVARCHAR(30)  NOT NULL DEFAULT N'Tamamlandı',
    CONSTRAINT FK_examinations_patients
        FOREIGN KEY (patient_id) REFERENCES dbo.patients(id),
    CONSTRAINT FK_examinations_doctors
        FOREIGN KEY (doctor_id) REFERENCES dbo.doctors(id)
);
""")

    rows = fetch_sql("SELECT COUNT(*) FROM dbo.users WHERE username = N'admin'")
    if rows[0][0] == 0:
        hashed = hash_password("admin123")
        execute_sql(
            "INSERT INTO dbo.users (username, password_hash, full_name, role, is_active) "
            "VALUES (?, ?, N'Sistem Yöneticisi', N'admin', 1)",
            ("admin", hashed),
        )


def seed_sample_data():
    count = fetch_sql("SELECT COUNT(*) FROM dbo.doctors")[0][0]
    if count != 0:
        return

    # ── Doktorlar ─────────────────────────────
    doctors = [
        ("D001", "Ayşe",    "Kaya",     "Kadın", "1980-03-15", "Çocuk Hastalıkları",        "0532 111 2233", "ayse.kaya@klinik.com",     "Uzman Dr.",  "2010-09-01", "İstanbul Tıp Fak.",     "Aktif"),
        ("D002", "Mehmet",  "Demir",    "Erkek", "1975-07-22", "Çocuk Nörolojisi",           "0533 222 3344", "mehmet.demir@klinik.com",  "Doç. Dr.",   "2005-03-15", "Hacettepe Tıp Fak.",   "Aktif"),
        ("D003", "Zeynep",  "Çelik",    "Kadın", "1985-11-08", "Çocuk Kardiyolojisi",        "0534 333 4455", "zeynep.celik@klinik.com",  "Uzman Dr.",  "2015-06-20", "Ege Tıp Fak.",          "Aktif"),
        ("D004", "Ali",     "Yıldız",   "Erkek", "1978-04-30", "Çocuk Hastalıkları",         "0535 444 5566", "ali.yildiz@klinik.com",    "Prof. Dr.",  "2008-01-10", "Ankara Tıp Fak.",       "Aktif"),
        ("D005", "Fatma",   "Arslan",   "Kadın", "1990-09-12", "Çocuk Endokrinolojisi",      "0536 555 6677", "fatma.arslan@klinik.com",  "Uzman Dr.",  "2018-02-05", "Marmara Tıp Fak.",      "Aktif"),
        ("D006", "Burak",   "Özkan",    "Erkek", "1983-01-03", "Çocuk Gastroenterolojisi",   "0537 666 7788", "burak.ozkan@klinik.com",   "Uzman Dr.",  "2012-07-12", "Cerrahpaşa Tıp Fak.",  "Aktif"),
        ("D007", "Selin",   "Yurt",     "Kadın", "1988-06-19", "Çocuk Psikiyatrisi",         "0538 777 8899", "selin.yurt@klinik.com",    "Uzman Dr.",  "2016-09-08", "İzmir Katip Çelebi",   "Aktif"),
        ("D008", "Tarık",   "Bozkurt",  "Erkek", "1972-02-27", "Çocuk Cerrahisi",            "0539 888 9900", "tarik.bozkurt@klinik.com", "Prof. Dr.",  "2002-04-01", "Gazi Tıp Fak.",         "Aktif"),
        ("D009", "Merve",   "Şen",      "Kadın", "1991-10-14", "Çocuk Hastalıkları",         "0530 999 0011", "merve.sen@klinik.com",     "Uzman Dr.",  "2019-03-20", "Akdeniz Tıp Fak.",      "Aktif"),
        ("D010", "Onur",    "Aktaş",    "Erkek", "1986-05-05", "Çocuk Romatolojisi",         "0531 000 1122", "onur.aktas@klinik.com",    "Doç. Dr.",   "2014-10-14", "Hacettepe",             "Aktif"),
        ("D011", "Gülşen",  "Koç",      "Kadın", "1979-08-23", "Çocuk Nefrolojisi",          "0532 111 3344", "gulsen.koc@klinik.com",    "Doç. Dr.",   "2009-06-06", "İstanbul Tıp Fak.",     "Aktif"),
        ("D012", "Cengiz",  "Acar",     "Erkek", "1984-12-11", "Çocuk Hastalıkları",         "0533 222 4455", "cengiz.acar@klinik.com",   "Uzman Dr.",  "2013-11-22", "Selçuk Tıp Fak.",       "Aktif"),
        ("D013", "Hülya",   "Güneş",    "Kadın", "1993-03-07", "Çocuk Hastalıkları",         "0534 333 5566", "hulya.gunes@klinik.com",   "Uzman Dr.",  "2021-01-09", "Mersin Tıp Fak.",       "Aktif"),
        ("D014", "Serhat",  "Kılıç",    "Erkek", "1977-07-18", "Çocuk Onkolojisi",           "0535 444 6677", "serhat.kilic@klinik.com",  "Prof. Dr.",  "2006-05-17", "Ankara Tıp Fak.",       "Aktif"),
        ("D015", "Pınar",   "Erdal",    "Kadın", "1989-11-29", "Çocuk Hematolojisi",         "0536 555 7788", "pinar.erdal@klinik.com",   "Uzman Dr.",  "2017-08-03", "Çukurova Tıp Fak.",    "Aktif"),
    ]
    for d in doctors:
        execute_sql(
            "INSERT INTO dbo.doctors VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", d)

    # ── Veliler ───────────────────────────────
    guardians = [
        ("V001", "Hasan",   "Şahin",    "Baba", "12345678901", "0541 100 0001", "hasan.sahin@gmail.com",     "Atatürk Cad. No:5 D:3 Mezitli/Mersin",        "Şule Şahin",      "0541 200 0001"),
        ("V002", "Emine",   "Kurt",     "Anne", "23456789012", "0542 100 0002", "emine.kurt@gmail.com",      "İnönü Sok. No:12 D:7 Seyhan/Adana",            "Kemal Kurt",      "0542 200 0002"),
        ("V003", "Mustafa", "Öztürk",   "Baba", "34567890123", "0543 100 0003", "mustafa.ozturk@hotmail.com","Cumhuriyet Mah. No:8 D:1 Bornova/İzmir",       "Aysel Öztürk",    "0543 200 0003"),
        ("V004", "Elif",    "Yılmaz",   "Anne", "45678901234", "0544 100 0004", "elif.yilmaz@outlook.com",   "Gazi Blv. No:22 D:5 Çankaya/Ankara",           "Tarık Yılmaz",    "0544 200 0004"),
        ("V005", "Serkan",  "Polat",    "Baba", "56789012345", "0545 100 0005", "serkan.polat@gmail.com",    "Bağlar Sok. No:3 D:2 Kadıköy/İstanbul",        "Nuray Polat",     "0545 200 0005"),
        ("V006", "Gülay",   "Aydın",    "Anne", "67890123456", "0546 100 0006", "gulay.aydin@gmail.com",     "Çarşı Cad. No:17 D:4 Osmangazi/Bursa",         "Rıza Aydın",      "0546 200 0006"),
        ("V007", "Tamer",   "Doğan",    "Baba", "78901234567", "0547 100 0007", "tamer.dogan@yahoo.com",     "Yeni Mah. No:9 D:6 Selçuklu/Konya",            "Serpil Doğan",    "0547 200 0007"),
        ("V008", "Serap",   "Erdoğan",  "Anne", "89012345678", "0548 100 0008", "serap.erdogan@gmail.com",   "Kızılay Cad. No:4 D:8 Toroslar/Mersin",        "Bülent Erdoğan",  "0548 200 0008"),
        ("V009", "Murat",   "Çetin",    "Baba", "90123456789", "0549 100 0009", "murat.cetin@gmail.com",     "Liman Mah. No:6 Akdeniz/Mersin",               "Derya Çetin",     "0549 200 0009"),
        ("V010", "Nilüfer", "Aşık",     "Anne", "01234567890", "0530 100 0010", "nilufer.asik@hotmail.com",  "Barış Sitesi A Blok D:12 Mezitli/Mersin",      "Erhan Aşık",      "0530 200 0010"),
        ("V011", "Kadir",   "Kaplan",   "Baba", "11223344556", "0531 100 0011", "kadir.kaplan@gmail.com",    "Yenişehir Mah. No:33 Yenişehir/Mersin",        "Gönül Kaplan",    "0531 200 0011"),
        ("V012", "Sevim",   "Taş",      "Anne", "22334455667", "0532 100 0012", "sevim.tas@gmail.com",       "Çevre Yolu No:18 Tarsus/Mersin",               "Ramazan Taş",     "0532 200 0012"),
        ("V013", "Oğuz",    "Balcı",    "Baba", "33445566778", "0533 100 0013", "oguz.balci@outlook.com",    "Narlıkuyu Mah. No:2 Silifke/Mersin",           "Filiz Balcı",     "0533 200 0013"),
        ("V014", "Hacer",   "Demirtaş", "Anne", "44556677889", "0534 100 0014", "hacer.demirtas@gmail.com",  "Ova Mah. No:44 Erdemli/Mersin",                "Salih Demirtaş",  "0534 200 0014"),
        ("V015", "Volkan",  "Sarı",     "Baba", "55667788990", "0535 100 0015", "volkan.sari@gmail.com",     "Güvenevler Mah. No:7 Çukurova/Adana",          "Pınar Sarı",      "0535 200 0015"),
    ]
    for g in guardians:
        execute_sql(
            "INSERT INTO dbo.guardians VALUES (?,?,?,?,?,?,?,?,?,?)", g)

    # ── Hastalar ──────────────────────────────
    patients = [
        ("H001", "Can",    "Şahin",    "2018-05-10", "Erkek", "A+",  "V001", "Penisilin",        "Yok",           "2023-01-12"),
        ("H002", "Elif",   "Kurt",     "2016-08-22", "Kız",   "B-",  "V002", "Yok",              "Astım",         "2022-03-05"),
        ("H003", "Yusuf",  "Öztürk",   "2019-11-14", "Erkek", "0+",  "V003", "Polen",            "Yok",           "2023-06-20"),
        ("H004", "Zehra",  "Yılmaz",   "2017-02-03", "Kız",   "AB+", "V004", "Yok",              "Diyabet Tip 1", "2021-09-10"),
        ("H005", "Emre",   "Polat",    "2020-07-29", "Erkek", "A-",  "V005", "Lateks",           "Yok",           "2024-02-17"),
        ("H006", "Selin",  "Aydın",    "2015-04-18", "Kız",   "B+",  "V006", "Yok",              "Epilepsi",      "2020-11-08"),
        ("H007", "Mert",   "Doğan",    "2021-12-07", "Erkek", "0-",  "V007", "Yok",              "Yok",           "2024-04-03"),
        ("H008", "Buse",   "Erdoğan",  "2018-09-25", "Kız",   "A+",  "V008", "Süt proteini",     "Yok",           "2022-07-29"),
        ("H009", "Arda",   "Şahin",    "2022-01-01", "Erkek", "AB-", "V001", "Yok",              "Yok",           "2023-01-15"),
        ("H010", "Dila",   "Kurt",     "2019-06-11", "Kız",   "B+",  "V002", "Yok",              "Astım",         "2022-03-05"),
        ("H011", "Kaan",   "Çetin",    "2017-08-03", "Erkek", "A+",  "V009", "Yumurta",          "Yok",           "2023-04-18"),
        ("H012", "İrem",   "Aşık",     "2020-12-20", "Kız",   "0+",  "V010", "Yok",              "Yok",           "2023-07-07"),
        ("H013", "Baran",  "Kaplan",   "2016-03-15", "Erkek", "B+",  "V011", "Aspirin",          "Yok",           "2021-02-22"),
        ("H014", "Nisan",  "Taş",      "2019-07-09", "Kız",   "A-",  "V012", "Yok",              "Yok",           "2022-08-14"),
        ("H015", "Tolga",  "Balcı",    "2021-10-28", "Erkek", "AB+", "V013", "Yok",              "Yok",           "2023-11-30"),
        ("H016", "Rüya",   "Demirtaş", "2018-02-17", "Kız",   "0-",  "V014", "Polen, Kedi tüyü", "Yok",           "2022-05-03"),
        ("H017", "Alp",    "Sarı",     "2020-06-05", "Erkek", "A+",  "V015", "Yok",              "Yok",           "2023-09-19"),
        ("H018", "Lara",   "Güler",    "2017-11-23", "Kız",   "B-",  "V015", "Penisilin",        "Yok",           "2021-12-11"),
        ("H019", "Umut",   "Kara",     "2019-04-14", "Erkek", "0+",  "V011", "Yok",              "Astım",         "2022-06-26"),
        ("H020", "Naz",    "Çakır",    "2022-08-30", "Kız",   "AB+", "V010", "Yok",              "Yok",           "2023-10-04"),
    ]
    for p in patients:
        execute_sql(
            "INSERT INTO dbo.patients VALUES (?,?,?,?,?,?,?,?,?,?)", p)

    # ── Atamalar ──────────────────────────────
    assignments = [
        ("DH001", "D001", "H001", "2023-01-12", "Evet",  "Rutin pediatri takibi"),
        ("DH002", "D001", "H003", "2023-06-20", "Evet",  "Alerji takibi"),
        ("DH003", "D002", "H006", "2020-11-08", "Evet",  "Epilepsi ilaç doz takibi"),
        ("DH004", "D003", "H004", "2021-09-10", "Evet",  "Tip 1 diyabet kardiyak risk izlemi"),
        ("DH005", "D004", "H002", "2022-03-05", "Evet",  "Astım rutin kontrolü"),
        ("DH006", "D004", "H010", "2022-03-05", "Evet",  "Astım kardeş takibi"),
        ("DH007", "D005", "H004", "2022-01-15", "Hayır", "Endokrinoloji konsültasyonu tamamlandı"),
        ("DH008", "D001", "H005", "2024-02-17", "Evet",  "Genel pediatri takibi"),
        ("DH009", "D002", "H007", "2024-04-03", "Evet",  "Nörolojik gelişim izlemi"),
        ("DH010", "D003", "H008", "2022-07-29", "Evet",  "Besin alerjisi kardiyak değerlendirme"),
        ("DH011", "D006", "H011", "2023-04-18", "Evet",  "Yumurta alerjisi GI değerlendirme"),
        ("DH012", "D009", "H014", "2022-08-14", "Evet",  "Genel pediatri"),
        ("DH013", "D010", "H013", "2022-01-09", "Evet",  "Sedef hastalığı romatoloji takibi"),
        ("DH014", "D007", "H006", "2021-03-01", "Evet",  "Epilepsi psikiyatrik destek"),
        ("DH015", "D011", "H019", "2022-07-10", "Evet",  "Astım nefroloji eşlik kontrolü"),
    ]
    for a in assignments:
        execute_sql(
            "INSERT INTO dbo.assignments VALUES (?,?,?,?,?,?)", a)

    # ── Muayeneler ────────────────────────────
    examinations = [
        ("M001", "H001", "D001", "2023-01-15", "09:30", "Ateş (38.9°C), öksürük, halsizlik",            "Üst solunum yolu enfeksiyonu",             "Amoksisilin 250mg susp. 2x1/7gün, Parol 120mg şurup",            "2023-01-22", "Tamamlandı"),
        ("M002", "H002", "D004", "2022-03-10", "10:00", "Nefes darlığı, hırıltılı solunum",             "Akut astım atağı",                          "Ventolin inhaler 2x2 puf, Prednizon 10mg/gün 5gün",              "2022-03-17", "Tamamlandı"),
        ("M003", "H003", "D001", "2023-06-25", "11:15", "Burun akıntısı, göz kaşıntısı, hapşırma",      "Mevsimsel alerjik rinit",                   "Desloratadin 2.5mg şurup 1x1, Mometazon nazal sprey",            "2023-07-25", "Takipte"),
        ("M004", "H004", "D003", "2021-09-15", "08:45", "HbA1c kontrolü, polidipsi",                    "Tip 1 Diyabet - glisemik kontrol bozuk",    "İnsülin lispro dozu artırıldı, diyetisyen yönlendirmesi",        "2021-10-15", "Tamamlandı"),
        ("M005", "H006", "D002", "2020-11-12", "14:00", "Tonik-klonik nöbet (3 dk)",                    "Jeneralize Epilepsi - breakthrough nöbet",  "Valproik asit 200mg → 300mg 2x1",                                "2020-12-12", "Tamamlandı"),
        ("M006", "H001", "D001", "2023-01-23", "09:00", "Kontrol - şikayetler geçti",                   "İyileşme tam, akciğer temiz",               "Tedavi sonlandırıldı, Vitamin D takviyesi",                      None,         "Tamamlandı"),
        ("M007", "H005", "D001", "2024-02-20", "10:30", "Sol kulak ağrısı, ateş 38.2°C",                "Akut otitis media",                         "Amoksisilin 500mg 3x1/10gün",                                    "2024-02-27", "Tamamlandı"),
        ("M008", "H007", "D002", "2024-04-05", "11:00", "Rutin 2 yaş nörolojik gelişim",                "Normal nöromotor gelişim",                  "Vitamin D 400IU/gün, 6 ay sonra kontrol",                        "2024-10-05", "Planlandı"),
        ("M009", "H008", "D003", "2022-08-01", "13:30", "Yüz/gövde döküntü, ishal",                    "Süt proteini alerjisi reaksiyonu",          "Hidrolize formula, Setirizin 5mg 1x1",                           "2022-08-08", "Tamamlandı"),
        ("M010", "H010", "D004", "2022-03-08", "09:45", "Gece öksürüğü, efor dispnesi",                 "Hafif persistan astım",                     "Montelukast 5mg gece, Budesonid inhaler",                        "2022-04-08", "Takipte"),
        ("M011", "H011", "D006", "2023-04-22", "14:15", "Yumurta sonrası ürtiker",                      "Yumurta alerjisi - akut reaksiyon",         "Epipen reçetesi, eliminasyon diyeti",                            "2023-05-22", "Takipte"),
        ("M012", "H009", "D004", "2023-01-20", "10:15", "Ateş 39°C, kusma, ishal",                     "Viral gastroenterit",                        "Oral rehidrasyon, Smecta, probiyotik",                           None,         "Tamamlandı"),
        ("M013", "H016", "D001", "2022-05-07", "09:00", "Göz sulanması, burun kaşıntısı, nefes darlığı","Çoklu alerji - alerjik astım",              "Montelukast 5mg, Antihistaminik, alerjen testi",                 "2022-06-07", "Tamamlandı"),
        ("M014", "H019", "D004", "2022-06-30", "10:30", "Egzersiz sonrası hırıltı",                     "Egzersizle tetiklenen bronkospazm",         "Salbutamol inhaler egzersiz öncesi",                             "2022-07-30", "Takipte"),
        ("M015", "H006", "D007", "2021-03-05", "14:00", "Okul kaygısı, uyku bozukluğu",                 "Epilepsiye eşlik eden anksiyete",           "BDT yönlendirmesi, aile psikoeğitim programı",                   "2021-04-05", "Tamamlandı"),
    ]
    for e in examinations:
        execute_sql(
            "INSERT INTO dbo.examinations VALUES (?,?,?,?,?,?,?,?,?,?)", e)


# ─────────────────────────────────────────────
#  GİRİŞ EKRANI
# ─────────────────────────────────────────────
class LoginWindow(tk.Tk):
    def __init__(self):
        super().__init__()
        self.user = None
        self.title("Giriş - Pediatrik Hasta Takip")
        self.geometry("410x430")
        self.resizable(False, False)
        self.configure(bg="#10243d")

        tk.Label(self, text="Pediatrik Klinik", bg="#10243d", fg="white",
                 font=("Segoe UI", 22, "bold")).pack(pady=(50, 4))
        tk.Label(self, text="Hasta Takip Otomasyonu", bg="#10243d", fg="#9ec5e8",
                 font=("Segoe UI", 11)).pack()

        card = tk.Frame(self, bg="white")
        card.place(x=35, y=160, width=340, height=220)

        tk.Label(card, text="Yönetici Girişi", bg="white", fg="#1a4a7a",
                 font=("Segoe UI", 14, "bold")).pack(pady=(20, 12))

        self.username_var = tk.StringVar(value="admin")
        self.password_var = tk.StringVar(value="admin123")
        self._entry(card, "Kullanıcı Adı", self.username_var)
        self._entry(card, "Şifre", self.password_var, show="*")

        self.error_lbl = tk.Label(card, text="", bg="white", fg="#c83e3e",
                                  font=("Segoe UI", 9))
        self.error_lbl.pack()

        tk.Button(card, text="Giriş Yap", command=self._login,
                  bg="#1a4a7a", fg="white", relief="flat",
                  font=("Segoe UI", 11, "bold")).pack(fill="x", padx=30, ipady=8)

        self.bind("<Return>", lambda _: self._login())

    def _entry(self, parent, label, var, show=""):
        f = tk.Frame(parent, bg="white")
        f.pack(fill="x", padx=30, pady=3)
        tk.Label(f, text=label, bg="white", fg="#64748b",
                 font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x")
        tk.Entry(f, textvariable=var, show=show, relief="solid", bd=1,
                 font=("Segoe UI", 11)).pack(fill="x", ipady=4)

    def _login(self):
        rows = fetch_sql(
            "SELECT id, password_hash, full_name, role, is_active "
            "FROM dbo.users WHERE username = ?",
            (self.username_var.get(),),
        )
        if not rows:
            self.error_lbl.config(text="Kullanıcı adı veya şifre hatalı.")
            return
        _id, pw_hash, full_name, role, is_active = rows[0]
        if not check_password(self.password_var.get(), pw_hash):
            self.error_lbl.config(text="Kullanıcı adı veya şifre hatalı.")
            return
        if not is_active:
            self.error_lbl.config(text="Bu hesap devre dışı bırakılmış.")
            return
        self.user = {"id": _id, "name": full_name, "role": role}
        self.destroy()


# ─────────────────────────────────────────────
#  ANA UYGULAMA
# ─────────────────────────────────────────────
BLUE  = "#1a4a7a"
RED   = "#d94040"
AMBER = "#e8a832"
GREEN = "#27a06e"
BG    = "#f1f5f9"


class App(tk.Tk):
    def __init__(self, user):
        super().__init__()
        self.user = user
        self.title("Pediatrik Hasta Takip Otomasyonu")
        self.geometry("1220x720")
        self.configure(bg=BG)

        self._build_sidebar()
        self.content = tk.Frame(self, bg=BG)
        self.content.pack(side="left", fill="both", expand=True)
        self.dashboard()

    # ── Kenar çubuk ──────────────────────────
    def _build_sidebar(self):
        side = tk.Frame(self, bg=BLUE, width=210)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)

        tk.Label(side, text="Klinik Paneli", bg=BLUE, fg="white",
                 font=("Segoe UI", 15, "bold")).pack(pady=(24, 2))
        tk.Label(side, text=self.user["name"], bg=BLUE, fg="#b7d3ee",
                 font=("Segoe UI", 9)).pack(pady=(0, 20))

        menus = [
            ("📊  Panel",        self.dashboard),
            ("👨‍⚕️  Doktorlar",    self.doctors),
            ("👨‍👩‍👧  Veliler",       self.guardians),
            ("🧒  Hastalar",      self.patients),
            ("🔗  Atamalar",      self.assignments),
            ("📋  Muayeneler",    self.examinations),
        ]
        for text, cmd in menus:
            tk.Button(side, text=text, command=cmd, bg=BLUE, fg="white",
                      relief="flat", anchor="w", padx=16, pady=9,
                      font=("Segoe UI", 10), activebackground="#25609e",
                      activeforeground="white").pack(fill="x", padx=6)

        tk.Button(side, text="🚪  Çıkış", command=self.destroy,
                  bg=BLUE, fg="#ffb3b3", relief="flat", anchor="w",
                  padx=16, pady=9).pack(side="bottom", fill="x", padx=6, pady=12)

    # ── Yardımcılar ──────────────────────────
    def _clear(self):
        for w in self.content.winfo_children():
            w.destroy()

    def _title(self, text):
        tk.Label(self.content, text=text, bg=BG, fg=BLUE,
                 font=("Segoe UI", 17, "bold")).pack(anchor="w", padx=24, pady=(18, 6))

    def _table(self, columns, rows):
        box = tk.Frame(self.content, bg="white",
                       highlightbackground="#d5dee8", highlightthickness=1)
        box.pack(fill="both", expand=True, padx=24, pady=8)

        style = ttk.Style()
        style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))
        style.configure("Treeview", font=("Segoe UI", 9), rowheight=24)

        ys = ttk.Scrollbar(box, orient="vertical")
        xs = ttk.Scrollbar(box, orient="horizontal")
        tree = ttk.Treeview(box, columns=columns, show="headings",
                            yscrollcommand=ys.set, xscrollcommand=xs.set,
                            selectmode="browse")
        ys.config(command=tree.yview)
        xs.config(command=tree.xview)

        for col in columns:
            tree.heading(col, text=col)
            tree.column(col, width=70 if col == "ID" else 150, anchor="w")

        for row in rows:
            tree.insert("", "end", values=[v if v is not None else "-" for v in row])

        ys.pack(side="right", fill="y")
        xs.pack(side="bottom", fill="x")
        tree.pack(fill="both", expand=True)
        return tree

    def _btn(self, parent, text, cmd, color=BLUE):
        return tk.Button(parent, text=text, command=cmd, bg=color, fg="white",
                         relief="flat", padx=12, pady=6,
                         font=("Segoe UI", 9, "bold"),
                         activebackground=color, activeforeground="white")

    def _get_selected_id(self, tree):
        item = tree.focus()
        if not item:
            messagebox.showinfo("Seçim gerekli", "Lütfen önce bir kayıt seçin.")
            return None
        return tree.item(item)["values"][0]

    def _get_options(self, query, params=()):
        return [f"{r[0]} - {r[1]}" for r in fetch_sql(query, params)]

    # ── Liste sayfası şablonu ─────────────────
    def _list_page(self, title, columns, query, form_fn, del_table):
        self._clear()
        self._title(title)

        toolbar = tk.Frame(self.content, bg=BG)
        toolbar.pack(fill="x", padx=24, pady=(0, 4))

        self._btn(toolbar, "+ Yeni",      form_fn,                                     BLUE ).pack(side="left", padx=3)
        self._btn(toolbar, "✏️ Düzenle",  lambda: form_fn(self._get_selected_id(tree)), AMBER).pack(side="left", padx=3)
        self._btn(toolbar, "🗑️ Sil",     lambda: self._delete(tree, del_table),        RED  ).pack(side="left", padx=3)

        tree = self._table(columns, fetch_sql(query))

        if title == "Muayeneler":
            self._btn(toolbar, "🔍 Detay",
                      lambda: self._exam_detail(tree), "#2563a8").pack(side="left", padx=3)

    # ── Dashboard ────────────────────────────
    def dashboard(self):
        self._clear()
        self._title("Ana Panel")
        cards_frame = tk.Frame(self.content, bg=BG)
        cards_frame.pack(fill="x", padx=24, pady=8)

        stats = [
            ("doctors",      "Doktorlar",  "#2563a8"),
            ("guardians",    "Veliler",     GREEN),
            ("patients",     "Hastalar",    "#e8734a"),
            ("assignments",  "Atamalar",    AMBER),
            ("examinations", "Muayeneler",  RED),
        ]
        for tbl, label, color in stats:
            cnt = fetch_sql(f"SELECT COUNT(*) FROM dbo.{tbl}")[0][0]
            card = tk.Frame(cards_frame, bg="white",
                            highlightbackground=color, highlightthickness=2)
            card.pack(side="left", padx=6, ipadx=22, ipady=12)
            tk.Label(card, text=str(cnt), bg="white", fg=color,
                     font=("Segoe UI", 26, "bold")).pack()
            tk.Label(card, text=label, bg="white", fg="#64748b",
                     font=("Segoe UI", 9)).pack()

        rows = fetch_sql("""
SELECT TOP 10
    e.id,
    p.first_name + N' ' + p.last_name AS Hasta,
    N'Dr. ' + d.first_name + N' ' + d.last_name AS Doktor,
    CONVERT(NVARCHAR, e.exam_date, 104) AS Tarih,
    e.diagnosis AS Tani,
    e.status AS Durum
FROM dbo.examinations e
JOIN dbo.patients p ON p.id = e.patient_id
JOIN dbo.doctors  d ON d.id = e.doctor_id
ORDER BY e.id DESC
""")
        self._table(("ID", "Hasta", "Doktor", "Tarih", "Tanı", "Durum"), rows)

    # ─────────────────────────────────────────
    #  MODÜLLER
    # ─────────────────────────────────────────
    def doctors(self):
        self._list_page(
            "Doktorlar",
            ("ID", "Ad Soyad", "Uzmanlık", "Unvan", "Telefon", "Durum"),
            "SELECT id, first_name+N' '+last_name, specialty, title, phone, status "
            "FROM dbo.doctors ORDER BY id",
            self._doctor_form, "doctors",
        )

    def guardians(self):
        self._list_page(
            "Veliler",
            ("ID", "Ad Soyad", "Yakınlık", "TC No", "Telefon", "E-posta"),
            "SELECT id, first_name+N' '+last_name, relation, national_id, phone, email "
            "FROM dbo.guardians ORDER BY id",
            self._guardian_form, "guardians",
        )

    def patients(self):
        self._list_page(
            "Hastalar",
            ("ID", "Ad Soyad", "Doğum", "Cinsiyet", "Kan", "Veli", "Alerji", "Kronik"),
            "SELECT p.id, p.first_name+N' '+p.last_name, "
            "CONVERT(NVARCHAR,p.birth_date,104), p.gender, p.blood_type, "
            "g.first_name+N' '+g.last_name, p.allergy, p.chronic_disease "
            "FROM dbo.patients p JOIN dbo.guardians g ON g.id=p.guardian_id ORDER BY p.id",
            self._patient_form, "patients",
        )

    def assignments(self):
        self._list_page(
            "Atamalar",
            ("ID", "Doktor", "Hasta", "Tarih", "Aktif", "Notlar"),
            "SELECT a.id, N'Dr. '+d.first_name+N' '+d.last_name, "
            "p.first_name+N' '+p.last_name, CONVERT(NVARCHAR,a.assignment_date,104), "
            "a.is_active, a.notes "
            "FROM dbo.assignments a "
            "JOIN dbo.doctors  d ON d.id=a.doctor_id "
            "JOIN dbo.patients p ON p.id=a.patient_id ORDER BY a.id",
            self._assignment_form, "assignments",
        )

    def examinations(self):
        self._list_page(
            "Muayeneler",
            ("ID", "Hasta", "Doktor", "Tarih", "Şikayet", "Tanı", "Durum"),
            "SELECT e.id, p.first_name+N' '+p.last_name, "
            "N'Dr. '+d.first_name+N' '+d.last_name, "
            "CONVERT(NVARCHAR,e.exam_date,104), e.complaint, e.diagnosis, e.status "
            "FROM dbo.examinations e "
            "JOIN dbo.patients p ON p.id=e.patient_id "
            "JOIN dbo.doctors  d ON d.id=e.doctor_id ORDER BY e.id",
            self._examination_form, "examinations",
        )

    # ─────────────────────────────────────────
    #  GENEL FORM MOTORU
    # ─────────────────────────────────────────
    def _form(self, title, fields, values, save_cb):
        win = tk.Toplevel(self)
        win.title(title)
        win.geometry("520x580")
        win.configure(bg="white")
        win.grab_set()

        tk.Label(win, text=title, bg="white", fg=BLUE,
                 font=("Segoe UI", 13, "bold")).pack(pady=(16, 8))

        canvas = tk.Canvas(win, bg="white", highlightthickness=0)
        scroll = ttk.Scrollbar(win, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        canvas.pack(fill="both", expand=True, padx=0)

        frame = tk.Frame(canvas, bg="white")
        frame_id = canvas.create_window((0, 0), window=frame, anchor="nw")

        def _resize(event):
            canvas.configure(scrollregion=canvas.bbox("all"))
            canvas.itemconfig(frame_id, width=event.width)
        canvas.bind("<Configure>", _resize)

        variables = {}
        for label, name, choices in fields:
            row = tk.Frame(frame, bg="white")
            row.pack(fill="x", padx=28, pady=5)
            tk.Label(row, text=label, bg="white", fg="#64748b",
                     font=("Segoe UI", 9, "bold"), anchor="w").pack(fill="x")
            var = tk.StringVar(value=str(values.get(name, "") or ""))
            if choices:
                w = ttk.Combobox(row, textvariable=var, values=choices, state="readonly")
                if not var.get() and choices:
                    var.set(choices[0])
            else:
                w = tk.Entry(row, textvariable=var, relief="solid", bd=1,
                             font=("Segoe UI", 10))
            w.pack(fill="x", ipady=4)
            variables[name] = var

        btns = tk.Frame(win, bg="white")
        btns.pack(fill="x", padx=28, pady=10)

        def _save():
            data = {n: v.get().strip() for n, v in variables.items()}
            if save_cb(data):
                win.destroy()

        tk.Button(btns, text="💾 Kaydet", command=_save, bg=BLUE, fg="white",
                  relief="flat", padx=18, pady=8,
                  font=("Segoe UI", 10, "bold")).pack(side="left", padx=4)
        tk.Button(btns, text="İptal", command=win.destroy, bg="#e5e7eb", fg="#333",
                  relief="flat", padx=14, pady=8).pack(side="left")

    # ─── Doktor formu ─────────────────────────
    def _doctor_form(self, record_id=None):
        values = {}
        if record_id:
            row = fetch_sql("SELECT * FROM dbo.doctors WHERE id=?", (record_id,))[0]
            keys = ["id","first_name","last_name","gender","birth_date","specialty",
                    "phone","email","title","start_date","school","status"]
            values = dict(zip(keys, row))
            for df in ("birth_date", "start_date"):
                if values[df]:
                    values[df] = str(values[df])[:10]

        fields = [
            ("Ad",        "first_name", None),
            ("Soyad",     "last_name",  None),
            ("Cinsiyet",  "gender",     ["Kadın","Erkek"]),
            ("Doğum Tarihi (YYYY-MM-DD)", "birth_date",  None),
            ("Uzmanlık",  "specialty",  None),
            ("Telefon",   "phone",      None),
            ("E-posta",   "email",      None),
            ("Unvan",     "title",      None),
            ("İşe Başlama (YYYY-MM-DD)", "start_date",  None),
            ("Mezun Okul","school",     None),
            ("Durum",     "status",     ["Aktif","İzinde","Pasif"]),
        ]
        self._form("Doktor Formu", fields, values,
                   lambda d: self._save_doctor(d, record_id))

    def _save_doctor(self, data, record_id):
        if not data["first_name"] or not data["last_name"] or not data["specialty"]:
            messagebox.showerror("Hata", "Ad, soyad ve uzmanlık zorunludur.")
            return False
        bd = data["birth_date"] or None
        sd = data["start_date"] or None
        if record_id:
            execute_sql(
                "UPDATE dbo.doctors SET first_name=?,last_name=?,gender=?,"
                "birth_date=?,specialty=?,phone=?,email=?,title=?,"
                "start_date=?,school=?,status=? WHERE id=?",
                (data["first_name"],data["last_name"],data["gender"],bd,
                 data["specialty"],data["phone"],data["email"],data["title"],
                 sd,data["school"],data["status"],record_id),
            )
        else:
            nid = next_id("D","doctors")
            execute_sql(
                "INSERT INTO dbo.doctors VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (nid,data["first_name"],data["last_name"],data["gender"],bd,
                 data["specialty"],data["phone"],data["email"],data["title"],
                 sd,data["school"],data["status"]),
            )
        self.doctors()
        return True

    # ─── Veli formu ───────────────────────────
    def _guardian_form(self, record_id=None):
        values = {}
        if record_id:
            row = fetch_sql("SELECT * FROM dbo.guardians WHERE id=?", (record_id,))[0]
            keys = ["id","first_name","last_name","relation","national_id",
                    "phone","email","address","emergency_contact","emergency_phone"]
            values = dict(zip(keys, row))

        fields = [
            ("Ad",               "first_name",        None),
            ("Soyad",            "last_name",          None),
            ("Yakınlık",         "relation",           ["Anne","Baba","Vasi","Diğer"]),
            ("TC Kimlik No",     "national_id",        None),
            ("Telefon",          "phone",              None),
            ("E-posta",          "email",              None),
            ("Adres",            "address",            None),
            ("Acil Kişi",        "emergency_contact",  None),
            ("Acil Telefon",     "emergency_phone",    None),
        ]
        self._form("Veli Formu", fields, values,
                   lambda d: self._save_guardian(d, record_id))

    def _save_guardian(self, data, record_id):
        if not data["first_name"] or not data["last_name"] \
                or not data["national_id"] or not data["phone"]:
            messagebox.showerror("Hata", "Ad, soyad, TC no ve telefon zorunludur.")
            return False
        if record_id:
            execute_sql(
                "UPDATE dbo.guardians SET first_name=?,last_name=?,relation=?,"
                "national_id=?,phone=?,email=?,address=?,emergency_contact=?,"
                "emergency_phone=? WHERE id=?",
                (data["first_name"],data["last_name"],data["relation"],
                 data["national_id"],data["phone"],data["email"],data["address"],
                 data["emergency_contact"],data["emergency_phone"],record_id),
            )
        else:
            nid = next_id("V","guardians")
            execute_sql(
                "INSERT INTO dbo.guardians VALUES (?,?,?,?,?,?,?,?,?,?)",
                (nid,data["first_name"],data["last_name"],data["relation"],
                 data["national_id"],data["phone"],data["email"],data["address"],
                 data["emergency_contact"],data["emergency_phone"]),
            )
        self.guardians()
        return True

    # ─── Hasta formu ──────────────────────────
    def _patient_form(self, record_id=None):
        values = {}
        g_opts = self._get_options(
            "SELECT id, first_name+N' '+last_name FROM dbo.guardians ORDER BY id")
        if record_id:
            row = fetch_sql("SELECT * FROM dbo.patients WHERE id=?", (record_id,))[0]
            keys = ["id","first_name","last_name","birth_date","gender","blood_type",
                    "guardian_id","allergy","chronic_disease","registration_date"]
            values = dict(zip(keys, row))
            for df in ("birth_date","registration_date"):
                if values[df]:
                    values[df] = str(values[df])[:10]
            values["guardian_id"] = next(
                (x for x in g_opts if x.startswith(str(values["guardian_id"]))),
                values["guardian_id"])

        fields = [
            ("Ad",           "first_name",        None),
            ("Soyad",        "last_name",          None),
            ("Doğum Tarihi (YYYY-MM-DD)", "birth_date", None),
            ("Cinsiyet",     "gender",             ["Erkek","Kız"]),
            ("Kan Grubu",    "blood_type",
             ["A+","A-","B+","B-","AB+","AB-","0+","0-"]),
            ("Veli",         "guardian_id",        g_opts),
            ("Alerji",       "allergy",            None),
            ("Kronik Hastalık","chronic_disease",  None),
            ("Kayıt Tarihi (YYYY-MM-DD)","registration_date", None),
        ]
        self._form("Hasta Formu", fields, values,
                   lambda d: self._save_patient(d, record_id))

    def _save_patient(self, data, record_id):
        if not data["first_name"] or not data["last_name"] or not data["guardian_id"]:
            messagebox.showerror("Hata", "Ad, soyad ve veli zorunludur.")
            return False
        gid   = data["guardian_id"].split(" - ")[0]
        bd    = data["birth_date"]         or None
        rd    = data["registration_date"]  or datetime.date.today().isoformat()
        alrj  = data["allergy"]            or "Yok"
        chron = data["chronic_disease"]    or "Yok"
        if record_id:
            execute_sql(
                "UPDATE dbo.patients SET first_name=?,last_name=?,birth_date=?,"
                "gender=?,blood_type=?,guardian_id=?,allergy=?,chronic_disease=?,"
                "registration_date=? WHERE id=?",
                (data["first_name"],data["last_name"],bd,data["gender"],
                 data["blood_type"],gid,alrj,chron,rd,record_id),
            )
        else:
            nid = next_id("H","patients")
            execute_sql(
                "INSERT INTO dbo.patients VALUES (?,?,?,?,?,?,?,?,?,?)",
                (nid,data["first_name"],data["last_name"],bd,
                 data["gender"],data["blood_type"],gid,alrj,chron,rd),
            )
        self.patients()
        return True

    # ─── Atama formu ──────────────────────────
    def _assignment_form(self, record_id=None):
        values = {}
        d_opts = self._get_options(
            "SELECT id, N'Dr. '+first_name+N' '+last_name FROM dbo.doctors ORDER BY id")
        p_opts = self._get_options(
            "SELECT id, first_name+N' '+last_name FROM dbo.patients ORDER BY id")
        if record_id:
            row = fetch_sql("SELECT * FROM dbo.assignments WHERE id=?", (record_id,))[0]
            keys = ["id","doctor_id","patient_id","assignment_date","is_active","notes"]
            values = dict(zip(keys, row))
            if values["assignment_date"]:
                values["assignment_date"] = str(values["assignment_date"])[:10]
            values["doctor_id"]  = next(
                (x for x in d_opts if x.startswith(str(values["doctor_id"]))),
                values["doctor_id"])
            values["patient_id"] = next(
                (x for x in p_opts if x.startswith(str(values["patient_id"]))),
                values["patient_id"])

        fields = [
            ("Doktor",  "doctor_id",       d_opts),
            ("Hasta",   "patient_id",      p_opts),
            ("Atama Tarihi (YYYY-MM-DD)", "assignment_date", None),
            ("Aktif",   "is_active",       ["Evet","Hayır"]),
            ("Notlar",  "notes",           None),
        ]
        self._form("Atama Formu", fields, values,
                   lambda d: self._save_assignment(d, record_id))

    def _save_assignment(self, data, record_id):
        did = data["doctor_id"].split(" - ")[0]
        pid = data["patient_id"].split(" - ")[0]
        ad  = data["assignment_date"] or datetime.date.today().isoformat()
        if record_id:
            execute_sql(
                "UPDATE dbo.assignments SET doctor_id=?,patient_id=?,"
                "assignment_date=?,is_active=?,notes=? WHERE id=?",
                (did,pid,ad,data["is_active"],data["notes"],record_id),
            )
        else:
            nid = next_id("DH","assignments")
            execute_sql(
                "INSERT INTO dbo.assignments VALUES (?,?,?,?,?,?)",
                (nid,did,pid,ad,data["is_active"],data["notes"]),
            )
        self.assignments()
        return True

    # ─── Muayene formu ────────────────────────
    def _examination_form(self, record_id=None):
        values = {}
        d_opts = self._get_options(
            "SELECT id, N'Dr. '+first_name+N' '+last_name FROM dbo.doctors ORDER BY id")
        p_opts = self._get_options(
            "SELECT id, first_name+N' '+last_name FROM dbo.patients ORDER BY id")
        if record_id:
            row = fetch_sql("SELECT * FROM dbo.examinations WHERE id=?", (record_id,))[0]
            keys = ["id","patient_id","doctor_id","exam_date","exam_time",
                    "complaint","diagnosis","treatment","control_date","status"]
            values = dict(zip(keys, row))
            for df in ("exam_date","control_date"):
                if values[df]:
                    values[df] = str(values[df])[:10]
            values["doctor_id"]  = next(
                (x for x in d_opts if x.startswith(str(values["doctor_id"]))),
                values["doctor_id"])
            values["patient_id"] = next(
                (x for x in p_opts if x.startswith(str(values["patient_id"]))),
                values["patient_id"])

        fields = [
            ("Hasta",    "patient_id",    p_opts),
            ("Doktor",   "doctor_id",     d_opts),
            ("Muayene Tarihi (YYYY-MM-DD)", "exam_date",     None),
            ("Saat",     "exam_time",     None),
            ("Şikayet",  "complaint",     None),
            ("Tanı",     "diagnosis",     None),
            ("Tedavi",   "treatment",     None),
            ("Kontrol Tarihi (YYYY-MM-DD)","control_date",   None),
            ("Durum",    "status",
             ["Tamamlandı","Takipte","Planlandı"]),
        ]
        self._form("Muayene Formu", fields, values,
                   lambda d: self._save_examination(d, record_id))

    def _save_examination(self, data, record_id):
        if not data["patient_id"] or not data["doctor_id"] \
                or not data["complaint"] or not data["diagnosis"] or not data["treatment"]:
            messagebox.showerror("Hata",
                                 "Hasta, doktor, şikayet, tanı ve tedavi zorunludur.")
            return False
        pid = data["patient_id"].split(" - ")[0]
        did = data["doctor_id"].split(" - ")[0]
        ed  = data["exam_date"]     or datetime.date.today().isoformat()
        cd  = data["control_date"]  or None
        if record_id:
            execute_sql(
                "UPDATE dbo.examinations SET patient_id=?,doctor_id=?,exam_date=?,"
                "exam_time=?,complaint=?,diagnosis=?,treatment=?,control_date=?,"
                "status=? WHERE id=?",
                (pid,did,ed,data["exam_time"],data["complaint"],data["diagnosis"],
                 data["treatment"],cd,data["status"],record_id),
            )
        else:
            nid = next_id("M","examinations")
            execute_sql(
                "INSERT INTO dbo.examinations VALUES (?,?,?,?,?,?,?,?,?,?)",
                (nid,pid,did,ed,data["exam_time"],data["complaint"],
                 data["diagnosis"],data["treatment"],cd,data["status"]),
            )
        self.examinations()
        return True

    # ─── Silme ────────────────────────────────
    def _delete(self, tree, table):
        rid = self._get_selected_id(tree)
        if not rid:
            return
        if not messagebox.askyesno("Onay", "Seçilen kayıt silinsin mi?"):
            return
        try:
            execute_sql(f"DELETE FROM dbo.{table} WHERE id=?", (rid,))
        except Exception as err:
            messagebox.showerror(
                "İlişki hatası",
                "Bu kayıt başka bir tabloda kullanılıyor.\n"
                "Önce ilgili kayıtları silin.\n\n" + str(err),
            )
            return
        getattr(self, table)()

    # ─── Muayene detayı ───────────────────────
    def _exam_detail(self, tree):
        rid = self._get_selected_id(tree)
        if not rid:
            return
        row = fetch_sql("""
SELECT e.id,
       p.first_name+N' '+p.last_name,
       N'Dr. '+d.first_name+N' '+d.last_name,
       CONVERT(NVARCHAR,e.exam_date,104),
       e.exam_time, e.complaint, e.diagnosis, e.treatment,
       CONVERT(NVARCHAR,e.control_date,104),
       e.status
FROM dbo.examinations e
JOIN dbo.patients p ON p.id=e.patient_id
JOIN dbo.doctors  d ON d.id=e.doctor_id
WHERE e.id=?
""", (rid,))[0]

        win = tk.Toplevel(self)
        win.title("Muayene Detayı")
        win.geometry("560x440")
        win.configure(bg="white")
        win.grab_set()

        tk.Label(win, text="Muayene Detayı", bg="white", fg=BLUE,
                 font=("Segoe UI", 13, "bold")).pack(pady=(18, 10))

        labels = ["ID","Hasta","Doktor","Tarih","Saat",
                  "Şikayet","Tanı","Tedavi","Kontrol Tarihi","Durum"]
        for lbl, val in zip(labels, row):
            f = tk.Frame(win, bg="white")
            f.pack(fill="x", padx=28, pady=4)
            tk.Label(f, text=lbl+":", bg="white", fg="#64748b",
                     width=15, anchor="w",
                     font=("Segoe UI", 9, "bold")).pack(side="left")
            tk.Label(f, text=val or "-", bg="white", fg="#1c2b3a",
                     wraplength=360, justify="left",
                     font=("Segoe UI", 9)).pack(side="left")

        tk.Button(win, text="Kapat", command=win.destroy,
                  bg=BLUE, fg="white", relief="flat",
                  padx=20, pady=7,
                  font=("Segoe UI", 9, "bold")).pack(pady=16)


# ─────────────────────────────────────────────
#  BAŞLATICI
# ─────────────────────────────────────────────
def start():
    try:
        initialize_database()
        seed_sample_data()
    except Exception as err:
        messagebox.showerror(
            "Veritabanı Hatası",
            f"Veritabanına bağlanılamadı.\n\n"
            f"Sunucu : {SERVER}\n"
            f"Veritabanı: {DATABASE}\n\n"
            f"Hata: {err}\n\n"
            "Lütfen:\n"
            "1) SQL Server servisinin çalıştığını kontrol edin.\n"
            "2) 'ODBC Driver 17 for SQL Server' sürücüsünün kurulu olduğundan emin olun.\n"
            "3) Dosyanın en üstündeki SERVER değişkenini doğrulayın.",
        )
        return

    login = LoginWindow()
    login.mainloop()
    if login.user:
        App(login.user).mainloop()


if __name__ == "__main__":
    start()
