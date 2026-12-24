
import json
import re

from pathlib import Path


# STEP 1: Configuration

BASE_DIR = Path(__file__).resolve().parent


# STEP 2: Extract valid citations from context

def get_valid_citations(context):

    scheme_ids = set()

    evidence_ids = set()

    source_urls = set()

    for scheme in context.get("schemes", []):

        citation_id = scheme.get("citation_id")

        if citation_id:

            scheme_ids.add(citation_id)

        for evidence_id in scheme.get("evidence", {}):

            evidence_ids.add(evidence_id)

        source = scheme.get("source")

        if source:

            source_urls.add(source)

    return scheme_ids, evidence_ids, source_urls


# STEP 3: Extract citations from generated answer

def extract_answer_citations(answer):

    scheme_ids = set(

        re.findall(
            r"\[(S\d+)\]",
            answer
        )

    )

    evidence_ids = set(

        re.findall(
            r"\[(S\d+-E\d+)\]",
            answer
        )

    )

    source_urls = set(

        url.rstrip(".,;")

        for url in re.findall(
            r"https?://[^\s<>\[\]()]+",
            answer
        )

    )

    return scheme_ids, evidence_ids, source_urls


# STEP 4: Validate answer

def validate_answer(answer, context):

    (
        valid_scheme_ids,
        valid_evidence_ids,
        valid_source_urls

    ) = get_valid_citations(context)

    (
        used_scheme_ids,
        used_evidence_ids,
        used_source_urls

    ) = extract_answer_citations(answer)

    errors = []

    warnings = []

    # Identify invalid citations

    invalid_scheme_ids = (
        used_scheme_ids - valid_scheme_ids
    )

    invalid_evidence_ids = (
        used_evidence_ids - valid_evidence_ids
    )

    invalid_source_urls = (
        used_source_urls - valid_source_urls
    )

    if invalid_scheme_ids:

        errors.append(

            "Invalid scheme citations: "
            + ", ".join(sorted(invalid_scheme_ids))

        )

    if invalid_evidence_ids:

        errors.append(

            "Invalid evidence citations: "
            + ", ".join(sorted(invalid_evidence_ids))

        )

    if invalid_source_urls:

        errors.append(

            "Invalid source URLs: "
            + ", ".join(sorted(invalid_source_urls))

        )

    # Identify search answers requiring citations

    requires_citations = (

        context.get("status") == "success"

        and context.get("operation") == "search"

        and bool(context.get("schemes"))

    )

    # Check mandatory citations

    if requires_citations:

        if not used_evidence_ids:

            errors.append(
                "No evidence citations found."
            )

        if not used_source_urls:

            errors.append(
                "No source URLs found."
            )

        # Check evidence and source for every scheme

        for scheme in context.get("schemes", []):

            scheme_id = scheme["citation_id"]

            scheme_evidence = set(
                scheme.get("evidence", {})
            )

            if not (
                scheme_evidence & used_evidence_ids
            ):

                errors.append(

                    f"No evidence cited for {scheme_id}."

                )

            if scheme.get("source") not in used_source_urls:

                errors.append(

                    f"Missing source URL for {scheme_id}."

                )

            if scheme_id not in used_scheme_ids:

                warnings.append(

                    f"Scheme-level citation "
                    f"[{scheme_id}] is missing."

                )

    # Check empty answer

    if not answer.strip():

        errors.append("Generated answer is empty.")

    # Calculate evidence utilization

    valid_used_evidence = (

        used_evidence_ids & valid_evidence_ids

    )

    evidence_utilization = (

        len(valid_used_evidence)
        / len(valid_evidence_ids) * 100

        if valid_evidence_ids

        else 0

    )

    # Prepare validation report

    report = {

        "status": (
            "passed" if not errors else "failed"
        ),

        "validation_scope": (
            "citation and source reference integrity"
        ),

        "semantic_validation": "not_performed",

        "available_scheme_ids": sorted(
            valid_scheme_ids
        ),

        "used_scheme_ids": sorted(
            used_scheme_ids
        ),

        "available_evidence_count": len(
            valid_evidence_ids
        ),

        "used_evidence_count": len(
            used_evidence_ids
        ),

        "valid_used_evidence_count": len(
            valid_used_evidence
        ),

        "evidence_utilization_percent": round(
            evidence_utilization, 2
        ),

        "available_source_count": len(
            valid_source_urls
        ),

        "used_source_count": len(
            used_source_urls
        ),

        "invalid_scheme_ids": sorted(
            invalid_scheme_ids
        ),

        "invalid_evidence_ids": sorted(
            invalid_evidence_ids
        ),

        "invalid_source_urls": sorted(
            invalid_source_urls
        ),

        "errors": errors,

        "warnings": warnings

    }

    return report


# STEP 5: Display validation report

def display_report(report):

    print("\n" + "=" * 60)

    print("CITATION VALIDATION REPORT")

    print("=" * 60)

    print(
        "Validation status:",
        report["status"].upper()
    )

    print(
        "Available evidence:",
        report["available_evidence_count"]
    )

    print(
        "Used evidence:",
        report["used_evidence_count"]
    )

    print(
        "Valid evidence references:",
        report["valid_used_evidence_count"]
    )

    print(

        "Evidence utilization:",

        f"{report['evidence_utilization_percent']}%"

    )

    print(
        "Available sources:",
        report["available_source_count"]
    )

    print(
        "Used sources:",
        report["used_source_count"]
    )

    print(
        "Invalid evidence citations:",
        len(report["invalid_evidence_ids"])
    )

    print(
        "Invalid source URLs:",
        len(report["invalid_source_urls"])
    )

    print(
        "Errors:",
        len(report["errors"])
    )

    print(
        "Warnings:",
        len(report["warnings"])
    )

    for error in report["errors"]:

        print("ERROR:", error)

    for warning in report["warnings"]:

        print("WARNING:", warning)

    print(
        "Semantic validation:",
        report["semantic_validation"]
    )


# STEP 6: Main application

def main():

    print("=" * 60)

    print("KNOWLEDGE GRAPH RAG CITATION VALIDATOR")

    print("=" * 60)

    context_file = (
        BASE_DIR / "optimized_context.json"
    )

    answer_file = (
        BASE_DIR / "final_answer.json"
    )

    with open(
        context_file,
        "r",
        encoding="utf-8"
    ) as file:

        context = json.load(file)

    with open(
        answer_file,
        "r",
        encoding="utf-8"
    ) as file:

        answer_data = json.load(file)

    # Prevent validation against a different question

    if answer_data["question"] != context["question"]:

        raise ValueError(

            "Question mismatch. Generate the answer "
            "again using the current context."

        )

    answer = answer_data["answer"]

    report = validate_answer(
        answer,
        context
    )

    display_report(report)

    # Save validation report

    with open(

        BASE_DIR / "citation_validation_report.json",

        "w",

        encoding="utf-8"

    ) as file:

        json.dump(
            report,
            file,
            ensure_ascii=False,
            indent=4
        )

    # Update answer JSON

    answer_data["citation_validation"] = report["status"]

    answer_data["validation_report"] = report

    with open(

        answer_file,

        "w",

        encoding="utf-8"

    ) as file:

        json.dump(
            answer_data,
            file,
            ensure_ascii=False,
            indent=4
        )

    print("\nGenerated:")

    print("citation_validation_report.json")

    print("Updated: final_answer.json")

    print("\nOpenAI API calls: 0")

    print("Neo4j database queries: 0")

    print("Neo4j database writes: 0")


if __name__ == "__main__":

    main()
