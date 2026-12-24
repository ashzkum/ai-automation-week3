
import json

import streamlit as st

from neo4j_config import get_driver
from kg_rag_pipeline import run_pipeline


# ==================================================
# STEP 1: PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="Tamil Nadu Scheme Assistant",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="expanded"
)


# ==================================================
# STEP 2: CUSTOM CSS
# ==================================================

st.markdown(
    """
    <style>

    .block-container {
        max-width: 1200px;
        padding-top: 2rem;
        padding-bottom: 3rem;
    }

    .app-header {
        background: linear-gradient(
            135deg, #123c3c, #176b5b
        );
        padding: 28px;
        border-radius: 16px;
        color: white;
        margin-bottom: 24px;
    }

    .app-header h1 {
        color: white;
        font-size: 30px;
        margin: 0;
    }

    .app-header p {
        color: #d4e9e3;
        margin-top: 10px;
        font-size: 15px;
    }

    div[data-testid="stMetric"] {
        border: 1px solid rgba(128,128,128,0.25);
        padding: 16px;
        border-radius: 12px;
    }

    div[data-testid="stChatMessage"] {
        border-radius: 12px;
        padding: 12px;
    }

    </style>
    """,
    unsafe_allow_html=True
)


# ==================================================
# STEP 3: NEO4J CONNECTION
# ==================================================

@st.cache_resource
def connect_database():

    driver = get_driver()

    try:

        driver.verify_connectivity()

    except Exception:

        driver.close()

        raise

    return driver


# ==================================================
# STEP 4: GRAPH STATISTICS
# ==================================================

@st.cache_data(ttl=300)
def get_graph_statistics():

    driver = connect_database()

    node_query = """
    MATCH (n:KGNode)
    WHERE n.dataset = $dataset
    RETURN
        count(n) AS nodes,
        count(
            CASE WHEN n:Scheme THEN 1 END
        ) AS schemes
    """

    relationship_query = """
    MATCH (:KGNode)-[r]->(:KGNode)
    WHERE r.dataset = $dataset
    RETURN count(r) AS relationships
    """

    from neo4j_config import get_database

    nodes, _, _ = driver.execute_query(

        node_query,

        dataset="tn_government_schemes",

        database_=get_database(),

        routing_="r"

    )

    relationships, _, _ = driver.execute_query(

        relationship_query,

        dataset="tn_government_schemes",

        database_=get_database(),

        routing_="r"

    )

    return {

        "schemes": nodes[0]["schemes"],

        "nodes": nodes[0]["nodes"],

        "relationships": (
            relationships[0]["relationships"]
        )
    }


# ==================================================
# STEP 5: SESSION STATE
# ==================================================

if "messages" not in st.session_state:

    st.session_state.messages = []

if "selected_question" not in st.session_state:

    st.session_state.selected_question = None


# ==================================================
# STEP 6: DATABASE INITIALIZATION
# ==================================================

try:

    driver = connect_database()

    graph_stats = get_graph_statistics()

    database_connected = True

except Exception:

    database_connected = False

    st.error(
        "Unable to connect to Neo4j AuraDB. "
        "Please check your database connection "
        "and .env configuration."
    )

    st.stop()


# ==================================================
# STEP 7: SIDEBAR
# ==================================================

with st.sidebar:

    st.title("🏛️ KG-RAG Assistant")

    st.caption(
        "Tamil Nadu Government Schemes"
    )

    st.divider()

    st.subheader("System Status")

    if database_connected:

        st.success("Neo4j AuraDB connected")

    st.write("**LLM:** GPT-4o-mini")

    st.write("**Framework:** LangChain")

    st.write("**Database:** Neo4j AuraDB")

    st.write("**Retrieval:** Controlled Cypher")

    st.divider()

    st.subheader("Display Settings")

    show_metrics = st.toggle(
        "Performance metrics",
        value=True
    )

    show_sources = st.toggle(
        "Government sources",
        value=True
    )

    show_evidence = st.toggle(
        "Retrieved evidence",
        value=False
    )

    show_intent = st.toggle(
        "Extracted intent",
        value=False
    )

    show_cypher = st.toggle(
        "Cypher query",
        value=False
    )

    st.divider()

    st.subheader("Suggested Questions")

    suggested_questions = [

        "Which schemes provide subsidies "
        "to farmers in Coimbatore?",

        "What government schemes are "
        "available in Coimbatore?",

        "How much funding is provided under "
        "the Training to Farmers scheme?",

        "Where should I apply for the "
        "Training to Farmers scheme?",

        "How many government schemes "
        "are stored?"

    ]

    for index, question in enumerate(
        suggested_questions
    ):

        if st.button(

            question,

            key=f"suggestion_{index}",

            use_container_width=True

        ):

            st.session_state.selected_question = (
                question
            )

    st.divider()

    if st.button(

        "Clear conversation",

        use_container_width=True

    ):

        st.session_state.messages = []

        st.session_state.selected_question = None

        st.rerun()

    st.caption(
        "Educational Knowledge Graph RAG project."
    )



# ==================================================
# STEP 8: APPLICATION HEADER
# ==================================================

st.html("""
<div class="app-header">
    <h1>Tamil Nadu Government Scheme Assistant</h1>
    <p>Discover government schemes, subsidies, eligibility and application information using Knowledge Graph RAG.</p>
</div>
""")



# ==================================================
# STEP 9: KNOWLEDGE GRAPH METRICS
# ==================================================

col1, col2, col3 = st.columns(3)

with col1:

    st.metric(

        "Government Schemes",

        graph_stats["schemes"]

    )

with col2:

    st.metric(

        "Knowledge Graph Nodes",

        graph_stats["nodes"]

    )

with col3:

    st.metric(

        "Graph Relationships",

        graph_stats["relationships"]

    )

st.divider()


# ==================================================
# STEP 10: DISPLAY RETRIEVED SOURCES
# ==================================================

def display_sources(output):

    sources = output.get("sources", [])

    if not sources:

        return

    with st.expander(

        f"Government Sources ({len(sources)})"

    ):

        for source in sources:

            st.write(

                f"**[{source['citation_id']}] "
                f"{source['scheme_name']}**"

            )

            st.link_button(

                "View Government Source",

                source["source"]

            )

            st.divider()


# ==================================================
# STEP 11: DISPLAY PERFORMANCE METRICS
# ==================================================

def display_performance(output):

    metrics = output.get("metrics", {})

    validation = output.get("validation", {})

    with st.expander("Retrieval and Performance Analytics"):

        col1, col2, col3 = st.columns(3)

        col1.metric(

            "Response Time",

            f"{metrics.get('total_time_seconds', 0):.2f}s"

        )

        col2.metric(

            "Matching Schemes",

            output.get("total_schemes")
            if output.get("total_schemes") is not None
            else "N/A"

        )

        col3.metric(

            "Context Reduction",

            f"{metrics.get('relationship_reduction_percent', 0):.2f}%"

        )

        col4, col5, col6 = st.columns(3)

        col4.metric(

            "Raw Relationships",

            metrics.get("raw_relationships", 0)

        )

        col5.metric(

            "Optimized Facts",

            metrics.get("optimized_facts", 0)

        )

        col6.metric(

            "Evidence Records",

            metrics.get("evidence_records", 0)

        )

        st.divider()

        st.subheader("Execution Time by Stage")

        timings = output.get("timings", {})

        chart_data = [

            {
                "Stage": stage.replace("_", " ").title(),

                "Seconds": duration
            }

            for stage, duration in timings.items()

        ]

        if chart_data:

            st.bar_chart(

                chart_data,

                x="Stage",

                y="Seconds"

            )

        st.divider()

        st.subheader("System Usage")

        st.write(

            "LLM chain invocations:",

            metrics.get("llm_chain_invocations", 0)

        )

        st.write(

            "Neo4j retrieval queries:",

            metrics.get("database_queries", 0)

        )

        st.write(

            "Neo4j database writes:",

            metrics.get("database_writes", 0)

        )

        st.write(

            "Retry attempts:",

            metrics.get("retry_attempts", 0)

        )

        st.divider()

        st.subheader("Citation Validation")

        if validation.get("status") == "passed":

            st.success(
                "Citation reference checks passed."
            )

        else:

            st.error(
                "Citation reference checks failed."
            )

        for warning in validation.get("warnings", []):

            st.warning(warning)

        for error in validation.get("errors", []):

            st.error(error)

        st.caption(

            "Citation validation checks reference "
            "integrity, not full factual accuracy."

        )


# ==================================================
# STEP 12: DISPLAY RETRIEVED EVIDENCE
# ==================================================

def display_evidence(output):

    context = output.get("context", {})

    schemes = context.get("schemes", [])

    if not schemes:

        return

    with st.expander("Retrieved Knowledge Graph Evidence"):

        for scheme in schemes:

            st.subheader(

                f"[{scheme['citation_id']}] "
                f"{scheme['scheme_name']}"

            )

            facts = scheme.get("facts", [])

            if facts:

                st.dataframe(

                    facts,

                    use_container_width=True,

                    hide_index=True

                )

            for evidence_id, evidence in (
                scheme.get("evidence", {}).items()
            ):

                st.markdown(
                    f"**[{evidence_id}]**"
                )

                st.write(evidence["text"])

                st.caption(

                    "Validation status: "

                    + str(
                        evidence.get("validation_status")
                    )

                )

                st.divider()


# ==================================================
# STEP 13: DISPLAY DEBUG INFORMATION
# ==================================================

def display_debug_information(output):

    if show_intent:

        with st.expander("Extracted Search Intent"):

            st.json(
                output.get("intent", {})
            )

    if show_cypher:

        with st.expander("Generated Cypher Query"):

            query = output.get("cypher")

            if query:

                st.code(
                    query,
                    language="cypher"
                )

                st.write("Query parameters:")

                st.json(
                    output.get("parameters", {})
                )

            else:

                st.info(
                    "No graph query was executed."
                )


# ==================================================
# STEP 14: DISPLAY ASSISTANT RESPONSE
# ==================================================

def display_assistant_response(output, index):

    st.markdown(output["answer"])

    status = output.get("status")

    metrics = output.get("metrics", {})

    validation = output.get("validation", {})

    if status == "success":

        st.caption(

            f"Response time: "
            f"{metrics.get('total_time_seconds', 0):.2f}s"

            f" | Citation checks: "

            f"{validation.get('status', 'unknown').upper()}"

        )

    elif status == "validation_failed":

        st.error(
            "The generated answer failed validation."
        )

    if status == "success":

        if show_sources:

            display_sources(output)

        if show_evidence:

            display_evidence(output)

    if show_metrics:

        display_performance(output)

    display_debug_information(output)

    st.download_button(

        label="Download Response JSON",

        data=json.dumps(

            output,

            ensure_ascii=False,

            indent=4

        ),

        file_name=f"kg_rag_response_{index}.json",

        mime="application/json",

        key=f"download_{index}"

    )


# ==================================================
# STEP 15: DISPLAY CONVERSATION HISTORY
# ==================================================

if not st.session_state.messages:

    st.info(

        "Ask a question about government schemes, "
        "subsidies, eligibility or application procedures. "
        "You can also select a suggested question "
        "from the sidebar."

    )

for index, message in enumerate(
    st.session_state.messages
):

    with st.chat_message(message["role"]):

        if message["role"] == "user":

            st.write(message["content"])

        else:

            display_assistant_response(

                message["output"],

                index

            )


# ==================================================
# STEP 16: ACCEPT USER QUESTION
# ==================================================

typed_question = st.chat_input(

    "Ask about a Tamil Nadu government scheme...",

    max_chars=2000

)

question = (

    typed_question

    or st.session_state.selected_question

)

st.session_state.selected_question = None


# ==================================================
# STEP 17: EXECUTE COMPLETE KG-RAG PIPELINE
# ==================================================

if question:

    question = question.strip()

    if question:

        st.session_state.messages.append({

            "role": "user",

            "content": question

        })

        with st.chat_message("user"):

            st.write(question)

        with st.chat_message("assistant"):

            with st.spinner(

                "Searching the knowledge graph "
                "and generating your answer..."

            ):

                try:

                    output = run_pipeline(

                        question,

                        driver

                    )

                except Exception:

                    st.error(

                        "Unable to process your question. "
                        "Please check your API and "
                        "database connections and try again."

                    )

                else:

                    st.session_state.messages.append({

                        "role": "assistant",

                        "output": output

                    })

                    display_assistant_response(

                        output,

                        len(st.session_state.messages) - 1

                    )


# ==================================================
# STEP 18: FOOTER
# ==================================================

st.divider()

st.caption(

    "Powered by LangChain, OpenAI and Neo4j AuraDB. "
    "Information is based on the stored knowledge graph. "
    "Verify current scheme availability and eligibility "
    "with the concerned government department."

)
