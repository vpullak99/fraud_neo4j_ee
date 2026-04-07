import pandas as pd
import numpy as np
from faker import Faker
import random

fake = Faker()
random.seed(42)
np.random.seed(42)

N_ACCOUNTS     = 1000
N_TRANSACTIONS = 8000
FRAUD_RATE     = 0.05
RING_SIZE      = 3
N_RINGS        = 15

# ── Accounts ────────────────────────────────────────────────────────────
accounts = []
fraud_account_ids = set()

for i in range(N_ACCOUNTS):
    account_id = f"ACC_{i:04d}"
    is_fraud = i < int(N_ACCOUNTS * FRAUD_RATE)
    if is_fraud:
        fraud_account_ids.add(account_id)
    accounts.append({
        "account_id":   account_id,
        "name":         fake.name(),
        "email":        fake.email(),
        "opened_date":  str(fake.date_between("-3y", "-6m")),
        "account_type": random.choice(["checking", "savings", "credit"]),
        "fraud_flag":   int(is_fraud)
    })

accounts_df = pd.DataFrame(accounts)

# ── Fraud rings — shared devices ─────────────────────────────────────────
fraud_ids = list(fraud_account_ids)
device_memberships = []

for ring_idx in range(N_RINGS):
    shared_device = f"DEV_SHARED_{ring_idx:03d}"
    ring_members = random.sample(fraud_ids, min(RING_SIZE, len(fraud_ids)))
    for acc in ring_members:
        device_memberships.append({
            "account_id": acc,
            "device_id":  shared_device
        })

legit_ids = [a["account_id"] for a in accounts
             if a["account_id"] not in fraud_account_ids]
for acc in legit_ids:
    device_memberships.append({
        "account_id": acc,
        "device_id":  f"DEV_{fake.uuid4()[:8].upper()}"
    })

devices_df = pd.DataFrame(device_memberships)

# ── Transactions ─────────────────────────────────────────────────────────
all_ids = [a["account_id"] for a in accounts]
transactions = []

for i in range(N_TRANSACTIONS):
    src = random.choice(all_ids)
    dst = random.choice(all_ids)
    if src == dst:
        continue

    is_fraud_txn = (src in fraud_account_ids or
                    dst in fraud_account_ids)

    transactions.append({
        "txn_id":       f"TXN_{i:06d}",
        "src_account":  src,
        "dst_account":  dst,
        "amount":       round(
            random.uniform(5000, 50000) if is_fraud_txn
            else random.uniform(10, 5000), 2
        ),
        "timestamp":    str(fake.date_time_between("-6m", "now")),
        "channel":      random.choice(["online", "mobile", "ATM", "branch"]),
        "merchant_code": fake.bothify("MCC_####"),
        "fraud_flag":   int(is_fraud_txn)
    })

txn_df = pd.DataFrame(transactions)

# ── Save ─────────────────────────────────────────────────────────────────
accounts_df.to_csv("data/accounts.csv", index=False)
txn_df.to_csv("data/transactions.csv", index=False)
devices_df.to_csv("data/devices.csv", index=False)

print(f"Accounts:     {len(accounts_df)}")
print(f"Transactions: {len(txn_df)}")
print(f"Devices:      {len(devices_df)}")
print(f"Fraud rate:   {txn_df.fraud_flag.mean():.2%}")