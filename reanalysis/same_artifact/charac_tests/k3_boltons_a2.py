```python
import pytest
from boltons import iterutils


class TestIterutils:
    """Characterisation tests for boltons.iterutils module."""

    def test_default_visit_function(self):
        """Test the default_visit function behavior."""
        # Test basic functionality
        path = ('a', 'b')
        key = 'c'
        value = 10
        result = iterutils.default_visit(path, key, value)
        assert result == (key, value)
        
        # Test with different types
        path2 = ('x', 1, 'y')
        key2 = 'z'
        value2 = [1, 2, 3]
        result2 = iterutils.default_visit(path2, key2, value2)
        assert result2 == ('z', [1, 2, 3])
        
        # Test with None value
        result3 = iterutils.default_visit((), 'key', None)
        assert result3 == ('key', None)

    def test_iter_path(self):
        """Test iterutils.iter_path function."""
        # Test with simple dict
        d = {'a': 1, 'b': 2}
        result = list(iterutils.iter_path(d))
        # Expected format: (path, key, value)
        expected_paths = [(['a'], 'a', 1), (['b'], 'b', 2)]
        assert sorted(result) == sorted(expected_paths)
        
        # Test with nested dict
        nested = {'a': {'b': 2}}
        result = list(iterutils.iter_path(nested))
        expected = [(['a', 'b'], 'b', 2), (['a'], 'a', {'b': 2})]
        assert sorted(result) == sorted(expected)
        
        # Test with list
        lst = [1, 2, 3]
        result = list(iterutils.iter_path(lst))
        expected = [([0], 0, 1), ([1], 1, 2), ([2], 2, 3)]
        assert sorted(result) == sorted(expected)
        
        # Test with empty dict
        result = list(iterutils.iter_path({}))
        assert result == []
        
        # Test with empty list
        result = list(iterutils.iter_path([]))
        assert result == []
        
        # Test with string (treated as atomic, not iterated)
        result = list(iterutils.iter_path("hello"))
        assert result == [([], None, "hello")]
        
        # Test with integer (treated as atomic)
        result = list(iterutils.iter_path(42))
        assert result == [([], None, 42)]

    def test_iter_path_with_visit_function(self):
        """Test iterutils.iter_path with custom visit function."""
        d = {'a': 1}
        
        # Test with default_visit
        result = list(iterutils.iter_path(d, visit=iterutils.default_visit))
        expected = [(('a',), 'a', 1)]
        assert result == expected
        
        # Test with custom visit function
        def custom_visit(path, key, value):
            return tuple(path) + (key,), value * 2
        
        result = list(iterutils.iter_path(d, visit=custom_visit))
        expected = [(('a',), 2)]
        assert result == expected

    def test_iter_path_with_max_depth(self):
        """Test iterutils.iter_path with max_depth parameter."""
        nested = {'a': {'b': {'c': 3}}}
        
        # Test with max_depth=0 (only root)
        result = list(iterutils.iter_path(nested, max_depth=0))
        expected = [(['a'], 'a', {'b': {'c': 3}})]
        assert result == expected
        
        # Test with max_depth=1
        result = list(iterutils.iter_path(nested, max_depth=1))
        expected = [(['a'], 'a', {'b': {'c': 3}}), (['a', 'b'], 'b', {'c': 3})]
        assert sorted(result) == sorted(expected)
        
        # Test with max_depth=2 (full traversal)
        result = list(iterutils.iter_path(nested, max_depth=2))
        expected = [
            (['a'], 'a', {'b': {'c': 3}}),
            (['a', 'b'], 'b', {'c': 3}),
            (['a', 'b', 'c'], 'c', 3)
        ]
        assert sorted(result) == sorted(expected)

    def test_iter_path_with_max_depth_none(self):
        """Test iterutils.iter_path with max_depth=None (unlimited)."""
        nested = {'a': {'b': {'c': 3}}}
        result = list(iterutils.iter_path(nested, max_depth=None))
        expected = [
            (['a'], 'a', {'b': {'c': 3}}),
            (['a', 'b'], 'b', {'c': 3}),
            (['a', 'b', 'c'], 'c', 3)
        ]
        assert sorted(result) == sorted(expected)

    def test_iter_path_with_max_depth_zero_on_list(self):
        """Test iterutils.iter_path with max_depth=0 on a list."""
        lst = [1, 2, 3]
        result = list(iterutils.iter_path(lst, max_depth=0))
        expected = [([0], 0, 1), ([1], 1, 2), ([2], 2, 3)]
        assert sorted(result) == sorted(expected)

    def test_iter_path_with_max_depth_negative(self):
        """Test iterutils.iter_path with negative max_depth."""
        d = {'a': 1}
        # Negative max_depth should be treated as unlimited or raise error
        # Based on current behavior, we characterise what happens
        result = list(iterutils.iter_path(d, max_depth=-1))
        expected = [(['a'], 'a', 1)]
        assert result == expected

    def test_iter_path_with_visit_function_exception(self):
        """Test that exceptions in visit function propagate."""
        def bad_visit(path, key, value):
            raise ValueError("visit error")
        
        d = {'a': 1}
        with pytest.raises(ValueError, match="visit error"):
            list(iterutils.iter_path(d, visit=bad_visit))

    def test_iter_path_with_non_iterable(self):
        """Test iterutils.iter_path with non-iterable types."""
        # Test with None
        result = list(iterutils.iter_path(None))
        assert result == [([], None, None)]
        
        # Test with boolean
        result = list(iterutils.iter_path(True))
        assert result == [([], None, True)]
        
        # Test with float
        result = list(iterutils.iter_path(3.14))
        assert result == [([], None, 3.14)]

    def test_iter_path_with_tuple(self):
        """Test iterutils.iter_path with tuple."""
        tpl = (1, 2, 3)
        result = list(iterutils.iter_path(tpl))
        expected = [([0], 0, 1), ([1], 1, 2), ([2], 2, 3)]
        assert sorted(result) == sorted(expected)

    def test_iter_path_with_set(self):
        """Test iterutils.iter_path with set."""
        st = {1, 2, 3}
        result = list(iterutils.iter_path(st))
        # Sets have undefined iteration order, so we check the elements exist
        assert len(result) == 3
        values = [v for _, _, v in result]
        assert set(values) == {1, 2, 3}

    def test_iter_path_with_dict_items(self):
        """Test iterutils.iter_path with dict.items()."""
        d = {'a': 1, 'b': 2}
        items = d.items()
        result = list(iterutils.iter_path(items))
        # dict_items is treated as atomic
        assert result == [([], None, items)]

    def test_iter_path_with_generator(self):
        """Test iterutils.iter_path with generator."""
        def gen():
            yield 1
            yield 2
        
        g = gen()
        result = list(iterutils.iter_path(g))
        # Generators are treated as atomic
        assert result == [([], None, g)]

    def test_iter_path_with_nested_mixed_types(self):
        """Test iterutils.iter_path with nested mixed types."""
        data = {
            'list': [1, {'nested': 'value'}],
            'tuple': (2, 3),
            'string': 'test'
        }
        result = list(iterutils.iter_path(data))
        # Check that we get the expected structure
        assert len(result) > 0
        # Verify some expected paths exist
        paths = [path for path, _, _ in result]
        assert ['list'] in paths
        assert ['list', 0] in paths
        assert ['list', 1] in paths
        assert ['list', 1, 'nested'] in paths
        assert ['tuple'] in paths
        assert ['string'] in paths

    def test_iter_path_with_visit_function_modifying_values(self):
        """Test that visit function can modify values."""
        d = {'a': 1, 'b': 2}
        
        def double_visit(path, key, value):
            return key, value * 2
        
        result = list(iterutils.iter_path(d, visit=double_visit))
        expected = [(('a',), 'a', 2), (('b',), 'b', 4)]
        assert sorted(result) == sorted(expected)

    def test_iter_path_with_visit_function_filtering(self):
        """Test that visit function can filter items."""
        d = {'a': 1, 'b': 2, 'c': 3}
        
        def filter_visit(path, key, value):
            if value % 2 == 0:
                return None  # Skip this item
            return key, value
        
        result = list(iterutils.iter_path(d, visit=filter_visit))
        # Should only include items with odd values
        expected = [(('a',), 'a', 1), (('c',), 'c', 3)]
        assert sorted(result) == sorted(expected)

    def test_iter_path_with_visit_function_returning_none(self):
        """Test visit function returning None skips the item."""
        d = {'a': 1}
        
        def skip_visit(path, key, value):
            return None
        
        result = list(iterutils.iter_path(d, visit=skip_visit))
        assert result == []

    def test_iter_path_with_visit_function_changing_key(self):
        """Test visit function can change the key."""
        d = {'a': 1}
        
        def key_change_visit(path, key, value):
            return key.upper(), value
        
        result = list(iterutils.iter_path(d, visit=key_change_visit))
        expected = [(('A',), 'A', 1)]
        assert result == expected

    def test_iter_path_with_visit_function_changing_path(self):
        """Test visit function can change the path."""
        d = {'a': 1}
        
        def path_change_visit(path, key, value):
            return ('modified',) + path, key, value
        
        result = list(iterutils.iter_path(d, visit=path_change_visit))
        expected = [(('modified', 'a'), 'a', 1)]
        assert result == expected

    def test_iter_path_with_visit_function_returning_tuple_of_wrong_length(self):
        """Test visit function returning tuple of wrong length."""
        d = {'a': 1}
        
        def bad_tuple_visit(path, key, value):
            return (key,)  # Only 1 element instead of 2 or 3
        
        # Current behavior: this should cause an error when unpacking
        with pytest.raises(ValueError):
            list(iterutils.iter_path(d, visit=bad_tuple_visit))

    def test_iter_path_with_visit_function_returning_non_tuple(self):
        """Test visit function returning non-tuple."""
        d = {'a': 1}
        
        def non_tuple_visit(path, key, value):
            return [key, value]  # List instead of tuple
        
        # Current behavior: this should cause an error when unpacking
        with pytest.raises(TypeError):
            list(iterutils.iter_path(d, visit=non_tuple_visit))

    def test_iter_path_with_visit_function_returning_empty_tuple(self):
        """Test visit function returning empty tuple."""
        d = {'a': 1}
        
        def empty_tuple_visit(path, key, value):
            return ()
        
        # Current behavior: this should cause an error when unpacking
        with pytest.raises(ValueError):
            list(iterutils.iter_path(d, visit=empty_tuple_visit))

    def test_iter_path_with_visit_function_returning_single_value(self):
        """Test visit function returning single value."""
        d = {'a': 1}
        
        def single_value_visit(path, key, value):
            return value  # Just return the value
        
        # Current behavior: this should cause an error when unpacking
        with pytest.raises(TypeError):
            list(iterutils.iter_path(d, visit=single_value_visit))

    def test_iter_path_with_visit_function_returning_list(self):
        """Test visit function returning list."""
        d = {'a': 1}
        
        def list_visit(path, key, value):
            return [key, value]
        
        # Current behavior: this should cause an error when unpacking
        with pytest.raises(TypeError):
            list(iterutils.iter_path(d, visit=list_visit))

    def test_iter_path_with_visit_function_returning_dict(self):
        """Test visit function returning dict."""
        d = {'a': 1}
        
        def dict_visit(path, key, value):
            return {'key': key, 'value': value}
        
        # Current behavior: this should cause an error when unpacking
        with pytest.raises(TypeError):
            list(iterutils.iter_path(d, visit=dict_visit))

    def test_iter_path_with_visit_function_returning_string(self):
        """Test visit function returning string."""
        d = {'a': 1}
        
        def string_visit(path, key, value):
            return f"{key}:{value}"
        
        # Current behavior: this should cause an error when unpacking
        with pytest.raises(TypeError):
            list(iterutils.iter_path(d, visit=string_visit))

    def test_iter_path_with_visit_function_returning_callable(self):
        """Test visit function returning callable."""
        d = {'a': 1}
        
        def callable_visit(path, key, value):
            return lambda: value
        
        # Current behavior: this should cause an error when unpacking
        with pytest.raises(TypeError):
            list(iterutils.iter_path(d, visit=callable_visit))

    def test_iter_path_with_visit_function_returning_nested_tuple(self):
        """Test visit function returning nested tuple."""
        d = {'a': 1}
        
        def nested_tuple_visit(path, key, value):
            return ((key,), value)
        
        # Current behavior: this should cause an error when unpacking
        with pytest.raises(ValueError):
            list(iterutils.iter_path(d, visit=nested_tuple_visit))

    def test_iter_path_with_visit_function_returning_tuple_with_extra_elements(self):
        """Test visit function returning tuple with extra elements."""
        d = {'a': 1}
        
        def extra_elements_visit(path, key, value):
            return (key, value, 'extra')
        
        # Current behavior: this should cause an error when unpacking
        with pytest.raises(ValueError):
            list(iterutils.iter_path(d, visit=extra_elements_visit))

    def test_iter_path_with_visit_function_returning_tuple_with_missing_elements(self):
        """Test visit function returning tuple with missing elements."""
        d = {'a': 1}
        
        def missing_elements_visit(path, key, value):
            return (key,)  # Missing value
        
        # Current behavior: this should cause an error when unpacking
        with pytest.raises(ValueError):
            list(iterutils.iter_path(d, visit=missing_elements_visit))

    def test_iter_path_with_visit_function_returning_none_and_other_values(self):
        """Test visit function returning None for some items and valid tuples for others."""
        d = {'a': 1, 'b': 2, 'c': 3}
        
        def selective_skip_visit(path, key, value):
            if key == 'b':
                return None
            return key, value
        
        result = list(iterutils.iter_path(d, visit=selective_skip_visit))
        expected = [(('a',), 'a', 1), (('c',), 'c', 3)]
        assert sorted(result) == sorted(expected)

    def test_iter_path_with_visit_function_modifying_path_structure(self):
        """Test visit function modifying path structure significantly."""
        d = {'a': {'b': 2}}
        
        def path_rewrite_visit(path, key, value):
            # Completely rewrite the path
            return ('root', key), key, value
        
        result = list(iterutils.iter_path(d, visit=path_rewrite_visit))
        expected = [(('root', 'a'), 'a', {'b': 2}), (('root', 'b'), 'b', 2)]
        assert sorted(result) == sorted(expected)

    def test_iter_path_with_visit_function_preserving_original_structure(self):
        """Test that default_visit preserves original structure."""
        d = {'a': {'b': 2}}
        
        result = list(iterutils.iter_path(d, visit=iterutils.default_visit))
        expected = [(('a',), 'a', {'b': 2}), (('a', 'b'), 'b', 2)]
        assert sorted(result) == sorted(expected)

    def test_iter_path_with_visit_function_changing_value_type(self):
        """Test visit function changing value to different type."""
        d = {'a': 1}
        
        def type_change_visit(path, key, value):
            return key, str(value) + "!"
        
        result = list(iterutils.iter_path(d, visit=type_change_visit))
        expected = [(('a',), 'a', "1!")]
        assert result == expected

    def test_iter_path_with_visit_function_changing_key_type(self):
        """Test visit function changing key to different type."""
        d = {'a': 1}
        
        def key_type_change_visit(path, key, value):
            return int(key), value
        
        result = list(iterutils.iter_path(d, visit=key_type_change_visit))
        expected = [((0,), 0, 1)]
        assert result == expected

    def test_iter_path_with_visit_function_changing_both_key_and_value(self):
        """Test visit function changing both key and value."""
        d = {'a': 1}
        
        def both_change_visit(path, key, value):
            return key.upper(), value * 10
        
        result = list(iterutils.iter_path(d, visit=both_change_visit))
        expected = [(('A',), 'A', 10)]
        assert result == expected

    def test_iter_path_with_visit_function_with_complex_path(self):
        """Test visit function with complex path structure."""
        d = {'a': [1, {'b': 2}]}
        
        def path_info_visit(path, key, value):
            # Include path length in the result
            return tuple(path) + (key,), len(path), value
        
        result = list(iterutils.iter_path(d, visit=path_info_visit))
        # Should have path info included
        assert len(result) > 0
        # Check that path info is included
        for path, path_len, value in result:
            assert isinstance(path_len, int)

    def test_iter_path_with_visit_function_with_empty_string_key(self):
        """Test visit function with empty string key."""
        d = {'': 1}
        
        result = list(iterutils.iter_path(d))
        expected = [([''], '', 1)]
        assert result == expected

    def test_iter_path_with_visit_function_with_zero_key(self):
        """Test visit function with zero key."""
        d = {0: 1}
        
        result = list(iterutils.iter_path(d))
        expected = [([0], 0, 1)]
        assert result == expected

    def test_iter_path_with_visit_function_with_negative_key(self):
        """Test visit function with negative key."""
        d = {-1: 1}
        
        result = list(iterutils.iter_path(d))
        expected = [([-1], -1, 1)]
        assert result == expected

    def test_iter_path_with_visit_function_with_float_key(self):
        """Test visit function with float key."""
        d = {1.5: 1}
        
        result = list(iterutils.iter_path(d))
        expected = [([1.5], 1.5, 1)]
        assert result == expected

    def test_iter_path_with_visit_function_with_tuple_key(self):
        """Test visit function with tuple key."""
        d = {(1, 2): 1}
        
        result = list(iterutils.iter_path(d))
        expected = [([(1, 2)], (1, 2), 1)]
        assert result == expected

    def test_iter_path_with_visit_function_with_list_key_should_fail(self):
        """Test that list as key raises TypeError (unhashable)."""
        d = {[1, 2]: 1}
        
        with pytest.raises(TypeError):
            list(iterutils.iter_path(d))

    def test_iter_path_with_visit_function_with_dict_key_should_fail(self):
        """Test that dict as key raises TypeError (unhashable)."""
        d = {{1: 2}: 1}
        
        with pytest.raises(TypeError):
            list(iterutils.iter_path(d))

    def test_iter_path_with_visit_function_with_set_key_should_fail(self):
        """Test that set as key raises TypeError (unhashable)."""
        d = {{1, 2}: 1}
        
        with pytest.raises(TypeError):
            list(iterutils.iter_path(d))

    def test_iter_path_with_visit_function_with_none_key_in_dict(self):
        """Test visit function with None as key in dict."""
        d = {None: 1}
        
        result = list(iterutils.iter_path(d))
        expected = [([None], None, 1)]
        assert result == expected

    def test_iter_path_with_visit_function_with_bool_key(self):
        """Test visit function with bool as key."""
        d = {True: 1, False: 2}
        
        result = list(iterutils.iter_path(d))
        expected = [([True], True, 1), ([False], False, 2)]
        assert sorted(result) == sorted(expected)

    def test_iter_path_with_visit_function_with_complex_nested_structure(self):
        """Test visit function with complex nested structure."""
        d = {
            'a': [1, 2, {'b': 3}],
            'c': (4, 5),
            'd': {'e': {'f': 6}}
        }
        
        result = list(iterutils.iter_path(d))
        # Should traverse all levels
        assert len(result) > 0
        # Check that we get all expected values
        values = [v for _, _, v in result]
        assert 1 in values
        assert 2 in values
        assert 3 in values
        assert 4 in values
        assert 5 in values
        assert 6 in values

    def test_iter_path_with_visit_function_with_circular_reference_should_handle(self):
        """Test visit function with circular reference (should handle gracefully)."""
        # Create a circular structure
        d = {'a': 1}
        d['self'] = d
        
        # This should not cause infinite recursion in current implementation
        # but might raise RecursionError or handle it somehow
        try:
            result = list(iterutils.iter_path(d))
            # If it succeeds, check that it doesn't hang
            assert len(result) > 0
        except RecursionError:
            # This is acceptable behavior for circular references
            pass

    def test_iter_path_with_visit_function_with_deeply_nested_structure(self):
        """Test visit function with deeply nested structure."""
        # Create a deeply nested structure
        d = {}
        current = d
        for i in range(100):
            current['level'] = {'value': i}
            current = current['level']
        
        result = list(iterutils.iter_path(d))
        # Should traverse all levels
        assert len(result) > 0
        # Check that we get the deepest value
        values = [v for _, _, v in result]
        assert 99 in values

    def test_iter_path_with_visit_function_with_very_deeply_nested_structure(self):
        """Test visit function with very deeply nested structure (edge case)."""
        # Create a very deeply nested structure
        d = {}
        current = d
        for i in range(1000):
            current['level'] = {'value': i}
            current = current['level']
        
        # This might hit recursion limit
        try:
            result = list(iterutils.iter_path(d))
            assert len(result) > 0
        except RecursionError:
            # This is acceptable for very deep nesting
            pass

    def test_iter_path_with_visit_function_with_large_flat_structure(self):
        """Test visit function with large flat structure."""
        # Create a large flat dict
        d = {f'key_{i}': i for i in range(1000)}
        
        result = list(iterutils.iter_path(d))
        assert len(result) == 1000
        # Check that all values are present
        values = [v for _, _, v in result]
        assert set(values) == set(range(1000))

    def test_iter_path_with_visit_function_with_empty_nested_structures(self):
        """Test visit function with empty nested structures."""
        d = {
            'empty_list': [],
            'empty_dict': {},
            'empty_tuple': (),
            'empty_set': set()
        }
        
        result = list(iterutils.iter_path(d))
        # Should include the empty structures themselves
        assert len(result) > 0
        # Check that empty structures are present
        values = [v for _, _, v in result]
        assert [] in values
        assert {} in values
        assert () in values
        assert set() in values

    def test_iter_path_with_visit_function_with_mixed_empty_and_nonempty(self):
        """Test visit function with mixed empty and non-empty structures."""
        d = {
            'a': [],
            'b': [1],
            'c': {},
            'd': {'e': 2}
        }
        
        result = list(iterutils.iter_path(d))
        # Should include both empty and non-empty structures
        assert len(result) > 0
        # Check that we get the expected values
        values = [v for _, _, v in result]
        assert [] in values
        assert [1] in values
        assert {} in values
        assert {'e': 2} in values
        assert 1 in values
        assert 2 in values

    def test_iter_path_with_visit_function_with_unicode_keys(self):
        """Test visit function with unicode keys."""
        d = {'日本語': 1, 'français': 2, 'العربية': 3}
        
        result = list(iterutils.iter_path(d))
        expected = [
            (['日本語'], '日本語', 1),
            (['français'], 'français', 2),
            (['العربية'], 'العربية', 3)
        ]
        assert sorted(result) == sorted(expected)

    def test_iter_path_with_visit_function_with_special_characters_in_keys(self):
        """Test visit function with special characters in keys."""
        d = {'key\nwith\nnewlines': 1, 'key\twith\ttabs': 2, 'key"with"quotes': 3}
        
        result = list(iterutils.iter_path(d))
        # Should handle special characters in keys
        assert len(result) == 3
        keys = [k for _, k, _ in result]
        assert 'key\nwith\nnewlines' in keys
        assert 'key\twith\ttabs' in keys
        assert 'key"with"quotes' in keys

    def test_iter_path_with_visit_function_with_very_long_keys(self):
        """Test visit function with very long keys."""
        long_key = 'a' * 10000
        d = {long_key: 1}
        
        result = list(iterutils.iter_path(d))
        expected = [([long_key], long_key, 1)]
        assert result == expected

    def test_iter_path_with_visit_function_with_very_long_values(self):
        """Test visit function with very long values."""
        long_value = 'b' * 10000
        d = {'key': long_value}
        
        result = list(iterutils.iter_path(d))
        expected = [(['key'], 'key', long_value)]
        assert result == expected

    def test_iter_path_with_visit_function_with_very_large_numbers(self):
        """Test visit function with very large numbers."""
        large_number = 10**100
        d = {'large': large_number}
        
        result = list(iterutils.iter_path(d))
        expected = [(['large'], 'large', large_number)]
        assert result == expected

    def test_iter_path_with_visit_function_with_very_small_numbers(self):
        """Test visit function with very small numbers."""
        small_number = 1e-100
        d = {'small': small_number}
        
        result = list(iterutils.iter_path(d))
        expected = [(['small'], 'small', small_number)]
        assert result == expected

    def test_iter_path_with_visit_function_with_infinity(self):
        """Test visit function with infinity."""
        d = {'pos_inf': float('inf'), 'neg_inf': float('-inf')}
        
        result = list(iterutils.iter_path(d))
        expected = [
            (['pos_inf'], 'pos_inf', float('inf')),
            (['neg_inf'], 'neg_inf', float('-inf'))
        ]
        assert sorted(result) == sorted(expected)

    def test_iter_path_with_visit_function_with_nan(self):
        """Test visit function with NaN."""
        d = {'nan': float('nan')}
        
        result = list(iterutils.iter_path(d))
        expected = [(['nan'], 'nan', float('nan'))]
        assert result == expected

    def test_iter_path_with_visit_function_with_complex_numbers(self):
        """Test visit function with complex numbers."""
        d = {'complex': 1 + 2j}
        
        result = list(iterutils.iter_path(d))
        expected = [(['complex'], 'complex', 1 + 2j)]
        assert result == expected

    def test_iter_path_with_visit_function_with_bytes(self):
        """Test visit function with bytes."""
        d = {'bytes': b'hello'}
        
        result = list(iterutils.iter_path(d))
        expected = [(['bytes'], 'bytes', b'hello')]
        assert result == expected

    def test_iter_path_with_visit_function_with_bytearray(self):
        """Test visit function with bytearray."""
        d = {'bytearray': bytearray(b'hello')}
        
        result = list(iterutils.iter_path(d))
        expected = [(['bytearray'], 'bytearray', bytearray(b'hello'))]
        assert result == expected

    def test_iter_path_with_visit_function_with_memoryview(self):
        """Test visit function with memoryview."""
        d = {'memoryview': memoryview(b'hello')}
        
        result = list(iterutils.iter_path(d))
        # memoryview is treated as atomic
        assert len(result) == 1
        assert result[0][2] == memoryview(b'hello')

    def test_iter_path_with_visit_function_with_range(self):
        """Test visit function with range."""
        d = {'range': range(5)}
        
        result = list(iterutils.iter_path(d))
        # range is treated as atomic
        assert len(result) == 1
        assert result[0][2] == range(5)

    def test_iter_path_with_visit_function_with_frozenset(self):
        """Test visit function with frozenset."""
        d = {'frozenset': frozenset([1, 2, 3])}
        
        result = list(iterutils.iter_path(d))
        # frozenset is treated as atomic
        assert len(result) == 1
        assert result[0][2] == frozenset([1, 2, 3])

    def test_iter_path_with_visit_function_with_deque(self):
        """Test visit function with deque."""
        from collections import deque
        d = {'deque': deque([1, 2, 3])}
        
        result = list(iterutils.iter_path(d))
        # deque is treated as atomic
        assert len(result) == 1
        assert result[0][2] == deque([1, 2, 3])

    def test_iter_path_with_visit_function_with_ordered_dict(self):
        """Test visit function with OrderedDict."""
        from collections import OrderedDict
        d = OrderedDict([('a', 1), ('b', 2)])
        
        result = list(iterutils.iter_path(d))
        expected = [
            (['a'], 'a', 1),
            (['b'], 'b', 2)
        ]
        assert result == expected

    def test_iter_path_with_visit_function_with_default_dict(self):
        """Test visit function with defaultdict."""
        from collections import defaultdict
        d = defaultdict(int, {'a': 1, 'b': 2})
        
        result = list(iterutils.iter_path(d))
        expected = [
            (['a'], 'a', 1),
            (['b'], 'b', 2)
        ]
        assert sorted(result) == sorted(expected)

    def test_iter_path_with_visit_function_with_counter(self):
        """Test visit function with Counter."""
        from collections import Counter
        d = Counter({'a': 1, 'b': 2})
        
        result = list(iterutils.iter_path(d))
        expected = [
            (['a'], 'a', 1),
            (['b'], 'b', 2)
        ]
        assert sorted(result) == sorted(expected)

    def test_iter_path_with_visit_function_with_named_tuple(self):
        """Test visit function with namedtuple."""
        from collections import namedtuple
        Point = namedtuple('Point', ['x', 'y'])
        d = {'point': Point(1, 2)}
        
        result = list(iterutils.iter_path(d))
        # namedtuple is treated as atomic
        assert len(result) == 1
        assert result[0][2] == Point(1, 2)

    def test_iter_path_with_visit_function_with_dataclass(self):
        """Test visit function with dataclass."""
        from dataclasses import dataclass
        @dataclass
        class Point:
            x: int
            y: int
        
        d = {'point': Point(1, 2)}
        
        result = list(iterutils.iter_path(d))
        # dataclass is treated as atomic
        assert len(result) == 1
        assert result[0][2] == Point(1, 2)

    def test_iter_path_with_visit_function_with_custom_class(self):
        """Test visit function with custom class."""
        class CustomClass:
            def __init__(self, value):
                self.value = value
        
        d = {'custom': CustomClass(1)}
        
        result = list(iterutils.iter_path(d))
        # Custom class is treated as atomic
        assert len(result) == 1
        assert isinstance(result[0][2], CustomClass)

    def test_iter_path_with_visit_function_with_custom_iterable_class(self):
        """Test visit function with custom iterable class."""
        class CustomIterable:
            def __init__(self, items):
                self.items = items
            
            def __iter__(self):
                return iter(self.items)
        
        d = {'custom': CustomIterable([1, 2, 3])}
        
        result = list(iterutils.iter_path(d))
        # Custom iterable should be traversed
        assert len(result) > 0
        values = [v for _, _, v in result]
        assert 1 in values
        assert 2 in values
        assert 3 in values

    def test_iter_path_with_visit_function_with_custom_mapping_class(self):
        """Test visit function with custom mapping class."""
        class CustomMapping:
            def __init__(self, data):
                self.data = data
            
            def __getitem__(self, key):
                return self.data[key]
            
            def __iter__(self):
                return iter(self.data)
            
            def __len__(self):
                return len(self.data)
        
        d = CustomMapping({'a': 1, 'b': 2})
        
        result = list(iterutils.iter_path(d))
        expected = [
            (['a'], 'a', 1),
            (['b'], 'b', 2)
        ]
        assert sorted(result) == sorted(expected)

    def test_iter_path_with_visit_function_with_custom_sequence_class(self):
        """Test visit function with custom sequence class."""
        class CustomSequence:
            def __init__(self, items):
                self.items = items
            
            def __getitem__(self, index):
                return self.items[index]
            
            def __len__(self):
                return len(self.items)
        
        d = CustomSequence([1, 2, 3])
        
        result = list(iterutils.iter_path(d))
        expected = [
            ([0], 0, 1),
            ([1], 1, 2),
            ([2], 2, 3)
        ]
        assert result == expected

    def test_iter_path_with_visit_function_with_generator_expression(self):
        """Test visit function with generator expression."""
        gen = (x for x in [1, 2, 3])
        d = {'gen': gen}
        
        result = list(iterutils.iter_path(d))
        # Generator is treated as atomic
        assert len(result) == 1
        assert result[0][2] == gen

    def test_iter_path_with_visit_function_with_iterator(self):
        """Test visit function with iterator."""
        it = iter([1, 2, 3])
        d = {'it': it}
        
        result = list(iterutils.iter_path(d))
        # Iterator is treated as atomic
        assert len(result) == 1
        assert result[0][2] == it

    def test_iter_path_with_visit_function_with_file_object(self):
        """Test visit function with file object
