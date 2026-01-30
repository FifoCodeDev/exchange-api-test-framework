import json
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from pydantic import BaseModel, Field
from app.state import STATE, new_id

app = FastAPI(title="Mock Exchange")

class OrderCreate(BaseModel):
    symbol: str = Field(default="BTCUSDT")
    side: str
    qty: float = Field(gt=0)
    price: float = Field(gt=0)

class WSManager:
    def __init__(self):
        self.clients = set()

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.clients.add(ws)

    def disconnect(self, ws: WebSocket):
        self.clients.discard(ws)

    async def broadcast(self, msg: dict):
        if not self.clients:
            return
        data = json.dumps(msg, ensure_ascii=False)
        dead = []
        for ws in list(self.clients):
            try:
                await ws.send_text(data)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)

ws_manager = WSManager()

@app.get("/health")
async def health():
    return {"ok": True}

@app.get("/api/v1/balance")
async def balance():
    return {"balances": STATE.snapshot_balances()}

@app.post("/api/v1/order")
async def create_order(body: OrderCreate):
    order_id = new_id()
    side = body.side.upper()

    if side == "BUY":
        cost = body.qty * body.price
        if STATE.balances["USDT"]["available"] < cost:
            raise HTTPException(status_code=400, detail="INSUFFICIENT_BALANCE")
        STATE.balances["USDT"]["available"] -= cost
        STATE.balances["USDT"]["frozen"] += cost
        frozen_delta = {"USDT": cost}
    else:
        if STATE.balances["BTC"]["available"] < body.qty:
            raise HTTPException(status_code=400, detail="INSUFFICIENT_BALANCE")
        STATE.balances["BTC"]["available"] -= body.qty
        STATE.balances["BTC"]["frozen"] += body.qty
        frozen_delta = {"BTC": body.qty}

    order = {
        "orderId": order_id,
        "symbol": body.symbol.upper(),
        "side": side,
        "qty": float(body.qty),
        "price": float(body.price),
        "status": "NEW",
    }
    STATE.orders[order_id] = order

    await ws_manager.broadcast({
        "eventType": "ORDER",
        "action": "NEW",
        "orderId": order_id,
        "status": "NEW",
        "frozenDelta": frozen_delta,
    })

    return order

@app.get("/api/v1/order/{order_id}")
async def get_order(order_id: str):
    order = STATE.orders.get(order_id)
    if not order:
        raise HTTPException(status_code=404, detail="ORDER_NOT_FOUND")
    return order

@app.delete("/api/v1/order/{order_id}")
async def cancel_order(order_id: str):
    order = STATE.orders.get(order_id)
    if not order:
        raise HTTPException(status_code=404, detail="ORDER_NOT_FOUND")
    if order["status"] == "CANCELED":
        return order

    frozen_delta = {}
    if order["side"] == "BUY":
        cost = order["qty"] * order["price"]
        STATE.balances["USDT"]["frozen"] -= cost
        STATE.balances["USDT"]["available"] += cost
        frozen_delta["USDT"] = -cost
    else:
        qty = order["qty"]
        STATE.balances["BTC"]["frozen"] -= qty
        STATE.balances["BTC"]["available"] += qty
        frozen_delta["BTC"] = -qty

    order["status"] = "CANCELED"

    await ws_manager.broadcast({
        "eventType": "ORDER",
        "action": "CANCELED",
        "orderId": order_id,
        "status": "CANCELED",
        "frozenDelta": frozen_delta,
    })

    return order

@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await ws_manager.connect(ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(ws)
