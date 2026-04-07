import pandas as pd
from neo4j import GraphDatabase
from dotenv import load_dotenv
import os

load_dotenv()

driver = GraphDatabase.driver(
    os.getenv("NEO4J_URI"),
    auth=(os.getenv("NEO4J_USER"), os.getenv("NEO4J_PASS"))
)

query = """
MATCH (a:Account)

// Fraud neighbors within 2 hops
OPTIONAL MATCH (a)-[*1..2]-(fn:Account {fraud_flag: 1})

// Shared devices with fraud accounts
OPTIONAL MATCH (a)-[:USES_DEVICE]->(d)
             <-[:USES_DEVICE]-(fa:Account {fraud_flag: 1})

// Community peers
OPTIONAL MATCH (peer:Account)
WHERE peer.community_id = a.community_id
  AND peer.id <> a.id

RETURN
    a.id                         AS account_id,
    a.fraud_flag                 AS label,
    a.pagerank_score             AS pagerank_score,
    a.component_id               AS component_id,
    a.community_id               AS community_id,
    count(DISTINCT fn)           AS fraud_neighbors_2hop,
    count(DISTINCT fa)           AS shared_device_fraud_accounts,
    count(DISTINCT d)            AS total_shared_devices,
    avg(coalesce(peer.pagerank_score, 0)) AS community_avg_pagerank
"""

with driver.session() as session:
    result = session.run(query)
    graph_features = pd.DataFrame([r.data() for r in result])

graph_features.to_csv("data/graph_features.csv", index=False)

print(f"Shape:          {graph_features.shape}")
print(f"Columns:        {list(graph_features.columns)}")
print(f"\nFraud accounts: {graph_features['label'].sum()}")
print(f"Clean accounts: {(graph_features['label'] == 0).sum()}")
print(f"\nSample fraud account features:")
print(graph_features[graph_features['label'] == 1].head(3).to_string())