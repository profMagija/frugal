import typing as t
import contextvars
import time
import dataclasses
import datetime

from .utils import DataclassInstance

form_context: contextvars.ContextVar[dict[int, dict[str, str]] | None] = (
    contextvars.ContextVar(
        "form_context",
        default=None,
    )
)


def _hydrate_form_data[T: DataclassInstance](data: dict[str, str], typ: type[T]) -> T:
    inst = typ.__new__(typ)

    for field in dataclasses.fields(typ):
        if field.name in data:
            value_str = data[field.name]
            field_type = field.type
            if field_type == int:
                value = int(value_str)
            elif field_type == float:
                value = float(value_str)
            elif field_type == bool:
                value = bool(value_str)
            elif field_type == str:
                value = value_str
            elif field_type == datetime.date:
                value = datetime.date.fromisoformat(value_str)
            elif field_type == datetime.datetime:
                value = datetime.datetime.fromisoformat(value_str)
            else:
                raise ValueError(f"Unsupported field type: {field_type}")
            setattr(inst, field.name, value)
        elif field.default is not dataclasses.MISSING:
            setattr(inst, field.name, field.default)
        elif field.default_factory is not dataclasses.MISSING:
            setattr(inst, field.name, field.default_factory())
        else:
            raise ValueError(f"Missing value for field '{field.name}'")

    return inst


class Form[T: DataclassInstance]:
    def __init__(self, typ: type[T]):
        assert dataclasses.is_dataclass(typ), "Form type must be a dataclass"

        self.form_id = _form_id()
        self.type = typ
        self._data: T = typ()

    def __getstate__(self) -> object:
        return {"form_id": self.form_id, "type": self.type}

    def __setstate__(self, state: t.Any):
        self.__dict__.update(state)
        ctx = form_context.get()
        if ctx is not None:
            form_data = ctx.get(self.form_id, {})
            self._data = _hydrate_form_data(form_data, self.type)
        else:
            raise RuntimeError("Form used outside of request context")

    @property
    def data(self) -> T:
        return self._data


_form_id_counter: int = time.time_ns()


@staticmethod
def _form_id() -> int:
    global _form_id_counter
    _form_id_counter += 1
    return _form_id_counter
