# Exchange API Test Closure (REST + WebSocket + Assertions)

Local mock exchange to demonstrate a minimal end to end test loop:
place order -> verify balance frozen -> receive WS event -> cancel -> verify balance released.

Run
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
pytest -q
