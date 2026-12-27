"""Named account configuration (no passwords; placeholder users with job titles)."""

from __future__ import annotations

ROLE_LABELS: dict[str, str] = {
    "ceo": "CEO",
    "leader": "Leader",
    "data_analyst": "Data Analyst",
}
VALID_ROLES = tuple(ROLE_LABELS)

DEFAULT_ACCOUNTS: tuple[tuple[str, str], ...] = (
    ("user1", "ceo"),
    ("user2", "leader"),
    ("user3", "leader"),
    ("user4", "data_analyst"),
    ("user5", "data_analyst"),
)


def _account(account_id: str, role: str) -> dict[str, str]:
    return {"id": account_id, "role": role, "role_label": ROLE_LABELS[role]}


def parse_accounts(raw: str | None) -> list[dict[str, str]]:
    """Parse COMPANY_ACCOUNTS (``id:role,id:role,...``) or use the default set.

    Unset (``None``) uses the default accounts. Any other invalid value
    (empty string, malformed entry, empty/duplicate id, unknown role) raises
    ``ValueError`` so startup fails clearly.
    """
    if raw is None:
        return [_account(account_id, role) for account_id, role in DEFAULT_ACCOUNTS]

    text = raw.strip()
    if not text:
        raise ValueError("COMPANY_ACCOUNTS must not be empty")

    accounts: list[dict[str, str]] = []
    seen: set[str] = set()
    for part in text.split(","):
        entry = part.strip()
        if not entry:
            raise ValueError(f"COMPANY_ACCOUNTS has an empty entry in {raw!r}")
        account_id, sep, role = entry.partition(":")
        account_id = account_id.strip()
        role = role.strip().lower()
        if not sep:
            raise ValueError(f"COMPANY_ACCOUNTS entry {entry!r} must look like 'id:role'")
        if not account_id or any(ch.isspace() for ch in account_id):
            raise ValueError(f"COMPANY_ACCOUNTS entry {entry!r} has an invalid account id")
        if role not in ROLE_LABELS:
            raise ValueError(
                f"COMPANY_ACCOUNTS entry {entry!r} has invalid role {role!r}; "
                f"expected one of: {', '.join(VALID_ROLES)}"
            )
        if account_id in seen:
            raise ValueError(f"COMPANY_ACCOUNTS has duplicate account id {account_id!r}")
        seen.add(account_id)
        accounts.append(_account(account_id, role))
    return accounts
