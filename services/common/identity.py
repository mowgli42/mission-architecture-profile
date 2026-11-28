from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from fastapi import Header, HTTPException, Request, status

ActorKind = Literal["human_operator", "service_account", "ai_agent", "system"]


@dataclass(frozen=True)
class VerifiedActorContext:
    """
    Verified caller identity extracted from the transport/auth boundary—never from
    untrusted JSON request bodies.

    In production deployments, a gateway/mTLS/OIDC middleware populates
    `request.state.verified_actor`. In local reference mode, header-injected
    identity claims (`X-Verified-Actor-Id`, `X-Verified-Actor-Kind`) act as the
    explicit boundary stand-in.
    """

    actor_id: str
    actor_kind: ActorKind
    auth_method: str

    def to_event_actor(self) -> dict[str, str]:
        return {
            "id": self.actor_id,
            "kind": self.actor_kind,
            "auth_method": self.auth_method,
        }


def resolve_verified_actor(
    request: Request,
    x_verified_actor_id: str | None = Header(default=None),
    x_verified_actor_kind: str | None = Header(default=None),
) -> VerifiedActorContext:
    """
    FastAPI dependency for command endpoints.
    Rejects commands lacking a verified identity boundary rather than falling back
    to caller-supplied `actor` fields in the request payload.
    """
    # 1. Prefer upstream auth middleware context if installed
    state_actor = getattr(request.state, "verified_actor", None)
    if isinstance(state_actor, VerifiedActorContext):
        return state_actor

    # 2. Fallback to gateway-verified headers in reference/test environments
    if x_verified_actor_id:
        kind: ActorKind = (
            x_verified_actor_kind  # type: ignore[assignment]
            if x_verified_actor_kind
            in ("human_operator", "service_account", "ai_agent", "system")
            else "service_account"
        )
        return VerifiedActorContext(
            actor_id=x_verified_actor_id,
            actor_kind=kind,
            auth_method="gateway_header",
        )

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Missing verified actor identity context",
    )
