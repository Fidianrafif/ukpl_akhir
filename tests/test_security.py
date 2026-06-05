"""
SECURITY TESTING
Menguji keamanan aplikasi dari berbagai ancaman
"""
import pytest, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app import app as flask_app
from database import db, User, Product, Order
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
        p = Product(name='Laptop', price=5000000, stock=10, category='Elektronik')
        db.session.add(p)
        db.session.commit()
        return {'user_id': user.id, 'admin_id': admin.id, 'product_id': p.id}

# ──────────────────────────────────────────────
# SEC-01: SQL Injection
# ──────────────────────────────────────────────
class TestSQLInjection:
    def test_login_sql_injection_email(self, client):
        """SEC-01: SQL injection pada field email login"""
        payloads = ["' OR '1'='1", "admin'--", "'; DROP TABLE users;--", "' UNION SELECT * FROM users--"]
        for payload in payloads:
            resp = client.post('/login', data={'email': payload, 'password': 'apapun'}, follow_redirects=True)
            assert b'Selamat datang' not in resp.data, f"SQL injection berhasil: {payload}"

    def test_login_sql_injection_password(self, client, setup_data):
        """SEC-02: SQL injection pada field password"""
        payloads = ["' OR '1'='1", "anything' OR 'x'='x"]
        for payload in payloads:
            resp = client.post('/login', data={'email': 'budi@test.com', 'password': payload}, follow_redirects=True)
            assert b'Selamat datang' not in resp.data

    def test_register_sql_injection(self, client):
        """SEC-03: SQL injection pada registrasi"""
        resp = client.post('/register', data={
            'name': "'; DROP TABLE users;--", 'email': 'safe@test.com', 'password': 'pass'
        }, follow_redirects=True)
        # Aplikasi tidak crash
        assert resp.status_code == 200

# ──────────────────────────────────────────────
# SEC-02: XSS (Cross-Site Scripting)
# ──────────────────────────────────────────────
class TestXSS:
    def test_xss_in_name_field(self, client):
        """SEC-04: XSS di field nama register"""
        xss = '<script>alert("XSS")</script>'
        resp = client.post('/register', data={'name': xss, 'email': 'xss@test.com', 'password': 'pass'}, follow_redirects=True)
        # Script tag tidak dieksekusi (harus di-escape)
        assert b'<script>alert' not in resp.data

    def test_xss_in_product_name(self, client, setup_data):
        """SEC-05: XSS di nama produk tidak dieksekusi"""
        with client.session_transaction() as sess:
            sess['user_id'] = setup_data['admin_id']; sess['is_admin'] = True
        xss = '<script>alert("xss")</script>'
        resp = client.post('/admin/products/add', data={
            'name': xss, 'price': '100', 'stock': '5', 'description': 'test', 'category': 'test'
        }, follow_redirects=True)
        assert b'<script>alert' not in resp.data

# ──────────────────────────────────────────────
# SEC-03: Broken Access Control
# ──────────────────────────────────────────────
class TestAccessControl:
    def test_unauthenticated_cannot_access_cart(self, client):
        """SEC-06: Tanpa login tidak bisa akses keranjang"""
        resp = client.get('/cart', follow_redirects=True)
        assert b'login' in resp.data.lower() or b'Login' in resp.data

    def test_unauthenticated_cannot_add_to_cart(self, client, setup_data):
        """SEC-07: Tanpa login tidak bisa tambah ke keranjang"""
        resp = client.post(f'/cart/add/{setup_data["product_id"]}', data={'quantity': '1'}, follow_redirects=True)
        assert b'login' in resp.data.lower() or b'Login' in resp.data

    def test_unauthenticated_cannot_checkout(self, client):
        """SEC-08: Tanpa login tidak bisa checkout"""
        resp = client.post('/checkout', data={'address': 'test'}, follow_redirects=True)
        assert b'login' in resp.data.lower() or b'Login' in resp.data

    def test_user_cannot_access_admin(self, client, setup_data):
        """SEC-09: User biasa tidak bisa akses admin panel"""
        with client.session_transaction() as sess:
            sess['user_id'] = setup_data['user_id']; sess['is_admin'] = False
        for path in ['/admin', '/admin/products', '/admin/orders']:
            resp = client.get(path, follow_redirects=True)
            assert b'Akses ditolak' in resp.data, f"Akses tidak ditolak untuk {path}"

    def test_user_cannot_add_product(self, client, setup_data):
        """SEC-10: User biasa tidak bisa tambah produk"""
        with client.session_transaction() as sess:
            sess['user_id'] = setup_data['user_id']; sess['is_admin'] = False
        resp = client.post('/admin/products/add', data={'name': 'Hacked', 'price': '1', 'stock': '999'}, follow_redirects=True)
        assert b'Akses ditolak' in resp.data

    def test_user_cannot_delete_product(self, client, setup_data):
        """SEC-11: User biasa tidak bisa hapus produk"""
        with client.session_transaction() as sess:
            sess['user_id'] = setup_data['user_id']; sess['is_admin'] = False
        resp = client.post(f'/admin/products/delete/{setup_data["product_id"]}', follow_redirects=True)
        assert b'Akses ditolak' in resp.data

    def test_cart_item_belongs_to_owner(self, client, app, setup_data):
        """SEC-12: User tidak bisa hapus item keranjang orang lain"""
        with app.app_context():
            other = User(name='Lain', email='lain@test.com', password_hash=generate_password_hash('pass'))
            db.session.add(other); db.session.commit()
            other_id = other.id
            from database import CartItem
            ci = CartItem(user_id=other_id, product_id=setup_data['product_id'], quantity=1)
            db.session.add(ci); db.session.commit()
            ci_id = ci.id

        with client.session_transaction() as sess:
            sess['user_id'] = setup_data['user_id']; sess['is_admin'] = False
        resp = client.post(f'/cart/remove/{ci_id}', follow_redirects=True)
        assert b'Akses ditolak' in resp.data

# ──────────────────────────────────────────────
# SEC-04: Sensitive Data
# ──────────────────────────────────────────────
class TestSensitiveData:
    def test_api_not_expose_password(self, client, setup_data):
        """SEC-13: API produk tidak mengekspos data sensitif"""
        resp = client.get('/api/products')
        data = resp.data.decode()
        assert 'password' not in data
        assert 'password_hash' not in data

    def test_password_not_in_html(self, client, setup_data):
        """SEC-14: Password hash tidak tampil di HTML"""
        with client.session_transaction() as sess:
            sess['user_id'] = setup_data['admin_id']; sess['is_admin'] = True
        resp = client.get('/admin')
        assert b'password_hash' not in resp.data

# ──────────────────────────────────────────────
# SEC-05: Input Validation
# ──────────────────────────────────────────────
class TestInputValidation:
    def test_negative_quantity_rejected(self, client, setup_data):
        """SEC-15: Kuantitas negatif ditolak"""
        with client.session_transaction() as sess:
            sess['user_id'] = setup_data['user_id']; sess['is_admin'] = False
        resp = client.post(f'/cart/add/{setup_data["product_id"]}', data={'quantity': '-5'}, follow_redirects=True)
        assert b'Jumlah tidak valid' in resp.data

    def test_zero_quantity_rejected(self, client, setup_data):
        """SEC-16: Kuantitas 0 ditolak"""
        with client.session_transaction() as sess:
            sess['user_id'] = setup_data['user_id']; sess['is_admin'] = False
        resp = client.post(f'/cart/add/{setup_data["product_id"]}', data={'quantity': '0'}, follow_redirects=True)
        assert b'Jumlah tidak valid' in resp.data

    def test_nonexistent_product_returns_404(self, client):
        """SEC-17: Produk tidak ada mengembalikan 404, bukan error 500"""
        resp = client.get('/product/99999')
        assert resp.status_code == 404
