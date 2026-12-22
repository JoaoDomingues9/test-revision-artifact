import pytest
from voluptuous import Schema, Invalid
from voluptuous.validators import All, Coerce, Length, Range


class TestAllValidator:
    """Characterisation tests for voluptuous.validators.All"""

    def test_all_with_single_validator(self):
        """All with a single validator should apply that validator"""
        validate = Schema(All('10', Coerce(int)))
        assert validate('10') == 10

    def test_all_with_multiple_validators_chain(self):
        """All should chain validators, passing output of one as input to next"""
        validate = Schema(All('5', Coerce(int), Coerce(str)))
        assert validate('5') == '5'

    def test_all_with_length_validator(self):
        """All should work with Length validator"""
        validate = Schema(All([1, 2, 3], Length(min=2)))
        assert validate([1, 2, 3]) == [1, 2, 3]

    def test_all_with_range_validator(self):
        """All should work with Range validator"""
        validate = Schema(All('15', Coerce(int), Range(min=10, max=20)))
        assert validate('15') == 15

    def test_all_raises_invalid_on_first_failure(self):
        """All should raise Invalid on first validator failure"""
        validate = Schema(All('abc', Coerce(int)))
        with pytest.raises(Invalid) as exc_info:
            validate('abc')
        assert 'int' in str(exc_info.value).lower() or 'invalid' in str(exc_info.value).lower()

    def test_all_raises_invalid_with_custom_message(self):
        """All should use custom message when provided"""
        validate = Schema(All('abc', Coerce(int), msg='Must be a number'))
        with pytest.raises(Invalid) as exc_info:
            validate('abc')
        assert 'Must be a number' in str(exc_info.value)

    def test_all_preserves_value_on_success(self):
        """All should return the final transformed value on success"""
        validate = Schema(All(5, Coerce(str), lambda x: x + ' items'))
        assert validate(5) == '5 items'

    def test_all_with_multiple_validators_all_pass(self):
        """All should return final value when all validators pass"""
        validate = Schema(All('100', Coerce(int), Range(min=0, max=200)))
        assert validate('100') == 100

    def test_all_with_range_failure(self):
        """All should raise Invalid when Range validator fails"""
        validate = Schema(All('5', Coerce(int), Range(min=10, max=20)))
        with pytest.raises(Invalid) as exc_info:
            validate('5')
        assert 'at least' in str(exc_info.value).lower() or 'invalid' in str(exc_info.value).lower()

    def test_all_with_length_failure(self):
        """All should raise Invalid when Length validator fails"""
        validate = Schema(All([1], Length(min=2)))
        with pytest.raises(Invalid) as exc_info:
            validate([1])
        assert 'length' in str(exc_info.value).lower() or 'invalid' in str(exc_info.value).lower()

    def test_all_with_none_value(self):
        """All should handle None values appropriately - None passes through Coerce(str) successfully"""
        validate = Schema(All(None, Coerce(str)))
        # Current behavior: None is coerced to 'None' string
        assert validate(None) == 'None'

    def test_all_with_callable_validator(self):
        """All should work with custom callable validators"""
        validate = Schema(All(5, lambda x: x * 2))
        assert validate(5) == 10

    def test_all_with_multiple_callable_validators(self):
        """All should chain multiple custom callables"""
        validate = Schema(All(1, lambda x: x + 1, lambda x: x * 3))
        assert validate(1) == 6

    def test_all_preserves_type_through_chain(self):
        """All should preserve type transformations through the chain"""
        validate = Schema(All('3.14', Coerce(float), Coerce(int)))
        assert validate('3.14') == 3

    def test_all_with_dict_input_and_validators(self):
        """All should work with dict inputs when validators support them"""
        validate = Schema(All({'a': 1}, lambda x: x.get('a', 0)))
        assert validate({'a': 1}) == 1

    def test_all_error_path_preserved(self):
        """All should preserve path information in error"""
        schema = Schema(All({'nested': All('abc', Coerce(int))}))
        with pytest.raises(Invalid) as exc_info:
            schema({'nested': 'abc'})
        # Check that the error message contains path information
        assert 'nested' in str(exc_info.value) or 'Invalid' in str(exc_info.value)
