from app import app
from database import db, User, Product
from werkzeug.security import generate_password_hash

def seed():
    with app.app_context():
        db.create_all()
        if not User.query.filter_by(email='admin@toko.com').first():
            admin = User(name='Admin', email='admin@toko.com',
                         password_hash=generate_password_hash('admin123'), is_admin=True)
            db.session.add(admin)

        if not User.query.filter_by(email='user@toko.com').first():
            user = User(name='Budi Santoso', email='user@toko.com',
                        password_hash=generate_password_hash('user123'))
            db.session.add(user)

        products = [
            Product(name='Laptop ASUS VivoBook', description='Laptop ringan untuk produktivitas sehari-hari, RAM 8GB, SSD 512GB',
                    price=8500000, stock=10, category='Elektronik',
                    image_url='https://images.unsplash.com/photo-1496181133206-80ce9b88a853?w=400&h=300&fit=crop'),
            Product(name='Mouse Wireless Logitech', description='Mouse wireless ergonomis, baterai tahan lama',
                    price=350000, stock=25, category='Aksesoris',
                    image_url='https://images.unsplash.com/photo-1527864550417-7fd91fc51a46?w=400&h=300&fit=crop'),
            Product(name='Keyboard Mechanical', description='Keyboard mechanical dengan switch blue, RGB backlight',
                    price=750000, stock=15, category='Aksesoris',
                    image_url='https://images.unsplash.com/photo-1541140532154-b024d705b90a?w=400&h=300&fit=crop'),
            Product(name='Monitor LG 24"', description='Monitor IPS Full HD 75Hz, eye care technology',
                    price=2200000, stock=8, category='Elektronik',
                    image_url='https://images.unsplash.com/photo-1527443224154-c4a573d5e6b3?w=400&h=300&fit=crop'),
            Product(name='Headphone Sony WH-1000XM4', description='Headphone noise-cancelling premium, baterai 30 jam',
                    price=3500000, stock=5, category='Audio',
                    image_url='https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=400&h=300&fit=crop'),
            Product(name='Webcam Logitech C920', description='Webcam Full HD 1080p untuk video conference',
                    price=850000, stock=12, category='Aksesoris',
                    image_url='https://images.unsplash.com/photo-1587826080692-f439cd0b70da?w=400&h=300&fit=crop'),
            Product(name='SSD External 1TB', description='SSD portable kecepatan tinggi, USB 3.2',
                    price=1200000, stock=20, category='Storage',
                    image_url='https://images.unsplash.com/photo-1597872200969-2b65d56bd16b?w=400&h=300&fit=crop'),
            Product(name='Charger USB-C 65W', description='Charger GaN cepat, kompatibel berbagai laptop',
                    price=280000, stock=30, category='Aksesoris',
                    image_url='https://images.unsplash.com/photo-1609091839311-d5365f9ff1c5?w=400&h=300&fit=crop'),
        ]
        for p in products:
            if not Product.query.filter_by(name=p.name).first():
                db.session.add(p)

        db.session.commit()
        print("Seed berhasil!")
        print("Admin : admin@toko.com / admin123")
        print("User  : user@toko.com  / user123")

if __name__ == '__main__':
    seed()
