from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import func

from database import QuizAttempt, Quiz, QuizQuestion, LearningResource, LearnerTopicMastery
from learning_intelligence import BayesianKnowledgeTracer
from knowledge_gap_service import KnowledgeGapService
from recommendation_service import RecommendationService


class AnalyticsService:
    """
    Learner Analytics & Knowledge Gap Detection Engine (Phase 2):
    Implements PRD Section 4.2 (Learner Performance Analysis) and
    Section 4.3 (Knowledge Gap Detection).
    """

    def __init__(self, db: Session):
        self.db = db

    def get_learner_overview(
        self,
        student_name: Optional[str] = None,
        user_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Computes aggregate metrics, topic-wise accuracy, mastery tiers,
        and automatically flags Knowledge Gaps (< 60% accuracy).
        Isolates records by user_id for multi-tenant accounts.
        """
        query = self.db.query(QuizAttempt)
        if user_id:
            query = query.filter(QuizAttempt.user_id == user_id)
        elif student_name:
            query = query.filter(QuizAttempt.student_name == student_name)

        attempts = query.order_by(QuizAttempt.created_at.desc()).all()

        total_quizzes_taken = len(attempts)
        if total_quizzes_taken == 0:
            return {
                "total_quizzes_taken": 0,
                "total_questions_attempted": 0,
                "average_score_percentage": 0.0,
                "topic_mastery": [],
                "knowledge_gaps": [],
                "recent_attempts": [],
                "message": "No quiz attempts recorded yet. Take a quiz to view your learning analytics.",
            }

        total_questions_attempted = sum(a.total_questions for a in attempts)
        total_correct = sum(a.score for a in attempts)
        average_score_percentage = round((total_correct / total_questions_attempted) * 100, 1) if total_questions_attempted > 0 else 0.0

        # Aggregate performance by topic across all attempts
        topic_aggregates = {}  # {topic: {"correct": int, "total": int}}

        for a in attempts:
            if not a.topic_results:
                continue
            for topic, stats in a.topic_results.items():
                if topic not in topic_aggregates:
                    topic_aggregates[topic] = {"correct": 0, "total": 0}
                topic_aggregates[topic]["correct"] += stats.get("correct", 0)
                topic_aggregates[topic]["total"] += stats.get("total", 0)

        # Fetch recorded topic mastery profiles if available
        mastery_map = {}
        if user_id:
            user_masteries = self.db.query(LearnerTopicMastery).filter(
                LearnerTopicMastery.user_id == user_id
            ).all()
            for m in user_masteries:
                mastery_map[m.topic] = m

        # Compute Mastery Tiers & Detect Knowledge Gaps
        topic_mastery_list = []

        for topic, stats in topic_aggregates.items():
            tot = stats["total"]
            corr = stats["correct"]
            acc = round((corr / tot) * 100, 1) if tot > 0 else 0.0

            # Use persisted BKT mastery if exists, otherwise fallback to prior estimation
            m_record = mastery_map.get(topic)
            if m_record:
                bkt_mastery_pct = round(m_record.mastery_probability * 100.0, 1)
                trend = m_record.performance_trend or "Stable"
                avg_time = m_record.average_response_time or 0.0
                streak = m_record.consecutive_correct or 0
                pred_next = round((m_record.mastery_probability * 0.90) + ((1.0 - m_record.mastery_probability) * 0.20), 4)
            else:
                bkt = BayesianKnowledgeTracer()
                p_l = bkt.p_l0
                for _ in range(corr):
                    p_l = bkt.update_mastery(p_l, True)
                for _ in range(tot - corr):
                    p_l = bkt.update_mastery(p_l, False)
                bkt_mastery_pct = round(p_l * 100, 1)
                trend = "Stable"
                avg_time = 0.0
                streak = 0
                pred_next = bkt.predict_correct(p_l)

            if acc >= 80.0:
                tier = "Mastered"
                tier_color = "#10b981"  # Emerald
            elif acc >= 60.0:
                tier = "Proficient"
                tier_color = "#6366f1"  # Indigo
            else:
                tier = "Needs Revision"
                tier_color = "#f43f5e"  # Rose

            topic_item = {
                "topic": topic,
                "questions_attempted": tot,
                "questions_correct": corr,
                "accuracy_percentage": acc,
                "bkt_mastery_percentage": bkt_mastery_pct,
                "predicted_next_success_prob": pred_next,
                "performance_trend": trend,
                "average_response_time": avg_time,
                "consecutive_correct": streak,
                "mastery_tier": tier,
                "tier_color": tier_color,
            }
            topic_mastery_list.append(topic_item)

        # 3-Signal Knowledge Gap Detection
        gap_service = KnowledgeGapService(self.db)
        diagnosed_gaps = gap_service.detect_knowledge_gaps(user_id) if user_id else []

        knowledge_gaps = []
        if diagnosed_gaps:
            for g in diagnosed_gaps:
                knowledge_gaps.append({
                    "topic": g["topic"],
                    "accuracy": g["historical_accuracy"],
                    "gap_severity": g["priority"],
                    "mastery_percentage": g["mastery_percentage"],
                    "performance_trend": g["performance_trend"],
                    "recommendation": g["reason"],
                })
        else:
            # Fallback for unauthenticated or first quiz
            for topic, stats in topic_aggregates.items():
                tot = stats["total"]
                corr = stats["correct"]
                acc = round((corr / tot) * 100, 1) if tot > 0 else 0.0
                if acc < 60.0:
                    knowledge_gaps.append({
                        "topic": topic,
                        "accuracy": acc,
                        "gap_severity": "High" if acc < 40.0 else "Moderate",
                        "recommendation": f"Review lecture notes and practice exercises for '{topic}'. Accuracy is currently {acc}%.",
                    })

        # Generate Personalized Learning Path Recommendations
        rec_service = RecommendationService(self.db)
        recommendations = rec_service.generate_recommendations(user_id, strategy="hybrid", limit=5) if user_id else []

        # Sort topics by accuracy ascending (weakest topics first)
        topic_mastery_list.sort(key=lambda x: x["accuracy_percentage"])
        knowledge_gaps.sort(key=lambda x: x["accuracy"])

        # Format recent attempts
        recent_attempts = []
        for a in attempts[:8]:
            quiz_title = a.quiz.title if a.quiz else "Quiz"
            recent_attempts.append({
                "attempt_id": a.id,
                "quiz_id": a.quiz_id,
                "quiz_title": quiz_title,
                "score": a.score,
                "total_questions": a.total_questions,
                "percentage": a.percentage,
                "created_at": a.created_at.strftime("%b %d, %H:%M") if a.created_at else None,
            })

        return {
            "total_quizzes_taken": total_quizzes_taken,
            "total_questions_attempted": total_questions_attempted,
            "average_score_percentage": average_score_percentage,
            "topic_mastery": topic_mastery_list,
            "knowledge_gaps": knowledge_gaps,
            "recommendations": recommendations,
            "recent_attempts": recent_attempts,
        }
