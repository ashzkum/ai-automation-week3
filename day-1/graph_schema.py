
import json

from pathlib import Path
from neo4j_config import get_driver, get_database


BASE_DIR = Path(__file__).resolve().parent

DATASET = "tn_government_schemes"


# STEP 1: Execute a read query

def run_query(driver, query):

    records, _, _ = driver.execute_query(
        query,
        dataset=DATASET,
        database_=get_database(),
        routing_="r"
    )

    return [record.data() for record in records]


# STEP 2: Retrieve node labels

def get_node_labels(driver):

    query = """
    MATCH (n:KGNode)
    WHERE n.dataset = $dataset

    UNWIND labels(n) AS label

    WITH label
    WHERE label <> 'KGNode'

    RETURN label,
           count(*) AS total

    ORDER BY label
    """

    return run_query(driver, query)


# STEP 3: Retrieve node properties

def get_node_properties(driver):

    query = """
    MATCH (n:KGNode)
    WHERE n.dataset = $dataset

    UNWIND labels(n) AS label

    WITH n, label
    WHERE label <> 'KGNode'

    UNWIND keys(n) AS property

    RETURN label,
           collect(DISTINCT property) AS properties

    ORDER BY label
    """

    return run_query(driver, query)


# STEP 4: Retrieve relationship patterns

def get_relationship_patterns(driver):

    query = """
    MATCH (s:KGNode)-[r]->(t:KGNode)

    WHERE r.dataset = $dataset
    AND s.dataset = $dataset
    AND t.dataset = $dataset

    UNWIND labels(s) AS source_label
    UNWIND labels(t) AS target_label

    WITH source_label, target_label, r

    WHERE source_label <> 'KGNode'
    AND target_label <> 'KGNode'

    RETURN source_label,
           type(r) AS relationship,
           target_label,
           count(*) AS total

    ORDER BY relationship
    """

    return run_query(driver, query)


# STEP 5: Retrieve relationship properties

def get_relationship_properties(driver):

    query = """
    MATCH (:KGNode)-[r]->(:KGNode)

    WHERE r.dataset = $dataset

    UNWIND keys(r) AS property

    RETURN type(r) AS relationship,
           collect(DISTINCT property) AS properties

    ORDER BY relationship
    """

    return run_query(driver, query)


# STEP 6: Retrieve district names

def get_districts(driver):

    query = """
    MATCH (d:District)

    WHERE d.dataset = $dataset

    RETURN d.name AS district,
           d.normalized_name AS normalized_name

    ORDER BY district
    """

    return run_query(driver, query)


# STEP 7: Retrieve benefit types

def get_benefits(driver):

    query = """
    MATCH (b:Benefit)

    WHERE b.dataset = $dataset

    RETURN b.name AS benefit

    ORDER BY benefit
    """

    return run_query(driver, query)


# STEP 8: Build complete schema

def build_schema(driver):

    return {
        "dataset": DATASET,
        "node_labels": get_node_labels(driver),
        "node_properties": get_node_properties(driver),
        "relationship_patterns":
            get_relationship_patterns(driver),
        "relationship_properties":
            get_relationship_properties(driver),
        "districts": get_districts(driver),
        "benefits": get_benefits(driver)
    }


# STEP 9: Convert schema into LLM-readable text

def schema_to_text(schema):

    lines = []

    lines.append("DATASET:")
    lines.append(schema["dataset"])

    lines.append("\nNODE LABELS:")

    for item in schema["node_labels"]:

        lines.append(
            f"{item['label']} "
            f"({item['total']} nodes)"
        )

    lines.append("\nNODE PROPERTIES:")

    for item in schema["node_properties"]:

        properties = ", ".join(
            sorted(item["properties"])
        )

        lines.append(
            f"{item['label']}: {properties}"
        )

    lines.append("\nRELATIONSHIP PATTERNS:")

    for item in schema["relationship_patterns"]:

        lines.append(
            f"(:{item['source_label']})"
            f"-[:{item['relationship']}]->"
            f"(:{item['target_label']})"
        )

    lines.append("\nRELATIONSHIP PROPERTIES:")

    for item in schema["relationship_properties"]:

        properties = ", ".join(
            sorted(item["properties"])
        )

        lines.append(
            f"{item['relationship']}: "
            f"{properties}"
        )

    lines.append("\nAVAILABLE DISTRICTS:")

    for item in schema["districts"]:

        lines.append(item["district"])

    lines.append("\nAVAILABLE BENEFITS:")

    for item in schema["benefits"]:

        lines.append(item["benefit"])

    lines.append("\nQUERY RULES:")

    lines.append(
        "Filter scheme nodes using "
        "s.dataset = 'tn_government_schemes'."
    )

    lines.append(
        "Use normalized_name for "
        "case-insensitive entity matching."
    )

    lines.append(
        "Use read-only Cypher queries."
    )

    lines.append(
        "Return source URLs and evidence "
        "when retrieving scheme details."
    )

    return "\n".join(lines)


# STEP 10: Main application

def main():

    print("Connecting to Neo4j AuraDB...")

    with get_driver() as driver:

        driver.verify_connectivity()

        print("Connection successful!")

        schema = build_schema(driver)

        schema_text = schema_to_text(schema)

    # Save structured schema

    with open(
        BASE_DIR / "graph_schema.json",
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            schema,
            file,
            ensure_ascii=False,
            indent=4
        )

    # Save LLM-readable schema

    with open(
        BASE_DIR / "graph_schema.txt",
        "w",
        encoding="utf-8"
    ) as file:

        file.write(schema_text)

    print("\n" + "=" * 60)

    print("GRAPH SCHEMA EXTRACTION COMPLETED")

    print("=" * 60)

    print(schema_text)

    print("\nSUMMARY")

    print(
        "Node types:",
        len(schema["node_labels"])
    )

    print(
        "Relationship patterns:",
        len(schema["relationship_patterns"])
    )

    print(
        "Districts:",
        len(schema["districts"])
    )

    print(
        "Benefit types:",
        len(schema["benefits"])
    )

    print("\nGenerated files:")

    print("graph_schema.json")

    print("graph_schema.txt")

    print("\nOpenAI API calls: 0")

    print("Neo4j database writes: 0")


if __name__ == "__main__":

    main()
