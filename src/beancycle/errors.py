"""User-facing exceptions for controlled BeanCycle failures."""


class BeanCycleError(Exception):
    """Raised when BeanCycle cannot safely plan or commit a run."""
