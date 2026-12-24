
import os
import ssl
import json
import certifi

from pathlib import Path
from collections import defaultdict

from dotenv import load_dotenv
from neo4j import GraphDatabase


# STEP 1: Load environment variables

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(
    BASE_DIR / ".env",
    override=True,
    interpolate=False
)

uri = os.getenv("NEO4J_URI", "")
username = os.getenv("NEO4J_USERNAME")
password = os.getenv("NEO4J_PASSWORD")
database = os.getenv("NEO4J_DATABASE", "neo4j")

if not all([uri, username, password]):
    raise ValueError("Neo4j credentials missing")

if not uri.startswith("neo4j+s://"):
    raise ValueError("Expected Neo4j AuraDB URI")


# STEP 2: Configure secure SSL connection

ssl_context = ssl.create_default_context(
    cafile=certifi.where()
)

uri = uri.replace(
    "neo4j+s://",
    "neo4j://",
    1
)


# STEP 3: Load prepared graph

with open(
    BASE_DIR / "graph_data.json",
    "r",
    encoding="utf-8"
) as file:

    graph_data = json.load(file)

nodes = graph_data["nodes"]
relationships = graph_data["relationships"]

DATASET = "tn_government_schemes"


# STEP 4: Define allowed graph schema

relationship_mapping = {
    "Department": "ADMINISTERED_BY",
    "Sponsor": "SPONSORED_BY",
    "Beneficiary": "BENEFITS",
    "Benefit": "PROVIDES_BENEFIT",
    "Funding": "HAS_FUNDING",
    "District": "AVAILABLE_IN",
    "Crop": "TARGETS_CROP",
    "ApplicationAuthority": "APPLY_TO",
    "Eligibility": "HAS_ELIGIBILITY",
    "PriorityGroup": "PRIORITIZES"
}

allowed_labels = {
    "Scheme",
    *relationship_mapping.keys()
}


# STEP 5: Validate graph before insertion

node_lookup = {
    node["id"]: node
    for node in nodes
}

if len(node_lookup) != len(nodes):
    raise ValueError("Duplicate node IDs detected")

node_groups = defaultdict(list)

relationship_groups = defaultdict(list)

for node in nodes:

    label = node["label"]

    if label not in allowed_labels:
        raise ValueError(
            f"Invalid node label: {label}"
        )

    node_groups[label].append(node)


for relation in relationships:

    source = node_lookup.get(
        relation["source_id"]
    )

    target = node_lookup.get(
        relation["target_id"]
    )

    if source is None or target is None:
        raise ValueError("Missing relationship node")

    if source["label"] != "Scheme":
        raise ValueError("Invalid source node type")

    expected_type = relationship_mapping.get(
        target["label"]
    )

    if relation["type"] != expected_type:
        raise ValueError(
            "Invalid relationship mapping"
        )

    relationship_groups[
        relation["type"]
    ].append(relation)


# STEP 6: Define graph insertion function

def insert_graph(tx):

    # Insert nodes by label

    for label, rows in node_groups.items():

        query = f"""
        UNWIND $rows AS row

        MERGE (n:KGNode {{id: row.id}})

        SET n:{label}

        SET n += row.properties

        SET n.dataset = $dataset
        """

        tx.run(
            query,
            rows=rows,
            dataset=DATASET
        ).consume()


    # Insert relationships by type

    for relation_type, rows in relationship_groups.items():

        query = f"""
        UNWIND $rows AS row

        MATCH (source:KGNode {{
            id: row.source_id
        }})

        MATCH (target:KGNode {{
            id: row.target_id
        }})

        MERGE (source)-[r:{relation_type}]->(target)

        SET r += row.properties

        SET r.dataset = $dataset
        """

        tx.run(
            query,
            rows=rows,
            dataset=DATASET
        ).consume()


    # Mark department relationships as
    # source-matched but not independently verified

    tx.run(
        """
        MATCH (:KGNode:Scheme)
        -[r:ADMINISTERED_BY]->
        (:KGNode:Department)

        WHERE r.dataset = $dataset

        SET r.source_field_matched = true,
            r.semantic_verified = false
        """,
        dataset=DATASET
    ).consume()


# STEP 7: Connect to Neo4j

try:

    print("Connecting to Neo4j AuraDB...")

    with GraphDatabase.driver(
        uri,
        auth=(username, password),
        ssl_context=ssl_context,
        encrypted=True
    ) as driver:

        driver.verify_connectivity()

        print("Connection successful!")

        with driver.session(
            database=database
        ) as session:

            # STEP 8: Create uniqueness constraint

            print("\nCreating uniqueness constraint...")

            session.run(
                """
                CREATE CONSTRAINT kg_node_id
                IF NOT EXISTS

                FOR (n:KGNode)

                REQUIRE n.id IS UNIQUE
                """
            ).consume()

            print("Constraint ready")


            # STEP 9: Insert graph

            print("\nInserting graph...")

            print("Input nodes:", len(nodes))

            print(
                "Input relationships:",
                len(relationships)
            )

            session.execute_write(insert_graph)

            print("Graph transaction committed")


            # STEP 10: Verify database node count

            result = session.run(
                """
                MATCH (n:KGNode)

                WHERE n.dataset = $dataset

                RETURN count(n) AS total
                """,
                dataset=DATASET
            )

            total_nodes = result.single()["total"]


            # STEP 11: Verify relationship count

            result = session.run(
                """
                MATCH (:KGNode)-[r]->(:KGNode)

                WHERE r.dataset = $dataset

                RETURN count(r) AS total
                """,
                dataset=DATASET
            )

            total_relationships = result.single()["total"]


            # STEP 12: Verify scheme count

            result = session.run(
                """
                MATCH (s:KGNode:Scheme)

                WHERE s.dataset = $dataset

                RETURN count(s) AS total
                """,
                dataset=DATASET
            )

            total_schemes = result.single()["total"]


            # STEP 13: Display node distribution

            print("\nNODE DISTRIBUTION")

            result = session.run(
                """
                MATCH (n:KGNode)

                WHERE n.dataset = $dataset

                UNWIND labels(n) AS label

                WITH label

                WHERE label <> 'KGNode'

                RETURN label, count(*) AS total

                ORDER BY total DESC
                """,
                dataset=DATASET
            )

            for record in result:

                print(
                    f"{record['label']}: "
                    f"{record['total']}"
                )


            # STEP 14: Display relationship distribution

            print("\nRELATIONSHIP DISTRIBUTION")

            result = session.run(
                """
                MATCH (:KGNode)-[r]->(:KGNode)

                WHERE r.dataset = $dataset

                RETURN type(r) AS relationship,
                       count(r) AS total

                ORDER BY total DESC
                """,
                dataset=DATASET
            )

            for record in result:

                print(
                    f"{record['relationship']}: "
                    f"{record['total']}"
                )


    # STEP 15: Final verification

    expected_schemes = sum(
        node["label"] == "Scheme"
        for node in nodes
    )

    verified = (
        total_nodes == len(nodes)
        and total_relationships == len(relationships)
        and total_schemes == expected_schemes
    )

    print("\n" + "=" * 50)

    print("GRAPH STORAGE COMPLETED")

    print("=" * 50)

    print("Total schemes:", total_schemes)

    print("Total nodes:", total_nodes)

    print(
        "Total relationships:",
        total_relationships
    )

    print(
        "Count verification:",
        "PASSED" if verified else "REVIEW REQUIRED"
    )

    print("OpenAI API calls: 0")


except Exception as error:

    print("\nGRAPH STORAGE FAILED")

    print("Error type:", type(error).__name__)

    print("Error:", error)

    raise
