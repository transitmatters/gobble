import datetime
import os
import numpy as np
import pandas as pd
import pathlib
import shutil
from zoneinfo import ZoneInfo
from unittest.mock import Mock, patch
import pytest
from util import to_dateint

import gtfs

DATA_DIR = pathlib.Path("./src/tests/sample_data")


@pytest.fixture(scope="class")
def gtfs_test_data():
    """Load GTFS test data once per test class."""
    stop_times = pd.read_csv(
        DATA_DIR / "stops_times_mini.txt",
        dtype={"trip_id": str, "stop_id": str},
        usecols=gtfs.STOP_TIMES_COLS,
    )
    stop_times.arrival_time = pd.to_timedelta(stop_times.arrival_time)
    stop_times.departure_time = pd.to_timedelta(stop_times.departure_time)

    all_trips = pd.read_csv(DATA_DIR / "trips_mini.txt", dtype={"trip_short_name": str, "block_id": str})

    return {"stop_times": stop_times, "all_trips": all_trips}


def _format_expected_headway_df(expected: dict) -> pd.DataFrame:
    """Helper to format expected df because types are awful"""
    expected_df = pd.DataFrame([expected], index=[0])
    expected_df["arrival_time"] = expected_df["event_time"] - datetime.datetime(
        2024, 1, 4, tzinfo=ZoneInfo(key="US/Eastern")
    )
    expected_df["scheduled_tt"] = expected_df["scheduled_tt"].astype("int32")
    return expected_df


class TestGTFS:
    @pytest.fixture(autouse=True)
    def setup(self, gtfs_test_data):
        """Setup test data for all test methods."""
        self.stop_times = gtfs_test_data["stop_times"]
        self.all_trips = gtfs_test_data["all_trips"]

    def test_add_gtfs_headways_batch(self):
        # expected stop info....
        # 60063977,05:10:00,05:10:00,10003,5,,0,0,0,,,
        # on time, slightly late
        on_time = datetime.datetime(2024, 1, 4, 5, 11, 45, 188670, tzinfo=ZoneInfo(key="US/Eastern"))
        event = {
            "service_date": datetime.date(2024, 1, 4),
            "route_id": "1",
            "trip_id": "60063977",
            "direction_id": 0,
            "stop_id": "10003",
            "stop_sequence": 5,
            "vehicle_id": "0",  # TODO??
            "vehicle_label": "catbus",
            "event_type": "ARR",
            "event_time": on_time,
        }

        expected = {
            "service_date": datetime.date(2024, 1, 4),
            "route_id": "1",
            "trip_id": "60063977",
            "direction_id": 0,
            "stop_id": "10003",
            "stop_sequence": 5,
            "vehicle_id": "0",
            "vehicle_label": "catbus",
            "event_type": "ARR",
            "event_time": on_time,
            "arrival_time": None,
            "scheduled_headway": 900.0,
            "scheduled_trip_id": "60063977",
            "trip_id_gtfs": "60063977",
            "scheduled_tt": 180,
        }

        df = pd.DataFrame([event], index=[0])
        expected_df = _format_expected_headway_df(expected)

        post_df = gtfs.batch_add_gtfs_headways(df, self.all_trips, self.stop_times)
        pd.testing.assert_frame_equal(post_df, expected_df)

        # little early
        little_early = datetime.datetime(2024, 1, 4, 5, 9, 45, 188670, tzinfo=ZoneInfo(key="US/Eastern"))
        event["event_time"] = little_early
        expected["event_time"] = little_early
        df = pd.DataFrame([event], index=[0])
        expected_df = _format_expected_headway_df(expected)

        post_df = gtfs.batch_add_gtfs_headways(df, self.all_trips, self.stop_times)
        pd.testing.assert_frame_equal(post_df, expected_df)

        # very late: so late that we use the next stop for headway calcs
        very_late = datetime.datetime(2024, 1, 4, 5, 26, 45, 188670, tzinfo=ZoneInfo(key="US/Eastern"))
        event["event_time"] = very_late
        expected["event_time"] = very_late
        expected["scheduled_trip_id"] = "60063980"
        expected["trip_id_gtfs"] = "60063980"
        df = pd.DataFrame([event], index=[0])
        expected_df = _format_expected_headway_df(expected)

        post_df = gtfs.batch_add_gtfs_headways(df, self.all_trips, self.stop_times)
        pd.testing.assert_frame_equal(post_df, expected_df)

        # so early youve made the prior bus
        very_early = datetime.datetime(2024, 1, 4, 4, 45, 45, 188670, tzinfo=ZoneInfo(key="US/Eastern"))
        event["event_time"] = very_early
        expected["event_time"] = very_early
        expected["scheduled_headway"] = np.nan
        expected["scheduled_trip_id"] = "60063972"
        expected["trip_id_gtfs"] = "60063972"
        df = pd.DataFrame([event], index=[0])
        expected_df = _format_expected_headway_df(expected)

        post_df = gtfs.batch_add_gtfs_headways(df, self.all_trips, self.stop_times)
        pd.testing.assert_frame_equal(post_df, expected_df)

    def test_add_gtfs_headways(self):
        # expected stop info....
        # 60063977,05:10:00,05:10:00,10003,5,,0,0,0,,,
        # on time, slightly late
        on_time = datetime.datetime(2024, 1, 4, 5, 11, 45, 188670, tzinfo=ZoneInfo(key="US/Eastern"))
        event = {
            "service_date": datetime.date(2024, 1, 4),
            "route_id": "1",
            "trip_id": "60063977",
            "direction_id": 0,
            "stop_id": "10003",
            "stop_sequence": 5,
            "vehicle_id": "0",  # TODO??
            "vehicle_label": "catbus",
            "event_type": "ARR",
            "event_time": on_time,
        }

        expected = {
            "service_date": datetime.date(2024, 1, 4),
            "route_id": "1",
            "trip_id": "60063977",
            "direction_id": 0,
            "stop_id": "10003",
            "stop_sequence": 5,
            "vehicle_id": "0",
            "vehicle_label": "catbus",
            "event_type": "ARR",
            "event_time": on_time,
            "arrival_time": None,
            "scheduled_headway": 900.0,
            "scheduled_trip_id": "60063977",
            "trip_id_gtfs": "60063977",
            "scheduled_tt": 180,
        }

        df = pd.DataFrame([event], index=[0])
        expected_df = _format_expected_headway_df(expected)

        post_df = gtfs.add_gtfs_headways(df, self.all_trips, self.stop_times)
        pd.testing.assert_frame_equal(post_df, expected_df)

        # little early
        little_early = datetime.datetime(2024, 1, 4, 5, 9, 45, 188670, tzinfo=ZoneInfo(key="US/Eastern"))
        event["event_time"] = little_early
        expected["event_time"] = little_early
        df = pd.DataFrame([event], index=[0])
        expected_df = _format_expected_headway_df(expected)

        post_df = gtfs.add_gtfs_headways(df, self.all_trips, self.stop_times)
        pd.testing.assert_frame_equal(post_df, expected_df)

        # very late: so late that we use the next stop for headway calcs
        very_late = datetime.datetime(2024, 1, 4, 5, 26, 45, 188670, tzinfo=ZoneInfo(key="US/Eastern"))
        event["event_time"] = very_late
        expected["event_time"] = very_late
        expected["scheduled_trip_id"] = "60063980"
        expected["trip_id_gtfs"] = "60063980"
        df = pd.DataFrame([event], index=[0])
        expected_df = _format_expected_headway_df(expected)

        post_df = gtfs.add_gtfs_headways(df, self.all_trips, self.stop_times)
        pd.testing.assert_frame_equal(post_df, expected_df)

        # so early youve made the prior bus
        very_early = datetime.datetime(2024, 1, 4, 4, 45, 45, 188670, tzinfo=ZoneInfo(key="US/Eastern"))
        event["event_time"] = very_early
        expected["event_time"] = very_early
        expected["scheduled_headway"] = np.nan
        expected["scheduled_trip_id"] = "60063972"
        expected["trip_id_gtfs"] = "60063972"
        df = pd.DataFrame([event], index=[0])
        expected_df = _format_expected_headway_df(expected)

        post_df = gtfs.add_gtfs_headways(df, self.all_trips, self.stop_times)
        pd.testing.assert_frame_equal(post_df, expected_df)

    @pytest.mark.integration
    @patch("gtfs.urllib.request.urlretrieve")
    @patch("gtfs._download_gtfs_archives_list")
    @patch("gtfs.shutil.unpack_archive")
    def test_get_gtfs_archive_day_is_feed_returns_dir_of_day(self, mock_unpack, mock_download_list, mock_urlretrieve):
        # just a random day
        day_to_test: int = 20240807
        expected_path: str = f"data/gtfs_archives/{day_to_test}"

        # Mock the archives list to return data for this date
        mock_archives_df = pd.DataFrame(
            {
                "feed_start_date": [20240807],
                "feed_end_date": [20240813],
                "archive_url": [f"https://example.com/{day_to_test}.zip"],
            }
        )
        mock_download_list.return_value = mock_archives_df

        # Mock urlretrieve to return a fake zipfile path
        mock_urlretrieve.return_value = ("/tmp/fake.zip", None)

        # Create the expected directory so pathlib.Path.exists() returns True
        pathlib.Path(expected_path).mkdir(parents=True, exist_ok=True)

        result = gtfs.get_gtfs_archive(day_to_test)

        assert str(result) == expected_path
        assert pathlib.Path.exists(result)

        # cleanup
        shutil.rmtree(expected_path)

    @pytest.mark.integration
    @patch("gtfs.urllib.request.urlretrieve")
    @patch("gtfs._download_gtfs_archives_list")
    @patch("gtfs.shutil.unpack_archive")
    def test_get_gtfs_archive_day_not_feed_returns_dir_of_feed_containing_day(
        self, mock_unpack, mock_download_list, mock_urlretrieve
    ):
        # from https://cdn.mbta.com/archive/archived_feeds.txt
        # 20240802,20240806,"Summer 2024, 2024-08-09T21:10:59+00:00, version D",https://cdn.mbtace.com/archive/20240802.zip,fix: Correct wrong-direction stop sequences etc in existing Ashmont-Mattapan shuttle definition; Add shuttle activation for 08/16-18 Mattapan shuttle; Replace Mattapan Line service during 08/16-18 suspension for track work; Add missing 25:00 info to shuttle activation; Fix formatting; Whoops! Change
        day_to_test: int = 20240804
        expected_path: str = "data/gtfs_archives/20240802"

        # Mock the archives list to return a feed that spans the test date
        mock_archives_df = pd.DataFrame(
            {
                "feed_start_date": [20240802],
                "feed_end_date": [20240806],
                "archive_url": ["https://example.com/20240802.zip"],
            }
        )
        mock_download_list.return_value = mock_archives_df

        # Mock urlretrieve to return a fake zipfile path
        mock_urlretrieve.return_value = ("/tmp/fake.zip", None)

        # Create the expected directory so pathlib.Path.exists() returns True
        pathlib.Path(expected_path).mkdir(parents=True, exist_ok=True)

        result = gtfs.get_gtfs_archive(day_to_test)

        assert str(result) == expected_path
        assert pathlib.Path.exists(result)

        # cleanup
        shutil.rmtree(expected_path)

    @pytest.mark.integration
    def test_read_gtfs_date_exists_feed_is_read(self):
        # This test uses MBTA-specific route IDs and destinations
        day_to_test = datetime.date(2024, 8, 7)
        expected_path: str = f"data/gtfs_archives/{to_dateint(day_to_test)}"

        result = gtfs.read_gtfs(day_to_test)

        assert result.service_date == day_to_test

        orange_line_trips = result.trips_by_route_id("Orange")
        assert not orange_line_trips.empty

        # sanity check we have trips for each termini of the orange line
        assert "Forest Hills" in orange_line_trips["trip_headsign"].values
        assert "Oak Grove" in orange_line_trips["trip_headsign"].values

        # sanity check stops exist for the red line
        assert not result.stop_times_by_route_id("Red").empty
        # red line has stop data for ashmont
        assert "70094" in result.stop_times_by_route_id("Red")["stop_id"].values

        # the 1 bus has trips to harcard
        assert not result.trips_by_route_id("1").empty
        assert "Harvard" in result.trips_by_route_id("1")["trip_headsign"].values

        shutil.rmtree(expected_path)


class TestCleanupOldGtfsArchives:
    """Test cleanup_old_gtfs_archives function"""

    @pytest.fixture
    def temp_gtfs_dir(self, tmp_path, monkeypatch):
        """Point the GTFS archive dir at a temp directory with a known retention."""
        monkeypatch.setattr(gtfs, "MAIN_DIR", tmp_path)
        monkeypatch.setattr(gtfs, "GTFS_ARCHIVE_RETENTION_DAYS", 90)
        return tmp_path

    def _make_archive(self, base: pathlib.Path, name: str, age_days: int) -> pathlib.Path:
        """Create a fake archive directory whose mtime is age_days in the past."""
        archive_dir = base / name
        archive_dir.mkdir()
        (archive_dir / "trips.txt").write_text("trip_id\n")
        mtime = (datetime.datetime.now() - datetime.timedelta(days=age_days)).timestamp()
        os.utime(archive_dir, (mtime, mtime))
        return archive_dir

    def test_deletes_archives_older_than_retention(self, temp_gtfs_dir):
        self._make_archive(temp_gtfs_dir, "20200101", age_days=200)
        self._make_archive(temp_gtfs_dir, "20260601", age_days=1)

        deleted = gtfs.cleanup_old_gtfs_archives()

        assert deleted == 1
        assert not (temp_gtfs_dir / "20200101").exists()
        assert (temp_gtfs_dir / "20260601").exists()

    def test_keeps_archives_within_retention(self, temp_gtfs_dir):
        self._make_archive(temp_gtfs_dir, "20260501", age_days=30)
        self._make_archive(temp_gtfs_dir, "20260601", age_days=1)

        deleted = gtfs.cleanup_old_gtfs_archives()

        assert deleted == 0
        assert len([d for d in temp_gtfs_dir.iterdir() if d.is_dir()]) == 2

    def test_always_keeps_most_recent_archive(self, temp_gtfs_dir):
        # Only one archive and it is very old—it must still be retained as the active feed.
        self._make_archive(temp_gtfs_dir, "20190101", age_days=500)

        deleted = gtfs.cleanup_old_gtfs_archives()

        assert deleted == 0
        assert (temp_gtfs_dir / "20190101").exists()

    def test_ignores_archived_feeds_file(self, temp_gtfs_dir):
        (temp_gtfs_dir / gtfs.GTFS_ARCHIVES_FILENAME).write_text("data")
        self._make_archive(temp_gtfs_dir, "20200101", age_days=200)
        self._make_archive(temp_gtfs_dir, "20260601", age_days=1)

        deleted = gtfs.cleanup_old_gtfs_archives()

        assert deleted == 1
        assert (temp_gtfs_dir / gtfs.GTFS_ARCHIVES_FILENAME).exists()


class TestPrecomputedScheduledStops:
    """add_gtfs_headways with the cached schedule must give exactly what it gives when building it per event"""

    @pytest.fixture(autouse=True)
    def setup(self, gtfs_test_data):
        self.stop_times = gtfs_test_data["stop_times"]
        self.all_trips = gtfs_test_data["all_trips"]

    @pytest.mark.parametrize(
        "hour, minute",
        [(4, 45), (5, 9), (5, 11), (5, 26), (12, 0), (23, 59)],
    )
    def test_same_result_as_building_per_event(self, hour, minute):
        def event_df():
            return pd.DataFrame(
                [
                    {
                        "service_date": datetime.date(2024, 1, 4),
                        "route_id": "1",
                        "trip_id": "60063977",
                        "direction_id": 0,
                        "stop_id": "10003",
                        "stop_sequence": 5,
                        "vehicle_id": "0",
                        "vehicle_label": "catbus",
                        "event_type": "ARR",
                        "event_time": datetime.datetime(2024, 1, 4, hour, minute, 45, tzinfo=ZoneInfo("US/Eastern")),
                    }
                ],
                index=[0],
            )

        scheduled_stops = gtfs.build_scheduled_stops("1", self.all_trips, self.stop_times)
        built_per_event = gtfs.add_gtfs_headways(event_df(), self.all_trips, self.stop_times)
        precomputed = gtfs.add_gtfs_headways(event_df(), self.all_trips, self.stop_times, scheduled_stops)
        pd.testing.assert_frame_equal(precomputed, built_per_event)
        # matching an event must not modify the cached schedule
        pd.testing.assert_frame_equal(scheduled_stops, gtfs.build_scheduled_stops("1", self.all_trips, self.stop_times))


class TestUpdateGtfsThread:
    def test_retries_after_an_exception(self, caplog):
        """A failed update is logged and retried later, instead of ending the thread"""
        with (
            patch(
                "gtfs.update_current_gtfs_archive_if_necessary",
                side_effect=[FileNotFoundError("calendar.txt"), None],
            ) as mock_update,
            # KeyboardInterrupt isn't an Exception, so it ends the loop on the second sleep
            patch("gtfs.time.sleep", side_effect=[None, KeyboardInterrupt]) as mock_sleep,
            pytest.raises(KeyboardInterrupt),
        ):
            gtfs.update_gtfs_thread()

        assert mock_update.call_count == 2
        assert [c.args[0] for c in mock_sleep.call_args_list] == [600, 60]
        assert "Failed to update the GTFS archive" in caplog.text
        assert "calendar.txt" in caplog.text


class TestReleaseFreedMemory:
    def test_released_after_loading_a_new_archive(self):
        new_archive = Mock(service_date=datetime.date(2024, 1, 5))
        with (
            patch("gtfs.current_gtfs_archive", Mock(service_date=datetime.date(2024, 1, 4))),
            patch("gtfs.util.service_date", return_value=datetime.date(2024, 1, 5)),
            patch("gtfs.read_gtfs", return_value=new_archive),
            patch("gtfs.release_freed_memory") as mock_release,
        ):
            gtfs.update_current_gtfs_archive_if_necessary()
            assert gtfs.current_gtfs_archive is new_archive
            mock_release.assert_called_once()

    def test_not_released_when_archive_is_current(self):
        with (
            patch("gtfs.current_gtfs_archive", Mock(service_date=datetime.date(2024, 1, 5))),
            patch("gtfs.util.service_date", return_value=datetime.date(2024, 1, 5)),
            patch("gtfs.read_gtfs") as mock_read,
            patch("gtfs.release_freed_memory") as mock_release,
        ):
            gtfs.update_current_gtfs_archive_if_necessary()
            mock_read.assert_not_called()
            mock_release.assert_not_called()

    def test_no_op_without_glibc(self):
        with patch("gtfs.ctypes.CDLL", side_effect=OSError("libc.so.6: cannot open shared object file")):
            gtfs.release_freed_memory()

    def test_runs_where_available(self):
        # On Linux (production, CI) this really calls malloc_trim; elsewhere it's a no-op
        gtfs.release_freed_memory()


class TestReadGtfsIdTypes:
    def test_route_ids_stay_strings_in_a_large_trips_file(self, tmp_path):
        """pandas infers types chunk by chunk, so a trips.txt whose first 65,536+ rows are numeric bus routes used to
        come back with int route_ids next to str ones, and every event failed to merge against the schedule."""
        # The chunk size shrinks as columns are added, so use the MBTA's 12 columns: that makes it 65,536 rows
        numeric_rows = 70_000
        trip_ids = [f"t{i}" for i in range(numeric_rows)] + ["red-1"]
        route_ids = ["1"] * numeric_rows + ["Red"]
        pd.DataFrame(
            {
                "route_id": route_ids,
                "service_id": "WKDY",
                "trip_id": trip_ids,
                "trip_headsign": "Harvard",
                "trip_short_name": "",
                "direction_id": 0,
                "block_id": "C01-6",
                "shape_id": "010154",
                "wheelchair_accessible": 1,
                "trip_route_type": "",
                "route_pattern_id": "1-_-0",
                "bikes_allowed": 1,
            }
        ).to_csv(tmp_path / "trips.txt", index=False)
        days = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
        pd.DataFrame(
            [{"service_id": "WKDY", **{d: 1 for d in days}, "start_date": 20261201, "end_date": 20261231}]
        ).to_csv(tmp_path / "calendar.txt", index=False)
        pd.DataFrame(columns=["service_id", "date", "exception_type"]).to_csv(
            tmp_path / "calendar_dates.txt", index=False
        )
        pd.DataFrame({"stop_id": ["70061"], "parent_station": ["place-alfcl"]}).to_csv(
            tmp_path / "stops.txt", index=False
        )
        pd.DataFrame(
            {
                "trip_id": ["t0", "red-1"],
                "arrival_time": ["08:00:00", "08:00:00"],
                "departure_time": ["08:00:00", "08:00:00"],
                "stop_id": ["70061", "70061"],
                "stop_sequence": [1, 1],
            }
        ).to_csv(tmp_path / "stop_times.txt", index=False)

        with patch("gtfs.get_gtfs_archive", return_value=tmp_path):
            archive = gtfs.read_gtfs(datetime.date(2026, 12, 4))

        assert set(archive.trips.route_id.map(type)) == {str}
        assert len(archive.trips_by_route_id("1")) == numeric_rows
        assert not archive.trips_by_route_id("Red").empty
