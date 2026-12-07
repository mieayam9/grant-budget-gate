"""Exercise finalized transactions against local GLSim, never a hosted RPC."""
import json
from pathlib import Path
from urllib.request import Request, urlopen
from unittest.mock import patch

from genlayer_py import create_account, create_client
from genlayer_py.chains import localnet
from genlayer_py.contracts.utils import make_calldata_object
from gltest.assertions import tx_execution_succeeded
from gltest.utils import extract_contract_address

ROOT = Path(__file__).resolve().parents[1]
RPC = "http://127.0.0.1:42152/api"
SOURCE = "https://publisher.example/grant/budget.json"
REJECTED = (ROOT / "fixtures/rejected.json").read_text()
APPROVED = (ROOT / "fixtures/approved.json").read_text()


def rpc(method, params):
    req = Request(RPC, json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode(),
                  {"content-type": "application/json"})
    with urlopen(req, timeout=5) as res:
        result = json.load(res)
    if "error" in result:
        raise RuntimeError(result["error"])
    return result["result"]


def main():
    assert int(rpc("eth_chainId", []), 16) == 61127
    assert isinstance(rpc("sim_getMocks", {}), dict)
    assert rpc("sim_installMocks", {"strict": True})["strict"]
    client = create_client(chain=localnet, endpoint=RPC, account=create_account())
    txs = []

    def confirm(name, tx):
        client.wait_for_transaction_receipt(tx, wait_until="finalized", interval=1, retries=15)
        tx_id = tx if isinstance(tx, str) else "0x" + bytes(tx).hex()
        receipt = rpc("eth_getTransactionByHash", [tx_id])
        assert receipt["status"] == "FINALIZED", receipt
        assert tx_execution_succeeded(receipt), receipt
        votes = receipt["consensus_data"]["votes"]
        assert len(votes) >= 3 and all(vote.lower() == "agree" for vote in votes.values()), votes
        txs.append({"scenario": name, "tx": receipt["hash"], "status": receipt["status"], "votes": votes})
        return receipt

    code = (ROOT / "contracts/grant_budget_gate.py").read_text()
    deployed = confirm("deployment", client.deploy_contract(
        code=code, args=["demo", "USD", SOURCE, 600, '{"equipment":300,"travel":400}'],
    ))
    address = extract_contract_address(deployed)

    def read(method, args=None):
        return client.read_contract(address=address, function_name=method, args=args)

    def review(name, revision, status, payload, expected_state, expected_verdict):
        mocks = {SOURCE: {"method": "GET", "status": status, "body": payload}}
        config = {"validators": [{"plugin_config": {
            "mock_web_response": {"nondet_web_request": mocks}
        }}]}
        confirm(name, client.write_contract(
            address=address, function_name="review", args=[revision], sim_config=config,
        ))
        actual_state = json.loads(read("get_state"))
        assert actual_state == {"revision": revision, "waiting": expected_state}
        raw_report = read("get_report", [revision])
        report = json.loads(raw_report) if raw_report else None
        assert (report["status"] if report else None) == expected_verdict
        txs[-1]["state"], txs[-1]["report"] = actual_state, report

    review("unavailable_input_leaves_round_open", 1, 503, "", True, None)
    review("material_violations_rejected", 1, 200, REJECTED, False, "rejected")
    previous = read("get_report", [1])
    confirm("owner_opens_new_round", client.write_contract(
        address=address, function_name="open_next", args=[1],
    ))
    review("corrected_submission_approved", 2, 200, APPROVED, False, "approved")
    assert read("get_report", [1]) == previous
    assert json.loads(read("get_report", [2]))["total_minor"] == 600
    print(json.dumps({"environment": "private GLSim with mocked HTTP", "address": address,
                      "transactions": txs, "original_report_retained": True}, indent=2))



def sim_calldata(*args, **kwargs):
    # GLSim 0.30.2 still reads the legacy "method" key. The production
    # client emits an empty key. Adapt only this loopback-only test process.
    payload = make_calldata_object(*args, **kwargs)
    if "" in payload:
        payload["method"] = payload.pop("")
    return payload


if __name__ == "__main__":
    with patch("genlayer_py.contracts.actions.make_calldata_object", sim_calldata):
        main()
