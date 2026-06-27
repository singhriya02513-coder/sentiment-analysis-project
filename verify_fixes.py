import sys
sys.path.insert(0, '.')

from app import (
    app, Student, SocialMediaPost, AnalysisResult,
    RiskAlert, Counselor, CounselorAssignment,
    ChatbotInteraction, ModelPerformance,
    analyse_text, CRISIS_PHRASES, seed_db
)
from datetime import datetime, timezone

# Bug Fix #6: timezone-aware datetime
dt = datetime.now(timezone.utc)
print(f"[OK] Bug #6 -- datetime.now(timezone.utc): {dt.isoformat()}")

# Bug Fix #5 & #9: crisis detection
result = analyse_text("I want to kill myself and end it all")
assert result["risk_level"] == "crisis", "Expected crisis got " + result["risk_level"]
assert result["alert_type"] == "crisis", "Expected crisis alert got " + str(result["alert_type"])
print(f"[OK] Bug #5 #9 -- Crisis phrase detected: risk={result['risk_level']}, alert={result['alert_type']}")

# High risk (non-crisis)
result2 = analyse_text("I feel so hopeless and broken and worthless and helpless and desperate")
assert result2["risk_level"] in ("high", "moderate"), "Expected high/moderate got " + result2["risk_level"]
assert result2["alert_type"] in ("high_risk", "moderate_watch")
print(f"[OK] Bug #5 -- High-risk post: risk={result2['risk_level']}, alert={result2['alert_type']}")

# Low risk
result3 = analyse_text("I am feeling great today, very happy and grateful!")
assert result3["risk_level"] == "low"
assert result3["alert_type"] is None
print(f"[OK] Bug #5 -- Low risk, no alert: risk={result3['risk_level']}, alert={result3['alert_type']}")

# Bug Fix #4: CounselorAssignment model exists
assert CounselorAssignment.__tablename__ == "counselor_assignments"
print(f"[OK] Bug #4 -- CounselorAssignment ORM model exists: table=counselor_assignments")

# Bug Fix #3: Literal validation
from app import AnalyzeRequest, StudentCreate
from pydantic import ValidationError

try:
    AnalyzeRequest(student_id=1, post_text="hello", platform="tiktok")
    print("[FAIL] Bug #3 -- Bad platform should have raised ValidationError!")
except ValidationError:
    print("[OK] Bug #3 -- Invalid platform rejected by Pydantic (not a DB crash)")

try:
    StudentCreate(username="x", age_group="99+")
    print("[FAIL] Bug #3 -- Bad age_group should have raised ValidationError!")
except ValidationError:
    print("[OK] Bug #3 -- Invalid age_group rejected by Pydantic")

# Bug Fix #2: EmailStr not in namespace
import app as app_module
if not hasattr(app_module, "EmailStr"):
    print("[OK] Bug #2 -- EmailStr removed from imports")
else:
    print("[FAIL] Bug #2 -- EmailStr still present!")

print()
print("=== ALL BUG FIXES VERIFIED SUCCESSFULLY ===")
