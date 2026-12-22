import pytest
import re
from validators.i18n.ind import ind_pan
from validators import ValidationError


class TestIndPan:
    """Characterisation tests for ind_pan validator."""

    def test_valid_pan_format(self):
        """Test that valid PAN card numbers return True."""
        # Valid PANs with uppercase letters and digits in correct positions
        assert ind_pan('ABCDE9999K') is True
        assert ind_pan('ABC5D7896B') is True
        assert ind_pan('XXXXX1234Y') is True
        assert ind_pan('AAAAA0000A') is True

    def test_invalid_pan_lowercase_letters(self):
        """Test that PANs with lowercase letters are rejected."""
        result = ind_pan('abcde9999k')
        assert isinstance(result, ValidationError)
        
        result = ind_pan('ABCDE9999k')  # last letter lowercase
        assert isinstance(result, ValidationError)
        
        result = ind_pan('abc5d7896b')  # all lowercase
        assert isinstance(result, ValidationError)

    def test_invalid_pan_wrong_length(self):
        """Test that PANs with incorrect length are rejected."""
        result = ind_pan('ABCDE9999')  # missing last letter
        assert isinstance(result, ValidationError)
        
        result = ind_pan('ABCDE9999KK')  # extra letter at end
        assert isinstance(result, ValidationError)
        
        result = ind_pan('ABCD9999K')  # only 4 letters at start
        assert isinstance(result, ValidationError)

    def test_invalid_pan_non_alphanumeric(self):
        """Test that PANs with non-alphanumeric characters are rejected."""
        result = ind_pan('ABCDE-9999K')  # dash instead of digit
        assert isinstance(result, ValidationError)
        
        result = ind_pan('ABCDE 9999K')  # space in middle
        assert isinstance(result, ValidationError)
        
        result = ind_pan('ABCD!9999K')  # special character
        assert isinstance(result, ValidationError)

    def test_invalid_pan_wrong_structure(self):
        """Test that PANs not matching the pattern are rejected."""
        # Should be 5 letters, 4 digits, 1 letter
        result = ind_pan('12345ABCDE')  # digits first
        assert isinstance(result, ValidationError)
        
        result = ind_pan('ABCDE12345')  # 5 digits instead of 4
        assert isinstance(result, ValidationError)
        
        result = ind_pan('ABCDE99999')  # 5 digits instead of 4
        assert isinstance(result, ValidationError)

    def test_empty_string(self):
        """Test that empty string is rejected."""
        result = ind_pan('')
        assert isinstance(result, ValidationError)

    def test_none_input(self):
        """Test that None input raises appropriate error."""
        # The function doesn't explicitly handle None, so it will likely fail in regex match
        with pytest.raises((TypeError, AttributeError)):
            ind_pan(None)

    def test_whitespace_only(self):
        """Test that whitespace-only strings are rejected."""
        result = ind_pan('   ')
        assert isinstance(result, ValidationError)

    def test_special_characters_in_middle(self):
        """Test that special characters in the middle positions are rejected."""
        result = ind_pan('ABCDE@999K')  # @ instead of digit
        assert isinstance(result, ValidationError)
        
        result = ind_pan('ABC@E9999K')  # @ instead of letter
        assert isinstance(result, ValidationError)

    def test_boundary_digits(self):
        """Test that digit boundaries are correctly enforced."""
        # Exactly 4 digits in the middle
        assert ind_pan('ABCDE0000K') is True
        assert ind_pan('ABCDE9999K') is True
        
        # 3 digits - should fail
        result = ind_pan('ABCDE999K')
        assert isinstance(result, ValidationError)
        
        # 5 digits - should fail
        result = ind_pan('ABCDE99999K')
        assert isinstance(result, ValidationError)

    def test_all_uppercase_letters(self):
        """Test that all letters are uppercase as required."""
        # Valid: all uppercase
        assert ind_pan('ZZZZZ9999Z') is True
        
        # Invalid: lowercase letters
        result = ind_pan('zzzzz9999z')
        assert isinstance(result, ValidationError)
