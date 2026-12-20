"""Errors raised by the service layer. Routes translate them to HTTP statuses."""


class OrderDeskError(Exception):
    """Base class for expected, caller-visible failures."""


class NotFound(OrderDeskError):
    """The requested record does not exist."""


class ValidationError(OrderDeskError):
    """The input is not acceptable."""


class OrderStateError(OrderDeskError):
    """The order is in a state that does not allow the operation."""
