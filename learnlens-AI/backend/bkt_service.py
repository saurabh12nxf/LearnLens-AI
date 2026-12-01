"""
LearnLens AI - BKT Service & Online Cognitive Tracking
Connects trained BKT parameters with real-time student learning events.
Updates latent knowledge probabilities P(L) sequentially as answers are submitted.
"""

from typing import List, Dict, Any, Optional
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import desc

from database import BKTParameter, LearnerTopicMastery, LearningEvent
from bkt_training import BKTEstimatorEM


DEFAULT_PRIORS = {
    "p_l0": 0.20,
    "p_t": 0.15,
    "p_g": 0.20,
    "p_s": 0.10,
}


class BKTService:
    def __init__(self, db: Session):
        self.db = db

    def get_topic_parameters(self, topic: str) -> Dict[str, float]:
        """
        Retrieves trained BKT parameters for a topic from database,
        or returns calibrated cognitive priors if not yet trained.
        """
        param_record = self.db.query(BKTParameter).filter(BKTParameter.topic == topic).first()
        if param_record:
            return {
                "p_l0": param_record.p_l0,
                "p_t": param_record.p_t,
                "p_g": param_record.p_g,
                "p_s": param_record.p_s,
            }
        return dict(DEFAULT_PRIORS)

    def train_and_persist_topic(self, topic: str, sequences: List[List[int]]) -> Dict[str, Any]:
        """
        Fits BKT parameters on response sequences using EM and commits to bkt_parameters table.
        """
        estimator = BKTEstimatorEM()
        res = estimator.fit(sequences)

        param_record = self.db.query(BKTParameter).filter(BKTParameter.topic == topic).first()
        if not param_record:
            param_record = BKTParameter(topic=topic)
            self.db.add(param_record)

        param_record.p_l0 = res["p_l0"]
        param_record.p_t = res["p_t"]
        param_record.p_g = res["p_g"]
        param_record.p_s = res["p_s"]
        param_record.training_sample_size = res["sample_size"]
        param_record.log_likelihood = res["log_likelihood"]
        self.db.commit()
        self.db.refresh(param_record)

        return {
            "topic": topic,
            "parameters": {
                "p_l0": param_record.p_l0,
                "p_t": param_record.p_t,
                "p_g": param_record.p_g,
                "p_s": param_record.p_s,
            },
            "training_sample_size": param_record.training_sample_size,
            "log_likelihood": param_record.log_likelihood,
            "converged": res["converged"],
            "iterations": res["iterations"],
        }

    def update_student_mastery_online(
        self,
        user_id: int,
        topic: str,
        is_correct: bool,
        response_time_seconds: float = 0.0,
    ) -> LearnerTopicMastery:
        """
        Executes online Bayesian update of P(L) after a single question answer.
        Updates running features: recent accuracy, trend, streaks, and response time.
        """
        params = self.get_topic_parameters(topic)
        p_t = params["p_t"]
        p_g = params["p_g"]
        p_s = params["p_s"]

        mastery_record = self.db.query(LearnerTopicMastery).filter(
            LearnerTopicMastery.user_id == user_id,
            LearnerTopicMastery.topic == topic,
        ).first()

        if not mastery_record:
            mastery_record = LearnerTopicMastery(
                user_id=user_id,
                topic=topic,
                mastery_probability=params["p_l0"],
                total_attempts=0,
                total_correct=0,
                recent_accuracy=0.0,
                historical_accuracy=0.0,
                performance_trend="Stable",
                trend_slope=0.0,
                average_response_time=0.0,
                consecutive_correct=0,
                consecutive_incorrect=0,
            )
            self.db.add(mastery_record)

        # 1. Bayesian Posterior Calculation
        prior_p_l = max(0.001, min(0.999, mastery_record.mastery_probability))
        if is_correct:
            num = prior_p_l * (1.0 - p_s)
            denom = num + ((1.0 - prior_p_l) * p_g)
        else:
            num = prior_p_l * p_s
            denom = num + ((1.0 - prior_p_l) * (1.0 - p_g))

        posterior_p_l = num / max(1e-9, denom)
        # 2. Knowledge Transition forward
        new_p_l = posterior_p_l + ((1.0 - posterior_p_l) * p_t)
        new_p_l = max(0.001, min(0.999, new_p_l))

        # 3. Running Feature Engineering
        prev_attempts = mastery_record.total_attempts
        mastery_record.total_attempts += 1
        if is_correct:
            mastery_record.total_correct += 1
            mastery_record.consecutive_correct += 1
            mastery_record.consecutive_incorrect = 0
        else:
            mastery_record.consecutive_incorrect += 1
            mastery_record.consecutive_correct = 0

        # Update running average response time
        if response_time_seconds > 0:
            old_avg = mastery_record.average_response_time or 0.0
            mastery_record.average_response_time = round(
                ((old_avg * prev_attempts) + response_time_seconds) / mastery_record.total_attempts, 1
            )

        # Historical accuracy
        mastery_record.historical_accuracy = round(
            (mastery_record.total_correct / mastery_record.total_attempts) * 100.0, 1
        )

        # Recent accuracy & trend (calculated from last 5 events for this user and topic)
        recent_events = self.db.query(LearningEvent).filter(
            LearningEvent.user_id == user_id,
            LearningEvent.topic == topic,
        ).order_by(desc(LearningEvent.timestamp)).limit(8).all()

        if recent_events:
            rec_bools = [e.is_correct for e in recent_events]
            mastery_record.recent_accuracy = round((sum(rec_bools) / len(rec_bools)) * 100.0, 1)

            # Trend determination (compare first half to second half)
            if len(rec_bools) >= 4:
                half = len(rec_bools) // 2
                recent_half = sum(rec_bools[:half]) / half
                older_half = sum(rec_bools[half:]) / (len(rec_bools) - half)
                diff = recent_half - older_half

                mastery_record.trend_slope = round(diff, 2)
                if diff > 0.15:
                    mastery_record.performance_trend = "Improving"
                elif diff < -0.15:
                    mastery_record.performance_trend = "Declining"
                else:
                    mastery_record.performance_trend = "Stable"
        else:
            mastery_record.recent_accuracy = 100.0 if is_correct else 0.0

        mastery_record.mastery_probability = round(float(new_p_l), 4)
        mastery_record.last_attempt_at = datetime.utcnow()

        self.db.commit()
        self.db.refresh(mastery_record)
        return mastery_record
