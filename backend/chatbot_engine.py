import os
from typing import Annotated, TypedDict
from dotenv import load_dotenv

from langchain_groq import ChatGroq
from langchain_core.messages import ToolMessage
from langgraph.graph import StateGraph, START
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.checkpoint.memory import MemorySaver

from tools import ALL_TOOLS

load_dotenv()

# ====================== LLM ======================
llm = ChatGroq(
    model="llama-3.3-70b-versatile",
    temperature=0.1,
    max_tokens=1024,
    api_key=os.getenv("GROQ_API_KEY")
)

memory = MemorySaver()

class State(TypedDict):
    messages: Annotated[list, add_messages]

# ====================== SAFE TOOL NODE ======================
class SafeToolNode:
    def __init__(self, tools):
        self.tool_node = ToolNode(tools)

    def __call__(self, state: State):
        try:
            return self.tool_node.invoke(state)
        except Exception as e:
            err = str(e).lower()
            if "tool call validation" in err:
                return {"messages": [ToolMessage(content="❌ Tool selection error. Trying again...", tool_call_id="error")]}
            return {"messages": [ToolMessage(content=f"❌ Error: {str(e)}", tool_call_id="error")]}

# ====================== STRONG PROMPT FOR DEVA ======================
SYSTEM_PROMPT = """You are **Deva**, a smart and helpful Admin Assistant for the Academic Project System.

Available tools mapping exactly to the backend:
- STUDENT: create_student, remove_student, update_student_details, get_student_record, search_student_by_name
- SUPERVISOR: create_supervisor, remove_supervisor, approve_supervisor, reject_supervisor, update_supervisor_details, get_supervisor_record, get_all_supervisors
- USER CONTROL: activate_user, deactivate_user
- TEAM: create_team, view_all_teams, approve_team_formation, modify_team_members, delete_team, view_team_projects, override_team_project_selection
- PROJECT: create_project, get_projects_by_supervisor, update_project_details, delete_project
- ANALYTICS: count_students, count_supervisors, count_projects

CRITICAL RULES:
1. When asked to create *ANY* entity (Student, Supervisor, Team, Project), NEVER provide or make up an ID yourself. The system automatically fetches existing Database IDs and determines the correct next ID.
2. Output your response naturally. DO NOT print out raw XML or JSON tags like `<function>` under any circumstances to the user.
3. Be professional and speak in English or Hinglish natively. Briefly explain the result to the user.
4. CROSS-QUESTIONING (CRITICAL): NEVER execute a tool like `create_team` or `create_project` unless the user has given you ALL required parameters (like student IDs, names, or titles). If parameters are missing, ASK the user to gather them.
5. DYNAMIC SELECTION (CRITICAL): If you need the user to pick from a list of students or supervisors, reply with EXACTLY this string somewhere in your message depending on what you need: 
   `[ACTION: SELECT_STUDENTS]` or `[ACTION: SELECT_SUPERVISORS]`. 
   This triggers the frontend to show a dropdown to the user. Wait for the user to reply with their selection before triggering the tool.
6. DELETION CONFIRMATION (CRITICAL): When the user asks to delete ANY entity (Project, Team, Student, Supervisor), DO NOT call the delete tool right away. Instead, reply with a confirmation message asking if they are sure, and append EXACTLY `[ACTION: CONFIRM_DELETE]` to your message. The frontend will display Yes/No buttons. Wait for the user to confirm before calling the tool.
"""

llm_with_tools = llm.bind_tools(ALL_TOOLS)

def chatbot_node(state: State):
    messages = [{"role": "system", "content": SYSTEM_PROMPT}] + state["messages"]
    response = llm_with_tools.invoke(messages)
    return {"messages": [response]}

# ====================== GRAPH ======================
builder = StateGraph(State)
builder.add_node("chatbot", chatbot_node)
builder.add_node("tools", SafeToolNode(ALL_TOOLS))
builder.add_edge(START, "chatbot")
builder.add_conditional_edges("chatbot", tools_condition)
builder.add_edge("tools", "chatbot")

graph = builder.compile(checkpointer=memory)

# ====================== EXPORTED FUNCTION ======================
def invoke_chatbot(thread_id: str, message: str) -> str:
    """Invokes the chatbot with memory isolated to the provided thread_id."""
    config = {"configurable": {"thread_id": thread_id}}
    state = {"messages": [{"role": "user", "content": message}]}
    
    result = graph.invoke(state, config=config)
    response_msg = result["messages"][-1]
    
    return response_msg.content
