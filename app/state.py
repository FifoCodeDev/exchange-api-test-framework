import uuid
from dataclasses import dataclass, field
from typing import Dict, Any

def new_id() -> str:
    return uuid.uuid4().hex[:12]

@dataclass
class ExchangeState:
    orders: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    balances: Dict[str, Dict[str, float]] = field(default_factory=lambda: {
        "USDT": {"available": 10000.0, "frozen": 0.0},
        "BTC": {"available": 0.0, "frozen": 0.0},
    })

    def snapshot_balances(self) -> Dict[str, Dict[str, float]]:
        return {k: dict(v) for k, v in self.balances.items()}

STATE = ExchangeState()
