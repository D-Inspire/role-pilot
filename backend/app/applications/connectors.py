"""Application submission connectors (§B.3.2, JOB-017, J-Phase 6).

No public, third-party-usable submission API has been confirmed for the enabled sources, so the
default for every destination is the **manual handoff**: RolePilot shows the reviewed package and
opens the official application page; the user submits it themselves.

``SandboxPartnerConnector`` simulates a *permitted* partner API so the confirmation, idempotency
and reconciliation paths can be tested. It is only available when explicitly enabled in
non-production environments.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, ClassVar


class SubmissionError(Exception):
    """kind: timeout | captcha | legal_attestation | form_changed | missing_answer | rejected | auth"""

    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind, self.message = kind, message


@dataclass
class SubmissionResult:
    reference: str
    reliable: bool  # only a reliable provider confirmation may mark an application "submitted"


class SubmissionConnector:
    key: ClassVar[str] = ""
    automated: ClassVar[bool] = False

    def submit(self, *, idempotency_key: str, destination_domain: str, package: dict[str, Any]) -> SubmissionResult:
        raise NotImplementedError

    def status(self, idempotency_key: str) -> str:
        """'submitted' | 'not_found' | 'unknown'"""
        return "unknown"


class ManualHandoffConnector(SubmissionConnector):
    key = "manual_handoff"
    automated = False


class SandboxPartnerConnector(SubmissionConnector):
    """Test double for a permitted partner API. Stores submissions in memory."""

    key = "sandbox_partner"
    automated = True
    submissions: ClassVar[dict[str, dict[str, Any]]] = {}
    fail_next: ClassVar[list[str]] = []

    def submit(self, *, idempotency_key: str, destination_domain: str, package: dict[str, Any]) -> SubmissionResult:
        if idempotency_key in self.submissions:  # provider-side idempotency
            return SubmissionResult(self.submissions[idempotency_key]["reference"], True)
        mode = self.fail_next.pop(0) if self.fail_next else None
        if mode in ("captcha", "legal_attestation", "form_changed", "missing_answer", "rejected", "auth"):
            raise SubmissionError(mode, f"Destination requires user action: {mode}")
        ref = f"SBX-{len(self.submissions) + 1:05d}"
        self.submissions[idempotency_key] = {"reference": ref, "domain": destination_domain}
        if mode == "timeout_after_send":
            raise SubmissionError("timeout", "Provider timed out after receiving the submission")
        return SubmissionResult(ref, True)

    def status(self, idempotency_key: str) -> str:
        return "submitted" if idempotency_key in self.submissions else "not_found"


def sandbox_submission_enabled() -> bool:
    from app.core.config import get_settings

    return not get_settings().is_production and os.environ.get("APPLICATION_SANDBOX_SUBMISSION") == "1"


def connector_for_destination(domain: str | None) -> SubmissionConnector:
    if sandbox_submission_enabled() and domain and domain.endswith(".example"):
        return SandboxPartnerConnector()
    return ManualHandoffConnector()
