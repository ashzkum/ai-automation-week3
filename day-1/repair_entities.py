
import json
import re

from collections import Counter


# Step 1: Load original scheme documents

with open(
    "all_schemes.json",
    "r",
    encoding="utf-8"
) as file:

    documents = json.load(file)


# Step 2: Load extracted entities

with open(
    "all_entities.json",
    "r",
    encoding="utf-8"
) as file:

    results = json.load(file)


# Step 3: Create document lookup

document_lookup = {
    document["metadata"]["scheme_id"]:
    document["page_content"]
    for document in documents
}


# Step 4: Normalize text

def normalize_text(text):

    text = text.casefold()
    text = re.sub(r"\s+", " ", text)

    return text.strip()


# Step 5: Find exact source quotation

def find_source_evidence(name, content):

    words = name.strip().split()

    if not words:
        return None

    pattern = (
        r"(?<!\w)"
        + r"\s+".join(
            re.escape(word)
            for word in words
        )
        + r"(?!\w)"
    )

    match = re.search(
        pattern,
        content,
        re.IGNORECASE
    )

    if match:
        return match.group(0)

    return None


# Step 6: Extract application section

def get_application_section(content):

    match = re.search(
        r"How To avail:\s*(.*?)"
        r"(?=Validity of the Scheme:|"
        r"Introduced On:|Description:|$)",
        content,
        re.IGNORECASE | re.DOTALL
    )

    if match:
        return match.group(1)

    return ""


# Step 7: Extract sponsor field

def get_sponsor(content):

    match = re.search(
        r"(?:Sponsered|Sponsored)\s+By:"
        r"[ \t]*(?:\n[ \t]*)?([^\n]+)",
        content,
        re.IGNORECASE
    )

    if match:

        value = match.group(1).strip()

        if not value.endswith(":"):
            return value

    return None


# Step 8: Attempt safe entity recovery

def repair_entity(entity, content):

    name = entity["name"]
    entity_type = entity["type"]

    # Recover application authorities only
    # from the relevant application section

    if entity_type == "ApplicationAuthority":

        section = get_application_section(content)

        for line in section.splitlines():

            line = line.strip()

            # Remove application heading if present

            line = re.sub(
                r"^(?:The\s+)?application\s+"
                r"is\s+to\s+be\s+submitted\s+to:"
                r"\s*",
                "",
                line,
                flags=re.IGNORECASE
            )

            if (
                normalize_text(line)
                == normalize_text(name)
            ):

                return {
                    "name": name,
                    "type": entity_type,
                    "evidence": line
                }

    # Recover sponsor from structured field

    elif entity_type == "Sponsor":

        sponsor = get_sponsor(content)

        if (
            sponsor
            and normalize_text(sponsor)
            == normalize_text(name)
        ):

            return {
                "name": sponsor,
                "type": entity_type,
                "evidence": sponsor
            }

    # Other categories require contextual review

    return None


# Step 9: Initialize repair statistics

recovered_entities = []
unresolved_entities = []

recovered_counts = Counter()
unresolved_counts = Counter()

original_total = sum(
    len(result["entities"])
    for result in results
)


# Step 10: Process all schemes

for index, result in enumerate(results, start=1):

    scheme_id = result["scheme_id"]
    scheme_name = result["scheme_name"]

    print(
        f"\n[{index}/{len(results)}] "
        f"{scheme_name}"
    )

    if scheme_id not in document_lookup:

        raise ValueError(
            f"Original document missing: {scheme_id}"
        )

    content = document_lookup[scheme_id]

    existing_keys = {
        (
            normalize_text(entity["name"]),
            entity["type"]
        )
        for entity in result["entities"]
    }

    remaining_rejected = []
    recovered_for_scheme = 0

    for item in result.get(
        "rejected_entities", []
    ):

        entity = item["entity"]
        reason = item["reason"]

        repaired = None

        if reason == "Unsupported or empty evidence":

            repaired = repair_entity(
                entity,
                content
            )

        if repaired:

            key = (
                normalize_text(repaired["name"]),
                repaired["type"]
            )

            if key not in existing_keys:

                result["entities"].append(repaired)

                existing_keys.add(key)

                recovered_for_scheme += 1

                recovered_counts[
                    repaired["type"]
                ] += 1

                recovered_entities.append({
                    "scheme_id": scheme_id,
                    "scheme_name": scheme_name,
                    "source": result["source"],
                    "original_entity": entity,
                    "repaired_entity": repaired
                })

                print(
                    "Recovered:",
                    repaired["name"]
                )

            continue

        # Keep unresolved entities for review

        candidate_evidence = find_source_evidence(
            entity["name"],
            content
        )

        unresolved_entities.append({
            "scheme_id": scheme_id,
            "scheme_name": scheme_name,
            "source": result["source"],
            "entity": entity,
            "reason": reason,
            "candidate_evidence": candidate_evidence
        })

        unresolved_counts[
            entity["type"]
        ] += 1

        remaining_rejected.append(item)

    # Update scheme statistics

    result["validated_entity_count"] = len(
        result["entities"]
    )

    result["rejected_entity_count"] = len(
        remaining_rejected
    )

    result["recovered_entity_count"] = (
        result.get("recovered_entity_count", 0)
        + recovered_for_scheme
    )

    result["rejected_entities"] = remaining_rejected

    print(
        "Newly recovered:",
        recovered_for_scheme
    )

    print(
        "Remaining rejected:",
        len(remaining_rejected)
    )


# Step 11: Calculate final statistics

final_total = sum(
    len(result["entities"])
    for result in results
)

entity_distribution = Counter(
    entity["type"]
    for result in results
    for entity in result["entities"]
)


# Step 12: Save cleaned entities

with open(
    "cleaned_entities.json",
    "w",
    encoding="utf-8"
) as file:

    json.dump(
        results,
        file,
        ensure_ascii=False,
        indent=4
    )


# Step 13: Save repair report

report = {
    "processed_schemes": len(results),
    "original_entities": original_total,
    "newly_recovered": len(recovered_entities),
    "final_entities": final_total,
    "remaining_rejected": len(unresolved_entities),
    "recovered_by_type": dict(recovered_counts),
    "unresolved_by_type": dict(unresolved_counts),
    "entity_distribution": dict(entity_distribution),
    "recovered_entities": recovered_entities,
    "unresolved_entities": unresolved_entities
}

with open(
    "repair_report.json",
    "w",
    encoding="utf-8"
) as file:

    json.dump(
        report,
        file,
        ensure_ascii=False,
        indent=4
    )


# Step 14: Display final summary

print("\n" + "=" * 50)
print("ENTITY REPAIR COMPLETED")
print("=" * 50)

print("Processed schemes:", len(results))
print("Original entities:", original_total)
print("Newly recovered:", len(recovered_entities))
print("Final validated entities:", final_total)
print("Remaining rejected:", len(unresolved_entities))

print("\nRECOVERED ENTITY TYPES")

for entity_type, count in recovered_counts.most_common():

    print(f"{entity_type}: {count}")

print("\nUNRESOLVED ENTITY TYPES")

for entity_type, count in unresolved_counts.most_common():

    print(f"{entity_type}: {count}")

print("\nFINAL ENTITY DISTRIBUTION")

for entity_type, count in entity_distribution.most_common():

    print(f"{entity_type}: {count}")

print("\nGenerated files:")
print("cleaned_entities.json")
print("repair_report.json")

print("\nOpenAI API calls: 0")
