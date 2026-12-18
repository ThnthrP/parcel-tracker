"""API tests: create, validation, list (paging + filter), get, status changes."""

import pytest


# ---------- create ----------

def test_create_parcel_starts_as_pending(client):
    res = client.post(
        "/parcels",
        json={
            "tracking_number": " th123abc ",
            "sender_name": "A",
            "receiver_name": "B",
            "destination": "Bangkok",
            "status": "DELIVERED",  # must be ignored
        },
    )
    assert res.status_code == 201
    body = res.json()
    assert body["status"] == "PENDING"
    assert body["tracking_number"] == "TH123ABC"  # trimmed and upper-cased
    assert body["allowed_next_statuses"] == ["PACKED", "CANCELLED"]
    assert body["created_at"] and body["updated_at"]


@pytest.mark.parametrize("field", ["tracking_number", "sender_name", "receiver_name", "destination"])
def test_create_rejects_blank_fields(client, field):
    body = {"tracking_number": "TH1", "sender_name": "A", "receiver_name": "B", "destination": "C"}
    body[field] = "   "
    res = client.post("/parcels", json=body)
    assert res.status_code == 422
    assert res.json()["code"] == "VALIDATION_ERROR"
    assert any(e["field"] == field for e in res.json()["errors"])


def test_create_rejects_missing_fields(client):
    res = client.post("/parcels", json={})
    assert res.status_code == 422
    fields = {e["field"] for e in res.json()["errors"]}
    assert fields == {"tracking_number", "sender_name", "receiver_name", "destination"}


def test_create_rejects_duplicate_tracking_number(client, create_parcel):
    create_parcel(tracking_number="DUP-001")
    res = client.post(
        "/parcels",
        json={"tracking_number": "dup-001", "sender_name": "A", "receiver_name": "B", "destination": "C"},
    )
    assert res.status_code == 409
    assert res.json()["code"] == "DUPLICATE_TRACKING_NUMBER"


# ---------- list ----------

def test_list_paginates(client, create_parcel):
    for _ in range(5):
        create_parcel()
    res = client.get("/parcels", params={"page": 2, "page_size": 2})
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 5
    assert body["total_pages"] == 3
    assert body["page"] == 2
    assert len(body["items"]) == 2


def test_list_last_page_and_out_of_range_page(client, create_parcel):
    for _ in range(3):
        create_parcel()
    assert len(client.get("/parcels", params={"page": 2, "page_size": 2}).json()["items"]) == 1
    assert client.get("/parcels", params={"page": 9, "page_size": 2}).json()["items"] == []


def test_list_filters_by_status(client, create_parcel, set_status):
    a = create_parcel()
    create_parcel()
    set_status(a["id"], "PACKED")

    body = client.get("/parcels", params={"status": "PACKED"}).json()
    assert body["total"] == 1
    assert body["items"][0]["id"] == a["id"]
    assert client.get("/parcels", params={"status": "PENDING"}).json()["total"] == 1


@pytest.mark.parametrize("params", [{"status": "LOST"}, {"page": 0}, {"page_size": 101}])
def test_list_rejects_bad_query(client, params):
    res = client.get("/parcels", params=params)
    assert res.status_code == 422
    assert res.json()["code"] == "VALIDATION_ERROR"


# ---------- get ----------

def test_get_parcel_by_id(client, create_parcel):
    p = create_parcel()
    res = client.get(f"/parcels/{p['id']}")
    assert res.status_code == 200
    assert res.json()["tracking_number"] == p["tracking_number"]


def test_get_unknown_parcel_returns_404(client):
    res = client.get("/parcels/9999")
    assert res.status_code == 404
    assert res.json()["code"] == "PARCEL_NOT_FOUND"


# ---------- status changes ----------

def test_full_happy_path_to_delivered(client, create_parcel, set_status):
    p = create_parcel()
    for status in ["PACKED", "SHIPPED", "DELIVERED"]:
        res = set_status(p["id"], status)
        assert res.status_code == 200, res.text
        assert res.json()["status"] == status
    assert res.json()["allowed_next_statuses"] == []


def test_skipping_a_step_is_rejected(client, create_parcel, set_status):
    p = create_parcel()
    res = set_status(p["id"], "SHIPPED")
    assert res.status_code == 409
    assert res.json()["code"] == "INVALID_STATUS_TRANSITION"
    assert "PENDING to SHIPPED" in res.json()["message"]
    # nothing changed
    assert client.get(f"/parcels/{p['id']}").json()["status"] == "PENDING"


def test_going_back_is_rejected(client, create_parcel, set_status):
    p = create_parcel()
    set_status(p["id"], "PACKED")
    res = set_status(p["id"], "PENDING")
    assert res.status_code == 409


def test_cancel_allowed_when_pending_or_packed(client, create_parcel, set_status):
    a, b = create_parcel(), create_parcel()
    set_status(b["id"], "PACKED")
    assert set_status(a["id"], "CANCELLED").status_code == 200
    assert set_status(b["id"], "CANCELLED").status_code == 200


def test_cancel_rejected_after_shipped(client, create_parcel, set_status):
    p = create_parcel()
    set_status(p["id"], "PACKED")
    set_status(p["id"], "SHIPPED")
    res = set_status(p["id"], "CANCELLED")
    assert res.status_code == 409
    assert "Cannot cancel" in res.json()["message"]


@pytest.mark.parametrize("final_path", [["CANCELLED"], ["PACKED", "SHIPPED", "DELIVERED"]])
def test_final_status_cannot_change(client, create_parcel, set_status, final_path):
    p = create_parcel()
    for s in final_path:
        set_status(p["id"], s)
    res = set_status(p["id"], "PACKED")
    assert res.status_code == 409
    assert "final status" in res.json()["message"]


def test_unknown_status_value_is_422(client, create_parcel, set_status):
    p = create_parcel()
    res = set_status(p["id"], "LOST")
    assert res.status_code == 422


def test_status_change_on_unknown_parcel_is_404(client, set_status):
    assert set_status(9999, "PACKED").status_code == 404


def test_updated_at_moves_forward(client, create_parcel, set_status):
    p = create_parcel()
    updated = set_status(p["id"], "PACKED").json()
    assert updated["updated_at"] >= p["updated_at"]
    assert updated["created_at"] == p["created_at"]


# ---------- search and status counts ----------

def test_search_matches_tracking_sender_or_receiver(client, create_parcel):
    create_parcel(tracking_number="KERRY-001", sender_name="Anan", receiver_name="Mali")
    create_parcel(tracking_number="FLASH-002", sender_name="Somsak", receiver_name="Anong")
    create_parcel(tracking_number="THP-003", sender_name="Wichai", receiver_name="Preeya")

    def found(q):
        return sorted(p["tracking_number"] for p in client.get("/parcels", params={"search": q}).json()["items"])

    assert found("kerry") == ["KERRY-001"]          # tracking number, any case
    assert found("ano") == ["FLASH-002"]            # receiver "Anong"
    assert found("an") == ["FLASH-002", "KERRY-001"]  # sender "Anan" + receiver "Anong"
    assert found("   ") == ["FLASH-002", "KERRY-001", "THP-003"]  # blank = no search


def test_search_treats_percent_and_underscore_literally(client, create_parcel):
    create_parcel(sender_name="100% Shop")
    create_parcel(sender_name="Plain Shop")
    assert client.get("/parcels", params={"search": "%"}).json()["total"] == 1
    assert client.get("/parcels", params={"search": "_"}).json()["total"] == 0


def test_summary_counts_every_status(client, create_parcel, set_status):
    a, b, c = create_parcel(), create_parcel(), create_parcel()
    set_status(a["id"], "PACKED")
    set_status(b["id"], "CANCELLED")

    body = client.get("/parcels/summary").json()
    assert body["total"] == 3
    assert body["counts"] == {"PENDING": 1, "PACKED": 1, "SHIPPED": 0, "DELIVERED": 0, "CANCELLED": 1}


def test_summary_follows_search(client, create_parcel):
    create_parcel(tracking_number="KERRY-1")
    create_parcel(tracking_number="FLASH-1")
    body = client.get("/parcels/summary", params={"search": "kerry"}).json()
    assert body["total"] == 1
    assert body["counts"]["PENDING"] == 1
