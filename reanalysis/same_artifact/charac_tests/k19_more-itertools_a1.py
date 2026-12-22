import pytest
from more_itertools.more import AbortThread


class TestAbortThread:
    """Characterisation tests for AbortThread class."""

    def test_abort_thread_is_base_exception(self):
        """AbortThread should be a subclass of BaseException."""
        assert issubclass(AbortThread, BaseException)

    def test_abort_thread_can_be_raised(self):
        """AbortThread should be raisable like any exception."""
        with pytest.raises(AbortThread):
            raise AbortThread()

    def test_abort_thread_instance_is_exception(self):
        """AbortThread instance should be an instance of BaseException."""
        exc = AbortThread()
        assert isinstance(exc, BaseException)

    def test_abort_thread_with_no_args(self):
        """AbortThread should be instantiable with no arguments."""
        exc = AbortThread()
        assert str(exc) == ""

    def test_abort_thread_with_message(self):
        """AbortThread should accept and store a message argument."""
        msg = "test message"
        exc = AbortThread(msg)
        assert str(exc) == msg

    def test_abort_thread_with_multiple_args(self):
        """AbortThread should handle multiple arguments."""
        exc = AbortThread("arg1", "arg2")
        # The string representation of a BaseException with multiple args
        # is the tuple representation in Python
        assert str(exc) == "('arg1', 'arg2')"

    def test_abort_thread_can_be_caught_as_base_exception(self):
        """AbortThread should be catchable as BaseException."""
        with pytest.raises(BaseException):
            raise AbortThread()

    def test_abort_thread_not_caught_by_exception(self):
        """AbortThread should not be caught by except Exception."""
        # This is important because AbortThread inherits from BaseException,
        # not Exception, so it bypasses typical exception handlers
        with pytest.raises(AbortThread):
            try:
                raise AbortThread()
            except Exception:
                # If we get here, the test fails
                pytest.fail("AbortThread was caught by except Exception")
