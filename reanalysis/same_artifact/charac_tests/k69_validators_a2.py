import pytest
import re
from validators.i18n.ind import ind_pan


class TestIndPan:
    """Characterisation tests for ind_pan validator."""

    def test_valid_pan_format(self):
        """Test that valid PAN card numbers return a match object (truthy)."""
        # Valid PANs with uppercase letters and digits in correct positions
        result = ind_pan('ABCDE9999K')
        assert isinstance(result, re.Match)
        
        result = ind_pan('ABC5D7896B')
        assert isinstance(result, re.Match)
        
        result = ind_pan('XXXXX1234Y')
        assert isinstance(result, re.Match)
        
        result = ind_pan('AAAAA0000A')
        assert isinstance(result, re.Match)

    def test_invalid_pan_lowercase_letters(self):
        """Test that PANs with lowercase letters return None."""
        result = ind_pan('abcde9999k')
        assert result is None
        
        result = ind_pan('ABCDE9999k')  # last letter lowercase
        assert result is None
        
        result = ind_pan('abc5d7896b')  # all lowercase
        assert result is None

    def test_invalid_pan_wrong_length(self):
        """Test that PANs with incorrect length return None."""
        result = ind_pan('ABCDE9999')  # missing last letter
        assert result is None
        
        result = ind_pan('ABCDE9999KK')  # extra letter at end
        assert result is None
        
        result = ind_pan('ABCD9999K')  # only 4 letters at start
        assert result is None

    def test_invalid_pan_non_alphanumeric(self):
        """Test that PANs with non-alphanumeric characters return None."""
        result = ind_pan('ABCDE-9999K')  # dash instead of digit
        assert result is None
        
        result = ind_pan('ABCDE 9999K')  # space in middle
        assert result is None
        
        result = ind_pan('ABCD!9999K')  # special character
        assert result is None

    def test_invalid_pan_wrong_structure(self):
        """Test that PANs not matching the pattern return None."""
        # Should be 5 letters, 4 digits, 1 letter
        result = ind_pan('12345ABCDE')  # digits first
        assert result is None
        
        result = ind_pan('ABCDE12345')  # 5 digits instead of 4
        assert result is None
        
        result = ind_pan('ABCDE99999')  # 5 digits instead of 4
        assert result is None

    def test_empty_string(self):
        """Test that empty string returns None."""
        result = ind_pan('')
        assert result is None

    def test_none_input(self):
        """Test that None input returns None (re.match behavior)."""
        result = ind_pan(None)
        assert result is None

    def test_whitespace_only(self):
        """Test that whitespace-only strings return None."""
        result = ind_pan('   ')
        assert result is None

    def test_special_characters_in_middle(self):
        """Test that special characters in the middle positions return None."""
        result = ind_pan('ABCDE@999K')  # @ instead of digit
        assert result is None
        
        result = ind_pan('ABC@E9999K')  # @ instead of letter
        assert result is None

    def test_boundary_digits(self):
        """Test that digit boundaries are correctly enforced."""
        # Exactly 4 digits in the middle
        result = ind_pan('ABCDE0000K')
        assert isinstance(result, re.Match)
        
        result = ind_pan('ABCDE9999K')
        assert isinstance(result, re.Match)
        
        # 3 digits - should fail
        result = ind_pan('ABCDE999K')
        assert result is None
        
        # 5 digits - should fail
        result = ind_pan('ABCDE99999K')
        assert result is None

    def test_all_uppercase_letters(self):
        """Test that all letters are uppercase as required."""
        # Valid: all uppercase
        result = ind_pan('ZZZZZ9999Z')
        assert isinstance(result, re.Match)
        
        # Invalid: lowercase letters
        result = ind_pan('zzzzz9999z')
        assert result is None
