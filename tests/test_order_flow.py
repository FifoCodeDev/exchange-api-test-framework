import json
import time
import threading
import requests
from websocket import WebSocketApp

BASE_URL = "http://127.0.0.1:8000"
WS_URL = "ws://127.0.0.1:8000/ws"

def wait_until(pred, timeout=5.0, interval=0.05):
    start = time.time()
    while time.time() - start < timeout:
        if pred():
            return True
        time.sleep(interval)
    return False

def test_order_lifecycle_rest_ws():
    events = []
    opened = {"ok": False}

    def on_open(ws):
        opened["ok"] = True

    def on_message(ws, message):
        try:
            events.append(json.loads(message))
        except Exception:
            pass

    ws_app = WebSocketApp(WS_URL, on_open=on_open, on_message=on_message)
    t = threading.Thread(target=ws_app.run_forever, daemon=True)
    t.start()

    assert wait_until(lambda: opened["ok"]), "websocket not connected"

    b0 = requests.get(BASE_URL + "/api/v1/balance", timeout=2).json()["balances"]
    usdt0 = b0["USDT"]["available"]
    frozen0 = b0["USDT"]["frozen"]

    payload = {"symbol": "BTCUSDT", "side": "BUY", "qty": 1.0, "price": 100.0}
    r = requests.post(BASE_URL + "/api/v1/order", json=payload, timeout=2)
    assert r.status_code == 200
    order = r.json()
    order_id = order["orderId"]
    assert order["status"] == "NEW"

    assert wait_until(lambda: any(e.get("action") == "NEW" and e.get("orderId") == order_id for e in events)), "no NEW event"

    o = requests.get(BASE_URL + f"/api/v1/order/{order_id}", timeout=2).json()
    assert o["orderId"] == order_id
    assert o["status"] == "NEW"

    b1 = requests.get(BASE_URL + "/api/v1/balance", timeout=2).json()["balances"]
    cost = payload["qty"] * payload["price"]
    assert abs(b1["USDT"]["available"] - (usdt0 - cost)) < 1e-6
    assert abs(b1["USDT"]["frozen"] - (frozen0 + cost)) < 1e-6

    rc = requests.delete(BASE_URL + f"/api/v1/order/{order_id}", timeout=2)
    assert rc.status_code == 200
    oc = rc.json()
    assert oc["status"] == "CANCELED"

    assert wait_until(lambda: any(e.get("action") == "CANCELED" and e.get("orderId") == order_id for e in events)), "no CANCELED event"

    b2 = requests.get(BASE_URL + "/api/v1/balance", timeout=2).json()["balances"]
    assert abs(b2["USDT"]["available"] - usdt0) < 1e-6
    assert abs(b2["USDT"]["frozen"] - frozen0) < 1e-6

    ws_app.close()
