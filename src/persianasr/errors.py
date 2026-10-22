"""Predictable public errors; never include audio or transcript contents in logs."""


class PersianASRError(Exception):
    """Base class for operational failures."""


class AudioError(PersianASRError):
    pass


class CapabilityError(PersianASRError):
    pass


class BackendError(PersianASRError):
    pass
