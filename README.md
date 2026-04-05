# Deva: AI Admin Chatbot for Academic Project System

Welcome to **Deva**, the smart Admin Assistant designed to streamline the management of an Academic Project System. This chatbot allows administrators to manage students, supervisors, teams, and academic projects seamlessly via natural language.

---

## 🚀 Key Features and Capabilities

Deva spans across various crucial domains of the project system. You can issue conversational commands to perform complex operations interactively:

### 1. Student Management
- Create, Update, and Remove student records.
- Retrieve detailed single student records or search contextually by partial name matching.
- Activate or Deactivate student enrollment statuses dynamically.

### 2. Supervisor Management 
- Create, Update, and Remove supervisor profiles.
- Approve or Reject supervisor accounts (manage ACTIVE/INACTIVE statuses).
- Retrieve details for a specific supervisor or list all supervisors.

### 3. Team Management
- Create Teams by instantly bringing together a group of students and a leader.
- View all currently active teams in the system.
- Approve team formations safely.
- Delete and modify team compositions.
- Re-assign existing projects to distinct teams overriding old assignments.

### 4. Project Management
- **Create**: Add new projects associating them interactively with teams and supervisors.
- **Update**: Edit details like Project Title, Description, and Stage Status natively via conversational command.
- **Delete**: Remove stale or incorrectly formatted projects safely utilizing our intuitive `Confirmation UI`. Deleting a project will safely nullify its associations natively in the database.
- Assign existing supervisors to projects or review the active workload/projects scaling assigned to them.
  
### 5. Instant Analytics
Need metrics on the go?
- "How many students are enrolled?"
- "What's the total count of supervisors?"
- "Give me the total active projects."

---

## 🌟 Interactive "Pro" User Experience

Deva goes beyond just typing raw IDs constraints. We baked in professional UI/UX traits straight into the chatbot to make project administration safer and heavily accessible:

- **Interactive Item Selection (Dropdown UI)**: If you instruct Deva to assign resources but forget their exact IDs, Deva dynamically pauses and conjures an inline multi-select UI snippet. You can checkmark the correct Students or Supervisors physically from the UI.
- **Fail-Safe Deletion (Confirmation UI)**: When attempting destructive actions (Removing a Student, Deleting a Project or Team), Deva protects your data. Instead of blindly executing commands, Deva explicitly prompts you with **Yes/No interactive buttons**. The execution is completely paused securely awaiting your final confirmation.

---

## ⚙️ Technical Working (Architecture)

This application is built merging an Agentic paradigm inside a classic API backend:

- **Frontend (React.js)**: Responsible for rendering the Markdown chat, extracting custom actions like `[ACTION: SELECT_STUDENTS]` or `[ACTION: CONFIRM_DELETE]`, and morphing them into beautiful widgets (Checkboxes, Action Buttons).
- **Backend (FastAPI)**: Serves static REST nodes (`/api/students`, `/api/supervisors`) for dropdown hydration and exposing the `/chat` WebSocket-style endpoint.
- **Chatbot Engine (LangGraph + LangChain)**: Powered by `llama-3.3-70b-versatile` over Groq. State mapping and memory instances are localized per active admin session.
- **Database (PostgreSQL)**: Connected via `psycopg2`.

---

## 👨‍💻 Quick Setup Guide

### Backend
1. Traverse into the `backend/` directory.
2. Ensure you have your `venv` active and dependencies loaded.
3. Supply required `.env` attributes (`GROQ_API_KEY`, and DB variables `DB_HOST`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`).
4. Execute: `python -m uvicorn main:app --reload --port 8000`

### Frontend
1. Traverse into the `frontend/` directory.
2. Install JS dependencies: `npm install`
3. Bring up the frontend framework: `npm run dev`
4. Access the web interface typically at `http://localhost:5173`. Wait for the Database Entities hook to resolve, insert your ephemeral Session ID and start managing!
