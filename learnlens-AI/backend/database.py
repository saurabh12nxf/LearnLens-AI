import os
from datetime import datetime
from dotenv import load_dotenv
from sqlalchemy import (
    create_engine,
    Column,
    Integer,
    String,
    Text,
    Float,
    Boolean,
    DateTime,
    ForeignKey,
    JSON,
    text,
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship
from sqlalchemy.pool import NullPool
from pgvector.sqlalchemy import Vector

load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://postgres:postgres@localhost:5432/learnlens_dev",
)

# Standardize URL prefix and explicitly specify the installed psycopg2 driver
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg2://", 1)
elif DATABASE_URL.startswith("postgresql://") and not DATABASE_URL.startswith("postgresql+"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg2://", 1)

# Use NullPool in serverless environments (Vercel) to prevent frozen connection socket crashes
if os.getenv("VERCEL"):
    engine = create_engine(
        DATABASE_URL,
        poolclass=NullPool,
        echo=False,
    )
else:
    engine = create_engine(
        DATABASE_URL,
        pool_pre_ping=True,
        pool_recycle=300,
        echo=False,
    )

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# ============================================================================
# User & Authentication Model (Production-Grade Multi-Tenant Isolation)
# ============================================================================

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships - each user owns their dedicated learning space
    resources = relationship(
        "LearningResource",
        back_populates="user",
        cascade="all, delete-orphan",
        order_by="LearningResource.id.desc()",
    )
    quizzes = relationship(
        "Quiz",
        back_populates="user",
        cascade="all, delete-orphan",
        order_by="Quiz.id.desc()",
    )
    attempts = relationship(
        "QuizAttempt",
        back_populates="user",
        cascade="all, delete-orphan",
        order_by="QuizAttempt.created_at.desc()",
    )
    study_plans = relationship(
        "StudyPlan",
        back_populates="user",
        cascade="all, delete-orphan",
        order_by="StudyPlan.id.desc()",
    )
    chat_history = relationship(
        "ChatInteraction",
        back_populates="user",
        cascade="all, delete-orphan",
        order_by="ChatInteraction.created_at.desc()",
    )
    learning_events = relationship(
        "LearningEvent",
        back_populates="user",
        cascade="all, delete-orphan",
        order_by="LearningEvent.timestamp.desc()",
    )
    topic_mastery = relationship(
        "LearnerTopicMastery",
        back_populates="user",
        cascade="all, delete-orphan",
        order_by="LearnerTopicMastery.updated_at.desc()",
    )
    recommendations = relationship(
        "RecommendationItem",
        back_populates="user",
        cascade="all, delete-orphan",
        order_by="RecommendationItem.ranking_score.desc()",
    )


# ============================================================================
# Phase 1: Document & Chunk Models
# ============================================================================

class LearningResource(Base):
    __tablename__ = "learning_resources"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    title = Column(String(255), nullable=False)
    filename = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    file_size = Column(Integer, default=0)
    page_count = Column(Integer, default=0)
    chunk_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="resources")
    chunks = relationship(
        "DocumentChunk",
        back_populates="resource",
        cascade="all, delete-orphan",
        order_by="DocumentChunk.chunk_index",
    )
    quizzes = relationship(
        "Quiz",
        back_populates="resource",
        cascade="all, delete-orphan",
        order_by="Quiz.id.desc()",
    )
    study_plans = relationship(
        "StudyPlan",
        back_populates="resource",
        cascade="all, delete-orphan",
        order_by="StudyPlan.id.desc()",
    )


class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id = Column(Integer, primary_key=True, index=True)
    resource_id = Column(
        Integer,
        ForeignKey("learning_resources.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    chunk_index = Column(Integer, nullable=False)
    page_number = Column(Integer, nullable=False)
    chunk_text = Column(Text, nullable=False)
    embedding = Column(Vector(384), nullable=True)  # all-MiniLM-L6-v2 dimension
    created_at = Column(DateTime, default=datetime.utcnow)

    resource = relationship("LearningResource", back_populates="chunks")


# ============================================================================
# Phase 2: Quiz System & Learner Analytics Models
# ============================================================================

class Quiz(Base):
    __tablename__ = "quizzes"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    resource_id = Column(
        Integer,
        ForeignKey("learning_resources.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title = Column(String(255), nullable=False)
    topic = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="quizzes")
    resource = relationship("LearningResource", back_populates="quizzes")
    questions = relationship(
        "QuizQuestion",
        back_populates="quiz",
        cascade="all, delete-orphan",
        order_by="QuizQuestion.id",
    )
    attempts = relationship(
        "QuizAttempt",
        back_populates="quiz",
        cascade="all, delete-orphan",
        order_by="QuizAttempt.created_at.desc()",
    )


class QuizQuestion(Base):
    __tablename__ = "quiz_questions"

    id = Column(Integer, primary_key=True, index=True)
    quiz_id = Column(
        Integer,
        ForeignKey("quizzes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_text = Column(Text, nullable=False)
    options = Column(JSON, nullable=False)  # List of 4 strings: ["Option A", "Option B", ...]
    correct_index = Column(Integer, nullable=False)  # 0, 1, 2, or 3
    explanation = Column(Text, nullable=True)  # Grounded explanation
    topic = Column(String(100), nullable=True)  # e.g., "Dynamic Programming", "Trees"
    difficulty = Column(String(50), default="Medium")  # "Easy", "Medium", "Hard"

    quiz = relationship("Quiz", back_populates="questions")


class QuizAttempt(Base):
    __tablename__ = "quiz_attempts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    quiz_id = Column(
        Integer,
        ForeignKey("quizzes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_name = Column(String(100), default="Student")
    score = Column(Integer, default=0)
    total_questions = Column(Integer, default=0)
    percentage = Column(Float, default=0.0)
    user_answers = Column(JSON, nullable=True)  # {"question_id": selected_option_index}
    topic_results = Column(JSON, nullable=True)  # {"TopicName": {"correct": X, "total": Y}}
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="attempts")
    quiz = relationship("Quiz", back_populates="attempts")


# ============================================================================
# Phase 3: Personalized Study Plans & Recommendation Engine Models
# ============================================================================

class StudyPlan(Base):
    __tablename__ = "study_plans"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    resource_id = Column(
        Integer,
        ForeignKey("learning_resources.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    student_name = Column(String(100), default="Student")
    title = Column(String(255), nullable=False)
    duration_days = Column(Integer, default=5)
    target_exam = Column(String(255), default="Comprehensive Mastery")
    knowledge_gaps_addressed = Column(JSON, nullable=True)  # List of weak topics addressed
    days_data = Column(JSON, nullable=False)  # Array of Day objects with tasks and progress
    status = Column(String(50), default="active")  # "active", "completed"
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="study_plans")
    resource = relationship("LearningResource", back_populates="study_plans")


# ============================================================================
# Phase 5: Learning Interaction & Persistent Chat History (FR-05)
# ============================================================================

class ChatInteraction(Base):
    __tablename__ = "chat_interactions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    resource_id = Column(
        Integer,
        ForeignKey("learning_resources.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    question = Column(Text, nullable=False)
    answer = Column(Text, nullable=False)
    citations = Column(JSON, nullable=True)
    model_used = Column(String(100), nullable=True)
    pedagogical_mode = Column(String(50), default="standard")  # foundational | standard | advanced
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    # Relationships
    user = relationship("User", back_populates="chat_history")
    resource = relationship("LearningResource")


# ============================================================================
# Phase 6: Granular Learning Events, BKT Parameters & Hybrid Recommendations
# ============================================================================

class LearningEvent(Base):
    """
    Granular, question-level learning interaction event log.
    Preserves raw response sequences, response times, difficulty, and timestamps
    essential for Expectation-Maximization (EM) BKT parameter fitting and cognitive modeling.
    """
    __tablename__ = "learning_events"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    quiz_id = Column(
        Integer,
        ForeignKey("quizzes.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    attempt_id = Column(
        Integer,
        ForeignKey("quiz_attempts.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    question_id = Column(
        Integer,
        ForeignKey("quiz_questions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    topic = Column(String(100), nullable=False, index=True)
    is_correct = Column(Boolean, nullable=False)
    selected_index = Column(Integer, nullable=True)
    correct_index = Column(Integer, nullable=True)
    difficulty = Column(String(50), default="Medium")
    response_time_seconds = Column(Float, default=0.0)
    attempt_number = Column(Integer, default=1)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)

    # Relationships
    user = relationship("User", back_populates="learning_events")
    quiz = relationship("Quiz")
    attempt = relationship("QuizAttempt")
    question = relationship("QuizQuestion")


class BKTParameter(Base):
    """
    Trained 4-parameter Bayesian Knowledge Tracing (BKT) parameters per topic.
    Fitted using Expectation-Maximization (EM / Baum-Welch) algorithm on historical sequences.
    """
    __tablename__ = "bkt_parameters"

    id = Column(Integer, primary_key=True, index=True)
    topic = Column(String(100), nullable=False, unique=True, index=True)
    p_l0 = Column(Float, default=0.20)  # Prior knowledge probability
    p_t = Column(Float, default=0.15)   # Transition (learning) rate
    p_g = Column(Float, default=0.20)   # Guess probability
    p_s = Column(Float, default=0.10)   # Slip probability
    training_sample_size = Column(Integer, default=0)
    log_likelihood = Column(Float, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class LearnerTopicMastery(Base):
    """
    Real-time cognitive profile and latent BKT mastery state per student and topic.
    Continuously updated as new learning events arrive.
    """
    __tablename__ = "learner_topic_mastery"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    topic = Column(String(100), nullable=False, index=True)
    mastery_probability = Column(Float, default=0.20)  # Latent P(L)
    confidence_score = Column(Float, default=0.0)
    total_attempts = Column(Integer, default=0)
    total_correct = Column(Integer, default=0)
    recent_accuracy = Column(Float, default=0.0)
    historical_accuracy = Column(Float, default=0.0)
    performance_trend = Column(String(50), default="Stable")  # Improving | Declining | Stable
    trend_slope = Column(Float, default=0.0)
    average_response_time = Column(Float, default=0.0)
    consecutive_correct = Column(Integer, default=0)
    consecutive_incorrect = Column(Integer, default=0)
    last_attempt_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="topic_mastery")


class RecommendationItem(Base):
    """
    Personalized pedagogical recommendations ranked by multi-signal hybrid scoring:
    Score(t) = 0.35*(1 - M_t) + 0.25*W_t + 0.20*D_t + 0.20*P_t
    """
    __tablename__ = "recommendations"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    topic = Column(String(100), nullable=False)
    recommendation_type = Column(String(50), nullable=False)  # revise_topic | practice_quiz | read_pages | explore_prerequisite
    title = Column(String(255), nullable=False)
    reason = Column(Text, nullable=False)
    priority = Column(String(50), default="Medium")  # High | Medium | Low
    ranking_score = Column(Float, default=0.0)
    bkt_mastery_component = Column(Float, default=0.0)
    weakness_component = Column(Float, default=0.0)
    trend_component = Column(Float, default=0.0)
    prerequisite_component = Column(Float, default=0.0)
    target_document_id = Column(Integer, nullable=True)
    target_page_start = Column(Integer, nullable=True)
    target_page_end = Column(Integer, nullable=True)
    is_completed = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="recommendations")


def init_db():
    """Ensure pgvector extension exists, create all tables, ensure user_id migration and HNSW vector index."""
    with engine.connect() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))
        conn.commit()

    # Create tables (creates users table if not exists)
    Base.metadata.create_all(bind=engine)

    # Ensure user_id column exists on existing tables and assign legacy NULL rows to demo user
    with engine.connect() as conn:
        tables_to_migrate = ["learning_resources", "quizzes", "quiz_attempts", "study_plans"]
        for tbl in tables_to_migrate:
            migration_sql = text(f"""
                DO $$
                BEGIN
                    IF NOT EXISTS (
                        SELECT 1 FROM information_schema.columns 
                        WHERE table_name='{tbl}' AND column_name='user_id'
                    ) THEN
                        ALTER TABLE {tbl} ADD COLUMN user_id INTEGER REFERENCES users(id) ON DELETE CASCADE;
                    END IF;
                END $$;
            """)
            conn.execute(migration_sql)
        conn.commit()

        # Reassign any legacy NULL user_id records to the primary demo user so data is preserved
        legacy_cleanup_sql = text("""
            DO $$
            DECLARE
                target_user_id INTEGER;
            BEGIN
                SELECT id INTO target_user_id FROM users WHERE email = 'demo@learnlens.ai' LIMIT 1;
                IF target_user_id IS NOT NULL THEN
                    UPDATE learning_resources SET user_id = target_user_id WHERE user_id IS NULL;
                    UPDATE quizzes SET user_id = target_user_id WHERE user_id IS NULL;
                    UPDATE quiz_attempts SET user_id = target_user_id WHERE user_id IS NULL;
                    UPDATE study_plans SET user_id = target_user_id WHERE user_id IS NULL;
                END IF;
            END $$;
        """)
        conn.execute(legacy_cleanup_sql)
        conn.commit()

        # Explicitly create HNSW index for high-performance sub-linear cosine vector similarity retrieval
        hnsw_index_sql = text("""
            DO $$
            BEGIN
                IF EXISTS (
                    SELECT 1 FROM information_schema.tables WHERE table_name = 'document_chunks'
                ) THEN
                    CREATE INDEX IF NOT EXISTS idx_document_chunks_embedding_hnsw 
                    ON document_chunks USING hnsw (embedding vector_cosine_ops);
                END IF;
            EXCEPTION WHEN OTHERS THEN
                -- If index creation fails (e.g. insufficient privileges), fallback to sequential scan
                NULL;
            END $$;
        """)
        conn.execute(hnsw_index_sql)
        conn.commit()

    print("Database tables initialized with Users, pgvector HNSW indexing, Quizzes, Analytics, and Study Plans.")


def get_db():
    """Dependency helper for FastAPI endpoints."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
