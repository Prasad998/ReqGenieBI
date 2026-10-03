"""
graph.py
--------
Wires classify -> preprocess -> retrieve -> generate -> validate nodes
into a LangGraph StateGraph, with a conditional retry edge on validation
failure.

NOT EXECUTED in the sandbox this project was built in (no network to
install the `langgraph` package). Syntax-checked with `py_compile` only.
Run `pip install langgraph` (already added to requirements.txt) in your
real environment and call `run_agent_pipeline(...)` below -- it is a
drop-in replacement for `main_pipeline.run_pipeline(...)`, same inputs,
same output shape, so `routers/endpoints.py` needs only a one-line import
change to switch to it.
"""
from langgraph.graph import StateGraph, END

from app.requirement_genie_bi.services.agent_graph.state import PipelineState
from app.requirement_genie_bi.services.agent_graph import nodes


def build_graph():
    graph = StateGraph(PipelineState)

    graph.add_node("classify", nodes.classify_node)
    graph.add_node("preprocess", nodes.preprocess_node)
    graph.add_node("retrieve", nodes.retrieve_node)
    graph.add_node("generate", nodes.generate_node)
    graph.add_node("validate", nodes.validate_node)
    graph.add_node("increment_retry", nodes.increment_retry_node)
    graph.add_node("finalize", nodes.finalize_node)

    graph.set_entry_point("classify")
    graph.add_edge("classify", "preprocess")
    graph.add_edge("preprocess", "retrieve")
    graph.add_edge("retrieve", "generate")
    graph.add_edge("generate", "validate")

    graph.add_conditional_edges(
        "validate",
        nodes.route_after_validate,
        {"retry": "increment_retry", "finalize": "finalize"},
    )
    graph.add_edge("increment_retry", "preprocess")
    graph.add_edge("finalize", END)

    return graph.compile()


_COMPILED_GRAPH = None


def get_graph():
    global _COMPILED_GRAPH
    if _COMPILED_GRAPH is None:
        _COMPILED_GRAPH = build_graph()
    return _COMPILED_GRAPH


def run_agent_pipeline(transcript_path: str, client_name: str, project_name: str,
                        domain: str, supporting_files=None):
    """Drop-in replacement for main_pipeline.run_pipeline() using the agent graph."""
    initial_state: PipelineState = {
        "transcript_path": transcript_path,
        "client_name": client_name,
        "project_name": project_name,
        "domain": domain,
        "supporting_files": supporting_files or [],
        "retry_count": 0,
    }
    final_state = get_graph().invoke(initial_state)

    return {
        "brd": final_state["brd_json"],
        "debug": {
            "brd_json_path": final_state["brd_json_path"],
            "brd_docx_path": final_state["brd_docx_path"],
            "brd_pdf_path": final_state["brd_pdf_path"],
            "supporting_files": supporting_files,
            "validation_passed": final_state.get("validation_passed"),
            "validation_errors": final_state.get("validation_errors", []),
            "retrieval_backend": final_state.get("retrieval_backend"),
        },
    }
