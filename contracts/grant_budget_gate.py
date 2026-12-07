# { "Depends": "py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0" }
"""A finalized, non-custodial intake gate for grant budget revisions."""
import json
import re

import genlayer as gl
from genlayer import Address, u256
from genlayer.storage import TreeMap

_ID = r"[a-z0-9][a-z0-9_-]{0,47}"
_URL = r"https://(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z][a-z0-9-]*/[A-Za-z0-9_./-]{1,256}"
_MAX = 10**12
_ROUNDS = 24
_MAX_BODY = 16384
_MAX_LINES = 64
_MAX_CATEGORIES = 16


def _dump(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def _object(pairs: list) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def _id(value: object) -> bool:
    return type(value) is str and re.fullmatch(_ID, value) is not None


def _minor(value: object) -> bool:
    return type(value) is int and 0 < value <= _MAX


def _interpret(raw: str, grant: str, currency: str, revision: int, caps: dict, total_cap: int) -> str:
    try:
        doc = json.loads(raw, object_pairs_hook=_object)
        if not isinstance(doc, dict) or doc.get("schema") != "grant-budget-gate/v1":
            return ""
        if doc.get("grant") != grant or doc.get("currency") != currency or doc.get("status") != "submitted":
            return ""
        if type(doc.get("revision")) is not int or doc["revision"] != revision:
            return ""
        lines = doc.get("lines")
        if type(lines) is not list or not 1 <= len(lines) <= _MAX_LINES:
            return ""
        used, totals = set(), {}
        for line in lines:
            if not isinstance(line, dict):
                return ""
            key, category, amount = line.get("id"), line.get("category"), line.get("minor")
            if not _id(key) or key in used or not _id(category) or not _minor(amount):
                return ""
            used.add(key)
            totals[category] = totals.get(category, 0) + amount
    except (ValueError, RecursionError):
        return ""
    grand = sum(totals.values())
    violations = []
    if grand > total_cap:
        violations.append(["total_limit", "", grand - total_cap])
    for category in sorted(totals):
        if category not in caps:
            violations.append(["unfunded_category", category, totals[category]])
        elif totals[category] > caps[category]:
            violations.append(["category_limit", category, totals[category] - caps[category]])
    return _dump({
        "revision": revision, "currency": currency, "total_minor": grand, "by_category": totals,
        "status": "rejected" if violations else "approved", "violations": violations,
    })


def _fetch(url: str, grant: str, currency: str, revision: int, caps: dict, total_cap: int) -> str:
    try:
        response = gl.nondet.web.get(url)
        if response.status != 200 or len(response.body) > _MAX_BODY:
            return ""
        raw = response.body.decode("utf-8")
    except Exception:
        # A transient source failure is not an adverse budget decision.
        return ""
    return _interpret(raw, grant, currency, revision, caps, total_cap)


class GrantBudgetGate(gl.contract.Contract):
    owner: Address
    grant: str
    currency: str
    source_url: str
    total_cap: u256
    limits: str
    revision: u256
    waiting: bool
    reports: TreeMap[u256, str]

    def __init__(self, grant: str, currency: str, source_url: str, total_minor: u256, caps_json: str):
        if not _id(grant) or re.fullmatch(r"[A-Z]{3}", currency) is None:
            raise gl.vm.UserError("Invalid grant or currency identifier")
        if len(source_url) > 320 or re.fullmatch(_URL, source_url) is None:
            raise gl.vm.UserError("Invalid HTTPS source URL")
        # Restrict path to fixed nonempty segments without dot normalization.
        if any(part in ("", ".", "..") for part in source_url[8:].split("/")[1:]):
            raise gl.vm.UserError("Invalid HTTPS source path")
        if not _minor(int(total_minor)) or len(caps_json) > 2048:
            raise gl.vm.UserError("Invalid spending policy")
        try:
            caps = json.loads(caps_json, object_pairs_hook=_object)
        except (ValueError, RecursionError):
            raise gl.vm.UserError("Invalid spending policy") from None
        if not isinstance(caps, dict) or not 1 <= len(caps) <= _MAX_CATEGORIES:
            raise gl.vm.UserError("Invalid spending policy")
        if any(not _id(k) or not _minor(v) or v > int(total_minor) for k, v in caps.items()):
            raise gl.vm.UserError("Invalid spending policy")
        self.owner = gl.message.sender_address
        self.grant, self.currency, self.source_url = grant, currency, source_url
        self.total_cap, self.limits = total_minor, _dump(caps)
        self.revision, self.waiting = u256(1), True

    @gl.public.view
    def get_policy(self) -> str:
        return _dump({"grant": self.grant, "currency": self.currency, "source": self.source_url,
                      "total_cap_minor": int(self.total_cap), "category_caps_minor": json.loads(self.limits),
                      "max_revisions": _ROUNDS})

    @gl.public.view
    def get_state(self) -> str:
        return _dump({"revision": int(self.revision), "waiting": self.waiting})

    @gl.public.view
    def get_report(self, revision: u256) -> str:
        if revision == 0 or revision > self.revision or (revision == self.revision and self.waiting):
            return ""
        return self.reports[revision]

    def _require_owner(self) -> None:
        if gl.message.sender_address != self.owner:
            raise gl.vm.UserError("Owner only")

    @gl.public.write
    def cancel_round(self, expected_revision: u256) -> None:
        self._require_owner()
        if expected_revision != self.revision or not self.waiting:
            raise gl.vm.UserError("Not the current open revision")
        self.reports[self.revision] = _dump({"revision": int(self.revision), "status": "canceled"})
        self.waiting = False

    @gl.public.write
    def open_next(self, expected_revision: u256) -> None:
        self._require_owner()
        if expected_revision != self.revision or self.waiting:
            raise gl.vm.UserError("Close the current revision first")
        if self.revision >= _ROUNDS:
            raise gl.vm.UserError("Revision limit reached")
        self.revision, self.waiting = u256(self.revision + 1), True

    @gl.public.write
    def review(self, expected_revision: u256) -> None:
        if expected_revision != self.revision or not self.waiting:
            raise gl.vm.UserError("Not the current open revision")
        url, grant, currency = self.source_url, self.grant, self.currency
        rev, cap, caps = int(self.revision), int(self.total_cap), json.loads(self.limits)

        def leader() -> str:
            return _fetch(url, grant, currency, rev, caps, cap)

        def validator(result) -> bool:
            return isinstance(result, gl.vm.Return) and type(result.calldata) is str and result.calldata == leader()

        # Match exact economic meaning: totals, category exposures, and cap
        # violations. Descriptions, line IDs and order are not consensus state.
        report = gl.vm.run_nondet(leader, validator)
        if report:
            self.reports[self.revision] = report
            self.waiting = False
