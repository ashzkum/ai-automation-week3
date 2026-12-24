
import json
import re

from collections import Counter


# Step 1: Load original documents

with open(
    "all_schemes.json",
    "r",
    encoding="utf-8"
) as file:

    documents = json.load(file)


# Step 2: Load cleaned entities

with open(
    "cleaned_entities.json",
    "r",
    encoding="utf-8"
) as file:

    entities = json.load(file)


# Step 3: Create entity lookup

entity_lookup = {

    item["scheme_id"]: item["entities"]

    for item in entities

}


# Step 4: Normalize text

def normalize(text):

    return " ".join(text.casefold().split())


# Step 5: Initialize audit variables

source_departments = Counter()

extracted_departments = Counter()

mismatches = []

audit_results = []


# Step 6: Audit every document

for document in documents:

    metadata = document["metadata"]

    scheme_id = metadata["scheme_id"]

    scheme_name = metadata["scheme_name"]

    content = document["page_content"]


    # Extract original department field

    match = re.search(

        r"Concerned Department:\s*(.*?)"
        r"(?=Concerned District:|"
        r"Organisation Name:|Scheme Details:|$)",

        content,

        re.IGNORECASE | re.DOTALL

    )

    source_department = (

        " ".join(match.group(1).split())

        if match else ""

    )


    # Get extracted department entities

    extracted = [

        entity["name"]

        for entity in entity_lookup.get(
            scheme_id, []
        )

        if entity["type"] == "Department"

    ]


    # Count departments

    source_departments[
        source_department or "MISSING"
    ] += 1

    for department in extracted:

        extracted_departments[department] += 1


    # Compare source and extracted department

    is_match = (

        bool(source_department)

        and len(extracted) == 1

        and normalize(source_department)
        == normalize(extracted[0])

    )


    result = {

        "scheme_id": scheme_id,

        "scheme_name": scheme_name,

        "source_department": source_department,

        "extracted_departments": extracted,

        "source_url": metadata["source"],

        "status": "MATCH" if is_match else "REVIEW"

    }

    audit_results.append(result)

    if not is_match:

        mismatches.append(result)


    # Display result

    print("\nScheme:", scheme_name)

    print("Source Department:", source_department)

    print("Extracted Department:", extracted)

    print("Status:", result["status"])


# Step 7: Save audit report

with open(
    "department_audit.json",
    "w",
    encoding="utf-8"
) as file:

    json.dump(

        audit_results,

        file,

        ensure_ascii=False,

        indent=4

    )


# Step 8: Display final summary

print("\n" + "=" * 50)

print("DEPARTMENT AUDIT COMPLETED")

print("=" * 50)

print("Total schemes:", len(documents))

print(
    "Matching schemes:",
    len(documents) - len(mismatches)
)

print("Schemes requiring review:", len(mismatches))


print("\nSOURCE DEPARTMENTS")

for department, count in source_departments.items():

    print(f"{department}: {count}")


print("\nEXTRACTED DEPARTMENTS")

for department, count in extracted_departments.items():

    print(f"{department}: {count}")


print("\nSaved to department_audit.json")

print("OpenAI API calls: 0")

print("Neo4j database writes: 0")
