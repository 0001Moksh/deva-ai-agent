from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import os

from chatbot_engine import invoke_chatbot
from tools import get_db_connection, ALL_TOOLS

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
        cur.execute("SELECT supervisor_id, name, branch FROM supervisor ORDER BY name")
        rows = cur.fetchall()
        return [{"id": row[0], "name": f"{row[1]} (Dept: {row[2]})"} for row in rows]
    except Exception as e:
        return {"error": str(e)}
    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()

@app.get("/api/teams")
def get_teams():
    conn = None
    cur = None
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("""
            SELECT t.team_id, s.name as leader_name, t.team_length
            FROM team t
            LEFT JOIN students s ON t.leader_id = s.student_id
            ORDER BY t.created_at DESC
        """)
        rows = cur.fetchall()
        return [{"id": row[0], "name": f"{row[0]} - Leader: {row[1]} ({row[2]} Members)"} for row in rows]
    except Exception as e:
        return {"error": str(e)}
    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()

from fastapi import Body

@app.post("/api/tools/{tool_name}")
def execute_dynamic_tool(tool_name: str, arguments: dict = Body(...)):
    if tool_name == "send_email":
        try:
            import smtplib
            from email.mime.text import MIMEText
            from email.mime.multipart import MIMEMultipart
            
            sender = os.getenv("MAIL_FROM")
            username = os.getenv("MAIL_USERNAME")
            password = os.getenv("MAIL_PASSWORD")
            host = os.getenv("MAIL_HOST", "smtp.gmail.com")
            port = int(os.getenv("MAIL_PORT", 587))
            
            raw_recipients = arguments.get("recipients", "")
            if isinstance(raw_recipients, str):
                recipients = [r.strip() for r in raw_recipients.split(",") if r.strip()]
            else:
                recipients = raw_recipients
                
            msg = MIMEMultipart()
            msg['From'] = sender
            msg['To'] = ", ".join(recipients)
            msg['Subject'] = arguments.get("subject", "No Subject")
            msg.attach(MIMEText(arguments.get("body", ""), 'plain'))
            
            server = smtplib.SMTP(host, port)
            server.starttls()
            server.login(username, password)
            server.send_message(msg)
            server.quit()
            
            return {"message": "Email sent to SMTP relay successfully."}
        except Exception as e:
            return {"error": f"Failed to send email: {str(e)}"}
        
    tool_map = {t.name: t for t in ALL_TOOLS}
    if tool_name not in tool_map:
        return {"error": f"Tool {tool_name} not found"}
        
    try:
        res = tool_map[tool_name].invoke(arguments)
        return {"message": res}
    except Exception as e:
        return {"error": str(e)}
