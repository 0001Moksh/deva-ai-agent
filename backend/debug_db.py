import os
from dotenv import load_dotenv
import psycopg2

load_dotenv()

def debug():
    try:
        conn = psycopg2.connect(
            host=os.getenv("DB_HOST", "db.gegitouudreljigwrcjv.supabase.co"),
            port=os.getenv("DB_PORT", "5432"),
            database=os.getenv("DB_NAME", "postgres"),
            user=os.getenv("DB_USER", "postgres"),
            password=os.getenv("DB_PASSWORD", "dpg_project@2026")
        )
        cur = conn.cursor()
        print("Connected.")
        
        try:
            print("Running view_all_teams query...")
            cur.execute("SELECT t.team_id, t.leader_id, s.name as leader_name, t.project_id, t.team_complete_status, t.team_length FROM team t LEFT JOIN students s ON t.leader_id = s.student_id ORDER BY t.team_id")
            rows = cur.fetchall()
            print("ROWS FETCHED:", rows)
        except Exception as e:
            print("QUERY ERROR:", e)
            
        cur.close()
        conn.close()
    except Exception as e:
        print("CONNECTION ERROR:", e)

if __name__ == "__main__":
    debug()
