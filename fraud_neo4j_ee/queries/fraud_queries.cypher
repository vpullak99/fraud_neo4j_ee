// ── 1. Real-time account risk lookup ─────────────────────────────────────
// Run this when a new transaction arrives
// Returns everything needed for a block/review/allow decision

MATCH (a:Account {id: $account_id})
OPTIONAL MATCH path = shortestPath(
    (a)-[*..4]-(fraud:Account {fraud_flag: 1})
)
WHERE a <> fraud
RETURN
    a.id                AS account_id,
    a.fraud_score       AS fraud_score,
    a.decision          AS decision,
    a.pagerank_score    AS centrality,
    a.community_id      AS community,
    a.component_id      AS component,
    CASE WHEN path IS NULL
         THEN -1
         ELSE length(path)
    END                 AS hops_to_known_fraud

// ── 2. Find fraud rings via shared devices ────────────────────────────────
// Accounts that share a device with a known fraud account

MATCH (a:Account)-[:USES_DEVICE]->(d:Device)
    <-[:USES_DEVICE]-(fraud:Account {fraud_flag: 1})
WHERE a.fraud_flag = 0
RETURN
    a.id            AS suspicious_account,
    a.fraud_score   AS model_score,
    d.id            AS shared_device,
    fraud.id        AS known_fraud_account
ORDER BY a.fraud_score DESC
LIMIT 20

// ── 3. High risk community members ───────────────────────────────────────
// Find accounts in the same community as high scoring accounts

MATCH (a:Account)
WHERE a.fraud_score > 0.7
WITH a.community_id AS risky_community
MATCH (peer:Account)
WHERE peer.community_id = risky_community
  AND peer.fraud_score < 0.3
RETURN
    peer.id          AS account_id,
    peer.fraud_score AS current_score,
    risky_community  AS community
ORDER BY peer.fraud_score DESC
LIMIT 20

// ── 4. Top mule account candidates ───────────────────────────────────────
// High pagerank + not yet flagged = potential mule

MATCH (a:Account)
WHERE a.fraud_flag    = 0
  AND a.pagerank_score > 1.0
  AND a.fraud_score   > 0.5
RETURN
    a.id             AS account_id,
    a.pagerank_score AS centrality,
    a.fraud_score    AS model_score,
    a.decision       AS decision
ORDER BY a.pagerank_score DESC
LIMIT 20

// ── 5. Money flow tracing ─────────────────────────────────────────────────
// Trace fund flow from a suspicious account outward

MATCH path = (a:Account {id: $account_id})
             -[:TRANSFERRED_TO*1..3]->
             (downstream:Account)
WHERE downstream.fraud_score > 0.5
RETURN
    a.id              AS source,
    downstream.id     AS destination,
    downstream.fraud_score AS dst_score,
    length(path)      AS hops
ORDER BY hops, dst_score DESC
LIMIT 20

// ── 6. Largest fraud rings ────────────────────────────────────────────────
// Find the biggest connected components — likely fraud rings

MATCH (a:Account)
WITH a.component_id AS component,
     count(a)       AS size,
     avg(a.fraud_score) AS avg_risk
WHERE size > 3
RETURN
    component,
    size,
    avg_risk
ORDER BY avg_risk DESC
LIMIT 10