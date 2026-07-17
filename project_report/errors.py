"""Shared error definitions for project report generation."""


class InputValidationError(ValueError):
    """Raised when report-generation input violates the public contract."""


class PdfExtractionError(ValueError):
    """Raised when a paper PDF cannot provide trustworthy source text."""


class TeamPositionError(ValueError):
    """Raised when requested team position cannot fit the frozen team size."""


class UnknownSkeletonError(LookupError):
    """Raised when no Typst skeleton is registered for a selected style."""


class FrozenStateViolation(RuntimeError):
    """Raised when compile repair observes a change to frozen run state."""
