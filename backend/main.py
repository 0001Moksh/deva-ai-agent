from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from chatbot_engine import invoke_chatbot
from tools import get_db_connection

app = FastAPI(title="Admin Chatbot API")

# Update CORS if needed for specific domains
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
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
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT student_id, name FROM students ORDER BY name")
        rows = cur.fetchall()
        return [{"id": row[0], "name": row[1]} for row in rows]
    except Exception as e:
        return {"error": str(e)}
    finally:
        cur.close()
        conn.close()

@app.get("/api/supervisors")
def get_supervisors():
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT supervisor_id, name FROM supervisor ORDER BY name")
        rows = cur.fetchall()
        return [{"id": row[0], "name": row[1]} for row in rows]
    except Exception as e:
        return {"error": str(e)}
    finally:
        cur.close()
        conn.close()
