from PyQt5.QtCore import QObject


class Navigator(QObject):
    """
    Tiny navigator for single-window UI.
      - register(name, factory): factory returns a QWidget (panel).
                                 It MAY accept (nav, **kwargs) or just (nav).
      - go(name, **kwargs): switch to panel, call on_enter(**kwargs) if present.
      - back(): go back in history (calls on_leave on current, on_enter on target).
    """
    def __init__(self):
        super().__init__()
        self._window = None
        self._stack = None
        self._registry = {}     # name -> factory(nav, **kwargs?) -> QWidget
        self._instances = {}    # name -> QWidget (cached single instance per screen)
        self._history = []      # list of {"name": str, "kwargs": dict}

    # Bound from AppWindow so we can control header + stack
    def _bind(self, window, stack):
        self._window = window
        self._stack = stack

    def register(self, name: str, factory):
        """Register a screen. Factory MAY accept kwargs; we'll try both signatures."""
        self._registry[name] = factory

    def _ensure(self, name: str, **kwargs):
        """
        Return an existing panel instance or create it if missing.
        Creation tries factory(nav, **kwargs) and falls back to factory(nav).
        """
        if name in self._instances:
            return self._instances[name]

        if name not in self._registry:
            raise KeyError(f"Panel '{name}' is not registered")

        factory = self._registry[name]

        # Try to pass kwargs on first construction (for screens that need them),
        # but gracefully fall back to (nav) for screens that ignore kwargs.
        try:
            panel = factory(self, **kwargs)
        except TypeError:
            panel = factory(self)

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
        """Navigate to a panel. Calls on_leave() on current, on_enter(**kwargs) on next."""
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

        # Enter next with kwargs
        if hasattr(nxt, "on_enter"):
            try:
                nxt.on_enter(**kwargs)
            except TypeError:
                # Panel has on_enter(self) only
                nxt.on_enter()

        # Push history (store kwargs so back() can re-enter with same context)
        if not self._history or self._history[-1]["name"] != name:
            self._history.append({"name": name, "kwargs": dict(kwargs)})

    def back(self):
        """Navigate back one step, preserving the previous route's kwargs."""
        if self._stack is None or len(self._history) <= 1:
            return

        # Leave current
        cur = self._stack.currentWidget()
        if cur and hasattr(cur, "on_leave"):
            try:
                cur.on_leave()
            except Exception:
                pass

        # Pop current and re-show previous
        self._history.pop()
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
