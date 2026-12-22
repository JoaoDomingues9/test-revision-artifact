import pytest
from voluptuous.util import Lower, Upper


class TestLower:
    """Characterisation tests for the Lower function."""

    def test_basic_uppercase_string(self):
        """Test that uppercase strings are converted to lowercase."""
        assert Lower("HI") == "hi"

    def test_basic_lowercase_string(self):
        """Test that lowercase strings remain unchanged."""
        assert Lower("hello") == "hello"

    def test_mixed_case_string(self):
        """Test that mixed case strings are converted to lowercase."""
        assert Lower("HeLLo") == "hello"

    def test_empty_string(self):
        """Test that empty strings remain empty."""
        assert Lower("") == ""

    def test_string_with_numbers(self):
        """Test that strings with numbers are handled correctly."""
        assert Lower("ABC123") == "abc123"

    def test_string_with_special_characters(self):
        """Test that special characters are preserved."""
        assert Lower("Hello, World! @#$%") == "hello, world! @#$%"

    def test_string_with_whitespace(self):
        """Test that whitespace is preserved."""
        assert Lower("  HELLO  ") == "  hello  "

    def test_non_string_input_converted_to_string(self):
        """Test that non-string inputs are converted to string before lowercasing."""
        assert Lower(123) == "123"
        assert Lower(True) == "true"
        assert Lower(None) == "none"

    def test_unicode_uppercase_conversion(self):
        """Test Unicode uppercase conversion."""
        assert Lower("ÜBER") == "über"
        assert Lower("Σ") == "σ"  # Greek capital sigma becomes lowercase sigma

    def test_german_eszett(self):
        """Test German ß character (already lowercase, no uppercase equivalent)."""
        assert Lower("STRASSE") == "strasse"
        assert Lower("STRASSE".upper()) == "strasse"

    def test_turkish_i_issue(self):
        """Test Turkish dotted/dotless i handling (Python's default behavior)."""
        # Note: Python's str.lower() doesn't handle Turkish i specially by default
        # Dotted capital I (İ, U+0130) becomes lowercase i with combining dot (i̇)
        assert Lower("İ") == "i̇"  # Dotted capital I -> dotted lowercase i (with combining dot)
        assert Lower("I") == "i"   # Dotless capital I -> dotless lowercase i

    def test_bytes_input_converted_to_string(self):
        """Test that bytes are converted to string representation."""
        assert Lower(b"HELLO") == "b'hello'"

    def test_list_input_converted_to_string(self):
        """Test that list inputs are converted to string representation."""
        assert Lower(["A", "B"]) == "['a', 'b']"

    def test_custom_object_converted_to_string(self):
        """Test that custom objects use their __str__ representation."""
        class CustomObj:
            def __str__(self):
                return "CustomObj"
        
        assert Lower(CustomObj()) == "customobj"


class TestUpper:
    """Characterisation tests for the Upper function."""

    def test_basic_lowercase_string(self):
        """Test that lowercase strings are converted to uppercase."""
        assert Upper("hi") == "HI"

    def test_basic_uppercase_string(self):
        """Test that uppercase strings remain unchanged."""
        assert Upper("HELLO") == "HELLO"

    def test_mixed_case_string(self):
        """Test that mixed case strings are converted to uppercase."""
        assert Upper("HeLLo") == "HELLO"

    def test_empty_string(self):
        """Test that empty strings remain empty."""
        assert Upper("") == ""

    def test_string_with_numbers(self):
        """Test that strings with numbers are handled correctly."""
        assert Upper("abc123") == "ABC123"

    def test_string_with_special_characters(self):
        """Test that special characters are preserved."""
        assert Upper("hello, world! @#$%") == "HELLO, WORLD! @#$%"

    def test_string_with_whitespace(self):
        """Test that whitespace is preserved."""
        assert Upper("  hello  ") == "  HELLO  "

    def test_non_string_input_converted_to_string(self):
        """Test that non-string inputs are converted to string before uppercasing."""
        assert Upper(123) == "123"
        assert Upper(False) == "FALSE"
        assert Upper(None) == "NONE"

    def test_unicode_lowercase_conversion(self):
        """Test Unicode lowercase conversion."""
        assert Upper("über") == "ÜBER"
        assert Upper("σ") == "Σ"  # Greek lowercase sigma becomes uppercase sigma

    def test_german_eszett(self):
        """Test German ß character conversion."""
        # Note: Python's str.upper() converts ß to SS
        assert Upper("straße") == "STRASSE"
        assert Upper("STRASSE") == "STRASSE"

    def test_turkish_i_issue(self):
        """Test Turkish dotted/dotless i handling (Python's default behavior)."""
        # Note: Python's str.upper() doesn't handle Turkish i specially by default
        # Dotless lowercase i (i, U+0069) becomes dotless capital I (I)
        # Dotted capital I (İ, U+0130) remains dotted capital I (İ)
        assert Upper("i") == "I"   # Dotless lowercase i -> dotless capital I
        assert Upper("İ") == "İ"   # Dotted capital I remains dotted capital I

    def test_bytes_input_converted_to_string(self):
        """Test that bytes are converted to string representation."""
        assert Upper(b"hello") == "B'HELLO'"

    def test_list_input_converted_to_string(self):
        """Test that list inputs are converted to string representation."""
        assert Upper(["a", "b"]) == "['A', 'B']"

    def test_custom_object_converted_to_string(self):
        """Test that custom objects use their __str__ representation."""
        class CustomObj:
            def __str__(self):
                return "CustomObj"
        
        assert Upper(CustomObj()) == "CUSTOMOBJ"
