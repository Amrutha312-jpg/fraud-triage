"""Explainable rules plus an Isolation Forest anomaly check."""
import numpy as np
from sklearn.ensemble import IsolationForest

def normal_data(n=2000, seed=42):
    r = np.random.default_rng(seed)
    # columns: amount / customer average, txns in last hour, new city, night
    return np.column_stack([r.lognormal(0, 0.35, n), r.poisson(0.3, n),
                            r.random(n) < 0.03, r.random(n) < 0.05]).astype(float)

model = IsolationForest(contamination=0.03, random_state=42).fit(normal_data())

def score(ratio, recent, new_city, night):
    points, reasons = 0, []
    for hit, p, why in [
        (ratio >= 3, 35, f"Amount is {ratio:.1f}x the customer's average"),
        (recent >= 3, 30, f"{recent} earlier payments in the last hour"),
        (new_city, 20, "City not seen before for this customer"),
        (night, 10, "Payment made between midnight and 5 am"),
    ]:
        if hit:
            points += p
            reasons.append(why)
    if model.predict([[ratio, recent, new_city, night]])[0] == -1:
        points += 20
        reasons.append("ML model marks this pattern as unusual")
    points = min(points, 100)
    decision = "BLOCK" if points >= 60 else "REVIEW" if points >= 30 else "APPROVE"
    return points, decision, reasons
