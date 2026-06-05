"""
BLACK BOX TESTING
Menguji fungsionalitas dari sudut pandang pengguna akhir
tanpa melihat kode internal
"""
import pytest, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app import app as flask_app
from database import db, User, Product, Order, OrderItem
from werkzeug.security import generate_password_hash

@pytest.fixture
def app():
    flask_app.config['TESTING'] = True
    flask_app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    flask_app.config['SECRET_KEY'] = 'test-secret'
    with flask_app.app_context():
        db.create_all()
        yield flask_app
        db.drop_all()

@pytest.fixture
def client(app): return app.test_client()

@pytest.fixture
def setup_data(app):
    with app.app_context():
        user = User(name='Budi', email='budi@test.com', password_hash=generate_password_hash('budi123'))
        admin = User(name='Admin', email='admin@test.com', password_hash=generate_password_hash('admin123'), is_admin=True)
        db.session.add_all([user, admin])
        db.session.flush()
        p1 = Product(name='Laptop Gaming', price=12000000, stock=5, category='Elektronik', description='Laptop kencang')
        p2 = Product(name='Mouse Optical', price=200000, stock=0, category='Aksesoris', description='Mouse')
        db.session.add_all([p1, p2])
        db.session.commit()
        return {'user_id': user.id, 'admin_id': admin.id, 'product_id': p1.id, 'out_of_stock_id': p2.id}

# ──────────────────────────────────────────────
# BB-01: Halaman Utama
# ──────────────────────────────────────────────
class TestHomepage:
    def test_homepage_loads(self, client):
        """BB-01: Halaman utama berhasil dimuat"""
        resp = client.get('/')
        assert resp.status_code == 200

    def test_homepage_shows_products(self, client, setup_data):
        """BB-02: Halaman utama menampilkan produk aktif"""
        resp = client.get('/')
        assert b'Laptop Gaming' in resp.data

    def test_homepage_shows_nav(self, client):
        """BB-03: Navigasi tampil di halaman utama"""
        resp = client.get('/')
        assert b'TokoKu' in resp.data

# ──────────────────────────────────────────────
# BB-02: Register
# ──────────────────────────────────────────────
class TestRegisterBlackbox:
    def test_register_page_loads(self, client):
        """BB-04: Halaman register berhasil dibuka"""
        assert client.get('/register').status_code == 200

    def test_register_valid_data(self, client):
        """BB-05: User baru berhasil didaftarkan"""
        resp = client.post('/register', data={
            'name': 'Ani', 'email': 'ani@test.com', 'password': 'ani123'
        }, follow_redirects=True)
        assert b'Registrasi berhasil' in resp.data

    def test_register_no_name(self, client):
        """BB-06: Register tanpa nama ditolak"""
        resp = client.post('/register', data={'name': '', 'email': 'x@x.com', 'password': 'pass'}, follow_redirects=True)
        assert b'wajib diisi' in resp.data

    def test_register_no_email(self, client):
        """BB-07: Register tanpa email ditolak"""
        resp = client.post('/register', data={'name': 'Test', 'email': '', 'password': 'pass'}, follow_redirects=True)
        assert b'wajib diisi' in resp.data

    def test_register_no_password(self, client):
        """BB-08: Register tanpa password ditolak"""
        resp = client.post('/register', data={'name': 'Test', 'email': 'x@x.com', 'password': ''}, follow_redirects=True)
        assert b'wajib diisi' in resp.data

    def test_register_existing_email(self, client, setup_data):
        """BB-09: Register dengan email terdaftar ditolak"""
        resp = client.post('/register', data={'name': 'Duplikat', 'email': 'budi@test.com', 'password': 'pass'}, follow_redirects=True)
        assert b'sudah terdaftar' in resp.data

# ──────────────────────────────────────────────
# BB-03: Login
# ──────────────────────────────────────────────
class TestLoginBlackbox:
    def test_login_page_loads(self, client):
        """BB-10: Halaman login berhasil dibuka"""
        assert client.get('/login').status_code == 200

    def test_login_valid(self, client, setup_data):
        """BB-11: Login dengan kredensial benar berhasil"""
        resp = client.post('/login', data={'email': 'budi@test.com', 'password': 'budi123'}, follow_redirects=True)
        assert b'Selamat datang' in resp.data

    def test_login_wrong_password(self, client, setup_data):
        """BB-12: Login dengan password salah ditolak"""
        resp = client.post('/login', data={'email': 'budi@test.com', 'password': 'salah'}, follow_redirects=True)
        assert b'salah' in resp.data

    def test_login_nonexistent_user(self, client):
        """BB-13: Login dengan email tidak terdaftar ditolak"""
        resp = client.post('/login', data={'email': 'ghost@test.com', 'password': 'pass'}, follow_redirects=True)
        assert b'salah' in resp.data

    def test_admin_login_redirects_to_dashboard(self, client, setup_data):
        """BB-14: Admin login diarahkan ke dashboard admin"""
        resp = client.post('/login', data={'email': 'admin@test.com', 'password': 'admin123'}, follow_redirects=True)
        assert b'Dashboard' in resp.data or b'Admin' in resp.data

# ──────────────────────────────────────────────
# BB-04: Product
# ──────────────────────────────────────────────
class TestProductBlackbox:
    def test_product_detail_loads(self, client, setup_data):
        """BB-15: Halaman detail produk berhasil"""
        resp = client.get(f'/product/{setup_data["product_id"]}')
        assert resp.status_code == 200
        assert b'Laptop Gaming' in resp.data

    def test_product_not_found(self, client):
        """BB-16: Produk tidak ada mengembalikan 404"""
        resp = client.get('/product/9999')
        assert resp.status_code == 404

    def test_product_shows_price(self, client, setup_data):
        """BB-17: Harga produk ditampilkan"""
        resp = client.get(f'/product/{setup_data["product_id"]}')
        assert b'12.000.000' in resp.data or b'12,000,000' in resp.data

# ──────────────────────────────────────────────
# BB-05: Order Visibility
# ──────────────────────────────────────────────
class TestOrderBlackbox:
    def test_orders_page_requires_login(self, client):
        """BB-18: Halaman pesanan butuh login"""
        resp = client.get('/orders', follow_redirects=True)
        assert b'login' in resp.data.lower() or b'Login' in resp.data

    def test_order_detail_requires_login(self, client):
        """BB-19: Detail order butuh login"""
        resp = client.get('/orders/1', follow_redirects=True)
        assert b'login' in resp.data.lower() or b'Login' in resp.data

    def test_user_cannot_see_others_order(self, client, app, setup_data):
        """BB-20: User tidak bisa lihat order orang lain"""
        with app.app_context():
            other_user = User(name='Lain', email='lain@test.com', password_hash=generate_password_hash('pass'))
            db.session.add(other_user)
            db.session.commit()
            order = Order(user_id=other_user.id, total_price=100000, address='Jl. A', status='pending')
            db.session.add(order)
            db.session.commit()
            order_id = order.id

        with client.session_transaction() as sess:
            sess['user_id'] = setup_data['user_id']; sess['is_admin'] = False
        resp = client.get(f'/orders/{order_id}', follow_redirects=True)
        assert b'Akses ditolak' in resp.data

# ──────────────────────────────────────────────
# BB-06: Logout
# ──────────────────────────────────────────────
class TestLogoutBlackbox:
    def test_logout_clears_session(self, client, setup_data):
        """BB-21: Logout menghapus sesi user"""
        client.post('/login', data={'email': 'budi@test.com', 'password': 'budi123'})
        resp = client.get('/logout', follow_redirects=True)
        assert b'Berhasil logout' in resp.data

    def test_after_logout_cart_requires_login(self, client, setup_data):
        """BB-22: Setelah logout, akses keranjang minta login"""
        client.post('/login', data={'email': 'budi@test.com', 'password': 'budi123'})
        client.get('/logout')
        resp = client.get('/cart', follow_redirects=True)
        assert b'login' in resp.data.lower() or b'Login' in resp.data
