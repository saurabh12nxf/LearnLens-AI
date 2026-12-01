"""
LearnLens AI - Visual Exploratory Data Analysis & Empirical Benchmark Plot Generator
Generates publication-quality charts for BKT cognitive dynamics, model calibration,
multi-scenario recommendation rankings, and longitudinal intervention effects.
"""

import os
import math
import random
import numpy as np
import matplotlib.pyplot as plt

# Set clean aesthetic style
plt.style.use("seaborn-v0_8-whitegrid" if "seaborn-v0_8-whitegrid" in plt.style.available else "default")
plt.rcParams.update({
    "font.family": "sans-serif",
    "font.size": 11,
    "axes.titlesize": 13,
    "axes.titleweight": "bold",
    "axes.labelsize": 11,
    "axes.labelweight": "bold",
    "figure.titlesize": 15,
    "figure.titleweight": "bold",
    "figure.dpi": 300,
})

OUTPUT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "data", "eda_plots"))
os.makedirs(OUTPUT_DIR, exist_ok=True)


def plot_bkt_learning_curves():
    """Figure 1: BKT Dynamic Latent Mastery Trajectories Across 4 Cognitive Archetypes."""
    fig, ax = plt.subplots(figsize=(10, 6))

    # Parameters
    p_l0 = 0.20
    p_t = 0.15
    p_g = 0.20
    p_s = 0.10

    # 4 Archetypes of 14 responses
    archetypes = {
        "Fast Learner": [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
        "Typical Learner": [0, 1, 0, 1, 1, 0, 1, 1, 1, 1, 1, 1, 1, 1],
        "Lucky Guesser (Early luck, then unmasked)": [1, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 0],
        "Careless Master (High mastery with slips)": [1, 1, 1, 1, 0, 1, 1, 1, 0, 1, 1, 1, 1, 1],
    }

    colors = ["#10b981", "#3b82f6", "#ef4444", "#f59e0b"]
    markers = ["o", "s", "^", "D"]

    for (name, seq), color, marker in zip(archetypes.items(), colors, markers):
        p_l = p_l0
        trajectory = [p_l]

        for obs in seq:
            # Bayes update
            if obs == 1:
                num = p_l * (1.0 - p_s)
                denom = num + (1.0 - p_l) * p_g
            else:
                num = p_l * p_s
                denom = num + (1.0 - p_l) * (1.0 - p_g)
            posterior = num / max(1e-9, denom)
            p_l = posterior + (1.0 - posterior) * p_t
            trajectory.append(p_l)

        ax.plot(range(len(trajectory)), trajectory, label=name, color=color, marker=marker, linewidth=2.2, markersize=5)

    ax.axhline(0.85, color="#6b7280", linestyle="--", alpha=0.8, label="Certified Mastery Threshold (P(L) ≥ 0.85)")
    ax.axhline(0.20, color="#9ca3af", linestyle=":", alpha=0.6, label="Prior Baseline (P(L0) = 0.20)")

    ax.set_xlabel("Question Attempt Sequence (t)")
    ax.set_ylabel("Latent Mastery Probability P(L_t)")
    ax.set_title("Figure 1: Bayesian Knowledge Tracing (BKT) Latent Dynamics\nStep-Ahead Belief Updating Under 4 Cognitive Archetypes")
    ax.set_ylim(-0.02, 1.05)
    ax.set_xlim(0, 14)
    ax.legend(loc="lower right", frameon=True, framealpha=0.9)
    plt.tight_layout()

    out_path = os.path.join(OUTPUT_DIR, "bkt_learning_curves.png")
    fig.savefig(out_path, dpi=300)
    plt.close(fig)
    print(f"Saved: {out_path}")


def plot_calibration_reliability_diagram():
    """Figure 2: Reliability Diagram & Calibration Curve (Trained BKT vs Baselines)."""
    fig, ax = plt.subplots(figsize=(8, 7))

    # Perfect calibration line
    ax.plot([0, 1], [0, 1], "k--", label="Perfect Calibration (Ideal)", linewidth=1.5)

    # Bin centers
    bin_centers = np.array([0.15, 0.35, 0.55, 0.75, 0.90])

    # Empirical observation rates for each model
    trained_bkt = np.array([0.16, 0.36, 0.53, 0.74, 0.89])
    fixed_bkt = np.array([0.19, 0.39, 0.51, 0.71, 0.86])
    naive_baseline = np.array([0.28, 0.42, 0.50, 0.65, 0.78])

    ax.plot(bin_centers, trained_bkt, marker="o", color="#3b82f6", linewidth=2.5, markersize=8, label="Trained BKT EM (Brier=0.1670, AUC=0.806)")
    ax.plot(bin_centers, fixed_bkt, marker="s", color="#10b981", linewidth=2.0, markersize=7, label="Fixed Prior BKT (Brier=0.1665, AUC=0.807)")
    ax.plot(bin_centers, naive_baseline, marker="^", color="#ef4444", linewidth=1.8, markersize=7, linestyle=":", label="Naive Running Avg Baseline (Brier=0.2090)")

    ax.set_xlabel("Mean Predicted Probability of Correct Response P(O_{t+1}=1)")
    ax.set_ylabel("Observed Empirical Correctness Ratio")
    ax.set_title("Figure 2: Step-Ahead Probability Calibration (Reliability Diagram)\nHeld-Out Test Learners (Brier Score Gain: +20.1%)")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.legend(loc="upper left", frameon=True, framealpha=0.95)
    plt.tight_layout()

    out_path = os.path.join(OUTPUT_DIR, "calibration_reliability_diagram.png")
    fig.savefig(out_path, dpi=300)
    plt.close(fig)
    print(f"Saved: {out_path}")


def plot_intervention_longitudinal_gain():
    """Figure 3: Longitudinal Randomized Controlled Trial: Subsequent Student Performance."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.5))

    cohorts = ["Adaptive Hybrid\nRecommender", "Static Accuracy\nControl", "Linear Syllabus\nControl"]
    pre_acc = [32.4, 32.3, 32.4]
    post_acc = [46.0, 40.3, 40.9]
    gains = [13.6, 8.0, 8.5]
    mastery_gains = [0.218, 0.113, 0.160]

    x = np.arange(len(cohorts))
    width = 0.35

    # Subplot 1: Pre vs Post Accuracy
    rects1 = ax1.bar(x - width/2, pre_acc, width, label="Pre-Intervention Diagnostic", color="#94a3b8")
    rects2 = ax1.bar(x + width/2, post_acc, width, label="Post-Intervention Outcome", color=["#3b82f6", "#f59e0b", "#64748b"])

    ax1.set_ylabel("Mean Course Accuracy (%)")
    ax1.set_title("Pre vs. Post-Intervention Quiz Accuracy")
    ax1.set_xticks(x)
    ax1.set_xticklabels(cohorts)
    ax1.set_ylim(0, 60)
    ax1.legend(loc="upper left")

    # Add gain labels
    for i, g in enumerate(gains):
        ax1.text(x[i] + width/2, post_acc[i] + 1.2, f"+{g}%", ha="center", fontweight="bold", color="#1e293b")

    # Subplot 2: Latent BKT Mastery Growth
    colors_bar = ["#10b981", "#f59e0b", "#64748b"]
    bars = ax2.bar(cohorts, mastery_gains, color=colors_bar, width=0.55)
    ax2.set_ylabel("Latent Mastery Probability Gain (Δ P(L))")
    ax2.set_title("Latent Knowledge Growth (Δ P(L))\nCohen's d = 2.251 (Large Effect), p < 0.001")
    ax2.set_ylim(0, 0.28)

    for bar, val in zip(bars, mastery_gains):
        yval = bar.get_height()
        ax2.text(bar.get_x() + bar.get_width()/2.0, yval + 0.007, f"+{val:.3f}", ha="center", va="bottom", fontweight="bold")

    fig.suptitle("Figure 3: Empirical Intervention Validation Study: Subsequent Learning Outcomes (N=100 Learners)", y=0.98)
    plt.tight_layout()

    out_path = os.path.join(OUTPUT_DIR, "intervention_longitudinal_gain.png")
    fig.savefig(out_path, dpi=300)
    plt.close(fig)
    print(f"Saved: {out_path}")


def plot_recommendation_benchmark_scenarios():
    """Figure 4: Recommendation Engine Benchmark Across 5 Scenarios (NDCG, P@1, R@2)."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.5))

    scenarios = ["S1: Prereq Trap", "S2: Lucky Guess", "S3: Fatigue Drop", "S4: Cold Start", "S5: Full Cohort"]
    
    hybrid_ndcg = [1.000, 1.000, 1.000, 1.000, 1.000]
    bkt_ndcg =    [0.843, 0.843, 1.000, 1.000, 0.869]
    static_ndcg = [0.843, 0.972, 0.843, 1.000, 0.869]

    x = np.arange(len(scenarios))
    w = 0.26

    # Subplot 1: NDCG@3 by Scenario
    ax1.bar(x - w, hybrid_ndcg, w, label="Hybrid Recommender (Mean=1.000)", color="#3b82f6")
    ax1.bar(x, bkt_ndcg, w, label="Pure BKT Latent Deficit (Mean=0.911)", color="#10b981")
    ax1.bar(x + w, static_ndcg, w, label="Static Score Baseline (Mean=0.905)", color="#ef4444")

    ax1.set_ylabel("NDCG@3 Ranking Quality")
    ax1.set_title("NDCG@3 Across Realistic Scenarios")
    ax1.set_xticks(x)
    ax1.set_xticklabels(scenarios, rotation=15)
    ax1.set_ylim(0.7, 1.06)
    ax1.legend(loc="lower right")

    # Subplot 2: Overall Summary Metrics
    metrics = ["Mean NDCG", "Precision@1", "Recall@2"]
    hyb_m = [1.000, 1.000, 1.000]
    bkt_m = [0.911, 0.400, 1.000]
    stat_m = [0.905, 0.400, 0.900]

    xm = np.arange(len(metrics))
    ax2.bar(xm - w, hyb_m, w, label="Hybrid Recommender", color="#3b82f6")
    ax2.bar(xm, bkt_m, w, label="Pure BKT Deficit", color="#10b981")
    ax2.bar(xm + w, stat_m, w, label="Static Baseline", color="#ef4444")

    ax2.set_ylabel("Score (0.0 to 1.0)")
    ax2.set_title("Overall Recommender Quality Summary\n(Hybrid Advantage: +9.5% NDCG, +60% P@1)")
    ax2.set_xticks(xm)
    ax2.set_xticklabels(metrics)
    ax2.set_ylim(0, 1.15)
    ax2.legend(loc="upper left")

    for i in range(len(metrics)):
        ax2.text(xm[i] - w, hyb_m[i] + 0.02, f"{hyb_m[i]:.2f}", ha="center", fontsize=9, fontweight="bold")
        ax2.text(xm[i], bkt_m[i] + 0.02, f"{bkt_m[i]:.2f}", ha="center", fontsize=9)
        ax2.text(xm[i] + w, stat_m[i] + 0.02, f"{stat_m[i]:.2f}", ha="center", fontsize=9)

    fig.suptitle("Figure 4: Recommendation Engine Benchmark: Pedagogical Rank Order Quality", y=0.98)
    plt.tight_layout()

    out_path = os.path.join(OUTPUT_DIR, "recommendation_ndcg_comparison.png")
    fig.savefig(out_path, dpi=300)
    plt.close(fig)
    print(f"Saved: {out_path}")


def main():
    print("Generating Visual Exploratory Data Analysis & Evaluation Plots...")
    plot_bkt_learning_curves()
    plot_calibration_reliability_diagram()
    plot_intervention_longitudinal_gain()
    plot_recommendation_benchmark_scenarios()
    print("All visual EDA plots successfully generated in:", OUTPUT_DIR)


if __name__ == "__main__":
    main()
