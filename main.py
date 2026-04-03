import json
import os

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

import plaid
from plaid.api import plaid_api
from plaid.model.accounts_get_request import AccountsGetRequest
from plaid.model.country_code import CountryCode
from plaid.model.item_public_token_exchange_request import ItemPublicTokenExchangeRequest
from plaid.model.link_token_create_request import LinkTokenCreateRequest
from plaid.model.link_token_create_request_user import LinkTokenCreateRequestUser
from plaid.model.link_token_transactions import LinkTokenTransactions
from plaid.model.products import Products
from plaid.model.transactions_sync_request import TransactionsSyncRequest
from plaid.model.auth_get_request import AuthGetRequest
from plaid.model.accounts_balance_get_request import AccountsBalanceGetRequest
from plaid.model.transactions_recurring_get_request import TransactionsRecurringGetRequest

load_dotenv()

app = Flask(__name__)

PLAID_CLIENT_ID = os.getenv("PLAID_CLIENT_ID")
PLAID_SECRET = os.getenv("PLAID_SECRET")

configuration = plaid.Configuration(
    host=plaid.Environment.Production,
    api_key={
        "clientId": PLAID_CLIENT_ID,
        "secret": PLAID_SECRET,
    },
)
api_client = plaid.ApiClient(configuration)
client = plaid_api.PlaidApi(api_client)

TOKEN_FILE = os.path.join(os.path.dirname(__file__), ".access_token")


def _load_token():
    if os.path.exists(TOKEN_FILE):
        with open(TOKEN_FILE) as f:
            return f.read().strip() or None
    return None


def _save_token(token):
    with open(TOKEN_FILE, "w") as f:
        f.write(token)


access_token = _load_token()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/status", methods=["GET"])
def status():
    return jsonify({"linked": access_token is not None})


@app.route("/api/create_link_token", methods=["POST"])
def create_link_token():
    try:
        req = LinkTokenCreateRequest(
            user=LinkTokenCreateRequestUser(client_user_id="user-1"),
            client_name="Plaid Mini App",
            products=[Products("auth"), Products("transactions")],
            transactions=LinkTokenTransactions(days_requested=730),
            country_codes=[CountryCode("PT")],
            language="en",
        )
        response = client.link_token_create(req)
        return jsonify({"link_token": response["link_token"]})
    except plaid.ApiException as e:
        error = json.loads(e.body)
        print(f"Link token error: {json.dumps(error, indent=2)}")
        return jsonify(error), 400


@app.route("/api/exchange_token", methods=["POST"])
def exchange_token():
    global access_token
    public_token = request.json["public_token"]

    try:
        req = ItemPublicTokenExchangeRequest(public_token=public_token)
        response = client.item_public_token_exchange(req)
        access_token = response["access_token"]
        _save_token(access_token)
        return jsonify({"status": "ok"})
    except plaid.ApiException as e:
        return jsonify(json.loads(e.body)), 400


@app.route("/api/accounts", methods=["GET"])
def get_accounts():
    if not access_token:
        return jsonify({"error": "Not linked yet"}), 400

    try:
        req = AccountsGetRequest(access_token=access_token)
        response = client.accounts_get(req)
        accounts = [
            {
                "name": a["name"],
                "type": str(a["type"]),
                "subtype": str(a["subtype"]),
                "balance": a["balances"]["current"],
            }
            for a in response["accounts"]
        ]
        return jsonify({"accounts": accounts})
    except plaid.ApiException as e:
        return jsonify(json.loads(e.body)), 400


@app.route("/api/transactions", methods=["GET"])
def get_transactions():
    if not access_token:
        return jsonify({"error": "Not linked yet"}), 400

    try:
        added = []
        cursor = ""
        has_more = True
        while has_more:
            req = TransactionsSyncRequest(
                access_token=access_token,
                cursor=cursor,
            )
            response = client.transactions_sync(req)
            added.extend(response["added"])
            has_more = response["has_more"]
            cursor = response["next_cursor"]

        txns = [
            {
                "date": str(t["date"]),
                "name": t["name"],
                "amount": t["amount"],
                "category": t.get("personal_finance_category", {}).get("primary", ""),
            }
            for t in added
        ]
        return jsonify({"transactions": txns})
    except plaid.ApiException as e:
        return jsonify(json.loads(e.body)), 400


@app.route("/api/auth", methods=["GET"])
def get_auth():
    if not access_token:
        return jsonify({"error": "Not linked yet"}), 400
    try:
        req = AuthGetRequest(access_token=access_token)
        response = client.auth_get(req)
        international = response["numbers"]["international"]
        numbers = [
            {
                "account_id": n["account_id"],
                "iban": n["iban"],
                "bic": n["bic"],
            }
            for n in international
        ]
        return jsonify({"numbers": numbers})
    except plaid.ApiException as e:
        return jsonify(json.loads(e.body)), 400


@app.route("/api/balance", methods=["GET"])
def get_balance():
    if not access_token:
        return jsonify({"error": "Not linked yet"}), 400
    try:
        req = AccountsBalanceGetRequest(access_token=access_token)
        response = client.accounts_balance_get(req)
        accounts = [
            {
                "name": a["name"],
                "type": str(a["type"]),
                "available": a["balances"]["available"],
                "current": a["balances"]["current"],
            }
            for a in response["accounts"]
        ]
        return jsonify({"accounts": accounts})
    except plaid.ApiException as e:
        return jsonify(json.loads(e.body)), 400


@app.route("/api/recurring", methods=["GET"])
def get_recurring():
    if not access_token:
        return jsonify({"error": "Not linked yet"}), 400
    try:
        req = TransactionsRecurringGetRequest(access_token=access_token)
        response = client.transactions_recurring_get(req)

        def stream_to_dict(s):
            return {
                "merchant_name": s.get("merchant_name") or s.get("description", "Unknown"),
                "frequency": str(s["frequency"]),
                "amount": s["last_amount"]["amount"] if "last_amount" in s else None,
                "next_date": str(s.get("predicted_next_date", "")),
                "status": str(s.get("status", "")),
            }

        inflows = [stream_to_dict(s) for s in response.get("inflow_streams", [])]
        outflows = [stream_to_dict(s) for s in response.get("outflow_streams", [])]
        return jsonify({"inflows": inflows, "outflows": outflows})
    except plaid.ApiException as e:
        return jsonify(json.loads(e.body)), 400


if __name__ == "__main__":
    app.run(port=5000, debug=True)
