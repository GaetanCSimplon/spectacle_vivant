"""A date as an .ics file (Google, Apple, Outlook). No price, no organiser: where and when only."""

import datetime
from zoneinfo import ZoneInfo

from django.conf import settings


def _escape(text):
    for old, new in (("\\", "\\\\"), (";", "\\;"), (",", "\\,"), ("\r", ""), ("\n", "\\n")):
        text = text.replace(old, new)
    return text


def _fold(line):
    """RFC 5545: at most 75 bytes per line, the next ones start with a space."""
    lines, current = [], ""
    for char in line:
        if len((current + char).encode()) > 75:
            lines.append(current)
            current = " "
        current += char
    return "\r\n".join([*lines, current])


def _utc(moment):
    return moment.astimezone(datetime.UTC).strftime("%Y%m%dT%H%M%SZ")


def ics(gig):
    """From the performance time for the length of the show; the whole day without a time."""
    if gig.performance_time:
        start = datetime.datetime.combine(
            gig.date, gig.performance_time, ZoneInfo(settings.TIME_ZONE)
        )
        end = start + datetime.timedelta(minutes=gig.show.duration_minutes)
        when = [f"DTSTART:{_utc(start)}", f"DTEND:{_utc(end)}"]
    else:
        when = [
            f"DTSTART;VALUE=DATE:{gig.date:%Y%m%d}",
            f"DTEND;VALUE=DATE:{gig.date + datetime.timedelta(days=1):%Y%m%d}",
        ]
    place = ", ".join(filter(None, [gig.venue.name, gig.venue.one_line_address]))
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Bord Pro//FR",
        "BEGIN:VEVENT",
        f"UID:gig-{gig.pk}@bordpro.fr",
        f"DTSTAMP:{_utc(datetime.datetime.now(datetime.UTC))}",
        *when,
        f"SUMMARY:{_escape(gig.show.title)}",
        f"LOCATION:{_escape(place)}",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    return "".join(_fold(line) + "\r\n" for line in lines)
