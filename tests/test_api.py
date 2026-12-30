from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

import src.app as app_module


@pytest.fixture
def activities(monkeypatch):
    data = {
        "Chess Club": {
            "description": "Play chess",
            "schedule": "Fridays",
            "max_participants": 12,
            "participants": ["existing@example.com"],
        },
        "Art Club": {
            "description": "Make art",
            "schedule": "Thursdays",
            "max_participants": 10,
            "participants": [],
        },
    }
    monkeypatch.setattr(app_module, "activities", data)
    return data


@pytest.fixture
def client(activities):
    with TestClient(app_module.app) as test_client:
        yield test_client


def test_root_redirects_to_static_page(client):
    # Arrange
    expected_location = "/static/index.html"

    # Act
    response = client.get("/", follow_redirects=False)

    # Assert
    assert response.status_code == 307
    assert response.headers["location"] == expected_location


def test_get_activities_returns_activity_details(client, activities):
    # Arrange
    expected = deepcopy(activities)

    # Act
    response = client.get("/activities")

    # Assert
    assert response.status_code == 200
    assert response.json() == expected


def test_signup_adds_participant_to_activity_listing(client):
    # Arrange
    email = "new@example.com"

    # Act
    response = client.post("/activities/Chess%20Club/signup", params={"email": email})
    listing = client.get("/activities")

    # Assert
    assert response.status_code == 200
    assert response.json() == {"message": f"Signed up {email} for Chess Club"}
    assert listing.status_code == 200
    assert listing.json()["Chess Club"]["participants"] == ["existing@example.com", email]
    assert listing.json()["Art Club"]["participants"] == []


def test_unregister_removes_participant_from_activity_listing(client):
    # Arrange
    email = "existing@example.com"

    # Act
    response = client.delete(
        "/activities/Chess%20Club/unregister", params={"email": email}
    )
    listing = client.get("/activities")

    # Assert
    assert response.status_code == 200
    assert response.json() == {"message": f"Unregistered {email} from Chess Club"}
    assert listing.status_code == 200
    assert listing.json()["Chess Club"]["participants"] == []
    assert listing.json()["Art Club"]["participants"] == []


@pytest.mark.parametrize(
    ("method", "path", "email", "status", "detail"),
    [
        ("POST", "/activities/Chess%20Club/signup", "existing@example.com", 400,
         "Student already signed up for this activity"),
        ("POST", "/activities/Unknown/signup", "new@example.com", 404,
         "Activity not found"),
        ("DELETE", "/activities/Chess%20Club/unregister", "missing@example.com", 400,
         "Student is not registered for this activity"),
        ("DELETE", "/activities/Unknown/unregister", "existing@example.com", 404,
         "Activity not found"),
    ],
)
def test_rejected_mutations_leave_activities_unchanged(
    client, activities, method, path, email, status, detail
):
    # Arrange
    expected = deepcopy(activities)

    # Act
    response = client.request(method, path, params={"email": email})

    # Assert
    assert response.status_code == status
    assert response.json() == {"detail": detail}
    assert activities == expected


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/activities/Chess%20Club/signup"),
        ("DELETE", "/activities/Chess%20Club/unregister"),
    ],
)
def test_mutations_require_email(client, activities, method, path):
    # Arrange
    expected = deepcopy(activities)

    # Act
    response = client.request(method, path)

    # Assert
    assert response.status_code == 422
    assert any(error["loc"] == ["query", "email"] for error in response.json()["detail"])
    assert activities == expected
