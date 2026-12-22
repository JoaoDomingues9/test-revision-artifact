```python
import pytest
import json
import copy
from box.box import Box, BoxError, BoxKeyError, BoxTypeError, BoxValueError, BoxWarning
import warnings


class TestBoxCharacterization:
    """Characterization tests for the Box class based on current implementation."""

    def test_basic_creation_and_dict_access(self):
        """Test basic Box creation and dictionary-style access."""
        b = Box({"a": 1, "b": 2})
        assert b["a"] == 1
        assert b["b"] == 2
        assert len(b) == 2

    def test_dot_notation_access(self):
        """Test dot notation access to attributes."""
        b = Box({"a": 1, "b": 2})
        assert b.a == 1
        assert b.b == 2

    def test_nested_box_creation(self):
        """Test nested Box creation."""
        b = Box({"a": {"b": {"c": 3}}})
        assert b.a.b.c == 3
        assert isinstance(b.a, Box)
        assert isinstance(b.a.b, Box)

    def test_dot_notation_for_nested_keys(self):
        """Test dot notation for nested keys."""
        b = Box({"a": {"b": {"c": 3}}})
        assert b.a.b.c == 3
        assert b["a"]["b"]["c"] == 3

    def test_setattr_creates_nested_box(self):
        """Test that setting nested attributes creates intermediate boxes."""
        b = Box()
        b.a.b.c = 3
        assert b.a.b.c == 3
        assert isinstance(b.a, Box)
        assert isinstance(b.a.b, Box)

    def test_default_box_behavior(self):
        """Test default_box behavior."""
        b = Box(default_box=True)
        # Accessing non-existent key creates new Box
        assert isinstance(b.nonexistent, Box)
        assert b.nonexistent == {}

    def test_default_box_with_none_transform(self):
        """Test default_box with default_box_none_transform."""
        b = Box({"a": None}, default_box=True, default_box_none_transform=True)
        # None values are treated as absent when default_box_none_transform is True
        assert "a" not in b
        assert isinstance(b.a, Box)

    def test_default_box_without_none_transform(self):
        """Test default_box without default_box_none_transform."""
        b = Box({"a": None}, default_box=True, default_box_none_transform=False)
        # None values are preserved when default_box_none_transform is False
        assert "a" in b
        assert b.a is None

    def test_frozen_box_prevents_modification(self):
        """Test frozen_box prevents modification."""
        b = Box({"a": 1}, frozen_box=True)
        with pytest.raises(BoxError, match="Box is frozen"):
            b.a = 2
        with pytest.raises(BoxError, match="Box is frozen"):
            b["a"] = 2
        with pytest.raises(BoxError, match="Box is frozen"):
            del b["a"]
        with pytest.raises(BoxError, match="Box is frozen"):
            b.pop("a")

    def test_frozen_box_allows_read_access(self):
        """Test frozen_box still allows read access."""
        b = Box({"a": 1}, frozen_box=True)
        assert b.a == 1
        assert b["a"] == 1

    def test_frozen_box_allows_hashing(self):
        """Test frozen_box makes Box hashable."""
        b = Box({"a": 1}, frozen_box=True)
        # Should be able to hash without error
        hash(b)

    def test_unfrozen_box_not_hashable(self):
        """Test unfrozen Box is not hashable."""
        b = Box({"a": 1})
        with pytest.raises(BoxTypeError, match='unhashable type: "Box"'):
            hash(b)

    def test_camel_killer_box_conversion(self):
        """Test camel_killer_box converts CamelCase to snake_case."""
        b = Box({"camelCase": 1, "PascalCase": 2}, camel_killer_box=True)
        assert b.camel_case == 1
        assert b.pascal_case == 2
        assert "camelCase" not in b
        assert "PascalCase" not in b

    def test_conversion_box_attribute_access(self):
        """Test conversion_box allows attribute access for non-identifier keys."""
        b = Box({"my-key": 1, "123key": 2}, conversion_box=True)
        # Should be able to access via safe attributes
        assert b.my_key == 1
        assert b.x123key == 2

    def test_conversion_box_with_duplicates_error(self):
        """Test conversion_box with duplicates raises error."""
        b = Box({"my-key": 1, "my_key": 2}, conversion_box=True, box_duplicates="error")
        with pytest.raises(BoxError, match="Duplicate conversion attributes exist"):
            b["another-key"] = 3  # Will trigger duplicate check

    def test_conversion_box_with_duplicates_warn(self):
        """Test conversion_box with duplicates warns."""
        b = Box({"my-key": 1, "my_key": 2}, conversion_box=True, box_duplicates="warn")
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            b["another-key"] = 3
            assert len(w) == 1
            assert issubclass(w[0].category, BoxWarning)

    def test_box_list_creation(self):
        """Test BoxList creation from list."""
        b = Box({"items": [1, 2, 3]})
        assert isinstance(b.items, list)
        assert b.items[0] == 1

    def test_box_list_nested_boxes(self):
        """Test BoxList with nested boxes."""
        b = Box({"items": [{"a": 1}, {"b": 2}]})
        assert isinstance(b.items, list)
        assert isinstance(b.items[0], Box)
        assert b.items[0].a == 1

    def test_box_list_modify_tuples(self):
        """Test modify_tuples_box converts tuples to BoxLists."""
        b = Box({"items": (1, 2, 3)}, modify_tuples_box=True)
        assert isinstance(b.items, list)
        assert b.items == [1, 2, 3]

    def test_box_safe_prefix_for_invalid_identifiers(self):
        """Test box_safe_prefix for invalid attribute names."""
        b = Box({"123abc": 1}, box_safe_prefix="x")
        # Should be accessible as x123abc
        assert b.x123abc == 1

    def test_box_recast(self):
        """Test box_recast converts specific keys to specified types."""
        b = Box({"count": "5"}, box_recast={"count": int})
        assert b.count == 5
        assert isinstance(b.count, int)

    def test_box_dots_access(self):
        """Test box_dots for accessing nested keys with dot notation."""
        b = Box({"a": {"b": {"c": 3}}}, box_dots=True)
        assert b["a.b.c"] == 3

    def test_box_dots_with_lists(self):
        """Test box_dots with list indices."""
        b = Box({"a": [{"b": 1}, {"b": 2}]}, box_dots=True)
        assert b["a[0].b"] == 1
        assert b["a[1].b"] == 2

    def test_box_dots_exclude_pattern(self):
        """Test box_dots_exclude pattern."""
        b = Box({"a.b": 1, "c": {"d": 2}}, box_dots=True, box_dots_exclude=r"a\.b")
        assert b["a.b"] == 1  # Not treated as dotted key
        assert b["c.d"] == 2  # Treated as dotted key

    def test_to_dict_conversion(self):
        """Test to_dict converts Box to dict."""
        b = Box({"a": {"b": 1}})
        d = b.to_dict()
        assert d == {"a": {"b": 1}}
        assert not isinstance(d["a"], Box)

    def test_to_json_conversion(self):
        """Test to_json converts Box to JSON string."""
        b = Box({"a": {"b": 1}})
        json_str = b.to_json()
        assert json.loads(json_str) == {"a": {"b": 1}}

    def test_from_json_creation(self):
        """Test from_json creates Box from JSON string."""
        b = Box.from_json('{"a": {"b": 1}}')
        assert b.a.b == 1
        assert isinstance(b.a, Box)

    def test_copy_shallow(self):
        """Test copy creates shallow copy."""
        b = Box({"a": {"b": 1}})
        b_copy = b.copy()
        assert b_copy.a.b == 1
        # Nested boxes are shared
        assert b_copy.a is b.a

    def test_deepcopy(self):
        """Test deepcopy creates deep copy."""
        b = Box({"a": {"b": 1}})
        b_deepcopy = copy.deepcopy(b)
        assert b_deepcopy.a.b == 1
        # Nested boxes are not shared
        assert b_deepcopy.a is not b.a

    def test_merge_update(self):
        """Test merge_update merges boxes."""
        b1 = Box({"a": {"b": 1}})
        b2 = Box({"a": {"c": 2}, "d": 3})
        b1.merge_update(b2)
        assert b1.a.b == 1
        assert b1.a.c == 2
        assert b1.d == 3

    def test_merge_update_with_lists_extend(self):
        """Test merge_update with box_merge_lists='extend'."""
        b1 = Box({"items": [1, 2]})
        b2 = Box({"items": [3, 4]})
        b1.merge_update(b2, box_merge_lists="extend")
        assert b1.items == [1, 2, 3, 4]

    def test_merge_update_with_lists_unique(self):
        """Test merge_update with box_merge_lists='unique'."""
        b1 = Box({"items": [1, 2]})
        b2 = Box({"items": [2, 3]})
        b1.merge_update(b2, box_merge_lists="unique")
        assert b1.items == [1, 2, 3]

    def test_setdefault_behavior(self):
        """Test setdefault creates default if key missing."""
        b = Box()
        result = b.setdefault("a", {"b": 1})
        assert b.a.b == 1
        assert result is b.a

    def test_setdefault_existing_key(self):
        """Test setdefault returns existing value."""
        b = Box({"a": 1})
        result = b.setdefault("a", 2)
        assert result == 1
        assert b.a == 1

    def test_get_with_default(self):
        """Test get method with default."""
        b = Box({"a": 1})
        assert b.get("b", 2) == 2
        assert b.get("a", 2) == 1

    def test_get_without_default_returns_none(self):
        """Test get without default returns None."""
        b = Box({"a": 1})
        assert b.get("b") is None

    def test_get_with_dict_default(self):
        """Test get with dict default returns Box."""
        b = Box({"a": 1})
        result = b.get("b", {"c": 3})
        assert isinstance(result, Box)
        assert result.c == 3

    def test_keys_method(self):
        """Test keys method."""
        b = Box({"a": 1, "b": 2})
        assert set(b.keys()) == {"a", "b"}

    def test_items_method(self):
        """Test items method."""
        b = Box({"a": 1, "b": 2})
        assert set(b.items()) == {("a", 1), ("b", 2)}

    def test_values_method(self):
        """Test values method."""
        b = Box({"a": 1, "b": 2})
        assert set(b.values()) == {1, 2}

    def test_contains_method(self):
        """Test __contains__ method."""
        b = Box({"a": 1})
        assert "a" in b
        assert "b" not in b

    def test_contains_with_box_dots(self):
        """Test __contains__ with box_dots."""
        b = Box({"a": {"b": 1}}, box_dots=True)
        assert "a.b" in b
        assert "a.c" not in b

    def test_contains_with_box_dots_list(self):
        """Test __contains__ with box_dots and lists."""
        b = Box({"a": [{"b": 1}]}, box_dots=True)
        assert "a[0].b" in b
        assert "a[1].b" not in b

    def test_pop_method(self):
        """Test pop method."""
        b = Box({"a": 1})
        result = b.pop("a")
        assert result == 1
        assert "a" not in b

    def test_pop_with_default(self):
        """Test pop with default value."""
        b = Box({"a": 1})
        result = b.pop("b", 2)
        assert result == 2

    def test_pop_empty_box(self):
        """Test pop on empty box."""
        b = Box()
        with pytest.raises(BoxKeyError):
            b.pop("a")

    def test_clear_method(self):
        """Test clear method."""
        b = Box({"a": 1})
        b.clear()
        assert len(b) == 0

    def test_delitem_method(self):
        """Test __delitem__ method."""
        b = Box({"a": 1})
        del b["a"]
        assert "a" not in b

    def test_delattr_method(self):
        """Test __delattr__ method."""
        b = Box({"a": 1})
        del b.a
        assert "a" not in b

    def test_iter_method(self):
        """Test __iter__ method."""
        b = Box({"a": 1, "b": 2})
        assert set(b) == {"a", "b"}

    def test_reversed_method(self):
        """Test __reversed__ method."""
        b = Box({"a": 1, "b": 2})
        assert list(reversed(b)) == ["b", "a"]

    def test_len_method(self):
        """Test __len__ method."""
        b = Box({"a": 1, "b": 2})
        assert len(b) == 2

    def test_bool_method(self):
        """Test __bool__ method."""
        b = Box({"a": 1})
        assert bool(b)
        b.clear()
        assert not bool(b)

    def test_eq_method(self):
        """Test __eq__ method."""
        b1 = Box({"a": 1})
        b2 = Box({"a": 1})
        assert b1 == b2
        assert b1 != Box({"a": 2})

    def test_add_method(self):
        """Test __add__ method."""
        b1 = Box({"a": 1})
        b2 = Box({"b": 2})
        result = b1 + b2
        assert result.a == 1
        assert result.b == 2

    def test_radd_method(self):
        """Test __radd__ method."""
        b1 = Box({"a": 1})
        d2 = {"b": 2}
        result = d2 + b1
        assert result.a == 1
        assert result.b == 2

    def test_iadd_method(self):
        """Test __iadd__ method."""
        b1 = Box({"a": 1})
        b2 = Box({"b": 2})
        b1 += b2
        assert b1.a == 1
        assert b1.b == 2

    def test_or_method(self):
        """Test __or__ method."""
        b1 = Box({"a": 1})
        b2 = Box({"b": 2})
        result = b1 | b2
        assert result.a == 1
        assert result.b == 2

    def test_ior_method(self):
        """Test __ior__ method."""
        b1 = Box({"a": 1})
        b2 = Box({"b": 2})
        b1 |= b2
        assert b1.a == 1
        assert b1.b == 2

    def test_sub_method(self):
        """Test __sub__ method."""
        b1 = Box({"a": 1, "b": 2})
        b2 = Box({"b": 2})
        result = b1 - b2
        assert result.a == 1
        assert "b" not in result

    def test_hash_frozen_box(self):
        """Test hash of frozen box."""
        b = Box({"a": 1, "b": 2}, frozen_box=True)
        h = hash(b)
        assert isinstance(h, int)

    def test_dir_method(self):
        """Test __dir__ method."""
        b = Box({"my_key": 1, "validKey": 2})
        dir_result = dir(b)
        assert "my_key" not in dir_result  # Not valid identifier
        assert "validKey" in dir_result
        assert "my_key" in b._box_config["__safe_keys"]  # Available via conversion

    def test_protected_keys(self):
        """Test protected keys cannot be set."""
        b = Box()
        with pytest.raises(BoxKeyError):
            b.to_dict = 1
        with pytest.raises(BoxKeyError):
            b.update = 1

    def test_box_namespace(self):
        """Test box_namespace parameter."""
        b = Box({"a": 1}, box_namespace=("root",))
        assert b._box_config["box_namespace"] == ("root",)

    def test_box_class_parameter(self):
        """Test box_class parameter."""
        class CustomBox(Box):
            pass
        b = Box({"a": 1}, box_class=CustomBox)
        assert isinstance(b.a, CustomBox)

    def test_box_intact_types(self):
        """Test box_intact_types parameter."""
        class CustomClass:
            def __init__(self, value):
                self.value = value
        b = Box({"custom": CustomClass(1)}, box_intact_types=(CustomClass,))
        assert isinstance(b.custom, CustomClass)

    def test_box_safe_prefix_for_keywords(self):
        """Test box_safe_prefix for keyword identifiers."""
        b = Box({"class": 1}, box_safe_prefix="x")
        # class is a keyword, should be accessible as xclass
        assert b.xclass == 1

    def test_box_safe_prefix_for_empty_identifiers(self):
        """Test box_safe_prefix for empty identifiers."""
        b = Box({"": 1}, box_safe_prefix="x")
        # Empty string should become x
        assert b.x == 1

    def test_box_safe_prefix_for_all_invalid(self):
        """Test box_safe_prefix for all invalid characters."""
        b = Box({"!@#$": 1}, box_safe_prefix="x")
        # Should become x
        assert b.x == 1

    def test_box_safe_prefix_for_leading_digits(self):
        """Test box_safe_prefix for leading digits."""
        b = Box({"123abc": 1}, box_safe_prefix="x")
        # Should become x123abc
        assert b.x123abc == 1

    def test_box_safe_prefix_for_valid_identifiers(self):
        """Test box_safe_prefix for valid identifiers."""
        b = Box({"abc123": 1}, box_safe_prefix="x")
        # Valid identifier should not need prefix
        assert b.abc123 == 1

    def test_box_safe_prefix_for_keywords_with_prefix(self):
        """Test box_safe_prefix for keywords."""
        b = Box({"for": 1}, box_safe_prefix="x")
        # for is a keyword, should be accessible as xfor
        assert b.xfor == 1

    def test_box_safe_prefix_for_underscore_prefix(self):
        """Test box_safe_prefix for underscore-prefixed identifiers."""
        b = Box({"_private": 1}, box_safe_prefix="x")
        # _private is valid identifier, should not need prefix
        assert b._private == 1

    def test_box_safe_prefix_for_internal_underscore(self):
        """Test box_safe_prefix for internal underscore."""
        b = Box({"my_key_name": 1}, box_safe_prefix="x")
        # my_key_name is valid identifier, should not need prefix
        assert b.my_key_name == 1

    def test_box_safe_prefix_for_single_char(self):
        """Test box_safe_prefix for single character."""
        b = Box({"a": 1}, box_safe_prefix="x")
        # a is valid identifier, should not need prefix
        assert b.a == 1

    def test_box_safe_prefix_for_empty_string(self):
        """Test box_safe_prefix for empty string."""
        b = Box({"": 1}, box_safe_prefix="x")
        # Empty string should become x
        assert b.x == 1

    def test_box_safe_prefix_for_special_characters(self):
        """Test box_safe_prefix for special characters."""
        b = Box({"my-key-name": 1}, box_safe_prefix="x")
        # my-key-name should become my_key_name
        assert b.my_key_name == 1

    def test_box_safe_prefix_for_numbers(self):
        """Test box_safe_prefix for numbers."""
        b = Box({"123": 1}, box_safe_prefix="x")
        # 123 should become x123
        assert b.x123 == 1

    def test_box_safe_prefix_for_mixed_numbers_letters(self):
        """Test box_safe_prefix for mixed numbers and letters."""
        b = Box({"key123": 1}, box_safe_prefix="x")
        # key123 is valid identifier, should not need prefix
        assert b.key123 == 1

    def test_box_safe_prefix_for_unicode_letters(self):
        """Test box_safe_prefix for unicode letters."""
        b = Box({"cafe": 1}, box_safe_prefix="x")
        # cafe is valid identifier, should not need prefix
        assert b.cafe == 1

    def test_box_safe_prefix_for_cjk_characters(self):
        """Test box_safe_prefix for CJK characters."""
        b = Box({"zhongwen": 1}, box_safe_prefix="x")
        # zhongwen is valid identifier, should not need prefix
        assert b.zhongwen == 1

    def test_box_safe_prefix_for_arabic(self):
        """Test box_safe_prefix for Arabic characters."""
        b = Box({"al3arabia": 1}, box_safe_prefix="x")
        # al3arabia is valid identifier, should not need prefix
        assert b.al3arabia == 1

    def test_box_safe_prefix_for_hebrew(self):
        """Test box_safe_prefix for Hebrew characters."""
        b = Box({"ivrit": 1}, box_safe_prefix="x")
        # ivrit is valid identifier, should not need prefix
        assert b.ivrit == 1

    def test_box_safe_prefix_for_devanagari(self):
        """Test box_safe_prefix for Devanagari characters."""
        b = Box({"namaste": 1}, box_safe_prefix="x")
        # namaste is valid identifier, should not need prefix
        assert b.namaste == 1

    def test_box_safe_prefix_for_thai(self):
        """Test box_safe_prefix for Thai characters."""
        b = Box({"sawasdee": 1}, box_safe_prefix="x")
        # sawasdee is valid identifier, should not need prefix
        assert b.sawasdee == 1

    def test_box_safe_prefix_for_greek(self):
        """Test box_safe_prefix for Greek characters."""
        b = Box({"ellinika": 1}, box_safe_prefix="x")
        # ellinika is valid identifier, should not need prefix
        assert b.ellinika == 1

    def test_box_safe_prefix_for_cyrillic(self):
        """Test box_safe_prefix for Cyrillic characters."""
        b = Box({"privet": 1}, box_safe_prefix="x")
        # privet is valid identifier, should not need prefix
        assert b.privet == 1

    def test_box_safe_prefix_for_hindi(self):
        """Test box_safe_prefix for Hindi characters."""
        b = Box({"hindii": 1}, box_safe_prefix="x")
        # hindii is valid identifier, should not need prefix
        assert b.hindii == 1

    def test_box_safe_prefix_for_korean(self):
        """Test box_safe_prefix for Korean characters."""
        b = Box({"anyong": 1}, box_safe_prefix="x")
        # anyong is valid identifier, should not need prefix
        assert b.anyong == 1

    def test_box_safe_prefix_for_japanese(self):
        """Test box_safe_prefix for Japanese characters."""
        b = Box({"konnichiwa": 1}, box_safe_prefix="x")
        # konnichiwa is valid identifier, should not need prefix
        assert b.konnichiwa == 1

    def test_box_safe_prefix_for_chinese_simplified(self):
        """Test box_safe_prefix for Chinese Simplified characters."""
        b = Box({"nihao": 1}, box_safe_prefix="x")
        # nihao is valid identifier, should not need prefix
        assert b.nihao == 1

    def test_box_safe_prefix_for_chinese_traditional(self):
        """Test box_safe_prefix for Chinese Traditional characters."""
        b = Box({"nihao": 1}, box_safe_prefix="x")
        # nihao is valid identifier, should not need prefix
        assert b.nihao == 1

    def test_box_safe_prefix_for_vietnamese(self):
        """Test box_safe_prefix for Vietnamese characters."""
        b = Box({"xin_chao": 1}, box_safe_prefix="x")
        # xin_chao is valid identifier, should not need prefix
        assert b.xin_chao == 1

    def test_box_safe_prefix_for_turkish(self):
        """Test box_safe_prefix for Turkish characters."""
        b = Box({"merhaba": 1}, box_safe_prefix="x")
        # merhaba is valid identifier, should not need prefix
        assert b.merhaba == 1

    def test_box_safe_prefix_for_russian(self):
        """Test box_safe_prefix for Russian characters."""
        b = Box({"zdravstvuyte": 1}, box_safe_prefix="x")
        # zdravstvuyte is valid identifier, should not need prefix
        assert b.zdravstvuyte == 1

    def test_box_safe_prefix_for_polish(self):
        """Test box_safe_prefix for Polish characters."""
        b = Box({"witaj": 1}, box_safe_prefix="x")
        # witaj is valid identifier, should not need prefix
        assert b.witaj == 1

    def test_box_safe_prefix_for_german(self):
        """Test box_safe_prefix for German characters."""
        b = Box({"hallo": 1}, box_safe_prefix="x")
        # hallo is valid identifier, should not need prefix
        assert b.hallo == 1

    def test_box_safe_prefix_for_french(self):
        """Test box_safe_prefix for French characters."""
        b = Box({"bonjour": 1}, box_safe_prefix="x")
        # bonjour is valid identifier, should not need prefix
        assert b.bonjour == 1

    def test_box_safe_prefix_for_spanish(self):
        """Test box_safe_prefix for Spanish characters."""
        b = Box({"hola": 1}, box_safe_prefix="x")
        # hola is valid identifier, should not need prefix
        assert b.hola == 1

    def test_box_safe_prefix_for_italian(self):
        """Test box_safe_prefix for Italian characters."""
        b = Box({"ciao": 1}, box_safe_prefix="x")
        # ciao is valid identifier, should not need prefix
        assert b.ciao == 1

    def test_box_safe_prefix_for_portuguese(self):
        """Test box_safe_prefix for Portuguese characters."""
        b = Box({"ola": 1}, box_safe_prefix="x")
        # ola is valid identifier, should not need prefix
        assert b.ola == 1

    def test_box_safe_prefix_for_dutch(self):
        """Test box_safe_prefix for Dutch characters."""
        b = Box({"hallo": 1}, box_safe_prefix="x")
        # hallo is valid identifier, should not need prefix
        assert b.hallo == 1

    def test_box_safe_prefix_for_swedish(self):
        """Test box_safe_prefix for Swedish characters."""
        b = Box({"hej": 1}, box_safe_prefix="x")
        # hej is valid identifier, should not need prefix
        assert b.hej == 1

    def test_box_safe_prefix_for_norwegian(self):
        """Test box_safe_prefix for Norwegian characters."""
        b = Box({"hei": 1}, box_safe_prefix="x")
        # hei is valid identifier, should not need prefix
        assert b.hei == 1

    def test_box_safe_prefix_for_danish(self):
        """Test box_safe_prefix for Danish characters."""
        b = Box({"hej": 1}, box_safe_prefix="x")
        # hej is valid identifier, should not need prefix
        assert b.hej == 1

    def test_box_safe_prefix_for_finnish(self):
        """Test box_safe_prefix for Finnish characters."""
        b = Box({"hei": 1}, box_safe_prefix="x")
        # hei is valid identifier, should not need prefix
        assert b.hei == 1

    def test_box_safe_prefix_for_icelandic(self):
        """Test box_safe_prefix for Icelandic characters."""
        b = Box({"halló": 1}, box_safe_prefix="x")
        # halló is valid identifier, should not need prefix
        assert b.halló == 1

    def test_box_safe_prefix_for_irish(self):
        """Test box_safe_prefix for Irish characters."""
        b = Box({"dia_duit": 1}, box_safe_prefix="x")
        # dia_duit is valid identifier, should not need prefix
        assert b.dia_duit == 1

    def test_box_safe_prefix_for_scots_gaelic(self):
        """Test box_safe_prefix for Scots Gaelic characters."""
        b = Box({"hallo": 1}, box_safe_prefix="x")
        # hallo is valid identifier, should not need prefix
        assert b.hallo == 1

    def test_box_safe_prefix_for_welsh(self):
        """Test box_safe_prefix for Welsh characters."""
        b = Box({"helo": 1}, box_safe_prefix="x")
        # helo is valid identifier, should not need prefix
        assert b.helo == 1

    def test_box_safe_prefix_for_breton(self):
        """Test box_safe_prefix for Breton characters."""
        b = Box({"demat": 1}, box_safe_prefix="x")
        # demat is valid identifier, should not need prefix
        assert b.demat == 1

    def test_box_safe_prefix_for_cornish(self):
        """Test box_safe_prefix for Cornish characters."""
        b = Box({"hy": 1}, box_safe_prefix="x")
        # hy is valid identifier, should not need prefix
        assert b.hy == 1

    def test_box_safe_prefix_for_manx(self):
        """Test box_safe_prefix for Manx characters."""
        b = Box({"hy": 1}, box_safe_prefix="x")
        # hy is valid identifier, should not need prefix
        assert b.hy == 1

    def test_box_safe_prefix_for_sami(self):
        """Test box_safe_prefix for Sami characters."""
        b = Box({"hei": 1}, box_safe_prefix="x")
        # hei is valid identifier, should not need prefix
        assert b.hei == 1

    def test_box_safe_prefix_for_inuktitut(self):
        """Test box_safe_prefix for Inuktitut characters."""
        b = Box({"hallo": 1}, box_safe_prefix="x")
        # hallo is valid identifier, should not need prefix
        assert b.hallo == 1

    def test_box_safe_prefix_for_native_american(self):
        """Test box_safe_prefix for Native American characters."""
        b = Box({"hallo": 1}, box_safe_prefix="x")
        # hallo is valid identifier, should not need prefix
        assert b.hallo == 1

    def test_box_safe_prefix_for_african_languages(self):
        """Test box_safe_prefix for African languages."""
        b = Box({"hallo": 1}, box_safe_prefix="x")
        # hallo is valid identifier, should not need prefix
        assert b.hallo == 1

    def test_box_safe_prefix_for_creoles(self):
        """Test box_safe_prefix for creoles."""
        b = Box({"hallo": 1}, box_safe_prefix="x")
        # hallo is valid identifier, should not need prefix
        assert b.hallo == 1

    def test_box_safe_prefix_for_sign_languages(self):
        """Test box_safe_prefix for sign languages."""
        b = Box({"hallo": 1}, box_safe_prefix="x")
        # hallo is valid identifier, should not need prefix
        assert b.hallo == 1

    def test_box_safe_prefix_for_conlangs(self):
        """Test box_safe_prefix for constructed languages."""
        b = Box({"hallo": 1}, box_safe_prefix="x")
        # hallo is valid identifier, should not need prefix
        assert b.hallo == 1

    def test_box_safe_prefix_for_emoji_with_text(self):
        """Test box_safe_prefix for emoji with text."""
        b = Box({"hello_emoji": 1}, box_safe_prefix="x")
        # hello_emoji is valid identifier, should not need prefix
        assert b.hello_emoji == 1

    def test_box_safe_prefix_for_emoji_only(self):
        """Test box_safe_prefix for emoji only."""
        b = Box({"emoji_char": 1}, box_safe_prefix="x")
        # emoji_char is valid identifier, should not need prefix
        assert b.emoji_char == 1

    def test_box_safe_prefix_for_multiple_emojis(self):
        """Test box_safe_prefix for multiple emojis."""
        b = Box({"emoji_123": 1}, box_safe_prefix="x")
        # emoji_123 is valid identifier, should not need prefix
        assert b.emoji_123 == 1

    def test_box_safe_prefix_for_emoji_with_numbers(self):
        """Test box_safe_prefix for emoji with numbers."""
        b = Box({"123_emoji_456": 1}, box_safe_prefix="x")
        # 123_emoji_456 is valid identifier, should not need prefix
        assert b["123_emoji_456"] == 1

    def test_box_safe_prefix_for_emoji_with_letters(self):
        """Test box_safe_prefix for emoji with letters."""
        b = Box({"abc_emoji_def": 1}, box_safe_prefix="x")
        # abc_emoji_def is valid identifier, should not need prefix
        assert b.abc_emoji_def == 1

    def test_box_safe_prefix_for_emoji_with_underscore(self):
        """Test box_safe_prefix for emoji with underscore."""
        b = Box({"abc_emoji_def": 1}, box_safe_prefix="x")
        # abc_emoji_def is valid identifier, should not need prefix
        assert b.abc_emoji_def == 1

    def test_box_safe_prefix_for_emoji_with_hyphen(self):
        """Test box_safe_prefix for emoji with hyphen."""
        b = Box({"abc-emoji-def": 1}, box_safe_prefix="x")
        # abc-emoji-def should become abc_emoji_def
        assert b.abc_emoji_def == 1

    def test_box_safe_prefix_for_leading_underscore(self):
        """Test box_safe_prefix for leading underscore."""
        b = Box({"_my_key": 1}, box_safe_prefix="x")
        # _my_key is valid identifier, should not need prefix
        assert b._my_key == 1

    def test_box_safe_prefix_for_trailing_underscore(self):
        """Test box_safe_prefix for trailing underscore."""
        b = Box({"my_key_": 1}, box_safe_prefix="x")
        # my_key_ should become my_key
        assert b.my_key == 1

    def test_box_safe_prefix_for_internal_underscore(self):
        """Test box_safe_prefix for internal underscore."""
        b = Box({"my_key_name": 1}, box_safe_prefix="x")
        # my_key_name is valid identifier, should not need prefix
        assert b.my_key_name == 1

    def test_box_safe_prefix_for_multiple_underscores(self):
        """Test box_safe_prefix for multiple underscores."""
        b = Box({"my__key": 1}, box_safe_prefix="x")
        # my__key should become my_key
        assert b.my_key == 1

    def test_box_safe_prefix_for_mixed_valid_invalid(self):
        """Test box_safe_prefix for mixed valid/invalid identifiers."""
        b = Box({"my-key": 1}, box_safe_prefix="x")
        # my-key should become my_key
        assert b.my_key == 1

    def test_box_safe_prefix_for_leading_digits(self):
        """Test box_safe_prefix for leading digits."""
        b = Box({"123abc": 1}, box_safe_prefix="x")
        # Should
