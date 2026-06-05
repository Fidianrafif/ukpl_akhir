"""
WHITE BOX TESTING - Unit Testing
Menguji logika internal fungsi dan model secara langsung
"""
import pytest, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app import app as flask_app
from database import db, User, Product, CartItem, Order, OrderItem
from werkzeug.security import generate_password_hash, check_password_hash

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
def client(app):
    return app.test_client()

@pytest.fixture
def sample_user(app):
    with app.app_context():
        user = User(name='Tes User', email='tes@test.com',
                    password_hash=generate_password_hash('password123'))
        db.session.add(user)
        db.session.commit()
        return user.id

@pytest.fixture
def sample_admin(app):
    with app.app_context():
        admin = User(name='Admin', email='admin@test.com',
                     password_hash=generate_password_hash('admin123'), is_admin=True)
        db.session.add(admin)
        db.session.commit()
        return admin.id

@pytest.fixture
def sample_product(app):
    with app.app_context():
        product = Product(name='Laptop Test', description='Desc', price=5000000, stock=10, category='Elektronik')
        db.session.add(product)
        db.session.commit()
        return product.id

class TestUserModel:
    def test_create_user(self, app):
        """WB-01: User bisa dibuat dengan field yang valid"""
        with app.app_context():
            user = User(name='John', email='john@test.com', password_hash=generate_password_hash('pass'))
            db.session.add(user); db.session.commit()
            assert user.id is not None
            assert user.is_admin is False

    def test_password_hash_not_plain(self, app):
        """WB-02: Password disimpan sebagai hash bukan plain text"""
        plain = 'mypassword'
        hashed = generate_password_hash(plain)
        assert hashed != plain
        assert check_password_hash(hashed, plain) is True

    def test_duplicate_email_raises(self, app, sample_user):
        """WB-03: Email duplikat tidak boleh disimpan"""
        with app.app_context():
            user2 = User(name='Lain', email='tes@test.com', password_hash=generate_password_hash('pass'))
            db.session.add(user2)
            with pytest.raises(Exception):
                db.session.commit()

class TestProductModel:
    def test_create_product(self, app):
        """WB-04: Produk bisa dibuat dengan data valid"""
        with app.app_context():
            p = Product(name='Mouse', price=150000, stock=20, category='Aksesoris')
            db.session.add(p); db.session.commit()
            assert p.id is not None
            assert p.is_active is True

    def test_product_stock_zero(self, app):
        """WB-05: Produk dengan stok 0 tetap valid"""
        with app.app_context():
            p = Product(name='Habis', price=100000, stock=0)
            db.session.add(p); db.session.commit()
            assert p.stock == 0

class TestAuthRoutes:
    def test_register_success(self, client):
        """WB-06: Registrasi berhasil"""
        resp = client.post('/register', data={'name': 'Siti', 'email': 'siti@test.com', 'password': 'pass123'}, follow_redirects=True)
        assert b'Registrasi berhasil' in resp.data

    def test_register_duplicate_email(self, client, sample_user):
        """WB-07: Email duplikat ditolak"""
        resp = client.post('/register', data={'name': 'Lain', 'email': 'tes@test.com', 'password': 'pass123'}, follow_redirects=True)
        assert b'sudah terdaftar' in resp.data

    def test_register_empty_field(self, client):
        """WB-08: Field kosong ditolak"""
        resp = client.post('/register', data={'name': '', 'email': '', 'password': ''}, follow_redirects=True)
        assert b'wajib diisi' in resp.data

    def test_login_success(self, client, sample_user):
        """WB-09: Login berhasil"""
        resp = client.post('/login', data={'email': 'tes@test.com', 'password': 'password123'}, follow_redirects=True)
        assert b'Selamat datang' in resp.data

    def test_login_wrong_password(self, client, sample_user):
        """WB-10: Login password salah ditolak"""
        resp = client.post('/login', data={'email': 'tes@test.com', 'password': 'salah'}, follow_redirects=True)
        assert b'salah' in resp.data

class TestCartRoutes:
    def test_cart_requires_login(self, client):
        """WB-11: Keranjang butuh login"""
        resp = client.get('/cart', follow_redirects=True)
        assert b'login' in resp.data.lower() or b'Login' in resp.data

    def test_add_to_cart(self, client, sample_user, sample_product):
        """WB-12: Tambah produk ke keranjang"""
        with client.session_transaction() as sess:
            sess['user_id'] = sample_user; sess['is_admin'] = False
        resp = client.post(f'/cart/add/{sample_product}', data={'quantity': '2'}, follow_redirects=True)
        assert b'ditambahkan ke keranjang' in resp.data

    def test_add_exceeds_stock(self, client, sample_user, sample_product):
        """WB-13: Tambah melebihi stok ditolak"""
        with client.session_transaction() as sess:
            sess['user_id'] = sample_user; sess['is_admin'] = False
        resp = client.post(f'/cart/add/{sample_product}', data={'quantity': '999'}, follow_redirects=True)
        assert b'Stok tidak mencukupi' in resp.data

class TestAdminRoutes:
    def test_admin_blocked_for_user(self, client, sample_user):
        """WB-14: User biasa diblokir dari admin"""
        with client.session_transaction() as sess:
            sess['user_id'] = sample_user; sess['is_admin'] = False
        resp = client.get('/admin', follow_redirects=True)
        assert b'Akses ditolak' in resp.data

    def test_admin_accessible(self, client, sample_admin):
        """WB-15: Admin bisa akses dashboard"""
        with client.session_transaction() as sess:
            sess['user_id'] = sample_admin; sess['is_admin'] = True
        resp = client.get('/admin')
        assert resp.status_code == 200

class TestAPIRoutes:
    def test_health_ok(self, client):
        """WB-16: Health check OK"""
        resp = client.get('/api/health')
        assert resp.status_code == 200
        assert resp.get_json()['status'] == 'ok'

    def test_api_products(self, client, sample_product):
        """WB-17: API products mengembalikan list"""
        resp = client.get('/api/products')
        assert resp.status_code == 200
        assert isinstance(resp.get_json(), list)

    def test_api_product_detail(self, client, sample_product):
        """WB-18: API detail produk"""
        resp = client.get(f'/api/products/{sample_product}')
        assert resp.status_code == 200
        assert resp.get_json()['name'] == 'Laptop Test'

    def test_api_product_not_found(self, client):
        """WB-19: Produk tidak ada -> 404"""
        resp = client.get('/api/products/9999')
        assert resp.status_code == 404

class TestCheckoutLogic:
    def test_checkout_empty_cart(self, client, sample_user):
        """WB-20: Checkout keranjang kosong ditolak"""
        with client.session_transaction() as sess:
            sess['user_id'] = sample_user; sess['is_admin'] = False
        resp = client.post('/checkout', data={'address': 'Jl. Test'}, follow_redirects=True)
        assert b'Keranjang kosong' in resp.data

    def test_checkout_no_address(self, client, sample_user, sample_product):
        """WB-21: Checkout tanpa alamat ditolak"""
        with client.session_transaction() as sess:
            sess['user_id'] = sample_user; sess['is_admin'] = False
        client.post(f'/cart/add/{sample_product}', data={'quantity': '1'})
        resp = client.post('/checkout', data={'address': ''}, follow_redirects=True)
        assert b'Alamat pengiriman wajib diisi' in resp.data


# ──────────────────────────────────────────────
# WB-08: Payment Method Logic
# ──────────────────────────────────────────────
class TestPaymentMethod:
    def test_checkout_cod(self, client, app, sample_user, sample_product):
        """WB-22: Checkout dengan metode COD berhasil"""
        with client.session_transaction() as sess:
            sess['user_id'] = sample_user; sess['is_admin'] = False
        client.post(f'/cart/add/{sample_product}', data={'quantity': '1'})
        resp = client.post('/checkout', data={
            'address': 'Jl. Test', 'payment_method': 'cod'
        }, follow_redirects=True)
        assert b'Pesanan berhasil dibuat' in resp.data
        with app.app_context():
            from database import Order
            o = Order.query.first()
            assert o.payment_method == 'cod'
            assert o.payment_status == 'unpaid'

    def test_checkout_transfer(self, client, app, sample_user, sample_product):
        """WB-23: Checkout dengan transfer bank berhasil"""
        with client.session_transaction() as sess:
            sess['user_id'] = sample_user; sess['is_admin'] = False
        client.post(f'/cart/add/{sample_product}', data={'quantity': '1'})
        resp = client.post('/checkout', data={
            'address': 'Jl. Test', 'payment_method': 'transfer'
        }, follow_redirects=True)
        assert b'Pesanan berhasil dibuat' in resp.data

    def test_checkout_ewallet_valid(self, client, app, sample_user, sample_product):
        """WB-24: Checkout e-wallet dengan jenis valid berhasil"""
        with client.session_transaction() as sess:
            sess['user_id'] = sample_user; sess['is_admin'] = False
        client.post(f'/cart/add/{sample_product}', data={'quantity': '1'})
        resp = client.post('/checkout', data={
            'address': 'Jl. Test', 'payment_method': 'ewallet', 'ewallet_type': 'gopay'
        }, follow_redirects=True)
        assert b'Pesanan berhasil dibuat' in resp.data

    def test_checkout_ewallet_no_type(self, client, app, sample_user, sample_product):
        """WB-25: Checkout e-wallet tanpa pilih jenis ditolak"""
        with client.session_transaction() as sess:
            sess['user_id'] = sample_user; sess['is_admin'] = False
        client.post(f'/cart/add/{sample_product}', data={'quantity': '1'})
        resp = client.post('/checkout', data={
            'address': 'Jl. Test', 'payment_method': 'ewallet', 'ewallet_type': ''
        }, follow_redirects=True)
        assert b'Pilih jenis e-wallet' in resp.data

    def test_checkout_invalid_payment_method(self, client, app, sample_user, sample_product):
        """WB-26: Checkout dengan metode tidak valid ditolak"""
        with client.session_transaction() as sess:
            sess['user_id'] = sample_user; sess['is_admin'] = False
        client.post(f'/cart/add/{sample_product}', data={'quantity': '1'})
        resp = client.post('/checkout', data={
            'address': 'Jl. Test', 'payment_method': 'bitcoin'
        }, follow_redirects=True)
        assert b'tidak valid' in resp.data

    def test_confirm_cod_payment(self, client, app, sample_user, sample_product):
        """WB-27: Konfirmasi COD mengubah status jadi paid & processing"""
        with client.session_transaction() as sess:
            sess['user_id'] = sample_user; sess['is_admin'] = False
        client.post(f'/cart/add/{sample_product}', data={'quantity': '1'})
        client.post('/checkout', data={'address': 'Jl. Test', 'payment_method': 'cod'})
        with app.app_context():
            from database import Order
            order_id = Order.query.first().id
        resp = client.post(f'/orders/{order_id}/pay', follow_redirects=True)
        assert b'Kurir akan segera mengantar' in resp.data
        with app.app_context():
            from database import Order
            o = Order.query.get(order_id)
            assert o.payment_status == 'paid'
            assert o.status == 'processing'

    def test_confirm_transfer_payment(self, client, app, sample_user, sample_product):
        """WB-28: Konfirmasi transfer dengan nomor referensi berhasil"""
        with client.session_transaction() as sess:
            sess['user_id'] = sample_user; sess['is_admin'] = False
        client.post(f'/cart/add/{sample_product}', data={'quantity': '1'})
        client.post('/checkout', data={'address': 'Jl. Test', 'payment_method': 'transfer'})
        with app.app_context():
            from database import Order
            order_id = Order.query.first().id
        resp = client.post(f'/orders/{order_id}/pay', data={'proof_note': 'TRF-BCA-123456'}, follow_redirects=True)
        assert b'Bukti transfer diterima' in resp.data

    def test_confirm_transfer_no_proof(self, client, app, sample_user, sample_product):
        """WB-29: Konfirmasi transfer tanpa referensi ditolak"""
        with client.session_transaction() as sess:
            sess['user_id'] = sample_user; sess['is_admin'] = False
        client.post(f'/cart/add/{sample_product}', data={'quantity': '1'})
        client.post('/checkout', data={'address': 'Jl. Test', 'payment_method': 'transfer'})
        with app.app_context():
            from database import Order
            order_id = Order.query.first().id
        resp = client.post(f'/orders/{order_id}/pay', data={'proof_note': ''}, follow_redirects=True)
        assert b'nomor referensi' in resp.data
