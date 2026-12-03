from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class InvitationMessage:
    destination_email: str
    invitation_url: str
    organization_name: str
    job_title: str


class InvitationNotificationProvider(Protocol):
    """Provider-neutral delivery contract; implementations must not log message secrets."""

    def send(self, message: InvitationMessage) -> str:
        """Deliver an invitation and return a provider message identifier."""
        ...
