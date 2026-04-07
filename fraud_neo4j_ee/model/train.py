import pandas as pd
import numpy as np
from xgboost import XGBClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import (roc_auc_score,
                              average_precision_score,
                              classification_report)
import shap
import matplotlib.pyplot as plt
import pickle
import os

# ── Load Data ─────────────────────────────────────────────────────────────
txn_df   = pd.read_csv("data/transactions.csv")
graph_df = pd.read_csv("data/graph_features.csv")

# ── Transactional Feature Engineering ─────────────────────────────────────
txn_df['timestamp'] = pd.to_datetime(txn_df['timestamp'], format='ISO8601')
txn_df['hour']      = txn_df['timestamp'].dt.hour
txn_df['is_night']  = txn_df['hour'].between(0, 6).astype(int)
txn_df['is_weekend'] = txn_df['timestamp'].dt.dayofweek.ge(5).astype(int)
txn_df['channel_enc'] = txn_df['channel'].map(
    {'online': 0, 'mobile': 1, 'ATM': 2, 'branch': 3}
)

# Velocity features per account
txn_df = txn_df.sort_values(['src_account', 'timestamp'])
txn_df['txn_count_per_account'] = txn_df.groupby(
    'src_account')['txn_id'].transform('count')
txn_df['avg_amount_per_account'] = txn_df.groupby(
    'src_account')['amount'].transform('mean')
txn_df['amount_vs_avg'] = (
    txn_df['amount'] / txn_df['avg_amount_per_account']
)

# ── Merge Graph Features ───────────────────────────────────────────────────
full = txn_df.merge(
    graph_df,
    left_on='src_account',
    right_on='account_id',
    how='left'
)

# Fill nulls for accounts not in graph
graph_cols = [
    'pagerank_score',
    'fraud_neighbors_2hop',
    'shared_device_fraud_accounts',
    'total_shared_devices',
    'community_avg_pagerank'
]
full[graph_cols] = full[graph_cols].fillna(0)

# ── Feature Set ───────────────────────────────────────────────────────────
feature_cols = [
    # Transactional
    'amount',
    'hour',
    'is_night',
    'is_weekend',
    'channel_enc',
    'txn_count_per_account',
    'amount_vs_avg',
    # Graph-derived
    'pagerank_score',
    'fraud_neighbors_2hop',
    'shared_device_fraud_accounts',
    'total_shared_devices',
    'community_avg_pagerank'
]

X = full[feature_cols]
y = full['fraud_flag']

print(f"Dataset shape:  {X.shape}")
print(f"Fraud rate:     {y.mean():.2%}")

# ── Train / Test Split ────────────────────────────────────────────────────
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, stratify=y, random_state=42
)

# ── Class Imbalance Weight ────────────────────────────────────────────────
scale = (y_train == 0).sum() / (y_train == 1).sum()
print(f"scale_pos_weight: {scale:.2f}")

# ── Train XGBoost ─────────────────────────────────────────────────────────
model = XGBClassifier(
    n_estimators=300,
    max_depth=6,
    learning_rate=0.05,
    scale_pos_weight=scale,
    eval_metric='aucpr',
    random_state=42
)

model.fit(
    X_train, y_train,
    eval_set=[(X_test, y_test)],
    verbose=False
)

# ── Evaluate ──────────────────────────────────────────────────────────────
y_proba = model.predict_proba(X_test)[:, 1]
y_pred  = model.predict(X_test)

print(f"\n--- Model Evaluation ---")
print(f"ROC-AUC:  {roc_auc_score(y_test, y_proba):.4f}")
print(f"PR-AUC:   {average_precision_score(y_test, y_proba):.4f}")
print(f"\n{classification_report(y_test, y_pred)}")

# ── SHAP Feature Importance ───────────────────────────────────────────────
explainer  = shap.Explainer(model)
shap_values = explainer(X_test)

shap.plots.beeswarm(shap_values, show=False)
plt.tight_layout()
os.makedirs("data", exist_ok=True)
plt.savefig("data/shap_plot.png", dpi=150, bbox_inches='tight')
plt.close()
print("SHAP plot saved to data/shap_plot.png")

# ── Score Full Dataset ────────────────────────────────────────────────────
full['fraud_score'] = model.predict_proba(X)[:, 1]
full['decision']    = pd.cut(
    full['fraud_score'],
    bins=[0, 0.3, 0.7, 1.0],
    labels=['ALLOW', 'REVIEW', 'BLOCK']
)

full[['txn_id', 'src_account',
      'fraud_score', 'decision']].to_csv(
    "data/scored.csv", index=False
)
print("Scored dataset saved to data/scored.csv")

# ── Save Model ────────────────────────────────────────────────────────────
os.makedirs("model", exist_ok=True)
with open("model/fraud_model.pkl", "wb") as f:
    pickle.dump(model, f)
print("Model saved to model/fraud_model.pkl")