"""
淘宝登陆态管理 — 支持 headless 模式下通过飞书群发送二维码让用户扫码登陆
"""
import os
import time
import tempfile
from typing import Optional


class TaobaoLoginHandler:
    """淘宝登陆处理器

    流程：
    1. 检测是否需要登陆（页面被重定向到 login.taobao.com）
    2. 截取登陆页面的二维码区域
    3. 通过飞书客户端发送到群里
    4. 轮询等待用户扫码完成
    5. 保存新的 storage_state
    """

    # 飞书单张图片最大 10MB，本地上传无此限制
    # 飞书图片消息通过 image_key 发送，上传即完成

    def __init__(self, page, user_data_dir: str,
                 chat_id: str = None,
                 feishu_client=None,
                 max_wait_sec: int = 120):
        """
        Args:
            page: Playwright page 对象
            user_data_dir: 浏览器持久化目录（用于保存 storage_state）
            chat_id: 飞书群 chat_id
            feishu_client: FeishuClient 实例
            max_wait_sec: 最长等待扫码时间（秒），超时后任务失败
        """
        self.page = page
        self.user_data_dir = user_data_dir
        self.chat_id = chat_id
        self.feishu_client = feishu_client
        self.max_wait_sec = max_wait_sec

    def is_on_login_page(self) -> bool:
        """检测当前是否在淘宝登陆页"""
        url = (self.page.url or "").lower()
        return "login.taobao.com" in url or "login.m.taobao.com" in url

    def capture_qr_code(self) -> Optional[str]:
        """截取登陆页面的二维码区域，保存为临时文件，返回文件路径

        Returns:
            二维码图片的本地路径，失败返回 None
        """
        try:
            # 等待页面加载
            self.page.wait_for_timeout(3000)

            # 优先尝试截取二维码 iframe 内的图片
            qr_selectors = [
                "iframe[src*='qrlogin']",      # 二维码 iframe
                "#J_QRCodeImg",                 # PC端二维码图片
                ".qrcode-img",                  # 通用二维码 class
                ".login-qrcode img",            # 移动端二维码
                "img[src*='qr']",               # 含 qr 的图片
                ".qrcode-img img",
            ]

            for sel in qr_selectors:
                try:
                    el = self.page.locator(sel).first
                    if el.count() > 0 and el.is_visible(timeout=2000):
                        path = os.path.join(tempfile.gettempdir(), "taobao_qr_login.png")
                        el.screenshot(path=path)
                        print(f"     📸 二维码截图: {sel} → {path}")
                        return path
                except Exception:
                    continue

            # 回退：截取整页（含二维码区域）
            print(f"     ⚠️ 未找到独立二维码元素，截取整页")
            path = os.path.join(tempfile.gettempdir(), "taobao_qr_login.png")
            self.page.screenshot(path=path, full_page=False)
            return path

        except Exception as e:
            print(f"     ❌ 二维码截图失败: {e}")
            return None

    def send_qr_to_feishu(self, qr_path: str) -> bool:
        """将二维码图片发送到飞书群

        Returns:
            是否发送成功
        """
        if not self.chat_id or not self.feishu_client:
            print(f"     ⚠️ 缺少 chat_id 或 feishu_client，无法发送飞书消息")
            return False

        # 1. 先发送文字提示
        self.feishu_client.send_text_message(
            self.chat_id,
            "⚠️ 淘宝登陆已失效，请用手机淘宝扫描下方二维码重新登陆\n"
            f"⏰ 请在 {self.max_wait_sec} 秒内完成扫码"
        )

        # 2. 上传并发送二维码图片
        image_key = self.feishu_client.upload_image(qr_path)
        if not image_key:
            print(f"     ❌ 二维码上传飞书失败")
            return False

        ok = self.feishu_client.send_image_message(self.chat_id, image_key)
        if ok:
            print(f"     ✅ 二维码已发送到飞书群")
        return ok

    def poll_for_login(self, poll_interval: float = 3.0, cancel_checker=None) -> bool:
        """轮询检测用户是否完成扫码登陆

        每 poll_interval 秒检查一次页面 URL 是否离开登陆页，
        最大等待 max_wait_sec 秒。

        Args:
            poll_interval: 轮询间隔（秒）
            cancel_checker: 可选的取消检查函数

        Returns:
            True 表示登陆成功，False 表示超时或取消
        """
        print(f"     ⏳ 等待用户扫码登陆（最长 {self.max_wait_sec}s）...")
        deadline = time.time() + self.max_wait_sec

        while time.time() < deadline:
            # 检查取消
            if cancel_checker and cancel_checker():
                print(f"     🚫 用户取消登陆等待")
                return False

            time.sleep(poll_interval)
            try:
                if not self.is_on_login_page():
                    self.page.wait_for_timeout(2000)
                    # 二次确认
                    if not self.is_on_login_page():
                        print(f"     ✅ 登陆成功！")
                        return True
            except Exception:
                pass

        print(f"     ❌ 登陆超时（{self.max_wait_sec}s）")
        return False

    def save_storage_state(self):
        """保存当前浏览器的 cookie/localStorage 状态"""
        try:
            state_path = os.path.join(self.user_data_dir, "storage_state.json")
            self.page.context.storage_state(path=state_path)
            print(f"     💾 登陆态已保存: {state_path}")
        except Exception as e:
            print(f"     ⚠️ 保存登陆态失败: {e}")

    def handle_login(self, cancel_checker=None) -> bool:
        """完整的登陆处理流程

        1. 截取二维码
        2. 发送到飞书群
        3. 等待扫码
        4. 保存登陆态

        Args:
            cancel_checker: 可选的取消检查函数

        Returns:
            True 表示登陆成功，False 表示失败/超时/取消
        """
        print(f"  🔐 检测到需要淘宝登陆")

        # Step 1: 截取二维码
        qr_path = self.capture_qr_code()
        if not qr_path:
            print(f"  ❌ 无法获取二维码，登陆失败")
            return False

        # Step 2: 发送到飞书群
        self.send_qr_to_feishu(qr_path)

        # Step 3: 等待扫码
        if not self.poll_for_login(cancel_checker=cancel_checker):
            return False

        # Step 3.5: 登陆成功，通知飞书群
        if self.chat_id and self.feishu_client:
            try:
                self.feishu_client.send_text_message(
                    self.chat_id,
                    "✅ 淘宝扫码登陆成功，继续执行任务..."
                )
                print(f"     ✅ 已通知飞书群登陆成功")
            except Exception as e:
                print(f"     ⚠️ 发送登陆成功通知失败: {e}")

        # Step 4: 保存登陆态
        self.save_storage_state()

        return True
