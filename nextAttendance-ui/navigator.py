from PyQt5.QtCore import QObject
from PyQt5.QtWidgets import QMessageBox

class Navigator(QObject):
    """
    Tiny navigator for a single-window UI.
    """
    def _init_(self):
        super()._init_()
        # normal initialization
        self._window = None
        self._stack = None
        self._registry = {}
        self._instances = {}
        self._history = []

    # --- safety: re-create core attributes if _init_ didn't run ---
    def _ensure_attrs(self):
        if not hasattr(self, "_window"):    self._window = None
        if not hasattr(self, "_stack"):     self._stack = None
        if not hasattr(self, "_registry"):  self._registry = {}
        if not hasattr(self, "_instances"): self._instances = {}
        if not hasattr(self, "_history"):   self._history = []

    # Bound from AppWindow so we can control header + stack
    def _bind(self, window, stack):
        self._ensure_attrs()
        self._window = window
        self._stack = stack

    def register(self, name: str, factory):
        self._ensure_attrs()
        self._registry[name] = factory

    def _ensure(self, name: str, **kwargs):
        self._ensure_attrs()

        if name in self._instances:
            return self._instances[name]

        if name not in self._registry:
            raise KeyError(f"Panel '{name}' is not registered")

        factory = self._registry[name]
        try:
            panel = factory(self, **kwargs)   # try passing kwargs
        except TypeError:
            panel = factory(self)             # fall back to (nav)

        self._instances[name] = panel
        if self._stack is not None:
            self._stack.addWidget(panel)
        return panel

    def _set_header_from(self, panel):
        title = getattr(panel, "panel_title", "") or ""
        subtitle = getattr(panel, "panel_subtitle", "") or ""
        show_back = getattr(panel, "panel_back", True)
        if self._window:
            self._window.set_header(title, subtitle, show_back)

    def go(self, name: str, **kwargs):
        self._ensure_attrs()
        if self._stack is None:
            return

        # Leave current
        cur = self._stack.currentWidget()
        if cur and hasattr(cur, "on_leave"):
            try:
                cur.on_leave()
            except Exception:
                pass

        # Show next
        nxt = self._ensure(name, **kwargs)
        self._stack.setCurrentWidget(nxt)
        self._set_header_from(nxt)

        # Enter next with kwargs (guard against crashes)
        if hasattr(nxt, "on_enter"):
            try:
                nxt.on_enter(**kwargs)
            except TypeError:
                nxt.on_enter()
            except Exception as e:
                try:
                    QMessageBox.critical(self._window, "Screen error", str(e))
                except Exception:
                    pass
                return

        # Push history
        if not self._history or self._history[-1]["name"] != name:
            self._history.append({"name": name, "kwargs": dict(kwargs)})

    def back(self):
        self._ensure_attrs()
        if self._stack is None or len(self._history) <= 1:
            return

        # Leave current
        cur = self._stack.currentWidget()
        if cur and hasattr(cur, "on_leave"):
            try:
                cur.on_leave()
            except Exception:
                pass

        # Pop current
        self._history.pop()

        # Skip transient panels
        while len(self._history) > 1:
            peek = self._history[-1]
            panel = self._ensure(peek["name"], **peek.get("kwargs", {}))
            if getattr(panel, "panel_transient", False):
                self._history.pop()
                continue
            break

        prev = self._history[-1]
        name = prev["name"]
        kwargs = prev.get("kwargs", {})

        nxt = self._ensure(name, **kwargs)
        self._stack.setCurrentWidget(nxt)
        self._set_header_from(nxt)

        if hasattr(nxt, "on_enter"):
            try:
                nxt.on_enter(**kwargs)
            except TypeError:
                nxt.on_enter()