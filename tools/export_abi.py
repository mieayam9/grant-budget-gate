"""Print the contract schema using the pinned SDK loaded by Direct Mode."""
import json
from pathlib import Path

from gltest.direct.loader import load_contract_class
from gltest.direct.vm import VMContext

contract = Path(__file__).resolve().parents[1] / "contracts" / "grant_budget_gate.py"
cls = load_contract_class(contract, VMContext())
from genlayer._internal.get_schema import get_schema  # noqa: E402

print(json.dumps(get_schema(cls), indent=2, sort_keys=True))
