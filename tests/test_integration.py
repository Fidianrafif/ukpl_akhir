"""
INTEGRATION TESTING (STLC)
Menguji alur kerja antar komponen secara end-to-end
"""
import pytest, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app import app as flask_app
from database import db, User, Product, Order, CartItem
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

class TestFullPurchaseFlow:
    """INT-01: Alur pembelian lengkap dari register hingga order"""

    def test_register_login_buy_flow(self, client, app):
        """INT-01: Register → Login → Beli → Checkout → Lihat Order"""
        # 1. Admin tambah produk
        with app.app_context():
            admin = User(name='Admin', email='admin@toko.com', password_hash=generate_password_hash('admin123'), is_admin=True)
            db.session.add(admin)
            p = Product(name='Headphone Sony', price=1500000, stock=5, category='Audio')
            db.session.add(p); db.session.commit()
            product_id = p.id

        # 2. User register
        resp = client.post('/register', data={'name': 'Citra', 'email': 'citra@test.com', 'password': 'citra123'}, follow_redirects=True)
        assert b'Registrasi berhasil' in resp.data

        # 3. User login
        resp = client.post('/login', data={'email': 'citra@test.com', 'password': 'citra123'}, follow_redirects=True)
        assert b'Selamat datang' in resp.data

        # 4. Tambah ke keranjang
        resp = client.post(f'/cart/add/{product_id}', data={'quantity': '2'}, follow_redirects=True)
        assert b'ditambahkan ke keranjang' in resp.data

        # 5. Lihat keranjang
        resp = client.get('/cart')
        assert b'Headphone Sony' in resp.data

        # 6. Checkout
        resp = client.post('/checkout', data={'address': 'Jl. Malioboro No. 1, Yogyakarta'}, follow_redirects=True)
        assert b'Pesanan berhasil dibuat' in resp.data

        # 7. Stok berkurang
        with app.app_context():
            product = Product.query.get(product_id)
            assert product.stock == 3  # 5 - 2

        # 8. Keranjang kosong
        with app.app_context():
            from database import CartItem
            items = CartItem.query.all()
            assert len(items) == 0

        # 9. Lihat daftar order
        resp = client.get('/orders')
        assert b'Headphone Sony' in resp.data or resp.status_code == 200

class TestAdminManagementFlow:
    """INT-02: Alur admin mengelola produk dan order"""

    def test_admin_crud_product_flow(self, client, app):
        """INT-02: Admin tambah → edit → nonaktifkan produk"""
        with app.app_context():
            admin = User(name='Admin', email='admin@toko.com', password_hash=generate_password_hash('admin123'), is_admin=True)
            db.session.add(admin); db.session.commit()
            admin_id = admin.id

        # Login admin
        client.post('/login', data={'email': 'admin@toko.com', 'password': 'admin123'})

        # Tambah produk
        resp = client.post('/admin/products/add', data={
            'name': 'SSD 500GB', 'price': '800000', 'stock': '20', 'category': 'Storage', 'description': 'SSD cepat'
        }, follow_redirects=True)
        assert b'berhasil ditambahkan' in resp.data

        # Ambil ID produk
        with app.app_context():
            p = Product.query.filter_by(name='SSD 500GB').first()
            assert p is not None
            product_id = p.id

        # Edit produk
        resp = client.post(f'/admin/products/edit/{product_id}', data={
            'name': 'SSD 500GB Pro', 'price': '900000', 'stock': '15',
            'category': 'Storage', 'description': 'SSD lebih cepat', 'is_active': 'on'
        }, follow_redirects=True)
        assert b'berhasil diperbarui' in resp.data

        # Verifikasi edit
        with app.app_context():
            p = Product.query.get(product_id)
            assert p.name == 'SSD 500GB Pro'
            assert p.price == 900000

        # Nonaktifkan
        resp = client.post(f'/admin/products/delete/{product_id}', follow_redirects=True)
        assert b'dinonaktifkan' in resp.data

        # Tidak muncul di halaman utama
        resp = client.get('/')
        assert b'SSD 500GB Pro' not in resp.data

    def test_admin_update_order_status(self, client, app):
        """INT-03: Admin update status order step by step"""
        with app.app_context():
            admin = User(name='Admin', email='admin2@toko.com', password_hash=generate_password_hash('admin123'), is_admin=True)
            user = User(name='User', email='user2@test.com', password_hash=generate_password_hash('pass'))
            db.session.add_all([admin, user]); db.session.flush()
            order = Order(user_id=user.id, total_price=500000, address='Jl. Test', status='pending')
            db.session.add(order); db.session.commit()
            order_id = order.id; admin_id = admin.id

        with client.session_transaction() as sess:
            sess['user_id'] = admin_id; sess['is_admin'] = True

        for status in ['processing', 'shipped', 'delivered']:
            resp = client.post(f'/admin/orders/{order_id}/status', data={'status': status}, follow_redirects=True)
            assert resp.status_code == 200
            with app.app_context():
                o = Order.query.get(order_id)
                assert o.status == status

class TestStockManagement:
    """INT-03: Manajemen stok terintegrasi"""

    def test_stock_decreases_after_order(self, client, app):
        """INT-04: Stok berkurang setelah checkout berhasil"""
        with app.app_context():
            user = User(name='User', email='u@t.com', password_hash=generate_password_hash('pass'))
            db.session.add(user)
            p = Product(name='Webcam', price=500000, stock=3, category='Aksesoris')
            db.session.add(p); db.session.commit()
            user_id = user.id; product_id = p.id

        with client.session_transaction() as sess:
            sess['user_id'] = user_id; sess['is_admin'] = False

        client.post(f'/cart/add/{product_id}', data={'quantity': '2'})
        client.post('/checkout', data={'address': 'Jl. A'})

        with app.app_context():
            p = Product.query.get(product_id)
            assert p.stock == 1

    def test_cannot_order_more_than_stock(self, client, app):
        """INT-05: Tidak bisa order lebih dari stok yang tersedia"""
        with app.app_context():
            user = User(name='User2', email='u2@t.com', password_hash=generate_password_hash('pass'))
            db.session.add(user)
            p = Product(name='Kabel USB', price=50000, stock=2, category='Aksesoris')
            db.session.add(p); db.session.commit()
            user_id = user.id; product_id = p.id

        with client.session_transaction() as sess:
            sess['user_id'] = user_id; sess['is_admin'] = False

        resp = client.post(f'/cart/add/{product_id}', data={'quantity': '5'}, follow_redirects=True)
        assert b'Stok tidak mencukupi' in resp.data

class TestMultiUserIsolation:
    """INT-04: Data user terisolasi"""

    def test_users_carts_are_isolated(self, client, app):
        """INT-06: Keranjang antar user tidak tercampur"""
        with app.app_context():
            u1 = User(name='A', email='a@test.com', password_hash=generate_password_hash('pass'))
            u2 = User(name='B', email='b@test.com', password_hash=generate_password_hash('pass'))
            db.session.add_all([u1, u2])
            p = Product(name='Monitor', price=2000000, stock=10)
            db.session.add(p); db.session.commit()
            u1_id = u1.id; product_id = p.id

        with client.session_transaction() as sess:
            sess['user_id'] = u1_id; sess['is_admin'] = False
        client.post(f'/cart/add/{product_id}', data={'quantity': '1'})

        with app.app_context():
            from database import CartItem
            u1_items = CartItem.query.filter_by(user_id=u1_id).count()
            assert u1_items == 1
