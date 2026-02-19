"""
Task Manager REST API - Backend Tier
Flask application serving as the middle tier in a 3-tier architecture.

Endpoints:
  GET    /api/health       - Health check for Kubernetes probes
  GET    /api/tasks        - List all tasks
  POST   /api/tasks        - Create a new task
  GET    /api/tasks/<id>   - Get a specific task
  PUT    /api/tasks/<id>   - Update a task
  DELETE /api/tasks/<id>   - Delete a task
  GET    /api/stats        - Task statistics
"""

import os
import logging
from datetime import datetime
from flask import Flask, request, jsonify
from flask_cors import CORS
import psycopg2
from psycopg2.extras import RealDictCursor

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

app = Flask(__name__)
CORS(app)

VALID_STATUSES = {"pending", "in_progress", "completed"}
VALID_PRIORITIES = {"low", "medium", "high"}


def get_db_connection():
    """Create a database connection using environment variables."""
    return psycopg2.connect(
        host=os.environ.get("DB_HOST", "postgres-service"),
        port=os.environ.get("DB_PORT", "5432"),
        database=os.environ.get("POSTGRES_DB", "taskdb"),
        user=os.environ.get("POSTGRES_USER", "taskuser"),
        password=os.environ.get("POSTGRES_PASSWORD", "taskpass123"),
        cursor_factory=RealDictCursor,
    )


def serialize_task(task):
    """Convert task dict to JSON-serializable format."""
    result = dict(task)
    for key, value in result.items():
        if isinstance(value, datetime):
            result[key] = value.isoformat()
    return result


def validate_task_data(data, require_title=True):
    """Validate task input data. Returns (cleaned_data, error_message)."""
    if not data:
        return None, "No data provided"
    if require_title and "title" not in data:
        return None, "Title is required"
    if "title" in data and (not isinstance(data["title"], str) or len(data["title"].strip()) == 0):
        return None, "Title must be a non-empty string"
    if "title" in data and len(data["title"]) > 255:
        return None, "Title must be 255 characters or less"
    if "status" in data and data["status"] not in VALID_STATUSES:
        return None, f"Status must be one of: {', '.join(VALID_STATUSES)}"
    if "priority" in data and data["priority"] not in VALID_PRIORITIES:
        return None, f"Priority must be one of: {', '.join(VALID_PRIORITIES)}"
    return data, None


# ── Health Check ─────────────────────────────────────────
@app.route("/api/health", methods=["GET"])
def health_check():
    """Health check verifying API and database connectivity."""
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT 1")
        cur.close()
        conn.close()
        return jsonify(
            {"status": "healthy", "service": "task-manager-api", "database": "connected"}
        ), 200
    except Exception as e:
        logger.error("Health check failed: %s", e)
        return jsonify(
            {"status": "unhealthy", "service": "task-manager-api", "database": "disconnected", "error": str(e)}
        ), 503


# ── GET /api/tasks ───────────────────────────────────────
@app.route("/api/tasks", methods=["GET"])
def get_tasks():
    """List all tasks, newest first."""
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT * FROM tasks ORDER BY created_at DESC")
        tasks = cur.fetchall()
        cur.close()
        conn.close()
        return jsonify([serialize_task(t) for t in tasks]), 200
    except Exception as e:
        logger.error("Error fetching tasks: %s", e)
        return jsonify({"error": str(e)}), 500


# ── POST /api/tasks ──────────────────────────────────────
@app.route("/api/tasks", methods=["POST"])
def create_task():
    """Create a new task."""
    data, error = validate_task_data(request.get_json(), require_title=True)
    if error:
        return jsonify({"error": error}), 400

    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO tasks (title, description, status, priority) VALUES (%s, %s, %s, %s) RETURNING *",
            (
                data["title"].strip(),
                data.get("description", ""),
                data.get("status", "pending"),
                data.get("priority", "medium"),
            ),
        )
        task = cur.fetchone()
        conn.commit()
        cur.close()
        conn.close()
        logger.info("Task created: %s - %s", task["id"], task["title"])
        return jsonify(serialize_task(task)), 201
    except Exception as e:
        logger.error("Error creating task: %s", e)
        return jsonify({"error": str(e)}), 500


# ── GET /api/tasks/<id> ─────────────────────────────────
@app.route("/api/tasks/<int:task_id>", methods=["GET"])
def get_task(task_id):
    """Get a single task by ID."""
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT * FROM tasks WHERE id = %s", (task_id,))
        task = cur.fetchone()
        cur.close()
        conn.close()
        if task is None:
            return jsonify({"error": "Task not found"}), 404
        return jsonify(serialize_task(task)), 200
    except Exception as e:
        logger.error("Error fetching task %s: %s", task_id, e)
        return jsonify({"error": str(e)}), 500


# ── PUT /api/tasks/<id> ─────────────────────────────────
@app.route("/api/tasks/<int:task_id>", methods=["PUT"])
def update_task(task_id):
    """Update an existing task. Only provided fields are updated."""
    data, error = validate_task_data(request.get_json(), require_title=False)
    if error:
        return jsonify({"error": error}), 400

    try:
        update_fields = []
        values = []
        for field in ["title", "description", "status", "priority"]:
            if field in data:
                val = data[field].strip() if isinstance(data[field], str) else data[field]
                update_fields.append(f"{field} = %s")
                values.append(val)

        if not update_fields:
            return jsonify({"error": "No valid fields to update"}), 400

        values.append(task_id)
        query = f"UPDATE tasks SET {', '.join(update_fields)} WHERE id = %s RETURNING *"

        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute(query, values)
        task = cur.fetchone()
        conn.commit()
        cur.close()
        conn.close()

        if task is None:
            return jsonify({"error": "Task not found"}), 404

        logger.info("Task updated: %s", task_id)
        return jsonify(serialize_task(task)), 200
    except Exception as e:
        logger.error("Error updating task %s: %s", task_id, e)
        return jsonify({"error": str(e)}), 500


# ── DELETE /api/tasks/<id> ───────────────────────────────
@app.route("/api/tasks/<int:task_id>", methods=["DELETE"])
def delete_task(task_id):
    """Delete a task by ID."""
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("DELETE FROM tasks WHERE id = %s RETURNING id", (task_id,))
        deleted = cur.fetchone()
        conn.commit()
        cur.close()
        conn.close()
        if deleted is None:
            return jsonify({"error": "Task not found"}), 404
        logger.info("Task deleted: %s", task_id)
        return jsonify({"message": f"Task {task_id} deleted successfully"}), 200
    except Exception as e:
        logger.error("Error deleting task %s: %s", task_id, e)
        return jsonify({"error": str(e)}), 500


# ── GET /api/stats ───────────────────────────────────────
@app.route("/api/stats", methods=["GET"])
def get_stats():
    """Get aggregated task statistics."""
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("""
            SELECT
                COUNT(*) as total,
                COUNT(*) FILTER (WHERE status = 'pending') as pending,
                COUNT(*) FILTER (WHERE status = 'in_progress') as in_progress,
                COUNT(*) FILTER (WHERE status = 'completed') as completed,
                COUNT(*) FILTER (WHERE priority = 'high') as high_priority,
                COUNT(*) FILTER (WHERE priority = 'medium') as medium_priority,
                COUNT(*) FILTER (WHERE priority = 'low') as low_priority
            FROM tasks
        """)
        stats = cur.fetchone()
        cur.close()
        conn.close()
        return jsonify(dict(stats)), 200
    except Exception as e:
        logger.error("Error fetching stats: %s", e)
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    logger.info("Starting Task Manager API on port 5000...")
    app.run(host="0.0.0.0", port=5000, debug=False)
