import re
import pytest
from boltons.formatutils import get_format_args


class TestGetFormatArgs:
    """Characterisation tests for get_format_args function."""

    def test_simple_positional_with_type(self):
        """Test basic positional argument with type specifier."""
        result = get_format_args("{0:d}")
        assert result == ([(0, int)], [])

    def test_simple_named_with_type(self):
        """Test basic named argument with type specifier."""
        result = get_format_args("{name:s}")
        assert result == ([], [("name", str)])

    def test_mixed_positional_and_named(self):
        """Test mixed positional and named arguments."""
        result = get_format_args("{noun} is {1:d} years old{punct}")
        assert result == ([(1, int)], [("noun", str), ("punct", str)])

    def test_multiple_positional_args(self):
        """Test multiple positional arguments."""
        result = get_format_args("{0:d} {1:f} {2:s}")
        assert result == ([(0, int), (1, float), (2, str)], [])

    def test_multiple_named_args(self):
        """Test multiple named arguments."""
        result = get_format_args("{a:d} {b:f} {c:s}")
        assert result == ([], [("a", int), ("b", float), ("c", str)])

    def test_no_format_args(self):
        """Test string with no format arguments."""
        result = get_format_args("Hello, world!")
        assert result == ([], [])

    def test_empty_string(self):
        """Test empty string."""
        result = get_format_args("")
        assert result == ([], [])

    def test_implicit_positional(self):
        """Test implicit positional arguments (empty braces)."""
        # Current behavior: empty braces {} are treated as anonymous positional args
        # and raise ValueError
        with pytest.raises(ValueError, match="anonymous positional argument"):
            get_format_args("{} {}")

    def test_named_with_default_type(self):
        """Test named argument without explicit type (defaults to str)."""
        result = get_format_args("{name}")
        assert result == ([], [("name", str)])

    def test_positional_with_default_type(self):
        """Test positional argument without explicit type (defaults to str)."""
        result = get_format_args("{0}")
        assert result == ([(0, str)], [])

    def test_conversion_specifier_ignored(self):
        """Test that conversion specifiers don't affect type detection."""
        # The function only looks at fspec[-1:], so conversion specifiers
        # like '!r' or '!s' before the format spec should be ignored for type detection
        result = get_format_args("{name!s:d}")
        # The type_char is extracted from fspec[-1:], which would be 'd' here
        assert result == ([], [("name", int)])

    def test_anonymous_positional_argument_raises(self):
        """Test that anonymous positional arguments raise ValueError."""
        # Empty braces {} raise ValueError
        with pytest.raises(ValueError, match="anonymous positional argument"):
            get_format_args("{}")

    def test_compound_format_arg_raises(self):
        """Test that compound format arguments raise ValueError."""
        with pytest.raises(ValueError, match="compound format arg"):
            get_format_args("{obj.attr}")

    def test_attribute_access_raises(self):
        """Test that attribute access raises ValueError."""
        with pytest.raises(ValueError, match="compound format arg"):
            get_format_args("{person.name}")

    def test_index_access_raises(self):
        """Test that index access raises ValueError."""
        with pytest.raises(ValueError, match="compound format arg"):
            get_format_args("{items[0]}")

    def test_multiple_format_specs(self):
        """Test nested format specs are handled."""
        # This tests the recursive parsing of format specs
        result = get_format_args("{0:{width}d}")
        # The outer arg is positional 0 with type 'd' (int)
        # The inner arg is 'width' with default type 's' (str)
        assert result == ([(0, int)], [("width", str)])

    def test_repeated_args_only_once(self):
        """Test that repeated arguments appear only once in result."""
        # Current behavior: first occurrence determines type, subsequent occurrences ignored
        result = get_format_args("{name} {name:d}")
        assert result == ([], [("name", str)])

    def test_repeated_positional_args_only_once(self):
        """Test that repeated positional arguments appear only once."""
        # Current behavior: first occurrence determines type, subsequent occurrences ignored
        result = get_format_args("{0} {0:d}")
        assert result == ([(0, str)], [])

    def test_type_mapping(self):
        """Test various type specifiers are correctly mapped."""
        # Current behavior: 'd' -> int, 'f' -> float, 's' -> str, 'e' -> float (not str)
        result = get_format_args("{a:d} {b:f} {c:s} {d:e}")
        assert result == ([], [("a", int), ("b", float), ("c", str), ("d", float)])

    def test_format_string_with_escaped_braces(self):
        """Test format string with escaped braces."""
        result = get_format_args("{{name}} {value}")
        # Escaped braces {{}} become literal braces and don't count as format args
        assert result == ([], [("value", str)])

    def test_complex_format_string(self):
        """Test a complex real-world format string."""
        # This should raise because of compound arg 'user.name'
        with pytest.raises(ValueError, match="compound format arg"):
            get_format_args("User {user.name} has {count:d} messages{punct}")

    def test_format_spec_with_multiple_chars(self):
        """Test format spec with multiple characters."""
        result = get_format_args("{value:>10}")
        # Only the last character is used as type_char
        assert result == ([], [("value", str)])

    def test_format_spec_with_zero_padded_number(self):
        """Test format spec with zero-padded number."""
        result = get_format_args("{value:05d}")
        assert result == ([], [("value", int)])

    def test_format_spec_with_sign(self):
        """Test format spec with sign."""
        result = get_format_args("{value:+d}")
        assert result == ([], [("value", int)])

    def test_format_spec_with_comma(self):
        """Test format spec with comma for thousands separator."""
        result = get_format_args("{value:,d}")
        assert result == ([], [("value", int)])

    def test_format_spec_with_percent(self):
        """Test format spec with percent."""
        # Current behavior: '%' maps to float (not str)
        result = get_format_args("{value:%}")
        assert result == ([], [("value", float)])
