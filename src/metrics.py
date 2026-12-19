"""Model metrics with study-level bootstrap CIs (brief section 4, step 4)."""
import numpy as np
from scipy.optimize import minimize_scalar
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, roc_curve


def sigmoid(x):
    return 1 / (1 + np.exp(-x))


def fit_temperature(logits, y):
    """One scalar T that minimises log loss of sigmoid(logit / T). Never changes the ranking."""
    def nll(log_t):
        p = np.clip(sigmoid(logits / np.exp(log_t)), 1e-7, 1 - 1e-7)
        return -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))
    return float(np.exp(minimize_scalar(nll, bounds=(-4, 4), method="bounded").x))


def fit_platt(logits, y):
    """Platt scaling: p = sigmoid(a * logit + b), fitted by log loss. a > 0 keeps the ranking unchanged."""
    m = LogisticRegression(C=1e6, max_iter=1000).fit(np.asarray(logits).reshape(-1, 1), y)
    return float(m.coef_[0, 0]), float(m.intercept_[0])


def apply_platt(logits, ab):
    return sigmoid(ab[0] * np.asarray(logits) + ab[1])


def sens_at_spec(y, p, spec=0.90):
    """Sensitivity at the threshold where specificity first reaches `spec`."""
    fpr, tpr, _ = roc_curve(y, p)
    ok = fpr <= 1 - spec
    return float(tpr[ok].max()) if ok.any() else 0.0


def ece(y, p, bins=10):
    """Expected calibration error with equal-width bins: average gap between confidence and frequency."""
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1]), 0, bins - 1)
    total = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            total += m.mean() * abs(p[m].mean() - y[m].mean())
    return float(total)


def slope_intercept(y, p):
    """Calibration slope and intercept: logistic regression of the outcome on the logit of p. Ideal is 1 and 0."""
    lp = np.log(np.clip(p, 1e-7, 1 - 1e-7) / np.clip(1 - p, 1e-7, 1))
    m = LogisticRegression(C=1e6, max_iter=1000).fit(lp.reshape(-1, 1), y)
    return float(m.coef_[0, 0]), float(m.intercept_[0])


def all_metrics(y, p):
    slope, intercept = slope_intercept(y, p)
    return {"auc": float(roc_auc_score(y, p)), "sens_at_90spec": sens_at_spec(y, p), "ece": ece(y, p),
            "brier": float(np.mean((p - y) ** 2)), "slope": slope, "intercept": intercept}


def bootstrap(y, p, n_boot=2000, seed=42):
    """Point estimates and 95% CIs, resampling studies."""
    y, p = np.asarray(y), np.asarray(p)
    rng = np.random.default_rng(seed)
    point = all_metrics(y, p)
    draws = []
    while len(draws) < n_boot:
        i = rng.integers(0, len(y), len(y))
        if 0 < y[i].sum() < len(y):
            draws.append(all_metrics(y[i], p[i]))
    out = {}
    for k, v in point.items():
        vals = np.array([d[k] for d in draws])
        out[k] = (v, float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5)))
    return out
