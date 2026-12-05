"""Inactive future adapter. WAHA is the sole WhatsApp integration."""


def send(*args, **kwargs):
    raise NotImplementedError("Meta adapter is disabled")
