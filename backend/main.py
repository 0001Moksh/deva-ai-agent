from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import os

from chatbot_engine import invoke_chatbot
from tools import get_db_connection

app = FastAPI(title="Admin Chatbot API")

# Allow Vercel frontend + localhost during local development.
raw_origins = os.getenv(
    "FRONTEND_ORIGINS",
    "https://deva-ai-agent.vercel.app,http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000",
)
allowed_origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class ChatRequest(BaseModel):
    user_id: str
    message: str

class ChatResponse(BaseModel):
    response: str

@app.get("/")
def read_root():
    return {"status": "ok", "message": "Deva Admin Chatbot API Ready"}

@app.post("/chat", response_model=ChatResponse)
def chat_endpoint(request: ChatRequest):
    """
    Standard chat endpoint where the user posts a message and a user_id (for session threading).
    LangGraph manages the conversational memory based on the user_id.
    """
    try:
        answer = invoke_chatbot(request.user_id, request.message)
        return ChatResponse(response=answer)
    except Exception as e:
        return ChatResponse(response=f"❌ **API Error Encountered**: The AI model or system threw an exception.\n\n`{str(e)}`")

@app.get("/api/students")
def get_students():
    conn = None
    cur = None
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT student_id, name FROM students ORDER BY name")
        rows = cur.fetchall()
        return [{"id": row[0], "name": row[1]} for row in rows]
    except Exception as e:
        return {"error": str(e)}
    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()

@app.get("/api/supervisors")
def get_supervisors():
    conn = None
    cur = None
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT supervisor_id, name FROM supervisor ORDER BY name")
        rows = cur.fetchall()
        return [{"id": row[0], "name": row[1]} for row in rows]
    except Exception as e:
        return {"error": str(e)}
    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()
