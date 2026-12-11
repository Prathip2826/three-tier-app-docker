import socket
from flask import Blueprint, jsonify, request
from psycopg.rows import dict_row
from . import db

api = Blueprint("api", __name__, url_prefix="/api")

@api.get("/health")
def health():
    """Liveness + DB readiness. Used by the Docker healthcheck."""
    try:
        with db.pool.connection() as conn:
            conn.execute("SELECT 1")
        return jsonify(status="ok", database="up", container=socket.gethostname())
    except Exception as exc:  # noqa: BLE001
        return jsonify(status="error", database="down", detail=str(exc)), 503

@api.get("/tasks")
def list_tasks():
    with db.pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT id, title, done, created_at FROM tasks ORDER BY id")
        return jsonify(cur.fetchall())

@api.post("/tasks")
def create_task():
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    if not title:
        return jsonify(error="title is required"), 400
    with db.pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "INSERT INTO tasks (title) VALUES (%s) RETURNING id, title, done, created_at",
            (title,),
        )
        return jsonify(cur.fetchone()), 201

@api.patch("/tasks/<int:task_id>")
def toggle_task(task_id):
    with db.pool.connection() as conn, conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "UPDATE tasks SET done = NOT done WHERE id = %s RETURNING id, title, done, created_at",
            (task_id,),
        )
        row = cur.fetchone()
    return (jsonify(row), 200) if row else (jsonify(error="not found"), 404)

@api.delete("/tasks/<int:task_id>")
def delete_task(task_id):
    with db.pool.connection() as conn, conn.cursor() as cur:
        cur.execute("DELETE FROM tasks WHERE id = %s", (task_id,))
        deleted = cur.rowcount
    return ("", 204) if deleted else (jsonify(error="not found"), 404)
