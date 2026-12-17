# MultiShop (Django)

A Django-based e-commerce sample project built as a learning/portfolio project.  
It includes product catalog browsing, variant-based products, cart management, checkout, and user account features.

**Repository:** https://github.com/Amirhamzeh-Eidi/multishop

## Features

- **Custom user accounts**
  - Phone-based authentication (custom user model + custom auth backend)
  - OTP flow for authentication/phone verification
  - Profile, addresses, password change/set, wishlist
- **Product catalog**
  - Categories (hierarchical), brands, products, product images
  - Product variants, attributes/values, product information
  - Product list/detail, filtering, search, reviews, quick view, compare
- **Cart**
  - Add/update/remove cart items
  - Cart detail page with totals and shipping
- **Orders**
  - Checkout from cart
  - Order list and order detail pages
- **Admin panel**
  - Django admin for managing store data

## Tech Stack

- Python
- Django 6.1
- SQLite (default development database)
- Bootstrap-based frontend templates

## Project Structure

- `accounts/` — custom user, auth, profile, addresses, wishlist
- `products/` — catalog, categories, brands, variants, reviews, compare
- `carts/` — cart and cart item logic
- `orders/` — checkout and order history
- `templates/` / `static/` — shared templates and static assets

## Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/Amirhamzeh-Eidi/multishop.git
cd multishop
```

### 2. Create and activate a virtual environment

```bash
python -m venv venv
source venv/bin/activate
```

On Windows (PowerShell):

```powershell
python -m venv venv
venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Apply migrations

```bash
python manage.py migrate
```

### 5. Create a superuser (optional, for admin panel)

```bash
python manage.py createsuperuser
```

### 6. Run the development server

```bash
python manage.py runserver
```

Open the app at: `http://127.0.0.1:8000/`

Admin panel: `http://127.0.0.1:8000/admin/`

## Useful URLs

- `/products/` — product list
- `/products/categories/` — categories
- `/cart/` — cart detail
- `/orders/` — order list (login required)
- `/accounts/auth/` — authentication page
- `/accounts/` — user dashboard (login required)

## Notes

- This project uses SQLite by default (`db.sqlite3`) for local development.
- Uploaded media files are stored in `media/`.
- Static files are served from `static/` during development.
- Security settings are read from the environment: `DJANGO_SECRET_KEY`, `DJANGO_DEBUG` (default `True`), and `DJANGO_ALLOWED_HOSTS` (comma-separated, default `localhost,127.0.0.1`). Set all three before deploying; with `DJANGO_DEBUG=False`, a real `DJANGO_SECRET_KEY` is required.

## License

No license file is included yet. Add a `LICENSE` file if you plan to publish this repository publicly.
