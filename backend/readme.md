# Deva Admin Chatbot Backend

This backend powers a LangGraph-based AI agent for an academic project management system. It acts as an intelligent admin assistant that can understand user requests, interact with a PostgreSQL database through tools, and return structured responses that can be rendered by a frontend UI.

The system is designed for real-world academic workflows such as managing students, supervisors, teams, and projects.

## 🎥 Demo

[![Watch Demo](./assests/demo_thumbnail.png)](https://youtu.be/0pHoy_wq7CM?si=MUfqvPJFOjGMC1i0)

## 1. What this agent does

This project is not just a simple chatbot. It is an agentic backend that combines:

- a conversational LLM layer,
- a LangGraph execution graph,
- tool calling for database operations,
- a FastAPI server for frontend integration,
- memory-based conversation handling.

In simple terms, when a user asks something like:

- "Show me all projects"
- "Create a new team"
- "Find unassigned students"
- "Assign a supervisor to a project"

The agent decides whether it should respond directly or use one of the available tools to fetch or modify data.

## 2. Architecture overview

![LangGraph Agent Flow](assests/langgrahp.png)

### Core flow

1. A user sends a message through the frontend or API.
2. The FastAPI backend receives the request.
3. The message is passed into the LangGraph workflow.
4. The LLM node interprets the request.
5. If the request needs data, the agent uses a tool node to query the PostgreSQL database.
6. The results are sent back through the workflow and returned to the user.

This creates a loop where the agent can reason, call tools, and continue until it has a final answer.

## 3. Main technical components

### A. FastAPI backend

The API layer is implemented in [main.py](main.py).

It exposes endpoints such as:

- `/` → health check
- `/chat` → main conversational endpoint
- `/api/students` → list students
- `/api/supervisors` → list supervisors
- `/api/teams` → list teams
- `/api/projects` → list projects
- `/api/unassigned_projects` → list unassigned projects
- `/api/tools/{tool_name}` → execute backend tools dynamically

This makes the backend suitable for both web UI integration and direct API usage.

### B. LangGraph agent orchestration

The agent orchestration logic is implemented in [chatbot_engine.py](chatbot_engine.py).

Key ideas:

- `StateGraph` defines the execution workflow.
- A `chatbot` node handles reasoning with the LLM.
- A `tools` node executes callable tools.
- `tools_condition` controls whether the workflow should continue to tool execution.
- `MemorySaver` provides conversational memory using `thread_id`.

This is the heart of the agent system.

### C. Tool layer

The tool layer is implemented in [tools.py](tools.py).

It contains many database-backed tools for academic operations. The tools are exposed to the LLM through LangChain tool bindings.

#### Student management tools

- create student
- remove student
- update student details
- get student record
- search student by name
- get students without team

#### Supervisor management tools

- create supervisor
- remove supervisor
- approve supervisor
- reject supervisor
- update supervisor details
- get supervisor record
- get all supervisors
- get unassigned supervisors
- search supervisor by name

#### Team management tools

- create team
- view all teams
- approve team formation
- modify team members
- delete team
- view team projects
- override team project selection

#### Project management tools

- create project
- get projects by supervisor
- assign supervisor to project
- update project details
- get all projects
- get unassigned projects
- delete project

#### Analytics tools

- count students
- count supervisors
- count projects

### D. Database connection layer

The system uses PostgreSQL through `psycopg2`.

The database connection is handled in [tools.py](tools.py) using environment variables such as:

- `DB_HOST`
- `DB_PORT`
- `DB_NAME`
- `DB_USER`
- `DB_PASSWORD`

## 4. How the agent thinks

The system follows a structured decision process:

1. Understand the user's request.
2. Decide whether the request is informational or operational.
3. If data is needed, call the appropriate tool.
4. Return the result in a user-friendly response.
5. If the task requires multiple steps, continue the loop.

The system is also guided by a strong system prompt that teaches the agent to:

- use tools for database lookups,
- avoid direct hallucinated answers when data exists,
- return action blocks for UI-driven operations,
- provide suggestions based on the current context.

## 5. API design summary

### Main chat endpoint

- Method: `POST`
- Route: `/chat`
- Request body:

```json
{
  "user_id": "user123",
  "message": "Show me all projects"
}
```

### Response

```json
{
  "response": "...agent-generated answer..."
}
```

## 6. Environment variables

Create a `.env` file in the backend folder with values similar to:

```env
GROQ_API_KEY=your_groq_api_key
DB_HOST=your_database_host
DB_PORT=5432
DB_NAME=your_database_name
DB_USER=your_database_user
DB_PASSWORD=your_database_password
FRONTEND_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

## 7. Installation and run instructions

### Step 1: Install dependencies

```bash
pip install -r requirements.txt
```

### Step 2: Run the backend

```bash
uvicorn main:app --reload
```

The API will be available at:

- http://localhost:8000
- http://localhost:8000/docs for FastAPI Swagger documentation

## 8. Project structure

```text
backend/
├── main.py
├── chatbot_engine.py
├── tools.py
├── requirements.txt
├── assests/
│   └── langgrahp.png
└── readme.md
```

## 9. Why this project is impressive

This backend demonstrates strong software engineering skills in:

- AI agent design,
- LangGraph workflow orchestration,
- tool calling with LLMs,
- database integration,
- API development,
- backend architecture for real products.

It is a good example of an AI-powered system that goes beyond a basic chatbot and behaves more like a decision-making assistant.

## 10. Summary

This project is an intelligent academic admin assistant built with:

- FastAPI
- LangGraph
- LangChain tools
- Groq LLM
- PostgreSQL
- Python

It is a strong foundation for building production-grade AI agents for enterprise and academic workflows.

If you want to showcase this project professionally, this backend is a solid example of agentic AI, backend integration, and practical tool-use architecture.
