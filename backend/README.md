# AURA Desk Backend

AI-Assisted Unified Resolution & Assignment Desk - Backend API

## Quick Start

### 1. Install Dependencies

```bash
cd backend
pip install -r requirements.txt
```

### 2. Initialize Database

```bash
cd ..
python scripts/seed_admin_data.py
```

### 3. Train ML Models

```bash
python scripts/train_ml_model.py
```

### 4. Build KB Embeddings

```bash
python scripts/rebuild_kb_embeddings.py
```

### 5. Start Ollama (for LLM features)

```bash
ollama serve
ollama pull llama3.2
```

### 6. Run the Server

```bash
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## API Documentation

Once running, access:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Default Accounts

| Role | Email | Password |
|------|-------|----------|
| Admin | admin@aura-desk.com | admin123 |
| User | user@example.com | user123 |
| Engineer | john.tech@aura-desk.com | engineer123 |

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
