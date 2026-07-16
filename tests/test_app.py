import pytest

from app import create_app
from extensions import db
from models.user import User
from models.task import Task


@pytest.fixture()
def client(tmp_path):
    app = create_app(
        {
            "TESTING": True,
            "JWT_SECRET_KEY": "test-secret-key",
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'test.db'}",
            # Keep rate limit simple for tests
            "RATELIMIT_ENABLED": False,
        }
    )
    with app.app_context():
        db.create_all()
    yield app.test_client()
    with app.app_context():
        db.session.remove()
        db.drop_all()


def register_and_login(client, email):
    response = client.post(
        "/auth/register",
        json={"email": email, "password": "Strong-pass-123"},
    )
    assert response.status_code == 201
    response = client.post(
        "/auth/login",
        json={"email": email, "password": "Strong-pass-123"},
    )
    assert response.status_code == 200
    return response.get_json()


# ── Auth Tests ────────────────────────────────────────────────────────

def test_registration_validation(client):
    # Bad email
    res = client.post("/auth/register", json={"email": "bademail", "password": "Strong-pass-123"})
    assert res.status_code == 400
    
    # Short password
    res = client.post("/auth/register", json={"email": "test@example.com", "password": "short"})
    assert res.status_code == 400
    
    # No uppercase
    res = client.post("/auth/register", json={"email": "test@example.com", "password": "weak-pass-123"})
    assert res.status_code == 400

    # No digit
    res = client.post("/auth/register", json={"email": "test@example.com", "password": "Strong-password"})
    assert res.status_code == 400
    
    # Duplicate email
    client.post("/auth/register", json={"email": "test@example.com", "password": "Strong-pass-123"})
    res = client.post("/auth/register", json={"email": "test@example.com", "password": "Strong-pass-123"})
    assert res.status_code == 409


def test_login_failure(client):
    client.post("/auth/register", json={"email": "test@example.com", "password": "Strong-pass-123"})
    
    # Wrong password
    res = client.post("/auth/login", json={"email": "test@example.com", "password": "Wrong-pass-123"})
    assert res.status_code == 401
    
    # Non-existent user
    res = client.post("/auth/login", json={"email": "nobody@example.com", "password": "Strong-pass-123"})
    assert res.status_code == 401


def test_refresh_token(client):
    auth_data = register_and_login(client, "test@example.com")
    refresh_token = auth_data["refresh_token"]
    
    res = client.post(
        "/auth/refresh",
        headers={"Authorization": f"Bearer {refresh_token}"}
    )
    assert res.status_code == 200
    assert "access_token" in res.get_json()
    
    # Try refresh with access token (should fail)
    res = client.post(
        "/auth/refresh",
        headers={"Authorization": f"Bearer {auth_data['access_token']}"}
    )
    assert res.status_code in (401, 422) # jwt_required handles this


# ── Task Tests ────────────────────────────────────────────────────────

def test_task_crud_edge_cases(client):
    auth_data = register_and_login(client, "owner@example.com")
    headers = {"Authorization": f"Bearer {auth_data['access_token']}"}

    # Empty title
    res = client.post("/tasks/", headers=headers, json={"title": ""})
    assert res.status_code == 400
    
    # Title too long
    res = client.post("/tasks/", headers=headers, json={"title": "A" * 121})
    assert res.status_code == 400

    # Invalid priority
    res = client.post("/tasks/", headers=headers, json={"title": "Test", "priority": "urgent"})
    assert res.status_code == 400

    # Bad due date
    res = client.post("/tasks/", headers=headers, json={"title": "Test", "due_date": "not-a-date"})
    assert res.status_code == 400


def test_task_pagination(client):
    auth_data = register_and_login(client, "owner@example.com")
    headers = {"Authorization": f"Bearer {auth_data['access_token']}"}

    # Create 25 tasks
    for i in range(25):
        client.post("/tasks/", headers=headers, json={"title": f"Task {i}"})
        
    # Get page 1, size 20 (default)
    res = client.get("/tasks/", headers=headers)
    assert res.status_code == 200
    data = res.get_json()
    assert len(data["tasks"]) == 20
    assert data["total"] == 25
    assert data["page"] == 1
    
    # Get page 2, size 20
    res = client.get("/tasks/?page=2", headers=headers)
    assert res.status_code == 200
    data = res.get_json()
    assert len(data["tasks"]) == 5
    assert data["page"] == 2
    
    # Custom size
    res = client.get("/tasks/?page=1&per_page=10", headers=headers)
    data = res.get_json()
    assert len(data["tasks"]) == 10
    
    # Sort
    res = client.get("/tasks/?sort_by=title&sort_order=desc", headers=headers)
    data = res.get_json()
    # It sorts by id asc for secondary sort, so title desc works, but we just check the structure here
    assert data["total"] == 25


def test_users_cannot_modify_each_others_tasks(client):
    owner_token = register_and_login(client, "owner@example.com")["access_token"]
    other_token = register_and_login(client, "other@example.com")["access_token"]
    owner_headers = {"Authorization": f"Bearer {owner_token}"}
    other_headers = {"Authorization": f"Bearer {other_token}"}

    response = client.post(
        "/tasks/", headers=owner_headers, json={"title": "Private task"}
    )
    task_id = response.get_json()["task"]["id"]

    response = client.patch(
        f"/tasks/{task_id}", headers=other_headers, json={"completed": True}
    )
    assert response.status_code == 403
    
    response = client.delete(
        f"/tasks/{task_id}", headers=other_headers
    )
    assert response.status_code == 403


def test_task_lifecycle_and_due_date(client):
    token = register_and_login(client, "owner@example.com")["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    response = client.post(
        "/tasks/",
        headers=headers,
        json={
            "title": "Ship portfolio project",
            "description": "Add a README",
            "priority": "high",
            "due_date": "2030-01-15",
        },
    )
    assert response.status_code == 201
    task = response.get_json()["task"]
    assert task["due_date"] == "2030-01-15"

    response = client.patch(
        f"/tasks/{task['id']}", headers=headers, json={"completed": True}
    )
    assert response.status_code == 200
    assert response.get_json()["task"]["completed"] is True

    response = client.get("/tasks/", headers=headers)
    assert response.status_code == 200
    tasks = response.get_json()["tasks"]
    assert tasks[0]["due_date"] == "2030-01-15"
