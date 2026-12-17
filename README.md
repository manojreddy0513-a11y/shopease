# ShopEase – Modern Online Shopping Website

ShopEase is a full-stack e-commerce web application built with **Python Django**, **Bootstrap 5**, **Font Awesome**, **Chart.js**, **SQLite** (development), and **PostgreSQL** support (production).

## Key Features

### Customer Experience
- **Authentication & Profiles**: Registration, login/logout, password reset via email backend, profile updates with avatar upload, and saved shipping addresses.
- **Storefront & Catalog**: Hero banner, category directory, Featured/Trending/Best-Selling/Special Offers sections, keyword search, category & price range filters, sorting, and pagination.
- **Product Details, Wishlist & Reviews**: Discount badges, real-time stock status, AJAX wishlist toggle, and 1–5 star customer reviews.
- **Shopping Cart**: Session + authenticated persistent carts (guest cart merges on login), quantity `+`/`-`, stock validation, free-shipping threshold calculation.
- **Checkout & Orders**: Saved address quick-fill, phone validation, **Cash on Delivery (COD)** and **Test-Mode Online Payment** (never collects/stores real card details), order confirmation, 4-step order tracker, and eligible order cancellation with automatic stock restoration.

### Admin Dashboard (`/dashboard/`)
- **Staff-Only Security**: Protected against anonymous and non-staff customer access (`403 Forbidden`).
- **Real Database Analytics**: Total sales, orders, customers, products, low-stock alerts, 7-day revenue chart, and order status doughnut chart via Chart.js.
- **Full Management Tools**: Add/edit/delete products with image uploads, manage categories, update inventory stock levels inline, manage orders & status updates, and inspect/toggle customer accounts.

---

## Project Structure

```text
shopease/
├── accounts/      # Auth, profiles, saved addresses
├── products/      # Storefront, catalog, wishlist, reviews, seed_data
├── cart/          # Session & DB cart management
├── orders/        # Checkout, test-mode payment, order tracking & cancel
├── dashboard/     # Custom staff admin dashboard & Chart.js analytics
├── shopease/      # Project settings & URL routing
├── templates/     # Reusable HTML5 + Bootstrap 5 templates
├── static/        # CSS3, JavaScript
├── media/         # Uploaded product & avatar images
├── requirements.txt
├── .env.example
└── manage.py
```

---

## Setup & Running Locally (Windows PowerShell)

1. **Open the project folder**:
   ```powershell
   cd c:\Users\dell\Desktop\shopease
   ```

2. **Create and activate virtual environment** (already created if running from this workspace):
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

3. **Configure environment variables**:
   Copy `.env.example` to `.env` and set a strong `SECRET_KEY` (already generated for local dev in `.env`).
   - Development uses **SQLite** (`DB_ENGINE=sqlite`).
   - For **PostgreSQL** in production, install `psycopg[binary]` and set `DB_ENGINE=postgresql` plus `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` in `.env`.

4. **Apply migrations & seed sample data**:
   ```powershell
   python manage.py migrate
   python manage.py seed_data
   ```

5. **Run the development server**:
   ```powershell
   python manage.py runserver
   ```
   Open `http://127.0.0.1:8000/` in your browser.

---

## Demo Accounts (Created by `seed_data`)
- **Admin Dashboard (`/dashboard/`)**: `admin` / `Admin@12345`
- **Customer Account**: `alex` / `Shopper@12345`

## Running Automated Tests
```powershell
python manage.py test -v 2
```
