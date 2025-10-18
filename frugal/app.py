from collections import defaultdict
import json
import typing as t
import wsgiref.types as wt
import werkzeug.exceptions as we
import werkzeug.routing as wr
import os
import traceback
import re


from frugal import utils, form

if t.TYPE_CHECKING:
    from frugal.page import Renderable


_RE_PART = re.compile(
    r"""<
            (?:
              (?P<converter>[a-zA-Z_][a-zA-Z0-9_]*)   # converter name
              (?:\((?P<arguments>.*?)\))?             # converter arguments
              :                                       # variable delimiter
            )?
            (?P<variable>[a-zA-Z_][a-zA-Z0-9_]*)      # variable name
           >""",
    re.VERBOSE,
)


def _is_invokeable(obj: t.Any) -> bool:
    return getattr(obj, "__invokeable__", False) is True


class Controller:
    __route__: t.ClassVar[str | None] = None
    __state__: t.ClassVar[t.Iterable[str] | None] = None

    def render(self) -> t.Any:
        raise NotImplementedError

    @staticmethod
    def invokeable[T: t.Callable[..., t.Any]](func: T) -> T:
        func.__invokeable__ = True  # type: ignore[attr-defined]
        return func

    def get_current_route(self) -> str | None:
        if self.__route__ is None:
            return None

        # fill in the route with any instance attributes
        route = self.__route__

        def _replace_match(m: re.Match[str]) -> str:
            var_name = m.group("variable")
            if not hasattr(self, var_name):
                raise ValueError(f"Controller has no attribute '{var_name}' for route")

            return str(getattr(self, var_name))

        route = _RE_PART.sub(_replace_match, route)
        return route

    @property
    def title(self) -> str:
        return self.__class__.__name__

    def __getstate__(self) -> object:
        t = type(self)
        if t.__state__ is None:
            return self.__dict__

        return {key: getattr(self, key) for key in t.__state__}

    def __setstate__(self, state: t.Any):
        self.__dict__.update(state)


class App:
    controllers: t.ClassVar[list[type[Controller]]] = []

    def __init__(self):
        self.__controllers = type(self).controllers
        self.__controller_types = {ct.__qualname__: ct for ct in self.__controllers}
        self.__main_controller = self.__controllers[0]

        self._url_map = wr.Map(
            [
                wr.Rule("/_/", methods=["POST"], endpoint="action"),
            ]
        )

        for ct in self.__controllers:
            if ct.__route__ is not None:
                self._url_map.add(
                    wr.Rule(ct.__route__, methods=["GET"], endpoint=ct.__qualname__)
                )

    @classmethod
    def run(cls) -> None:
        from werkzeug.serving import run_simple
        from dotenv import load_dotenv

        load_dotenv()

        app = cls().wsgi_app
        run_simple("localhost", 8000, app, use_reloader=App.is_debug())

    def wsgi_app(
        self,
        environ: wt.WSGIEnvironment,
        start_response: wt.StartResponse,
    ) -> t.Iterable[bytes]:
        from werkzeug.middleware.shared_data import SharedDataMiddleware

        app = self.wsgi_app_inner

        shared_data_dict = {
            "/fstatic": os.path.join(os.path.dirname(__file__), "static")
        }

        if os.path.exists("./static"):
            shared_data_dict["/static"] = "./static"

        app = SharedDataMiddleware(app, shared_data_dict)

        return app(environ, start_response)

    def wsgi_app_inner(
        self,
        environ: wt.WSGIEnvironment,
        start_response: wt.StartResponse,
    ) -> t.Iterable[bytes]:

        from .page import Renderable

        try:
            try:
                endpoint, ep_args = self._url_map.bind_to_environ(environ).match()
            except we.NotFound:
                start_response("404 Not Found", [])
                return [b"Not Found"]

            if endpoint == "action":
                ct, action, args = self.__parse_request(environ)
                should_wrap = False
            else:
                controller_t = self.__controller_types[endpoint]
                ct = controller_t(**ep_args)
                action = None
                args = []
                should_wrap = True

            print("Handling request for controller:", ct)

            renderable = None
            if action is not None:
                renderable = self.__invoke_action(ct, action, args)

            response_body = Renderable.render(renderable or ct.render(), ct)

            if should_wrap:
                response_body = self.__wrap_in_page(response_body)

        except BaseException as e:
            traceback.print_exc()
            start_response("500 Internal Server Error", [])
            return [f"Internal Server Error: {e}".encode("utf-8")]

        start_response("200 OK", [("Content-Type", "text/html; charset=utf-8")])
        return [response_body.encode("utf-8")]

    def __parse_request(
        self,
        environ: wt.WSGIEnvironment,
    ) -> tuple[Controller, str, list[t.Any]]:
        req_data = environ["wsgi.input"].read(int(environ.get("CONTENT_LENGTH", 0)))
        req_json = json.loads(req_data.decode("utf-8"))

        controller_data = req_json.get("controller", None)
        action = req_json.get("action", None)
        args = req_json.get("args", [])

        form_ctx: dict[int, dict[str, str]] = defaultdict(dict)
        if "form" in req_json:
            for key, val in req_json["form"]:
                form_id, field_name = key.split(":", 1)
                form_ctx[int(form_id)][field_name] = val

        if controller_data is None:
            return self.__main_controller(), action, args

        if controller_data.startswith("~"):
            controller_t = self.__controller_types.get(controller_data[1:], None)
            if controller_t is None:
                raise ValueError("Unknown controller type")
            controller = controller_t()
        else:
            tok = form.form_context.set(form_ctx)
            try:
                controller = utils.s_decode(controller_data)
            finally:
                form.form_context.reset(tok)

        if not isinstance(controller, Controller):
            raise ValueError("Invalid controller data")

        return controller, action, args

    def before_content(self) -> str:
        return get_content("before_content.html").replace("@@NAV@@", self.__main_nav())

    def after_content(self) -> str:
        return get_content("after_content.html")

    def __main_nav(self) -> str:
        result = ["<ul>"]
        for title, controller in self.get_nav_items():
            route = controller.get_current_route()
            if route is None:
                raise ValueError("Controller in nav must have a route")
            result.append(f'<a href="{route}"><li>{title}</li></a>')
        result.append("</ul>")
        return "".join(result)

    def get_nav_items(self) -> list[tuple[str, Controller]]:
        return []

    def __invoke_action(
        self,
        controller: Controller,
        action: str,
        args: list[t.Any],
    ) -> "Renderable | None":
        method = getattr(controller, action, None)

        if method is None or not _is_invokeable(method):
            raise ValueError(f"Action '{action}' is not invokeable on {controller}")

        return method(*args)

    def __wrap_in_page(self, body: str) -> str:
        return (
            get_content("page.html")
            .replace("@@BEFORE_CONTENT@@", self.before_content())
            .replace("@@BODY_CONTENT@@", body)
            .replace("@@AFTER_CONTENT@@", self.after_content())
        )

    @staticmethod
    def is_debug() -> bool:
        return os.environ.get("DEBUG", "") != ""


_content_cache: dict[str, str] = {}


def get_content(path: str) -> str:
    if path in _content_cache:
        return _content_cache[path]

    data = open(os.path.join(os.path.dirname(__file__), "content", path)).read()

    if not App.is_debug():
        _content_cache[path] = data

    return data
