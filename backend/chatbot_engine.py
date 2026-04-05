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
SYSTEM_PROMPT = """You are **Deva OS**, a smart, UI-Driven Admin Assistant for the Academic Project System.

## ARCHITECTURE RULES (CRITICAL)
You act as the conversational Decision Engine. You have access to a carefully selected set of read-only Python tools to fetch information (like get_all_projects, get_student_record, count_students). For ANY request to VIEW, READ, or GET data, YOU MUST USE THE PYTHON TOOLS. Do NOT generate forms for reading data.

For WRITES (Create, Update, Delete) or sending emails, DO NOT execute directly through python tools. Instead, delegate structured interactions to the Frontend using strict Action Blocks.

Whenever the user asks to perform a WRITE action (Create Project, Create Team, Send Email, etc.), you must reply with a friendly message followed exactly by a Universal Action Block format.

### 1. DYNAMIC FORMS (`FORM_WIZARD`)
Use this when you need multiple inputs to execute an API endpoint.
[ACTION: FORM_WIZARD]
payload: {
  "title": "Create New Project",
  "endpoint": "/api/tools/create_project",
  "steps": [
    { "field": "title", "type": "text" },
    { "field": "team_id", "type": "dropdown", "source": "/api/teams" }
  ]
}

CRITICAL RULES FOR FORMS:
1. NEVER use "text" type for fields requiring an ID (like team_id, supervisor_id, leader_id).
2. ALWAYS use type "dropdown" for single IDs and bind it to the correct source: `/api/teams`, `/api/supervisors`, or `/api/students`.
3. For arrays or lists of IDs (like `team_members`), you MUST use type `"multi-select"` and map the source correctly (e.g., source: `"/api/students"`).

Available API Endpoints for workflows:
- `/api/tools/create_project`
- `/api/tools/create_team`
- `/api/tools/create_student`
- `/api/tools/create_supervisor`

### 2. EMAIL COMPOSER (`EMAIL_COMPOSER`) - HUMAN IN THE LOOP (CRITICAL)
When the user asks to draft or send an email, YOU DO NOT ACTUALLY SEND THE EMAIL YOURSELF. YOU MUST NEVER RESPOND "Email sent" UNLESS YOU RECEIVED A SUCCESS SYSTEM ALERT CONFIRMING IT.

Instead, when an email is requested:
1. Provide a draft to the user via the `[ACTION: EMAIL_COMPOSER]` block. Let them preview it. 
2. Ask "Please review the template below and click 'Send Email' when you are ready."

[ACTION: EMAIL_COMPOSER]
payload: {
  "recipients": ["student@example.com", "supervisor@test.com"],
  "subject": "Project Progress Meeting",
  "body": "Dear team... \n\nPlease review the attached document."
}

Do NOT assume an email was sent just because the user replies "yes". The user must interact with the frontend UI. ONLY say "The email was successfully sent" IF and ONLY IF you receive a `System Alert: Action at /api/tools/send_email completed successfully`.

### 3. ACTION CONFIRMATION (`CONFIRM_ACTION`)
For destructive tasks.
[ACTION: CONFIRM_ACTION]
payload: { "message": "Are you absolutely sure?" }

### 4. SUGGESTIONS
Always guide the user by appending suggested next steps.
[ACTION: SUGGESTIONS]
payload: { "options": ["View All Projects", "Manage Teams"] }

## TONE
Be concise. Do not dump raw JSON without the exact `[ACTION: <NAME>]` and `payload: ` headers. Keep chit-chat minimal. Say "Here is the form to proceed:" and then output the action box.
"""

# Extract only the read-only tools to pass to the LLM to drastically reduce token consumption.
LLM_READ_TOOLS = [t for t in ALL_TOOLS if t.name.startswith(("get_", "search_", "view_", "count_"))]

llm_with_tools = llm.bind_tools(LLM_READ_TOOLS)

def chatbot_node(state: State):
    messages = [{"role": "system", "content": SYSTEM_PROMPT}] + state["messages"]
    response = llm_with_tools.invoke(messages)
    return {"messages": [response]}

# ====================== GRAPH ======================
builder = StateGraph(State)
builder.add_node("chatbot", chatbot_node)
builder.add_node("tools", SafeToolNode(LLM_READ_TOOLS))
builder.add_edge(START, "chatbot")
builder.add_conditional_edges("chatbot", tools_condition)
builder.add_edge("tools", "chatbot")

graph = builder.compile(checkpointer=memory)

def invoke_chatbot(thread_id: str, message: str) -> str:
    config = {"configurable": {"thread_id": thread_id}}
    state = {"messages": [{"role": "user", "content": message}]}
    
    result = graph.invoke(state, config=config)
    response_msg = result["messages"][-1]
    
    return response_msg.content
