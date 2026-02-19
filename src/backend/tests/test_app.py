"""
Unit tests for Task Manager API.
Uses unittest.mock to mock database connections so tests
run without a real PostgreSQL instance.
"""

import json
import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import app, validate_task_data


@pytest.fixture
def client():
    """Create a Flask test client."""
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


# ── Validation Tests ─────────────────────────────────────

class TestValidation:
    def test_validate_valid_task(self):
        data, error = validate_task_data({"title": "Test Task"})
        assert error is None
        assert data["title"] == "Test Task"

    def test_validate_missing_title(self):
        data, error = validate_task_data({"description": "No title"})
        assert data is None
        assert "Title is required" in error

    def test_validate_empty_title(self):
        data, error = validate_task_data({"title": ""})
        assert data is None
        assert "non-empty" in error

    def test_validate_title_too_long(self):
        data, error = validate_task_data({"title": "x" * 256})
        assert data is None
        assert "255" in error

    def test_validate_invalid_status(self):
        data, error = validate_task_data({"title": "Test", "status": "invalid"})
        assert data is None
        assert "Status must be" in error

    def test_validate_invalid_priority(self):
        data, error = validate_task_data({"title": "Test", "priority": "critical"})
        assert data is None
        assert "Priority must be" in error

    def test_validate_valid_status_and_priority(self):
        data, error = validate_task_data(
            {"title": "Test", "status": "in_progress", "priority": "high"}
        )
        assert error is None

    def test_validate_no_data(self):
        data, error = validate_task_data(None)
        assert data is None
        assert "No data" in error

    def test_validate_partial_update_no_title_required(self):
        data, error = validate_task_data({"status": "completed"}, require_title=False)
        assert error is None


# ── Health Check Tests ───────────────────────────────────

class TestHealthCheck:
    @patch("app.get_db_connection")
    def test_health_healthy(self, mock_conn, client):
        mock_cursor = MagicMock()
        mock_conn.return_value.cursor.return_value = mock_cursor

        response = client.get("/api/health")
        data = json.loads(response.data)

        assert response.status_code == 200
        assert data["status"] == "healthy"
        assert data["database"] == "connected"

    @patch("app.get_db_connection")
    def test_health_unhealthy(self, mock_conn, client):
        mock_conn.side_effect = Exception("Connection refused")

        response = client.get("/api/health")
        data = json.loads(response.data)

        assert response.status_code == 503
        assert data["status"] == "unhealthy"


# ── Task CRUD Tests ──────────────────────────────────────

SAMPLE_TASK = {
    "id": 1,
    "title": "Test Task",
    "description": "A test task",
    "status": "pending",
    "priority": "medium",
    "created_at": datetime(2026, 1, 1, 12, 0, 0),
    "updated_at": datetime(2026, 1, 1, 12, 0, 0),
}


class TestGetTasks:
    @patch("app.get_db_connection")
    def test_get_tasks_success(self, mock_conn, client):
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = [SAMPLE_TASK]
        mock_conn.return_value.cursor.return_value = mock_cursor

        response = client.get("/api/tasks")
        data = json.loads(response.data)

        assert response.status_code == 200
        assert len(data) == 1
        assert data[0]["title"] == "Test Task"

    @patch("app.get_db_connection")
    def test_get_tasks_empty(self, mock_conn, client):
        mock_cursor = MagicMock()
        mock_cursor.fetchall.return_value = []
        mock_conn.return_value.cursor.return_value = mock_cursor

        response = client.get("/api/tasks")
        data = json.loads(response.data)

        assert response.status_code == 200
        assert len(data) == 0

    @patch("app.get_db_connection")
    def test_get_tasks_db_error(self, mock_conn, client):
        mock_conn.side_effect = Exception("DB Error")

        response = client.get("/api/tasks")
        assert response.status_code == 500


class TestCreateTask:
    @patch("app.get_db_connection")
    def test_create_task_success(self, mock_conn, client):
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = SAMPLE_TASK
        mock_conn.return_value.cursor.return_value = mock_cursor

        response = client.post(
            "/api/tasks",
            data=json.dumps({"title": "Test Task", "priority": "medium"}),
            content_type="application/json",
        )
        data = json.loads(response.data)

        assert response.status_code == 201
        assert data["title"] == "Test Task"

    def test_create_task_no_title(self, client):
        response = client.post(
            "/api/tasks",
            data=json.dumps({"description": "No title"}),
            content_type="application/json",
        )
        assert response.status_code == 400

    def test_create_task_empty_body(self, client):
        response = client.post(
            "/api/tasks",
            data=json.dumps({}),
            content_type="application/json",
        )
        assert response.status_code == 400

    def test_create_task_invalid_status(self, client):
        response = client.post(
            "/api/tasks",
            data=json.dumps({"title": "Test", "status": "wrong"}),
            content_type="application/json",
        )
        assert response.status_code == 400


class TestGetTask:
    @patch("app.get_db_connection")
    def test_get_task_found(self, mock_conn, client):
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = SAMPLE_TASK
        mock_conn.return_value.cursor.return_value = mock_cursor

        response = client.get("/api/tasks/1")
        data = json.loads(response.data)

        assert response.status_code == 200
        assert data["id"] == 1

    @patch("app.get_db_connection")
    def test_get_task_not_found(self, mock_conn, client):
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = None
        mock_conn.return_value.cursor.return_value = mock_cursor

        response = client.get("/api/tasks/999")
        assert response.status_code == 404


class TestUpdateTask:
    @patch("app.get_db_connection")
    def test_update_task_success(self, mock_conn, client):
        updated = {**SAMPLE_TASK, "status": "completed"}
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = updated
        mock_conn.return_value.cursor.return_value = mock_cursor

        response = client.put(
            "/api/tasks/1",
            data=json.dumps({"status": "completed"}),
            content_type="application/json",
        )
        data = json.loads(response.data)

        assert response.status_code == 200
        assert data["status"] == "completed"

    def test_update_task_no_fields(self, client):
        response = client.put(
            "/api/tasks/1",
            data=json.dumps({}),
            content_type="application/json",
        )
        assert response.status_code == 400


class TestDeleteTask:
    @patch("app.get_db_connection")
    def test_delete_task_success(self, mock_conn, client):
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = {"id": 1}
        mock_conn.return_value.cursor.return_value = mock_cursor

        response = client.delete("/api/tasks/1")
        assert response.status_code == 200

    @patch("app.get_db_connection")
    def test_delete_task_not_found(self, mock_conn, client):
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = None
        mock_conn.return_value.cursor.return_value = mock_cursor

        response = client.delete("/api/tasks/999")
        assert response.status_code == 404


# ── Stats Tests ──────────────────────────────────────────

class TestStats:
    @patch("app.get_db_connection")
    def test_get_stats_success(self, mock_conn, client):
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = {
            "total": 5,
            "pending": 3,
            "in_progress": 1,
            "completed": 1,
            "high_priority": 2,
            "medium_priority": 2,
            "low_priority": 1,
        }
        mock_conn.return_value.cursor.return_value = mock_cursor

        response = client.get("/api/stats")
        data = json.loads(response.data)

        assert response.status_code == 200
        assert data["total"] == 5
        assert data["pending"] == 3
