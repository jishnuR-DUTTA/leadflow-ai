"""Only the simulator is wired to the worker."""

from typing import Protocol
from uuid import NAMESPACE_URL, uuid5


class TemporaryFailure(Exception):
    """Retry only when delivery is known to be safe to retry."""


class PermanentFailure(Exception):
    pass


class DeliveryProvider(Protocol):
    idempotent: bool

    def send(
        self, key: str, lead_id: str, channel: str, conversation_id: str, message: str
    ) -> str: ...


class DemoDelivery:
    idempotent = True

    def __init__(self, failures: tuple[type[Exception], ...] = ()):
        self.failures = iter(failures)

    def send(self, key, lead_id, channel, conversation_id, message):
        if channel not in ("instagram", "website") or not message.startswith(
            "[Simulation] "
        ):
            raise PermanentFailure()
        if error := next(self.failures, None):
            raise error()
        # The transaction recording this receipt IS the simulated delivery.
        return str(uuid5(NAMESPACE_URL, "leadflow:demo:" + key))
