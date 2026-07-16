import pytest

from app import create_app
from extensions import db


@pytest.fixture()
def client(tmp_path):
    app = create_app(
        {
            "TESTING": True,
            "JWT_SECRET_KEY": "test-secret-key",
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'test.db'}",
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
        json={"email": email, "password": "strong-pass-123"},
    )
    assert response.status_code == 201
    response = client.post(
        "/auth/login",
        json={"email": email, "password": "strong-pass-123"},
    )
    assert response.status_code == 200
    return response.get_json()["access_token"]


def test_task_lifecycle_and_due_date(client):
    token = register_and_login(client, "owner@example.com")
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
    assert response.get_json()[0]["due_date"] == "2030-01-15"


def test_users_cannot_modify_each_others_tasks(client):
    owner_token = register_and_login(client, "owner@example.com")
    other_token = register_and_login(client, "other@example.com")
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
