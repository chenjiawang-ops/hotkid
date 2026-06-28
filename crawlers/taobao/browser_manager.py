from pathlib import Path
from playwright.sync_api import sync_playwright


class BrowserManager:
    def __init__(self, headless: bool = False, user_data_dir: str = "playwright-data"):
        self.headless = headless
        self.user_data_dir = user_data_dir
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None

    def start(self):
        self.playwright = sync_playwright().start()
        data_dir = str(Path(self.user_data_dir).resolve())
        self.context = self.playwright.chromium.launch_persistent_context(
            data_dir,
            headless=self.headless,
        )
        pages = self.context.pages
        self.page = pages[0] if pages else self.context.new_page()
        return self.page

    def close(self):
        if self.context:
            self.context.close()
        if self.playwright:
            self.playwright.stop()
