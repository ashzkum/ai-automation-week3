
import json
import re

from collections import Counter


# Step 1: Load cleaned entities

with open(
    "cleaned_entities.json",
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
    document["metadata"]["scheme_id"]:
    document["page_content"]
    for document in documents
}


# Step 3: Define relationship schema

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


# Step 4: Normalize text

def normalize_text(text):

    text = text.casefold()

    text = re.sub(r"\s+", " ", text)

    return text.strip()


# Step 5: Initialize variables

all_relationships = []

rejected_relationships = []

relationship_counts = Counter()

seen_relationships = set()

duplicate_count = 0

processed_schemes = 0


# Step 6: Process every scheme

for index, scheme in enumerate(
    schemes,
    start=1
):

    scheme_id = scheme["scheme_id"]

    scheme_name = scheme["scheme_name"]

    print(
        f"\n[{index}/{len(schemes)}] "
        f"{scheme_name}"
    )

    if scheme_id not in document_lookup:

        raise ValueError(
            f"Source document missing: {scheme_id}"
        )

    content = document_lookup[scheme_id]

    normalized_content = normalize_text(content)

    scheme_relationships = []

    scheme_rejected = 0


    # Step 7: Generate relationships

    for entity in scheme["entities"]:

        entity_type = entity["type"]

        if entity_type == "Scheme":

            continue

        if entity_type not in relationship_mapping:

            rejected_relationships.append({
                "scheme_id": scheme_id,
                "scheme_name": scheme_name,
                "entity": entity,
                "reason": "Unsupported entity type"
            })

            scheme_rejected += 1

            continue

        predicate = relationship_mapping[
            entity_type
        ]

        evidence = entity.get("evidence", "")


        # Step 8: Validate source evidence

        normalized_evidence = normalize_text(
            evidence
        )

        if (
            not normalized_evidence
            or normalized_evidence
            not in normalized_content
        ):

            rejected_relationships.append({
                "scheme_id": scheme_id,
                "scheme_name": scheme_name,
                "entity": entity,
                "reason": "Evidence not found in source"
            })

            scheme_rejected += 1

            continue


        # Step 9: Prevent duplicate relationships

        relationship_key = (

            scheme_id,

            predicate,

            entity_type,

            normalize_text(entity["name"])

        )

        if relationship_key in seen_relationships:

            duplicate_count += 1

            continue

        seen_relationships.add(
            relationship_key
        )


        # Step 10: Create relationship record

        relationship = {

            "subject": scheme_name,

            "subject_id": scheme_id,

            "subject_type": "Scheme",

            "predicate": predicate,

            "object": entity["name"],

            "object_type": entity_type,

            "evidence": evidence,

            "source": scheme["source"],

            "extraction_method": "rule_based",

            "evidence_verified": True,

            "validation_status": "pending_semantic_review"

        }

        scheme_relationships.append(
            relationship
        )

        relationship_counts[predicate] += 1


    # Step 11: Save scheme relationships

    all_relationships.append({

        "scheme_id": scheme_id,

        "scheme_name": scheme_name,

        "source": scheme["source"],

        "relationship_count": len(
            scheme_relationships
        ),

        "relationships": scheme_relationships

    })

    processed_schemes += 1

    print(
        "Relationships:",
        len(scheme_relationships)
    )

    print(
        "Rejected:",
        scheme_rejected
    )


# Step 12: Calculate totals

total_relationships = sum(

    len(scheme["relationships"])

    for scheme in all_relationships

)


# Step 13: Save all relationships

with open(
    "all_relationships.json",
    "w",
    encoding="utf-8"
) as file:

    json.dump(
        all_relationships,
        file,
        ensure_ascii=False,
        indent=4
    )


# Step 14: Save rejected relationships

with open(
    "rejected_relationships.json",
    "w",
    encoding="utf-8"
) as file:

    json.dump(
        rejected_relationships,
        file,
        ensure_ascii=False,
        indent=4
    )


# Step 15: Create relationship summary

summary = {

    "total_schemes": len(schemes),

    "processed_schemes": processed_schemes,

    "total_relationships": total_relationships,

    "rejected_relationships": len(
        rejected_relationships
    ),

    "duplicate_relationships": duplicate_count,

    "relationship_distribution": dict(
        relationship_counts
    )

}


with open(
    "relationship_summary.json",
    "w",
    encoding="utf-8"
) as file:

    json.dump(
        summary,
        file,
        ensure_ascii=False,
        indent=4
    )


# Step 16: Display final summary

print("\n" + "=" * 50)

print("BATCH RELATIONSHIP MAPPING COMPLETED")

print("=" * 50)

print(
    "Total schemes:",
    len(schemes)
)

print(
    "Processed schemes:",
    processed_schemes
)

print(
    "Total relationships:",
    total_relationships
)

print(
    "Rejected relationships:",
    len(rejected_relationships)
)

print(
    "Duplicate relationships:",
    duplicate_count
)


print("\nRELATIONSHIP DISTRIBUTION")

for relationship_type, count in (
    relationship_counts.most_common()
):

    print(f"{relationship_type}: {count}")


print("\nGenerated files:")

print("all_relationships.json")

print("rejected_relationships.json")

print("relationship_summary.json")

print("\nOpenAI API calls: 0")
