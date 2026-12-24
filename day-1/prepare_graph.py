
import json
import re
import hashlib

from collections import Counter


# Step 1: Load relationships

with open(
    "all_relationships.json",
    "r",
    encoding="utf-8"
) as file:

    schemes = json.load(file)


# Step 2: Load original documents

with open(
    "all_schemes.json",
    "r",
    encoding="utf-8"
) as file:

    documents = json.load(file)


document_lookup = {

    item["metadata"]["scheme_id"]: item["page_content"]

    for item in documents

}


# Step 3: Define scheme-specific node types

scheme_specific_types = {

    "Funding",

    "Eligibility"

}


# Step 4: Normalize entity names

def normalize_text(text):

    text = text.casefold()

    text = re.sub(r"\s+", " ", text)

    return text.strip()


# Step 5: Generate unique node IDs

def generate_node_id(
    node_type,
    name,
    scheme_id=None
):

    normalized_name = normalize_text(name)

    if node_type == "Scheme":

        return f"Scheme:{scheme_id}"

    if node_type in scheme_specific_types:

        identity = json.dumps([
            node_type,
            scheme_id,
            normalized_name
        ])

    else:

        identity = json.dumps([
            node_type,
            normalized_name
        ])

    unique_hash = hashlib.sha256(
        identity.encode("utf-8")
    ).hexdigest()

    return f"{node_type}:{unique_hash}"


# Step 6: Initialize graph containers

nodes = {}

relationships = {}

node_counts = Counter()

relationship_counts = Counter()

duplicate_nodes = 0

duplicate_relationships = 0


# Step 7: Process each scheme

for index, scheme in enumerate(
    schemes,
    start=1
):

    scheme_id = scheme["scheme_id"]

    scheme_name = scheme["scheme_name"]

    source = scheme["source"]

    print(
        f"[{index}/{len(schemes)}] "
        f"{scheme_name}"
    )


    # Step 8: Create central Scheme node

    scheme_node_id = generate_node_id(

        "Scheme",

        scheme_name,

        scheme_id

    )

    nodes[scheme_node_id] = {

        "id": scheme_node_id,

        "label": "Scheme",

        "properties": {

            "name": scheme_name,

            "scheme_id": scheme_id,

            "source": source,

            "content": document_lookup[scheme_id]

        }

    }


    # Step 9: Process relationships

    for relation in scheme["relationships"]:

        target_type = relation["object_type"]

        target_name = relation["object"]

        relationship_type = relation["predicate"]


        # Step 10: Generate target node ID

        target_node_id = generate_node_id(

            target_type,

            target_name,

            scheme_id

        )


        # Step 11: Deduplicate target nodes

        if target_node_id not in nodes:

            properties = {

                "name": target_name,

                "normalized_name": normalize_text(
                    target_name
                )

            }

            if target_type in scheme_specific_types:

                properties["scheme_id"] = scheme_id

            nodes[target_node_id] = {

                "id": target_node_id,

                "label": target_type,

                "properties": properties

            }

        else:

            duplicate_nodes += 1


        # Step 12: Create relationship identity

        relationship_key = (

            scheme_node_id,

            relationship_type,

            target_node_id

        )


        # Step 13: Deduplicate relationships

        if relationship_key in relationships:

            duplicate_relationships += 1

            continue


        # Step 14: Create relationship

        relationships[relationship_key] = {

            "source_id": scheme_node_id,

            "target_id": target_node_id,

            "type": relationship_type,

            "properties": {

                "evidence": relation["evidence"],

                "source": relation["source"],

                "evidence_verified": relation[
                    "evidence_verified"
                ],

                "validation_status": relation[
                    "validation_status"
                ],

                "extraction_method": relation[
                    "extraction_method"
                ]

            }

        }


# Step 15: Convert dictionaries into lists

node_list = list(nodes.values())

relationship_list = list(
    relationships.values()
)


# Step 16: Validate graph integrity

node_ids = {
    node["id"]
    for node in node_list
}

for relation in relationship_list:

    if relation["source_id"] not in node_ids:

        raise ValueError(
            "Relationship source node missing"
        )

    if relation["target_id"] not in node_ids:

        raise ValueError(
            "Relationship target node missing"
        )


# Step 17: Calculate distribution

node_counts = Counter(

    node["label"]

    for node in node_list

)

relationship_counts = Counter(

    relation["type"]

    for relation in relationship_list

)


# Step 18: Save graph data

graph_data = {

    "nodes": node_list,

    "relationships": relationship_list

}

with open(
    "graph_data.json",
    "w",
    encoding="utf-8"
) as file:

    json.dump(

        graph_data,

        file,

        ensure_ascii=False,

        indent=4

    )


# Step 19: Generate summary

summary = {

    "total_schemes": len(schemes),

    "total_unique_nodes": len(node_list),

    "total_relationships": len(
        relationship_list
    ),

    "reused_node_references": duplicate_nodes,

    "duplicate_relationships": duplicate_relationships,

    "node_distribution": dict(node_counts),

    "relationship_distribution": dict(
        relationship_counts
    ),

    "graph_integrity": "passed"

}

with open(
    "graph_summary.json",
    "w",
    encoding="utf-8"
) as file:

    json.dump(

        summary,

        file,

        ensure_ascii=False,

        indent=4

    )


# Step 20: Display final summary

print("\n" + "=" * 50)

print("GRAPH PREPARATION COMPLETED")

print("=" * 50)

print("Total schemes:", len(schemes))

print("Total unique nodes:", len(node_list))

print(
    "Total relationships:",
    len(relationship_list)
)

print(
    "Reused node references:",
    duplicate_nodes
)

print(
    "Duplicate relationships:",
    duplicate_relationships
)

print("Graph integrity: PASSED")


print("\nNODE DISTRIBUTION")

for label, count in node_counts.most_common():

    print(f"{label}: {count}")


print("\nRELATIONSHIP DISTRIBUTION")

for label, count in relationship_counts.most_common():

    print(f"{label}: {count}")


print("\nGenerated files:")

print("graph_data.json")

print("graph_summary.json")

print("\nOpenAI API calls: 0")

print("Neo4j database writes: 0")
