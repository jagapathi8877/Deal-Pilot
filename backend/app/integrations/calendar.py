"""Injected Google Calendar API service. The disconnected application never constructs a live client."""

from googleapiclient.errors import HttpError


def remove(service, calendar_id, booking):
    if booking["status"] != "cancelled":
        raise ValueError("Committed cancellation required")
    event_id = booking["id"].hex
    try:
        service.events().delete(calendarId=calendar_id, eventId=event_id).execute()
    except HttpError as exc:
        if exc.resp.status not in (404, 410):
            raise
    return event_id


def sync(service, calendar_id, booking):
    if booking["status"] != "confirmed":
        raise ValueError("Committed booking required")
    event_id = booking["id"].hex
    body = {
        "id": event_id,
        "summary": "Wedding reservation",
        "start": {"dateTime": booking["starts_at"].isoformat(), "timeZone": "Asia/Kolkata"},
        "end": {"dateTime": booking["ends_at"].isoformat(), "timeZone": "Asia/Kolkata"},
    }
    events = service.events()
    try:
        return events.insert(calendarId=calendar_id, body=body).execute()["id"]
    except HttpError as exc:
        if exc.resp.status != 409:
            raise
        return events.update(calendarId=calendar_id, eventId=event_id, body=body).execute()["id"]
