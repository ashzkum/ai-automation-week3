
import json
from collections import Counter


# Step 1: Load extraction results

with open(
    "all_entities.json",
    "r",
    encoding="utf-8"
) as file:

    results = json.load(file)


# Step 2: Initialize counters

reason_counts = Counter()
type_counts = Counter()
scheme_counts = Counter()

total_rejected = 0


# Step 3: Review rejected entities

for result in results:

    scheme_name = result["scheme_name"]

    for item in result.get("rejected_entities", []):

        entity = item["entity"]
        reason = item["reason"]

        reason_counts[reason] += 1
        type_counts[entity["type"]] += 1
        scheme_counts[scheme_name] += 1

        total_rejected += 1


# Step 4: Display rejection summary

print("=" * 50)
print("ENTITY QUALITY AUDIT")
print("=" * 50)

print("Processed schemes:", len(results))
print("Total rejected entities:", total_rejected)


print("\nREJECTION REASONS")

for reason, count in reason_counts.most_common():

    print(f"{reason}: {count}")


print("\nREJECTED ENTITY TYPES")

for entity_type, count in type_counts.most_common():

    print(f"{entity_type}: {count}")


print("\nTOP 10 SCHEMES WITH REJECTIONS")

for scheme, count in scheme_counts.most_common(10):

    print(f"{scheme}: {count}")


# Step 5: Display detailed rejected entities

print("\nDETAILED REJECTION SAMPLES")

for result in results:

    rejected = result.get("rejected_entities", [])

    if not rejected:
        continue

    print("\nScheme:", result["scheme_name"])

    # Display up to 3 rejected entities per scheme

    for item in rejected[:3]:

        entity = item["entity"]

        print("Name:", entity["name"])
        print("Type:", entity["type"])
        print("Evidence:", repr(entity["evidence"]))
        print("Reason:", item["reason"])
        print("-" * 40)
