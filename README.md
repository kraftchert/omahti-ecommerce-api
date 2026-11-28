# 🛒 OMAHTI E-Commerce REST API

RESTful API E-Commerce yang dibangun menggunakan **FastAPI**, **PostgreSQL**, **SQLAlchemy 2.0 (Async)**, dan **Docker**.

---

## ✨ Fitur Utama

- **Authentication & Security**
  - Register, Login, Logout, Refresh Token (**JWT** Access 15 menit + Refresh 7 hari)
  - Email Verification & Password Reset via **Resend HTTP API** (otomatis cetak token ke console log & kembalikan `debug_token` pada response saat `DEBUG=true` jika `RESEND_API_KEY` belum diset)
  - Password hashing menggunakan **Argon2** (`pwdlib[argon2]`)
  - Anti SQL Injection (SQLAlchemy parameterized queries + sort column whitelist)
  - Rate Limiting per IP (`slowapi`) & CORS whitelist
- **Role-Based Access Control (RBAC)**
  - `user` dan `admin` role dengan dependency guard
- **Product & Category Management**
  - CRUD kategori & produk (Admin)
  - Search keyword, filter kategori slug, filter rentang harga (`min_price`, `max_price`), sorting, dan pagination
- **Shopping Cart & Order Management**
  - Real-time stock validation saat add/update cart dan checkout
  - Checkout otomatis mengurangi stok dan mengosongkan cart
  - **Simulasi Payment Gateway** (`POST /api/v1/orders/{order_number}/pay`) — mengubah status `pending` → `confirmed`, mencatat `payment_method` (`credit_card`, `bank_transfer`, `e_wallet`) dan `paid_at`
  - Pembatalan order (`pending`) otomatis mengembalikan stok produk
- **Seeder (`seed.py`)**
  - Menyediakan 1 akun Admin, 1 akun User, 5 Kategori, dan 5 Produk siap pakai
- **Testing & Documentation**
  - Interactive Swagger UI (`/docs`) & ReDoc (`/redoc`)
  - Postman Collection (`postman_collection.json`) + dokumentasi lengkap di README ini
  - Automated unit & integration tests dengan `pytest`

---

## 🛠️ Tech Stack

| Layer | Teknologi |
|---|---|
| Framework | FastAPI (Python 3.12) |
| Database | PostgreSQL 16 + SQLAlchemy 2.0 (asyncpg) |
| Migration | Alembic |
| Auth & Hashing | python-jose (JWT) + pwdlib (Argon2) |
| Email | Resend HTTP API (`httpx`) |
| Rate Limiter | slowapi |
| Testing | pytest + pytest-asyncio + httpx + aiosqlite |
| Containerization | Docker & Docker Compose |
| Deployment | Render (`render.yaml`) |

---

## 🚀 Cara Menjalankan (Local / Docker)

### 1. Clone & Siapkan Environment
```bash
cp .env.example .env
```
Edit `.env` sesuai kebutuhan (untuk local testing tanpa Resend API key, biarkan `RESEND_API_KEY=` kosong dan set `DEBUG=true`).

### 2. Jalankan dengan Docker Compose
```bash
docker compose up --build -d
```
Migrasi Alembic (`alembic upgrade head`) akan berjalan otomatis saat container API start.

### 3. Jalankan Seeder (`seed.py`)
```bash
docker compose exec api python seed.py
```
**Akun default hasil seeding:**
| Role | Email | Password |
|---|---|---|
| Admin | `admin@omahti.dev` | `Admin@123!` |
| User | `user@omahti.dev` | `User@123!` |

### 4. Akses API Docs
- **Swagger UI:** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc
- **Health Check:** http://localhost:8000/health

---

## 🧪 Menjalankan Unit & Integration Tests

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest
```

---

## ☁️ Deployment ke Render

Proyek ini sudah dilengkapi dengan [`render.yaml`](render.yaml) (Render Blueprint):
1. Push repository ini ke GitHub.
2. Buka [Render Dashboard](https://dashboard.render.com) → **New +** → **Blueprint**.
3. Hubungkan repository GitHub Anda; Render akan otomatis membaca `render.yaml` dan membuat Web Service (Docker) + PostgreSQL Database.
4. Set environment variable opsional seperti `RESEND_API_KEY`, `FRONTEND_URL`, dan `ALLOWED_ORIGINS`.
5. Setelah deploy sukses, jalankan seeder via Render Shell:
   ```bash
   python seed.py
   ```

---

## 📮 Dokumentasi API (Postman)

File [`postman_collection.json`](postman_collection.json) tersedia di root repository dan dapat langsung di-import ke Postman.

Base URL: `http://localhost:8000/api/v1` (atau URL Render Anda).
Untuk endpoint yang membutuhkan autentikasi, tambahkan header:
```
Authorization: Bearer <access_token>
```

### 1. Authentication (`/auth`)

#### `POST /api/v1/auth/register` — Daftar Akun Baru
- **Auth:** Public
- **Request Body:**
```json
{
  "email": "budi@example.com",
  "password": "Password@123!",
  "full_name": "Budi Santoso",
  "phone": "+628123456789"
}
```
- **Response (`201 Created`):**
```json
{
  "message": "Registration successful! Please check your email to verify your account.",
  "debug_token": null
}
```
> *Catatan: Jika `DEBUG=true` dan `RESEND_API_KEY` kosong, `debug_token` berisi token verifikasi.*

#### `POST /api/v1/auth/login` — Login & Dapatkan JWT
- **Auth:** Public
- **Request Body:**
```json
{
  "email": "user@omahti.dev",
  "password": "User@123!"
}
```
- **Response (`200 OK`):**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "refresh_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer"
}
```

#### `POST /api/v1/auth/refresh` — Perbarui Access Token
- **Auth:** Public (menggunakan refresh token)
- **Request Body:**
```json
{
  "refresh_token": "<refresh_token>"
}
```

#### `GET /api/v1/auth/verify-email?token=<token>` — Verifikasi Email
- **Auth:** Public

#### `POST /api/v1/auth/forgot-password` — Minta Reset Password
- **Auth:** Public
- **Request Body:**
```json
{
  "email": "user@omahti.dev"
}
```

#### `POST /api/v1/auth/reset-password` — Reset Password
- **Auth:** Public
- **Request Body:**
```json
{
  "token": "<reset_token>",
  "new_password": "NewPassword@123!"
}
```

#### `POST /api/v1/auth/logout` — Logout
- **Auth:** Bearer Token (User/Admin)

#### `GET /api/v1/auth/me` — Profil Saya
- **Auth:** Bearer Token (User/Admin)

---

### 2. Users (`/users`)

| Method | Endpoint | Auth | Deskripsi |
|---|---|---|---|
| `GET` | `/api/v1/users/me` | User | Lihat profil sendiri |
| `PATCH` | `/api/v1/users/me` | User | Update `full_name`, `phone`, `avatar_url` |
| `PATCH` | `/api/v1/users/me/password` | User | Ganti password |
| `GET` | `/api/v1/users/?page=1&limit=20` | Admin | List semua user |
| `GET` | `/api/v1/users/{user_id}` | Admin | Detail user by ID |
| `PATCH` | `/api/v1/users/{user_id}` | Admin | Update `role` atau `is_active` |
| `DELETE` | `/api/v1/users/{user_id}` | Admin | Hapus user |

---

### 3. Categories (`/categories`)

| Method | Endpoint | Auth | Deskripsi |
|---|---|---|---|
| `GET` | `/api/v1/categories/` | Public | List semua kategori aktif |
| `GET` | `/api/v1/categories/{slug}` | Public | Detail kategori |
| `POST` | `/api/v1/categories/` | Admin | Buat kategori baru |
| `PATCH` | `/api/v1/categories/{category_id}` | Admin | Update kategori |
| `DELETE` | `/api/v1/categories/{category_id}` | Admin | Hapus kategori |

---

### 4. Products (`/products`)

#### `GET /api/v1/products/` — List Produk (Search, Filter, Pagination)
- **Auth:** Public
- **Query Parameters:**
  - `page` (default `1`), `limit` (default `20`, max `100`)
  - `search` — cari berdasarkan nama/deskripsi
  - `category` — filter berdasarkan slug kategori (contoh: `electronics`)
  - `min_price`, `max_price` — filter rentang harga
  - `sort_by` (`created_at` | `price` | `name` | `stock`), `order` (`asc` | `desc`)
- **Contoh:** `GET /api/v1/products/?search=headphones&min_price=500000&sort_by=price&order=asc`

| Method | Endpoint | Auth | Deskripsi |
|---|---|---|---|
| `GET` | `/api/v1/products/{slug}` | Public | Detail produk |
| `POST` | `/api/v1/products/` | Admin | Tambah produk baru |
| `PATCH` | `/api/v1/products/{product_id}` | Admin | Update produk |
| `DELETE` | `/api/v1/products/{product_id}` | Admin | Hapus produk |

---

### 5. Shopping Cart (`/cart`)

| Method | Endpoint | Auth | Deskripsi |
|---|---|---|---|
| `GET` | `/api/v1/cart/` | User | Lihat isi cart + total |
| `POST` | `/api/v1/cart/items` | User | Tambah item (`product_id`, `quantity`) |
| `PATCH` | `/api/v1/cart/items/{item_id}` | User | Update jumlah item |
| `DELETE` | `/api/v1/cart/items/{item_id}` | User | Hapus 1 item dari cart |
| `DELETE` | `/api/v1/cart/` | User | Kosongkan seluruh cart |

---

### 6. Orders & Payment Simulation (`/orders`)

#### `POST /api/v1/orders/checkout` — Checkout Cart
- **Auth:** Bearer Token (User)
- **Request Body:**
```json
{
  "shipping_address": {
    "street": "Jl. Malioboro No. 10",
    "city": "Yogyakarta",
    "province": "DI Yogyakarta",
    "postal_code": "55271",
    "country": "Indonesia"
  },
  "notes": "Tolong bungkus rapi"
}
```
- **Response (`201 Created`):** Mengembalikan detail order dengan `status: "pending"` dan `order_number` (contoh: `ORD-20261127-A1B2C3`).

#### `POST /api/v1/orders/{order_number}/pay` — Simulasi Payment Gateway
- **Auth:** Bearer Token (User)
- **Request Body:**
```json
{
  "payment_method": "credit_card"
}
```
> *Pilihan `payment_method`: `credit_card`, `bank_transfer`, `e_wallet`*
- **Response (`200 OK`):**
```json
{
  "order_number": "ORD-20261127-A1B2C3",
  "status": "confirmed",
  "payment_method": "credit_card",
  "paid_at": "2026-11-27T07:20:00Z",
  "message": "Payment successful. Your order has been confirmed!"
}
```

#### Endpoint Order Lainnya
| Method | Endpoint | Auth | Deskripsi |
|---|---|---|---|
| `GET` | `/api/v1/orders/?page=1&limit=20` | User | List order milik user |
| `GET` | `/api/v1/orders/{order_number}` | User | Detail order milik user |
| `POST` | `/api/v1/orders/{order_number}/cancel` | User | Cancel order `pending` & kembalikan stok |
| `GET` | `/api/v1/orders/admin/all?status=confirmed` | Admin | List semua order semua user |
| `PATCH` | `/api/v1/orders/admin/{order_number}/status` | Admin | Update status order (`shipped`, `delivered`, dll) |
# omahti-ecommerce-api
