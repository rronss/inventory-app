import pytest

ITEM = {"name": "Amp", "sku": "A-1", "quantity": 10, "reorder_level": 2}


@pytest.fixture
def item(client, as_admin):
    return client.post("/api/items", json=ITEM, headers=as_admin).json()


def test_only_admins_see_the_operations_summary(client, admin, staff, as_admin, as_staff):
    assert client.get("/api/ops").status_code == 401
    assert client.get("/api/ops", headers=as_staff).status_code == 403
    assert client.get("/api/ops", headers=as_admin).status_code == 200


def test_the_summary_counts_the_last_day(client, item, admin, staff, as_admin, as_staff):
    client.post(f"/api/items/{item['id']}/movements", json={"change": 5}, headers=as_staff)
    client.post(f"/api/items/{item['id']}/movements", json={"change": -2}, headers=as_staff)
    client.post("/api/auth/login", json={"login": "staff@example.com", "password": "not-the-password"})
    summary = client.get("/api/ops", headers=as_admin).json()
    assert summary["database"] == "ok"
    assert summary["version"] == "dev"
    assert summary["users"] == 2 and summary["items"] == 1
    assert summary["last_24_hours"]["stock_movements"] == 2
    assert summary["last_24_hours"]["failed_sign_ins"] == 1


def test_the_summary_holds_no_personal_data(client, admin, staff, as_admin):
    text = client.get("/api/ops", headers=as_admin).text
    assert "@example.com" not in text
