
import json
from pathlib import Path


# STEP 1: Configuration

BASE_DIR = Path(__file__).resolve().parent


# STEP 2: Information mapping

INFORMATION_MAPPING = {
    "funding": "HAS_FUNDING",
    "eligibility": "HAS_ELIGIBILITY",
    "application": "APPLY_TO",
    "benefits": "PROVIDES_BENEFIT",
    "districts": "AVAILABLE_IN",
    "priority": "PRIORITIZES"
}

FILTER_MAPPING = {
    "district": "AVAILABLE_IN",
    "beneficiary": "BENEFITS",
    "benefit": "PROVIDES_BENEFIT",
    "crop": "TARGETS_CROP",
    "department": "ADMINISTERED_BY",
    "priority_group": "PRIORITIZES"
}

DISPLAY_MAPPING = {
    "ADMINISTERED_BY": "Department",
    "SPONSORED_BY": "Sponsor",
    "BENEFITS": "Beneficiary",
    "PROVIDES_BENEFIT": "Benefit",
    "HAS_FUNDING": "Funding",
    "AVAILABLE_IN": "District",
    "TARGETS_CROP": "Crop",
    "APPLY_TO": "Application Authority",
    "HAS_ELIGIBILITY": "Eligibility",
    "PRIORITIZES": "Priority Group"
}


# STEP 3: Normalize text

def normalize(value):

    return " ".join(
        str(value or "").casefold().split()
    )


# STEP 4: Identify relevant relationships

def get_relevant_relationships(intent):

    requested = intent.get(
        "requested_information", []
    )

    selected = set()

    for item in requested:

        if item in INFORMATION_MAPPING:

            selected.add(
                INFORMATION_MAPPING[item]
            )

    # Preserve relationships used in search filters

    for field, relationship in FILTER_MAPPING.items():

        if normalize(intent.get(field)):

            selected.add(relationship)

    # Include useful supporting information
    # for general scheme searches

    if "general" in requested or not requested:

        selected.update({
            "BENEFITS",
            "PROVIDES_BENEFIT",
            "HAS_FUNDING",
            "HAS_ELIGIBILITY"
        })

    # Include eligibility for district-based
    # or subsidy-based searches

    if intent.get("district") or intent.get("benefit"):

        selected.update({
            "HAS_FUNDING",
            "HAS_ELIGIBILITY",
            "BENEFITS",
            "PROVIDES_BENEFIT"
        })

    if "all" in requested:

        selected.update(
            DISPLAY_MAPPING.keys()
        )

    return selected


# STEP 5: Filter relevant details

def filter_details(details, intent):

    selected = get_relevant_relationships(
        intent
    )

    filtered = []

    seen = set()

    district = normalize(
        intent.get("district")
    )

    for detail in details:

        relationship = detail.get(
            "relationship"
        )

        entity = detail.get("entity")

        evidence = detail.get("evidence")

        source = detail.get("source")

        status = detail.get(
            "validation_status"
        )

        if relationship not in selected:

            continue

        # Keep only the requested district

        if relationship == "AVAILABLE_IN" and district:

            if normalize(entity) != district:

                continue

        # Remove duplicate relationship records

        key = (
            relationship,
            normalize(entity),
            normalize(evidence),
            source,
            status
        )

        if key in seen:

            continue

        seen.add(key)

        filtered.append(detail)

    return filtered


# STEP 6: Prepare scheme context

def prepare_scheme_context(result, intent, index):

    details = filter_details(
        result.get("details", []),
        intent
    )

    facts = []

    evidence_records = {}

    evidence_lookup = {}

    for detail in details:

        relationship = detail["relationship"]

        entity = detail.get("entity")

        evidence = detail.get("evidence")

        source = detail.get("source")

        status = detail.get("validation_status")

        evidence_key = (
            normalize(evidence),
            source,
            status
        )

        evidence_id = None

        # Store repeated evidence only once

        if evidence:

            if evidence_key not in evidence_lookup:

                evidence_id = (
                    f"S{index}-E"
                    f"{len(evidence_records) + 1}"
                )

                evidence_lookup[
                    evidence_key
                ] = evidence_id

                evidence_records[evidence_id] = {
                    "text": evidence,
                    "source": source,
                    "validation_status": status
                }

            else:

                evidence_id = evidence_lookup[
                    evidence_key
                ]

        facts.append({

            "relationship": relationship,

            "field": DISPLAY_MAPPING.get(
                relationship,
                relationship
            ),

            "value": entity,

            "evidence_id": evidence_id,

            "validation_status": status
        })

    return {

        "citation_id": f"S{index}",

        "scheme_id": result.get("scheme_id"),

        "scheme_name": result.get("scheme"),

        "source": result.get("source"),

        "facts": facts,

        "evidence": evidence_records
    }


# STEP 7: Build optimized context

def build_context(question, intent, results):

    context = {

        "question": question,

        "operation": intent.get("operation"),

        "status": "success",

        "schemes": [],

        "total_schemes": None,

        "limitations": [
            "Information is based on the stored knowledge graph.",
            "Relationships may be pending semantic review.",
            "Current scheme availability is not independently verified.",
            "Missing information does not prove ineligibility."
        ]
    }

    # Unsupported question

    if (
        not intent.get("supported")
        or intent.get("operation") == "unsupported"
    ):

        context["status"] = "unsupported"

        return context

    # Aggregation result

    if intent.get("operation") == "count":

        if results:

            context["total_schemes"] = results[0].get(
                "total_schemes"
            )

        else:

            context["status"] = "no_results"

        return context

    # No matching schemes

    if not results:

        context["status"] = "no_results"

        context["total_schemes"] = 0

        return context

    # Prepare each matching scheme

    for index, result in enumerate(
        results,
        start=1
    ):

        scheme = prepare_scheme_context(
            result,
            intent,
            index
        )

        context["schemes"].append(scheme)

    context["total_schemes"] = len(
        context["schemes"]
    )

    if len(results) >= 53:

        context["limitations"].append(
            "Search results are limited to 53 schemes."
        )

    return context


# STEP 8: Convert context into readable text

def context_to_text(context):

    lines = [

        f"Question: {context['question']}",

        f"Status: {context['status']}",

        f"Operation: {context['operation']}"
    ]

    if context["status"] == "unsupported":

        lines.append(
            "Question not supported by the graph."
        )

    elif context["status"] == "no_results":

        lines.append(
            "No matching records found."
        )

    elif context["operation"] == "count":

        lines.append(
            f"Total schemes: "
            f"{context['total_schemes']}"
        )

    else:

        lines.append(
            f"Matching schemes: "
            f"{context['total_schemes']}"
        )

        for scheme in context["schemes"]:

            lines.append(
                "\n" + "=" * 50
            )

            lines.append(
                f"[{scheme['citation_id']}] "
                f"{scheme['scheme_name']}"
            )

            for fact in scheme["facts"]:

                reference = (
                    f" [{fact['evidence_id']}]"
                    if fact["evidence_id"]
                    else ""
                )

                lines.append(
                    f"{fact['field']}: "
                    f"{fact['value']}"
                    f"{reference}"
                )

            lines.append("\nEvidence:")

            for evidence_id, evidence in (
                scheme["evidence"].items()
            ):

                lines.append(
                    f"[{evidence_id}] "
                    f"{evidence['text']}"
                )

                lines.append(
                    f"Validation: "
                    f"{evidence['validation_status']}"
                )

                lines.append(
                    f"Evidence source: "
                    f"{evidence['source']}"
                )

            lines.append(
                f"\nScheme source: {scheme['source']}"
            )

    lines.append("\nLimitations:")

    for limitation in context["limitations"]:

        lines.append(
            f"- {limitation}"
        )

    return "\n".join(lines)


# STEP 9: Main application

def main():

    print("=" * 60)

    print("KNOWLEDGE GRAPH CONTEXT BUILDER")

    print("=" * 60)

    input_file = (
        BASE_DIR / "safe_query_results.json"
    )

    if not input_file.exists():

        raise FileNotFoundError(
            "Run safe_graph_query.py first."
        )

    with open(
        input_file,
        "r",
        encoding="utf-8"
    ) as file:

        raw_data = json.load(file)

    question = raw_data["question"]

    intent = raw_data["intent"]

    results = raw_data["results"]

    context = build_context(
        question,
        intent,
        results
    )

    context_text = context_to_text(
        context
    )

    # Save structured context

    with open(
        BASE_DIR / "optimized_context.json",
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            context,
            file,
            ensure_ascii=False,
            indent=4
        )

    # Save readable context

    with open(
        BASE_DIR / "optimized_context.txt",
        "w",
        encoding="utf-8"
    ) as file:

        file.write(context_text)

    print("\n" + context_text)

    # Calculate context statistics

    raw_relationships = sum(

        len(result.get("details", []))

        for result in results
    )

    optimized_facts = sum(

        len(scheme["facts"])

        for scheme in context["schemes"]
    )

    unique_evidence = sum(

        len(scheme["evidence"])

        for scheme in context["schemes"]
    )

    removed = (
        raw_relationships - optimized_facts
    )

    reduction = (

        removed / raw_relationships * 100

        if raw_relationships

        else 0
    )

    print("\n" + "=" * 60)

    print("CONTEXT OPTIMIZATION SUMMARY")

    print("=" * 60)

    print("Operation:", context["operation"])

    print("Matching schemes:", context["total_schemes"])

    print("Raw relationships:", raw_relationships)

    print("Optimized facts:", optimized_facts)

    print("Unique evidence records:", unique_evidence)

    print("Relationships removed:", removed)

    print(
        f"Relationship reduction: "
        f"{reduction:.2f}%"
    )

    print("\nGenerated files:")

    print("optimized_context.json")

    print("optimized_context.txt")

    print("\nOpenAI API calls: 0")

    print("Neo4j database queries: 0")

    print("Neo4j database writes: 0")


if __name__ == "__main__":

    main()
