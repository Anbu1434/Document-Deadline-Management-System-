# 📄 Document Analyzer

> **AI-powered document analysis platform** that extracts structured data from contracts, certificates, identity documents, and more — built with Django REST Framework & React.

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-5.2-092E20?logo=django&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![License](https://img.shields.io/badge/License-MIT-green)

---

## 🎯 Overview

Document Analyzer automatically extracts key information from uploaded documents, including:

- **Document Classification** — Identifies contracts, marksheets, licenses, insurance policies, and 20+ document types
- **Date Extraction** — Finds and labels start/end/expiry dates using contextual analysis
- **Party Identification** — Extracts counterparties, issuers, and organizations
- **Status Calculation** — Computes Active, Expiring Soon, Expired, or Not Started status
- **Jurisdiction & Notice Period** — Pulls legal jurisdiction and notice terms

### Supported File Formats

| Format | Method |
|--------|--------|
| PDF | `pdfplumber` text extraction |
| DOCX | `python-docx` paragraph parsing |
| TXT | Direct text reading (UTF-8 / Latin-1) |
| PNG, JPG, JPEG, TIFF, BMP | OCR via `Tesseract` |

---

## 🏗️ Architecture

```
┌─────────────────────┐     HTTP/REST      ┌─────────────────────┐
│                     │ ◄────────────────► │                     │
│   React Frontend    │     /api/...       │   Django Backend    │
│   (Vite + MUI)      │                    │   (DRF + Gunicorn)  │
│                     │                    │                     │
└─────────────────────┘                    └──────────┬──────────┘
                                                      │
                                           ┌──────────▼──────────┐
                                           │  Document Pipeline  │
                                           │                     │
                                           │  1. Text Extraction │
                                           │  2. Classification  │
                                           │  3. Field Extraction│
                                           │  4. Status Calc     │
                                           │  5. DB Persistence  │
                                           └──────────┬──────────┘
                                                      │
                                           ┌──────────▼──────────┐
                                           │  SQLite / PostgreSQL│
                                           └─────────────────────┘
```

---

## 📁 Project Structure

```
project/
├── backend/                    # Django project config
│   ├── settings.py             # Production-ready settings (env-driven)
│   ├── urls.py                 # Root URL configuration
│   ├── wsgi.py                 # WSGI entry point
│   └── asgi.py                 # ASGI entry point
│
├── documents/                  # Main Django app
│   ├── models.py               # Contract model with indexes
│   ├── views.py                # API viewset with upload endpoint
│   ├── serializers.py          # DRF serializers (list + detail)
│   ├── urls.py                 # App URL routing
│   ├── admin.py                # Django admin configuration
│   ├── extractor.py            # Universal field extraction engine
│   └── status_calculator.py    # Date parsing & status computation
│
├── frontend/                   # React application
│   ├── src/
│   │   ├── App.jsx             # Main application component
│   │   ├── main.jsx            # React entry point
│   │   └── index.css           # Global styles
│   ├── vite.config.js          # Vite build config (chunk splitting)
│   ├── package.json            # Node dependencies
│   └── .env                    # Frontend environment variables
│
├── manage.py                   # Django management CLI
├── requirements.txt            # Python dependencies (pinned versions)
├── Dockerfile                  # Multi-stage Docker build
├── .dockerignore               # Docker build exclusions
├── .env                        # Backend environment variables
├── .env.example                # Environment template (safe to commit)
├── .gitignore                  # Git exclusions
└── README.md                   # This file
```

---

## 🚀 Getting Started

### Prerequisites

- **Python** 3.10+
- **Node.js** 18+
- **Tesseract OCR** ([install guide](https://github.com/tesseract-ocr/tesseract#installing-tesseract))

### 1. Clone the Repository

```bash
git clone <your-repo-url>
cd project
```

### 2. Backend Setup

```bash
# Create virtual environment
python -m venv venv

# Activate it
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Set up environment variables
cp .env.example .env
# Edit .env with your values (defaults work for local dev)

# Run database migrations
python manage.py migrate

# Create admin superuser (optional)
python manage.py createsuperuser

# Start the backend server
python manage.py runserver
```

The API will be available at `http://localhost:8000/api/`.

### 3. Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Start the dev server
npm run dev
```

The frontend will be available at `http://localhost:5173/`.

---

## 📡 API Reference

### Base URL

```
http://localhost:8000/api/
```

### Endpoints

#### Upload & Analyze Document

```http
POST /api/contracts/upload/
Content-Type: multipart/form-data
```

**Request Body:**

| Field | Type | Description |
|-------|------|-------------|
| `file` | File | Document to analyze (PDF, DOCX, TXT, or image) |

**Response (201 Created):**

```json
{
    "success": true,
    "message": "Document processed successfully",
    "extracted_data": {
        "document_name": "service_agreement.pdf",
        "document_type": "Service Agreement",
        "start_date": "01/01/2025",
        "end_date": "31/12/2025",
        "counterparty_name": "Acme Corp Ltd",
        "jurisdiction": "State of California",
        "notice_period": "30 days",
        "status": "Active",
        "days_remaining": 320,
        "days_remaining_formatted": "320 days remaining",
        "file_format": "PDF Document",
        "extraction_method": "pdfplumber",
        "warning": null
    },
    "document_metadata": {
        "file_type": "PDF Document",
        "method": "pdfplumber",
        "pages": 5,
        "text_length": 12450
    },
    "contract_id": 1
}
```

**Error Response (400):**

```json
{
    "error": "File too large (15.2 MB). Maximum: 10 MB."
}
```

#### List All Documents

```http
GET /api/contracts/
```

#### Get Document Details

```http
GET /api/contracts/{id}/
```

#### Delete Document

```http
DELETE /api/contracts/{id}/
```

---

## ⚙️ Configuration

All configuration is managed via environment variables. See `.env.example` for the full list.

### Backend Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DJANGO_SECRET_KEY` | (insecure default) | Django secret key — **change in production** |
| `DJANGO_DEBUG` | `False` | Enable debug mode |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated allowed hosts |
| `DB_ENGINE` | `django.db.backends.sqlite3` | Database engine |
| `DB_NAME` | `db.sqlite3` | Database name |
| `DB_USER` | *(empty)* | Database user (PostgreSQL) |
| `DB_PASSWORD` | *(empty)* | Database password (PostgreSQL) |
| `DB_HOST` | *(empty)* | Database host (PostgreSQL) |
| `DB_PORT` | *(empty)* | Database port (PostgreSQL) |
| `CORS_ALLOW_ALL` | `False` | Allow all CORS origins |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:3000,...` | Allowed CORS origins |
| `API_THROTTLE_RATE` | `100/hour` | API rate limiting |
| `LOG_LEVEL` | `INFO` | Logging level |

### Frontend Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `VITE_API_URL` | `http://localhost:8000` | Backend API base URL |

---

## 🐳 Docker

### Build & Run

```bash
# Build the image
docker build -t document-analyzer .

# Run the container
docker run -d \
  -p 8000:8000 \
  -e DJANGO_SECRET_KEY="your-secret-key-here" \
  -e DJANGO_DEBUG=False \
  -e DJANGO_ALLOWED_HOSTS="localhost,your-domain.com" \
  --name doc-analyzer \
  document-analyzer
```

### Build with Custom API URL

```bash
docker build \
  --build-arg VITE_API_URL=https://api.your-domain.com \
  -t document-analyzer .
```

The container serves both the React frontend and Django API on port `8000`.

---

## ☁️ AWS Deployment

### Option 1: EC2 (Recommended for Getting Started)

1. **Launch** an Ubuntu 22.04 EC2 instance (`t2.micro` for free tier)
2. **Install** system dependencies: Python, Node.js, Nginx, Tesseract
3. **Upload** the project and set up the virtual environment
4. **Configure** Gunicorn as a systemd service
5. **Set up** Nginx as a reverse proxy serving the React build and proxying `/api/` to Gunicorn
6. **Switch** to PostgreSQL (RDS) for production data persistence

### Option 2: Docker on EC2

1. **Launch** an EC2 instance with Docker installed
2. **Build** the Docker image on the server
3. **Run** the container with production environment variables
4. **Set up** Nginx or an ALB in front for HTTPS

### Option 3: Elastic Beanstalk

1. **Backend**: Deploy to EB Python platform
2. **Frontend**: Build and host on S3 + CloudFront
3. **Database**: Use RDS PostgreSQL

### Production Checklist

- [ ] Generate a new `SECRET_KEY` with `python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"`
- [ ] Set `DJANGO_DEBUG=False`
- [ ] Configure `ALLOWED_HOSTS` with your domain
- [ ] Switch to PostgreSQL (local or RDS)
- [ ] Set up HTTPS (Certbot or AWS ACM)
- [ ] Configure proper `CORS_ALLOWED_ORIGINS`
- [ ] Enable security settings (`SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`, etc.)
- [ ] Set up log rotation and monitoring

---

## 🧪 Running Tests

```bash
# Backend tests
python manage.py test documents

# Django deployment checklist
python manage.py check --deploy
```

---

## 📊 Supported Document Types

| Category | Types |
|----------|-------|
| **Legal** | Service Agreement, Employment Agreement, Lease Agreement, NDA, Power of Attorney, Contract |
| **Education** | Marksheet, Degree Certificate, Bonafide Certificate, Migration Certificate |
| **Identity** | Passport, Driving License, Aadhaar Card, PAN Card, Voter ID, Birth Certificate |
| **Insurance** | Insurance Policy, Insurance Document |
| **Professional** | Experience Certificate, Offer Letter, Salary Slip |
| **Financial** | Invoice, Bank Statement, Tax Document |
| **Other** | License/Permit, Certificate, Medical Report, Property Document |

---

## 🛡️ Security Features

- **Environment-driven secrets** — No hardcoded keys or passwords
- **Rate limiting** — API throttling (100 requests/hour by default)
- **File validation** — Size limit (10 MB) and extension whitelist
- **CORS locking** — Explicit origin allowlist in production
- **Security headers** — HSTS, XSS filter, content-type nosniff, X-Frame-Options DENY
- **Non-root Docker** — Container runs as unprivileged user
- **Safe error responses** — Internal errors don't leak stack traces

---

## 📝 License

This project is licensed under the MIT License.
