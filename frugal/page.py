import datetime
import typing as t
import json

from frugal import utils
from frugal.app import Controller
from frugal.form import Form
from frugal.utils import DataclassInstance

import dataclasses

_SCRIPT_PREFIX = "<img src='data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7' onload='"
_SCRIPT_SUFFIX = "' style='display:none;'/>"


type ControllerLike = Controller | type[Controller]


class RenderContext:
    def __init__(self, main_controller: Controller):
        self.controllers: list[ControllerLike] = []
        self.redirect: tuple[int, bool] | None = None
        self.main_controller = main_controller
        self.parts: list[str] = []

    def write(self, s: t.Any) -> None:
        if isinstance(s, Renderable):
            s.render_on(self)
        else:
            self.parts.append(str(s))

    def add_controller(self, controller: ControllerLike) -> int:
        if controller not in self.controllers:
            self.controllers.append(controller)

        return self.controllers.index(controller)

    def result(self) -> str:
        return "".join(
            [
                _SCRIPT_PREFIX,
                *self._get_scripts(),
                _SCRIPT_SUFFIX,
                *self.parts,
            ]
        )

    def _get_scripts(self) -> list[str]:
        result = ["window.__controllers=[];"]
        for idx, controller in enumerate(self.controllers):
            if isinstance(controller, Controller):
                result.append(
                    f"window.__controllers[{idx}]={json.dumps(utils.s_encode(controller))};"
                )
            else:
                result.append(
                    f"window.__controllers[{idx}]={json.dumps('~' + controller.__qualname__)};"
                )

        current_route = self.main_controller.get_current_route()

        if current_route is not None:
            result.append(f"__setCurrentRoute({json.dumps(current_route)});")

        result.append(f"__setTitle({json.dumps(self.main_controller.title)});")

        if self.redirect is not None:
            redirect_idx, is_main = self.redirect
            result.append(
                f"__handleButtonClick({json.dumps(redirect_idx)}, null, [], {json.dumps(is_main)});"
            )

        return result


class Renderable:
    @staticmethod
    def render(r: t.Any, controller: Controller) -> str:
        context = RenderContext(controller)
        context.write(r)
        return context.result()

    def render_on(self, context: RenderContext) -> None:
        raise NotImplementedError


class Stack(Renderable):
    def __init__(self, *children: t.Any) -> None:
        self.parts = children

    def render_on(self, context: RenderContext) -> None:
        for part in self.parts:
            context.write(part)


def _to_controller_and_action(
    target: t.Callable[..., t.Any] | tuple[ControllerLike, str | None] | ControllerLike,
) -> tuple[ControllerLike, str | None]:
    if callable(target):
        if hasattr(target, "__self__") and isinstance(target.__self__, Controller):  # type: ignore[attr-defined]
            return target.__self__, target.__name__  # type: ignore[attr-defined]
        else:
            raise ValueError(
                "Callable target must be a method of a Controller instance"
            )
    elif isinstance(target, tuple):
        controller, action = target
        return controller, action
    elif isinstance(target, Controller) or issubclass(target, Controller):  # type: ignore[arg-type]
        return target, None
    else:
        raise ValueError("Invalid target for Button action", target)


class Button(Renderable):
    def __init__(
        self,
        label: str,
        target: t.Callable[..., t.Any] | tuple[ControllerLike, str] | ControllerLike,
        *args: t.Any,
    ):
        self.controller, self.action = _to_controller_and_action(target)
        self.label = label
        self.args = args

    def render_on(self, context: RenderContext) -> None:
        controller_idx = context.add_controller(self.controller)
        same_controller = context.main_controller is self.controller
        context.write(
            f"<button onclick='__handleButtonClick({controller_idx}, {json.dumps(self.action)}, {json.dumps(self.args)}, {json.dumps(same_controller)})'>{self.label}</button>"
        )


class Input[T: DataclassInstance](Renderable):
    def __init__(self, form: Form[T], name: str, label: str = ""):
        self._form = form
        self.name = name
        self.label = label

        for field in dataclasses.fields(self._form.type):
            if field.name == self.name:
                self._field = field
                break
        else:
            raise ValueError(f"Field '{self.name}' not found in form data type")

    def render_on(self, context: RenderContext) -> None:
        typ = self._field.type
        value = getattr(self._form.data, self.name, "")
        field_id = f"{self._form.form_id}:{self.name}"

        if typ in (int, float, str, datetime.datetime, datetime.date):
            input_type = {
                int: "number",
                float: "number",
                str: "text",
                datetime.date: "date",
                datetime.datetime: "datetime-local",
            }[typ]
            context.write(
                f"<div class='input-field'>"
                f"<label for='{field_id}'>{self.label}</label>"
                f"<input type='{input_type}' value='{value}' data-fv='{field_id}' id='{field_id}'/>"
                f"</div>"
            )
        elif typ is bool:
            checked_attr = "checked" if value else ""
            context.write(
                f"<div class='input-field'>"
                f"<label for='{field_id}'>{self.label}</label>"
                f"<input type='checkbox' {checked_attr} data-fv='{field_id}' id='{field_id}'/>"
                f"</div>"
            )
        else:
            raise ValueError(f"Unsupported input field type: {typ}")


class Table(Renderable):
    def __init__(self, rows: list[list[t.Any]]):
        self.rows = rows

    @staticmethod
    def dicts(rows: t.Iterable[dict[str, t.Any]]) -> "Table":
        rows_list = list(rows)
        if not rows_list:
            return Table([])

        keys = list(rows_list[0].keys())
        headers = [k if not k.startswith("~") else "" for k in keys]
        table_rows = [headers]

        for row in rows_list:
            table_rows.append([row.get(header, "") for header in keys])

        return Table(table_rows)

    def render_on(self, context: RenderContext) -> None:
        context.write("<table>")
        for row in self.rows:
            context.write("<tr>")
            for cell in row:
                context.write("<td>")
                context.write(cell)
                context.write("</td>")
            context.write("</tr>")
        context.write("</table>")


class Redirect(Renderable):
    def __init__(self, controller: ControllerLike):
        self.controller = controller

    def render_on(self, context: RenderContext) -> None:
        context.redirect = (
            context.add_controller(self.controller),
            context.main_controller is self.controller,
        )
