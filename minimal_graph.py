# state define
from typing import Dict, List, Optional, TypedDict
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
import uuid

# State (same as yours)
class CodingState(TypedDict):
    task: str
    files: Dict[str, str]
    planned_changes: List[Dict]
    last_diff: str
    test_exit_code: int
    fix_attempts: int
    final_status: Optional[str]
    max_retries: int
    error_type: Optional[str]

# Nodes (with fixes)
def planner_node(state: CodingState) -> dict:
    print("  [planner] running...")
    # If we already have an error_type == "import error", we add a second plan step
    if state.get("error_type") == "import error":
        return {
            "planned_changes": [
                {"file": "requirements.txt", "description": "add tenacity"},
                {"file": "src/math_utils.py", "description": "add divide function"}
            ]
        }
    return {
        "planned_changes": [{"file": "src/math_utils.py", "description": "add divide function"}]
    }

def editor_node(state: CodingState) -> dict:
    print("  [editor] running...")
    files = state.get("files", {})
    # Simulate writing the divide function
    files["src/math_utils.py"] = """def divide(a, b):
    if b == 0:
        raise ValueError("Cannot divide by zero")
    return a / b
"""
    # If second plan includes requirements.txt, update it
    if any(c["file"] == "requirements.txt" for c in state["planned_changes"]):
        files["requirements.txt"] = "tenacity==8.2.0"
    diff = "--- a/src/math_utils.py\n+++ b/src/math_utils.py\n+def divide..."
    return {
        "files": files,
        "last_diff": diff,
        "fix_attempts": state.get("fix_attempts", 0) + 1
    }

def tester_node(state: CodingState) -> dict:
    print("  [tester] running...")
    attempt = state["fix_attempts"]
    if attempt == 1:
        # First edit – no requirements.txt → import error
        return {"test_exit_code": 1, "error_type": "import error"}
    elif attempt == 2:
        # After adding requirements.txt, test passes
        return {"test_exit_code": 0, "error_type": None}
    else:
        return {"test_exit_code": 1}

def critic_node(state: CodingState) -> dict:
    print("  [critic] running...")
    return {}  # routing based on state

def finalizer_node(state: CodingState) -> dict:
    print("  [finalizer] running...")
    return {"final_status": "success"}

# Routing
def routing_after_critic(state: CodingState) -> str:
    if state["test_exit_code"] == 0:
        print("  [routing] tests passed -> finalizer")
        return "finalizer"
    elif state["fix_attempts"] >= state["max_retries"]:
        print("  [routing] max retries reached -> END")
        return END
    elif state.get("error_type") == "import error":
        print("  [routing] import error -> planner")
        return "planner"
    else:
        print("  [routing] tests failed -> editor (retry)")
        return "editor"

# Build graph
builder = StateGraph(CodingState)
builder.add_node("planner", planner_node)
builder.add_node("editor", editor_node)
builder.add_node("tester", tester_node)
builder.add_node("critic", critic_node)
builder.add_node("finalizer", finalizer_node)

builder.set_entry_point("planner")
builder.add_edge("planner", "editor")
builder.add_edge("editor", "tester")
builder.add_edge("tester", "critic")
builder.add_conditional_edges("critic", routing_after_critic)
builder.add_edge("finalizer", END)

memory = MemorySaver()
app = builder.compile(checkpointer=memory)

# Initial state
initial_state = {
    "task": "Add divide function to math_utils.py",
    "files": {},
    "planned_changes": [],
    "last_diff": "",
    "test_exit_code": -1,
    "fix_attempts": 0,
    "final_status": None,
    "max_retries": 2,
    "error_type": None,
}

thread_id = str(uuid.uuid4())
config = {"configurable": {"thread_id": thread_id}}

print("=== Running graph ===")
for event in app.stream(initial_state, config):
    print(event)
print("=== Final state ===")
print(app.get_state(config).values)