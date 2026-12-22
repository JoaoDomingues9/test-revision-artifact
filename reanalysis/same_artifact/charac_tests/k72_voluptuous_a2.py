import pytest
from voluptuous import Schema, Invalid, MultipleInvalid
from voluptuous.validators import Range, RangeInvalid


class TestRangeValidator:
    """Characterisation tests for voluptuous.validators.Range"""

    def test_range_with_min_and_max_included(self):
        """Test Range with min=1, max=10, both included (default)"""
        s = Schema(Range(min=1, max=10))
        assert s(1) == 1
        assert s(5) == 5
        assert s(10) == 10
        
        # Values outside range should raise MultipleInvalid
        with pytest.raises(MultipleInvalid) as exc_info:
            s(0)
        assert 'value must be at least 1' in str(exc_info.value)
        
        with pytest.raises(MultipleInvalid) as exc_info:
            s(11)
        assert 'value must be at most 10' in str(exc_info.value)

    def test_range_min_excluded(self):
        """Test Range with min excluded (min_included=False)"""
        s = Schema(Range(min=1, max=10, min_included=False))
        assert s(5) == 5
        assert s(10) == 10
        
        # Value equal to min should fail
        with pytest.raises(MultipleInvalid) as exc_info:
            s(1)
        assert 'value must be higher than 1' in str(exc_info.value)
        
        # Value below min should fail
        with pytest.raises(MultipleInvalid) as exc_info:
            s(0)
        assert 'value must be higher than 1' in str(exc_info.value)

    def test_range_max_excluded(self):
        """Test Range with max excluded (max_included=False)"""
        s = Schema(Range(max=10, max_included=False))
        assert s(5) == 5
        assert s(9.9) == 9.9
        
        # Value equal to max should fail
        with pytest.raises(MultipleInvalid) as exc_info:
            s(10)
        assert 'value must be lower than 10' in str(exc_info.value)
        
        # Value above max should fail
        with pytest.raises(MultipleInvalid) as exc_info:
            s(11)
        assert 'value must be lower than 10' in str(exc_info.value)

    def test_range_both_excluded(self):
        """Test Range with both min and max excluded"""
        s = Schema(Range(min=1, max=10, min_included=False, max_included=False))
        assert s(5) == 5
        assert s(9.9) == 9.9
        
        # Boundary values should fail
        with pytest.raises(MultipleInvalid) as exc_info:
            s(1)
        assert 'value must be higher than 1' in str(exc_info.value)
        
        with pytest.raises(MultipleInvalid) as exc_info:
            s(10)
        assert 'value must be lower than 10' in str(exc_info.value)

    def test_range_only_min(self):
        """Test Range with only min specified"""
        s = Schema(Range(min=5))
        assert s(5) == 5
        assert s(10) == 10
        assert s(100) == 100
        
        with pytest.raises(MultipleInvalid) as exc_info:
            s(4)
        assert 'value must be at least 5' in str(exc_info.value)

    def test_range_only_max(self):
        """Test Range with only max specified"""
        s = Schema(Range(max=10))
        assert s(0) == 0
        assert s(10) == 10
        assert s(-5) == -5
        
        with pytest.raises(MultipleInvalid) as exc_info:
            s(11)
        assert 'value must be at most 10' in str(exc_info.value)

    def test_range_custom_message(self):
        """Test Range with custom error message"""
        s = Schema(Range(min=1, max=10, msg="custom error"))
        
        with pytest.raises(MultipleInvalid) as exc_info:
            s(0)
        assert 'custom error' in str(exc_info.value)

    def test_range_type_error_with_none(self):
        """Test Range raises MultipleInvalid for None value (current behavior)"""
        s = Schema(Range(min=1, max=10))
        
        # Current behavior: raises MultipleInvalid (not RangeInvalid directly)
        with pytest.raises(MultipleInvalid) as exc_info:
            s(None)
        assert 'invalid value or type' in str(exc_info.value)

    def test_range_type_error_with_incompatible_types(self):
        """Test Range raises MultipleInvalid for incompatible types (current behavior)"""
        s = Schema(Range(min=1, max=10))
        
        # Current behavior: raises MultipleInvalid (not RangeInvalid directly)
        with pytest.raises(MultipleInvalid) as exc_info:
            s("string")
        assert 'invalid value or type' in str(exc_info.value)

    def test_range_with_floats(self):
        """Test Range works with floats"""
        s = Schema(Range(min=1.5, max=9.5))
        assert s(1.5) == 1.5
        assert s(5.0) == 5.0
        assert s(9.5) == 9.5
        
        with pytest.raises(MultipleInvalid) as exc_info:
            s(1.4)
        assert 'value must be at least 1.5' in str(exc_info.value)

    def test_range_repr(self):
        """Test Range.__repr__"""
        r = Range(min=1, max=10, min_included=False, max_included=True, msg="test")
        expected = "Range(min=1, max=10, min_included=False, max_included=True, msg='test')"
        assert repr(r) == expected

    def test_range_with_zero(self):
        """Test Range with zero values"""
        s = Schema(Range(min=0, max=0))
        assert s(0) == 0
        
        with pytest.raises(MultipleInvalid) as exc_info:
            s(1)
        assert 'value must be at most 0' in str(exc_info.value)

    def test_range_with_negative_numbers(self):
        """Test Range with negative numbers"""
        s = Schema(Range(min=-10, max=-1))
        assert s(-5) == -5
        assert s(-10) == -10
        assert s(-1) == -1
        
        with pytest.raises(MultipleInvalid) as exc_info:
            s(-11)
        assert 'value must be at least -10' in str(exc_info.value)
        
        with pytest.raises(MultipleInvalid) as exc_info:
            s(0)
        assert 'value must be at most -1' in str(exc_info.value)

    def test_range_with_exactly_boundary_values(self):
        """Test exact boundary behavior for all combinations"""
        # min_included=True, max_included=True
        s1 = Schema(Range(min=1, max=10))
        assert s1(1) == 1
        assert s1(10) == 10
        
        # min_included=False, max_included=True
        s2 = Schema(Range(min=1, max=10, min_included=False))
        assert s2(10) == 10
        with pytest.raises(MultipleInvalid):
            s2(1)
        
        # min_included=True, max_included=False
        s3 = Schema(Range(min=1, max=10, max_included=False))
        assert s3(1) == 1
        with pytest.raises(MultipleInvalid):
            s3(10)
        
        # min_included=False, max_included=False
        s4 = Schema(Range(min=1, max=10, min_included=False, max_included=False))
        with pytest.raises(MultipleInvalid):
            s4(1)
        with pytest.raises(MultipleInvalid):
            s4(10)
