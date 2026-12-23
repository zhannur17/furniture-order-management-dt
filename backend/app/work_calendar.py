"""Kazakhstan holiday closures for the reference workshop's Monday–Friday shifts.

Dates use the workshop's local calendar. The shift clock closes ordinary
weekends independently. Unattended curing can continue through closures.
"""
from datetime import date


# The official 2026 date list leaves 247 weekdays available. The change to
# Constitution Day took effect on July 1, 2026. Neither March 16 nor August 31
# was an observed holiday that year. Do not infer a closure from annual totals.
_HOLIDAYS = frozenset(date.fromisoformat(value) for value in (
    "2026-01-01", "2026-01-02", "2026-01-07",
    "2026-03-08", "2026-03-09",
    "2026-03-21", "2026-03-22", "2026-03-23", "2026-03-24", "2026-03-25",
    "2026-05-01", "2026-05-07", "2026-05-09", "2026-05-11", "2026-05-27",
    "2026-07-06", "2026-10-25", "2026-10-26", "2026-12-16",
    # January 2 falls on Saturday and is observed on January 4.
    "2027-01-01", "2027-01-02", "2027-01-04", "2027-01-07",
    # Nauryz runs March 21–23. The Sunday is observed on Wednesday, March 24.
    "2027-03-08", "2027-03-15", "2027-03-21", "2027-03-22", "2027-03-23", "2027-03-24",
    # The May 1 Saturday and May 9 Sunday move to the following Mondays.
    "2027-05-01", "2027-05-03", "2027-05-07", "2027-05-09", "2027-05-10",
    "2027-07-06", "2027-10-25", "2027-12-16",
))


def holiday_dates() -> frozenset[date]:
    """Return local holiday dates and their observed days, including holiday weekends."""
    return _HOLIDAYS


def calendar_info() -> dict:
    """Return the evidence and exact bounds of the offline holiday calendar."""
    return {
        "country": "KZ",
        "timezone": "Asia/Almaty",
        "workweek": "Monday to Friday",
        "coverage_start": "2026-01-01",
        "coverage_end": "2027-12-31",
        "coverage": "Published 2026 holiday list and 2027 fixed holidays with statutory observed days.",
        "limitations": (
            "The first day of Qurban Ait is a day off. Its 2027 lunar date remains provisional "
            "and is excluded from this list pending confirmation. Exceptional date swaps, working "
            "Saturdays and factory shutdowns are not modeled. Outside coverage only weekends are excluded."
        ),
        "holiday_dates": [d.isoformat() for d in sorted(_HOLIDAYS)],
        "sources": [
            {"title": "Kazakhstan holiday and observed date list for 2026",
             "url": "https://www.gov.kz/article/33969?lang=ru"},
            {"title": "Law on holidays, Articles 2, 3 and 5, effective July 1, 2026",
             "url": "https://old.adilet.zan.kz/kaz/docs/Z010000267_/compare"},
            {"title": "Labour Code, Articles 84 and 85 on religious days off and exceptional transfers",
             "url": "https://old.adilet.zan.kz/eng/docs/K1500000414/compare/rus"},
            {"title": "Religious calendars of the Spiritual Administration of Muslims of Kazakhstan",
             "url": "https://www.muftyat.kz/kk/holiday/?cid=dini-kunder-kestesi"},
            {"title": "Almaty public notice on New Year and Christmas closures in 2027",
             "url": "https://www.gov.kz/org/almaty-bala/press/news/details/1352835?lang=ru"},
        ],
    }
