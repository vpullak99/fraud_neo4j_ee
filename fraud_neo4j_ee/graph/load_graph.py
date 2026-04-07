import pandas as pd
from neo4j import GraphDatabase
from dotenv import load_dotenv
import os

load_dotenv()

driver = GraphDatabase.driver(
    os.getenv("NEO4J_URI"),
    auth=(os.getenv("NEO4J_USER"), os.getenv("NEO4J_PASS"))
)

accounts_df = pd.read_csv("data/accounts.csv")
txn_df      = pd.read_csv("data/transactions.csv")
devices_df  = pd.read_csv("data/devices.csv")

BATCH_SIZE = 500

def batch_write(session, query, records):
    for i in range(0, len(records), BATCH_SIZE):
        batch = records[i:i + BATCH_SIZE]
        session.run(query, batch=batch)

with driver.session() as session:

    # Constraints
    session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (a:Account) REQUIRE a.id IS UNIQUE")
    session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (d:Device) REQUIRE d.id IS UNIQUE")
    print("Constraints created")

    # Account nodes
    batch_write(session, """
        UNWIND $batch AS row
        MERGE (a:Account {id: row.account_id})
        SET a.name         = row.name,
            a.account_type = row.account_type,
            a.opened_date  = row.opened_date,
            a.fraud_flag   = row.fraud_flag
    """, accounts_df.to_dict("records"))
    print(f"Loaded {len(accounts_df)} account nodes")

    # Device nodes + relationships
    batch_write(session, """
        UNWIND $batch AS row
        MERGE (d:Device {id: row.device_id})
        WITH d, row
        MATCH (a:Account {id: row.account_id})
        MERGE (a)-[:USES_DEVICE]->(d)
    """, devices_df.to_dict("records"))
    print(f"Loaded {len(devices_df)} device nodes")

    # Transaction relationships
    batch_write(session, """
        UNWIND $batch AS row
        MATCH (src:Account {id: row.src_account})
        MATCH (dst:Account {id: row.dst_account})
        MERGE (src)-[t:TRANSFERRED_TO {id: row.txn_id}]->(dst)
        SET t.amount     = row.amount,
            t.timestamp  = row.timestamp,
            t.channel    = row.channel,
            t.fraud_flag = row.fraud_flag
    """, txn_df.to_dict("records"))
    print(f"Loaded {len(txn_df)} transactions")

print("Graph loaded successfully")
driver.close()