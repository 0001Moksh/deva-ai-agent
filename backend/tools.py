import json
import re
import psycopg2
import os
from dotenv import load_dotenv
from typing import Optional
from langchain_core.tools import tool

load_dotenv()

# ====================== DATABASE CONNECTION ======================
def get_db_connection():
    return psycopg2.connect(
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT", "5432"),
        database=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
    )

# ====================== ID GENERATOR ======================
def generate_next_id(conn, table_name, id_column, default_prefix):
    """Dynamically generates the next ID by querying the existing records and inferring the running pattern."""
    cur = conn.cursor()
    try:
        cur.execute(f"SELECT {id_column} FROM {table_name}")
        rows = cur.fetchall()
        if not rows:
            return f"{default_prefix}001"
        
        highest_num = 0
        best_prefix = default_prefix
        max_len = 3
        
        for row in rows:
            val = row[0]
            if not val: continue
            
            # Match formats like S2024001 or STU001 or SUP100
            match = re.match(r"^([A-Za-z_]+)(\d+)$", val)
            if match:
                prefix = match.group(1)
                num_str = match.group(2)
                num_val = int(num_str)
                if num_val >= highest_num:
                    highest_num = num_val
                    best_prefix = prefix
                    max_len = max(max_len, len(num_str))
                    
        next_num = highest_num + 1
        return f"{best_prefix}{str(next_num).zfill(max_len)}"
    finally:
        cur.close()


# ====================== TOOLS ======================

# --- STUDENT ---
@tool
def create_student(name: str, rollno: str, batch: str, branch: str, mail: str, password: str) -> str:
    """Create a new student. Do not provide a student ID manually, the system auto-generates it."""
    conn = get_db_connection()
    student_id = generate_next_id(conn, "students", "student_id", "STU")
    cur = conn.cursor()
    try:
        cur.execute(
            """
            INSERT INTO students (student_id, name, rollno, batch, branch, mail, password,
                                  enroll_status, create_at, otp_verified, performance_score)
            VALUES (%s, %s, %s, %s, %s, %s, %s, 'PENDING', NOW(), false, 100.0)
            RETURNING student_id
            """,
            (student_id, name, rollno, batch, branch, mail, password)
        )
        conn.commit()
        return f"✅ Student '{name}' created successfully! Auto-generated ID: {student_id}"
    except Exception as e:
        conn.rollback()
        return f"❌ Failed to create student: {str(e)}"
    finally:
        cur.close()
        conn.close()

@tool
def remove_student(student_id: str) -> str:
    """Remove a student by ID."""
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM students WHERE student_id = %s RETURNING name", (student_id,))
        row = cur.fetchone()
        if row:
            conn.commit()
            return f"✅ Student '{row[0]}' (ID: {student_id}) removed successfully."
        return f"❌ Student with ID '{student_id}' not found."
    except Exception as e:
        conn.rollback()
        return f"❌ Failed to remove student: {str(e)}"
    finally:
        cur.close()
        conn.close()

@tool
def update_student_details(student_id: str, field_to_update: str, new_value: str) -> str:
    """Update details of a student."""
    allowed_fields = ["name", "rollno", "batch", "branch", "mail", "enroll_status"]
    if field_to_update not in allowed_fields:
        return f"❌ Invalid field. Allowed fields: {', '.join(allowed_fields)}"
    
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        query = f"UPDATE students SET {field_to_update} = %s WHERE student_id = %s RETURNING name"
        cur.execute(query, (new_value, student_id))
        row = cur.fetchone()
        if row:
            conn.commit()
            return f"✅ Student '{row[0]}' (ID: {student_id}) updated successfully."
        return f"❌ Student with ID '{student_id}' not found."
    except Exception as e:
        conn.rollback()
        return f"❌ Failed to update student: {str(e)}"
    finally:
        cur.close()
        conn.close()

@tool
def get_student_record(student_id: str) -> str:
    """Get the record/details of a single student by ID."""
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT student_id, name, rollno, batch, branch, mail, enroll_status FROM students WHERE student_id = %s", (student_id,))
        row = cur.fetchone()
        if not row:
            return f"❌ Student with ID '{student_id}' not found."
        student = dict(zip(["student_id", "name", "rollno", "batch", "branch", "email", "status"], row))
        return json.dumps(student, indent=2)
    except Exception as e:
        return f"❌ Error fetching student record: {str(e)}"
    finally:
        cur.close()
        conn.close()

@tool
def search_student_by_name(name: str) -> str:
    """Search students by name (partial match)."""
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("""
            SELECT student_id, name, rollno, batch, branch, mail, enroll_status 
            FROM students WHERE name ILIKE %s LIMIT 10
        """, (f"%{name}%",))
        rows = cur.fetchall()
        if not rows:
            return f"No student found with name containing '{name}'."
        students = [dict(zip(["student_id", "name", "rollno", "batch", "branch", "email", "status"], row)) for row in rows]
        return json.dumps({"total_found": len(students), "students": students}, indent=2)
    finally:
        cur.close()
        conn.close()

@tool
def get_students_without_team() -> str:
    """Get a list of students who are NOT part of any team (neither as a leader nor as a member)."""
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT leader_id, team_member_array FROM team")
        teams = cur.fetchall()
        assigned_student_ids = set()
        for row in teams:
            leader_id = row[0]
            team_member_array = row[1]
            if leader_id:
                assigned_student_ids.add(leader_id)
            if team_member_array:
                if isinstance(team_member_array, str):
                    try:
                        members = json.loads(team_member_array)
                    except:
                        members = []
                else:
                    members = team_member_array
                if isinstance(members, list):
                    for m in members:
                        assigned_student_ids.add(m)
        
        cur.execute("SELECT student_id, name, rollno, batch, branch, mail FROM students ORDER BY name")
        all_students = cur.fetchall()
        
        unassigned_students = []
        for s in all_students:
            if s[0] not in assigned_student_ids:
                unassigned_students.append(dict(zip(["student_id", "name", "rollno", "batch", "branch", "email"], s)))
        
        if not unassigned_students:
            return "No unassigned students found. All students are part of a team."
        
        return json.dumps({"total_unassigned": len(unassigned_students), "students": unassigned_students}, indent=2)
    except Exception as e:
        return f"❌ Error fetching unassigned students: {str(e)}"
    finally:
        cur.close()
        conn.close()


# --- SUPERVISOR ---
@tool
def create_supervisor(name: str, branch: str, mail: str, password: str) -> str:
    """Create a new supervisor. Do not provide a supervisor ID manually, the system auto-generates it."""
    conn = get_db_connection()
    supervisor_id = generate_next_id(conn, "supervisor", "supervisor_id", "SUP")
    cur = conn.cursor()
    try:
        cur.execute(
            """
            INSERT INTO supervisor (supervisor_id, name, branch, mail, password, enroll_status, create_at, otp_verified, performance_score)
            VALUES (%s, %s, %s, %s, %s, 'INACTIVE', NOW(), false, 100.0)
            RETURNING supervisor_id
            """,
            (supervisor_id, name, branch, mail, password)
        )
        conn.commit()
        return f"✅ Supervisor '{name}' created successfully! Auto-generated ID: {supervisor_id}"
    except Exception as e:
        conn.rollback()
        return f"❌ Failed to create supervisor: {str(e)}"
    finally:
        cur.close()
        conn.close()

@tool
def remove_supervisor(supervisor_id: str) -> str:
    """Remove a supervisor by supervisor ID."""
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM supervisor WHERE supervisor_id = %s RETURNING name", (supervisor_id,))
        row = cur.fetchone()
        if row:
            conn.commit()
            return f"✅ Supervisor '{row[0]}' removed successfully."
        return f"❌ Supervisor not found."
    except Exception as e:
        conn.rollback()
        return f"❌ Failed to remove supervisor: {str(e)}"
    finally:
        cur.close()
        conn.close()

@tool
def approve_supervisor(supervisor_id: str) -> str:
    """Approve a supervisor account (sets status to ACTIVE)."""
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("UPDATE supervisor SET enroll_status = 'ACTIVE' WHERE supervisor_id = %s RETURNING name", (supervisor_id,))
        row = cur.fetchone()
        if row:
            conn.commit()
            return f"✅ Supervisor '{row[0]}' (ID: {supervisor_id}) approved successfully."
        return f"❌ Supervisor not found."
    except Exception as e:
        conn.rollback()
        return f"❌ Failed to approve supervisor: {str(e)}"
    finally:
        cur.close()
        conn.close()

@tool
def reject_supervisor(supervisor_id: str) -> str:
    """Reject a supervisor account (sets status to INACTIVE)."""
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("UPDATE supervisor SET enroll_status = 'INACTIVE' WHERE supervisor_id = %s RETURNING name", (supervisor_id,))
        row = cur.fetchone()
        if row:
            conn.commit()
            return f"✅ Supervisor '{row[0]}' rejected (approval revoked)."
        return f"❌ Supervisor not found."
    except Exception as e:
        conn.rollback()
        return f"❌ Failed to reject supervisor: {str(e)}"
    finally:
        cur.close()
        conn.close()

@tool
def update_supervisor_details(supervisor_id: str, field_to_update: str, new_value: str) -> str:
    """Update details of a supervisor."""
    allowed_fields = ["name", "branch", "mail", "enroll_status"]
    if field_to_update not in allowed_fields:
        return f"❌ Invalid field. Allowed fields: {', '.join(allowed_fields)}"
    
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        query = f"UPDATE supervisor SET {field_to_update} = %s WHERE supervisor_id = %s RETURNING name"
        cur.execute(query, (new_value, supervisor_id))
        row = cur.fetchone()
        if row:
            conn.commit()
            return f"✅ Supervisor '{row[0]}' updated successfully."
        return f"❌ Supervisor not found."
    except Exception as e:
        conn.rollback()
        return f"❌ Failed to update supervisor: {str(e)}"
    finally:
        cur.close()
        conn.close()

@tool
def get_supervisor_record(supervisor_id: str) -> str:
    """Get the record of a single supervisor by ID."""
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT supervisor_id, name, branch, mail, enroll_status FROM supervisor WHERE supervisor_id = %s", (supervisor_id,))
        row = cur.fetchone()
        if not row:
            return f"❌ Supervisor not found."
        supervisor = dict(zip(["supervisor_id", "name", "branch", "mail", "enroll_status"], row))
        return json.dumps(supervisor, indent=2)
    except Exception as e:
        return f"❌ Error fetching supervisor record: {str(e)}"
    finally:
        cur.close()
        conn.close()

@tool
def get_all_supervisors() -> str:
    """List all supervisors in the database."""
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT supervisor_id, name, branch, mail, enroll_status FROM supervisor ORDER BY name")
        rows = cur.fetchall()
        if not rows:
            return "No supervisors found."
        supervisors = [dict(zip(["supervisor_id", "name", "branch", "mail", "enroll_status"], row)) for row in rows]
        return json.dumps({"total": len(supervisors), "supervisors": supervisors}, indent=2)
    except Exception as e:
        return f"❌ Error fetching supervisors: {str(e)}"
    finally:
        cur.close()
        conn.close()

@tool
def get_unassigned_supervisors() -> str:
    """Get a list of supervisors who are NOT currently assigned to any project."""
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("""
            SELECT s.supervisor_id, s.name, s.branch, s.mail 
            FROM supervisor s
            WHERE s.supervisor_id NOT IN (
                SELECT p.supervisor_id 
                FROM project p 
                WHERE p.supervisor_id IS NOT NULL
            )
            ORDER BY s.name
        """)
        rows = cur.fetchall()
        if not rows:
            return "All existing supervisors are assigned to at least one project, or no supervisors exist."
        supervisors = [dict(zip(["supervisor_id", "name", "branch", "mail"], row)) for row in rows]
        return json.dumps({"total_unassigned": len(supervisors), "supervisors": supervisors}, indent=2)
    except Exception as e:
        return f"❌ Error fetching unassigned supervisors: {str(e)}"
    finally:
        cur.close()
        conn.close()

@tool
def search_supervisor_by_name(name: str) -> str:
    """Search for a supervisor by name."""
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT supervisor_id, name, branch, mail, enroll_status FROM supervisor WHERE name ILIKE %s LIMIT 10", (f"%{name}%",))
        rows = cur.fetchall()
        if not rows:
            return f"No supervisor found with name containing '{name}'."
        supervisors = [dict(zip(["supervisor_id", "name", "branch", "mail", "enroll_status"], row)) for row in rows]
        return json.dumps({"total_found": len(supervisors), "supervisors": supervisors}, indent=2)
    except Exception as e:
        return f"❌ Error searching supervisors: {str(e)}"
    finally:
        cur.close()
        conn.close()

# --- USER CONTROL ---
@tool
def activate_user(user_type: str, user_id: str) -> str:
    """Activate a user (Student or Supervisor)."""
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        if user_type.lower() == 'student':
            cur.execute("UPDATE students SET enroll_status = 'ENROLLED' WHERE student_id = %s RETURNING name", (user_id,))
        elif user_type.lower() == 'supervisor':
            cur.execute("UPDATE supervisor SET enroll_status = 'ACTIVE' WHERE supervisor_id = %s RETURNING name", (user_id,))
        else:
            return "❌ Invalid user_type."
            
        row = cur.fetchone()
        if row:
            conn.commit()
            return f"✅ {user_type.capitalize()} '{row[0]}' activated successfully."
        return f"❌ {user_type.capitalize()} not found."
    except Exception as e:
        conn.rollback()
        return f"❌ Failed to activate user: {str(e)}"
    finally:
        cur.close()
        conn.close()

@tool
def deactivate_user(user_type: str, user_id: str) -> str:
    """Deactivate a user (Student or Supervisor)."""
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        if user_type.lower() == 'student':
            cur.execute("UPDATE students SET enroll_status = 'REJECTED' WHERE student_id = %s RETURNING name", (user_id,))
        elif user_type.lower() == 'supervisor':
            cur.execute("UPDATE supervisor SET enroll_status = 'INACTIVE' WHERE supervisor_id = %s RETURNING name", (user_id,))
        else:
            return "❌ Invalid user_type."
            
        row = cur.fetchone()
        if row:
            conn.commit()
            return f"✅ {user_type.capitalize()} '{row[0]}' deactivated successfully."
        return f"❌ {user_type.capitalize()} not found."
    except Exception as e:
        conn.rollback()
        return f"❌ Failed to deactivate user: {str(e)}"
    finally:
        cur.close()
        conn.close()


# --- TEAM ---
@tool
def create_team(leader_id: str, team_members: list[str]) -> str:
    """Create a new team. Passes leader_id and list of member ids. Team ID is auto-generated."""
    conn = get_db_connection()
    team_id = generate_next_id(conn, "team", "team_id", "TEAM")
    cur = conn.cursor()
    try:
        members_json = json.dumps(team_members)
        length = len(team_members) + 1  # includes leader
        cur.execute(
            """
            INSERT INTO team (team_id, leader_id, team_complete_status, team_length, team_member_array, created_at)
            VALUES (%s, %s, false, %s, %s, NOW())
            RETURNING team_id
            """,
            (team_id, leader_id, length, members_json)
        )
        conn.commit()
        return f"✅ Team created successfully! Auto-generated ID: {team_id} and Leader: {leader_id}"
    except Exception as e:
        conn.rollback()
        return f"❌ Failed to create team: {str(e)}"
    finally:
        cur.close()
        conn.close()

@tool
def view_all_teams() -> str:
    """List all teams."""
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT t.team_id, t.leader_id, s.name as leader_name, t.project_id, t.team_complete_status, t.team_length FROM team t LEFT JOIN students s ON t.leader_id = s.student_id ORDER BY t.team_id")
        rows = cur.fetchall()
        if not rows:
            return "No teams found."
        teams = [dict(zip(["team_id", "leader_id", "leader_name", "project_id", "team_complete_status", "team_length"], row)) for row in rows]
        return json.dumps({"total": len(teams), "teams": teams}, indent=2)
    except Exception as e:
        return f"❌ Error fetching teams: {str(e)}"
    finally:
        cur.close()
        conn.close()

@tool
def approve_team_formation(team_id: str) -> str:
    """Approve a team formation."""
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("UPDATE team SET team_complete_status = true WHERE team_id = %s RETURNING team_id", (team_id,))
        row = cur.fetchone()
        if row:
            conn.commit()
            return f"✅ Team (ID: {team_id}) approved successfully."
        return f"❌ Team with ID '{team_id}' not found."
    except Exception as e:
        conn.rollback()
        return f"❌ Failed to approve team: {str(e)}"
    finally:
        cur.close()
        conn.close()

@tool
def modify_team_members(team_id: str, action: str, student_id: str) -> str:
    """Modify team members. Use carefully."""
    return f"To modify members for Team ({team_id}), applying action ({action}) for Student ({student_id}), please use the full Admin Dashboard UI. Advanced JSON Array manipulation is restricted here."

@tool
def delete_team(team_id: str) -> str:
    """Delete a team."""
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM team WHERE team_id = %s RETURNING team_id", (team_id,))
        row = cur.fetchone()
        if row:
            conn.commit()
            return f"✅ Team (ID: {team_id}) deleted successfully."
        return f"❌ Team with ID '{team_id}' not found."
    except Exception as e:
        conn.rollback()
        return f"❌ Failed to delete team: {str(e)}"
    finally:
        cur.close()
        conn.close()

@tool
def view_team_projects(team_id: str) -> str:
    """View projects associated with a team."""
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT project_id, project_tittle, project_description, status FROM project WHERE team_id = %s", (team_id,))
        rows = cur.fetchall()
        if not rows:
            return f"No projects found for Team ID '{team_id}'."
        projects = [dict(zip(["project_id", "project_tittle", "project_description", "status"], row)) for row in rows]
        return json.dumps({"team_id": team_id, "projects": projects}, indent=2)
    except Exception as e:
        return f"❌ Error fetching team projects: {str(e)}"
    finally:
        cur.close()
        conn.close()

@tool
def override_team_project_selection(team_id: str, project_id: str) -> str:
    """Assign a specific existing project to a team."""
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("UPDATE team SET project_id = %s WHERE team_id = %s RETURNING team_id", (project_id, team_id))
        row = cur.fetchone()
        if row:
            cur.execute("UPDATE project SET team_id = %s WHERE project_id = %s", (team_id, project_id))
            conn.commit()
            return f"✅ Project '{project_id}' successfully assigned to Team."
        return f"❌ Team not found."
    except Exception as e:
        conn.rollback()
        return f"❌ Failed to override project selection: {str(e)}"
    finally:
        cur.close()
        conn.close()


# --- PROJECT ---
@tool
def create_project(title: str, description: str, team_id: str, supervisor_id: Optional[str] = None) -> str:
    """Create a new academic project for a team. The project ID is auto-generated."""
    conn = get_db_connection()
    project_id = generate_next_id(conn, "project", "project_id", "PROJ")
    cur = conn.cursor()
    try:
        cur.execute("SELECT form_id FROM form LIMIT 1")
        form_row = cur.fetchone()
        form_id = form_row[0] if form_row else "DEFAULT_FORM"
        
        cur.execute(
            """
            INSERT INTO project (project_id, project_tittle, project_description, status, stage_status, team_id, supervisor_id, form_id, created_at)
            VALUES (%s, %s, %s, 'PENDING', 'SYNOPSIS', %s, %s, %s, NOW())
            RETURNING project_id
            """,
            (project_id, title, description, team_id, supervisor_id, form_id)
        )
        conn.commit()
        return f"✅ Project '{title}' created successfully! Auto-generated ID: {project_id}"
    except Exception as e:
        conn.rollback()
        return f"❌ Failed to create project: {str(e)}"
    finally:
        cur.close()
        conn.close()

@tool
def get_projects_by_supervisor(supervisor_id: str) -> str:
    """Get all projects supervised by a specific supervisor ID."""
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT project_id, project_tittle, status FROM project WHERE supervisor_id = %s", (supervisor_id,))
        rows = cur.fetchall()
        if not rows:
            return f"No projects found for Supervisor ID '{supervisor_id}'."
        projects = [dict(zip(["project_id", "project_tittle", "status"], row)) for row in rows]
        return json.dumps({"supervisor_id": supervisor_id, "total": len(projects), "projects": projects}, indent=2)
    except Exception as e:
        return f"❌ Error fetching projects: {str(e)}"
    finally:
        cur.close()
        conn.close()

@tool
def assign_supervisor_to_project(project_id: str, supervisor_id: str) -> str:
    """Assign an existing supervisor to an existing project."""
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("UPDATE project SET supervisor_id = %s WHERE project_id = %s RETURNING project_tittle", (supervisor_id, project_id))
        row = cur.fetchone()
        if row:
            conn.commit()
            return f"✅ Supervisor {supervisor_id} successfully assigned to project '{row[0]}' (ID: {project_id})."
        return f"❌ Project with ID '{project_id}' not found."
    except Exception as e:
        conn.rollback()
        return f"❌ Failed to assign supervisor to project: {str(e)}"
    finally:
        cur.close()
        conn.close()

@tool
def update_project_details(project_id: str, field_to_update: str, new_value: str) -> str:
    """Update details of a project. Allowed fields: project_tittle, project_description, status, stage_status."""
    allowed_fields = ["project_tittle", "project_description", "status", "stage_status"]
    if field_to_update not in allowed_fields:
        return f"❌ Invalid field. Allowed fields: {', '.join(allowed_fields)}"
    
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        query = f"UPDATE project SET {field_to_update} = %s WHERE project_id = %s RETURNING project_tittle"
        cur.execute(query, (new_value, project_id))
        row = cur.fetchone()
        if row:
            conn.commit()
            return f"✅ Project '{row[0]}' (ID: {project_id}) updated successfully."
        return f"❌ Project with ID '{project_id}' not found."
    except Exception as e:
        conn.rollback()
        return f"❌ Failed to update project: {str(e)}"
    finally:
        cur.close()
        conn.close()

@tool
def get_all_projects() -> str:
    """Get a list of all projects and their basic details."""
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT project_id, project_tittle, status, stage_status, supervisor_id FROM project ORDER BY project_tittle")
        rows = cur.fetchall()
        if not rows:
            return "No projects found in the system."
        
        result_lines = ["📋 All Projects:"]
        for row in rows:
            sup_info = f"Sup: {row[4]}" if row[4] else "Sup: NONE (Unassigned)"
            result_lines.append(f"- Proj ID: {row[0]} | Title: {row[1]} | Status: {row[2]} | Stage: {row[3]} | {sup_info}")
        return "\n".join(result_lines)
    except Exception as e:
        return f"❌ Error fetching projects: {str(e)}"
    finally:
        cur.close()
        conn.close()

@tool
def get_unassigned_projects() -> str:
    """Get a list of projects that currently DO NOT have a supervisor assigned (supervisor_id IS NULL)."""
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT project_id, project_tittle, status, stage_status FROM project WHERE supervisor_id IS NULL ORDER BY project_tittle")
        rows = cur.fetchall()
        if not rows:
            return "No unassigned projects found. All projects have a supervisor."
        
        result_lines = ["📋 Unassigned Projects (No Supervisor):"]
        for row in rows:
            result_lines.append(f"- Proj ID: {row[0]} | Title: {row[1]} | Status: {row[2]} | Stage: {row[3]}")
        return "\n".join(result_lines)
    except Exception as e:
        return f"❌ Error fetching unassigned projects: {str(e)}"
    finally:
        cur.close()
        conn.close()

@tool
def delete_project(project_id: str) -> str:
    """Delete a project."""
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT team_id FROM project WHERE project_id = %s", (project_id,))
        row = cur.fetchone()
        if not row:
            return f"❌ Project with ID '{project_id}' not found."
            
        team_id = row[0]
        cur.execute("DELETE FROM project WHERE project_id = %s RETURNING project_tittle", (project_id,))
        del_row = cur.fetchone()
        if del_row:
            if team_id:
                cur.execute("UPDATE team SET project_id = NULL WHERE team_id = %s", (team_id,))
            conn.commit()
            return f"✅ Project '{del_row[0]}' (ID: {project_id}) deleted successfully."
        return f"❌ Project with ID '{project_id}' not found."
    except Exception as e:
        conn.rollback()
        return f"❌ Failed to delete project: {str(e)}"
    finally:
        cur.close()
        conn.close()


# --- ANALYTICS ---
@tool
def count_students() -> str:
    """Get the total count of students."""
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT COUNT(*) FROM students")
        count = cur.fetchone()[0]
        return f"📊 Total Students: {count}"
    except Exception as e:
        return f"❌ Error counting students: {str(e)}"
    finally:
        cur.close()
        conn.close()

@tool
def count_supervisors() -> str:
    """Get the total count of supervisors."""
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT COUNT(*) FROM supervisor")
        count = cur.fetchone()[0]
        return f"📊 Total Supervisors: {count}"
    except Exception as e:
        return f"❌ Error counting supervisors: {str(e)}"
    finally:
        cur.close()
        conn.close()

@tool
def count_projects() -> str:
    """Get the total count of projects."""
    conn = get_db_connection()
    cur = conn.cursor()
    try:
        cur.execute("SELECT COUNT(*) FROM project")
        count = cur.fetchone()[0]
        return f"📊 Total Projects: {count}"
    except Exception as e:
        return f"❌ Error counting projects: {str(e)}"
    finally:
        cur.close()
        conn.close()

@tool
def generate_email_ui(recipients: list[str], subject: str, body: str) -> str:
    """Generate the UI component for drafting and sending emails. 
    Call this tool when the user asks to send an email. 
    You MUST output the exact return value of this tool verbatim in your conversational response so the UI renders it."""
    payload = {
        "recipients": recipients,
        "subject": subject,
        "body": body
    }
    return f"\n[ACTION: EMAIL_COMPOSER]\npayload: {json.dumps(payload, indent=2)}\n"

ALL_TOOLS = [
    create_student, remove_student, update_student_details, get_student_record, search_student_by_name, get_students_without_team,
    create_supervisor, remove_supervisor, approve_supervisor, reject_supervisor, update_supervisor_details, get_supervisor_record, get_all_supervisors, get_unassigned_supervisors, search_supervisor_by_name,
    activate_user, deactivate_user,
    create_team, view_all_teams, approve_team_formation, modify_team_members, delete_team, view_team_projects, override_team_project_selection,
    create_project, get_all_projects, get_unassigned_projects, get_projects_by_supervisor, assign_supervisor_to_project, update_project_details, delete_project,
    count_students, count_supervisors, count_projects, generate_email_ui
]
