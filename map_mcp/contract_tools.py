"""Read-only service-contract tools (contracts/README.md). All checks reuse map_contracts.lint."""
import re
import shutil
import tempfile
from pathlib import Path

from map_contracts.lint import Finding, compatibility, lint, split_front_matter

from map_mcp.bootstrap import ROOT
from map_mcp.errors import McpToolError, safe_tool
from map_mcp.limits import MAX_JSON_BYTES, check_name, check_string_size

CONTRACTS_DIR = ROOT / "contracts"
_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")


def contract_ids() -> list[str]:
    return sorted(p.parent.name for p in CONTRACTS_DIR.glob("*/CONTRACT.md") if _ID.match(p.parent.name))


def contract_path(name: str) -> Path:
    """Allow-listed contract files: README, data-dictionary, <id>/CONTRACT.md. Never a caller path."""
    if name == "README":
        return CONTRACTS_DIR / "README.md"
    if name == "data-dictionary":
        return CONTRACTS_DIR / "data-dictionary.md"
    if not isinstance(name, str) or not _ID.match(name) or name not in contract_ids():
        raise McpToolError("UNKNOWN_CONTRACT", f"Unknown contract {name!r}", {"allowed": contract_ids()})
    return CONTRACTS_DIR / name / "CONTRACT.md"


def _findings(items: list[Finding]) -> list[dict]:
    """Repo-relative paths only (a draft is checked in a temp dir; never leak that path)."""
    def rel(path: str) -> str:
        return "contracts/" + path.rsplit("/contracts/", 1)[1] if "/contracts/" in path else path
    return [{"path": rel(f.path), "rule": f.rule, "message": f.message} for f in items]


@safe_tool
def list_service_contracts() -> dict:
    """List the service contracts (contracts/*/CONTRACT.md): what each produces, consumes and exposes."""
    system = lint(ROOT)
    out = []
    for c in system.contracts:
        d = c.data
        out.append({
            "id": c.id, "title": d.get("title"), "kind": d.get("kind"), "version": d.get("version"),
            "produces": d.get("produces") or [],
            "consumes": [{"message": x.get("message"), "from": x.get("from")} for x in d.get("consumes") or []],
            "endpoints": [f"{e.get('method')} {e.get('path')}" for e in d.get("endpoints") or []],
            "uri": f"map://contracts/{c.id}",
        })
    return {"ok": True, "contracts": out, "dictionary_entries": len(system.dictionary),
            "lint_findings": len(system.findings), "format": "map://contracts/README"}


@safe_tool
def get_service_contract(contract_id: str) -> dict:
    """One contract: parsed front matter (machine-checkable part) plus the Markdown body."""
    check_name(contract_id, "contract_id")
    path = contract_path(contract_id)
    if contract_id == "README":
        return {"ok": True, "id": contract_id, "front_matter": None, "markdown": path.read_text()}
    data, body, err = split_front_matter(path.read_text())
    if err:
        raise McpToolError("CONTRACT_INVALID", err)
    return {"ok": True, "id": contract_id, "front_matter": data, "markdown": body}


@safe_tool
def check_contract_compatibility(producer: str | None = None, consumer: str | None = None) -> dict:
    """Check message consistency. No arguments: lint every contract. Both: only producer -> consumer."""
    system = lint(ROOT)
    if producer is None and consumer is None:
        found = system.findings
        scope = "all"
    elif producer is not None and consumer is not None:
        for v, n in ((producer, "producer"), (consumer, "consumer")):
            check_name(v, n)
            contract_path(v)
        found = compatibility(system, producer, consumer)
        scope = f"{producer} -> {consumer}"
    else:
        raise McpToolError("INVALID_INPUT", "Give both producer and consumer, or neither")
    return {"ok": True, "scope": scope, "compatible": not found, "findings": _findings(found)}


@safe_tool
def lint_contract_draft(contract_markdown: str) -> dict:
    """Lint a proposed CONTRACT.md against the repo's contracts and dictionary without writing to the repo.

    A draft whose 'contract' id matches an existing contract replaces it for this check.
    """
    check_string_size(contract_markdown, MAX_JSON_BYTES, "contract_markdown")
    data, _, err = split_front_matter(contract_markdown)
    if err or not isinstance(data.get("contract"), str) or not _ID.match(data["contract"]):
        raise McpToolError("CONTRACT_INVALID", err or "front matter needs a 'contract' id like detection-service")
    cid = data["contract"]
    with tempfile.TemporaryDirectory() as tmp:
        cdir = Path(tmp) / "contracts"
        shutil.copytree(CONTRACTS_DIR, cdir)
        target = cdir / cid / "CONTRACT.md"
        target.parent.mkdir(exist_ok=True)
        target.write_text(contract_markdown)
        system = lint(ROOT, cdir)
        mine = [f for f in system.findings if f.path.endswith(f"{cid}/CONTRACT.md")]
        others = [f for f in system.findings if f not in mine]
    return {"ok": True, "contract": cid, "valid": not system.findings,
            "findings": _findings(mine), "findings_in_other_contracts": _findings(others)}
