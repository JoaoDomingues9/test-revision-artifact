import pytest
from datetime import timedelta, tzinfo
from boltons.timeutils import ConstantTZInfo


class TestConstantTZInfo:
    """Characterisation tests for ConstantTZInfo class."""

    def test_default_initialization(self):
        """Test default initialization values."""
        tz = ConstantTZInfo()
        assert tz.name == "ConstantTZ"
        assert tz.offset == timedelta(0)
        assert tz.utcoffset_hours == 0.0

    def test_custom_initialization(self):
        """Test initialization with custom name and offset."""
        offset = timedelta(hours=5, minutes=30)
        tz = ConstantTZInfo(name="IST", offset=offset)
        assert tz.name == "IST"
        assert tz.offset == offset
        assert tz.utcoffset_hours == 5.5

    def test_negative_offset(self):
        """Test with negative offset (e.g., US Eastern Time)."""
        offset = timedelta(hours=-5)
        tz = ConstantTZInfo(name="EST", offset=offset)
        assert tz.utcoffset_hours == -5.0

    def test_fractional_offset(self):
        """Test with fractional hour offset."""
        offset = timedelta(hours=5, minutes=45)
        tz = ConstantTZInfo(name="NPT", offset=offset)
        assert tz.utcoffset_hours == 5.75

    def test_utcoffset_method(self):
        """Test utcoffset method returns the stored offset."""
        offset = timedelta(hours=2)
        tz = ConstantTZInfo(name="CET", offset=offset)
        # Should return the same offset regardless of datetime argument
        assert tz.utcoffset(None) == offset
        assert tz.utcoffset(tzinfo()) == offset  # Using tzinfo as dummy datetime

    def test_tzname_method(self):
        """Test tzname method returns the stored name."""
        tz = ConstantTZInfo(name="UTC+3")
        assert tz.tzname(None) == "UTC+3"
        assert tz.tzname(tzinfo()) == "UTC+3"

    def test_dst_method(self):
        """Test dst method always returns zero timedelta."""
        tz = ConstantTZInfo()
        assert tz.dst(None) == timedelta(0)
        assert tz.dst(tzinfo()) == timedelta(0)

    def test_repr_method(self):
        """Test __repr__ returns expected string representation."""
        offset = timedelta(hours=1)
        tz = ConstantTZInfo(name="CET", offset=offset)
        expected_repr = "ConstantTZInfo(name='CET', offset=datetime.timedelta(seconds=3600))"
        assert repr(tz) == expected_repr

    def test_repr_with_zero_offset(self):
        """Test __repr__ with zero offset."""
        tz = ConstantTZInfo()
        expected_repr = "ConstantTZInfo(name='ConstantTZ', offset=datetime.timedelta(0))"
        assert repr(tz) == expected_repr

    def test_repr_with_negative_offset(self):
        """Test __repr__ with negative offset."""
        offset = timedelta(hours=-8)
        tz = ConstantTZInfo(name="PST", offset=offset)
        expected_repr = "ConstantTZInfo(name='PST', offset=datetime.timedelta(days=-1, seconds=57600))"
        assert repr(tz) == expected_repr

    def test_utcoffset_hours_calculation(self):
        """Test utcoffset_hours property calculation for various offsets."""
        # 1 hour
        tz1 = ConstantTZInfo(offset=timedelta(hours=1))
        assert tz1.utcoffset_hours == 1.0

        # 30 minutes
        tz2 = ConstantTZInfo(offset=timedelta(minutes=30))
        assert tz2.utcoffset_hours == 0.5

        # 15 minutes
        tz3 = ConstantTZInfo(offset=timedelta(minutes=15))
        assert tz3.utcoffset_hours == 0.25

        # 2 hours, 45 minutes
        tz4 = ConstantTZInfo(offset=timedelta(hours=2, minutes=45))
        assert tz4.utcoffset_hours == 2.75

        # Negative offset
        tz5 = ConstantTZInfo(offset=timedelta(hours=-7, minutes=30))
        assert tz5.utcoffset_hours == -7.5

    def test_offset_unchanged_over_time(self):
        """Verify that the offset remains constant regardless of datetime argument."""
        offset = timedelta(hours=9)
        tz = ConstantTZInfo(name="JST", offset=offset)
        
        # Test with various datetime objects (or None)
        assert tz.utcoffset(None) == offset
        assert tz.utcoffset(tzinfo()) == offset
        
        # Even if we pass a datetime with DST, it should ignore it
        from datetime import datetime
        dt_summer = datetime(2023, 7, 15)
        dt_winter = datetime(2023, 1, 15)
        assert tz.utcoffset(dt_summer) == offset
        assert tz.utcoffset(dt_winter) == offset
