
import json
import time

from pathlib import Path
from datetime import datetime, timezone

from neo4j_config import get_driver

from safe_graph_query import (
    extract_intent,
    build_query,
    execute_query
)

from context_builder import build_context

from answer_generator import (
    generate_answer,
    get_sources
)

from citation_validator import validate_answer


# STEP 1: Configuration

BASE_DIR = Path(__file__).resolve().parent


# STEP 2: Main KG-RAG pipeline

def run_pipeline(question, driver):

    question = question.strip()

    if not question:

        raise ValueError(
            "Question cannot be empty."
        )

    if len(question) > 2000:

        raise ValueError(
            "Question is too long."
        )

    start_time = time.perf_counter()

    timings = {}

    query = None

    parameters = {}

    results = []

    llm_invocations = 0

    database_queries = 0


    # STEP 3: Extract search intent

    stage_start = time.perf_counter()

    intent = extract_intent(question)

    llm_invocations += 1

    intent_data = intent.model_dump()

    timings["intent_extraction"] = round(
        time.perf_counter() - stage_start,
        3
    )


    # STEP 4: Generate and execute safe Cypher

    if (
        intent.supported
        and intent.operation != "unsupported"
    ):

        stage_start = time.perf_counter()

        query, parameters = build_query(intent)

        timings["cypher_generation"] = round(
            time.perf_counter() - stage_start,
            3
        )

        stage_start = time.perf_counter()

        results = execute_query(
            driver,
            query,
            parameters
        )

        database_queries += 1

        timings["graph_retrieval"] = round(
            time.perf_counter() - stage_start,
            3
        )


    # STEP 5: Prepare optimized context

    stage_start = time.perf_counter()

    context = build_context(
        question,
        intent_data,
        results
    )

    timings["context_preparation"] = round(
        time.perf_counter() - stage_start,
        3
    )


    # STEP 6: Generate grounded answer

    stage_start = time.perf_counter()

    uses_llm = (
        context["status"] == "success"
        and context["operation"] == "search"
    )

    answer = generate_answer(
        question,
        context
    )

    if uses_llm:

        llm_invocations += 1

    timings["answer_generation"] = round(
        time.perf_counter() - stage_start,
        3
    )


    # STEP 7: Validate generated citations

    stage_start = time.perf_counter()

    validation = validate_answer(
        answer,
        context
    )

    timings["citation_validation"] = round(
        time.perf_counter() - stage_start,
        3
    )


    # STEP 8: Retry once if validation fails

    retry_attempts = 0

    if (
        validation["status"] == "failed"
        and uses_llm
    ):

        stage_start = time.perf_counter()

        retry_attempts += 1

        answer = generate_answer(
            question,
            context
        )

        llm_invocations += 1

        validation = validate_answer(
            answer,
            context
        )

        timings["validation_retry"] = round(
            time.perf_counter() - stage_start,
            3
        )


    # STEP 9: Block invalid answers

    final_status = context["status"]

    if validation["status"] == "failed":

        answer = (
            "I could not generate an answer "
            "with valid source references. "
            "Please try rephrasing your question."
        )

        final_status = "validation_failed"


    # STEP 10: Extract original sources

    sources = get_sources(context)


    # STEP 11: Calculate optimization metrics

    raw_relationships = sum(

        len(result.get("details", []))

        for result in results
    )

    optimized_facts = sum(

        len(scheme.get("facts", []))

        for scheme in context["schemes"]
    )

    evidence_records = sum(

        len(scheme.get("evidence", {}))

        for scheme in context["schemes"]
    )

    relationships_removed = (
        raw_relationships - optimized_facts
    )

    reduction = (

        relationships_removed
        / raw_relationships * 100

        if raw_relationships

        else 0
    )

    total_time = round(
        time.perf_counter() - start_time,
        3
    )


    # STEP 12: Prepare final pipeline output

    output = {

        "timestamp": datetime.now(
            timezone.utc
        ).isoformat(),

        "question": question,

        "status": final_status,

        "operation": context["operation"],

        "answer": answer,

        "intent": intent_data,

        "cypher": query,

        "parameters": parameters,

        "total_schemes": context["total_schemes"],

        "sources": sources,

        "context": context,

        "validation": validation,

        "metrics": {

            "raw_relationships": raw_relationships,

            "optimized_facts": optimized_facts,

            "evidence_records": evidence_records,

            "relationships_removed": (
                relationships_removed
            ),

            "relationship_reduction_percent": round(
                reduction,
                2
            ),

            "llm_chain_invocations": llm_invocations,

            "database_queries": database_queries,

            "database_writes": 0,

            "retry_attempts": retry_attempts,

            "total_time_seconds": total_time
        },

        "timings": timings,

        "limitations": context["limitations"]
    }

    return output


# STEP 13: Display pipeline results

def display_results(output):

    print("\n" + "=" * 60)

    print("FINAL KG-RAG ANSWER")

    print("=" * 60)

    print("\n" + output["answer"])

    print("\n" + "=" * 60)

    print("PIPELINE EXECUTION SUMMARY")

    print("=" * 60)

    print("Status:", output["status"])

    print("Operation:", output["operation"])

    print("Matching schemes:", output["total_schemes"])

    print(
        "Citation validation:",
        output["validation"]["status"].upper()
    )

    print(
        "Validation errors:",
        len(output["validation"]["errors"])
    )

    print(
        "Validation warnings:",
        len(output["validation"]["warnings"])
    )

    for warning in output["validation"]["warnings"]:

        print("WARNING:", warning)

    metrics = output["metrics"]

    print("\nCONTEXT METRICS")

    print("-" * 40)

    print(
        "Raw relationships:",
        metrics["raw_relationships"]
    )

    print(
        "Optimized facts:",
        metrics["optimized_facts"]
    )

    print(
        "Evidence records:",
        metrics["evidence_records"]
    )

    print(
        "Relationships removed:",
        metrics["relationships_removed"]
    )

    print(
        "Relationship reduction:",
        f"{metrics['relationship_reduction_percent']}%"
    )

    print("\nPERFORMANCE METRICS")

    print("-" * 40)

    print(
        "LLM chain invocations:",
        metrics["llm_chain_invocations"]
    )

    print(
        "Neo4j database queries:",
        metrics["database_queries"]
    )

    print(
        "Neo4j database writes:",
        metrics["database_writes"]
    )

    print(
        "Retry attempts:",
        metrics["retry_attempts"]
    )

    print(
        "Total response time:",
        f"{metrics['total_time_seconds']} seconds"
    )

    print("\nSTAGE EXECUTION TIMES")

    print("-" * 40)

    for stage, duration in output["timings"].items():

        print(
            f"{stage}: {duration} seconds"
        )

    if output["status"] == "success":

        print("\nRETRIEVED SOURCES")

        print("-" * 40)

        for source in output["sources"]:

            print(
                f"\n[{source['citation_id']}] "
                f"{source['scheme_name']}"
            )

            print(source["source"])


# STEP 14: Save latest pipeline output

def save_output(output):

    output_file = (
        BASE_DIR / "pipeline_results.json"
    )

    with open(
        output_file,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            output,
            file,
            ensure_ascii=False,
            indent=4
        )

    print("\nSaved: pipeline_results.json")


# STEP 15: Terminal application

def main():

    print("=" * 60)

    print("TAMIL NADU GOVERNMENT SCHEME ASSISTANT")

    print("Powered by Knowledge Graph RAG")

    print("=" * 60)

    print("\nConnecting to Neo4j AuraDB...")

    with get_driver() as driver:

        driver.verify_connectivity()

        print("Connection successful!")

        print("\nEnter your government scheme question.")

        print("Type 'exit' to close the application.")

        while True:

            question = input(
                "\nAsk a question: "
            ).strip()

            if question.lower() == "exit":

                print("\nApplication closed safely.")

                break

            if not question:

                continue

            try:

                print("\nProcessing your question...")

                output = run_pipeline(
                    question,
                    driver
                )

                display_results(output)

                save_output(output)

            except Exception as error:

                print("\nPipeline execution failed:")

                print(str(error))


if __name__ == "__main__":

    try:

        main()

    except (KeyboardInterrupt, EOFError):

        print("\nApplication closed safely.")
