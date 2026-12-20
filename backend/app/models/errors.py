"""Domain errors. Controllers translate these to HTTP (see controllers/errors.py)."""


class DomainError(ValueError):
    """A business rule was violated; the message is safe to show to the user. (HTTP 422)"""


class NotFound(DomainError):  # HTTP 404
    pass


class Conflict(DomainError):  # HTTP 409
    pass
