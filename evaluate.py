"""Measures the scorer on SYNTHETIC data. Not real-world accuracy."""
import numpy as np
from app.scoring import normal_data, score

r = np.random.default_rng(7)
normal = normal_data(950, seed=7)
fraud = np.column_stack([r.uniform(1.5, 8, 50), r.integers(0, 7, 50),
                         r.random(50) < 0.6, r.random(50) < 0.5]).astype(float)
flag = lambda rows: sum(score(a, int(b), bool(c), bool(d))[1] != "APPROVE" for a, b, c, d in rows)
tp, fp = flag(fraud), flag(normal)
print(f"recall={tp/len(fraud):.2f} precision={tp/(tp+fp):.2f} false_positives={fp}/{len(normal)}")
