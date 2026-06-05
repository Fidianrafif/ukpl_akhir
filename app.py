from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, send_from_directory
from werkzeug.utils import secure_filename
from database import db, User, Product, CartItem, Order, OrderItem
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///toko.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = os.path.join(os.path.dirname(__file__), 'static', 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024  # 5MB max
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

db.init_app(app)

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Silakan login terlebih dahulu.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        user = User.query.get(session['user_id'])
        if not user or not user.is_admin:
            flash('Akses ditolak. Hanya admin yang diizinkan.', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated

@app.route('/')
def index():
    products = Product.query.filter_by(is_active=True).all()
    return render_template('index.html', products=products)

@app.route('/product/<int:product_id>')
def product_detail(product_id):
    product = Product.query.get_or_404(product_id)
    return render_template('product_detail.html', product=product)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        if not name or not email or not password:
            flash('Semua field wajib diisi.', 'danger')
            return render_template('auth/register.html')
        if User.query.filter_by(email=email).first():
            flash('Email sudah terdaftar.', 'danger')
            return render_template('auth/register.html')
        user = User(name=name, email=email, password_hash=generate_password_hash(password))
        db.session.add(user)
        db.session.commit()
        flash('Registrasi berhasil! Silakan login.', 'success')
        return redirect(url_for('login'))
    return render_template('auth/register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password_hash, password):
            session['user_id'] = user.id
            session['user_name'] = user.name
            session['is_admin'] = user.is_admin
            flash(f'Selamat datang, {user.name}!', 'success')
            return redirect(url_for('admin_dashboard') if user.is_admin else url_for('index'))
        flash('Email atau password salah.', 'danger')
    return render_template('auth/login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Berhasil logout.', 'info')
    return redirect(url_for('index'))

@app.route('/cart')
@login_required
def cart():
    items = CartItem.query.filter_by(user_id=session['user_id']).all()
    total = sum(i.product.price * i.quantity for i in items)
    return render_template('cart.html', items=items, total=total)

@app.route('/cart/add/<int:product_id>', methods=['POST'])
@login_required
def add_to_cart(product_id):
    product = Product.query.get_or_404(product_id)
    qty = int(request.form.get('quantity', 1))
    if qty < 1:
        flash('Jumlah tidak valid.', 'danger')
        return redirect(url_for('product_detail', product_id=product_id))
    if product.stock < qty:
        flash('Stok tidak mencukupi.', 'danger')
        return redirect(url_for('product_detail', product_id=product_id))
    item = CartItem.query.filter_by(user_id=session['user_id'], product_id=product_id).first()
    if item:
        new_qty = item.quantity + qty
        if product.stock < new_qty:
            flash('Stok tidak mencukupi.', 'danger')
            return redirect(url_for('cart'))
        item.quantity = new_qty
    else:
        item = CartItem(user_id=session['user_id'], product_id=product_id, quantity=qty)
        db.session.add(item)
    db.session.commit()
    flash(f'{product.name} ditambahkan ke keranjang.', 'success')
    return redirect(url_for('cart'))

@app.route('/cart/update/<int:item_id>', methods=['POST'])
@login_required
def update_cart(item_id):
    item = CartItem.query.get_or_404(item_id)
    if item.user_id != session['user_id']:
        flash('Akses ditolak.', 'danger')
        return redirect(url_for('cart'))
    qty = int(request.form.get('quantity', 1))
    if qty < 1:
        db.session.delete(item)
    elif item.product.stock < qty:
        flash('Stok tidak mencukupi.', 'danger')
        return redirect(url_for('cart'))
    else:
        item.quantity = qty
    db.session.commit()
    return redirect(url_for('cart'))

@app.route('/cart/remove/<int:item_id>', methods=['POST'])
@login_required
def remove_from_cart(item_id):
    item = CartItem.query.get_or_404(item_id)
    if item.user_id != session['user_id']:
        flash('Akses ditolak.', 'danger')
        return redirect(url_for('cart'))
    db.session.delete(item)
    db.session.commit()
    flash('Item dihapus dari keranjang.', 'info')
    return redirect(url_for('cart'))

@app.route('/checkout', methods=['POST'])
@login_required
def checkout():
    items = CartItem.query.filter_by(user_id=session['user_id']).all()
    if not items:
        flash('Keranjang kosong.', 'warning')
        return redirect(url_for('cart'))
    address = request.form.get('address', '').strip()
    if not address:
        flash('Alamat pengiriman wajib diisi.', 'danger')
        return redirect(url_for('cart'))

    payment_method = request.form.get('payment_method', 'cod')
    ewallet_type   = request.form.get('ewallet_type', None)

    if payment_method not in ['cod', 'transfer', 'ewallet']:
        flash('Metode pembayaran tidak valid.', 'danger')
        return redirect(url_for('cart'))
    if payment_method == 'ewallet' and ewallet_type not in ['gopay', 'ovo', 'dana']:
        flash('Pilih jenis e-wallet terlebih dahulu.', 'danger')
        return redirect(url_for('cart'))

    total = sum(i.product.price * i.quantity for i in items)
    order = Order(
        user_id        = session['user_id'],
        total_price    = total,
        address        = address,
        status         = 'pending',
        payment_method = payment_method,
        payment_status = 'unpaid',
        ewallet_type   = ewallet_type if payment_method == 'ewallet' else None
    )
    db.session.add(order)
    db.session.flush()
    for item in items:
        if item.product.stock < item.quantity:
            db.session.rollback()
            flash(f'Stok {item.product.name} tidak mencukupi.', 'danger')
            return redirect(url_for('cart'))
        oi = OrderItem(order_id=order.id, product_id=item.product_id, quantity=item.quantity, price=item.product.price)
        item.product.stock -= item.quantity
        db.session.add(oi)
        db.session.delete(item)
    db.session.commit()
    flash('Pesanan berhasil dibuat!', 'success')
    return redirect(url_for('order_detail', order_id=order.id))


@app.route('/orders/<int:order_id>/pay', methods=['POST'])
@login_required
def confirm_payment(order_id):
    order = Order.query.get_or_404(order_id)
    if order.user_id != session['user_id']:
        flash('Akses ditolak.', 'danger')
        return redirect(url_for('orders'))
    if order.payment_status == 'paid':
        flash('Pembayaran sudah dikonfirmasi sebelumnya.', 'info')
        return redirect(url_for('order_detail', order_id=order_id))

    if order.payment_method == 'cod':
        order.payment_status = 'paid'
        order.status = 'processing'
        db.session.commit()
        flash('Pesanan dikonfirmasi! Kurir akan segera mengantar.', 'success')

    elif order.payment_method == 'transfer':
        proof = request.form.get('proof_note', '').strip()
        if not proof:
            flash('Masukkan nomor referensi transfer.', 'danger')
            return redirect(url_for('order_detail', order_id=order_id))
        order.payment_proof  = proof
        order.payment_status = 'paid'
        order.status         = 'processing'
        db.session.commit()
        flash('Bukti transfer diterima! Pesanan sedang diproses.', 'success')

    elif order.payment_method == 'ewallet':
        kode = request.form.get('ewallet_code', '').strip()
        if not kode:
            flash('Masukkan kode pembayaran e-wallet.', 'danger')
            return redirect(url_for('order_detail', order_id=order_id))
        order.payment_proof  = kode
        order.payment_status = 'paid'
        order.status         = 'processing'
        db.session.commit()
        flash('Pembayaran e-wallet berhasil! Pesanan sedang diproses.', 'success')

    return redirect(url_for('order_detail', order_id=order_id))

@app.route('/orders')
@login_required
def orders():
    user_orders = Order.query.filter_by(user_id=session['user_id']).order_by(Order.created_at.desc()).all()
    return render_template('orders.html', orders=user_orders)

@app.route('/orders/<int:order_id>')
@login_required
def order_detail(order_id):
    order = Order.query.get_or_404(order_id)
    if order.user_id != session['user_id'] and not session.get('is_admin'):
        flash('Akses ditolak.', 'danger')
        return redirect(url_for('orders'))
    return render_template('order_detail.html', order=order)

@app.route('/admin')
@admin_required
def admin_dashboard():
    total_products = Product.query.count()
    total_orders = Order.query.count()
    total_users = User.query.filter_by(is_admin=False).count()
    pending_orders = Order.query.filter_by(status='pending').count()
    recent_orders = Order.query.order_by(Order.created_at.desc()).limit(5).all()
    return render_template('admin/dashboard.html', total_products=total_products,
                           total_orders=total_orders, total_users=total_users,
                           pending_orders=pending_orders, recent_orders=recent_orders)

@app.route('/admin/products')
@admin_required
def admin_products():
    products = Product.query.order_by(Product.id.desc()).all()
    return render_template('admin/products.html', products=products)

@app.route('/admin/products/add', methods=['GET', 'POST'])
@admin_required
def admin_add_product():
    if request.method == 'POST':
        name        = request.form.get('name', '').strip()
        description = request.form.get('description', '').strip()
        price       = request.form.get('price', 0)
        stock       = request.form.get('stock', 0)
        category    = request.form.get('category', '').strip()
        image_url   = request.form.get('image_url', '').strip()

        if not name or not price:
            flash('Nama dan harga wajib diisi.', 'danger')
            return render_template('admin/product_form.html', product=None)

        # Handle file upload (prioritas atas URL)
        file = request.files.get('image_file')
        if file and file.filename and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            import uuid
            ext = filename.rsplit('.', 1)[1].lower()
            filename = f"{uuid.uuid4().hex}.{ext}"
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            image_url = f"/static/uploads/{filename}"

        product = Product(name=name, description=description, price=float(price),
                          stock=int(stock), category=category, image_url=image_url or None)
        db.session.add(product)
        db.session.commit()
        flash('Produk berhasil ditambahkan.', 'success')
        return redirect(url_for('admin_products'))
    return render_template('admin/product_form.html', product=None)

@app.route('/admin/products/edit/<int:product_id>', methods=['GET', 'POST'])
@admin_required
def admin_edit_product(product_id):
    product = Product.query.get_or_404(product_id)
    if request.method == 'POST':
        product.name        = request.form.get('name', '').strip()
        product.description = request.form.get('description', '').strip()
        product.price       = float(request.form.get('price', 0))
        product.stock       = int(request.form.get('stock', 0))
        product.category    = request.form.get('category', '').strip()
        product.is_active   = 'is_active' in request.form
        image_url           = request.form.get('image_url', '').strip()

        # Handle file upload (prioritas atas URL)
        file = request.files.get('image_file')
        if file and file.filename and allowed_file(file.filename):
            # Upload file baru -> hapus file lama kalau dari upload
            if product.image_url and product.image_url.startswith('/static/uploads/'):
                old_path = os.path.join(os.path.dirname(__file__), product.image_url.lstrip('/'))
                if os.path.exists(old_path):
                    os.remove(old_path)
            import uuid
            ext = secure_filename(file.filename).rsplit('.', 1)[1].lower()
            filename = f"{uuid.uuid4().hex}.{ext}"
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            product.image_url = f"/static/uploads/{filename}"
        elif image_url:
            # Isi URL baru -> pakai URL itu
            product.image_url = image_url
        # Kalau keduanya kosong -> JANGAN ubah gambar lama, biarkan tetap

        db.session.commit()
        flash('Produk berhasil diperbarui.', 'success')
        return redirect(url_for('admin_products'))
    return render_template('admin/product_form.html', product=product)

@app.route('/admin/products/delete/<int:product_id>', methods=['POST'])
@admin_required
def admin_delete_product(product_id):
    product = Product.query.get_or_404(product_id)
    product.is_active = False
    db.session.commit()
    flash('Produk berhasil dinonaktifkan.', 'info')
    return redirect(url_for('admin_products'))

@app.route('/admin/orders')
@admin_required
def admin_orders():
    all_orders = Order.query.order_by(Order.created_at.desc()).all()
    return render_template('admin/orders.html', orders=all_orders)

@app.route('/admin/orders/<int:order_id>/status', methods=['POST'])
@admin_required
def admin_update_order_status(order_id):
    order = Order.query.get_or_404(order_id)
    status = request.form.get('status')
    if status in ['pending', 'processing', 'shipped', 'delivered', 'cancelled']:
        order.status = status
        db.session.commit()
        flash(f'Status order #{order_id} diperbarui ke {status}.', 'success')
    return redirect(url_for('admin_orders'))

@app.route('/api/products', methods=['GET'])
def api_products():
    products = Product.query.filter_by(is_active=True).all()
    return jsonify([{'id': p.id, 'name': p.name, 'price': p.price, 'stock': p.stock, 'category': p.category} for p in products])

@app.route('/api/products/<int:product_id>', methods=['GET'])
def api_product_detail(product_id):
    product = Product.query.get_or_404(product_id)
    return jsonify({'id': product.id, 'name': product.name, 'description': product.description, 'price': product.price, 'stock': product.stock, 'category': product.category, 'is_active': product.is_active})

@app.route('/api/health', methods=['GET'])
def api_health():
    return jsonify({'status': 'ok', 'message': 'Toko Online API berjalan'}), 200

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
