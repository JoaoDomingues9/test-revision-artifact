import pytest
from more_itertools.recipes import all_equal


class TestAllEqual:
    """Characterisation tests for the all_equal function."""

    def test_empty_iterable(self):
        """Empty iterable should return True."""
        assert all_equal([]) is True

    def test_single_element(self):
        """Single element iterable should return True."""
        assert all_equal([1]) is True
        assert all_equal(['a']) is True
        assert all_equal([None]) is True

    def test_all_equal_strings(self):
        """Strings with all equal characters should return True."""
        assert all_equal('aaaa') is True
        assert all_equal('1111') is True
        assert all_equal('   ') is True  # spaces

    def test_not_all_equal_strings(self):
        """Strings with different characters should return False."""
        assert all_equal('aaab') is False
        assert all_equal('ab') is False
        assert all_equal('abc') is False

    def test_all_equal_numbers(self):
        """Lists of equal numbers should return True."""
        assert all_equal([1, 1, 1, 1]) is True
        assert all_equal([0, 0]) is True
        assert all_equal([3.14, 3.14]) is True

    def test_not_all_equal_numbers(self):
        """Lists with different numbers should return False."""
        assert all_equal([1, 2, 3]) is False
        assert all_equal([1, 1, 2]) is False

    def test_all_equal_with_key_casefold(self):
        """Case-insensitive comparison using str.casefold."""
        assert all_equal('AaaA', key=str.casefold) is True
        assert all_equal('AaAa', key=str.casefold) is True
        assert all_equal('AaAb', key=str.casefold) is False

    def test_all_equal_with_key_predicate(self):
        """Using a key function that returns a boolean."""
        # All elements satisfy x < 10
        assert all_equal([1, 2, 3], key=lambda x: x < 10) is True
        # All elements satisfy x >= 0
        assert all_equal([-1, 0, 1], key=lambda x: x >= 0) is False
        # All elements satisfy x % 2 == 0 (all even)
        assert all_equal([2, 4, 6], key=lambda x: x % 2 == 0) is True
        # Mixed even/odd
        assert all_equal([2, 3, 4], key=lambda x: x % 2 == 0) is False

    def test_all_equal_with_key_none(self):
        """When key is None, direct comparison is used."""
        assert all_equal([None, None]) is True
        assert all_equal([None, 1]) is False

    def test_all_equal_with_key_transforming_to_same_value(self):
        """Different items that transform to same value should be equal."""
        assert all_equal(['a', 'A'], key=str.lower) is True
        assert all_equal(['hello', 'HELLO'], key=str.upper) is True

    def test_all_equal_with_mixed_types_same_value(self):
        """Different types that compare equal should be considered equal."""
        # Note: [1.0, 1, 1] returns True because 1.0 == 1 in Python
        assert all_equal([1, 1.0]) is True  # int and float equality
        assert all_equal([True, 1]) is True  # bool and int equality in Python

    def test_all_equal_with_mixed_types_different_value(self):
        """Different types that compare unequal should return False."""
        assert all_equal([1, 2.0]) is False
        assert all_equal([True, 0]) is False  # True != 0

    def test_all_equal_with_generator(self):
        """Should work with generators."""
        gen = (x for x in [1, 1, 1])
        assert all_equal(gen) is True

    def test_all_equal_with_iterator_consumed_once(self):
        """Function should consume iterator only once (as per implementation)."""
        # Create a counter to verify iteration
        count = [0]
        def counting_iter():
            for x in [1, 1]:
                count[0] += 1
                yield x
        
        result = all_equal(counting_iter())
        assert result is True
        # Should have consumed exactly 2 elements (first + second check)
        assert count[0] == 2

    def test_all_equal_with_key_none_vs_no_key(self):
        """Verify that key=None behaves the same as no key argument."""
        data = [1, 1, 1]
        assert all_equal(data) == all_equal(data, key=None)
        
        data = [1, 2, 1]
        assert all_equal(data) == all_equal(data, key=None)

    def test_all_equal_with_float_and_int(self):
        """Verify float/int equality behavior matches current implementation."""
        # The test failure showed [1.0, 1, 1] returns True, so we characterise that
        assert all_equal([1.0, 1, 1]) is True
        assert all_equal([1, 1.0, 1]) is True
        assert all_equal([1, 1, 1.0]) is True
