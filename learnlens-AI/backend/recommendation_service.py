"""
LearnLens AI - Personalized Learning Recommendation Engine
Implements:
1. Multi-candidate generation (Review, Practice Quiz, Page Reading, Prerequisite Exploration)
2. Prerequisite dependency graph for computer science & engineering curricula
3. Hybrid multi-signal scoring:
   Score(t) = 0.35 * (1 - M_t) + 0.25 * W_t + 0.20 * D_t + 0.20 * P_t
4. Tri-model comparative evaluation (Static Baseline vs Pure BKT vs Hybrid)
"""

from typing import List, Dict, Any, Optional, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import desc

from database import LearnerTopicMastery, LearningResource, DocumentChunk, RecommendationItem
from knowledge_gap_service import KnowledgeGapService


# Academic Curriculum Prerequisite DAG
PREREQUISITE_MAP = {
    "Dynamic Programming": ["Recursion", "Divide and Conquer"],
    "Divide and Conquer": ["Recursion"],
    "Depth-First Search": ["Graph Traversals", "Recursion"],
    "Breadth-First Search": ["Graph Traversals"],
    "Graph Traversals": ["Trees and Graphs Basics"],
    "Hash Tables and Collision Resolution": ["Arrays and Linked Lists"],
    "Virtual Memory and Paging": ["Operating Systems Foundations"],
    "ACID Transactions": ["Database Systems"],
}


class RecommendationService:
    def __init__(self, db: Session):
        self.db = db
        self.gap_service = KnowledgeGapService(db)

    def _get_page_reference_for_topic(self, user_id: int, topic: str) -> Tuple[Optional[int], Optional[int], Optional[int]]:
        """
        Queries DocumentChunk to locate the textbook and page range covering this topic.
        """
        # Look for chunks mentioning the topic keywords
        keywords = topic.lower().split()
        first_kw = keywords[0] if keywords else topic.lower()

        chunk = self.db.query(DocumentChunk).join(LearningResource).filter(
            LearningResource.user_id == user_id,
            DocumentChunk.chunk_text.ilike(f"%{first_kw}%")
        ).order_by(DocumentChunk.page_number).first()

        if chunk:
            return chunk.resource_id, chunk.page_number, chunk.page_number + 1
        return None, None, None

    def compute_hybrid_score(
        self,
        mastery_prob: float,
        recent_acc: float,
        trend: str,
        prerequisite_priority: float,
    ) -> Dict[str, float]:
        """
        Computes hybrid ranking score:
        Score(t) = 0.35 * (1 - M_t) + 0.25 * W_t + 0.20 * D_t + 0.20 * P_t
        """
        m_component = max(0.0, min(1.0, 1.0 - mastery_prob))
        w_component = max(0.0, min(1.0, 1.0 - (recent_acc / 100.0)))

        if trend == "Declining":
            d_component = 1.0
        elif trend == "Stable":
            d_component = 0.40
        else:  # Improving
            d_component = 0.05

        p_component = max(0.0, min(1.0, prerequisite_priority))

        total_score = (
            0.35 * m_component +
            0.25 * w_component +
            0.20 * d_component +
            0.20 * p_component
        )

        return {
            "total_score": round(float(total_score), 4),
            "bkt_mastery_component": round(float(m_component), 4),
            "weakness_component": round(float(w_component), 4),
            "trend_component": round(float(d_component), 4),
            "prerequisite_component": round(float(p_component), 4),
        }

    def generate_recommendations(
        self,
        user_id: int,
        strategy: str = "hybrid",  # "hybrid" | "bkt_only" | "static_baseline"
        limit: int = 5,
        persist: bool = False,
    ) -> List[Dict[str, Any]]:
        """
        Generates and ranks personalized recommendations for the student.
        Supports 3 ranking strategies for comparative benchmark evaluation.
        """
        gaps = self.gap_service.detect_knowledge_gaps(user_id)
        if not gaps:
            # Fallback if no gaps recorded yet
            mastery_records = self.db.query(LearnerTopicMastery).filter(
                LearnerTopicMastery.user_id == user_id
            ).all()
            for m in mastery_records:
                gaps.append({
                    "topic": m.topic,
                    "priority": "Medium",
                    "mastery_probability": m.mastery_probability,
                    "recent_accuracy": m.recent_accuracy or 50.0,
                    "historical_accuracy": m.historical_accuracy or 50.0,
                    "performance_trend": m.performance_trend or "Stable",
                    "reason": "Routine concept maintenance.",
                })

        # Find which topics are prerequisites for other weak topics
        weak_topics = {g["topic"] for g in gaps}
        prereq_boosts = {}
        for weak in weak_topics:
            if weak in PREREQUISITE_MAP:
                for prereq in PREREQUISITE_MAP[weak]:
                    prereq_boosts[prereq] = prereq_boosts.get(prereq, 0.0) + 0.50

        candidates = []

        for g in gaps:
            topic = g["topic"]
            m_prob = g["mastery_probability"]
            rec_acc = g.get("recent_accuracy", 50.0)
            hist_acc = g.get("historical_accuracy", 50.0)
            trend = g.get("performance_trend", "Stable")
            p_boost = min(1.0, prereq_boosts.get(topic, 0.10))

            # Score using strategy
            if strategy == "static_baseline":
                # Static baseline: ranks strictly by (100 - historical_accuracy)
                score_dict = {
                    "total_score": round((100.0 - hist_acc) / 100.0, 4),
                    "bkt_mastery_component": 0.0,
                    "weakness_component": round((100.0 - hist_acc) / 100.0, 4),
                    "trend_component": 0.0,
                    "prerequisite_component": 0.0,
                }
            elif strategy == "bkt_only":
                # Pure BKT: ranks strictly by (1 - BKT_mastery)
                score_dict = {
                    "total_score": round(1.0 - m_prob, 4),
                    "bkt_mastery_component": round(1.0 - m_prob, 4),
                    "weakness_component": 0.0,
                    "trend_component": 0.0,
                    "prerequisite_component": 0.0,
                }
            else:
                # Hybrid multi-signal ranking
                score_dict = self.compute_hybrid_score(m_prob, rec_acc, trend, p_boost)

            # Determine recommendation type
            doc_id, page_start, page_end = self._get_page_reference_for_topic(user_id, topic)

            if m_prob < 0.40:
                rec_type = "read_pages" if page_start else "revise_topic"
                title = f"Review Foundations: {topic}"
                reason = f"Estimated mastery is critically low ({m_prob*100:.0f}%). " + (
                    f"Read pages {page_start}-{page_end} in your notes before testing again."
                    if page_start else "Study the core definitions and fundamentals."
                )
                priority = "High"
            elif trend == "Declining":
                rec_type = "practice_quiz"
                title = f"Targeted Diagnostic: {topic}"
                reason = f"Your accuracy dropped recently to {rec_acc:.0f}%. Take a short diagnostic quiz to isolate specific errors."
                priority = "High"
            else:
                rec_type = "practice_quiz"
                title = f"Strengthen Mastery: {topic}"
                reason = f"Your mastery is developing ({m_prob*100:.0f}%). An active recall quiz will help solidify long-term retention."
                priority = "Medium"

            candidates.append({
                "topic": topic,
                "recommendation_type": rec_type,
                "title": title,
                "reason": reason,
                "priority": priority,
                "ranking_score": score_dict["total_score"],
                "score_breakdown": score_dict,
                "target_document_id": doc_id,
                "target_page_start": page_start,
                "target_page_end": page_end,
                "mastery_percentage": round(m_prob * 100.0, 1),
                "performance_trend": trend,
            })

        # Rank candidates by total score descending
        candidates.sort(key=lambda c: c["ranking_score"], reverse=True)
        top_recommendations = candidates[:limit]

        # Optional persistence
        if persist:
            # Clear old recommendations for user
            self.db.query(RecommendationItem).filter(RecommendationItem.user_id == user_id).delete()
            for r in top_recommendations:
                rec_item = RecommendationItem(
                    user_id=user_id,
                    topic=r["topic"],
                    recommendation_type=r["recommendation_type"],
                    title=r["title"],
                    reason=r["reason"],
                    priority=r["priority"],
                    ranking_score=r["ranking_score"],
                    bkt_mastery_component=r["score_breakdown"]["bkt_mastery_component"],
                    weakness_component=r["score_breakdown"]["weakness_component"],
                    trend_component=r["score_breakdown"]["trend_component"],
                    prerequisite_component=r["score_breakdown"]["prerequisite_component"],
                    target_document_id=r["target_document_id"],
                    target_page_start=r["target_page_start"],
                    target_page_end=r["target_page_end"],
                )
                self.db.add(rec_item)
            self.db.commit()

        return top_recommendations
