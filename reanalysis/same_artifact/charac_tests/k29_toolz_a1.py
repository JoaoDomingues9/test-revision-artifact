import pytest
from toolz.functoolz import InstanceProperty


class TestInstanceProperty:
    """Characterisation tests for InstanceProperty class."""

    def test_basic_usage_as_instance_property(self):
        """Test that InstanceProperty works as a typical property for instances."""
        class MyClass:
            def __init__(self):
                self._value = 42

            @InstanceProperty
            def value(self):
                return self._value

        obj = MyClass()
        assert obj.value == 42

    def test_instance_property_with_setter(self):
        """Test InstanceProperty with a setter method."""
        class MyClass:
            def __init__(self):
                self._value = 10

            @InstanceProperty
            def value(self):
                return self._value

            @value.setter
            def value(self, val):
                self._value = val

        obj = MyClass()
        assert obj.value == 10
        obj.value = 20
        assert obj.value == 20

    def test_instance_property_with_deleter(self):
        """Test InstanceProperty with a deleter method."""
        class MyClass:
            def __init__(self):
                self._value = 100

            @InstanceProperty
            def value(self):
                return self._value

            @value.deleter
            def value(self):
                del self._value

        obj = MyClass()
        assert obj.value == 100
        del obj.value
        with pytest.raises(AttributeError):
            _ = obj.value

    def test_instance_property_as_class_attribute_returns_classval(self):
        """Test that InstanceProperty returns classval when accessed as class attribute."""
        class MyClass:
            @InstanceProperty(classval="class_value")
            def prop(self):
                return "instance_value"

        # Access as class attribute
        assert MyClass.prop == "class_value"

        # Access as instance attribute
        obj = MyClass()
        assert obj.prop == "instance_value"

    def test_instance_property_default_classval_is_none(self):
        """Test that InstanceProperty returns None as classval when not specified."""
        class MyClass:
            @InstanceProperty
            def prop(self):
                return "instance_value"

        # Access as class attribute should return None (default classval)
        assert MyClass.prop is None

    def test_instance_property_with_custom_classval(self):
        """Test InstanceProperty with various classval types."""
        class MyClass:
            @InstanceProperty(classval=42)
            def int_prop(self):
                return "instance"

            @InstanceProperty(classval=[1, 2, 3])
            def list_prop(self):
                return ["a", "b"]

            @InstanceProperty(classval={"key": "value"})
            def dict_prop(self):
                return {"instance_key": "instance_value"}

        # Class attribute access
        assert MyClass.int_prop == 42
        assert MyClass.list_prop == [1, 2, 3]
        assert MyClass.dict_prop == {"key": "value"}

        # Instance attribute access
        obj = MyClass()
        assert obj.int_prop == "instance"
        assert obj.list_prop == ["a", "b"]
        assert obj.dict_prop == {"instance_key": "instance_value"}

    def test_instance_property_with_docstring(self):
        """Test that InstanceProperty preserves docstring."""
        class MyClass:
            @InstanceProperty(classval="class_doc")
            def prop(self):
                """Instance docstring"""
                return "value"

        # Check class attribute docstring
        assert MyClass.prop.__doc__ == "Instance docstring"

    def test_instance_property_with_fget_fset_fdel_params(self):
        """Test InstanceProperty with explicit fget, fset, fdel parameters."""
        def getter(obj):
            return obj._value

        def setter(obj, val):
            obj._value = val

        def deleter(obj):
            del obj._value

        prop = InstanceProperty(
            fget=getter,
            fset=setter,
            fdel=deleter,
            classval="class_default"
        )

        class MyClass:
            prop = prop

            def __init__(self):
                self._value = "initial"

        # Class attribute access
        assert MyClass.prop == "class_default"

        # Instance attribute access
        obj = MyClass()
        assert obj.prop == "initial"
        obj.prop = "updated"
        assert obj.prop == "updated"
        del obj.prop
        with pytest.raises(AttributeError):
            _ = obj.prop

    def test_instance_property_reduce_method(self):
        """Test __reduce__ method for pickling support."""
        def getter(obj):
            return "value"

        prop = InstanceProperty(
            fget=getter,
            fset=None,
            fdel=None,
            doc="test doc",
            classval="class_val"
        )

        # Test __reduce__ returns expected tuple
        reduced = prop.__reduce__()
        assert len(reduced) == 2
        assert reduced[0] is InstanceProperty
        assert reduced[1] == (getter, None, None, "test doc", "class_val")

    def test_instance_property_with_no_getter_raises_attribute_error(self):
        """Test that accessing property without getter raises AttributeError."""
        class MyClass:
            @InstanceProperty
            def prop(self):
                pass

            # Override to make it not callable
            prop = property()

        # Actually, let's test with a property that has no getter
        prop = InstanceProperty(classval="class_val")
        # This should fail when trying to get value from instance
        class MyClass:
            prop = prop

        obj = MyClass()
        with pytest.raises(AttributeError):
            _ = obj.prop

    def test_instance_property_inheritance(self):
        """Test InstanceProperty behavior with class inheritance."""
        class BaseClass:
            @InstanceProperty(classval="base_classval")
            def prop(self):
                return "base_instance"

        class DerivedClass(BaseClass):
            @InstanceProperty(classval="derived_classval")
            def prop(self):
                return "derived_instance"

        # Base class access
        assert BaseClass.prop == "base_classval"
        base_obj = BaseClass()
        assert base_obj.prop == "base_instance"

        # Derived class access
        assert DerivedClass.prop == "derived_classval"
        derived_obj = DerivedClass()
        assert derived_obj.prop == "derived_instance"

    def test_instance_property_multiple_instances(self):
        """Test that InstanceProperty works correctly across multiple instances."""
        class MyClass:
            @InstanceProperty
            def prop(self):
                return id(self)

        obj1 = MyClass()
        obj2 = MyClass()

        # Each instance should have its own value
        assert obj1.prop != obj2.prop
        assert obj1.prop == id(obj1)
        assert obj2.prop == id(obj2)

    def test_instance_property_with_none_classval(self):
        """Test InstanceProperty with explicit None classval."""
        class MyClass:
            @InstanceProperty(classval=None)
            def prop(self):
                return "instance_value"

        # Class attribute access should return None
        assert MyClass.prop is None

        # Instance attribute access should return instance value
        obj = MyClass()
        assert obj.prop == "instance_value"

    def test_instance_property_exception_handling(self):
        """Test that exceptions in getter are properly propagated."""
        class MyClass:
            @InstanceProperty
            def prop(self):
                raise ValueError("Test error")

        obj = MyClass()
        with pytest.raises(ValueError, match="Test error"):
            _ = obj.prop

    def test_instance_property_with_staticmethod_like_behavior(self):
        """Test InstanceProperty behavior when used in a way that mimics staticmethod."""
        class MyClass:
            counter = 0

            @InstanceProperty
            def counter_prop(self):
                MyClass.counter += 1
                return MyClass.counter

        obj1 = MyClass()
        obj2 = MyClass()

        # Access via instances
        assert obj1.counter_prop == 1
        assert obj2.counter_prop == 2

        # Access via class (should return classval)
        assert MyClass.counter_prop is None  # default classval

    def test_instance_property_with_property_inheritance_chain(self):
        """Test InstanceProperty in a more complex inheritance scenario."""
        class A:
            @InstanceProperty(classval="A_class")
            def prop(self):
                return "A_instance"

        class B(A):
            @InstanceProperty(classval="B_class")
            def prop(self):
                return "B_instance"

        class C(B):
            pass

        # Class attribute access
        assert A.prop == "A_class"
        assert B.prop == "B_class"
        assert C.prop == "B_class"  # Inherits B's property

        # Instance access
        a_obj = A()
        b_obj = B()
        c_obj = C()

        assert a_obj.prop == "A_instance"
        assert b_obj.prop == "B_instance"
        assert c_obj.prop == "B_instance"
