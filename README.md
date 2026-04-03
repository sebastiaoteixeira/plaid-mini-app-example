# Plaid Mini App

Flask app integrating with the Plaid API for Portuguese banking. Connects to bank accounts via Plaid Link and displays account details, transactions, and more.

## Features

- **Accounts** — name, type, and cached balance
- **Auth (IBAN/BIC)** — bank account numbers via Plaid Auth
- **Real-time Balance** — live balance refresh via Plaid Balance
- **Transactions** — full history with spending categories
- **Recurring Transactions** — detected income and expense streams

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and fill in your Plaid credentials:

```
PLAID_CLIENT_ID=your_client_id_here
PLAID_SECRET=your_secret_here
```

Get these from [dashboard.plaid.com](https://dashboard.plaid.com).

## Run

```bash
python main.py
```

Open http://localhost:5000 and click **Connect Bank Account** to link via Plaid Link.
