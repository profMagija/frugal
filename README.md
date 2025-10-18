# `frugal` - The forsaken web framework (WIP)

`frugal` is a minimalist web framework for building web interfaces, for those that just want to get things done.

## Example

```python
from frugal.app import Controller, App
from frugal.page import Stack, Button

class ExampleController(Controller):
    __route__ = "/"

    def __init__(self):
        self.counter = 1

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
```

## What

`frugal` works on the principles of Representational State Transfer where it Represents and Transfers _the entire_ state. It works.

## Why

`frugal` is inspired by frameworks like RoR, Spring and Django, in that it aims to be the complete anthitesis of a web framework. It is an experiment. A proof of concept. A way to explore ideas. An argument against the complexity of modern web frameworks.
