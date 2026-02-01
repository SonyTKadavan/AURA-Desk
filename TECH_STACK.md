

# 🧩 TECH STACK DOCUMENT

## Project: **AURA Desk**

**AI-Assisted Unified Resolution & Assignment Desk**

**Purpose of this document:**
This document defines the **technologies, frameworks, runtimes, and data assets** used to implement AURA Desk.
It is written to give **clear execution context to an agent-based code editor**.

---

## 1. High-Level Stack Overview

| Layer                | Technology                          |
| -------------------- | ----------------------------------- |
| Frontend             | React                               |
| Backend API          | FastAPI (Python)                    |
| Authentication       | JWT                                 |
| ML Classification    | TF-IDF + Logistic Regression        |
| Knowledge Base (RAG) | Vector Search + Local LLM           |
| LLM Runtime          | Ollama (local)                      |
| Database             | Relational DB (PostgreSQL ) |
| Vector Store         | Local (FAISS / Chroma)              |
| Deployment           | Local / On-prem                     |

---

## 2. Frontend Stack

### Technology

* **Framework:** React
* **Purpose:** User interfaces for all roles

### Responsibilities

* Login & registration
* Ticket creation & tracking
* Self-service resolution UI
* Engineer workspace
* Admin governance UI

### Notes for Code Editor

* Role-based rendering
* No business logic in frontend
* All decisions come from backend APIs

---

## 3. Backend Stack

### Technology

* **Framework:** FastAPI (Python)

### Responsibilities

* REST APIs
* Authentication & RBAC
* Ticket lifecycle management
* Assignment engine
* ML inference orchestration
* KB retrieval orchestration
* Audit logging

### Notes

* Stateless APIs
* Clear service boundaries
* Deterministic behavior required

---

## 4. Authentication & Security

### Technology

* JWT (JSON Web Tokens)
* Password hashing (secure hash)

### Scope

* User login
* Engineer/Admin login
* Role-based access enforcement

---

## 5. ML Classification Stack (Ticket Understanding)

### Purpose

Used **only** for:

* Category prediction
* Priority prediction
* Confidence computation

### Technology

* **Text Vectorization:** TF-IDF
* **Classifier:** Logistic Regression

### Input Data

* Synthetic ML dataset (see Section 9)

### Output

* Category
* Priority
* Confidence score (derived at runtime)

### Notes

* No LLM involved
* No engineer assignment here
* Model is replaceable in future

---

## 6. Knowledge Base & RAG Stack (Self-Service)

### Purpose

* Provide similar resolved solutions
* Assist users before escalation

### Components

* **KB Documents:** Structured resolved tickets
* **Embeddings:** Semantic vectors
* **Vector Search:** Similarity retrieval
* **LLM:** Summarization only

### LLM Runtime

* **Ollama (local)**
* Runs on-prem
* No external API calls

### Notes

* LLM is retrieval-only
* LLM cannot answer without KB
* No auto-resolution

---

## 7. Assignment Engine Stack

### Purpose

* Deterministic engineer assignment

### Technology

* Rule-based logic (Python)

### Inputs

* ML classification output
* Admin-defined department mapping
* Engineer skill tags
* Current workload

### Notes

* No ML
* No LLM
* Fully explainable
* Admin override supported

---

## 8. Data Storage Stack

### Relational Database

Stores:

* Users
* Roles
* Tickets
* Assignments
* Rules
* Audit logs

### Vector Store

Stores:

* KB embeddings only

### Notes

* ML datasets and KB data are **not mixed**
* Clear data ownership per module

---

## 9. Data Assets (IMPORTANT FOR CODE EDITOR)

### 9.1 Synthetic ML Dataset

**Purpose:** Train ML classifier

* Location:

  ```
  data/ml_training/
    ├── tickets_train.csv
    └── tickets_test.csv
  ```
* Used only by:

  * ML training pipeline
  * ML inference module

❌ Not used by KB
❌ Not used by assignment

---

### 9.2 Knowledge Base Data

**Purpose:** Self-service resolution (RAG)

* Location:

  ```
  data/knowledge_base/
    ├── kb_documents.json
    └── embeddings/
  ```
* Used only by:

  * Semantic search
  * LLM summarization

❌ Not used for ML training
❌ Not used for assignment

---

## 10. Logging & Audit Stack

### Technology

* Application logs (backend)
* Structured audit logs

### Captured Events

* ML decisions
* Assignment actions
* Admin overrides
* Configuration changes

---

## 11. Deployment Stack

### Environment

* Local / On-prem
* Single backend service
* Optional containerization

### Reasoning

* Aligns with privacy & governance
* Suitable for MCA demo
* Industry-realistic

---

## 12. Tech Stack Constraints (Locked)

* No cloud-only services
* No external LLM APIs
* No autonomous AI decisions
* No hidden automation

---

## 13. One-Line Tech Stack Summary

> **AURA Desk uses a React + FastAPI stack with classical ML for ticket understanding, rule-based assignment for ownership, and a locally hosted RAG pipeline using Ollama for governed self-service resolution.**

---

## ✅ TECH STACK STATUS

| Criteria             | Status |
| -------------------- | ------ |
| Code-editor friendly | ✅      |
| PRD-aligned          | ✅      |
| Design-aligned       | ✅      |
| Industry-realistic   | ✅      |
| MCA-safe             | ✅      |

---

## Final answer to your doubt (direct)

| Question                               | Answer |
| -------------------------------------- | ------ |
| Should KB be mentioned?                | ✅ Yes  |
| Should synthetic dataset be mentioned? | ✅ Yes  |
| Explain generation steps here?         | ❌ No   |
| Is this correct for code editor?       | ✅ Yes  |

---

