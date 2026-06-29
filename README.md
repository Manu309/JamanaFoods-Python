# 🪔 Jaman's Homemade Food — eCommerce Website

A full-featured Flask eCommerce store for authentic South Indian sweets & snacks, with Stripe payment processing, user authentication, and a working cart/checkout.

---

## Features

- **Product Catalog** — Sweets & Snacks categories with 13 authentic items
- **Shopping Cart** — Add/update/remove items; persists across pages via session
- **Stripe Checkout** — Real payment processing via Stripe's hosted checkout page
- **User Auth** — Register, login, remember-me, and order history
- **Guest Checkout** — No account required to purchase
- **Order Tracking** — Orders saved to database after successful payment (via Stripe webhook)
- **Responsive Design** — Mobile-friendly warm South Indian aesthetic

---

## Quick Start

### 1. Install dependencies

```bash
cd jamans_food
pip install -r requirements.txt
```

### 2. Set up environment variables

```bash
cp .env.example .env
# Edit .env and add your Stripe API keys
```

Get your Stripe keys from: https://dashboard.stripe.com/apikeys  
Use **test keys** (`sk_test_...` / `pk_test_...`) during development.

### 3. Run the app

```bash
python app.py
```

Visit http://localhost:5000

### 4. Set up Stripe webhook (for local development)

Install the Stripe CLI: https://stripe.com/docs/stripe-cli

```bash
stripe listen --forward-to localhost:5000/webhook/stripe
```

Copy the `whsec_...` secret into your `.env` as `STRIPE_WEBHOOK_SECRET`.

---

## Testing Payments

Use Stripe's test card numbers:

| Card Number          | Result  |
|----------------------|---------|
| 4242 4242 4242 4242  | Success |
| 4000 0000 0000 9995  | Decline |

Any future expiry date and any 3-digit CVV work.

---

## Project Structure

```
jamans_food/
├── app.py                  # Flask app, models, routes
├── requirements.txt        # Python dependencies
├── .env.example            # Environment variable template
├── static/
│   ├── css/style.css       # All styles
│   └── js/main.js          # Cart interactions, mobile nav
├── templates/
│   ├── base.html           # Shared layout (nav, footer, flash)
│   ├── index.html          # Homepage with hero + featured products
│   ├── shop.html           # Product listing with category filter
│   ├── _product_card.html  # Reusable product card partial
│   ├── product_detail.html # Individual product page
│   ├── cart.html           # Shopping cart
│   ├── checkout.html       # Checkout page (triggers Stripe)
│   ├── checkout_success.html
│   ├── login.html
│   ├── register.html
│   ├── account.html        # Order history
│   ├── 404.html
│   └── 500.html
└── instance/
    └── jamans_food.db      # SQLite database (auto-created)
```

---

## Models

- **User** — name, email, hashed password, orders
- **Product** — name, description, price, price_label, price_unit, category, image_url
- **Order** — user/guest, Stripe session ID, status (pending/paid), total, items
- **OrderItem** — product, quantity, unit price, subtotal

---

## Deployment Notes

For production:
- Set `SECRET_KEY` to a long random string
- Switch to PostgreSQL (`DATABASE_URL=postgresql://...`)
- Use live Stripe keys (`sk_live_...`)
- Set `FLASK_ENV=production`
- Run behind gunicorn + nginx

---

© 2026 Jaman's Homemade Food — All rights reserved.
