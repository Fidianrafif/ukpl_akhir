# 🛒 TokoKu - Toko Online Sederhana

Aplikasi web toko online berbasis **Flask (Python)** + **SQLite** dengan panel admin lengkap.

---

## 📁 Struktur Proyek

```
toko_online/
├── app.py              # Aplikasi utama (routes & logic)
├── database.py         # Model database (ORM)
├── seed.py             # Data awal (admin, produk)
├── requirements.txt    # Dependensi Python
├── templates/          # HTML templates (Jinja2)
│   ├── base.html
│   ├── index.html
│   ├── cart.html
│   ├── orders.html
│   ├── order_detail.html
│   ├── product_detail.html
│   ├── auth/
│   │   ├── login.html
│   │   └── register.html
│   └── admin/
│       ├── dashboard.html
│       ├── products.html
│       ├── product_form.html
│       └── orders.html
└── tests/
    ├── test_unit.py        # White Box Testing (21 kasus)
    ├── test_blackbox.py    # Black Box Testing (22 kasus)
    ├── test_security.py    # Security Testing (17 kasus)
    ├── test_integration.py # Integration Testing (6 kasus)
    └── locustfile.py       # Load & Stress Testing (Locust)
```

---

## 🚀 Cara Menjalankan

### 1. Install dependensi
```bash
pip install -r requirements.txt
```

### 2. Isi data awal
```bash
python seed.py
```

### 3. Jalankan aplikasi
```bash
python app.py
```

Buka: **http://localhost:5000**

**Akun default:**
| Role  | Email             | Password  |
|-------|-------------------|-----------|
| Admin | admin@toko.com    | admin123  |
| User  | user@toko.com     | user123   |

---

## 🧪 Menjalankan Testing

### Unit Test + Black Box + Security + Integration
```bash
# Semua test sekaligus
pytest tests/ -v

# Per kategori
pytest tests/test_unit.py -v        # White Box
pytest tests/test_blackbox.py -v    # Black Box
pytest tests/test_security.py -v    # Security
pytest tests/test_integration.py -v # Integration

# Dengan laporan coverage
pip install pytest-cov
pytest tests/ --cov=. --cov-report=html
```

### Load Test & Stress Test (Locust)
```bash
# Pastikan aplikasi berjalan dulu (python app.py)
locust -f tests/locustfile.py --host=http://localhost:5000

# Buka browser: http://localhost:8089
# Load Test  : 50 users, spawn 5/s, 60 detik
# Stress Test: 200 users, spawn 20/s, 120 detik
```

---

## 🔑 Fitur Aplikasi

| Fitur              | User | Admin |
|--------------------|------|-------|
| Lihat produk       | ✅   | ✅    |
| Keranjang belanja  | ✅   | -     |
| Checkout & order   | ✅   | -     |
| Riwayat pesanan    | ✅   | ✅    |
| Kelola produk      | -    | ✅    |
| Kelola status order| -    | ✅    |
| Dashboard stats    | -    | ✅    |
| REST API           | ✅   | ✅    |

---

## 🧪 Ringkasan Test Cases

| Jenis Testing    | Jumlah Kasus | File                  |
|-----------------|-------------|-----------------------|
| White Box (Unit)| 21          | test_unit.py          |
| Black Box       | 22          | test_blackbox.py      |
| Security        | 17          | test_security.py      |
| Integration     | 6           | test_integration.py   |
| Load/Stress     | Locust UI   | locustfile.py         |
| **Total**       | **66+**     |                       |
