def test_create_non_cash_account_and_transaction(client):
    body = {"name": "Travel card", "bank": "Revolut", "currency": "EUR"}
    account = client.post("/accounts", json=body)
    assert account.status_code == 201
    assert account.json()["kind"] == "bank"
    transaction = client.post("/transactions", json={
        "account_id": account.json()["id"], "amount_minor": 1250,
        "currency": "EUR", "kind": "expense", "occurred_on": "2026-12-20",
        "time_precision": "date",
    })
    assert transaction.status_code == 201, transaction.text
    assert transaction.json()["account_id"] == account.json()["id"]
    assert client.post("/accounts", json=body).status_code == 409


def test_reject_blank_bank_account(client):
    assert client.post("/accounts", json={
        "name": "   ", "bank": "Revolut", "currency": "EUR",
    }).status_code == 422
