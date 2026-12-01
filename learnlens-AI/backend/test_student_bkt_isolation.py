"""
LearnLens AI - Student Data & BKT State Multi-Tenant Isolation Test Suite
Verifies requirement #5:
- Validates that each student's quiz attempts, learning events, BKT latent mastery states,
  and recommendation rankings are strictly isolated in the database with zero cross-tenant leakage.
"""

import sys
import os
import unittest
from datetime import datetime

sys.path.append(os.path.dirname(__file__))

from database import SessionLocal, User, LearningEvent, LearnerTopicMastery, RecommendationItem, Quiz, QuizAttempt
from bkt_service import BKTService
from knowledge_gap_service import KnowledgeGapService
from recommendation_service import RecommendationService


class TestStudentBKTIsolation(unittest.TestCase):
    def setUp(self):
        self.db = SessionLocal()
        # Create two distinct test students
        self.alpha_email = f"test_alpha_{int(datetime.utcnow().timestamp())}@learnlens.ai"
        self.beta_email = f"test_beta_{int(datetime.utcnow().timestamp())}@learnlens.ai"

        self.student_alpha = User(
            email=self.alpha_email,
            hashed_password="mock_password_hash",
            full_name="Student Alpha",
            is_active=True,
        )
        self.student_beta = User(
            email=self.beta_email,
            hashed_password="mock_password_hash",
            full_name="Student Beta",
            is_active=True,
        )

        self.db.add(self.student_alpha)
        self.db.add(self.student_beta)
        self.db.commit()
        self.db.refresh(self.student_alpha)
        self.db.refresh(self.student_beta)

        self.bkt_service = BKTService(self.db)
        self.gap_service = KnowledgeGapService(self.db)
        self.rec_service = RecommendationService(self.db)

    def tearDown(self):
        # Clean up test users (CASCADE will remove learning events and mastery records)
        self.db.query(LearningEvent).filter(
            LearningEvent.user_id.in_([self.student_alpha.id, self.student_beta.id])
        ).delete(synchronize_session=False)

        self.db.query(LearnerTopicMastery).filter(
            LearnerTopicMastery.user_id.in_([self.student_alpha.id, self.student_beta.id])
        ).delete(synchronize_session=False)

        self.db.query(RecommendationItem).filter(
            RecommendationItem.user_id.in_([self.student_alpha.id, self.student_beta.id])
        ).delete(synchronize_session=False)

        self.db.query(User).filter(
            User.id.in_([self.student_alpha.id, self.student_beta.id])
        ).delete(synchronize_session=False)

        self.db.commit()
        self.db.close()

    def test_01_learning_events_isolation(self):
        """Verify that learning events logged for Student Alpha never appear in Student Beta queries."""
        # Log 4 events for Alpha on Recursion
        for is_corr in [False, False, True, False]:
            ev = LearningEvent(
                user_id=self.student_alpha.id,
                topic="Recursion",
                is_correct=is_corr,
                difficulty="Medium",
                response_time_seconds=25.0,
            )
            self.db.add(ev)
        self.db.commit()

        # Query Alpha's events
        alpha_events = self.db.query(LearningEvent).filter(LearningEvent.user_id == self.student_alpha.id).all()
        self.assertEqual(len(alpha_events), 4)

        # Query Beta's events - MUST BE ZERO
        beta_events = self.db.query(LearningEvent).filter(LearningEvent.user_id == self.student_beta.id).all()
        self.assertEqual(len(beta_events), 0, "Security Violation: Student Alpha events leaked to Student Beta!")

    def test_02_bkt_mastery_state_isolation(self):
        """Verify that sequential BKT Bayesian updates for Alpha do not mutate Beta's cognitive state."""
        topic = "Dynamic Programming"

        # Student Alpha answers incorrectly twice
        self.bkt_service.update_student_mastery_online(
            user_id=self.student_alpha.id,
            topic=topic,
            is_correct=False,
            response_time_seconds=30.0,
        )
        self.bkt_service.update_student_mastery_online(
            user_id=self.student_alpha.id,
            topic=topic,
            is_correct=False,
            response_time_seconds=35.0,
        )

        # Student Beta answers correctly twice
        self.bkt_service.update_student_mastery_online(
            user_id=self.student_beta.id,
            topic=topic,
            is_correct=True,
            response_time_seconds=18.0,
        )
        self.bkt_service.update_student_mastery_online(
            user_id=self.student_beta.id,
            topic=topic,
            is_correct=True,
            response_time_seconds=20.0,
        )

        # Fetch records
        alpha_mastery = self.db.query(LearnerTopicMastery).filter(
            LearnerTopicMastery.user_id == self.student_alpha.id,
            LearnerTopicMastery.topic == topic,
        ).first()

        beta_mastery = self.db.query(LearnerTopicMastery).filter(
            LearnerTopicMastery.user_id == self.student_beta.id,
            LearnerTopicMastery.topic == topic,
        ).first()

        self.assertIsNotNone(alpha_mastery)
        self.assertIsNotNone(beta_mastery)

        # Verify Alpha has low mastery and 0% accuracy
        self.assertLess(alpha_mastery.mastery_probability, 0.25)
        self.assertEqual(alpha_mastery.total_correct, 0)
        self.assertEqual(alpha_mastery.total_attempts, 2)

        # Verify Beta has high mastery and 100% accuracy
        self.assertGreater(beta_mastery.mastery_probability, 0.70)
        self.assertEqual(beta_mastery.total_correct, 2)
        self.assertEqual(beta_mastery.total_attempts, 2)

        # Verify strict independence: Alpha's score != Beta's score
        self.assertNotEqual(alpha_mastery.mastery_probability, beta_mastery.mastery_probability)
        print(f"Alpha P(L): {alpha_mastery.mastery_probability:.3f} | Beta P(L): {beta_mastery.mastery_probability:.3f} -> ISOLATED")

    def test_03_knowledge_gap_and_recommendation_isolation(self):
        """Verify that AI-diagnosed knowledge gaps and recommendations are completely personalized and isolated."""
        # Alpha fails Recursion
        self.bkt_service.update_student_mastery_online(
            user_id=self.student_alpha.id,
            topic="Recursion",
            is_correct=False,
        )

        # Beta masters Recursion
        self.bkt_service.update_student_mastery_online(
            user_id=self.student_beta.id,
            topic="Recursion",
            is_correct=True,
        )
        self.bkt_service.update_student_mastery_online(
            user_id=self.student_beta.id,
            topic="Recursion",
            is_correct=True,
        )

        # Beta instead struggles with Hash Tables
        self.bkt_service.update_student_mastery_online(
            user_id=self.student_beta.id,
            topic="Hash Tables",
            is_correct=False,
        )

        alpha_gaps = self.gap_service.detect_knowledge_gaps(self.student_alpha.id)
        beta_gaps = self.gap_service.detect_knowledge_gaps(self.student_beta.id)

        alpha_gap_topics = [g["topic"] for g in alpha_gaps]
        beta_gap_topics = [g["topic"] for g in beta_gaps]

        self.assertIn("Recursion", alpha_gap_topics)
        self.assertNotIn("Recursion", beta_gap_topics)
        self.assertIn("Hash Tables", beta_gap_topics)

        # Generate recommendations for both
        alpha_recs = self.rec_service.generate_recommendations(self.student_alpha.id)
        beta_recs = self.rec_service.generate_recommendations(self.student_beta.id)

        alpha_rec_topics = [r["topic"] for r in alpha_recs]
        beta_rec_topics = [r["topic"] for r in beta_recs]

        # Ensure top recommendation is different and strictly matches each student's specific gap
        self.assertEqual(alpha_rec_topics[0], "Recursion")
        self.assertEqual(beta_rec_topics[0], "Hash Tables")
        print(f"Alpha Top Recommendation: {alpha_rec_topics[0]} | Beta Top Recommendation: {beta_rec_topics[0]} -> ISOLATED")


if __name__ == "__main__":
    unittest.main()
