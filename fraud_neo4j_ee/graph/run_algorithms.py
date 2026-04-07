from neo4j import GraphDatabase
from dotenv import load_dotenv
import os

load_dotenv()

driver = GraphDatabase.driver(
    os.getenv("NEO4J_URI"),
    auth=(os.getenv("NEO4J_USER"), os.getenv("NEO4J_PASS"))
)

with driver.session() as session:

    # ── Drop existing projections if rerunning ────────────────────────
    for proj in ['accountOnlyGraph', 'deviceGraph']:
        try:
            session.run(f"CALL gds.graph.drop('{proj}')")
            print(f"Dropped existing projection: {proj}")
        except:
            pass

    # ── Projection 1 — Account only (PageRank + Louvain) ─────────────
    session.run("""
        CALL gds.graph.project(
            'accountOnlyGraph',
            ['Account'],
            { TRANSFERRED_TO: { orientation: 'NATURAL' } }
        )
    """)
    print("Projected accountOnlyGraph")

    # PageRank — identify hub/mule accounts
    session.run("""
        CALL gds.pageRank.write('accountOnlyGraph', {
            writeProperty:  'pagerank_score',
            maxIterations:  20,
            dampingFactor:  0.85
        })
    """)
    print("PageRank complete")

    # Louvain — dense community detection
    session.run("""
        CALL gds.louvain.write('accountOnlyGraph', {
            writeProperty: 'community_id'
        })
    """)
    print("Louvain complete")

    session.run("CALL gds.graph.drop('accountOnlyGraph')")
    print("Dropped accountOnlyGraph")

    # ── Projection 2 — Account + Device (WCC fraud rings) ────────────
    session.run("""
        CALL gds.graph.project(
            'deviceGraph',
            ['Account', 'Device'],
            { USES_DEVICE: { orientation: 'UNDIRECTED' } }
        )
    """)
    print("Projected deviceGraph")

    # WCC — find connected components (fraud rings)
    session.run("""
        CALL gds.wcc.write('deviceGraph', {
            writeProperty: 'component_id'
        })
    """)
    print("WCC complete")

    session.run("CALL gds.graph.drop('deviceGraph')")
    print("Dropped deviceGraph")

    # ── Verify results written to nodes ──────────────────────────────
    result = session.run("""
        MATCH (a:Account)
        RETURN
            count(a)                    AS total,
            count(a.pagerank_score)     AS has_pagerank,
            count(a.community_id)       AS has_community,
            count(a.component_id)       AS has_component
    """)
    row = result.single()
    print(f"\n--- Verification ---")
    print(f"Total accounts:       {row['total']}")
    print(f"Has pagerank_score:   {row['has_pagerank']}")
    print(f"Has community_id:     {row['has_community']}")
    print(f"Has component_id:     {row['has_component']}")

print("\nAlgorithms complete")
driver.close()