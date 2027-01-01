"""A validator is compiled once and used many times."""

import pytest

from jsonspec.validators import ValidationError, load
from jsonspec.validators import formats as formats_module


@pytest.mark.parametrize(
    "spec",
    [
        "http://json-schema.org/draft-03/schema#",
        "http://json-schema.org/draft-04/schema#",
    ],
)
def test_one_validation_leaves_nothing_for_the_next(spec):
    validator = load(
        {"properties": {"a": {"type": "integer"}, "b": {"default": 1}}}, spec=spec
    )
    with pytest.raises(ValidationError) as first:
        validator.validate({"a": "x"})
    # draft 4 fills defaults in; draft 3 never does
    filled = {"a": 1, "b": 1} if "draft-04" in spec else {"a": 1}
    assert validator.validate({"a": 1}) == filled
    with pytest.raises(ValidationError) as second:
        validator.validate({"a": "x"})
    assert dict(first.value.flatten()) == dict(second.value.flatten())
    assert validator.errors == []


def test_a_format_is_looked_up_once(monkeypatch):
    calls = []
    real = formats_module.load_entry_points

    def counted(**kwargs):
        calls.append(kwargs)
        return real(**kwargs)

    monkeypatch.setattr(formats_module, "load_entry_points", counted)
    validator = load({"items": {"format": "email"}})
    validator.validate(["a@b.c"] * 50)
    validator.validate(["a@b.c"] * 50)
    assert len(calls) <= 1
