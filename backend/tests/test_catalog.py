from datetime import date


def test_health(client) -> None:
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_catalog_is_seeded_with_iit_and_isb(client) -> None:
    programs = client.get("/api/v1/catalog/programs").json()
    codes = {p["code"] for p in programs}
    assert {"IIT-PREPA", "IIT-LIC-GLSI", "IIT-ING-INFO", "ISB-BBA"} <= codes
    assert all(p["tags_json"] for p in programs)


def test_catalog_writes_require_staff(client) -> None:
    res = client.post("/api/v1/catalog/programs", json={"institution_id": 1, "code": "X-1", "title": "X", "cycle": "LICENCE", "duration_years": 3})
    assert res.status_code == 401


def test_program_and_tuition_lifecycle(client, admin_headers) -> None:
    res = client.post(
        "/api/v1/catalog/programs",
        json={"institution_id": 1, "code": "IIT-TEST-1", "title": "Licence Test Robotique", "cycle": "LICENCE", "duration_years": 3,
              "description": "Parcours pratique", "admission_requirements": "Bac", "is_published": True},
        headers=admin_headers,
    )
    assert res.status_code == 201
    program_id = res.json()["id"]

    res = client.get("/api/v1/catalog/programs", params={"cycle": "LICENCE", "q": "Test Robotique"})
    assert [p["id"] for p in res.json()] == [program_id]

    dup = client.post("/api/v1/catalog/programs", json={"institution_id": 1, "code": "IIT-TEST-1", "title": "Dup", "cycle": "LICENCE", "duration_years": 3}, headers=admin_headers)
    assert dup.status_code == 409

    for year, start, end in (("2026-2027", "2026-06-01", "2027-05-31"), ("2025-2026", "2025-06-01", "2026-05-31")):
        r = client.post("/api/v1/catalog/tuitions", json={"program_id": program_id, "academic_year": year, "amount_tnd": 6500,
                                                          "valid_from": start, "valid_to": end}, headers=admin_headers)
        assert r.status_code == 201

    official = client.get("/api/v1/catalog/tuitions", params={"program_id": program_id, "official_only": True, "on_date": date(2026, 12, 3).isoformat()})
    assert [t["academic_year"] for t in official.json()] == ["2026-2027"]
    assert client.delete(f"/api/v1/catalog/programs/{program_id}", headers=admin_headers).status_code == 204
