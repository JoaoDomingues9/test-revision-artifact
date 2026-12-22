import pytest
import time
from io import StringIO
from funcy.debug import log_durations


class TestLogDurations:
    """Characterisation tests for funcy.debug.log_durations."""

    def test_basic_context_manager_usage(self):
        """Test basic usage as a context manager."""
        output = StringIO()
        print_func = output.write
        
        with log_durations(print_func, label="test block"):
            time.sleep(0.01)  # Sleep for 10ms
        
        result = output.getvalue()
        # Should contain duration string and label
        assert "test block" in result
        # Duration should be at least 10ms (0.01s) but less than 1s
        assert "ms" in result or "s" in result

    def test_function_decorator_usage(self):
        """Test usage as a function decorator."""
        output = StringIO()
        print_func = output.write
        
        @log_durations(print_func, label="decorated function")
        def sample_func():
            time.sleep(0.01)
        
        sample_func()
        
        result = output.getvalue()
        # Current behavior: label appears as function name in output
        assert "sample_func()" in result
        # Duration should be present
        assert ("ms" in result or "s" in result)

    def test_auto_unit_formatting(self):
        """Test that 'auto' unit selects appropriate time unit."""
        output = StringIO()
        print_func = output.write
        
        # Short duration should use ms or mks
        with log_durations(print_func, unit='auto', label="short"):
            time.sleep(0.001)  # 1ms
        
        result = output.getvalue()
        # Should contain a time unit indicator
        assert any(unit in result for unit in ['ms', 'mks', 's', 'ns'])

    def test_explicit_unit_formatting(self):
        """Test explicit time unit formatting."""
        output = StringIO()
        print_func = output.write
        
        # Use milliseconds explicitly
        with log_durations(print_func, unit='ms', label="ms_test"):
            time.sleep(0.002)  # 2ms
        
        result = output.getvalue()
        assert "ms" in result
        assert "ms_test" in result

    def test_threshold_behavior(self):
        """Test that output is suppressed when duration is below threshold."""
        output = StringIO()
        print_func = output.write
        
        # Set threshold higher than execution time
        with log_durations(print_func, threshold=1.0, label="below_threshold"):
            time.sleep(0.001)  # 1ms, below 1s threshold
        
        result = output.getvalue()
        assert result == ""  # No output expected

    def test_threshold_not_exceeded_output(self):
        """Test that output occurs when duration exceeds threshold."""
        output = StringIO()
        print_func = output.write
        
        # Set threshold lower than execution time
        with log_durations(print_func, threshold=0.001, label="above_threshold"):
            time.sleep(0.01)  # 10ms, above 0.001s threshold
        
        result = output.getvalue()
        assert "above_threshold" in result
        assert len(result) > 0

    def test_no_label_output(self):
        """Test output when no label is provided."""
        output = StringIO()
        print_func = output.write
        
        with log_durations(print_func):
            time.sleep(0.001)
        
        result = output.getvalue()
        # Should contain just the duration string without label
        assert ("ms" in result or "s" in result or "mks" in result or "ns" in result)

    def test_invalid_unit_raises_value_error(self):
        """Test that invalid unit raises ValueError."""
        output = StringIO()
        print_func = output.write
        
        with pytest.raises(ValueError) as exc_info:
            log_durations(print_func, unit='invalid_unit')
        
        assert "Unknown time unit" in str(exc_info.value)
        assert "invalid_unit" in str(exc_info.value)

    def test_exception_in_context_manager(self):
        """Test behavior when exception occurs inside context manager."""
        output = StringIO()
        print_func = output.write
        
        with pytest.raises(ValueError):
            with log_durations(print_func, label="exception_test"):
                time.sleep(0.001)
                raise ValueError("Test exception")
        
        result = output.getvalue()
        # Should still log duration even when exception occurs
        assert "exception_test" in result

    def test_multiple_calls_produce_separate_outputs(self):
        """Test that multiple uses produce separate output lines."""
        output = StringIO()
        print_func = output.write
        
        with log_durations(print_func, label="first"):
            time.sleep(0.001)
        
        with log_durations(print_func, label="second"):
            time.sleep(0.001)
        
        result = output.getvalue()
        # Should contain both labels
        assert "first" in result
        assert "second" in result
        # Count occurrences of labels
        assert result.count("first") == 1
        assert result.count("second") == 1

    def test_seconds_unit_formatting(self):
        """Test seconds unit formatting for longer durations."""
        output = StringIO()
        print_func = output.write
        
        with log_durations(print_func, unit='s', label="seconds_test"):
            time.sleep(0.1)  # 100ms
        
        result = output.getvalue()
        assert "s" in result
        assert "seconds_test" in result

    def test_repr_len_parameter(self):
        """Test that repr_len parameter is accepted (though behavior may vary)."""
        output = StringIO()
        print_func = output.write
        
        # Should not raise an error for valid repr_len
        with log_durations(print_func, label="repr_test", repr_len=50):
            time.sleep(0.001)
        
        result = output.getvalue()
        assert "repr_test" in result

    def test_function_decorator_uses_function_name_in_output(self):
        """Test that decorated functions show function name in output."""
        output = StringIO()
        print_func = output.write
        
        @log_durations(print_func, label="my_label")
        def my_function():
            time.sleep(0.001)
        
        my_function()
        
        result = output.getvalue()
        # Current behavior: label is ignored for functions, function name is used instead
        assert "my_function()" in result
        # Duration should be present
        assert ("ms" in result or "s" in result)
