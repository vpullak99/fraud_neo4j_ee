# score_transaction.py
import pickle
import pandas as pd
import argparse
from neo4j import GraphDatabase
from dotenv import load_dotenv
from datetime import datetime
import os

load_dotenv()

# ── Load model ────────────────────────────────────────────────────────────
with open("model/fraud_model.pkl", "rb") as f:
    model = pickle.load(f)

# ── Neo4j connection ──────────────────────────────────────────────────────
driver = GraphDatabase.driver(
    os.getenv("NEO4J_URI"),
    auth=(os.getenv("NEO4J_USER"), os.getenv("NEO4J_PASS"))
)

# ── Pull graph features ───────────────────────────────────────────────────
def get_graph_features(account_id: str) -> dict:
    with driver.session() as session:
        result = session.run("""
            MATCH (a:Account {id: $account_id})
            OPTIONAL MATCH path = shortestPath(
                (a)-[*..4]-(fraud:Account {fraud_flag: 1})
            )
            WHERE a <> fraud
            OPTIONAL MATCH (a)-[:USES_DEVICE]->(d)
                         <-[:USES_DEVICE]-(fa:Account {fraud_flag: 1})
            OPTIONAL MATCH (peer:Account)
            WHERE peer.community_id = a.community_id
              AND peer.id <> a.id
            RETURN
                a.pagerank_score                      AS pagerank_score,
                a.community_id                        AS community_id,
                a.fraud_score                         AS stored_score,
                count(DISTINCT fa)                    AS shared_device_fraud_accounts,
                count(DISTINCT d)                     AS total_shared_devices,
                avg(coalesce(peer.pagerank_score, 0)) AS community_avg_pagerank,
                CASE WHEN path IS NULL
                     THEN -1
                     ELSE length(path)
                END                                   AS hops_to_fraud
        """, account_id=account_id)

        row = result.single()
        if row is None:
            return None
        return dict(row)

# ── Build feature vector ──────────────────────────────────────────────────
def build_features(amount, channel, timestamp, graph) -> pd.DataFrame:
    ts          = datetime.fromisoformat(timestamp)
    hour        = ts.hour
    channel_map = {'online': 0, 'mobile': 1, 'ATM': 2, 'branch': 3}

    return pd.DataFrame([{
        'amount':                       amount,
        'hour':                         hour,
        'is_night':                     int(0 <= hour <= 6),
        'is_weekend':                   int(ts.weekday() >= 5),
        'channel_enc':                  channel_map.get(channel, 0),
        'txn_count_per_account':        1,
        'amount_vs_avg':                1.0,
        'pagerank_score':               graph.get('pagerank_score') or 0,
        'fraud_neighbors_2hop':         graph.get('shared_device_fraud_accounts') or 0,
        'shared_device_fraud_accounts': graph.get('shared_device_fraud_accounts') or 0,
        'total_shared_devices':         graph.get('total_shared_devices') or 0,
        'community_avg_pagerank':       graph.get('community_avg_pagerank') or 0,
    }])

# ── Score ─────────────────────────────────────────────────────────────────
def score(account_id, amount, channel, timestamp):
    print(f"\n{'='*50}")
    print(f"  FRAUD SCORING ENGINE")
    print(f"{'='*50}")
    print(f"  Account:   {account_id}")
    print(f"  Amount:    ${amount:,.2f}")
    print(f"  Channel:   {channel}")
    print(f"  Timestamp: {timestamp}")
    print(f"{'='*50}\n")

    # 1. Graph features from Neo4j
    print("[ 1/3 ] Pulling graph features from Neo4j...")
    graph = get_graph_features(account_id)

    if graph is None:
        print(f"  ERROR: Account {account_id} not found in graph.")
        print(f"  Only existing accounts are supported.")
        driver.close()
        return

    print(f"        Pagerank score:      {graph.get('pagerank_score'):.4f}")
    print(f"        Hops to fraud:       {graph.get('hops_to_fraud')}")
    print(f"        Shared device fraud: {graph.get('shared_device_fraud_accounts')}")
    print(f"        Community avg rank:  {graph.get('community_avg_pagerank'):.4f}")

    # 2. Build features + score with XGBoost
    print("\n[ 2/3 ] Scoring with XGBoost...")
    X           = build_features(amount, channel, timestamp, graph)
    fraud_score = float(model.predict_proba(X)[0][1])

    # 3. Blend with stored score
    stored_score = graph.get('stored_score') or fraud_score
    final_score  = round(0.7 * fraud_score + 0.3 * stored_score, 4)

    # 4. Decision
    if final_score > 0.7:
        decision = "BLOCK"
    elif final_score > 0.3:
        decision = "REVIEW"
    else:
        decision = "ALLOW"

    # 5. Print result
    print(f"\n[ 3/3 ] Decision\n")
    print(f"        XGBoost score:  {fraud_score:.4f}")
    print(f"        Stored score:   {stored_score:.4f}")
    print(f"        Final score:    {final_score:.4f}")
    print(f"\n{'='*50}")
    print(f"  DECISION: {decision}")
    print(f"{'='*50}\n")

    driver.close()

# ── CLI ───────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Real-time fraud scoring — Neo4j + XGBoost"
    )
    parser.add_argument("--account",   required=True,
                        help="Account ID e.g. ACC_0100")
    parser.add_argument("--amount",    required=True,  type=float,
                        help="Transaction amount")
    parser.add_argument("--channel",   required=True,
                        help="online | mobile | ATM | branch")
    parser.add_argument("--timestamp", required=False,
                        default=datetime.now().isoformat(),
                        help="ISO timestamp e.g. 2024-03-01T14:23:00")

    args = parser.parse_args()
    score(args.account, args.amount, args.channel, args.timestamp)