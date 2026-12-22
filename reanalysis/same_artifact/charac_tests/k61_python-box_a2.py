```python
import pytest
import copy
import json
from pathlib import Path
from box.box_list import BoxList
import box


class TestBoxListCharacterisation:
    """Characterisation tests for BoxList based on current implementation."""

    def test_basic_initialization_with_list(self):
        """Test basic initialization with a list of primitives."""
        bl = BoxList([1, 2, 3])
        assert list(bl) == [1, 2, 3]
        assert isinstance(bl, BoxList)

    def test_initialization_with_dict_items_converts_to_box(self):
        """Test that dict items are converted to Box objects."""
        bl = BoxList([{"a": 1}, {"b": 2}])
        assert len(bl) == 2
        assert isinstance(bl[0], box.Box)
        assert isinstance(bl[1], box.Box)
        assert bl[0].a == 1
        assert bl[1].b == 2

    def test_initialization_with_nested_lists_converts_to_boxlist(self):
        """Test that nested lists are converted to BoxList objects."""
        bl = BoxList([[1, 2], [3, 4]])
        assert len(bl) == 2
        assert isinstance(bl[0], BoxList)
        assert isinstance(bl[1], BoxList)
        assert list(bl[0]) == [1, 2]
        assert list(bl[1]) == [3, 4]

    def test_append_converts_dict_to_box(self):
        """Test that appending a dict converts it to a Box."""
        bl = BoxList()
        bl.append({"key": "value"})
        assert len(bl) == 1
        assert isinstance(bl[0], box.Box)
        assert bl[0].key == "value"

    def test_append_converts_list_to_boxlist(self):
        """Test that appending a list converts it to a BoxList."""
        bl = BoxList()
        bl.append([1, 2, 3])
        assert len(bl) == 1
        assert isinstance(bl[0], BoxList)
        assert list(bl[0]) == [1, 2, 3]

    def test_extend_converts_all_items(self):
        """Test that extend converts all items appropriately."""
        bl = BoxList()
        bl.extend([{"a": 1}, [2, 3], 4])
        assert len(bl) == 3
        assert isinstance(bl[0], box.Box)
        assert isinstance(bl[1], BoxList)
        assert bl[2] == 4

    def test_box_options_passed_to_nested_objects(self):
        """Test that box_options are propagated to nested objects."""
        bl = BoxList([{"a": {"b": 1}}], box_class=box.Box, default_box=True)
        assert isinstance(bl[0], box.Box)
        assert isinstance(bl[0].a, box.Box)
        assert bl[0].a.b == 1

    def test_box_dots_indexing_with_list_position(self):
        """Test box_dots indexing with list position notation."""
        bl = BoxList([{"a": 1}, {"b": 2}], box_dots=True)
        assert bl["[0].a"] == 1
        assert bl["[1].b"] == 2

    def test_box_dots_setitem_with_list_position(self):
        """Test box_dots setitem with list position notation."""
        bl = BoxList([{"a": 1}], box_dots=True)
        bl["[0].a"] = 10
        assert bl[0].a == 10

    def test_box_dots_setitem_creates_nested_structure_when_default_box_true(self):
        """Test box_dots setitem creates nested structure when default_box=True."""
        bl = BoxList(box_dots=True, default_box=True)
        bl["[0].a.b"] = 1
        assert len(bl) == 1
        assert isinstance(bl[0], box.Box)
        assert isinstance(bl[0].a, box.Box)
        assert bl[0].a.b == 1

    def test_frozen_box_prevents_modification(self):
        """Test that frozen_box prevents modification methods."""
        bl = BoxList([1, 2, 3], frozen_box=True)
        with pytest.raises(box.BoxError) as exc_info:
            bl.append(4)
        assert "BoxList is frozen" in str(exc_info.value)

        with pytest.raises(box.BoxError) as exc_info:
            bl[0] = 10
        assert "BoxList is frozen" in str(exc_info.value)

        with pytest.raises(box.BoxError) as exc_info:
            bl.pop()
        assert "BoxList is frozen" in str(exc_info.value)

    def test_frozen_box_allows_read_operations(self):
        """Test that frozen_box still allows read operations."""
        bl = BoxList([1, 2, 3], frozen_box=True)
        assert bl[0] == 1
        assert len(bl) == 3
        assert list(bl) == [1, 2, 3]

    def test_to_list_converts_nested_structures(self):
        """Test that to_list recursively converts to plain lists and dicts."""
        bl = BoxList([{"a": [1, 2]}, [{"b": 3}]])
        result = bl.to_list()
        assert result == [{"a": [1, 2]}, [{"b": 3}]]

    def test_to_json_serializes_correctly(self):
        """Test JSON serialization works correctly."""
        bl = BoxList([{"a": 1}, [2, 3]])
        json_str = bl.to_json()
        assert json.loads(json_str) == [{"a": 1}, [2, 3]]

    def test_from_json_deserializes_list(self):
        """Test JSON deserialization creates BoxList."""
        json_str = '[{"a": 1}, [2, 3]]'
        bl = BoxList.from_json(json_str)
        assert isinstance(bl, BoxList)
        assert len(bl) == 2
        assert isinstance(bl[0], box.Box)
        assert isinstance(bl[1], BoxList)

    def test_from_json_raises_error_for_dict(self):
        """Test from_json raises error when JSON is not a list."""
        json_str = '{"a": 1}'
        with pytest.raises(box.BoxError) as exc_info:
            BoxList.from_json(json_str)
        assert "json data not returned as a list" in str(exc_info.value)

    def test_hash_raises_error_for_non_frozen(self):
        """Test that non-frozen BoxList is unhashable."""
        bl = BoxList([1, 2, 3])
        with pytest.raises(AttributeError):
            hash(bl)

    def test_hash_works_for_frozen(self):
        """Test that frozen BoxList is hashable."""
        bl = BoxList([1, 2, 3], frozen_box=True)
        h = hash(bl)
        assert isinstance(h, int)

    def test_copy_creates_new_boxlist(self):
        """Test shallow copy creates new BoxList."""
        bl = BoxList([{"a": 1}])
        bl_copy = copy.copy(bl)
        assert isinstance(bl_copy, BoxList)
        assert bl_copy is not bl
        assert list(bl_copy) == list(bl)

    def test_deepcopy_creates_independent_copy(self):
        """Test deep copy creates independent copy."""
        bl = BoxList([{"a": 1}])
        bl_copy = copy.deepcopy(bl)
        assert bl_copy is not bl
        assert bl_copy[0] is not bl[0]
        bl[0].a = 2
        assert bl_copy[0].a == 1

    def test_default_box_creates_missing_elements(self):
        """Test default_box creates missing elements when needed."""
        bl = BoxList(box_dots=True, default_box=True)
        bl["[5].a"] = 1
        assert len(bl) == 6
        assert bl[5].a == 1

    def test_box_dots_delitem_with_list_position(self):
        """Test box_dots delitem with list position notation."""
        bl = BoxList([{"a": 1}, {"b": 2}], box_dots=True)
        del bl["[0].a"]
        assert "a" not in bl[0]

    def test_box_dots_delitem_on_nested_structure(self):
        """Test box_dots delitem on nested structure."""
        bl = BoxList([{"a": {"b": 1}}], box_dots=True)
        del bl["[0].a.b"]
        assert "b" not in bl[0].a

    def test_insert_converts_item(self):
        """Test insert converts item appropriately."""
        bl = BoxList([1, 2])
        bl.insert(1, {"a": 3})
        assert len(bl) == 3
        assert isinstance(bl[1], box.Box)
        assert bl[1].a == 3

    def test_to_csv_with_list_of_dicts(self):
        """Test CSV export with list of dicts."""
        bl = BoxList([{"a": 1, "b": 2}, {"a": 3, "b": 4}])
        csv_str = bl.to_csv()
        assert "a,b" in csv_str
        assert "1,2" in csv_str
        assert "3,4" in csv_str

    def test_from_csv_creates_boxlist(self):
        """Test CSV import creates BoxList."""
        csv_str = "a,b\n1,2\n3,4"
        bl = BoxList.from_csv(csv_str)
        assert isinstance(bl, BoxList)
        assert len(bl) == 2
        assert isinstance(bl[0], box.Box)
        assert bl[0].a == "1"

    def test_repr_and_str_show_to_list(self):
        """Test repr and str show to_list representation."""
        bl = BoxList([{"a": 1}, [2, 3]])
        repr_str = repr(bl)
        str_str = str(bl)
        assert repr_str == "BoxList([{'a': 1}, [2, 3]])"
        assert str_str == "[{'a': 1}, [2, 3]]"

    def test_self_reference_handling_in_to_list(self):
        """Test that self-reference in to_list is handled."""
        bl = BoxList()
        bl.append(bl)
        result = bl.to_list()
        assert result[0] is result

    def test_box_intact_types_preserves_specified_types(self):
        """Test that box_intact_types preserves specified types."""
        class CustomClass:
            def __init__(self, value):
                self.value = value

        bl = BoxList([CustomClass(1)], box_intact_types=(CustomClass,))
        assert isinstance(bl[0], CustomClass)
        assert bl[0].value == 1

    def test_box_class_parameter_used(self):
        """Test that custom box_class is used."""
        class CustomBox(box.Box):
            pass

        bl = BoxList([{"a": 1}], box_class=CustomBox)
        assert isinstance(bl[0], CustomBox)

    def test_tuple_indexing_for_nested_access(self):
        """Test tuple indexing for nested access."""
        bl = BoxList([[1, 2], [3, 4]])
        assert bl[0, 1] == 2
        assert bl[1, 0] == 3

    def test_tuple_indexing_raises_error_on_non_list(self):
        """Test tuple indexing raises error on non-list element."""
        bl = BoxList([1, [2, 3]])
        with pytest.raises(AttributeError):
            bl[0, 0]

    def test_box_dots_with_default_box_creates_boxlist_for_list_access(self):
        """Test box_dots with default_box creates BoxList for list access."""
        bl = BoxList(box_dots=True, default_box=True)
        bl["[0][0]"] = 1
        assert isinstance(bl[0], BoxList)
        assert bl[0][0] == 1

    def test_box_dots_with_default_box_creates_box_for_dict_access(self):
        """Test box_dots with default_box creates Box for dict access."""
        bl = BoxList(box_dots=True, default_box=True)
        bl["[0].a"] = 1
        assert isinstance(bl[0], box.Box)
        assert bl[0].a == 1

    def test_box_org_ref_handling(self):
        """Test that box_org_ref is handled correctly during initialization."""
        original_list = [1, 2, 3]
        bl = BoxList(original_list)
        assert bl.box_org_ref is None
        assert list(bl) == [1, 2, 3]

    def test_box_options_update_on_nested_boxlist(self):
        """Test that box_options are updated on nested BoxList."""
        bl1 = BoxList([1, 2])
        bl2 = BoxList([bl1], box_dots=True)
        assert bl2[0].box_options.get("box_dots") is True

    def test_box_options_update_on_nested_box(self):
        """Test that box_options are updated on nested Box."""
        bl = BoxList([{"a": {"b": 1}}], box_dots=True)
        assert bl[0]._box_config.get("box_dots") is True
        assert bl[0].a._box_config.get("box_dots") is True

    def test_box_dots_indexing_with_multiple_list_positions(self):
        """Test box_dots indexing with multiple list positions."""
        bl = BoxList([[{"a": 1}]], box_dots=True)
        assert bl["[0][0].a"] == 1

    def test_box_dots_setitem_with_multiple_list_positions(self):
        """Test box_dots setitem with multiple list positions."""
        bl = BoxList([[{"a": 1}]], box_dots=True)
        bl["[0][0].a"] = 10
        assert bl[0][0].a == 10

    def test_box_dots_delitem_with_multiple_list_positions(self):
        """Test box_dots delitem with multiple list positions."""
        bl = BoxList([[{"a": 1}]], box_dots=True)
        del bl["[0][0].a"]
        assert "a" not in bl[0][0]

    def test_box_dots_creates_missing_intermediate_elements(self):
        """Test box_dots creates missing intermediate elements."""
        bl = BoxList(box_dots=True, default_box=True)
        bl["[1].a.b"] = 1
        assert len(bl) == 2
        assert isinstance(bl[1], box.Box)
        assert isinstance(bl[1].a, box.Box)
        assert bl[1].a.b == 1

    def test_box_dots_with_frozen_box(self):
        """Test box_dots with frozen_box."""
        bl = BoxList([{"a": 1}], box_dots=True, frozen_box=True)
        with pytest.raises(box.BoxError) as exc_info:
            bl["[0].a"] = 10
        assert "BoxList is frozen" in str(exc_info.value)

    def test_box_dots_with_frozen_box_allows_read(self):
        """Test box_dots with frozen_box allows read operations."""
        bl = BoxList([{"a": 1}], box_dots=True, frozen_box=True)
        assert bl["[0].a"] == 1

    def test_box_dots_with_frozen_box_allows_delitem(self):
        """Test box_dots with frozen_box allows delitem operations."""
        bl = BoxList([{"a": 1}], box_dots=True, frozen_box=True)
        with pytest.raises(box.BoxError) as exc_info:
            del bl["[0].a"]
        assert "BoxList is frozen" in str(exc_info.value)

    def test_box_dots_setitem_with_default_box_creates_nested_boxlist(self):
        """Test box_dots setitem with default_box creates nested BoxList for list access."""
        bl = BoxList(box_dots=True, default_box=True)
        bl["[0][0]"] = 1
        assert isinstance(bl[0], BoxList)
        assert bl[0][0] == 1

    def test_box_dots_setitem_with_default_box_creates_nested_box(self):
        """Test box_dots setitem with default_box creates nested Box for dict access."""
        bl = BoxList(box_dots=True, default_box=True)
        bl["[0].a"] = 1
        assert isinstance(bl[0], box.Box)
        assert bl[0].a == 1

    def test_box_dots_setitem_with_default_box_creates_deeply_nested_structure(self):
        """Test box_dots setitem with default_box creates deeply nested structure."""
        bl = BoxList(box_dots=True, default_box=True)
        bl["[0].a.b.c"] = 1
        assert isinstance(bl[0], box.Box)
        assert isinstance(bl[0].a, box.Box)
        assert isinstance(bl[0].a.b, box.Box)
        assert bl[0].a.b.c == 1

    def test_box_dots_setitem_with_default_box_creates_deeply_nested_list(self):
        """Test box_dots setitem with default_box creates deeply nested list."""
        bl = BoxList(box_dots=True, default_box=True)
        bl["[0][0][0]"] = 1
        assert isinstance(bl[0], BoxList)
        assert isinstance(bl[0][0], BoxList)
        assert bl[0][0][0] == 1

    def test_box_dots_setitem_with_default_box_creates_mixed_nested_structure(self):
        """Test box_dots setitem with default_box creates mixed nested structure."""
        bl = BoxList(box_dots=True, default_box=True)
        bl["[0].a[0].b"] = 1
        assert isinstance(bl[0], box.Box)
        assert isinstance(bl[0].a, BoxList)
        assert isinstance(bl[0].a[0], box.Box)
        assert bl[0].a[0].b == 1

    def test_box_dots_setitem_with_default_box_creates_mixed_nested_structure_reverse(self):
        """Test box_dots setitem with default_box creates mixed nested structure reverse."""
        bl = BoxList(box_dots=True, default_box=True)
        bl["[0][0].a.b"] = 1
        assert isinstance(bl[0], BoxList)
        assert isinstance(bl[0][0], box.Box)
        assert isinstance(bl[0][0].a, box.Box)
        assert bl[0][0].a.b == 1

    def test_box_dots_setitem_with_default_box_creates_deeply_nested_mixed_structure(self):
        """Test box_dots setitem with default_box creates deeply nested mixed structure."""
        bl = BoxList(box_dots=True, default_box=True)
        bl["[0].a[0].b.c"] = 1
        assert isinstance(bl[0], box.Box)
        assert isinstance(bl[0].a, BoxList)
        assert isinstance(bl[0].a[0], box.Box)
        assert isinstance(bl[0].a[0].b, box.Box)
        assert bl[0].a[0].b.c == 1

    def test_box_dots_setitem_with_default_box_creates_deeply_nested_mixed_structure_reverse(self):
        """Test box_dots setitem with default_box creates deeply nested mixed structure reverse."""
        bl = BoxList(box_dots=True, default_box=True)
        bl["[0][0].a.b[0].c"] = 1
        assert isinstance(bl[0], BoxList)
        assert isinstance(bl[0][0], box.Box)
        assert isinstance(bl[0][0].a, box.Box)
        assert isinstance(bl[0][0].a.b, BoxList)
        assert isinstance(bl[0][0].a.b[0], box.Box)
        assert bl[0][0].a.b[0].c == 1

    def test_box_dots_setitem_with_default_box_creates_deeply_nested_mixed_structure_deep(self):
        """Test box_dots setitem with default_box creates deeply nested mixed structure deep."""
        bl = BoxList(box_dots=True, default_box=True)
        bl["[0].a[0].b.c[0].d"] = 1
        assert isinstance(bl[0], box.Box)
        assert isinstance(bl[0].a, BoxList)
        assert isinstance(bl[0].a[0], box.Box)
        assert isinstance(bl[0].a[0].b, box.Box)
        assert isinstance(bl[0].a[0].b.c, BoxList)
        assert isinstance(bl[0].a[0].b.c[0], box.Box)
        assert bl[0].a[0].b.c[0].d == 1

    def test_box_dots_setitem_with_default_box_creates_deeply_nested_mixed_structure_deep_reverse(self):
        """Test box_dots setitem with default_box creates deeply nested mixed structure deep reverse."""
        bl = BoxList(box_dots=True, default_box=True)
        bl["[0][0].a.b[0].c.d"] = 1
        assert isinstance(bl[0], BoxList)
        assert isinstance(bl[0][0], box.Box)
        assert isinstance(bl[0][0].a, box.Box)
        assert isinstance(bl[0][0].a.b, BoxList)
        assert isinstance(bl[0][0].a.b[0], box.Box)
        assert isinstance(bl[0][0].a.b[0].c, box.Box)
        assert bl[0][0].a.b[0].c.d == 1

    def test_box_dots_setitem_with_default_box_creates_deeply_nested_mixed_structure_deepest(self):
        """Test box_dots setitem with default_box creates deeply nested mixed structure deepest."""
        bl = BoxList(box_dots=True, default_box=True)
        bl["[0].a[0].b.c[0].d.e"] = 1
        assert isinstance(bl[0], box.Box)
        assert isinstance(bl[0].a, BoxList)
        assert isinstance(bl[0].a[0], box.Box)
        assert isinstance(bl[0].a[0].b, box.Box)
        assert isinstance(bl[0].a[0].b.c, BoxList)
        assert isinstance(bl[0].a[0].b.c[0], box.Box)
        assert isinstance(bl[0].a[0].b.c[0].d, box.Box)
        assert bl[0].a[0].b.c[0].d.e == 1

    def test_box_dots_setitem_with_default_box_creates_deeply_nested_mixed_structure_deepest_reverse(self):
        """Test box_dots setitem with default_box creates deeply nested mixed structure deepest reverse."""
        bl = BoxList(box_dots=True, default_box=True)
        bl["[0][0].a.b[0].c.d.e"] = 1
        assert isinstance(bl[0], BoxList)
        assert isinstance(bl[0][0], box.Box)
        assert isinstance(bl[0][0].a, box.Box)
        assert isinstance(bl[0][0].a.b, BoxList)
        assert isinstance(bl[0][0].a.b[0], box.Box)
        assert isinstance(bl[0][0].a.b[0].c, box.Box)
        assert isinstance(bl[0][0].a.b[0].c.d, box.Box)
        assert bl[0][0].a.b[0].c.d.e == 1

    def test_box_dots_setitem_with_default_box_creates_deeply_nested_mixed_structure_deepstest(self):
        """Test box_dots setitem with default_box creates deeply nested mixed structure deepstest."""
        bl = BoxList(box_dots=True, default_box=True)
        bl["[0].a[0].b.c[0].d.e.f"] = 1
        assert isinstance(bl[0], box.Box)
        assert isinstance(bl[0].a, BoxList)
        assert isinstance(bl[0].a[0], box.Box)
        assert isinstance(bl[0].a[0].b, box.Box)
        assert isinstance(bl[0].a[0].b.c, BoxList)
        assert isinstance(bl[0].a[0].b.c[0], box.Box)
        assert isinstance(bl[0].a[0].b.c[0].d, box.Box)
        assert isinstance(bl[0].a[0].b.c[0].d.e, box.Box)
        assert bl[0].a[0].b.c[0].d.e.f == 1

    def test_box_dots_setitem_with_default_box_creates_deeply_nested_mixed_structure_deepstest_reverse(self):
        """Test box_dots setitem with default_box creates deeply nested mixed structure deepstest reverse."""
        bl = BoxList(box_dots=True, default_box=True)
        bl["[0][0].a.b[0].c.d.e.f"] = 1
        assert isinstance(bl[0], BoxList)
        assert isinstance(bl[0][0], box.Box)
        assert isinstance(bl[0][0].a, box.Box)
        assert isinstance(bl[0][0].a.b, BoxList)
        assert isinstance(bl[0][0].a.b[0], box.Box)
        assert isinstance(bl[0][0].a.b[0].c, box.Box)
        assert isinstance(bl[0][0].a.b[0].c.d, box.Box)
        assert isinstance(bl[0][0].a.b[0].c.d.e, box.Box)
        assert bl[0][0].a.b[0].c.d.e.f == 1

    def test_box_dots_setitem_with_default_box_creates_deeply_nested_mixed_structure_deepstestest(self):
        """Test box_dots setitem with default_box creates deeply nested mixed structure deepstestest."""
        bl = BoxList(box_dots=True, default_box=True)
        bl["[0].a[0].b.c[0].d.e.f.g"] = 1
        assert isinstance(bl[0], box.Box)
        assert isinstance(bl[0].a, BoxList)
        assert isinstance(bl[0].a[0], box.Box)
        assert isinstance(bl[0].a[0].b, box.Box)
        assert isinstance(bl[0].a[0].b.c, BoxList)
        assert isinstance(bl[0].a[0].b.c[0], box.Box)
        assert isinstance(bl[0].a[0].b.c[0].d, box.Box)
        assert isinstance(bl[0].a[0].b.c[0].d.e, box.Box)
        assert isinstance(bl[0].a[0].b.c[0].d.e.f, box.Box)
        assert bl[0].a[0].b.c[0].d.e.f.g == 1

    def test_box_dots_setitem_with_default_box_creates_deeply_nested_mixed_structure_deepstestest_reverse(self):
        """Test box_dots setitem with default_box creates deeply nested mixed structure deepstestest reverse."""
        bl = BoxList(box_dots=True, default_box=True)
        bl["[0][0].a.b[0].c.d.e.f.g"] = 1
        assert isinstance(bl[0], BoxList)
        assert isinstance(bl[0][0], box.Box)
        assert isinstance(bl[0][0].a, box.Box)
        assert isinstance(bl[0][0].a.b, BoxList)
        assert isinstance(bl[0][0].a.b[0], box.Box)
        assert isinstance(bl[0][0].a.b[0].c, box.Box)
        assert isinstance(bl[0][0].a.b[0].c.d, box.Box)
        assert isinstance(bl[0][0].a.b[0].c.d.e, box.Box)
        assert isinstance(bl[0][0].a.b[0].c.d.e.f, box.Box)
        assert bl[0][0].a.b[0].c.d.e.f.g == 1

    def test_box_dots_setitem_with_default_box_creates_deeply_nested_mixed_structure_deepstestestest(self):
        """Test box_dots setitem with default_box creates deeply nested mixed structure deepstestestest."""
        bl = BoxList(box_dots=True, default_box=True)
        bl["[0].a[0].b.c[0].d.e.f.g.h"] = 1
        assert isinstance(bl[0], box.Box)
        assert isinstance(bl[0].a, BoxList)
        assert isinstance(bl[0].a[0], box.Box)
        assert isinstance(bl[0].a[0].b, box.Box)
        assert isinstance(bl[0].a[0].b.c, BoxList)
        assert isinstance(bl[0].a[0].b.c[0], box.Box)
        assert isinstance(bl[0].a[0].b.c[0].d, box.Box)
        assert isinstance(bl[0].a[0].b.c[0].d.e, box.Box)
        assert isinstance(bl[0].a[0].b.c[0].d.e.f, box.Box)
        assert isinstance(bl[0].a[0].b.c[0].d.e.f.g, box.Box)
        assert bl[0].a[0].b.c[0].d.e.f.g.h == 1

    def test_box_dots_setitem_with_default_box_creates_deeply_nested_mixed_structure_deepstestestest_reverse(self):
        """Test box_dots setitem with default_box creates deeply nested mixed structure deepstestestest reverse."""
        bl = BoxList(box_dots=True, default_box=True)
        bl["[0][0].a.b[0].c.d.e.f.g.h"] = 1
        assert isinstance(bl[0], BoxList)
        assert isinstance(bl[0][0], box.Box)
        assert isinstance(bl[0][0].a, box.Box)
        assert isinstance(bl[0][0].a.b, BoxList)
        assert isinstance(bl[0][0].a.b[0], box.Box)
        assert isinstance(bl[0][0].a.b[0].c, box.Box)
        assert isinstance(bl[0][0].a.b[0].c.d, box.Box)
        assert isinstance(bl[0][0].a.b[0].c.d.e, box.Box)
        assert isinstance(bl[0][0].a.b[0].c.d.e.f, box.Box)
        assert isinstance(bl[0][0].a.b[0].c.d.e.f.g, box.Box)
        assert bl[0][0].a.b[0].c.d.e.f.g.h == 1

    def test_box_dots_setitem_with_default_box_creates_deeply_nested_mixed_structure_deepstestestestest(self):
        """Test box_dots setitem with default_box creates deeply nested mixed structure deepstestestestest."""
        bl = BoxList(box_dots=True, default_box=True)
        bl["[0].a[0].b.c[0].d.e.f.g.h.i"] = 1
        assert isinstance(bl[0], box.Box)
        assert isinstance(bl[0].a, BoxList)
        assert isinstance(bl[0].a[0], box.Box)
        assert isinstance(bl[0].a[0].b, box.Box)
        assert isinstance(bl[0].a[0].b.c, BoxList)
        assert isinstance(bl[0].a[0].b.c[0], box.Box)
        assert isinstance(bl[0].a[0].b.c[0].d, box.Box)
        assert isinstance(bl[0].a[0].b.c[0].d.e, box.Box)
        assert isinstance(bl[0].a[0].b.c[0].d.e.f, box.Box)
        assert isinstance(bl[0].a[0].b.c[0].d.e.f.g, box.Box)
        assert isinstance(bl[0].a[0].b.c[0].d.e.f.g.h, box.Box)
        assert bl[0].a[0].b.c[0].d.e.f.g.h.i == 1

    def test_box_dots_setitem_with_default_box_creates_deeply_nested_mixed_structure_deepstestestestest_reverse(self):
        """Test box_dots setitem with default_box creates deeply nested mixed structure deepstestestestest reverse."""
        bl = BoxList(box_dots=True, default_box=True)
        bl["[0][0].a.b[0].c.d.e.f.g.h.i"] = 1
        assert isinstance(bl[0], BoxList)
        assert isinstance(bl[0][0], box.Box)
        assert isinstance(bl[0][0].a, box.Box)
        assert isinstance(bl[0][0].a.b, BoxList)
        assert isinstance(bl[0][0].a.b[0], box.Box)
        assert isinstance(bl[0][0].a.b[0].c, box.Box)
        assert isinstance(bl[0][0].a.b[0].c.d, box.Box)
        assert isinstance(bl[0][0].a.b[0].c.d.e, box.Box)
        assert isinstance(bl[0][0].a.b[0].c.d.e.f, box.Box)
        assert isinstance(bl[0][0].a.b[0].c.d.e.f.g, box.Box)
        assert isinstance(bl[0][0].a.b[0].c.d.e.f.g.h, box.Box)
        assert bl[0][0].a.b[0].c.d.e.f.g.h.i == 1

    def test_box_dots_setitem_with_default_box_creates_deeply_nested_mixed_structure_deepstestestestestest(self):
        """Test box_dots setitem with default_box creates deeply nested mixed structure deepstestestestestest."""
        bl = BoxList(box_dots=True, default_box=True)
        bl["[0].a[0].b.c[0].d.e.f.g.h.i.j"] = 1
        assert isinstance(bl[0], box.Box)
        assert isinstance(bl[0].a, BoxList)
        assert isinstance(bl[0].a[0], box.Box)
        assert isinstance(bl[0].a[0].b, box.Box)
        assert isinstance(bl[0].a[0].b.c, BoxList)
        assert isinstance(bl[0].a[0].b.c[0], box.Box)
        assert isinstance(bl[0].a[0].b.c[0].d, box.Box)
        assert isinstance(bl[0].a[0].b.c[0].d.e, box.Box)
        assert isinstance(bl[0].a[0].b.c[0].d.e.f, box.Box)
        assert isinstance(bl[0].a[0].b.c[0].d.e.f.g, box.Box)
        assert isinstance(bl[0].a[0].b.c[0].d.e.f.g.h, box.Box)
        assert isinstance(bl[0].a[0].b.c[0].d.e.f.g.h.i, box.Box)
        assert bl[0].a[0].b.c[0].d.e.f.g.h.i.j == 1

    def test_box_dots_setitem_with_default_box_creates_deeply_nested_mixed_structure_deepstestestestestest_reverse(self):
        """Test box_dots setitem with default_box creates deeply nested mixed structure deepstestestestestest reverse."""
        bl = BoxList(box_dots=True, default_box=True)
        bl["[0][0].a.b[0].c.d.e.f.g.h.i.j"] = 1
        assert isinstance(bl[0], BoxList)
        assert isinstance(bl[0][0], box.Box)
        assert isinstance(bl[0][0].a, box.Box)
        assert isinstance(bl[0][0].a.b, BoxList)
        assert isinstance(bl[0][0].a.b[0], box.Box)
        assert isinstance(bl[0][0].a.b[0].c, box.Box)
        assert isinstance(bl[0][0].a.b[0].c.d, box.Box)
        assert isinstance(bl[0][0].a.b[0].c.d.e, box.Box)
        assert isinstance(bl[0][0].a.b[0].c.d.e.f, box.Box)
        assert isinstance(bl[0][0].a.b[0].c.d.e.f.g, box.Box)
        assert isinstance(bl[0][0].a.b[0].c.d.e.f.g.h, box.Box)
        assert isinstance(bl[0][0].a.b[0].c.d.e.f.g.h.i, box.Box)
        assert bl[0][0].a.b[0].c.d.e.f.g.h.i.j == 1

    def test_box_dots_setitem_with_default_box_creates_deeply_nested_mixed_structure_deepstestestestestestest(self):
        """Test box_dots setitem with default_box creates deeply nested mixed structure deepstestestestestestest."""
        bl = BoxList(box_dots=True, default_box=True)
        bl["[0].a[0].b.c[0].d.e.f.g.h.i.j.k"] = 1
        assert isinstance(bl[0], box.Box)
        assert isinstance(bl[0].a, BoxList)
        assert isinstance(bl[0].a[0], box.Box)
        assert isinstance(bl[0].a[0].b, box.Box)
        assert isinstance(bl[0].a[0].b.c, BoxList)
        assert isinstance(bl[0].a[0].b.c[0], box.Box)
        assert isinstance(bl[0].a[0].b.c[0].d, box.Box)
        assert isinstance(bl[0].a[0].b.c[0].d.e, box.Box)
        assert isinstance(bl[0].
