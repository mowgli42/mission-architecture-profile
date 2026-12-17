from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import yaml
from fastapi import Depends, HTTPException, status

from services.common.identity import VerifiedActorContext, resolve_verified_actor

DEFAULT_POLICIES_DIR = Path(__file__).resolve().parents[2] / "policies"


@dataclass(frozen=True)
class ServicePolicy:
    service_name: str
    # operation -> set of allowed actor ids (or "*")
    operation_allowlists: dict[str, frozenset[str]]

    @classmethod
    def from_yaml_file(cls, path: Path | str) -> "ServicePolicy":
        policy_path = Path(path)
        raw: dict[str, Any] = yaml.safe_load(policy_path.read_text(encoding="utf-8")) or {}
        service_name = str(raw.get("service") or policy_path.stem)

        allow_list = raw.get("allow") or []
        parsed: dict[str, set[str]] = {}

        for entry in allow_list:
            actor_id = str(entry.get("id", ""))
            operations = entry.get("operations") or []
            if not actor_id:
                continue
            for op in operations:
                parsed.setdefault(str(op), set()).add(actor_id)

        return cls(
            service_name=service_name,
            operation_allowlists={k: frozenset(v) for k, v in parsed.items()},
        )

    def is_allowed(self, operation: str, actor_id: str) -> bool:
        # Grants for the named operation and the "*" operation are a union: listing an
        # operation for one actor must never revoke another actor's "*" grant.
        # Default deny: no matching grant (or no policy entries at all) -> False.
        allowed = self.operation_allowlists.get(operation, frozenset()) | self.operation_allowlists.get(
            "*", frozenset()
        )
        if not allowed:
            return False
        # An allow entry whose id is "*" admits any authenticated actor.
        if "*" in allowed or actor_id in allowed:
            return True
        # Allow short-name match for SPIFFE IDs
        if actor_id.startswith("spiffe://"):
            short = actor_id.rstrip("/").split("/")[-1]
            if short in allowed:
                return True
        return False


def load_service_policy(service_name: str, *, policies_dir: Path | str = DEFAULT_POLICIES_DIR) -> ServicePolicy:
    policy_path = Path(policies_dir) / f"{service_name}.yaml"
    if not policy_path.exists():
        return ServicePolicy(service_name=service_name, operation_allowlists={})
    return ServicePolicy.from_yaml_file(policy_path)


def require_authorized_actor(policy: ServicePolicy, operation: str) -> Callable[[VerifiedActorContext], VerifiedActorContext]:
    def _dependency(actor: VerifiedActorContext = Depends(resolve_verified_actor)) -> VerifiedActorContext:
        if not policy.is_allowed(operation, actor.actor_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Actor '{actor.actor_id}' is not authorized for '{policy.service_name}:{operation}'",
            )
        return actor

    return _dependency
