from __future__ import annotations

from cac.authorization import (
    PROTECTED_PAYLOAD_NAMES,
    AuthorizationError,
    ReservedExecutionContext,
    inspect_execution_config,
    load_execution_config,
    open_reserved_payloads,
    unlock_reserved_execution,
)


def validate_execution_config(raw: dict, *, protocol: dict | None = None) -> None:
    from cac.authorization import _verify_scientific_lock
    from cac.paths import project_root

    if protocol is None:
        from cac.protocol import load_protocol_config

        protocol = load_protocol_config()
    _verify_scientific_lock(raw, protocol, project_root())
