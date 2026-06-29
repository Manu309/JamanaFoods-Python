import os
import json
import stripe
from datetime import datetime
from flask import (Flask, render_template, redirect, url_for,
                   flash, request, session, jsonify, abort)
from flask_sqlalchemy import SQLAlchemy
from flask_login import (LoginManager, UserMixin, login_user,
                          logout_user, login_required, current_user)
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret-key-change-me')
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'sqlite:///jamans_food.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

stripe.api_key = os.getenv('STRIPE_SECRET_KEY', '')
STRIPE_PUBLISHABLE_KEY = os.getenv('STRIPE_PUBLISHABLE_KEY', '')
STRIPE_WEBHOOK_SECRET = os.getenv('STRIPE_WEBHOOK_SECRET', '')

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message_category = 'info'

# ── Models ─────────────────────────────────────────────────────────────────

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    orders = db.relationship('Order', backref='user', lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    price = db.Column(db.Float, nullable=False)        # numeric price per lb or per piece
    price_label = db.Column(db.String(30), nullable=False)  # display string e.g. "$8/lb"
    price_unit = db.Column(db.String(20), default='lb')     # 'lb' or 'piece'
    category = db.Column(db.String(50), nullable=False)
    image_url = db.Column(db.String(500), nullable=False)
    in_stock = db.Column(db.Boolean, default=True)
    order_items = db.relationship('OrderItem', backref='product', lazy=True)


class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    guest_email = db.Column(db.String(120), nullable=True)
    stripe_session_id = db.Column(db.String(200), unique=True, nullable=True)
    stripe_payment_intent = db.Column(db.String(200), nullable=True)
    status = db.Column(db.String(30), default='pending')  # pending/paid/failed
    total_amount = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    items = db.relationship('OrderItem', backref='order', lazy=True)

    @property
    def customer_email(self):
        if self.user:
            return self.user.email
        return self.guest_email


class OrderItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    quantity = db.Column(db.Float, nullable=False)  # lbs or pieces
    unit_price = db.Column(db.Float, nullable=False)
    subtotal = db.Column(db.Float, nullable=False)


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# ── Seed Data ───────────────────────────────────────────────────────────────

SEED_PRODUCTS = [
    # Sweets
    dict(name="Mysore Pak", category="Sweets",
         price=8.0, price_label="$8/lb", price_unit="lb",
         description="Authentic homemade Andhra-style Mysore Pak prepared with pure ghee, roasted besan, and sugar. Light, airy, and irresistibly soft.",
         image_url="https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcQG0U3tlzI6A8tx8nkcysueaIa9J9WeBcheuw&s"),
    dict(name="Boondi Laddu", category="Sweets",
         price=9.0, price_label="$9/lb", price_unit="lb",
         description="Traditional homemade Boondi Laddu made with crispy gram flour pearls (boondi), pure ghee, sugar syrup, and aromatic cardamom. Soft, flavorful, and perfect for festivals, celebrations, and gifting.",
         image_url="https://i.pinimg.com/736x/f2/57/c9/f257c9d565f3e219a4a951aaa734838e.jpg"),
    dict(name="Kaju Katli", category="Sweets",
         price=13.99, price_label="$13.99/lb", price_unit="lb",
         description="Premium homemade Kaju Katli prepared with high-quality cashews, sugar, and a touch of ghee. Smooth, rich, and melt-in-the-mouth texture, perfect for celebrations and gifting.",
         image_url="https://cdn2.foodviva.com/static-content/food-images/desserts-sweets-recipes/kaju-katli/kaju-katli-1.jpg"),
    dict(name="Almond Katli", category="Sweets",
         price=14.99, price_label="$14.99/lb", price_unit="lb",
         description="Delicious homemade Almond Katli made with premium almonds, sugar, and pure ghee. Nutritious, flavorful, and crafted with traditional recipes for a rich taste experience.",
         image_url="https://www.lifeisforfood.com/wp-content/uploads/2021/11/Badam-Katli-1.jpg"),
    dict(name="Ravva Laddu", category="Sweets",
         price=9.0, price_label="$9/lb", price_unit="lb",
         description="Traditional homemade Ravva Laddu made with roasted semolina, pure ghee, sugar, and cashews. Soft, aromatic, and a favorite sweet for festivals and family gatherings.",
         image_url="https://www.indianveggiedelight.com/wp-content/uploads/2023/08/rava-ladoo.jpg"),
    dict(name="Madatha Kaja", category="Sweets",
         price=12.99, price_label="$12.99", price_unit="piece",
         description="Authentic Andhra-style Madatha Kaja featuring delicate flaky layers soaked in sugar syrup. Crispy on the outside, juicy on the inside, and freshly prepared for a traditional sweet experience.",
         image_url="https://i.ytimg.com/vi/L5Z04uy5OR4/hqdefault.jpg"),
    dict(name="Jangri", category="Sweets",
         price=12.99, price_label="$12.99", price_unit="piece",
         description="Freshly made Jangri crafted from urad dal batter and soaked in aromatic sugar syrup. Bright, juicy, and delightfully sweet with a traditional festive flavor.",
         image_url="https://goldenbakerymusiri.com/wp-content/uploads/2025/10/Jangiri.jpg"),
    dict(name="Sweet Bobbatlu", category="Sweets",
         price=12.99, price_label="$12.99", price_unit="piece",
         description="Traditional Sweet Bobbatlu (Puran Poli) stuffed with sweet lentil filling, flavored with cardamom, and cooked with ghee. Soft, rich, and perfect for festive occasions.",
         image_url="https://m.media-amazon.com/images/I/61t0KoIuDpL.jpg"),
    dict(name="Dry Fruits Laddu", category="Sweets",
         price=15.99, price_label="$15.99", price_unit="piece",
         description="Healthy homemade Dry Fruits Laddu packed with premium dates, almonds, cashews, pistachios, and other nutritious nuts. Naturally sweet, energy-rich, and preservative-free.",
         image_url="https://m.media-amazon.com/images/I/71Rmtapno8S._AC_UF350,350_QL80_.jpg"),
    # Snacks
    dict(name="Mixture", category="Snacks",
         price=10.0, price_label="$10/lb", price_unit="lb",
         description="Classic South Indian Mixture made with crispy sev, roasted peanuts, fried lentils, curry leaves, and aromatic spices. A crunchy and flavorful snack perfect for tea time and gatherings.",
         image_url="https://m.media-amazon.com/images/I/61ApQNYnNKL.jpg"),
    dict(name="Chekkalu/Nippatlu", category="Snacks",
         price=11.99, price_label="$11.99/lb", price_unit="lb",
         description="Traditional Andhra-style Chekkalu (Nippatlu) prepared with rice flour, butter, peanuts, curry leaves, and spices. Crispy, savory, and handcrafted for an authentic homemade taste.",
         image_url="https://www.distacart.com/cdn/shop/products/J8ukVLlHjQ_600x.jpg?v=1762273889"),
    dict(name="Ribbon Pakora", category="Snacks",
         price=11.99, price_label="$11.99/lb", price_unit="lb",
         description="Crunchy Ribbon Pakora made from rice flour, gram flour, butter, and mild spices. Light, crispy, and a favorite festive snack enjoyed by all ages.",
         image_url="https://www.grab2buy.com/cdn/shop/files/LnuIk0iPOp-501202.jpg?v=1757337470&width=600"),
    dict(name="Murukulu", category="Snacks",
         price=12.99, price_label="$12.99/lb", price_unit="lb",
         description="Traditional homemade Murukulu made with rice flour, lentil flour, sesame seeds, and aromatic spices. Crispy, crunchy, and freshly prepared using authentic South Indian recipes.",
         image_url="https://m.media-amazon.com/images/I/51CsQr2yZzL._AC_UF894,1000_QL80_.jpg"),
]


def seed_database():
    if Product.query.count() == 0:
        for p in SEED_PRODUCTS:
            db.session.add(Product(**p))
        db.session.commit()


# ── Cart helpers ────────────────────────────────────────────────────────────

def get_cart():
    return session.get('cart', {})


def save_cart(cart):
    session['cart'] = cart
    session.modified = True


def cart_total(cart):
    total = 0.0
    for pid, item in cart.items():
        total += item['price'] * item['quantity']
    return round(total, 2)


def cart_count(cart):
    return sum(item['quantity'] for item in cart.values())


# ── Routes ──────────────────────────────────────────────────────────────────

@app.context_processor
def inject_cart():
    cart = get_cart()
    return dict(cart_count=cart_count(cart), cart=cart)


@app.route('/')
def index():
    sweets = Product.query.filter_by(category='Sweets', in_stock=True).all()
    snacks = Product.query.filter_by(category='Snacks', in_stock=True).all()
    return render_template('index.html', sweets=sweets, snacks=snacks)


@app.route('/shop')
def shop():
    category = request.args.get('category', 'All')
    if category == 'Sweets':
        products = Product.query.filter_by(category='Sweets', in_stock=True).all()
    elif category == 'Snacks':
        products = Product.query.filter_by(category='Snacks', in_stock=True).all()
    else:
        products = Product.query.filter_by(in_stock=True).all()
    return render_template('shop.html', products=products, active_category=category)


@app.route('/product/<int:product_id>')
def product_detail(product_id):
    product = Product.query.get_or_404(product_id)
    related = Product.query.filter_by(category=product.category, in_stock=True)\
                           .filter(Product.id != product_id).limit(4).all()
    return render_template('product_detail.html', product=product, related=related)


# ── Cart routes ─────────────────────────────────────────────────────────────

@app.route('/cart')
def cart():
    cart = get_cart()
    products = {}
    for pid in cart:
        p = Product.query.get(int(pid))
        if p:
            products[pid] = p
    total = cart_total(cart)
    return render_template('cart.html', cart=cart, products=products, total=total)


@app.route('/cart/add/<int:product_id>', methods=['POST'])
def add_to_cart(product_id):
    product = Product.query.get_or_404(product_id)
    quantity = float(request.form.get('quantity', 1))
    if quantity <= 0:
        flash('Please enter a valid quantity.', 'warning')
        return redirect(request.referrer or url_for('shop'))

    cart = get_cart()
    pid = str(product_id)
    if pid in cart:
        cart[pid]['quantity'] = round(cart[pid]['quantity'] + quantity, 2)
    else:
        cart[pid] = {
            'name': product.name,
            'price': product.price,
            'price_label': product.price_label,
            'price_unit': product.price_unit,
            'image_url': product.image_url,
            'quantity': quantity,
        }
    save_cart(cart)
    flash(f'"{product.name}" added to your cart!', 'success')
    return redirect(request.referrer or url_for('shop'))


@app.route('/cart/update/<int:product_id>', methods=['POST'])
def update_cart(product_id):
    pid = str(product_id)
    quantity = float(request.form.get('quantity', 0))
    cart = get_cart()
    if pid in cart:
        if quantity <= 0:
            del cart[pid]
        else:
            cart[pid]['quantity'] = round(quantity, 2)
    save_cart(cart)
    return redirect(url_for('cart'))


@app.route('/cart/remove/<int:product_id>')
def remove_from_cart(product_id):
    cart = get_cart()
    cart.pop(str(product_id), None)
    save_cart(cart)
    flash('Item removed from cart.', 'info')
    return redirect(url_for('cart'))


@app.route('/cart/clear')
def clear_cart():
    save_cart({})
    return redirect(url_for('cart'))


# ── Auth routes ─────────────────────────────────────────────────────────────

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm = request.form.get('confirm_password', '')

        if not all([name, email, password, confirm]):
            flash('All fields are required.', 'danger')
        elif password != confirm:
            flash('Passwords do not match.', 'danger')
        elif len(password) < 6:
            flash('Password must be at least 6 characters.', 'danger')
        elif User.query.filter_by(email=email).first():
            flash('An account with that email already exists.', 'danger')
        else:
            user = User(name=name, email=email)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            login_user(user)
            flash(f'Welcome, {name}! Your account has been created.', 'success')
            return redirect(url_for('index'))
    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        remember = bool(request.form.get('remember'))
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            login_user(user, remember=remember)
            flash(f'Welcome back, {user.name}!', 'success')
            next_page = request.args.get('next')
            return redirect(next_page or url_for('index'))
        flash('Invalid email or password.', 'danger')
    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))


@app.route('/account')
@login_required
def account():
    orders = Order.query.filter_by(user_id=current_user.id)\
                        .order_by(Order.created_at.desc()).all()
    return render_template('account.html', orders=orders)


# ── Checkout / Stripe ────────────────────────────────────────────────────────

@app.route('/checkout')
def checkout():
    cart = get_cart()
    if not cart:
        flash('Your cart is empty.', 'warning')
        return redirect(url_for('shop'))
    total = cart_total(cart)
    return render_template('checkout.html',
                           cart=cart, total=total,
                           stripe_pub_key=STRIPE_PUBLISHABLE_KEY)


@app.route('/create-checkout-session', methods=['POST'])
def create_checkout_session():
    cart = get_cart()
    if not cart:
        return jsonify(error='Cart is empty'), 400

    line_items = []
    for pid, item in cart.items():
        unit = item.get('price_unit', 'lb')
        qty_display = f"{item['quantity']} {unit}"
        line_items.append({
            'price_data': {
                'currency': 'usd',
                'product_data': {
                    'name': item['name'],
                    'description': f"Quantity: {qty_display}",
                    'images': [item['image_url']],
                },
                'unit_amount': int(item['price'] * item['quantity'] * 100),
            },
            'quantity': 1,
        })

    guest_email = request.form.get('email', '')
    customer_email = current_user.email if current_user.is_authenticated else guest_email

    try:
        checkout_session = stripe.checkout.Session.create(
            payment_method_types=['card'],
            line_items=line_items,
            mode='payment',
            customer_email=customer_email or None,
            success_url=url_for('checkout_success', _external=True)
                        + '?session_id={CHECKOUT_SESSION_ID}',
            cancel_url=url_for('checkout_cancel', _external=True),
            metadata={
                'cart': json.dumps({
                    pid: {'quantity': item['quantity'], 'price': item['price']}
                    for pid, item in cart.items()
                }),
                'user_id': str(current_user.id) if current_user.is_authenticated else '',
                'guest_email': guest_email,
            }
        )
        return jsonify(url=checkout_session.url)
    except stripe.error.StripeError as e:
        return jsonify(error=str(e)), 500


@app.route('/checkout/success')
def checkout_success():
    session_id = request.args.get('session_id')
    order = None
    if session_id:
        order = Order.query.filter_by(stripe_session_id=session_id).first()
        if not order:
            # Fulfil the order now (webhook may not have fired yet)
            try:
                stripe_session = stripe.checkout.Session.retrieve(session_id)
                if stripe_session.payment_status == 'paid':
                    _fulfill_order(stripe_session)
                    order = Order.query.filter_by(stripe_session_id=session_id).first()
            except Exception:
                pass
    save_cart({})
    return render_template('checkout_success.html', order=order)


@app.route('/checkout/cancel')
def checkout_cancel():
    flash('Your payment was cancelled. Your cart is still saved.', 'warning')
    return redirect(url_for('cart'))


# ── Stripe Webhook ───────────────────────────────────────────────────────────

@app.route('/webhook/stripe', methods=['POST'])
def stripe_webhook():
    payload = request.get_data(as_text=True)
    sig_header = request.headers.get('Stripe-Signature')

    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, STRIPE_WEBHOOK_SECRET
        )
    except (ValueError, stripe.error.SignatureVerificationError):
        return '', 400

    if event['type'] == 'checkout.session.completed':
        stripe_session = event['data']['object']
        if stripe_session['payment_status'] == 'paid':
            _fulfill_order(stripe_session)

    return '', 200


def _fulfill_order(stripe_session):
    if Order.query.filter_by(stripe_session_id=stripe_session['id']).first():
        return  # already fulfilled

    metadata = stripe_session.get('metadata', {})
    cart_data = json.loads(metadata.get('cart', '{}'))
    user_id = metadata.get('user_id') or None
    guest_email = metadata.get('guest_email') or stripe_session.get('customer_email')

    total = stripe_session['amount_total'] / 100.0
    order = Order(
        user_id=int(user_id) if user_id else None,
        guest_email=guest_email if not user_id else None,
        stripe_session_id=stripe_session['id'],
        stripe_payment_intent=stripe_session.get('payment_intent'),
        status='paid',
        total_amount=total,
    )
    db.session.add(order)
    db.session.flush()

    for pid, info in cart_data.items():
        product = Product.query.get(int(pid))
        if product:
            qty = float(info['quantity'])
            price = float(info['price'])
            db.session.add(OrderItem(
                order_id=order.id,
                product_id=product.id,
                quantity=qty,
                unit_price=price,
                subtotal=round(qty * price, 2),
            ))
    db.session.commit()


# ── Error pages ──────────────────────────────────────────────────────────────

@app.errorhandler(404)
def not_found(e):
    return render_template('404.html'), 404


@app.errorhandler(500)
def server_error(e):
    return render_template('500.html'), 500


# ── Bootstrap ────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        seed_database()
    app.run(debug=True)
