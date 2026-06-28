import os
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
        
        # FC 环境适配：使用 Layer 中的 Chromium
        launch_kwargs = {
            'headless': self.headless,
        }
        
        # 从环境变量获取 Chromium 路径
        chrome_path = os.environ.get('PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH', '')
        if not chrome_path:
            # 尝试 FC Layer 常用路径
            for candidate in [
                '/opt/opt/chromium/chrome-headless-shell',  # FC chromium layer
                '/opt/chromium/chrome-headless-shell',
                '/opt/chromium/chrome', 
                '/opt/chrome/chrome', 
                '/opt/headless-chromium', 
                '/opt/bin/chromium',
                '/opt/chromium-browser',
            ]:
                if os.path.exists(candidate):
                    chrome_path = candidate
                    break
        
        if chrome_path:
            launch_kwargs['executable_path'] = chrome_path
        
        # 常用无头浏览器参数
        launch_kwargs['args'] = [
            '--no-sandbox',
            '--disable-setuid-sandbox',
            '--disable-dev-shm-usage',
            '--disable-gpu',
            '--single-process',
        ]
        
        self.context = self.playwright.chromium.launch_persistent_context(
            data_dir,
            **launch_kwargs,
        )
        pages = self.context.pages
        self.page = pages[0] if pages else self.context.new_page()
        return self.page

    def close(self):
        if self.context:
            self.context.close()
        if self.playwright:
            self.playwright.stop()
