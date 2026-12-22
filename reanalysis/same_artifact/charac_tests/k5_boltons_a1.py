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
        result = get_format_args("{} {}")
        assert result == ([(0, str), (1, str)], [])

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
        # Note: the function only looks at fspec[-1:], so conversion specifiers
        # like '!r' or '!s' before the format spec should be ignored for type detection
        result = get_format_args("{name!s:d}")
        # The type_char is extracted from fspec[-1:], which would be 'd' here
        assert result == ([], [("name", int)])

    def test_anonymous_positional_argument_raises(self):
        """Test that anonymous positional arguments raise ValueError."""
        with pytest.raises(ValueError, match="anonymous positional argument"):
            get_format_args("{{}}")  # This creates an empty field {}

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
        result = get_format_args("{name} {name:d}")
        # Should only have one entry for 'name' with the later type (int)
        assert result == ([], [("name", int)])

    def test_repeated_positional_args_only_once(self):
        """Test that repeated positional arguments appear only once."""
        result = get_format_args("{0} {0:d}")
        # Should only have one entry for 0 with the later type (int)
        assert result == ([(0, int)], [])

    def test_type_mapping(self):
        """Test various type specifiers are correctly mapped."""
        # Test all common type specifiers
        result = get_format_args("{a:d} {b:f} {c:s} {b:e}")
        # Note: 'e' is not in _TYPE_MAP, so it should default to str
        # But let's check what the actual current behavior is
        # Based on the code: argtype = _TYPE_MAP.get(type_char, str)
        # So only 'd', 'f', 's' are explicitly mapped, others default to str
        assert result == ([(0, int), (1, float), (2, str), (3, str)], [])

    def test_format_string_with_escaped_braces(self):
        """Test format string with escaped braces."""
        result = get_format_args("{{name}} {value}")
        # Escaped braces {{}} become literal braces and don't count as format args
        assert result == ([], [("value", str)])

    def test_complex_format_string(self):
        """Test a complex real-world format string."""
        result = get_format_args("User {user.name} has {count:d} messages{punct}")
        # Should raise because of compound arg 'user.name'
        with pytest.raises(ValueError, match="compound format arg"):
            get_format_args("User {user.name} has {count:d} messages{punct}")
