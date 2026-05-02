# state define
from typing import Dict, List, Optional, TypedDict
class CodingState(TypedDict):
    task: str
    files: Dict[str, str]                 # path -> content
    planned_changes: List[Dict]           # list of {file, description}
    last_diff: str
    test_exit_code: int                   # 0 = pass, 1 = fail
    fix_attempts: int
    final_status: Optional[str]



#nodes
# Simulates planner: decides which file to change
def planner_node(state: CodingState) -> dict:
    print("  [planner] running...")
    # Hardcoded for our example: edit src/math_utils.py
    return {
        "planned_changes": [{"file": "src/math_utils.py", "description": "add divide function"}]
    }

# Simulates editor: creates a diff and modifies files
def editor_node(state: CodingState) -> dict:
    print("  [editor] running...")
    # Hardcoded: add the divide function
    new_content = """def divide(a, b):
    if b == 0:
        raise ValueError("Cannot divide by zero")
    return a / b
"""
    files = state.get("files", {})
    files["src/math_utils.py"] = new_content
    diff = "--- a/src/math_utils.py\n+++ b/src/math_utils.py\n+def divide(a, b):..."
    return {
        "files": files,
        "last_diff": diff,
        "fix_attempts": state.get("fix_attempts", 0) + 1
    }

# Simulates tester: runs "pytest" (hardcoded to pass on first attempt)
def tester_node(state: CodingState) -> dict:
    print("  [tester] running...")
    # Hardcoded success for first attempt; you can change to 1 to simulate failure
    # We'll use a simple counter based on fix_attempts
    if state["fix_attempts"] == 1:
        exit_code = 0  # passes on first try
    else:
        exit_code = 1  # would fail on retry (just for demo)
    return {"test_exit_code": exit_code}

# Simulates critic: decides next step based on test outcome
def critic_node(state: CodingState) -> dict:
    print("  [critic] running...")
    # No state change, just routing decision in conditional edge
    return {}  # no updates

def finalizer_node(state: CodingState) -> dict:
    print("  [finalizer] running...")
    return {"final_status": "success"}



#graph 
from langgraph.graph import END

def routing_after_critic(state: CodingState) -> str:
    if state["test_exit_code"] == 0:
        print("  [routing] tests passed -> finalizer")
        return "finalizer"
    elif state["fix_attempts"] >= 3:
        print("  [routing] max retries reached -> END")
        return END
    else:
        print("  [routing] tests failed -> editor (retry)")
        return "editor"



#build graph

from langgraph.graph import StateGraph
from langgraph.checkpoint.memory import MemorySaver

builder = StateGraph(CodingState)

# Add nodes
builder.add_node("planner", planner_node)
builder.add_node("editor", editor_node)
builder.add_node("tester", tester_node)
builder.add_node("critic", critic_node)
builder.add_node("finalizer", finalizer_node)

#Edges
builder.set_entry_point("planner")

builder.add_edge("planner", "editor")
builder.add_edge("editor", "tester")
builder.add_edge("tester", "critic")
builder.add_conditional_edges("critic", routing_after_critic)
builder.add_edge("finalizer", END)

# Compile with checkpointer
memory = MemorySaver()
app = builder.compile(checkpointer=memory)


#run the graph
import uuid

# Initial state
initial_state = {
    "task": "Add divide function to math_utils.py",
    "files": {},   # empty – we'll simulate reading from disk later
    "planned_changes": [],
    "last_diff": "",
    "test_exit_code": -1,
    "fix_attempts": 0,
    "final_status": None,
}

thread_id = str(uuid.uuid4())
config = {"configurable": {"thread_id": thread_id}}

print("=== Running graph ===")
for event in app.stream(initial_state, config):
    print(event)  # each event is {node_name: node_output}
print("=== Final state ===")
final_state = app.get_state(config)
print(final_state.values)