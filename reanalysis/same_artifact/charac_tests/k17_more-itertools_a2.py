import pytest
from more_itertools.recipes import running_median
from decimal import Decimal
from fractions import Fraction
import sys


class TestRunningMedian:
    """Characterisation tests for running_median function."""

    def test_basic_integers(self):
        """Test with basic integer inputs."""
        result = list(running_median([5, 9, 4, 12, 8, 9]))
        assert result == [5, 7, 5, 7, 8, 8.5]

    def test_basic_floats(self):
        """Test with basic float inputs."""
        result = list(running_median([5.0, 9.0, 4.0, 12.0, 8.0, 9.0]))
        assert result == [5.0, 7.0, 5.0, 7.0, 8.0, 8.5]

    def test_single_element(self):
        """Test with single element."""
        result = list(running_median([42]))
        assert result == [42]

    def test_two_elements(self):
        """Test with two elements."""
        result = list(running_median([1, 3]))
        assert result == [1, 2.0]

    def test_empty_iterable(self):
        """Test with empty iterable."""
        result = list(running_median([]))
        assert result == []

    def test_windowed_basic(self):
        """Test windowed running median with maxlen=3."""
        result = list(running_median([5.0, 9.0, 4.0, 12.0, 8.0, 9.0], maxlen=3))
        assert result == [5.0, 7.0, 5.0, 9.0, 8.0, 9.0]

    def test_windowed_single_element(self):
        """Test windowed with single element."""
        result = list(running_median([42], maxlen=3))
        assert result == [42]

    def test_windowed_two_elements(self):
        """Test windowed with two elements."""
        result = list(running_median([1, 3], maxlen=3))
        assert result == [1, 2.0]

    def test_windowed_empty(self):
        """Test windowed with empty iterable."""
        result = list(running_median([], maxlen=3))
        assert result == []

    def test_windowed_size_one(self):
        """Test windowed with window size 1."""
        result = list(running_median([5, 3, 8, 1], maxlen=1))
        assert result == [5, 3, 8, 1]

    def test_windowed_size_two(self):
        """Test windowed with window size 2."""
        result = list(running_median([1, 3, 2, 4], maxlen=2))
        assert result == [1, 2.0, 2.5, 3.0]

    def test_windowed_size_three(self):
        """Test windowed with window size 3."""
        result = list(running_median([1, 2, 3, 4, 5], maxlen=3))
        assert result == [1, 1.5, 2, 3, 4]

    def test_windowed_size_four(self):
        """Test windowed with window size 4."""
        result = list(running_median([1, 2, 3, 4, 5], maxlen=4))
        assert result == [1, 1.5, 2, 2.5, 3.5]

    def test_windowed_large_window(self):
        """Test windowed with window larger than input."""
        result = list(running_median([1, 2, 3], maxlen=10))
        assert result == [1, 1.5, 2]

    def test_windowed_zero_raises_error(self):
        """Test that window size 0 raises ValueError."""
        with pytest.raises(ValueError, match="Window size should be positive"):
            list(running_median([1, 2, 3], maxlen=0))

    def test_windowed_negative_raises_error(self):
        """Test that negative window size raises ValueError."""
        with pytest.raises(ValueError, match="Window size should be positive"):
            list(running_median([1, 2, 3], maxlen=-1))

    def test_windowed_non_integer_raises_error(self):
        """Test that non-integer window size raises TypeError."""
        with pytest.raises(TypeError):
            list(running_median([1, 2, 3], maxlen=2.5))

    def test_decimal_inputs(self):
        """Test with Decimal inputs."""
        result = list(running_median([Decimal('5'), Decimal('9'), Decimal('4')]))
        # Note: Due to negation in implementation for older Python versions,
        # results may differ slightly from statistics.median due to context rounding.
        # We test the actual behavior of the current implementation.
        assert len(result) == 3
        assert result[0] == Decimal('5')
        assert result[1] == Decimal('7')
        assert result[2] == Decimal('5')

    def test_fraction_inputs(self):
        """Test with Fraction inputs."""
        result = list(running_median([Fraction(5, 1), Fraction(9, 1), Fraction(4, 1)]))
        assert len(result) == 3
        assert result[0] == Fraction(5, 1)
        assert result[1] == Fraction(7, 1)
        assert result[2] == Fraction(5, 1)

    def test_mixed_numeric_types(self):
        """Test with mixed numeric types."""
        result = list(running_median([1, 2.0, Fraction(3, 1), Decimal('4')]))
        assert len(result) == 4
        assert result[0] == 1
        assert result[1] == 1.5
        assert result[2] == 2
        assert result[3] == 2.5

    def test_ascending_sequence(self):
        """Test with ascending sequence."""
        result = list(running_median([1, 2, 3, 4, 5]))
        assert result == [1, 1.5, 2, 2.5, 3]

    def test_descending_sequence(self):
        """Test with descending sequence."""
        result = list(running_median([5, 4, 3, 2, 1]))
        assert result == [5, 4.5, 4, 3.5, 3]

    def test_repeated_values(self):
        """Test with repeated values."""
        result = list(running_median([3, 3, 3, 3, 3]))
        assert result == [3, 3, 3, 3, 3]

    def test_windowed_repeated_values(self):
        """Test windowed with repeated values."""
        result = list(running_median([3, 3, 3, 3, 3], maxlen=3))
        assert result == [3, 3, 3, 3, 3]

    def test_large_input(self):
        """Test with larger input."""
        data = list(range(100))
        result = list(running_median(data))
        # For first 100 numbers, medians should be:
        # 0, 0.5, 1, 1.5, ..., 49.5
        assert len(result) == 100
        assert result[0] == 0
        assert result[1] == 0.5
        assert result[99] == 49.5

    def test_windowed_large_input(self):
        """Test windowed with larger input."""
        data = list(range(100))
        result = list(running_median(data, maxlen=5))
        # First 4 elements: window grows from 1 to 4
        # Then window size is fixed at 5
        assert len(result) == 100
        # First element: [0] -> 0
        assert result[0] == 0
        # Second element: [0,1] -> 0.5
        assert result[1] == 0.5
        # Third element: [0,1,2] -> 1
        assert result[2] == 1
        # Fourth element: [0,1,2,3] -> 1.5
        assert result[3] == 1.5
        # Fifth element: [0,1,2,3,4] -> 2
        assert result[4] == 2
        # Sixth element: [1,2,3,4,5] -> 3
        assert result[5] == 3

    def test_generator_input(self):
        """Test with generator input."""
        def gen():
            yield 1
            yield 3
            yield 2
        result = list(running_median(gen()))
        assert result == [1, 2.0, 2]

    def test_windowed_generator_input(self):
        """Test windowed with generator input."""
        def gen():
            yield 1
            yield 3
            yield 2
            yield 4
        result = list(running_median(gen(), maxlen=3))
        assert result == [1, 2.0, 2, 3]

    def test_complex_numbers_raises_error(self):
        """Test that complex numbers raise TypeError (unorderable)."""
        with pytest.raises(TypeError):
            list(running_median([1+0j, 2+0j]))

    def test_string_inputs_raises_error(self):
        """Test that string inputs raise TypeError (unorderable in median context)."""
        with pytest.raises(TypeError):
            list(running_median(['a', 'b', 'c']))

    def test_none_inputs_raises_error(self):
        """Test that None inputs raise TypeError."""
        with pytest.raises(TypeError):
            list(running_median([1, None, 3]))

    def test_infinity_values(self):
        """Test with infinity values."""
        result = list(running_median([1, float('inf'), 2]))
        assert len(result) == 3
        assert result[0] == 1
        assert result[1] == float('inf')
        assert result[2] == 2

    def test_negative_infinity(self):
        """Test with negative infinity."""
        result = list(running_median([1, float('-inf'), 2]))
        assert len(result) == 3
        assert result[0] == 1
        assert result[1] == float('-inf')
        assert result[2] == 1

    def test_nan_values(self):
        """Test with NaN values."""
        result = list(running_median([1, float('nan'), 2]))
        assert len(result) == 3
        # NaN comparisons are tricky, but we can check that we get 3 results
        assert result[0] == 1
        # The second median is NaN (median of [1, nan] is nan)
        assert result[1] != result[1]  # NaN check
        # The third median is also NaN (median of [1, nan, 2] is nan)
        assert result[2] != result[2]  # NaN check

    def test_very_large_numbers(self):
        """Test with very large numbers."""
        large = 10**100
        result = list(running_median([1, large, 2]))
        assert len(result) == 3
        assert result[0] == 1
        assert result[1] == large
        assert result[2] == 2

    def test_very_small_numbers(self):
        """Test with very small numbers."""
        small = 10**-100
        result = list(running_median([1, small, 2]))
        assert len(result) == 3
        assert result[0] == 1
        assert result[1] == small
        assert result[2] == 1
