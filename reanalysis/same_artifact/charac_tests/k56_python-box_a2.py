import pytest
import copy
import json
from pathlib import Path
from box.box_list import BoxList
import box
import box.exceptions


class TestBoxListCharacterisation:
    """Characterisation tests for BoxList based on current implementation."""

    def test_basic_construction_with_list(self):
        """Test basic construction with a list of primitives."""
        bl = BoxList([1, 2, 3])
        assert list(bl) == [1, 2, 3]
        assert isinstance(bl, BoxList)
        assert isinstance(bl, list)

    def test_construction_with_dict_items_converts_to_box(self):
        """Test that dict items are converted to Box objects."""
        bl = BoxList([{"a": 1}, {"b": 2}])
        assert len(bl) == 2
        assert isinstance(bl[0], box.Box)
        assert isinstance(bl[1], box.Box)
        assert bl[0].a == 1
        assert bl[1].b == 2

    def test_construction_with_nested_lists_converts_to_boxlist(self):
        """Test that nested lists are converted to BoxList objects."""
        bl = BoxList([[1, 2], [3, 4]])
        assert len(bl) == 2
        assert isinstance(bl[0], BoxList)
        assert isinstance(bl[1], BoxList)
        assert list(bl[0]) == [1, 2]
        assert list(bl[1]) == [3, 4]

    def test_append_converts_dict_to_box(self):
        """Test that appending a dict converts it to Box."""
        bl = BoxList()
        bl.append({"key": "value"})
        assert len(bl) == 1
        assert isinstance(bl[0], box.Box)
        assert bl[0].key == "value"

    def test_append_converts_list_to_boxlist(self):
        """Test that appending a list converts it to BoxList."""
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
        assert isinstance(bl[2], int)
        assert bl[0].a == 1
        assert list(bl[1]) == [2, 3]
        assert bl[2] == 4

    def test_insert_converts_item(self):
        """Test that insert converts the item."""
        bl = BoxList([1, 2])
        bl.insert(1, {"x": 10})
        assert len(bl) == 3
        assert isinstance(bl[1], box.Box)
        assert bl[1].x == 10

    def test_box_options_passed_to_nested_structures(self):
        """Test that box_options are propagated to nested structures."""
        bl = BoxList([{"a": {"b": 1}}], box_class=box.Box)
        assert isinstance(bl[0], box.Box)
        assert isinstance(bl[0]["a"], box.Box)
        assert bl[0]["a"].b == 1

    def test_box_dots_indexing_with_list_position(self):
        """Test box_dots style indexing for list positions."""
        bl = BoxList([{"a": 1}, {"b": 2}], box_dots=True)
        assert bl["[0].a"] == 1
        assert bl["[1].b"] == 2

    def test_box_dots_setitem_with_list_position(self):
        """Test box_dots style setitem for list positions."""
        bl = BoxList([{"a": 1}, {"b": 2}], box_dots=True)
        bl["[0].a"] = 10
        assert bl[0].a == 10

    def test_box_dots_setitem_creates_nested_structure_when_default_box_true(self):
        """Test that box_dots setitem creates nested structure when default_box=True."""
        bl = BoxList([], box_dots=True, default_box=True)
        bl["[0].a.b"] = 1
        assert len(bl) == 1
        assert isinstance(bl[0], box.Box)
        assert isinstance(bl[0].a, box.Box)
        assert bl[0].a.b == 1

    def test_box_dots_delitem_with_list_position(self):
        """Test box_dots style delitem for list positions."""
        bl = BoxList([{"a": 1}, {"b": 2}], box_dots=True)
        del bl["[0].a"]
        assert "a" not in bl[0]

    def test_frozen_box_prevents_modification(self):
        """Test that frozen_box prevents modification methods."""
        bl = BoxList([1, 2, 3], frozen_box=True)
        with pytest.raises(box.exceptions.BoxError, match="BoxList is frozen"):
            bl.append(4)
        with pytest.raises(box.exceptions.BoxError, match="BoxList is frozen"):
            bl.extend([5])
        with pytest.raises(box.exceptions.BoxError, match="BoxList is frozen"):
            bl.pop()
        with pytest.raises(box.exceptions.BoxError, match="BoxList is frozen"):
            bl.remove(1)
        with pytest.raises(box.exceptions.BoxError, match="BoxList is frozen"):
            bl.insert(0, 0)
        with pytest.raises(box.exceptions.BoxError, match="BoxList is frozen"):
            bl[0] = 10
        with pytest.raises(box.exceptions.BoxError, match="BoxList is frozen"):
            del bl[0]

    def test_frozen_box_allows_read_operations(self):
        """Test that frozen_box still allows read operations."""
        bl = BoxList([1, 2, 3], frozen_box=True)
        assert bl[0] == 1
        assert len(bl) == 3
        assert list(bl) == [1, 2, 3]
        assert bl.to_list() == [1, 2, 3]

    def test_to_list_converts_nested_structures(self):
        """Test that to_list recursively converts nested structures."""
        bl = BoxList([{"a": 1}, [{"b": 2}]])
        result = bl.to_list()
        assert isinstance(result, list)
        assert isinstance(result[0], dict)
        assert isinstance(result[1], list)
        assert isinstance(result[1][0], dict)
        assert result == [{"a": 1}, [{"b": 2}]]

    def test_to_list_handles_self_reference(self):
        """Test that to_list handles self-reference without infinite recursion."""
        bl = BoxList()
        bl.append(bl)
        result = bl.to_list()
        assert len(result) == 1
        assert result[0] is result

    def test_hash_frozen_box(self):
        """Test that frozen BoxList is hashable."""
        bl = BoxList([1, 2, 3], frozen_box=True)
        # Should not raise
        h = hash(bl)
        assert isinstance(h, int)

    def test_hash_unfrozen_box_raises(self):
        """Test that unfrozen BoxList is not hashable."""
        bl = BoxList([1, 2, 3])
        with pytest.raises(box.exceptions.BoxTypeError):
            hash(bl)

    def test_copy_creates_new_boxlist(self):
        """Test that copy creates a new BoxList."""
        bl = BoxList([{"a": 1}])
        bl_copy = copy.copy(bl)
        assert isinstance(bl_copy, BoxList)
        assert bl_copy is not bl
        assert bl_copy[0] is not bl[0]  # Box objects are shared (shallow copy)

    def test_deepcopy_creates_independent_copy(self):
        """Test that deepcopy creates an independent copy."""
        bl = BoxList([{"a": 1}])
        bl_deepcopy = copy.deepcopy(bl)
        assert isinstance(bl_deepcopy, BoxList)
        assert bl_deepcopy is not bl
        assert bl_deepcopy[0] is not bl[0]  # Box objects are also copied

    def test_repr_and_str_show_to_list(self):
        """Test that repr and str show the to_list representation."""
        bl = BoxList([{"a": 1}, [2, 3]])
        repr_str = repr(bl)
        str_str = str(bl)
        assert repr_str.startswith("BoxList(")
        assert str_str.startswith("[")
        # Check that the representation matches to_list
        assert repr_str == f"BoxList({bl.to_list()})"
        assert str_str == str(bl.to_list())

    def test_getitem_tuple_indexing(self):
        """Test tuple indexing for nested access."""
        bl = BoxList([[{"a": 1}]], box_dots=True)
        result = bl[0, 0, "a"]
        assert result == 1

    def test_getitem_tuple_indexing_on_non_list_raises(self):
        """Test that tuple indexing on non-list raises BoxTypeError."""
        bl = BoxList([1, 2, 3], box_dots=True)
        with pytest.raises(box.exceptions.BoxTypeError):
            bl[0, 0]

    def test_to_json_serializes_correctly(self):
        """Test that to_json serializes BoxList correctly."""
        bl = BoxList([{"a": 1}, [2, 3]])
        json_str = bl.to_json()
        expected = json.dumps(bl.to_list())
        assert json_str == expected

    def test_from_json_deserializes_list(self):
        """Test that from_json deserializes a JSON list."""
        json_str = '[{"a": 1}, [2, 3]]'
        bl = BoxList.from_json(json_str)
        assert isinstance(bl, BoxList)
        assert len(bl) == 2
        assert isinstance(bl[0], box.Box)
        assert isinstance(bl[1], BoxList)
        assert bl[0].a == 1
        assert list(bl[1]) == [2, 3]

    def test_from_json_with_dict_raises(self):
        """Test that from_json with dict JSON raises BoxError."""
        json_str = '{"a": 1}'
        with pytest.raises(box.exceptions.BoxError, match="json data not returned as a list"):
            BoxList.from_json(json_str)

    def test_to_csv_serializes_list_of_dicts(self):
        """Test that to_csv works for list of dicts."""
        bl = BoxList([{"a": 1, "b": 2}, {"a": 3, "b": 4}])
        csv_str = bl.to_csv()
        assert "a,b" in csv_str
        assert "1,2" in csv_str
        assert "3,4" in csv_str

    def test_from_csv_deserializes_list(self):
        """Test that from_csv deserializes CSV data."""
        csv_str = "a,b\n1,2\n3,4"
        bl = BoxList.from_csv(csv_str)
        assert isinstance(bl, BoxList)
        assert len(bl) == 2
        assert isinstance(bl[0], box.Box)
        # CSV values are strings
        assert bl[0].a == "1"
        assert bl[0].b == "2"

    def test_box_intact_types_preserves_types(self):
        """Test that box_intact_types preserves specified types."""
        class MyInt(int):
            pass
        
        bl = BoxList([MyInt(1), {"a": 2}], box_intact_types=(MyInt,))
        assert isinstance(bl[0], MyInt)
        assert isinstance(bl[1], box.Box)

    def test_box_org_ref_handling(self):
        """Test that box_org_ref is handled correctly during construction."""
        original_list = [1, 2, 3]
        bl = BoxList(original_list)
        # box_org_ref should be set to original_list during init but then reset to None
        assert bl.box_org_ref is None

    def test_boxlist_in_boxlist_preserves_identity(self):
        """Test that a BoxList appended to itself preserves identity."""
        bl = BoxList()
        bl.append(bl)
        assert bl[0] is bl

    def test_boxlist_update_options_on_nested_boxlist(self):
        """Test that box_options are updated on nested BoxLists."""
        bl1 = BoxList([1, 2])
        bl2 = BoxList([bl1], box_class=box.Box)
        # bl1's box_options should be updated to match bl2's
        assert bl1.box_options == bl2.box_options

    def test_boxlist_update_options_on_nested_box(self):
        """Test that box_options are updated on nested Boxes."""
        bl = BoxList([{"a": 1}], box_class=box.Box)
        # The Box should have updated box_options including internal fields
        assert "box_class" in bl[0]._box_config
        assert bl[0]._box_config["box_class"] is box.Box

    def test_boxlist_box_dots_setitem_creates_boxlist_when_key_starts_with_bracket(self):
        """Test that box_dots setitem creates BoxList when next key is list position."""
        bl = BoxList([], box_dots=True, default_box=True)
        bl["[0]"] = [1, 2]
        # The value [1, 2] is converted to BoxList during assignment
        assert isinstance(bl[0], BoxList)
        assert list(bl[0]) == [1, 2]

    def test_boxlist_box_dots_setitem_creates_box_when_key_does_not_start_with_bracket(self):
        """Test that box_dots setitem creates Box when next key is dict key."""
        bl = BoxList([], box_dots=True, default_box=True)
        bl["[0].a"] = 1
        assert isinstance(bl[0], box.Box)
        assert bl[0].a == 1

    def test_boxlist_to_json_multiline(self, tmp_path):
        """Test multiline JSON output."""
        bl = BoxList([{"a": 1}, {"b": 2}])
        filename = tmp_path / "test.json"
        bl.to_json(filename, multiline=True)
        lines = filename.read_text().strip().split("\n")
        assert len(lines) == 2
        assert json.loads(lines[0]) == {"a": 1}
        assert json.loads(lines[1]) == {"b": 2}

    def test_boxlist_to_yaml_unavailable_raises(self, monkeypatch):
        """Test that to_yaml raises when yaml is unavailable."""
        import box.box_list as box_list_module
        original = box_list_module.yaml_available
        box_list_module.yaml_available = False
        try:
            bl = BoxList([1, 2])
            with pytest.raises(box.exceptions.BoxError, match="yaml is unavailable"):
                bl.to_yaml()
        finally:
            box_list_module.yaml_available = original

    def test_boxlist_from_yaml_unavailable_raises(self, monkeypatch):
        """Test that from_yaml raises when yaml is unavailable."""
        import box.box_list as box_list_module
        original = box_list_module.yaml_available
        box_list_module.yaml_available = False
        try:
            with pytest.raises(box.exceptions.BoxError, match="yaml is unavailable"):
                BoxList.from_yaml("[]")
        finally:
            box_list_module.yaml_available = original

    def test_boxlist_to_toml_unavailable_raises(self, monkeypatch):
        """Test that to_toml raises when toml is unavailable."""
        import box.box_list as box_list_module
        original = box_list_module.toml_read_library
        box_list_module.toml_read_library = None
        try:
            bl = BoxList([1, 2])
            with pytest.raises(box.exceptions.BoxError, match="toml is unavailable"):
                bl.to_toml()
        finally:
            box_list_module.toml_read_library = original

    def test_boxlist_from_toml_unavailable_raises(self, monkeypatch):
        """Test that from_toml raises when toml is unavailable."""
        import box.box_list as box_list_module
        original = box_list_module.toml_read_library
        box_list_module.toml_read_library = None
        try:
            with pytest.raises(box.exceptions.BoxError, match="toml is unavailable"):
                BoxList.from_toml('[{"a": 1}]')
        finally:
            box_list_module.toml_read_library = original

    def test_boxlist_to_msgpack_unavailable_raises(self, monkeypatch):
        """Test that to_msgpack raises when msgpack is unavailable."""
        import box.box_list as box_list_module
        original = box_list_module.msgpack_available
        box_list_module.msgpack_available = False
        try:
            bl = BoxList([1, 2])
            with pytest.raises(box.exceptions.BoxError, match="msgpack is unavailable"):
                bl.to_msgpack()
        finally:
            box_list_module.msgpack_available = original

    def test_boxlist_from_msgpack_unavailable_raises(self, monkeypatch):
        """Test that from_msgpack raises when msgpack is unavailable."""
        import box.box_list as box_list_module
        original = box_list_module.msgpack_available
        box_list_module.msgpack_available = False
        try:
            with pytest.raises(box.exceptions.BoxError, match="msgpack is unavailable"):
                BoxList.from_msgpack(b'')
        finally:
            box_list_module.msgpack_available = original

    def test_boxlist_to_toon_unavailable_raises(self, monkeypatch):
        """Test that to_toon raises when toon is unavailable."""
        import box.box_list as box_list_module
        original = box_list_module.toon_available
        box_list_module.toon_available = False
        try:
            bl = BoxList([1, 2])
            with pytest.raises(box.exceptions.BoxError, match="toon is unavailable"):
                bl.to_toon()
        finally:
            box_list_module.toon_available = original

    def test_boxlist_from_toon_unavailable_raises(self, monkeypatch):
        """Test that from_toon raises when toon is unavailable."""
        import box.box_list as box_list_module
        original = box_list_module.toon_available
        box_list_module.toon_available = False
        try:
            with pytest.raises(box.exceptions.BoxError, match="toon is unavailable"):
                BoxList.from_toon('')
        finally:
            box_list_module.toon_available = original

    def test_boxlist_empty_construction(self):
        """Test empty BoxList construction."""
        bl = BoxList()
        assert len(bl) == 0
        assert isinstance(bl, BoxList)

    def test_boxlist_with_custom_box_class(self):
        """Test BoxList with custom box_class."""
        class CustomBox(box.Box):
            pass
        
        bl = BoxList([{"a": 1}], box_class=CustomBox)
        assert isinstance(bl[0], CustomBox)
        assert bl[0].a == 1

    def test_boxlist_dotted_helper_lists_keys(self):
        """Test _dotted_helper method for listing keys."""
        bl = BoxList([{"a": 1}, [{"b": 2}]], box_dots=True)
        keys = bl._dotted_helper()
        assert "[0].a" in keys
        assert "[1][0].b" in keys

    def test_boxlist_to_list_preserves_boxlist_structure(self):
        """Test that to_list preserves BoxList structure."""
        bl = BoxList([[1, 2], [3, 4]])
        result = bl.to_list()
        assert isinstance(result[0], list)
        assert isinstance(result[1], list)
        assert result == [[1, 2], [3, 4]]

    def test_boxlist_setitem_with_tuple_indexing(self):
        """Test setitem with tuple indexing."""
        bl = BoxList([[{"a": 1}]], box_dots=True)
        bl[0, 0, "a"] = 10
        assert bl[0][0].a == 10

    def test_boxlist_delitem_with_tuple_indexing(self):
        """Test delitem with tuple indexing."""
        bl = BoxList([[{"a": 1}]], box_dots=True)
        del bl[0, 0, "a"]
        assert "a" not in bl[0][0]

    def test_boxlist_box_dots_setitem_out_of_range_creates_slots(self):
        """Test box_dots setitem creates slots when out of range."""
        bl = BoxList([], box_dots=True, default_box=True)
        bl["[2].a"] = 1
        assert len(bl) == 3
        assert bl[2].a == 1
        assert bl[0] is None
        assert bl[1] is None

    def test_boxlist_box_dots_setitem_out_of_range_without_default_box_raises(self):
        """Test box_dots setitem without default_box raises IndexError."""
        bl = BoxList([], box_dots=True)
        with pytest.raises(IndexError):
            bl["[2].a"] = 1
