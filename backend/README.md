# AURA Desk Backend

AI-Assisted Unified Resolution & Assignment Desk - Backend API

## Prerequisites

### Required Environment Variables

Before starting the application, you MUST set the following environment variable:

```bash
# REQUIRED: JWT Secret Key (minimum 32 characters)
export AURA_JWT_SECRET="your-secure-secret-key-minimum-32-characters"
```

**On Windows PowerShell:**
```powershell
$env:AURA_JWT_SECRET="your-secure-secret-key-minimum-32-characters"
```

**Using .env file:**
Create a `.env` file in the `backend/` directory:
```
AURA_JWT_SECRET=your-secure-secret-key-minimum-32-characters
```

> ⚠️ **SECURITY**: The application will NOT start without a valid JWT secret. 
> Generate a secure secret using: `python -c "import secrets; print(secrets.token_urlsafe(48))"`

## Quick Start

### 1. Install Dependencies

```bash
cd backend
pip install -r requirements.txt
```

### 2. Set Environment Variables

```bash
export AURA_JWT_SECRET=$(python -c "import secrets; print(secrets.token_urlsafe(48))")
```

### 3. Initialize Database

```bash
cd ..
python scripts/seed_admin_data.py
```

> **NOTE**: Admin and engineer passwords are now randomly generated during seeding.
> Save the credentials displayed during initialization!

### 4. Train ML Models

```bash
python scripts/train_ml_model.py
```

### 5. Build KB Embeddings

```bash
python scripts/rebuild_kb_embeddings.py
```

### 6. Start Ollama (for LLM features)

```bash
ollama serve
ollama pull llama3.2
```

### 7. Run the Server

```bash
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## API Documentation

Once running, access:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Default Accounts

> **IMPORTANT**: Passwords are randomly generated during database seeding.
> The credentials are displayed ONCE when running `seed_admin_data.py`.

| Role | Email | Password |
|------|-------|----------|
| Admin | admin@aura-desk.com | (generated - see seed output) |
| User | user@example.com | user123 |
| Engineers | (various) | (generated - see seed output) |

All admin and engineer accounts have `is_temp_password=True` and must change their password on first login.

## Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `AURA_JWT_SECRET` | **Yes** | JWT signing key (min 32 chars) |
| `DATABASE_URL` | No | Database URL (default: sqlite) |
| `DEBUG` | No | Enable debug mode (default: true) |
| `OLLAMA_BASE_URL` | No | Ollama server URL |
| `OLLAMA_MODEL` | No | LLM model name |

## Project Structure

```
backend/
├── app/
│   ├── api/          # REST API endpoints
│   ├── assignment/   # Rule-based assignment engine
│   ├── core/         # Configuration, security, logging
│   ├── db/           # Database session and initialization
│   ├── kb/           # Knowledge Base and RAG
│   ├── ml/           # ML classification
│   ├── models/       # SQLAlchemy models
│   ├── services/     # Business logic services
│   └── utils/        # Utility functions
└── tests/            # Test files
```
