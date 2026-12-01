"""
LearnLens AI - 3-Signal Knowledge Gap Detection Engine
Combines three distinct diagnostic signals:
1. Signal 1 (Performance): Historical and recent accuracy percentage.
2. Signal 2 (Cognitive Mastery): Latent BKT mastery probability P(L).
3. Signal 3 (Temporal Dynamics): Performance trend (Declining vs Stable vs Improving).
"""

from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from database import LearnerTopicMastery


class KnowledgeGapService:
    def __init__(self, db: Session):
        self.db = db

    def detect_knowledge_gaps(self, user_id: int) -> List[Dict[str, Any]]:
        """
        Evaluates all topic mastery profiles for a student and classifies gaps into:
        - High Priority (immediate remediation required)
        - Medium Priority (reinforcement / developing understanding)
        - Low Priority / Mastered (proficient or mastering)
        """
        mastery_records = self.db.query(LearnerTopicMastery).filter(
            LearnerTopicMastery.user_id == user_id
        ).all()

        gaps = []
        for m in mastery_records:
            acc = m.historical_accuracy or 0.0
            rec_acc = m.recent_accuracy or acc
            mastery = m.mastery_probability or 0.20
            trend = m.performance_trend or "Stable"

            # 3-Signal Synthesis
            is_high_priority = False
            is_medium_priority = False
            priority_label = "Low"
            pedagogical_reason = ""

            # Rule 1: Low BKT mastery (<0.40) or collapse in performance
            if mastery < 0.40:
                is_high_priority = True
                priority_label = "High"
                pedagogical_reason = f"BKT latent mastery is critically low ({mastery*100:.1f}%). Core foundations require review."
            elif trend == "Declining" and (mastery < 0.65 or rec_acc < 60.0):
                is_high_priority = True
                priority_label = "High"
                pedagogical_reason = f"Performance is actively declining (recent accuracy: {rec_acc:.1f}%). Early intervention recommended."
            elif 0.40 <= mastery < 0.70 or acc < 65.0:
                is_medium_priority = True
                priority_label = "Medium"
                if trend == "Improving":
                    pedagogical_reason = f"Knowledge is developing ({mastery*100:.1f}%) with positive momentum. Targeted practice will solidify mastery."
                else:
                    pedagogical_reason = f"Intermediate mastery ({mastery*100:.1f}%). Consistent practice needed to close lingering conceptual gaps."
            else:
                priority_label = "Low"
                pedagogical_reason = f"Strong mastery established ({mastery*100:.1f}%). Ready for advanced applications or maintenance quizzes."

            if is_high_priority or is_medium_priority:
                gaps.append({
                    "topic": m.topic,
                    "priority": priority_label,
                    "mastery_probability": round(mastery, 4),
                    "mastery_percentage": round(mastery * 100.0, 1),
                    "historical_accuracy": acc,
                    "recent_accuracy": rec_acc,
                    "performance_trend": trend,
                    "trend_slope": m.trend_slope,
                    "total_attempts": m.total_attempts,
                    "average_response_time": m.average_response_time,
                    "reason": pedagogical_reason,
                    "is_high_priority": is_high_priority,
                })

        # Sort gaps: High priority first, then lowest mastery probability
        gaps.sort(key=lambda g: (0 if g["is_high_priority"] else 1, g["mastery_probability"]))
        return gaps
