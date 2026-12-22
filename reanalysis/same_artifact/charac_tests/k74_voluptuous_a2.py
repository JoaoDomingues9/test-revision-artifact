import pytest
from voluptuous import Schema, Invalid, MultipleInvalid, Optional, Inclusive
from voluptuous.error import Error as VoluptuousError


class TestInclusiveBehavior:
    """Characterisation tests for voluptuous.schema_builder.Inclusive class."""

    def test_inclusive_all_keys_present_validates_successfully(self):
        """When all keys in an inclusive group are present, validation passes."""
        schema = Schema({
            Inclusive('filename', 'file'): str,
            Inclusive('mimetype', 'file'): str
        })
        data = {'filename': 'dog.jpg', 'mimetype': 'image/jpeg'}
        result = schema(data)
        assert result == data

    def test_inclusive_none_keys_present_validates_successfully(self):
        """When no keys in an inclusive group are present, validation passes."""
        schema = Schema({
            Inclusive('filename', 'file'): str,
            Inclusive('mimetype', 'file'): str
        })
        result = schema({})
        assert result == {}

    def test_inclusive_only_one_key_present_raises_multiple_invalid(self):
        """When only one key in an inclusive group is present, MultipleInvalid is raised."""
        schema = Schema({
            Inclusive('filename', 'file'): str,
            Inclusive('mimetype', 'file'): str
        })
        with pytest.raises(MultipleInvalid) as exc_info:
            schema({'filename': 'dog.jpg'})
        
        # Check the error message contains expected text
        error_msg = str(exc_info.value)
        assert "some but not all values in the same group of inclusion 'file'" in error_msg
        assert "@ data[<file>]" in error_msg

    def test_inclusive_custom_error_message_used(self):
        """When a custom error message is provided, it appears in the exception."""
        msg = "Height and width must exist together"
        schema = Schema({
            Inclusive('height', 'size', msg=msg): int,
            Inclusive('width', 'size', msg=msg): int
        })
        
        with pytest.raises(MultipleInvalid) as exc_info:
            schema({'height': 100})
        
        error_msg = str(exc_info.value)
        assert msg in error_msg
        assert "@ data[<size>]" in error_msg

    def test_inclusive_only_second_key_missing_first_raises_multiple_invalid(self):
        """When only the second key in an inclusive group is present, MultipleInvalid is raised."""
        msg = "Height and width must exist together"
        schema = Schema({
            Inclusive('height', 'size', msg=msg): int,
            Inclusive('width', 'size', msg=msg): int
        })
        
        with pytest.raises(MultipleInvalid) as exc_info:
            schema({'width': 100})
        
        error_msg = str(exc_info.value)
        assert msg in error_msg
        assert "@ data[<size>]" in error_msg

    def test_inclusive_with_both_keys_validates_successfully(self):
        """When both keys in an inclusive group are present, validation passes."""
        msg = "Height and width must exist together"
        schema = Schema({
            Inclusive('height', 'size', msg=msg): int,
            Inclusive('width', 'size', msg=msg): int
        })
        data = {'height': 100, 'width': 100}
        result = schema(data)
        assert result == data

    def test_inclusive_with_default_value(self):
        """Inclusive respects default values when keys are missing."""
        schema = Schema({
            Inclusive('filename', 'file', default='default.jpg'): str,
            Inclusive('mimetype', 'file', default='application/octet-stream'): str
        })
        result = schema({})
        # Both defaults should be applied
        assert result == {
            'filename': 'default.jpg',
            'mimetype': 'application/octet-stream'
        }

    def test_inclusive_with_one_key_provided_and_no_default_raises(self):
        """When one key is provided and the other has no default, validation fails."""
        schema = Schema({
            Inclusive('filename', 'file'): str,
            Inclusive('mimetype', 'file'): str
        })
        with pytest.raises(MultipleInvalid) as exc_info:
            schema({'filename': 'dog.jpg'})
        
        error_msg = str(exc_info.value)
        assert "some but not all values in the same group of inclusion 'file'" in error_msg

    def test_inclusive_with_nested_schema(self):
        """Inclusive works with nested schemas."""
        schema = Schema({
            Inclusive('data', 'group'): {
                'value': int
            }
        })
        data = {'data': {'value': 42}}
        result = schema(data)
        assert result == data

    def test_inclusive_with_non_dict_input_raises_invalid(self):
        """Inclusive raises Invalid when input is not a dict."""
        schema = Schema({
            Inclusive('filename', 'file'): str,
            Inclusive('mimetype', 'file'): str
        })
        with pytest.raises(Invalid) as exc_info:
            schema("not a dict")
        
        assert "expected a dictionary" in str(exc_info.value)

    def test_inclusive_with_wrong_type_in_value(self):
        """Inclusive validates the schema of individual values."""
        schema = Schema({
            Inclusive('filename', 'file'): str,
            Inclusive('mimetype', 'file'): str
        })
        with pytest.raises(MultipleInvalid) as exc_info:
            schema({'filename': 123, 'mimetype': 'image/jpeg'})
        
        # Should report type error for filename
        error_msg = str(exc_info.value)
        assert "expected str for dictionary value" in error_msg or "expected string" in error_msg

    def test_inclusive_with_multiple_inclusive_groups(self):
        """Multiple inclusive groups can coexist in the same schema."""
        schema = Schema({
            Inclusive('filename', 'file'): str,
            Inclusive('mimetype', 'file'): str,
            Inclusive('width', 'dimensions'): int,
            Inclusive('height', 'dimensions'): int
        })
        
        # All keys present
        data = {
            'filename': 'dog.jpg',
            'mimetype': 'image/jpeg',
            'width': 100,
            'height': 200
        }
        result = schema(data)
        assert result == data

    def test_inclusive_with_one_group_missing_all_keys(self):
        """When one inclusive group has no keys, but another group has all keys, validation passes."""
        schema = Schema({
            Inclusive('filename', 'file'): str,
            Inclusive('mimetype', 'file'): str,
            Inclusive('width', 'dimensions'): int,
            Inclusive('height', 'dimensions'): int
        })
        data = {'width': 100, 'height': 200}
        result = schema(data)
        assert result == data

    def test_inclusive_with_one_group_partial_keys_and_other_group_complete(self):
        """When one inclusive group has partial keys, validation fails even if other group is complete."""
        schema = Schema({
            Inclusive('filename', 'file'): str,
            Inclusive('mimetype', 'file'): str,
            Inclusive('width', 'dimensions'): int,
            Inclusive('height', 'dimensions'): int
        })
        with pytest.raises(MultipleInvalid) as exc_info:
            schema({
                'filename': 'dog.jpg',
                'width': 100,
                'height': 200
            })
        
        error_msg = str(exc_info.value)
        assert "some but not all values in the same group of inclusion 'file'" in error_msg

    def test_inclusive_inherits_from_optional(self):
        """Inclusive inherits from Optional and can be used where Optional is used."""
        # Test that Inclusive can be used as a key in a schema dict
        schema = Schema({
            Inclusive('key', 'group'): str
        })
        # Should accept missing key (like Optional)
        result = schema({})
        assert result == {}

    def test_inclusive_with_description(self):
        """Inclusive accepts and stores description parameter."""
        schema = Inclusive('key', 'group', description='A test key')
        assert schema.description == 'A test key'

    def test_inclusive_with_custom_msg_only(self):
        """Inclusive works with only custom message (no description or default)."""
        schema = Schema({
            Inclusive('a', 'group', msg='Custom error'): str,
            Inclusive('b', 'group', msg='Custom error'): str
        })
        with pytest.raises(MultipleInvalid) as exc_info:
            schema({'a': 'value'})
        
        assert 'Custom error' in str(exc_info.value)

    def test_inclusive_with_schema_validation(self):
        """Inclusive validates the schema of the value."""
        schema = Schema({
            Inclusive('value', 'group'): int
        })
        with pytest.raises(MultipleInvalid) as exc_info:
            schema({'value': 'not an int', 'group': 'present'})
        
        # Should validate the value type
        error_msg = str(exc_info.value)
        assert "expected int for dictionary value" in error_msg or "expected integer" in error_msg

    def test_inclusive_with_list_value(self):
        """Inclusive works with list values."""
        schema = Schema({
            Inclusive('items', 'group'): [int]
        })
        data = {'items': [1, 2, 3]}
        result = schema(data)
        assert result == data

    def test_inclusive_with_dict_value(self):
        """Inclusive works with nested dict values."""
        schema = Schema({
            Inclusive('config', 'group'): {
                'enabled': bool
            }
        })
        data = {'config': {'enabled': True}}
        result = schema(data)
        assert result == data

    def test_inclusive_with_one_default_applied(self):
        """When one key is provided and the other has a default, only the missing one gets default."""
        schema = Schema({
            Inclusive('filename', 'file', default='default.jpg'): str,
            Inclusive('mimetype', 'file'): str
        })
        data = {'mimetype': 'image/jpeg'}
        # Current behavior: validation fails because only one key is present
        # (defaults are not applied when only one key is present in the group)
        with pytest.raises(MultipleInvalid) as exc_info:
            schema(data)
        
        error_msg = str(exc_info.value)
        assert "some but not all values in the same group of inclusion 'file'" in error_msg
