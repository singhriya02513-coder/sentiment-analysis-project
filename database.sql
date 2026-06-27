-- ============================================================
--  MentalHealth.AI — EUREKA COLLECTIVE
--  Database Schema  :  SQLite  (matches app.py SQLAlchemy ORM)
--  Backend          :  FastAPI + SQLAlchemy + Uvicorn
--  Database Engine  :  SQLite  (file → mental_health.db)
--
--  IMPORTANT NOTES
--  ───────────────
--  • SQLite does NOT support ENUM columns natively.
--    ENUM values are enforced using TEXT + CHECK constraints.
--  • SQLite stores BOOLEAN as INTEGER  (0 = False, 1 = True).
--  • SQLite stores FLOAT   as REAL.
--  • Foreign key enforcement requires:  PRAGMA foreign_keys = ON;
--  • This file mirrors Base.metadata.create_all() in app.py.
--  • The app auto-creates + seeds tables on first  python app.py
--    You only need this file to manually inspect / reset the DB.
-- ============================================================

-- Enable foreign key enforcement (must run first in every session)
PRAGMA foreign_keys = ON;

-- ============================================================
-- DROP TABLES  (safe reset — order matters due to FK deps)
-- ============================================================
DROP TABLE IF EXISTS counselor_assignments;
DROP TABLE IF EXISTS chatbot_interactions;
DROP TABLE IF EXISTS risk_alerts;
DROP TABLE IF EXISTS analysis_results;
DROP TABLE IF EXISTS social_media_posts;
DROP TABLE IF EXISTS model_performance;
DROP TABLE IF EXISTS counselors;
DROP TABLE IF EXISTS students;


-- ============================================================
-- TABLE 1 : students
--   Stores anonymised student profiles.
--   ORM class → Student  in app.py
-- ============================================================
CREATE TABLE students (
    student_id  INTEGER  PRIMARY KEY AUTOINCREMENT,
    username    TEXT     NOT NULL UNIQUE,          -- anonymised / hashed username
    email       TEXT     UNIQUE,                   -- optional, used for alerts
    college     TEXT,
    department  TEXT,
    age_group   TEXT     DEFAULT '18-20'
                         CHECK (age_group IN ('18-20', '21-23', '24-25', '26+')),
    is_active   INTEGER  DEFAULT 1,                -- 1 = True, 0 = False
    created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
);


-- ============================================================
-- TABLE 2 : social_media_posts
--   Raw anonymised social-media text collected for analysis.
--   ORM class → SocialMediaPost  in app.py
-- ============================================================
CREATE TABLE social_media_posts (
    post_id      INTEGER  PRIMARY KEY AUTOINCREMENT,
    student_id   INTEGER  NOT NULL
                          REFERENCES students (student_id) ON DELETE CASCADE,
    platform     TEXT     DEFAULT 'other'
                          CHECK (platform IN ('twitter','reddit','facebook','instagram','other')),
    post_text    TEXT     NOT NULL,
    post_time    DATETIME DEFAULT CURRENT_TIMESTAMP,
    collected_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    is_processed INTEGER  DEFAULT 0                -- 0 = not yet processed by NLP
);


-- ============================================================
-- TABLE 3 : analysis_results
--   NLP & ML model output for each social-media post.
--   New columns added vs old schema:
--     + emotion_confidence  (0.0–1.0 confidence of emotion label)
--     + negative_word_ratio (% of negative words in the post)
--     + first_person_ratio  (% of I/me/my — depression indicator)
--     + posting_hour        (0–23 — unusual posting-hour flag)
--   ORM class → AnalysisResult  in app.py
-- ============================================================
CREATE TABLE analysis_results (
    result_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    post_id             INTEGER NOT NULL
                                REFERENCES social_media_posts (post_id) ON DELETE CASCADE,
    student_id          INTEGER NOT NULL
                                REFERENCES students (student_id) ON DELETE CASCADE,

    -- Sentiment (range: -1.0 = very negative → +1.0 = very positive)
    sentiment_score     REAL,
    sentiment_label     TEXT    DEFAULT 'neutral'
                                CHECK (sentiment_label IN ('positive','negative','neutral')),

    -- Emotion detection
    emotion             TEXT    DEFAULT 'neutral'
                                CHECK (emotion IN ('sadness','anger','fear','joy',
                                                   'disgust','surprise','neutral')),
    emotion_confidence  REAL,                      -- NEW: 0.0–1.0

    -- Risk classification
    -- Bug Fix #9: added 'crisis' to match the updated ORM SAEnum and backend logic
    risk_level          TEXT    DEFAULT 'low'
                                CHECK (risk_level IN ('low','moderate','high','crisis')),
    risk_score          REAL,                      -- 0.0–1.0  (ML model probability)
    model_used          TEXT,                      -- e.g. 'BERT-base', 'RoBERTa'

    -- Linguistic features (LIWC-style)
    word_count          INTEGER,
    negative_word_ratio REAL,                      -- NEW: % negative words
    first_person_ratio  REAL,                      -- NEW: % I/me/my usage
    posting_hour        INTEGER,                   -- NEW: 0–23 (unusual hours flag)

    analyzed_at         DATETIME DEFAULT CURRENT_TIMESTAMP
);


-- ============================================================
-- TABLE 4 : risk_alerts
--   Alerts triggered for high/moderate risk students.
--   ORM class → RiskAlert  in app.py
-- ============================================================
CREATE TABLE risk_alerts (
    alert_id      INTEGER  PRIMARY KEY AUTOINCREMENT,
    student_id    INTEGER  NOT NULL
                           REFERENCES students (student_id) ON DELETE CASCADE,
    result_id     INTEGER  NOT NULL
                           REFERENCES analysis_results (result_id) ON DELETE CASCADE,
    alert_type    TEXT     NOT NULL
                           CHECK (alert_type IN ('high_risk','suicidal_ideation',
                                                 'crisis','moderate_watch')),
    alert_message TEXT,
    is_resolved   INTEGER  DEFAULT 0,              -- 0 = open, 1 = resolved
    resolved_by   TEXT,                            -- counselor name / ID
    resolved_at   DATETIME,                        -- NULL until resolved
    created_at    DATETIME DEFAULT CURRENT_TIMESTAMP
);


-- ============================================================
-- TABLE 5 : counselors
--   Counselling staff who receive and resolve alerts.
--   ORM class → Counselor  in app.py
-- ============================================================
CREATE TABLE counselors (
    counselor_id INTEGER  PRIMARY KEY AUTOINCREMENT,
    name         TEXT     NOT NULL,
    email        TEXT     NOT NULL UNIQUE,
    phone        TEXT,
    department   TEXT,
    is_active    INTEGER  DEFAULT 1,
    created_at   DATETIME DEFAULT CURRENT_TIMESTAMP
);


-- ============================================================
-- TABLE 6 : counselor_assignments
--   Links a counselor to a specific alert they are handling.
--   (Helper / audit table — not in ORM but kept for reporting)
-- ============================================================
CREATE TABLE counselor_assignments (
    assignment_id INTEGER  PRIMARY KEY AUTOINCREMENT,
    counselor_id  INTEGER  NOT NULL
                           REFERENCES counselors (counselor_id) ON DELETE CASCADE,
    alert_id      INTEGER  NOT NULL
                           REFERENCES risk_alerts (alert_id) ON DELETE CASCADE,
    assigned_at   DATETIME DEFAULT CURRENT_TIMESTAMP,
    notes         TEXT
);


-- ============================================================
-- TABLE 7 : chatbot_interactions
--   Every conversation logged from chatbot.html.
--   ORM class → ChatbotInteraction  in app.py
--   Called via:  POST /api/chat
-- ============================================================
CREATE TABLE chatbot_interactions (
    interaction_id INTEGER  PRIMARY KEY AUTOINCREMENT,
    session_id     TEXT     NOT NULL,              -- browser session UUID
    student_id     INTEGER                         -- NULL = anonymous user
                            REFERENCES students (student_id) ON DELETE SET NULL,
    user_message   TEXT     NOT NULL,
    bot_response   TEXT     NOT NULL,
    timestamp      DATETIME DEFAULT CURRENT_TIMESTAMP
);


-- ============================================================
-- TABLE 8 : model_performance
--   Tracks ML model accuracy metrics over time.
--   ORM class → ModelPerformance  in app.py
--   Called via:  GET /api/models
-- ============================================================
CREATE TABLE model_performance (
    perf_id      INTEGER  PRIMARY KEY AUTOINCREMENT,
    model_name   TEXT     NOT NULL,
    accuracy     REAL,
    precision_val REAL,
    recall_val   REAL,
    f1_score     REAL,
    auc_roc      REAL,
    dataset_size INTEGER,
    trained_at   DATETIME DEFAULT CURRENT_TIMESTAMP,
    notes        TEXT
);


-- ============================================================
-- INDEXES  (speed up the most common queries)
-- ============================================================

-- Dashboard: filter active students quickly
CREATE INDEX idx_students_active
    ON students (is_active);

-- Analysis: look up results by student or post
CREATE INDEX idx_results_student
    ON analysis_results (student_id);

CREATE INDEX idx_results_post
    ON analysis_results (post_id);

-- Alerts: filter unresolved alerts (used by /api/alerts)
CREATE INDEX idx_alerts_resolved
    ON risk_alerts (is_resolved);

CREATE INDEX idx_alerts_student
    ON risk_alerts (student_id);

-- Posts: filter unprocessed posts quickly
CREATE INDEX idx_posts_processed
    ON social_media_posts (is_processed);

-- Chatbot: look up conversations by session
CREATE INDEX idx_chat_session
    ON chatbot_interactions (session_id);

-- Bug Fix #8: missing index on student_id — full table scans as table grows
CREATE INDEX idx_chat_student
    ON chatbot_interactions (student_id);


-- ============================================================
-- SEED DATA  (matches seed_db() function in app.py)
--   Automatically inserted on first  python app.py  run.
--   Provided here for manual DB setup / inspection.
-- ============================================================

-- Students
INSERT INTO students (username, email, college, department, age_group, is_active) VALUES
    ('student_a1b2', 'counseling@college.edu', 'State University', 'Computer Science', '18-20', 1),
    ('student_c3d4', NULL,                     'State University', 'Psychology',        '21-23', 1),
    ('student_e5f6', NULL,                     'City College',     'Engineering',       '21-23', 1);

-- Counselors
INSERT INTO counselors (name, email, phone, department, is_active) VALUES
    ('Dr. Sarah Johnson', 'sjohnson@college.edu', '555-0101', 'Student Wellness',   1),
    ('Mr. Raj Patel',     'rpatel@college.edu',   '555-0102', 'Mental Health Services', 1);

-- ML Model performance benchmarks
INSERT INTO model_performance
    (model_name, accuracy, precision_val, recall_val, f1_score, auc_roc, dataset_size, notes) VALUES
    ('BERT-base',    0.87, 0.84, 0.86, 0.850, 0.91, 5000,
        'Fine-tuned on mental health Reddit dataset. Best balance of speed and accuracy.'),
    ('RoBERTa',      0.89, 0.87, 0.88, 0.875, 0.93, 5000,
        'Higher accuracy than BERT-base. Recommended for production use.'),
    ('SVM-baseline', 0.78, 0.75, 0.79, 0.764, 0.82, 5000,
        'Traditional ML baseline using TF-IDF features. Fastest inference time.');


-- ============================================================
-- USEFUL QUERIES  (for debugging & reporting)
-- ============================================================

-- 1. Dashboard KPIs — matches GET /api/dashboard
-- SELECT COUNT(*) AS total_students FROM students WHERE is_active = 1;
-- SELECT risk_level, COUNT(*) AS count FROM analysis_results GROUP BY risk_level;
-- SELECT COUNT(*) AS unresolved FROM risk_alerts WHERE is_resolved = 0;
-- SELECT AVG(accuracy) AS avg_accuracy FROM model_performance;

-- 2. All unresolved alerts with student name — matches GET /api/alerts
-- SELECT ra.alert_id, s.username, ra.alert_type, ra.alert_message, ra.created_at
-- FROM risk_alerts ra
-- JOIN students s ON ra.student_id = s.student_id
-- WHERE ra.is_resolved = 0
-- ORDER BY ra.created_at DESC;

-- 3. Student risk history — matches GET /api/students/{id}
-- SELECT result_id, risk_level, risk_score, sentiment_label, emotion, analyzed_at
-- FROM analysis_results
-- WHERE student_id = 1
-- ORDER BY analyzed_at DESC
-- LIMIT 10;

-- 4. Sentiment trend over time — matches dashboard sentiment chart
-- SELECT DATE(analyzed_at) AS date, AVG(sentiment_score) AS avg_sentiment
-- FROM analysis_results
-- GROUP BY DATE(analyzed_at)
-- ORDER BY date DESC
-- LIMIT 7;

-- 5. Department risk report — matches GET /api/reports/department
-- SELECT s.department,
--        COUNT(ar.result_id)       AS total_analyses,
--        AVG(ar.risk_score)        AS avg_risk,
--        AVG(ar.sentiment_score)   AS avg_sentiment
-- FROM analysis_results ar
-- JOIN students s ON ar.student_id = s.student_id
-- GROUP BY s.department;

-- 6. Chatbot history — matches GET /api/chat/history
-- SELECT * FROM chatbot_interactions ORDER BY timestamp DESC LIMIT 50;

-- 7. Resolve an alert manually
-- UPDATE risk_alerts
-- SET is_resolved = 1, resolved_by = 'Dr. Sarah Johnson', resolved_at = CURRENT_TIMESTAMP
-- WHERE alert_id = 1;
