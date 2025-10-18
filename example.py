# from dataclasses import dataclass
# import typing as t

# from frugal import form
# from frugal import page
# from frugal.app import App, Controller
# from frugal.page import Button, RenderContext, Table, Renderable


# class VStack(Renderable):
#     def __init__(self, *children: t.Any) -> None:
#         self.parts = children

#     def render_on(self, context: RenderContext) -> None:
#         for part in self.parts:
#             context.write(part)


# class ExampleController(Controller):
#     __route__ = "/"

#     def __init__(self, counter: int = 1):
#         self.counter = counter

#     @property
#     def title(self) -> str:
#         return f"Example Controller - Counter {self.counter}"

#     def render(self):
#         print("Rendering ExampleController")
#         return VStack(
#             Table.dicts(
#                 {
#                     "Id": i,
#                     "Counter": self.counter * i,
#                     "~Double": Button("Double", self.set_counter, self.counter * i * 2),
#                 }
#                 for i in range(1, 6)
#             ),
#         )

#     @Controller.invokeable
#     def increment(self) -> None:
#         print("Incrementing counter from ", self.counter)
#         self.counter += 1

#     @Controller.invokeable
#     def set_counter(self, value: int) -> None:
#         print("Setting counter from ", self.counter, " to ", value)
#         self.counter = value

#     def __repr__(self) -> str:
#         return f"ExampleController(counter={self.counter})"


# @dataclass
# class SomeDataClass:
#     value: str = "hello"


# class OtherController(Controller):
#     __route__ = "/other"

#     def __init__(self):
#         self.form = form.Form(SomeDataClass)

#     def render(self):
#         return VStack(
#             "Enter a value:",
#             page.Input(self.form, "value", "Value"),
#             Button("Submit", self.submit_form),
#         )

#     @Controller.invokeable
#     def submit_form(self):
#         return page.Redirect(ParametrizedController(self.form.data.value))


# class ParametrizedController(Controller):
#     __route__ = "/param/<string:name>"

#     def __init__(self, name: str):
#         self.name = name

#     @property
#     def title(self) -> str:
#         return f"Parametrized Controller - {self.name}"

#     def render(self):
#         return f"Hello, {self.name}!"


# class ExampleApp(App):
#     controllers = [
#         ExampleController,
#         OtherController,
#         ParametrizedController,
#     ]

#     def get_nav_items(self) -> list[tuple[str, Controller]]:
#         return [
#             ("Example", ExampleController()),
#             ("Other", OtherController()),
#         ]


# if __name__ == "__main__":
#     ExampleApp.run()

from frugal.app import Controller, App
from frugal.page import Stack, Button


class ExampleController(Controller):
    __route__ = "/"

    def __init__(self, counter: int = 1):
        self.counter = counter

    def render(self):
        return Stack(
            f"Counter: {self.counter}",
            Button("Increment", self.increment),
            Button("Decrement", self.decrement),
        )

    @Controller.invokeable
    def increment(self):
        self.counter += 1

    @Controller.invokeable
    def decrement(self):
        self.counter -= 1


class ExampleApp(App):
    controllers = [
        ExampleController,
    ]


if __name__ == "__main__":
    ExampleApp.run()
