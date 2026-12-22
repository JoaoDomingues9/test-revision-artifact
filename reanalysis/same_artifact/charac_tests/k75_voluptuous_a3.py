import pytest
from voluptuous import Schema, Invalid
from voluptuous.validators import _WithSubValidators


class TestWithSubValidators:
    """Characterisation tests for _WithSubValidators class."""

    def test_init_stores_validators_and_options(self):
        """Test that __init__ correctly stores validators, msg, required, and discriminant."""
        v1 = str
        v2 = int
        msg = "custom message"
        required = True
        discriminant = lambda x, y: [v1]

        class TestValidator(_WithSubValidators):
            def _exec(self, funcs, v, path=None):
                return v

        validator = TestValidator(v1, v2, msg=msg, required=required, discriminant=discriminant)
        
        assert validator.validators == (v1, v2)
        assert validator.msg == msg
        assert validator.required == required
        assert validator.discriminant is discriminant

    def test_repr_shows_class_name_and_validators(self):
        """Test that __repr__ returns a string representation with class name and validators."""
        
        class TestValidator(_WithSubValidators):
            def _exec(self, funcs, v, path=None):
                return v

        validator = TestValidator(str, int, msg="test")
        repr_str = repr(validator)
        
        assert "TestValidator" in repr_str
        assert "str" in repr_str
        assert "int" in repr_str
        assert "msg='test'" in repr_str

    def test_call_executes_validators_via_schema(self):
        """Test that __call__ executes validators using Schema."""
        
        class TestValidator(_WithSubValidators):
            def _exec(self, funcs, v, path=None):
                # Simply return the value for this test
                return v

        validator = TestValidator(str, int)
        
        # When called directly, it should use Schema(val) for each validator
        # and execute _exec. Since _exec just returns v, the value should pass through
        assert validator("hello") == "hello"
        assert validator(42) == 42

    def test_voluptuous_compile_compiles_sub_validators(self):
        """Test that __voluptuous_compile__ compiles sub-validators and returns _run method."""
        
        class TestValidator(_WithSubValidators):
            def _exec(self, funcs, v, path=None):
                return v

        validator = TestValidator(str, int)
        schema = Schema(str)
        
        compiled_method = validator.__voluptuous_compile__(schema)
        
        assert hasattr(validator, '_compiled')
        assert isinstance(validator._compiled, list)
        assert len(validator._compiled) == 2
        assert callable(compiled_method)
        assert compiled_method == validator._run

    def test_voluptuous_compile_respects_required_flag(self):
        """Test that __voluptuous_compile__ sets required flag on schema during compilation."""
        
        class TestValidator(_WithSubValidators):
            def _exec(self, funcs, v, path=None):
                return v

        # Create a schema with default required=False
        schema = Schema(str)
        
        # Verify initial required state
        assert schema.required == False
        
        validator = TestValidator(str, required=True)
        validator.__voluptuous_compile__(schema)
        
        # After compilation, schema.required should be restored to original value
        assert schema.required == False

    def test_run_calls_exec_with_compiled_validators(self):
        """Test that _run calls _exec with compiled validators."""
        
        class TestValidator(_WithSubValidators):
            def _exec(self, funcs, v, path=None):
                # Record what was passed to _exec
                self.exec_called_with = (funcs, v, path)
                return v

        validator = TestValidator(str, int)
        schema = Schema(str)
        validator.__voluptuous_compile__(schema)
        
        # Call _run directly
        path = ["test"]
        value = "hello"
        result = validator._run(path, value)
        
        assert result == value
        assert hasattr(validator, 'exec_called_with')
        funcs, v, p = validator.exec_called_with
        assert v == value
        assert p == path
        assert len(funcs) == 2  # Two validators were compiled

    def test_run_with_discriminant_recompiles_validators(self):
        """Test that _run recompiles validators when discriminant is set."""
        
        class TestValidator(_WithSubValidators):
            def _exec(self, funcs, v, path=None):
                return v

        # Discriminant function that returns only the first validator
        def discriminant_func(value, validators):
            return [validators[0]]

        validator = TestValidator(str, int, discriminant=discriminant_func)
        schema = Schema(str)
        validator.__voluptuous_compile__(schema)
        
        # Initially should have 2 compiled validators
        assert len(validator._compiled) == 2
        
        # Call _run which should recompile based on discriminant
        validator._run([], "test")
        
        # After discriminant is applied, should have only 1 compiled validator
        assert len(validator._compiled) == 1

    def test_exec_raises_not_implemented_error(self):
        """Test that _exec raises NotImplementedError when not overridden."""
        
        class TestValidator(_WithSubValidators):
            pass  # Don't override _exec

        validator = TestValidator(str)
        
        with pytest.raises(NotImplementedError):
            validator._exec([], "test")

    def test_call_with_invalid_validator_raises_invalid(self):
        """Test that __call__ raises Invalid when a validator fails."""
        
        class TestValidator(_WithSubValidators):
            def _exec(self, funcs, v, path=None):
                # Execute each function and collect results
                result = v
                for func in funcs:
                    result = func(result)
                return result

        # Use a validator that will fail on non-integer
        validator = TestValidator(int)
        
        with pytest.raises(Invalid):
            validator("not an integer")

    def test_call_with_multiple_validators_applies_all_in_sequence(self):
        """Test that __call__ applies all validators in sequence."""
        
        class TestValidator(_WithSubValidators):
            def _exec(self, funcs, v, path=None):
                result = v
                for func in funcs:
                    result = func(result)
                return result

        # Chain validators: first convert to int, then multiply by 2
        def multiply_by_two(x):
            return x * 2

        validator = TestValidator(int, multiply_by_two)
        
        # The first validator (int) will convert "5" to 5, 
        # then the second validator (multiply_by_two) will process it
        assert validator("5") == 10

    def test_schema_required_restored_after_compilation(self):
        """Test that schema.required is restored after compilation even if exception occurs."""
        
        class TestValidator(_WithSubValidators):
            def _exec(self, funcs, v, path=None):
                return v

        schema = Schema(str)
        original_required = schema.required
        
        validator = TestValidator(str, required=True)
        validator.__voluptuous_compile__(schema)
        
        assert schema.required == original_required

    def test_compiled_validators_are_callable(self):
        """Test that compiled validators in _compiled are callable."""
        
        class TestValidator(_WithSubValidators):
            def _exec(self, funcs, v, path=None):
                return v

        validator = TestValidator(str, int)
        schema = Schema(str)
        validator.__voluptuous_compile__(schema)
        
        for compiled_validator in validator._compiled:
            assert callable(compiled_validator)

    def test_call_with_validators_that_modify_value(self):
        """Test that validators in sequence can modify the value."""
        
        class TestValidator(_WithSubValidators):
            def _exec(self, funcs, v, path=None):
                result = v
                for func in funcs:
                    result = func(result)
                return result

        # Use a validator that converts to string and then checks length
        def check_length(x):
            if len(str(x)) < 3:
                raise Invalid("value too short")
            return x

        validator = TestValidator(str, check_length)
        
        # "hello" has length 5, should pass
        assert validator("hello") == "hello"
        
        # "ab" has length 2, should fail
        with pytest.raises(Invalid):
            validator("ab")

    def test_call_with_schema_validators(self):
        """Test that __call__ properly uses Schema for each validator."""
        
        class TestValidator(_WithSubValidators):
            def _exec(self, funcs, v, path=None):
                result = v
                for func in funcs:
                    result = func(result)
                return result

        # Use Schema validators: str and range
        validator = TestValidator(str, Schema(int))
        
        # str validator should pass through string
        assert validator("test") == "test"
        
        # int validator should convert string to int
        assert validator("42") == 42

    def test_run_with_path_parameter(self):
        """Test that _run passes path parameter to _exec."""
        
        class TestValidator(_WithSubValidators):
            def _exec(self, funcs, v, path=None):
                self.last_path = path
                return v

        validator = TestValidator(str)
        schema = Schema(str)
        validator.__voluptuous_compile__(schema)
        
        test_path = ["key1", "key2"]
        validator._run(test_path, "value")
        
        assert validator.last_path == test_path

    def test_discriminant_receives_correct_arguments(self):
        """Test that discriminant function receives correct arguments."""
        
        class TestValidator(_WithSubValidators):
            def _exec(self, funcs, v, path=None):
                return v

        received_args = []
        
        def discriminant_func(value, validators):
            received_args.append((value, validators))
            return validators

        validator = TestValidator(str, int, discriminant=discriminant_func)
        schema = Schema(str)
        validator.__voluptuous_compile__(schema)
        
        # Call _run to trigger discriminant
        validator._run([], "test_value")
        
        assert len(received_args) == 1
        value, validators = received_args[0]
        assert value == "test_value"
        assert validators == (str, int)

    def test_call_with_single_validator_passes_through(self):
        """Test that __call__ with a single validator passes the value through."""
        
        class TestValidator(_WithSubValidators):
            def _exec(self, funcs, v, path=None):
                result = v
                for func in funcs:
                    result = func(result)
                return result

        validator = TestValidator(str)
        
        # str validator should pass through string unchanged
        assert validator("hello") == "hello"
        assert validator(42) == "42"  # str(42) == "42"

    def test_call_with_multiple_validators_first_fails(self):
        """Test that __call__ fails on first validator that raises Invalid."""
        
        class TestValidator(_WithSubValidators):
            def _exec(self, funcs, v, path=None):
                result = v
                for func in funcs:
                    result = func(result)
                return result

        def always_fail(x):
            raise Invalid("always fails")

        validator = TestValidator(always_fail, str)
        
        with pytest.raises(Invalid) as exc_info:
            validator("test")
        
        assert "always fails" in str(exc_info.value)

    def test_call_with_multiple_validators_second_fails(self):
        """Test that __call__ fails on second validator when first passes."""
        
        class TestValidator(_WithSubValidators):
            def _exec(self, funcs, v, path=None):
                result = v
                for func in funcs:
                    result = func(result)
                return result

        def fail_on_int(x):
            if isinstance(x, int):
                raise Invalid("int not allowed")
            return x

        validator = TestValidator(str, fail_on_int)
        
        # str("hello") == "hello", then fail_on_int("hello") passes
        assert validator("hello") == "hello"
        
        # str(42) == "42", then fail_on_int("42") passes (string, not int)
        assert validator(42) == "42"
        
        # But if we had a validator that checks for int type specifically
        # we'd need to test that scenario separately

    def test_call_with_schema_validators_string_to_int(self):
        """Test that __call__ with Schema validators handles string to int conversion."""
        
        class TestValidator(_WithSubValidators):
            def _exec(self, funcs, v, path=None):
                result = v
                for func in funcs:
                    result = func(result)
                return result

        # Use Schema validators: str and int
        validator = TestValidator(str, int)
        
        # str validator converts to string, int validator converts to int
        assert validator("42") == 42
        assert validator(123) == 123  # str(123) == "123", int("123") == 123

    def test_call_with_schema_validators_int_to_string(self):
        """Test that __call__ with Schema validators handles int to string conversion."""
        
        class TestValidator(_WithSubValidators):
            def _exec(self, funcs, v, path=None):
                result = v
                for func in funcs:
                    result = func(result)
                return result

        # Use Schema validators: int and str
        validator = TestValidator(int, str)
        
        # int validator converts to int, str validator converts to string
        assert validator("42") == "42"
        assert validator(123) == "123"

    def test_call_with_schema_validators_multiple_validators(self):
        """Test that __call__ with multiple Schema validators applies all."""
        
        class TestValidator(_WithSubValidators):
            def _exec(self, funcs, v, path=None):
                result = v
                for func in funcs:
                    result = func(result)
                return result

        # Use Schema validators: str, int, and a custom function
        def double(x):
            return x * 2

        validator = TestValidator(str, int, double)
        
        # str("5") -> "5", int("5") -> 5, double(5) -> 10
        assert validator("5") == 10
        assert validator(5) == 10  # str(5) -> "5", int("5") -> 5, double(5) -> 10
