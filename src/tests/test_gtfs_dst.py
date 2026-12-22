"""GTFS times count from noon minus 12 hours, which isn't midnight on the days the clocks change."""

import datetime

import pandas as pd
import pytest

import gtfs
from util import EASTERN_TIME

SPRING_FORWARD = datetime.date(2026, 3, 8)
FALL_BACK = datetime.date(2026, 11, 1)
ORDINARY_DAY = datetime.date(2026, 10, 1)

TRIPS = pd.DataFrame(
    [
        {"route_id": "1", "trip_id": trip_id, "trip_short_name": trip_id, "direction_id": 0}
        for trip_id in ["first", "nine", "ten", "eleven"]
    ]
)

# Every trip has its own travel time and headway at the second stop, so matching the wrong one shows
STOP_TIMES = pd.DataFrame(
    [
        {"trip_id": trip_id, "stop_id": stop_id, "stop_sequence": sequence, "arrival_time": pd.Timedelta(time)}
        for trip_id, start, end in [
            ("first", "08:25:00", "08:30:00"),
            ("nine", "08:50:00", "09:00:00"),
            ("ten", "09:40:00", "10:00:00"),
            ("eleven", "10:15:00", "10:45:00"),
        ]
        for stop_id, sequence, time in [("start", 1, start), ("end", 2, end)]
    ]
)


def _event(service_date, event_time):
    return pd.DataFrame(
        [
            {
                "service_date": service_date,
                "route_id": "1",
                "trip_id": "ten",
                "direction_id": 0,
                "stop_id": "end",
                "event_time": event_time.replace(tzinfo=EASTERN_TIME),
            }
        ]
    )


def _event_at_10_02(service_date):
    return _event(service_date, datetime.datetime.combine(service_date, datetime.time(10, 2)))


@pytest.mark.parametrize("service_date", [SPRING_FORWARD, FALL_BACK, ORDINARY_DAY])
@pytest.mark.parametrize("add_headways", [gtfs.add_gtfs_headways, gtfs.batch_add_gtfs_headways])
def test_event_matches_the_trip_scheduled_at_its_clock_time(add_headways, service_date):
    result = add_headways(_event_at_10_02(service_date), TRIPS, STOP_TIMES).iloc[0]
    assert result.arrival_time == pd.Timedelta("10:02:00")
    assert result.scheduled_trip_id == "ten"
    assert result.scheduled_headway == 60 * 60
    assert result.scheduled_tt == 20 * 60


@pytest.mark.parametrize("service_date", [SPRING_FORWARD, FALL_BACK, ORDINARY_DAY])
def test_commuter_rail_arrival_time(service_date):
    result = gtfs.add_cr_scheduled_values(_event_at_10_02(service_date), TRIPS, STOP_TIMES, {}).iloc[0]
    assert result.arrival_time == pd.Timedelta("10:02:00")


@pytest.mark.parametrize("service_date", [SPRING_FORWARD, FALL_BACK, ORDINARY_DAY])
def test_after_midnight_belongs_to_the_previous_service_date(service_date):
    half_past_midnight = datetime.datetime.combine(service_date + datetime.timedelta(days=1), datetime.time(0, 30))
    result = gtfs.add_gtfs_headways(_event(service_date, half_past_midnight), TRIPS, STOP_TIMES).iloc[0]
    assert result.arrival_time == pd.Timedelta("24:30:00")
