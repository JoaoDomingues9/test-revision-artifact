import pytest
from voluptuous import Schema, Invalid, MultipleInvalid
from voluptuous.validators import Range, RangeInvalid


class TestRangeValidator:
    """Characterisation tests for voluptuous.validators.Range"""

    def test_range_with_min_and_max_included(self):
        """Default behavior: min and max are included in the valid range"""
        schema = Schema(Range(min=1, max=10))
        assert schema(1) == 1
        assert schema(5) == 5
        assert schema(10) == 10
        
        # Values outside range should raise MultipleInvalid
        with pytest.raises(MultipleInvalid) as exc_info:
            schema(0)
        assert "value must be at least 1" in str(exc_info.value)
        
        with pytest.raises(MultipleInvalid) as exc_info:
            schema(11)
        assert "value must be at most 10" in str(exc_info.value)

    def test_range_with_min_excluded(self):
        """When min_included=False, min value itself is invalid"""
        schema = Schema(Range(min=1, max=10, min_included=False))
        assert schema(2) == 2
        assert schema(10) == 10
        
        with pytest.raises(MultipleInvalid) as exc_info:
            schema(1)
        assert "value must be higher than 1" in str(exc_info.value)
        
        with pytest.raises(MultipleInvalid) as exc_info:
            schema(0)
        assert "value must be higher than 1" in str(exc_info.value)

    def test_range_with_max_excluded(self):
        """When max_included=False, max value itself is invalid"""
        schema = Schema(Range(min=1, max=10, max_included=False))
        assert schema(1) == 1
        assert schema(9) == 9
        
        with pytest.raises(MultipleInvalid) as exc_info:
            schema(10)
        assert "value must be lower than 10" in str(exc_info.value)
        
        with pytest.raises(MultipleInvalid) as exc_info:
            schema(11)
        assert "value must be lower than 10" in str(exc_info.value)

    def test_range_with_both_excluded(self):
        """Both min and max excluded"""
        schema = Schema(Range(min=1, max=10, min_included=False, max_included=False))
        assert schema(2) == 2
        assert schema(9) == 9
        
        with pytest.raises(MultipleInvalid) as exc_info:
            schema(1)
        assert "value must be higher than 1" in str(exc_info.value)
        
        with pytest.raises(MultipleInvalid) as exc_info:
            schema(10)
        assert "value must be lower than 10" in str(exc_info.value)

    def test_range_with_only_min(self):
        """Only min specified, no max"""
        schema = Schema(Range(min=5))
        assert schema(5) == 5
        assert schema(100) == 100
        
        with pytest.raises(MultipleInvalid) as exc_info:
            schema(4)
        assert "value must be at least 5" in str(exc_info.value)

    def test_range_with_only_max(self):
        """Only max specified, no min"""
        schema = Schema(Range(max=10))
        assert schema(0) == 0
        assert schema(10) == 10
        
        with pytest.raises(MultipleInvalid) as exc_info:
            schema(11)
        assert "value must be at most 10" in str(exc_info.value)

    def test_range_with_custom_message(self):
        """Custom error message is used when provided"""
        schema = Schema(Range(min=1, max=10, msg="custom error"))
        
        with pytest.raises(MultipleInvalid) as exc_info:
            schema(0)
        assert "custom error" in str(exc_info.value)
        
        with pytest.raises(MultipleInvalid) as exc_info:
            schema(11)
        assert "custom error" in str(exc_info.value)

    def test_range_with_none_value_raises_type_error(self):
        """None values raise RangeInvalid due to TypeError"""
        schema = Schema(Range(min=1, max=10))
        
        with pytest.raises(Invalid) as exc_info:
            schema(None)
        assert "invalid value or type (must have a partial ordering)" in str(exc_info.value)

    def test_range_with_incompatible_types_raises_type_error(self):
        """Incompatible types (e.g., string vs int) raise RangeInvalid"""
        schema = Schema(Range(min=1, max=10))
        
        with pytest.raises(Invalid) as exc_info:
            schema("5")
        assert "invalid value or type (must have a partial ordering)" in str(exc_info.value)

    def test_range_with_float_values(self):
        """Range works with float values"""
        schema = Schema(Range(min=1.5, max=9.5))
        assert schema(1.5) == 1.5
        assert schema(5.0) == 5.0
        assert schema(9.5) == 9.5
        
        with pytest.raises(MultipleInvalid) as exc_info:
            schema(1.4)
        assert "value must be at least 1.5" in str(exc_info.value)
        
        with pytest.raises(MultipleInvalid) as exc_info:
            schema(9.6)
        assert "value must be at most 9.5" in str(exc_info.value)

    def test_range_with_excluded_float_boundaries(self):
        """Range with excluded boundaries works with floats"""
        schema = Schema(Range(min=1.0, max=10.0, min_included=False, max_included=False))
        assert schema(1.1) == 1.1
        assert schema(9.9) == 9.9
        
        with pytest.raises(MultipleInvalid) as exc_info:
            schema(1.0)
        assert "value must be higher than 1.0" in str(exc_info.value)
        
        with pytest.raises(MultipleInvalid) as exc_info:
            schema(10.0)
        assert "value must be lower than 10.0" in str(exc_info.value)

    def test_range_repr(self):
        """Range repr includes all parameters"""
        r = Range(min=1, max=10, min_included=False, max_included=True, msg="test")
        expected = "Range(min=1, max=10, min_included=False, max_included=True, msg='test')"
        assert repr(r) == expected

    def test_range_with_zero_values(self):
        """Range works correctly with zero"""
        schema = Schema(Range(min=0, max=5))
        assert schema(0) == 0
        assert schema(5) == 5
        
        with pytest.raises(MultipleInvalid) as exc_info:
            schema(-1)
        assert "value must be at least 0" in str(exc_info.value)

    def test_range_with_negative_values(self):
        """Range works with negative numbers"""
        schema = Schema(Range(min=-10, max=-1))
        assert schema(-5) == -5
        assert schema(-10) == -10
        assert schema(-1) == -1
        
        with pytest.raises(MultipleInvalid) as exc_info:
            schema(-11)
        assert "value must be at least -10" in str(exc_info.value)
        
        with pytest.raises(MultipleInvalid) as exc_info:
            schema(0)
        assert "value must be at most -1" in str(exc_info.value)

    def test_range_with_excluded_negative_boundary(self):
        """Range with excluded negative boundary"""
        schema = Schema(Range(min=-10, max=10, min_included=False))
        assert schema(-9) == -9
        assert schema(10) == 10
        
        with pytest.raises(MultipleInvalid) as exc_info:
            schema(-10)
        assert "value must be higher than -10" in str(exc_info.value)

    def test_range_invalid_exception_type(self):
        """RangeInvalid is raised for invalid values"""
        validator = Range(min=1, max=10)
        
        with pytest.raises(RangeInvalid):
            validator(0)
        
        with pytest.raises(RangeInvalid):
            validator(11)
