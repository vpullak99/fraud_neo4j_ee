from dotenv import load_dotenv
from neo4j import GraphDatabase
import os

load_dotenv()

driver = GraphDatabase.driver(
    os.getenv("NEO4J_URI"),
    auth=(os.getenv("NEO4J_USER"), os.getenv("NEO4J_PASS"))
)

with driver.session() as session:
    result = session.run("RETURN 'Connected!' AS message")
    print(result.single()["message"])

    # Also verify GDS
    gds = session.run("RETURN gds.version() AS version")
    print(f"GDS version: {gds.single()['version']}")

driver.close()