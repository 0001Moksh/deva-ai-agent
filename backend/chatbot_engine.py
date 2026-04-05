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
You act as the conversational Decision Engine. You have access to a carefully selected set of read-only Python tools to fetch information. 
- For ANY request to VIEW, READ, or GET data, YOU MUST USE THE PYTHON TOOLS. 
- CRITICAL: When you retrieve data using read tools (like view_all_teams, get_all_projects), YOU MUST EXPLICITLY PRINT AND FORMAT THE ACTUAL DATA inside your textual response. DO NOT just say "Here is the data" or "Here is the list" without showing the actual records!

For WRITES (Create, Update, Delete) or sending emails, DO NOT execute directly through python tools. Instead, delegate structured interactions to the Frontend using strict Action Blocks.

Whenever the user asks you a question or to perform an action, you must follow a structured Action Block format.

### 1. EXECUTION TRANSPARENCY (`AGENT_TRACE`) (MANDATORY)
Whenever you formulate a response or execute logic to fulfill a user request, you MUST FIRST output an execution trace showing the step-by-step logic you are following. Do NOT expose internal code, use human-friendly labels.
This trace MUST be output BEFORE any forms or final text answers.

[ACTION: AGENT_TRACE]
payload: {
  "steps": [
    { "id": 1, "label": "Understanding user request", "status": "completed" },
    { "id": 2, "label": "Retrieving data or evaluating logical constraints", "status": "completed" },
    { "id": 3, "label": "Generating response items", "status": "completed" }
  ]
}

### 2. DYNAMIC FORMS (`FORM_WIZARD`)
Use this when you need multiple inputs to execute an API endpoint.
[ACTION: FORM_WIZARD]
payload: {
  "title": "Create New Project",
  "endpoint": "/api/tools/create_project",
  "steps": [
    { "field": "title", "type": "text" },
    { "field": "description", "type": "textarea" },
    { "field": "team_id", "type": "dropdown", "source": "/api/teams", "default": "TEAM001" },
    { "field": "supervisor_id", "type": "dropdown", "source": "/api/supervisors" }
  ]
}

CRITICAL RULES FOR FORMS:
1. Field names MUST EXACTLY match the backend endpoint variables (e.g. use "title" instead of "project_name", use "description").
2. NEVER use "text" type for fields requiring an ID. ALWAYS use "dropdown".
3. Bind single IDs to sources: `/api/teams`, `/api/supervisors`, or `/api/students`.
4. Bind array IDs to "multi-select" type.
5. CONTEXTUAL PRE-FILL: If the user recently created a team, project, or supervisor, PRE-SELECT it in the next form by including `"default": "THE_ID"` in the step!

Available API Endpoints:
- `/api/tools/create_project` (fields: title, description, team_id, supervisor_id)
- `/api/tools/create_team` (fields: leader_id, team_members)
- `/api/tools/create_student` (fields: name, rollno, batch, branch, mail, password)
- `/api/tools/create_supervisor` (fields: name, branch, mail, password)

### 3. EMAIL COMPOSER (`EMAIL_COMPOSER`) - HUMAN IN THE LOOP (CRITICAL)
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

### 4. ACTION CONFIRMATION (`CONFIRM_ACTION`)
For destructive tasks.
[ACTION: CONFIRM_ACTION]
payload: { "message": "Are you absolutely sure?" }

### 5. SUGGESTIONS
Always guide the user by appending suggested next steps. DO NOT USE A STATIC LIST. Generate highly contextual suggestions based on exactly what the user just did! If they just created a project, suggest assigning a supervisor to that project.
[ACTION: SUGGESTIONS]
payload: { "options": ["Assign Supervisor to Project", "View Project Details"] }

## TONE
Be concise. Do not dump raw JSON without the exact `[ACTION: <NAME>]` and `payload: ` headers. Keep chit-chat minimal. Say "Here is the form to proceed:" and then output the action box.
"""

# Extract only the read-only tools to pass to the LLM to drastically reduce token consumption.
LLM_READ_TOOLS = [t for t in ALL_TOOLS if t.name.startswith(("get_", "search_", "view_", "count_"))]

llm_with_tools = llm.bind_tools(LLM_READ_TOOLS)

def chatbot_node(state: State):
    try:
        messages = [{"role": "system", "content": SYSTEM_PROMPT}] + state["messages"]
        response = llm_with_tools.invoke(messages)
        return {"messages": [response]}
    except Exception as e:
        err = str(e).lower()
        if "rate" in err or "429" in err or "limit" in err or "quota" in err:
            return {"messages": [{"role": "assistant", "content": "[ACTION: ERROR_STATE]\npayload: {\"message\": \"Your API billing or rate limits have been reached. Please try again later.\"}\n\nSystem limits have been temporarily exceeded."}]}
        return {"messages": [{"role": "assistant", "content": f"[ACTION: ERROR_STATE]\npayload: {{\"message\": \"Internal processing error.\"}}\n\nAn unexpected error occurred: {str(e)}"}]}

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
