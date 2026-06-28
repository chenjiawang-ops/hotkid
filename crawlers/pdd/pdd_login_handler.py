"""
拼多多登陆态管理 — 混合方案（二维码优先，风控时降级到短信）

流程：
1. 尝试二维码登录（优先）
2. 如果检测到风控（无二维码元素）→ 自动降级到短信验证登录
3. 短信验证：提示用户输入手机号 → 发送验证码 → 提示输入验证码 → 登录
"""
import os
import time
import tempfile
from typing import Optional, Callable


class PDDLoginHandler:
    """拼多多登录处理器 — 混合方案"""

    # 登录页判定
    LOGIN_URL_PATTERNS = [
        "login.yangkeduo.com",
        "mobile.yangkeduo.com/login",
        "passport",
        "h5login",
    ]

    # 扫码登录按钮选择器
    QR_LOGIN_BTN_SELECTORS = [
        'button:has-text("扫码登录")',
        '.login-tab:has-text("扫码登录")',
        'div:has-text("扫码登录"):visible',
        '[data-tab="qrcode"]',
        '.tab-qrcode',
        'a:has-text("扫码")',
        'span:has-text("扫码登录")',
    ]

    # 新版登录页入口选择器（需先点"手机登录"才展开扫码选项）
    PHONE_LOGIN_ENTRY_SELECTORS = [
        'button:has-text("手机登录")',
        '.login-btn:has-text("手机")',
        'div:has-text("手机登录"):visible',
        'a:has-text("手机登录")',
        'span:has-text("手机登录")',
    ]

    # 二维码选择器
    QR_CODE_SELECTORS = [
        'img[class*="qr-code"]',
        'img.qr-code-box',
        '.qr-code-wrapper img',
        '.qr-code-inner img',
        '.qr-code-area img',
        'img[src*="qrcode"]',
        'img[alt*="二维码"]',
        'canvas[class*="qrcode"]',
    ]

    # 安全弹窗关闭按钮选择器
    SECURITY_POPUP_CLOSE_SELECTORS = [
        '[class*="close"]',
        '[class*="cancel"]',
        '[aria-label*="关闭"]',
        'button[class*="close"]',
        'div[class*="close"]',
        'img[class*="close"]',
        'svg[class*="close"]',
    ]

    # 手机号输入框选择器
    PHONE_INPUT_SELECTORS = [
        'input[type="tel"]',
        'input[name="mobile"]',
        'input[name="phone"]',
        'input[placeholder*="手机"]',
        'input[placeholder*="手机号"]',
        'input[maxlength="11"]',
        'input[class*="phone"]',
        'input[class*="mobile"]',
    ]

    # 「发送验证码」按钮选择器
    SEND_CODE_BTN_SELECTORS = [
        'button:has-text("发送验证码")',
        'button:has-text("获取验证码")',
        'div:has-text("发送验证码"):visible',
        'div:has-text("获取验证码"):visible',
        'a:has-text("发送验证码")',
        'span:has-text("发送验证码")',
        'button[class*="send"]',
    ]

    # 验证码输入框选择器
    CODE_INPUT_SELECTORS = [
        'input[name="code"]',
        'input[name="captcha"]',
        'input[placeholder*="验证码"]',
        'input[maxlength="6"]',
        'input[maxlength="4"]',
        'input[class*="code"]',
        'input[class*="verify"]',
    ]

    # 「登录」按钮选择器
    LOGIN_BTN_SELECTORS = [
        'button:has-text("登录")',
        'button:has-text("登陆")',
        'button[type="submit"]',
        'div:has-text("登录"):visible',
        'a:has-text("登录")',
        'button[class*="login"]',
        'button[class*="submit"]',
    ]

    # 登录成功后的页面关键词
    POST_LOGIN_PATTERNS = [
        "/goods.html",
        "goods_id=",
        "/search.html",
        "/recommend.html",
        "/mall.html",
    ]

    # 临时文件：用于与 app.py 通信
    TMP_PHONE_FILE = "/tmp/pdd_login_phone.txt"
    TMP_CODE_FILE = "/tmp/pdd_login_code.txt"
    TMP_STATE_FILE = "/tmp/pdd_login_state.txt"  # waiting_phone / waiting_code / done

    def __init__(self, page, user_data_dir: str,
                 chat_id: str = None,
                 feishu_client=None,
                 max_wait_sec: int = 180):
        self.page = page
        self.user_data_dir = user_data_dir
        self.chat_id = chat_id
        self.feishu_client = feishu_client
        self.max_wait_sec = max_wait_sec

    def is_on_login_page(self) -> bool:
        """检测当前是否在拼多多登录页"""
        url = (self.page.url or "").lower()
        for pat in self.LOGIN_URL_PATTERNS:
            if pat.lower() in url:
                return True
        try:
            body_text = self.page.evaluate(
                "() => document.body ? document.body.innerText.substring(0, 2000) : ''"
            )
            if '登录' in body_text or '手机号' in body_text or '验证码' in body_text:
                return True
        except Exception:
            pass
        return False

    def _switch_to_qr_login(self) -> bool:
        """点击「扫码登录」切换到二维码模式"""
        print(f"     🔍 尝试切换到扫码登录模式...")

        # Step1: 直接尝试点击「扫码登录」
        for sel in self.QR_LOGIN_BTN_SELECTORS:
            try:
                el = self.page.locator(sel).first
                if el.count() > 0 and el.is_visible(timeout=1500):
                    text = el.inner_text(timeout=500).strip() if el.is_visible() else ""
                    if "手机" not in text:
                        el.click()
                        print(f"     ✅ 点击「扫码登录」: {sel}")
                        self.page.wait_for_timeout(2500)
                        return True
            except Exception:
                continue

        # Step2: 新版入口页 — 需要先点「手机登录」展开选项
        print(f"     📱 新版登录页，尝试点击「手机登录」入口...")
        for sel in self.PHONE_LOGIN_ENTRY_SELECTORS:
            try:
                el = self.page.locator(sel).first
                if el.count() > 0 and el.is_visible(timeout=1500):
                    el.click()
                    print(f"     ✅ 点击「手机登录」: {sel}")
                    self.page.wait_for_timeout(3000)
                    # 展开后再次尝试点击「扫码登录」
                    for qr_sel in self.QR_LOGIN_BTN_SELECTORS:
                        try:
                            qr_el = self.page.locator(qr_sel).first
                            if qr_el.count() > 0 and qr_el.is_visible(timeout=1500):
                                text = qr_el.inner_text(timeout=500).strip() if qr_el.is_visible() else ""
                                if "手机" not in text:
                                    qr_el.click()
                                    print(f"     ✅ 点击「扫码登录」: {qr_sel}")
                                    self.page.wait_for_timeout(2500)
                                    return True
                        except Exception:
                            continue
                    break
            except Exception:
                continue

        return False

    def _dismiss_security_popup(self) -> bool:
        """关闭「拼多多安全保障」弹窗"""
        self.page.wait_for_timeout(1500)

        close_candidates = self.SECURITY_POPUP_CLOSE_SELECTORS + [
            '[class*="dialog"] [class*="close"]',
            '[class*="popup"] [class*="close"]',
            'img[alt*="关闭"]',
            'img[alt*="close"]',
            '*[class*="icon-close"]',
            '*[class*="cross"]',
        ]

        for sel in close_candidates:
            try:
                elements = self.page.locator(sel).all()
                for el in elements:
                    try:
                        if el.is_visible(timeout=500):
                            box = el.bounding_box()
                            if box and box['width'] < 120 and box['height'] < 120:
                                el.click(timeout=2000)
                                print(f"     ✅ 关闭安全弹窗: {sel}")
                                self.page.wait_for_timeout(1500)
                                return True
                    except Exception:
                        continue
            except Exception:
                continue

        # JS 方案：定位右上角关闭按钮
        print(f"     🔍 尝试 JS 定位关闭按钮...")
        clicked = self.page.evaluate("""
            () => {
                const allEls = document.querySelectorAll('*');
                const vw = window.innerWidth;
                for (const el of allEls) {
                    if (!el.offsetParent) continue;
                    const rect = el.getBoundingClientRect();
                    if (rect.x > vw * 0.6 && rect.width > 0 && rect.width < 60 &&
                        rect.height > 0 && rect.height < 60) {
                        const tag = el.tagName.toLowerCase();
                        const cls = (el.className || '').toString().toLowerCase();
                        if (tag === 'img' || tag === 'button' || tag === 'svg' ||
                            cls.includes('close') || cls.includes('cross') ||
                            el.hasAttribute('onclick') || el.onclick) {
                            el.click();
                            return true;
                        }
                    }
                }
                return false;
            }
        """)
        if clicked:
            print(f"     ✅ JS 定位关闭按钮成功")
            self.page.wait_for_timeout(1500)
            return True

        return False

    def _check_qr_available(self, timeout: int = 8) -> bool:
        """检测页面是否有可用的二维码（未被风控）"""
        deadline = time.time() + timeout
        while time.time() < deadline:
            # 检查是否有二维码元素
            for sel in self.QR_CODE_SELECTORS:
                try:
                    el = self.page.locator(sel).first
                    if el.count() > 0 and el.is_visible(timeout=1000):
                        return True
                except Exception:
                    continue

            # 检查页面文本 — 如果没有"扫码登录"相关文本，可能是风控页
            try:
                body_text = self.page.evaluate(
                    "() => document.body ? document.body.innerText.substring(0, 3000) : ''"
                )
                # 如果页面只有手机号登录，没有扫码选项，说明被风控
                if '手机号' in body_text and '扫码' not in body_text:
                    print(f"     ⚠️ 页面只有手机号登录，疑似被风控")
                    return False
            except Exception:
                pass

            time.sleep(0.5)

        return False

    def _wait_for_qr_visible(self, timeout: int = 5) -> bool:
        """等待二维码元素出现"""
        deadline = time.time() + timeout
        while time.time() < deadline:
            for sel in self.QR_CODE_SELECTORS:
                try:
                    el = self.page.locator(sel).first
                    if el.count() > 0 and el.is_visible(timeout=1000):
                        return True
                except Exception:
                    continue
            time.sleep(0.5)
        return False

    def capture_qr_code(self) -> Optional[str]:
        """截取二维码图片"""
        try:
            self._switch_to_qr_login()
            self._dismiss_security_popup()
            self.page.wait_for_timeout(1000)

            if not self._wait_for_qr_visible(timeout=8):
                print(f"     ⚠️ 等待二维码超时")
                return None

            # 尝试截取二维码元素
            for sel in self.QR_CODE_SELECTORS:
                try:
                    el = self.page.locator(sel).first
                    if el.count() > 0 and el.is_visible(timeout=2000):
                        path = os.path.join(tempfile.gettempdir(), "pdd_qr_login.png")
                        el.screenshot(path=path)
                        print(f"     📸 二维码截图: {sel} → {path}")
                        return path
                except Exception:
                    continue

            return None

        except Exception as e:
            print(f"     ❌ 二维码截图失败: {e}")
            return None

    def send_qr_to_feishu(self, qr_path: str) -> bool:
        """将二维码发送到飞书群"""
        if not self.chat_id or not self.feishu_client:
            print(f"     ⚠️ 缺少 chat_id 或 feishu_client，无法发送飞书消息")
            return False

        self.feishu_client.send_text_message(
            self.chat_id,
            f"⚠️ 请用拼多多 APP 扫描下方二维码登陆\n"
            f"⏰ 请在 {self.max_wait_sec} 秒内完成扫码"
        )

        image_key = self.feishu_client.upload_image(qr_path)
        if not image_key:
            print(f"     ❌ 二维码上传飞书失败")
            return False

        ok = self.feishu_client.send_image_message(self.chat_id, image_key)
        if ok:
            print(f"     ✅ 二维码已发送到飞书群")
        return ok

    def poll_for_login(self, poll_interval: float = 2.0, cancel_checker=None) -> bool:
        """轮询检测用户是否完成扫码登录"""
        print(f"     ⏳ 等待用户扫码登录（最长 {self.max_wait_sec}s）...")
        deadline = time.time() + self.max_wait_sec
        poll_count = 0
        screenshot_dir = "/tmp/pdd_login_debug"
        os.makedirs(screenshot_dir, exist_ok=True)

        while time.time() < deadline:
            if cancel_checker and cancel_checker():
                print(f"     🚫 用户取消登录等待")
                return False

            time.sleep(poll_interval)
            poll_count += 1

            try:
                current_url = (self.page.url or "").lower()

                # 方式1: 检测页面文本
                body_text = self.page.evaluate(
                    "() => document.body ? document.body.innerText.substring(0, 3000) : ''"
                )
                if '登录成功' in body_text or '登陆成功' in body_text or '扫码成功' in body_text:
                    print(f"     🎉 页面检测到登录成功文本！")
                    self.page.wait_for_timeout(2000)
                    self._send_success_notification()
                    return True

                # 方式2: URL 已跳转到非登录页
                if not self.is_on_login_page():
                    self.page.wait_for_timeout(2000)
                    if not self.is_on_login_page():
                        print(f"     ✅ 页面已跳转，登录成功！新URL: {self.page.url[:100]}")
                        self._send_success_notification()
                        return True

                # 方式3: URL 包含商品 ID 或首页
                if 'goods_id' in current_url or '/goods.html' in current_url or '/goods1.html' in current_url or '/home/' in current_url:
                    if 'login' not in current_url:
                        print(f"     ✅ URL 已进入商品/首页，登录成功！")
                        self._send_success_notification()
                        return True

                # 方式4: 检测 Cookie 中是否出现登录态
                cookies = self.page.context.cookies()
                cookie_names = [c['name'] for c in cookies]
                # PDD 登录成功后的关键 cookie
                login_cookies = ['pdd_user_id', 'PDD_USER_ID', 'pdd_user_uin', 'uin', 'pdd_token', 'api_uid']
                for lc in login_cookies:
                    if lc in cookie_names:
                        print(f"     🎉 检测到登录 Cookie: {lc}")
                        self.page.wait_for_timeout(2000)
                        self._send_success_notification()
                        return True

                # 方式5: 检测页面是否显示用户名/头像（已登录状态）
                try:
                    user_info = self.page.evaluate("""
                        () => {
                            // 查找包含用户名的元素
                            const bodyText = document.body ? document.body.innerText : '';
                            if (bodyText.includes('我的订单') || bodyText.includes('个人中心') || bodyText.includes('退出登录')) {
                                return true;
                            }
                            return false;
                        }
                    """)
                    if user_info:
                        print(f"     🎉 页面检测到已登录状态（我的订单/个人中心）")
                        self._send_success_notification()
                        return True
                except Exception:
                    pass

                # 每隔 10 秒打印进度和调试信息
                if poll_count % 5 == 0:
                    elapsed = int(time.time() - (deadline - self.max_wait_sec))
                    print(f"     ⏱ 已等待 {elapsed}s / {self.max_wait_sec}s | URL: {current_url[:80]}")
                    print(f"     🔍 当前 Cookie 数量: {len(cookies)} | 关键Cookie: {[c['name'] for c in cookies if c['name'] in login_cookies]}")

            except Exception as e:
                if poll_count % 10 == 0:
                    print(f"     ⚠️ 检测异常: {e}")
                pass

        # 超时后，再检查一次页面状态（可能用户已经扫码成功，只是没被及时检测到）
        print(f"     ⏰ 登录等待超时，最后检查一次页面状态...")
        try:
            current_url = (self.page.url or "").lower()
            if not self.is_on_login_page():
                print(f"     ✅ 超时后检查：页面已离开登录页，认为登录成功！")
                self._send_success_notification()
                return True

            # 检查Cookie
            cookies = self.page.context.cookies()
            cookie_names = [c['name'] for c in cookies]
            login_cookies = ['pdd_user_id', 'PDD_USER_ID', 'pdd_user_uin', 'uin', 'pdd_token', 'api_uid']
            for lc in login_cookies:
                if lc in cookie_names:
                    print(f"     ✅ 超时后检查：检测到登录 Cookie: {lc}，认为登录成功！")
                    self._send_success_notification()
                    return True

            print(f"     ❌ 超时后检查：仍在登录页，登录失败")
        except Exception as e:
            print(f"     ⚠️ 超时后检查异常: {e}")

        print(f"     ❌ 登录超时（{self.max_wait_sec}s）")
        return False

    def save_storage_state(self):
        """保存当前浏览器的 cookie/localStorage 状态"""
        try:
            state_path = os.path.join(self.user_data_dir, "storage_state.json")
            self.page.context.storage_state(path=state_path)
            print(f"     💾 登陆态已保存: {state_path}")
        except Exception as e:
            print(f"     ⚠️ 保存登陆态失败: {e}")

    # ============ SMS 验证码登录相关方法 ============

    def _find_and_fill(self, selectors: list, value: str, element_name: str) -> bool:
        """通用方法：找到输入框并填入值"""
        for sel in selectors:
            try:
                el = self.page.locator(sel).first
                if el.count() > 0 and el.is_visible(timeout=1500):
                    el.click()
                    el.fill(value)
                    print(f"     ✅ 填入{element_name}: {sel}")
                    self.page.wait_for_timeout(500)
                    return True
            except Exception:
                continue
        return False

    def _find_and_click(self, selectors: list, element_name: str) -> bool:
        """通用方法：找到元素并点击"""
        for sel in selectors:
            try:
                el = self.page.locator(sel).first
                if el.count() > 0 and el.is_visible(timeout=1500):
                    el.click()
                    print(f"     ✅ 点击{element_name}: {sel}")
                    self.page.wait_for_timeout(1000)
                    return True
            except Exception:
                continue
        return False

    def _wait_for_user_input(self, tmp_file: str, prompt_text: str, timeout_sec: int = 180, input_type: str = "phone") -> Optional[str]:
        """等待用户在飞书群中输入（通过轮询临时文件）

        input_type: "phone" 或 "code"，用于向 app.py 传达当前在等什么
        """
        state_file = self.TMP_STATE_FILE
        state_value = "waiting_phone" if input_type == "phone" else "waiting_code"

        # 发送提示消息到飞书群
        if self.chat_id and self.feishu_client:
            self.feishu_client.send_text_message(self.chat_id, prompt_text)

        # 写入状态文件，通知 app.py 当前在等什么
        try:
            with open(state_file, 'w') as f:
                f.write(state_value)
            print(f"     📝 状态文件已写入: {state_file} = {state_value}")
        except Exception as e:
            print(f"     ⚠️  写入状态文件失败: {e}")

        # 清空临时文件
        if os.path.exists(tmp_file):
            try:
                os.remove(tmp_file)
            except Exception:
                pass

        # 轮询等待用户输入
        print(f"     ⏳ 等待用户输入（{tmp_file}），超时 {timeout_sec}s...")
        deadline = time.time() + timeout_sec
        while time.time() < deadline:
            if os.path.exists(tmp_file):
                try:
                    with open(tmp_file, 'r') as f:
                        user_input = f.read().strip()
                    if user_input:
                        # 读取后删除临时文件和状态文件
                        try:
                            os.remove(tmp_file)
                            os.remove(state_file)
                            print(f"     ✅ 已清除临时文件 and 状态文件")
                        except Exception:
                            pass
                        print(f"     ✅ 收到用户输入: {user_input[:20]}...")
                        return user_input
                except Exception as e:
                    print(f"     ⚠️  读取用户输入失败: {e}")

            time.sleep(2)

        # 超时，清除状态文件
        try:
            os.remove(state_file)
        except Exception:
            pass
        print(f"     ❌ 等待用户输入超时")
        return None

    def sms_login_flow(self) -> bool:
        """短信验证码登录流程"""
        print(f"     📱 进入短信验证码登录流程...")

        # Step 1: 输入手机号
        phone = self._wait_for_user_input(
            self.TMP_PHONE_FILE,
            "📱 请输入您的手机号（11位数字）：\n请输入后，机器人将自动填入并发送验证码。",
            timeout_sec=180,
            input_type="phone"
        )
        if not phone:
            self._send_timeout_notification()
            return False

        # 填入手机号
        if not self._find_and_fill(self.PHONE_INPUT_SELECTORS, phone, "手机号"):
            print(f"     ❌ 找不到手机号输入框")
            if self.chat_id and self.feishu_client:
                self.feishu_client.send_text_message(self.chat_id, "❌ 页面异常，找不到手机号输入框")
            return False

        # 点击「发送验证码」
        if not self._find_and_click(self.SEND_CODE_BTN_SELECTORS, "发送验证码按钮"):
            print(f"     ❌ 找不到「发送验证码」按钮")
            if self.chat_id and self.feishu_client:
                self.feishu_client.send_text_message(self.chat_id, "❌ 页面异常，找不到「发送验证码」按钮")
            return False

        self.page.wait_for_timeout(2000)

        # Step 2: 输入验证码
        code = self._wait_for_user_input(
            self.TMP_CODE_FILE,
            f"📩 验证码已发送到 {phone[:3]}****{phone[-4:]}\n请输入您收到的 4-6 位验证码：",
            timeout_sec=120,
            input_type="code"
        )
        if not code:
            return False

        # 填入验证码
        if not self._find_and_fill(self.CODE_INPUT_SELECTORS, code, "验证码"):
            print(f"     ❌ 找不到验证码输入框")
            if self.chat_id and self.feishu_client:
                self.feishu_client.send_text_message(self.chat_id, "❌ 页面异常，找不到验证码输入框")
            return False

        # 点击「登录」
        if not self._find_and_click(self.LOGIN_BTN_SELECTORS, "登录按钮"):
            print(f"     ❌ 找不到「登录」按钮")
            if self.chat_id and self.feishu_client:
                self.feishu_client.send_text_message(self.chat_id, "❌ 页面异常，找不到「登录」按钮")
            return False

        self.page.wait_for_timeout(3000)

        # 检测是否登录成功
        return self._check_login_success()

    def _check_login_success(self, timeout_sec: int = 15) -> bool:
        """检测是否登录成功"""
        print(f"     🔍 检测登录是否成功...")
        deadline = time.time() + timeout_sec

        while time.time() < deadline:
            try:
                current_url = (self.page.url or "").lower()

                # URL 跳转到商品页
                for pat in self.POST_LOGIN_PATTERNS:
                    if pat.lower() in current_url:
                        print(f"     ✅ 登录成功！URL: {current_url[:80]}")
                        self._send_success_notification()
                        return True

                # 页面文本检测
                body_text = self.page.evaluate(
                    "() => document.body ? document.body.innerText.substring(0, 3000) : ''"
                )
                if '登录成功' in body_text or '我的订单' in body_text or '个人中心' in body_text:
                    print(f"     ✅ 登录成功！（页面文本检测）")
                    self._send_success_notification()
                    return True

                # 检测是否有错误提示
                if '验证码错误' in body_text or '验证码过期' in body_text:
                    print(f"     ❌ 验证码错误")
                    if self.chat_id and self.feishu_client:
                        self.feishu_client.send_text_message(self.chat_id, "❌ 验证码错误，请重新获取")
                    return False

            except Exception as e:
                print(f"     ⚠️ 检测登录状态时异常: {e}")

            time.sleep(2)

        print(f"     ❌ 登录成功检测超时")
        return False

    def save_storage_state(self):
        """保存当前浏览器的 cookie/localStorage 状态"""
        try:
            state_path = os.path.join(self.user_data_dir, "pdd_storage_state.json")
            self.page.context.storage_state(path=state_path)
            print(f"     💾 PDD 登录态已保存: {state_path}")
        except Exception as e:
            print(f"     ⚠️ 保存 PDD 登录态失败: {e}")

    def _send_success_notification(self):
        """通知飞书群登录成功"""
        if self.chat_id and self.feishu_client:
            try:
                self.feishu_client.send_text_message(
                    self.chat_id,
                    "✅ 拼多多登录成功，继续执行任务..."
                )
                print(f"     ✅ 已通知飞书群登录成功")
            except Exception as e:
                print(f"     ⚠️ 发送登录成功通知失败: {e}")

    def _send_timeout_notification(self):
        """通知飞书群登录超时"""
        if self.chat_id and self.feishu_client:
            try:
                self.feishu_client.send_text_message(
                    self.chat_id,
                    "❌ 拼多多登录超时，任务已取消。请稍后重试。"
                )
            except Exception as e:
                print(f"     ⚠️ 发送超时通知失败: {e}")

    def handle_login(self, cancel_checker=None) -> bool:
        """完整的 PDD 登录流程（混合方案）

        Returns:
            True 表示登录成功，False 表示失败/超时/取消
        """
        print(f"  🔐 检测到需要拼多多登录")

        # Step 1: 尝试二维码登录（优先）
        print(f"  📱 方案1: 尝试二维码登录...")
        qr_path = self.capture_qr_code()

        if qr_path:
            # 二维码截取成功，发送到飞书群
            print(f"  ✅ 二维码可用，使用扫码登录")
            if not self.send_qr_to_feishu(qr_path):
                print(f"  ⚠️ 二维码发送失败，继续等待...")

            # 等待扫码
            if self.poll_for_login(cancel_checker=cancel_checker):
                self.save_storage_state()
                return True
            else:
                print(f"  ⚠️ 二维码登录失败/超时，降级到短信验证登录")
        else:
            print(f"  ⚠️ 二维码不可用（疑似被风控），降级到短信验证登录")

        # Step 2: 短信验证码登录（降级方案）
        if self.sms_login_flow():
            self.save_storage_state()
            return True

        return False
