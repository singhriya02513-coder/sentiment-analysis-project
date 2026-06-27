"""
╔══════════════════════════════════════════════════════════════╗
║      EUREKA COLLECTIVE — MentalHealth.AI Backend             ║
║      Framework  : FastAPI                                    ║
║      Database   : SQLite  (via SQLAlchemy ORM)               ║
║      Validation : Pydantic v2                                ║
║      Server     : Uvicorn (ASGI)                             ║
║      Docs       : Auto-generated at  /docs  and  /redoc      ║
╚══════════════════════════════════════════════════════════════╝

HOW TO RUN
----------
1.  pip install fastapi uvicorn sqlalchemy pydantic
2.  python app.py
3.  Open  http://127.0.0.1:8000/docs  for the interactive API explorer
"""

# ── Standard library ─────────────────────────────────────────
import uuid
import random
from datetime import datetime, timezone
from typing import Optional, List, Literal

# ── FastAPI core ──────────────────────────────────────────────
from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

# ── Pydantic — request / response schemas ─────────────────────
# Bug Fix #2: Removed unused EmailStr — requires optional email-validator package
# and caused ImportError on machines without it installed.
from pydantic import BaseModel, Field
from textblob import TextBlob

# ── SQLAlchemy ORM ────────────────────────────────────────────
from sqlalchemy import (
    create_engine, Column, Integer, String, Float,
    Boolean, Text, DateTime, Enum as SAEnum,
    ForeignKey, func
)
from sqlalchemy.orm import declarative_base, Session, sessionmaker, relationship

# ═══════════════════════════════════════════════════════════════
# 1. DATABASE SETUP  (SQLite — file gets created automatically)
# ═══════════════════════════════════════════════════════════════
DATABASE_URL = "sqlite:///./mental_health.db"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}   # needed for SQLite with FastAPI
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


# ═══════════════════════════════════════════════════════════════
# 2. ORM MODELS  (define every table as a Python class)
# ═══════════════════════════════════════════════════════════════

class Student(Base):
    """Anonymised student profile."""
    __tablename__ = "students"

    student_id  = Column(Integer, primary_key=True, index=True, autoincrement=True)
    username    = Column(String(100), unique=True, nullable=False)
    email       = Column(String(150), unique=True, nullable=True)
    college     = Column(String(200))
    department  = Column(String(100))
    age_group   = Column(SAEnum("18-20", "21-23", "24-25", "26+", name="age_enum"), default="18-20")
    is_active   = Column(Boolean, default=True)
    # Bug Fix #6: replaced datetime.utcnow (deprecated Python 3.12+)
    created_at  = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    posts       = relationship("SocialMediaPost", back_populates="student", cascade="all, delete")
    alerts      = relationship("RiskAlert",        back_populates="student", cascade="all, delete")
    chat_logs   = relationship("ChatbotInteraction", back_populates="student")


class SocialMediaPost(Base):
    """Raw anonymised social-media text."""
    __tablename__ = "social_media_posts"

    post_id      = Column(Integer, primary_key=True, index=True, autoincrement=True)
    student_id   = Column(Integer, ForeignKey("students.student_id", ondelete="CASCADE"), nullable=False)
    platform     = Column(SAEnum("twitter","reddit","facebook","instagram","other", name="platform_enum"), default="other")
    post_text    = Column(Text, nullable=False)
    post_time    = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    collected_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    is_processed = Column(Boolean, default=False)

    student      = relationship("Student", back_populates="posts")
    results      = relationship("AnalysisResult", back_populates="post", cascade="all, delete")


class AnalysisResult(Base):
    """NLP & ML model output for each post."""
    __tablename__ = "analysis_results"

    result_id           = Column(Integer, primary_key=True, index=True, autoincrement=True)
    post_id             = Column(Integer, ForeignKey("social_media_posts.post_id", ondelete="CASCADE"), nullable=False)
    student_id          = Column(Integer, ForeignKey("students.student_id",        ondelete="CASCADE"), nullable=False)

    sentiment_score     = Column(Float)
    sentiment_label     = Column(SAEnum("positive","negative","neutral", name="sentiment_enum"), default="neutral")
    emotion             = Column(SAEnum("sadness","anger","fear","joy","disgust","surprise","neutral", name="emotion_enum"), default="neutral")
    emotion_confidence  = Column(Float)

    # Bug Fix #9: added 'crisis' to the risk enum so crisis posts can be stored correctly
    risk_level          = Column(SAEnum("low","moderate","high","crisis", name="risk_enum"), default="low")
    risk_score          = Column(Float)
    model_used          = Column(String(100))
    word_count          = Column(Integer)
    negative_word_ratio = Column(Float)
    first_person_ratio  = Column(Float)
    posting_hour        = Column(Integer)
    analyzed_at         = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    post    = relationship("SocialMediaPost", back_populates="results")
    alerts  = relationship("RiskAlert", back_populates="result", cascade="all, delete")


class RiskAlert(Base):
    """Alerts sent to counselors for high-risk students."""
    __tablename__ = "risk_alerts"

    alert_id      = Column(Integer, primary_key=True, index=True, autoincrement=True)
    student_id    = Column(Integer, ForeignKey("students.student_id", ondelete="CASCADE"), nullable=False)
    result_id     = Column(Integer, ForeignKey("analysis_results.result_id", ondelete="CASCADE"), nullable=False)
    alert_type    = Column(SAEnum("high_risk","suicidal_ideation","crisis","moderate_watch", name="alert_type_enum"), nullable=False)
    alert_message = Column(Text)
    is_resolved   = Column(Boolean, default=False)
    resolved_by   = Column(String(100))
    resolved_at   = Column(DateTime, nullable=True)
    created_at    = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    student     = relationship("Student",        back_populates="alerts")
    result      = relationship("AnalysisResult", back_populates="alerts")
    assignments = relationship("CounselorAssignment", back_populates="alert", cascade="all, delete")


class Counselor(Base):
    """Counselling staff who receive mental-health alerts."""
    __tablename__ = "counselors"

    counselor_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name         = Column(String(150), nullable=False)
    email        = Column(String(150), unique=True, nullable=False)
    phone        = Column(String(20))
    department   = Column(String(100))
    is_active    = Column(Boolean, default=True)
    created_at   = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    assignments  = relationship("CounselorAssignment", back_populates="counselor", cascade="all, delete")


# Bug Fix #4: CounselorAssignment ORM model was missing entirely — the table existed
# in database.sql but Base.metadata.create_all() never created it because there was
# no corresponding class. This caused silent FK integrity issues.
class CounselorAssignment(Base):
    """Links a counselor to a specific alert they are handling."""
    __tablename__ = "counselor_assignments"

    assignment_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    counselor_id  = Column(Integer, ForeignKey("counselors.counselor_id", ondelete="CASCADE"), nullable=False)
    alert_id      = Column(Integer, ForeignKey("risk_alerts.alert_id",     ondelete="CASCADE"), nullable=False)
    assigned_at   = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    notes         = Column(Text)

    counselor = relationship("Counselor",  back_populates="assignments")
    alert     = relationship("RiskAlert",  back_populates="assignments")


class ChatbotInteraction(Base):
    """Every conversation from chatbot.html."""
    __tablename__ = "chatbot_interactions"

    interaction_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    session_id     = Column(String(100), nullable=False, index=True)  # Bug Fix #8: added index
    student_id     = Column(Integer, ForeignKey("students.student_id", ondelete="SET NULL"), nullable=True)
    user_message   = Column(Text, nullable=False)
    bot_response   = Column(Text, nullable=False)
    timestamp      = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    student = relationship("Student", back_populates="chat_logs")


class ModelPerformance(Base):
    """Track ML model accuracy over time."""
    __tablename__ = "model_performance"

    perf_id      = Column(Integer, primary_key=True, index=True, autoincrement=True)
    model_name   = Column(String(100), nullable=False)
    accuracy     = Column(Float)
    precision_val= Column(Float)
    recall_val   = Column(Float)
    f1_score     = Column(Float)
    auc_roc      = Column(Float)
    dataset_size = Column(Integer)
    trained_at   = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    notes        = Column(Text)


# Create all tables automatically on startup
Base.metadata.create_all(bind=engine)


# ═══════════════════════════════════════════════════════════════
# 3. PYDANTIC SCHEMAS  (validate every request & response body)
# ═══════════════════════════════════════════════════════════════

class ChatRequest(BaseModel):
    user_message : str              = Field(..., min_length=1)
    bot_response : str              = Field(..., min_length=1)
    session_id   : Optional[str]    = None
    student_id   : Optional[int]    = None

class AnalyzeRequest(BaseModel):
    student_id : int
    post_text  : str  = Field(..., min_length=3)
    # Bug Fix #3: was plain str — invalid values silently passed Pydantic then
    # crashed SQLAlchemy with a cryptic StatementError at DB INSERT time.
    platform   : Literal["twitter","reddit","facebook","instagram","other"] = "other"
    post_time  : Optional[str] = None

class ResolveRequest(BaseModel):
    resolved_by: str = "Counselor"

class StudentCreate(BaseModel):
    username   : str
    email      : Optional[str]  = None
    college    : Optional[str]  = None
    department : Optional[str]  = None
    # Bug Fix #3: was plain str — now validated against allowed DB enum values
    age_group  : Literal["18-20","21-23","24-25","26+"] = "18-20"

class PredictRequest(BaseModel):
    post_text  : str = Field(..., min_length=3)
    student_id : Optional[int] = None

class AssignRequest(BaseModel):
    counselor_id : int
    notes        : Optional[str] = None


# ═══════════════════════════════════════════════════════════════
# 4. FASTAPI APPLICATION + CORS
# ═══════════════════════════════════════════════════════════════

app = FastAPI(
    title       = "MentalHealth.AI — EUREKA COLLECTIVE",
    description = (
        "Backend API for early detection of mental health risks in college students. "
        "Built with **FastAPI**, **SQLAlchemy ORM**, and **SQLite**."
    ),
    version     = "2.0.0",
    docs_url    = "/docs",
    redoc_url   = "/redoc"
)

# Allow all origins so your HTML files can call the API
app.add_middleware(
    CORSMiddleware,
    allow_origins     = ["*"],
    allow_credentials = True,
    allow_methods     = ["*"],
    allow_headers     = ["*"],
)


# ── Dependency: get DB session per request ────────────────────
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ═══════════════════════════════════════════════════════════════
# 5. NLP / RISK ANALYSIS HELPER  (simulated — swap for real ML)
# ═══════════════════════════════════════════════════════════════

NEGATIVE_WORDS = {
    "sad", "hopeless", "depressed", "alone", "worthless", "tired",
    "anxiety", "panic", "fear", "hate", "cry", "pain", "hurt",
    "empty", "broken", "fail", "useless", "helpless", "desperate",
    "numb", "trapped", "lost", "exhausted", "burden", "powerless"
}

# Bug Fix #5: Crisis phrase detection was completely missing.
# High-risk suicidal content was only classified as "high", not "crisis",
# and the alert_type was never set to "suicidal_ideation" or "crisis".
CRISIS_PHRASES = {
    "kill myself", "end my life", "want to die", "suicidal",
    "no reason to live", "can't go on", "give up on life", "end it all",
    "hurt myself", "self harm", "cutting myself", "overdose",
    "everyone better off without me", "nobody cares if i die",
    "don't want to be here", "tired of living", "wish i was dead"
}
class TextInput(BaseModel):
    text: str

@app.post("/api/sentiment")
def analyze_sentiment(input: TextInput):
    analysis = TextBlob(input.text)
    
    polarity = analysis.sentiment.polarity

    if polarity > 0:
        sentiment = "positive"
    elif polarity < 0:
        sentiment = "negative"
    else:
        sentiment = "neutral"

    return {
        "text": input.text,
        "sentiment": sentiment,
        "polarity": polarity
    }

def analyse_text(text: str) -> dict:
    """
    Lightweight rule-based NLP analysis.
    Replace this function with your real BERT / RoBERTa ML model.
    """
    lower_text      = text.lower()
    words           = lower_text.split()
    word_count      = len(words)
    neg_hits        = sum(1 for w in words if w in NEGATIVE_WORDS)
    neg_ratio       = neg_hits / max(word_count, 1)
    first_person    = sum(1 for w in words if w in {"i","me","my","myself","mine"})
    fp_ratio        = first_person / max(word_count, 1)
    # Bug Fix #6: replaced datetime.utcnow() (deprecated in Python 3.12+)
    posting_hour    = datetime.now(timezone.utc).hour

    # Bug Fix #5: Check for crisis phrases first before any scoring
    is_crisis = any(phrase in lower_text for phrase in CRISIS_PHRASES)

    # Simple score formula — replace with your model's predict_proba()
    risk_score      = min(1.0, round(neg_ratio * 1.8 + fp_ratio * 0.4, 4))
    sentiment_score = round(-neg_ratio * 2 + 0.1, 4)
    sentiment_score = max(-1.0, min(1.0, sentiment_score))

    if is_crisis:
        # Bug Fix #9: 'crisis' is now a valid risk_level in the DB enum
        risk_level      = "crisis"
        risk_score      = 1.0
        sentiment_label = "negative"
        emotion         = "sadness"
        alert_type      = "crisis"
    elif risk_score > 0.70:
        risk_level      = "high"
        sentiment_label = "negative"
        emotion         = "sadness" if neg_ratio > 0.3 else "fear"
        alert_type      = "high_risk"
    elif risk_score > 0.35:
        risk_level      = "moderate"
        sentiment_label = "negative"
        emotion         = "anger"
        alert_type      = "moderate_watch"
    else:
        risk_level      = "low"
        sentiment_label = "positive" if sentiment_score > 0 else "neutral"
        emotion         = "joy" if sentiment_score > 0.3 else "neutral"
        alert_type      = None

    return {
        "sentiment_score"    : sentiment_score,
        "sentiment_label"    : sentiment_label,
        "emotion"            : emotion,
        "emotion_confidence" : round(0.6 + random.uniform(0, 0.35), 4),
        "risk_score"         : risk_score,
        "risk_level"         : risk_level,
        "alert_type"         : alert_type,
        "model_used"         : "Rule-Based NLP v2 (replace with BERT)",
        "word_count"         : word_count,
        "negative_word_ratio": round(neg_ratio, 4),
        "first_person_ratio" : round(fp_ratio, 4),
        "posting_hour"       : posting_hour,
    }
class UserInteractionRequest(BaseModel):
    message: str
    student_id: Optional[int] = None
    session_id: Optional[str] = None


@app.post("/api/interact", tags=["Chatbot"])
def interact(payload: UserInteractionRequest, db: Session = Depends(get_db)):
    """
    Full user interaction:
    1. Takes user message
    2. Runs sentiment + risk analysis
    3. Generates bot response
    4. Saves interaction
    """

    # 🔹 Analyze sentiment using your rule-based model
    analysis = analyse_text(payload.message)

    # 🔹 Simple bot response logic
    if analysis["risk_level"] == "crisis":
        bot_response = "I'm really sorry you're feeling this way. You are not alone. Please reach out to someone you trust or a counselor immediately."
    elif analysis["risk_level"] == "high":
        bot_response = "It sounds like you're going through a tough time. I'm here to listen. Would you like to talk more about it?"
    elif analysis["risk_level"] == "moderate":
        bot_response = "I understand things may feel difficult. Try taking a short break or talking to someone you trust."
    else:
        bot_response = "That's good to hear! I'm here if you ever want to talk."

    # 🔹 Save interaction
    interaction = ChatbotInteraction(
        session_id   = payload.session_id or str(uuid.uuid4()),
        student_id   = payload.student_id,
        user_message = payload.message,
        bot_response = bot_response,
    )

    db.add(interaction)
    db.commit()
    db.refresh(interaction)

    return {
        "user_message": payload.message,
        "sentiment": analysis["sentiment_label"],
        "risk_level": analysis["risk_level"],
        "bot_response": bot_response,
        "interaction_id": interaction.interaction_id
    }

# ═══════════════════════════════════════════════════════════════
# 6. SEED DATABASE WITH SAMPLE DATA (runs once on first start)
# ═══════════════════════════════════════════════════════════════

def seed_db():
    """
    Bug Fix #7: Previously used a single Student.count() == 0 guard for ALL
    seed data. If students existed but counselors/models were empty (e.g. after
    a partial DB reset), those tables would never be re-seeded. Now each entity
    type has its own independent guard.
    """
    db = SessionLocal()
    try:
        if db.query(Student).count() == 0:
            db.add_all([
                Student(username="student_a1b2", email="counseling@college.edu",
                        college="State University", department="Computer Science", age_group="18-20"),
                Student(username="student_c3d4", college="State University",
                        department="Psychology", age_group="21-23"),
                Student(username="student_e5f6", college="City College",
                        department="Engineering", age_group="21-23"),
            ])
            db.commit()

        if db.query(Counselor).count() == 0:
            db.add_all([
                Counselor(name="Dr. Sarah Johnson", email="sjohnson@college.edu",
                          phone="555-0101", department="Student Wellness"),
                Counselor(name="Mr. Raj Patel", email="rpatel@college.edu",
                          phone="555-0102", department="Mental Health Services"),
            ])
            db.commit()

        if db.query(ModelPerformance).count() == 0:
            db.add_all([
                ModelPerformance(model_name="BERT-base",    accuracy=0.87, precision_val=0.84,
                                 recall_val=0.86, f1_score=0.85,  auc_roc=0.91, dataset_size=5000,
                                 notes="Fine-tuned on mental health Reddit dataset."),
                ModelPerformance(model_name="RoBERTa",      accuracy=0.89, precision_val=0.87,
                                 recall_val=0.88, f1_score=0.875, auc_roc=0.93, dataset_size=5000,
                                 notes="Recommended for production use."),
                ModelPerformance(model_name="SVM-baseline", accuracy=0.78, precision_val=0.75,
                                 recall_val=0.79, f1_score=0.764, auc_roc=0.82, dataset_size=5000,
                                 notes="Traditional ML baseline. Fastest inference time."),
            ])
            db.commit()
    finally:
        db.close()

seed_db()


# ═══════════════════════════════════════════════════════════════
# 7. API ROUTES
# ═══════════════════════════════════════════════════════════════

# ── Health check ──────────────────────────────────────────────
@app.get("/", tags=["Health"])
def root():
    return {"status": "online", "project": "MentalHealth.AI", "version": "2.0.0"}

@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok", "timestamp": datetime.utcnow().isoformat()}


# ── ROUTE 1: Save chatbot conversation ────────────────────────
@app.post("/api/chat", tags=["Chatbot"])
def save_chat(payload: ChatRequest, db: Session = Depends(get_db)):
    """
    Called by **chatbot.html** every time a user sends a message.
    Saves the user message + bot response to the database.
    """
    interaction = ChatbotInteraction(
        session_id   = payload.session_id or str(uuid.uuid4()),
        student_id   = payload.student_id,
        user_message = payload.user_message,
        bot_response = payload.bot_response,
    )
    db.add(interaction)
    db.commit()
    db.refresh(interaction)
    return {"status": "success", "interaction_id": interaction.interaction_id}


# ── ROUTE 2: Analyse a social-media post ──────────────────────
@app.post("/api/analyze", tags=["Analysis"])
def analyze_post(payload: AnalyzeRequest, db: Session = Depends(get_db)):
    """
    Runs NLP analysis on a social-media post.
    Saves the raw post, analysis result, and triggers a risk alert if needed.
    """
    # Validate student exists
    student = db.query(Student).filter(Student.student_id == payload.student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail=f"Student {payload.student_id} not found")

    # Save raw post
    post_time = (datetime.strptime(payload.post_time, "%Y-%m-%d %H:%M:%S")
                 if payload.post_time else datetime.utcnow())

    post = SocialMediaPost(
        student_id   = payload.student_id,
        platform     = payload.platform,
        post_text    = payload.post_text,
        post_time    = post_time,
        is_processed = False,
    )
    db.add(post)
    db.flush()   # get post.post_id without committing

    # Run NLP analysis
    nlp = analyse_text(payload.post_text)

    result = AnalysisResult(
        post_id             = post.post_id,
        student_id          = payload.student_id,
        sentiment_score     = nlp["sentiment_score"],
        sentiment_label     = nlp["sentiment_label"],
        emotion             = nlp["emotion"],
        emotion_confidence  = nlp["emotion_confidence"],
        risk_level          = nlp["risk_level"],
        risk_score          = nlp["risk_score"],
        model_used          = nlp["model_used"],
        word_count          = nlp["word_count"],
        negative_word_ratio = nlp["negative_word_ratio"],
        first_person_ratio  = nlp["first_person_ratio"],
        posting_hour        = nlp["posting_hour"],
    )
    db.add(result)
    db.flush()

    post.is_processed = True

    # Auto-trigger alert for high / crisis / moderate posts
    # Bug Fix #5 & #9: now correctly uses the alert_type returned by analyse_text()
    # which distinguishes crisis/suicidal_ideation from plain high_risk.
    alert_created = False
    if nlp["alert_type"] is not None:
        alert = RiskAlert(
            student_id    = payload.student_id,
            result_id     = result.result_id,
            alert_type    = nlp["alert_type"],
            alert_message = (
                f"{nlp['risk_level'].upper()} risk detected. "
                f"Score: {nlp['risk_score']:.2f} | Emotion: {nlp['emotion']}"
            ),
        )
        db.add(alert)
        alert_created = True

    db.commit()

    return {
        "status"       : "success",
        "post_id"      : post.post_id,
        "result_id"    : result.result_id,
        "risk_level"   : nlp["risk_level"],
        "risk_score"   : nlp["risk_score"],
        "sentiment"    : nlp["sentiment_label"],
        "emotion"      : nlp["emotion"],
        "alert_created": alert_created,
    }


# ── ROUTE 3: Quick predict (no DB save) ───────────────────────
@app.post("/api/predict", tags=["Analysis"])
def predict_only(payload: PredictRequest):
    """
    Run the NLP analysis and return the result **without saving** to the database.
    Useful for live chatbot demo or before submitting a form.
    """
    return analyse_text(payload.post_text)


# ── ROUTE 4: Dashboard statistics ─────────────────────────────
@app.get("/api/dashboard", tags=["Dashboard"])
def dashboard_stats(db: Session = Depends(get_db)):
    """
    Returns aggregated statistics for the main dashboard:
    total students, risk distribution, unresolved alerts, model accuracy.
    """
    total_students = db.query(func.count(Student.student_id)).filter(Student.is_active == True).scalar()

    risk_rows = (
        db.query(AnalysisResult.risk_level, func.count(AnalysisResult.result_id))
          .group_by(AnalysisResult.risk_level)
          .all()
    )
    risk_distribution = [{"risk_level": r, "count": c} for r, c in risk_rows]

    unresolved_alerts = (
        db.query(func.count(RiskAlert.alert_id))
          .filter(RiskAlert.is_resolved == False).scalar()
    )

    avg_accuracy = db.query(func.avg(ModelPerformance.accuracy)).scalar()

    # Sentiment trend (last 7 days)
    sentiment_trend = (
        db.query(
            func.date(AnalysisResult.analyzed_at).label("date"),
            func.avg(AnalysisResult.sentiment_score).label("avg_sentiment")
        )
        .group_by(func.date(AnalysisResult.analyzed_at))
        .order_by(func.date(AnalysisResult.analyzed_at).desc())
        .limit(7)
        .all()
    )

    return {
        "total_students"   : total_students,
        "risk_distribution": risk_distribution,
        "unresolved_alerts": unresolved_alerts,
        "model_accuracy"   : round(avg_accuracy or 0, 4),
        "sentiment_trend"  : [{"date": str(d), "avg_sentiment": round(s or 0, 4)}
                               for d, s in sentiment_trend],
    }


# ── ROUTE 5: Get all unresolved alerts ────────────────────────
@app.get("/api/alerts", tags=["Alerts"])
def get_alerts(db: Session = Depends(get_db)):
    """Returns all unresolved risk alerts (newest first)."""
    rows = (
        db.query(RiskAlert, Student.username)
          .join(Student, RiskAlert.student_id == Student.student_id)
          .filter(RiskAlert.is_resolved == False)
          .order_by(RiskAlert.created_at.desc())
          .all()
    )
    return [
        {
            "alert_id"     : a.alert_id,
            "username"     : username,
            "alert_type"   : a.alert_type,
            "alert_message": a.alert_message,
            "created_at"   : a.created_at.isoformat(),
        }
        for a, username in rows
    ]


# ── ROUTE 6: Resolve an alert ─────────────────────────────────
@app.post("/api/alerts/{alert_id}/resolve", tags=["Alerts"])
def resolve_alert(alert_id: int, payload: ResolveRequest, db: Session = Depends(get_db)):
    """Mark an alert as resolved by a counselor."""
    alert = db.query(RiskAlert).filter(RiskAlert.alert_id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    alert.is_resolved = True
    alert.resolved_by = payload.resolved_by
    alert.resolved_at = datetime.now(timezone.utc)  # Bug Fix #6
    db.commit()
    return {"status": "resolved", "alert_id": alert_id, "resolved_by": payload.resolved_by}


# ── ROUTE: Assign a counselor to an alert (Bug Fix #4) ────────
@app.post("/api/alerts/{alert_id}/assign", tags=["Alerts"])
def assign_counselor(alert_id: int, payload: AssignRequest, db: Session = Depends(get_db)):
    """Assign a counselor to handle a specific alert."""
    alert = db.query(RiskAlert).filter(RiskAlert.alert_id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    counselor = db.query(Counselor).filter(Counselor.counselor_id == payload.counselor_id).first()
    if not counselor:
        raise HTTPException(status_code=404, detail="Counselor not found")

    assignment = CounselorAssignment(
        counselor_id = payload.counselor_id,
        alert_id     = alert_id,
        notes        = payload.notes,
    )
    db.add(assignment)
    db.commit()
    db.refresh(assignment)
    return {
        "status"       : "assigned",
        "assignment_id": assignment.assignment_id,
        "counselor"    : counselor.name,
        "alert_id"     : alert_id,
    }


# ── ROUTE 7: List all students ────────────────────────────────
@app.get("/api/students", tags=["Students"])
def list_students(db: Session = Depends(get_db)):
    """Returns all active students."""
    students = db.query(Student).filter(Student.is_active == True).all()
    return [
        {
            "student_id": s.student_id,
            "username"  : s.username,
            "college"   : s.college,
            "department": s.department,
            "age_group" : s.age_group,
            "created_at": s.created_at.isoformat(),
        }
        for s in students
    ]


# ── ROUTE 8: Add a new student ────────────────────────────────
@app.post("/api/students", status_code=status.HTTP_201_CREATED, tags=["Students"])
def create_student(payload: StudentCreate, db: Session = Depends(get_db)):
    """Register a new anonymised student profile."""
    existing = db.query(Student).filter(Student.username == payload.username).first()
    if existing:
        raise HTTPException(status_code=409, detail="Username already exists")

    student = Student(**payload.model_dump())
    db.add(student)
    db.commit()
    db.refresh(student)
    return {"status": "created", "student_id": student.student_id}


# ── ROUTE 9: Student detail + history ────────────────────────
@app.get("/api/students/{student_id}", tags=["Students"])
def get_student(student_id: int, db: Session = Depends(get_db)):
    """Returns a student's profile plus their last 10 analysis results."""
    student = db.query(Student).filter(Student.student_id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    results = (
        db.query(AnalysisResult)
          .filter(AnalysisResult.student_id == student_id)
          .order_by(AnalysisResult.analyzed_at.desc())
          .limit(10)
          .all()
    )
    return {
        "student": {
            "student_id": student.student_id,
            "username"  : student.username,
            "college"   : student.college,
            "department": student.department,
            "age_group" : student.age_group,
        },
        "recent_results": [
            {
                "result_id"      : r.result_id,
                "risk_level"     : r.risk_level,
                "risk_score"     : r.risk_score,
                "sentiment_label": r.sentiment_label,
                "emotion"        : r.emotion,
                "analyzed_at"    : r.analyzed_at.isoformat(),
            }
            for r in results
        ],
    }


# ── ROUTE 10: Model performance table ────────────────────────
@app.get("/api/models", tags=["Models"])
def get_model_performance(db: Session = Depends(get_db)):
    """Returns accuracy/F1/AUC metrics for all tracked ML models."""
    rows = db.query(ModelPerformance).order_by(ModelPerformance.accuracy.desc()).all()
    return [
        {
            "model_name"  : r.model_name,
            "accuracy"    : r.accuracy,
            "precision"   : r.precision_val,
            "recall"      : r.recall_val,
            "f1_score"    : r.f1_score,
            "auc_roc"     : r.auc_roc,
            "dataset_size": r.dataset_size,
            "trained_at"  : r.trained_at.isoformat(),
        }
        for r in rows
    ]


# ── ROUTE 11: Chatbot session history ────────────────────────
@app.get("/api/chat/history", tags=["Chatbot"])
def chat_history(limit: int = 50, db: Session = Depends(get_db)):
    """Returns the most recent chatbot interactions."""
    rows = (
        db.query(ChatbotInteraction)
          .order_by(ChatbotInteraction.timestamp.desc())
          .limit(limit)
          .all()
    )
    return [
        {
            "interaction_id": r.interaction_id,
            "session_id"    : r.session_id,
            "student_id"    : r.student_id,
            "user_message"  : r.user_message,
            "bot_response"  : r.bot_response,
            "timestamp"     : r.timestamp.isoformat(),
        }
        for r in rows
    ]


# ── ROUTE 12: Reports — risk summary per department ──────────
@app.get("/api/reports/department", tags=["Reports"])
def report_by_department(db: Session = Depends(get_db)):
    """Aggregated risk stats grouped by student department."""
    rows = (
        db.query(
            Student.department,
            func.count(AnalysisResult.result_id).label("total_analyses"),
            func.avg(AnalysisResult.risk_score).label("avg_risk"),
            func.avg(AnalysisResult.sentiment_score).label("avg_sentiment"),
        )
        .join(AnalysisResult, Student.student_id == AnalysisResult.student_id)
        .group_by(Student.department)
        .all()
    )
    return [
        {
            "department"    : dept,
            "total_analyses": total,
            "avg_risk_score": round(avg_risk or 0, 4),
            "avg_sentiment" : round(avg_sent or 0, 4),
        }
        for dept, total, avg_risk, avg_sent in rows
    ]


# ═══════════════════════════════════════════════════════════════
# 8. ENTRY POINT
# ═══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
