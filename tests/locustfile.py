"""
LOAD TESTING & STRESS TESTING dengan Locust
Jalankan: locust -f tests/locustfile.py --host=http://localhost:5000

Load Test  : locust --users 50 --spawn-rate 5 --run-time 60s
Stress Test: locust --users 200 --spawn-rate 20 --run-time 120s
"""
from locust import HttpUser, task, between
import random

class NormalUser(HttpUser):
    """Simulasi user biasa: browse produk"""
    wait_time = between(1, 3)
    weight = 3

    def on_start(self):
        """Login sebelum mulai testing"""
        self.client.post('/login', data={
            'email': 'user@toko.com',
            'password': 'user123'
        })

    @task(5)
    def browse_homepage(self):
        """Load test: Akses halaman utama"""
        self.client.get('/', name='[GET] Homepage')

    @task(3)
    def view_product(self):
        """Load test: Lihat detail produk"""
        product_id = random.randint(1, 8)
        self.client.get(f'/product/{product_id}', name='[GET] Product Detail')

    @task(2)
    def view_cart(self):
        """Load test: Lihat keranjang"""
        self.client.get('/cart', name='[GET] Cart')

    @task(1)
    def view_orders(self):
        """Load test: Lihat riwayat order"""
        self.client.get('/orders', name='[GET] Orders')

    @task(2)
    def add_to_cart(self):
        """Load test: Tambah produk ke keranjang"""
        product_id = random.randint(1, 8)
        self.client.post(f'/cart/add/{product_id}',
                         data={'quantity': str(random.randint(1, 2))},
                         name='[POST] Add to Cart')

    @task(1)
    def api_products(self):
        """Load test: API endpoint produk"""
        self.client.get('/api/products', name='[GET] API Products')

    @task(1)
    def api_health(self):
        """Load test: Health check endpoint"""
        self.client.get('/api/health', name='[GET] API Health')


class GuestUser(HttpUser):
    """Simulasi pengunjung tanpa login"""
    wait_time = between(2, 5)
    weight = 2

    @task(5)
    def browse_homepage(self):
        self.client.get('/', name='[GET] Homepage (Guest)')

    @task(3)
    def view_product(self):
        product_id = random.randint(1, 8)
        self.client.get(f'/product/{product_id}', name='[GET] Product (Guest)')

    @task(1)
    def view_login_page(self):
        self.client.get('/login', name='[GET] Login Page')

    @task(1)
    def view_register_page(self):
        self.client.get('/register', name='[GET] Register Page')


class AdminUser(HttpUser):
    """Simulasi admin: kelola produk & order"""
    wait_time = between(2, 4)
    weight = 1

    def on_start(self):
        self.client.post('/login', data={
            'email': 'admin@toko.com',
            'password': 'admin123'
        })

    @task(3)
    def admin_dashboard(self):
        self.client.get('/admin', name='[GET] Admin Dashboard')

    @task(2)
    def admin_products(self):
        self.client.get('/admin/products', name='[GET] Admin Products')

    @task(1)
    def admin_orders(self):
        self.client.get('/admin/orders', name='[GET] Admin Orders')
