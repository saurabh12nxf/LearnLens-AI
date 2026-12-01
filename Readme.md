# LearnLens AI - Closed-Loop Learning Analytics, BKT & Personalized Tutoring System

🚀 **An AI-powered closed-loop learning platform that transforms multi-format study materials into citation-grounded tutoring, adaptive quizzes, Bayesian Knowledge Tracing (BKT), prerequisite-aware recommendations, and dynamic study plans — protected by strict multi-tenant workspace isolation.**

🌐 **Live Deployed App**: **[https://learnlens-ai-chi.vercel.app/](https://learnlens-ai-chi.vercel.app/)**

---

## 🌟 Overview & Capabilities

LearnLens AI connects document comprehension with cognitive modeling and closed-loop personalization:

- **🔐 Authentication & Multi-Tenant Workspace Isolation**:
  - Salted Bcrypt password hashing and signed JWT bearer tokens.
  - Dedicated landing page with Sign In, Sign Up, and 1-Click Demo Login (`demo@learnlens.ai` / `demo123`).
  - **Strict Tenant Partitioning**: Every user owns an isolated partition across documents, vector chunks, chat history, quizzes, `learning_events`, BKT mastery profiles, recommendations, and study plans (`user_id` filtering verified by unit tests).

- **📚 Multi-Format Ingestion & Grounded RAG Tutoring**:
  - Supports **PDF** (`PyMuPDF`), **Word** (`python-docx`), **PowerPoint** (`python-pptx`), **Text** (`.txt`), and **Markdown** (`.md`) with logical page/slide segmentation and sliding-window chunking (`512` chars, `50` overlap).
  - Semantic retrieval powered by 384-dimensional `all-MiniLM-L6-v2` embeddings and PostgreSQL `pgvector` (HNSW index).
  - Contextual Q&A via Groq (`llama-3.3-70b-versatile`) with verifiable page citations, negative grounding constraints, and persistent chat history (`/api/chat/history`).

- **🧠 Adaptive Quiz Engine & Granular Event Telemetry**:
  - Document-grounded MCQ generation with configurable difficulty levels and instant rationales.
  - Question-level interaction telemetry logged to `learning_events` (topic, correctness, selected/correct options, difficulty, response time in seconds, attempt number, and timestamp).

- **📈 Bayesian Knowledge Tracing (BKT) & Learner Analytics**:
  - **Baum-Welch Expectation-Maximization (EM)** estimator (`bkt_training.py`) fits topic-specific cognitive parameters $(P(L_0), P(T), P(G), P(S))$ subject to Baker et al. (2008) validity bounds ($P(G) + P(S) < 0.70$), supporting real-sequence recalibration on held-out learners.
  - **Online Belief Updating** (`bkt_service.py`): Updates latent mastery $P(L)$ sequentially per answer, filtering out lucky guesses and tracking historical/recent accuracy, trend slope (`Improving`, `Stable`, `Declining`), response times, and consistency streaks.

- **🎯 3-Signal Knowledge Gap Detection & 4-Signal Hybrid Recommendations**:
  - **Gap Detection** (`knowledge_gap_service.py`): Combines raw accuracy (`< 60%`), BKT latent mastery (`< 70%`), and declining trend momentum to catch both struggling topics and unverified lucky guesses.
  - **Hybrid Recommender** (`recommendation_service.py`): Ranks next study actions using:
    $$\text{Score}(t) = 0.35(1 - M_t) + 0.25\,W_t + 0.20\,D_t + 0.20\,P_t$$
    balancing BKT mastery deficit, error rate, declining trend penalty, and prerequisite dependency boosting with direct textbook page links.
  - **Dynamic Multi-Day Study Plans** (`study_plan_service.py`): Generates structured daily roadmaps combining targeted readings, practice drills, and interactive progress tracking.

---

## 🛠️ Architecture & Tech Stack

```
LearnLens AI
├── learnlens-AI/backend (FastAPI + SQLAlchemy + PostgreSQL/pgvector + PyJWT + Bcrypt)
│   ├── main.py                              # Multi-tenant REST API endpoints
│   ├── database.py                          # ORM schema (Users, Chunks, LearningEvents, BKT, Recommendations)
│   ├── document_processor.py                # Multi-format ingestion (PDF, DOCX, PPTX, TXT, MD)
│   ├── vector_store.py & embedding_service.py # pgvector HNSW semantic search & FastEmbed/MiniLM
│   ├── rag_service.py                       # Citation-grounded RAG Q&A & pedagogical adaptation
│   ├── quiz_service.py                      # Grounded MCQ generation, grading & event logging
│   ├── analytics_service.py                 # Learner performance aggregation & dashboard summary
│   ├── bkt_training.py & bkt_service.py     # Baum-Welch EM BKT fitting, recalibration & online updates
│   ├── knowledge_gap_service.py             # 3-signal knowledge gap diagnosis
│   ├── recommendation_service.py            # 4-signal hybrid prerequisite-aware ranker
│   └── study_plan_service.py                # Adaptive multi-day study planner
├── learnlens-AI/frontend (React + Vite + Tailwind CSS + Lucide Icons)
│   ├── Auth, Document Sidebar & Multi-Format Upload
│   ├── Grounded RAG Chat Workspace with Page Citations
│   ├── Interactive Quiz Engine with Real-Time Feedback
│   ├── Learner Mastery, BKT P(L) & Hybrid Learning Path Dashboard
│   └── Interactive Multi-Day Study Plan Checklist
└── learnlens-AI/data
    ├── sample_dsa_notes.pdf                 # 5-chapter academic benchmark corpus
    ├── eda_plots/                           # Generated BKT, Calibration, NDCG & RCT figures
    └── evaluation_bkt_recommendation_report.json
```

### Technology Highlights
- **Backend**: FastAPI, SQLAlchemy, PostgreSQL with `pgvector`, PyJWT, Bcrypt, Groq API (`llama-3.3-70b-versatile`), Sentence-Transformers / FastEmbed (`all-MiniLM-L6-v2`), PyMuPDF, `python-docx`, `python-pptx`, NumPy, SciPy, Matplotlib.
- **Frontend**: React, Vite, Tailwind CSS, Lucide React.
- **Security**: Salted bcrypt hashing, JWT bearer tokens, strict row-level `user_id` isolation.

---

## 📊 Experimental Evaluation & Benchmark Results

All benchmarks are reproducible from `learnlens-AI/backend/`:

| Component | Benchmark Setup | Key Verified Results |
| :--- | :--- | :--- |
| **RAG Retrieval & Grounding** (`evaluate_rag.py`) | **30 questions** across 5 DSA chapters (`sample_dsa_notes.pdf`, 14 chunks) | **Recall@1: 96.7%** (vs. 30.0% keyword, **+66.7%**), **MRR: 0.967** (vs. 0.381), **Citation Accuracy: 96.7%**, Avg Latency: **9.7 ms** |
| **BKT Calibration** (`evaluate_bkt_and_recommendations.py`) | Held-out learners (5 topics, 100 test learners + DB recalibration) | **Brier Score: 0.1670** vs. 0.2090 baseline (**+20.1% gain**), **Accuracy: 75.0%**, **ROC-AUC: 0.8056** (DB DP recalibration: 71.3% Acc, Brier 0.1873) |
| **Hybrid Recommender** (`evaluate_bkt_and_recommendations.py`) | **5 realistic scenarios** (Prereq Trap, Lucky Guesser, Fatigue Collapse, Cold Start, 6-Topic Cohort) | **Mean NDCG: 1.0000** vs. 0.9053 static (**+9.5%**), **Precision@1: 100.0%** vs. 40.0% (**+60.0%**), **Recall@2: 100.0%** |
| **Intervention Validation** (`run_intervention_study`) | Simulated RCT (**N = 100 learners**, 10 practice cycles) | **+13.6% subsequent accuracy gain** vs. +8.0% static (`t = 9.2563`, `p = 2.06e-13`, **Cohen's d = 2.251**), $\Delta P(L) = +0.218$ |
| **Multi-Student Isolation** (`test_student_bkt_isolation.py`) | Concurrent Alpha vs. Beta DB isolation tests | **3/3 unit tests passed** (`Alpha P(L): 0.172` vs. `Beta P(L): 0.890`, independent recommendations, zero leakage) |

Visual EDA & evaluation figures generated by `generate_visual_eda.py` are stored in [`learnlens-AI/data/eda_plots/`](learnlens-AI/data/eda_plots/).

---

## 📡 API Endpoints

### Authentication & Health
- `GET /health` / `GET /api/health`: Service and database health check.
- `POST /api/auth/signup`: Register a new user account.
- `POST /api/auth/login`: Authenticate credentials and return a signed JWT bearer token.
- `POST /api/auth/demo-login`: 1-Click demo login for instant evaluation.
- `POST /api/auth/forgot-password` & `POST /api/auth/reset-password`: Password reset flow.
- `GET /api/auth/me`: Fetch authenticated user profile.

### Documents, Chat & RAG (User-Isolated)
- `POST /api/upload`: Upload `.pdf`, `.docx`, `.pptx`, `.txt`, or `.md` files and index chunks into pgvector.
- `GET /api/documents`: List documents belonging to the authenticated user.
- `GET /api/documents/{doc_id}/chunks`: Retrieve indexed vector chunks for inspection.
- `DELETE /api/documents/{doc_id}`: Delete document and associated chunks.
- `POST /api/query`: Grounded Q&A with verifiable page citations and pedagogical adaptation.
- `GET /api/chat/history` & `DELETE /api/chat/history`: Manage persistent chat history.

### Quizzes, Analytics & Study Plans (User-Isolated)
- `POST /api/quizzes/generate`: Generate document-grounded MCQ quizzes.
- `GET /api/quizzes` & `GET /api/quizzes/{quiz_id}`: List and retrieve quizzes.
- `POST /api/quizzes/{quiz_id}/submit`: Grade quiz submission, log `learning_events`, and trigger online BKT updates.
- `DELETE /api/quizzes/{quiz_id}`: Delete a quiz.
- `GET /api/analytics/overview`: Learner overview (accuracy, topic mastery, gaps, recommendations).
- `POST /api/study-plans/generate`, `GET /api/study-plans`, `GET /api/study-plans/{plan_id}`, `POST /api/study-plans/{plan_id}/tasks/{task_id}/toggle`, `DELETE /api/study-plans/{plan_id}`: Generate, view, toggle, and manage study plans.

### BKT, Knowledge Gaps & Recommendations
- `GET /api/bkt/parameters`: Inspect fitted BKT parameters $(P(L_0), P(T), P(G), P(S))$ per topic.
- `POST /api/bkt/train`: Run Expectation-Maximization parameter estimation on learning sequences.
- `GET /api/bkt/mastery`: Retrieve the authenticated learner's real-time latent BKT mastery states.
- `GET /api/knowledge-gaps`: Retrieve 3-signal diagnosed knowledge gaps.
- `GET /api/recommendations`: Retrieve ranked hybrid learning recommendations with textbook page links.

---

## 🚀 Getting Started

### 1. Prerequisites
- Python 3.10+
- Node.js 18+ & npm
- PostgreSQL with `pgvector` extension enabled
- Groq Cloud API Key (`GROQ_API_KEY`)

### 2. Backend Setup
```bash
cd learnlens-AI/backend

# Install dependencies
pip install -r requirements.txt

# Configure environment (.env)
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/learnlens_dev
GROQ_API_KEY=your_groq_api_key_here

# Run backend development server
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

### 3. Frontend Setup
```bash
cd learnlens-AI/frontend

# Install dependencies
npm install

# Run Vite dev server
npm run dev
```

On Windows, you can also use the included root startup scripts: `start-dev.bat` or `run-backend.bat`.

---

## 🧪 Testing & Evaluation Commands

- **30-Question RAG Evaluation Suite**:
  ```bash
  python learnlens-AI/backend/evaluate_rag.py
  ```
- **BKT Recalibration, 5-Scenario Recommendation & RCT Intervention Benchmark**:
  ```bash
  python learnlens-AI/backend/evaluate_bkt_and_recommendations.py
  ```
- **Generate Visual EDA Plots**:
  ```bash
  python learnlens-AI/backend/generate_visual_eda.py
  ```
- **Multi-Student BKT & Recommendation Isolation Tests**:
  ```bash
  python learnlens-AI/backend/test_student_bkt_isolation.py
  ```
- **Authentication, Multi-Format & Study Plan Tests**:
  ```bash
  python learnlens-AI/backend/test_auth.py
  python learnlens-AI/backend/test_multiformat_ingestion.py
  python learnlens-AI/backend/verify_multi_tenant_isolation.py
  python learnlens-AI/backend/test_study_plan_logic.py
  ```

---

## 🌐 Deployment (Vercel Multi-Service)

- **Live Production URL**: **[https://learnlens-ai-chi.vercel.app/](https://learnlens-ai-chi.vercel.app/)**
- **Frontend Service**: Vite React Single Page Application (`/(.*)`).
- **Backend Service**: FastAPI serverless backend (`/api/(.*)`, `/health(.*)`, `/docs(.*)`).
- **Embedding Engine**: FastEmbed ONNX Runtime for serverless vector embeddings.

---

## 📄 License
MIT License. Built for personalized, data-driven learning.
