from typing import Any

from playwright.sync_api import Page, sync_playwright


class PlaywrightPage:
    headless: bool
    _context_args: dict[str, Any] = {};

    def open(self):
        self._pw = sync_playwright().start()
        self._browser = self._pw.chromium.launch(headless=self.headless)
        self._context = self._browser.new_context(**self._context_args)
        self._page = self._context.new_page()

    def close(self):
        for cloesr, obj in (("close", self._context), ("close", self._browser), ("stop", self._pw)):
            if obj is not None:
                try:
                    #hack
                    getattr(obj, cloesr)();
                except Exception :
                    pass
        self._page = self._context = self._browser = self._pw = None


    def _require_page(self) -> Page:
        if self._page is None:
            raise RuntimeError('{} is not open; use `with adapter: ...`'.format(type(self).__name__))
        return self._page
