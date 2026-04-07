import pandas as pd
from neo4j import GraphDatabase
from dotenv import load_dotenv
import os

load_dotenv()

driver = GraphDatabase.driver(
    os.getenv("NEO4J_URI"),
    auth=(os.getenv("NEO4J_USER"), os.getenv("NEO4J_PASS"))
)

# ── Load scored dataset ───────────────────────────────────────────────────
scored = pd.read_csv("data/scored.csv")

# Aggregate to account level — take max fraud score per account
account_scores = scored.groupby('src_account').agg(
    fraud_score=('fraud_score', 'max'),
    decision=('decision', lambda x: x.value_counts().index[0])
).reset_index()

account_scores = account_scores.rename(
    columns={'src_account': 'account_id'}
)

print(f"Accounts to score: {len(account_scores)}")
print(f"\nDecision breakdown:")
print(account_scores['decision'].value_counts())

# ── Write scores back to Neo4j ────────────────────────────────────────────
records = account_scores.to_dict('records')

BATCH_SIZE = 500

with driver.session() as session:
    for i in range(0, len(records), BATCH_SIZE):
        batch = records[i:i + BATCH_SIZE]
        session.run("""
            UNWIND $batch AS row
            MATCH (a:Account {id: row.account_id})
            SET a.fraud_score = row.fraud_score,
                a.decision    = row.decision,
                a.scored_at   = datetime()
        """, batch=batch)

    print(f"\nScores written to Neo4j")

    # ── Verify ────────────────────────────────────────────────────────────
    result = session.run("""
        MATCH (a:Account)
        WHERE a.fraud_score IS NOT NULL
        RETURN
            count(a)                    AS scored_accounts,
            avg(a.fraud_score)          AS avg_score,
            max(a.fraud_score)          AS max_score,
            min(a.fraud_score)          AS min_score
    """)
    row = result.single()
    print(f"\n--- Verification ---")
    print(f"Scored accounts: {row['scored_accounts']}")
    print(f"Avg score:       {row['avg_score']:.4f}")
    print(f"Max score:       {row['max_score']:.4f}")
    print(f"Min score:       {row['min_score']:.4f}")

    # Decision breakdown from Neo4j
    result = session.run("""
        MATCH (a:Account)
        WHERE a.decision IS NOT NULL
        RETURN a.decision AS decision, count(a) AS count
        ORDER BY count DESC
    """)
    print(f"\n--- Decision Breakdown in Neo4j ---")
    for record in result:
        print(f"{record['decision']}: {record['count']}")

driver.close()