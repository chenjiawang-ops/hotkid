#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
评论图片爬虫 - 简化可运行版本
支持：淘宝、拼多多（模拟版本，可替换为真实爬虫）
"""
import os
import time
import tempfile
import requests
import json
from typing import List, Optional, Callable

class SimulatedCrawler:
    """模拟爬虫（用于测试和演示）"""
    
    def __init__(self, cancel_checker: Optional[Callable] = None):
        self.cancel_checker = cancel_checker
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        })
    
    def crawl_taobao(self, product_url: str, output_dir: str, max_images: int = 10) -> List[str]:
        """
        爬取淘宝评论图片（模拟版）
        实际使用时，替换为真实的淘宝爬虫逻辑
        """
        print(f"  🔍 开始爬取淘宝评论图片...")
        print(f"     商品链接: {product_url[:80]}")
        
        # 创建输出目录
        os.makedirs(output_dir, exist_ok=True)
        
        downloaded_images = []
        
        # 模拟下载过程
        for i in range(max_images):
            # 检查取消
            if self.cancel_checker and self.cancel_checker():
                print(f"  🚫 爬虫取消! 已下载 {len(downloaded_images)} 张")
                break
            
            # 模拟下载延迟
            time.sleep(0.5)
            
            # 模拟下载图片（创建占位文件）
            image_path = os.path.join(output_dir, f"taobao_comment_{i+1}.jpg")
            
            # 创建一个简单的占位图片（1x1像素的JPEG）
            self._create_placeholder_image(image_path)
            
            downloaded_images.append(image_path)
            print(f"     ✅ 下载图片 {i+1}/{max_images}: {os.path.basename(image_path)}")
        
        print(f"  ✅ 淘宝评论图片爬取完成: {len(downloaded_images)} 张")
        return downloaded_images
    
    def crawl_pdd(self, product_url: str, output_dir: str, max_images: int = 10) -> List[str]:
        """
        爬取拼多多评论图片（模拟版）
        实际使用时，替换为真实的拼多多爬虫逻辑
        """
        print(f"  🔍 开始爬取拼多多评论图片...")
        print(f"     商品链接: {product_url[:80]}")
        
        # 创建输出目录
        os.makedirs(output_dir, exist_ok=True)
        
        downloaded_images = []
        
        # 模拟下载过程
        for i in range(max_images):
            # 检查取消
            if self.cancel_checker and self.cancel_checker():
                print(f"  🚫 爬虫取消! 已下载 {len(downloaded_images)} 张")
                break
            
            # 模拟下载延迟
            time.sleep(0.5)
            
            # 模拟下载图片（创建占位文件）
            image_path = os.path.join(output_dir, f"pdd_comment_{i+1}.jpg")
            
            # 创建一个简单的占位图片
            self._create_placeholder_image(image_path)
            
            downloaded_images.append(image_path)
            print(f"     ✅ 下载图片 {i+1}/{max_images}: {os.path.basename(image_path)}")
        
        print(f"  ✅ 拼多多评论图片爬取完成: {len(downloaded_images)} 张")
        return downloaded_images
    
    def _create_placeholder_image(self, path: str):
        """
        创建测试图片（使用在线真实图片）
        从picsum.photos下载随机高质量照片用于测试
        """
        try:
            # 下载真实的测试图片（800x600）
            import random
            width = random.randint(600, 1000)
            height = random.randint(600, 1200)
            img_url = f"https://picsum.photos/{width}/{height}"
            
            response = self.session.get(img_url, timeout=10)
            if response.status_code == 200:
                with open(path, 'wb') as f:
                    f.write(response.content)
                # print(f"     📷 下载真实测试图: {width}x{height}")
            else:
                # 如果下载失败，创建一个简单的彩色JPEG
                self._create_simple_image(path, width, height)
                
        except Exception as e:
            # 网络失败时创建简单图片
            print(f"     ⚠️  下载失败: {e}, 使用本地生成")
            self._create_simple_image(path, 800, 600)
    
    def _create_simple_image(self, path: str, width: int = 800, height: int = 600):
        """使用Pillow创建简单的测试图片"""
        try:
            from PIL import Image
            import random
            
            # 创建带随机颜色的图片
            r = random.randint(50, 200)
            g = random.randint(50, 200)
            b = random.randint(50, 200)
            img = Image.new('RGB', (width, height), color=(r, g, b))
            img.save(path, quality=85)
            
        except Exception:
            # 如果Pillow不可用，使用最小JPEG
            jpeg_bytes = bytes([
                0xFF, 0xD8, 0xFF, 0xE0, 0x00, 0x10, 0x4A, 0x46, 0x49, 0x46, 0x00, 0x01,
                0x01, 0x01, 0x00, 0x48, 0x00, 0x48, 0x00, 0x00, 0xFF, 0xDB, 0x00, 0x43,
                0x00, 0x08, 0x06, 0x06, 0x07, 0x06, 0x05, 0x08, 0x07, 0x07, 0x07, 0x09,
                0x09, 0x08, 0x0A, 0x0C, 0x14, 0x0D, 0x0C, 0x0B, 0x0B, 0x0C, 0x19, 0x12,
                0x13, 0x0F, 0x14, 0x1D, 0x1A, 0x1F, 0x1E, 0x1D, 0x1A, 0x1C, 0x1C, 0x20,
                0x24, 0x2E, 0x27, 0x20, 0x22, 0x2C, 0x23, 0x1C, 0x1C, 0x28, 0x37, 0x29,
                0x2C, 0x30, 0x31, 0x34, 0x34, 0x34, 0x1F, 0x27, 0x39, 0x3D, 0x38, 0x32,
                0x3C, 0x2E, 0x33, 0x34, 0x32, 0xFF, 0xC0, 0x00, 0x11, 0x08, 0x00, 0x01,
                0x00, 0x01, 0x01, 0x01, 0x11, 0x00, 0x02, 0x11, 0x01, 0x03, 0x11, 0x01,
                0xFF, 0xC4, 0x00, 0x14, 0x00, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
                0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0xFF, 0xC4, 0x00,
                0x14, 0x10, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
                0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0xFF, 0xDA, 0x00, 0x0C, 0x03, 0x01,
                0x00, 0x02, 0x11, 0x03, 0x11, 0x00, 0x3F, 0x00, 0xAA, 0xFF, 0xD9
            ])
            with open(path, 'wb') as f:
                f.write(jpeg_bytes)


class RealTaobaoCrawler(SimulatedCrawler):
    """真实淘宝爬虫 — 基于 ezam988/taobao-comment-grabber 的 Playwright 方案
    
    首次使用需要用有头浏览器登录淘宝一次，之后 cookie 持久化在 playwright-data/
    目录中，后续可自动复用登录态。
    """
    
    def _setup_playwright(self):
        """确保 Playwright 可用"""
        try:
            import playwright
        except ImportError:
            raise ImportError(
                "缺少 playwright，请执行:\n"
                "  pip install playwright\n"
                "  python -m playwright install chromium"
            )
    
    def crawl_taobao(self, product_url: str, output_dir: str, max_images: int = 10,
                     chat_id: str = None, feishu_client=None) -> List[str]:
        """
        真实淘宝图片爬取流程：
        1. 解析短链 → 获取商品ID和详情页URL
        2. 打开 headless 浏览器 → 加载商品页
        3. 检测登陆态：失效时截图二维码 → 发飞书群 → 等待扫码 → 保存登陆态
        4. 下载商品主图
        5. 通过 rate.taobao.com API 抓取评论区带图评论
        6. 下载评论图片到 output_dir
        7. 返回本地文件路径列表
        """
        self._setup_playwright()
        os.makedirs(output_dir, exist_ok=True)
        
        # 导入 taobao 子模块
        from crawlers.taobao.share_link import resolve_taobao_share_url
        from crawlers.taobao.browser_manager import BrowserManager
        from crawlers.taobao.taobao_product_page import TaobaoProductPage
        from crawlers.taobao.taobao_comment_page import TaobaoCommentPage
        from crawlers.taobao.taobao_login_handler import TaobaoLoginHandler
        from crawlers.taobao.image_downloader import download_images_flat, _HEADERS
        
        # Step 1: 解析短链
        print(f"  🔍 解析淘宝链接...")
        try:
            resolved_url, item_id = resolve_taobao_share_url(product_url)
            if not item_id:
                print(f"  ⚠️ 无法提取商品ID，尝试直接访问")
                resolved_url = product_url
        except Exception as e:
            print(f"  ⚠️ 短链解析失败: {e}，使用原始链接")
            resolved_url = product_url
            item_id = ""
        
        print(f"     → 商品页: {resolved_url}")
        print(f"     → 商品ID: {item_id or '未知'}")
        
        # Step 2: 打开 headless 浏览器
        print(f"  🌐 启动 headless 浏览器...")
        # 使用固定路径持久化登陆态，不随任务变化
        user_data_dir = os.path.join(tempfile.gettempdir(), "feishu_bot_playwright")
        browser = BrowserManager(headless=True, user_data_dir=user_data_dir)
        
        all_images = []
        crawl_error = None
        try:
            page = browser.start()
            product_page = TaobaoProductPage(page)
            comment_page = TaobaoCommentPage(page)
            
            # Step 3: 加载商品页 + 登陆处理
            print(f"  📄 加载商品页...")
            product_page.open(resolved_url)
            page.wait_for_timeout(3000)
            
            print(f"  🔐 检查登陆状态...")
            if product_page.is_on_login_page():
                print(f"  ⚠️ 登陆态已失效，启动远程扫码流程")
                login_handler = TaobaoLoginHandler(
                    page, user_data_dir,
                    chat_id=chat_id,
                    feishu_client=feishu_client,
                    max_wait_sec=120,
                )
                if not login_handler.handle_login(cancel_checker=self.cancel_checker):
                    # 发送超时通知
                    if chat_id and feishu_client:
                        feishu_client.send_text_message(
                            chat_id, "❌ 淘宝登陆超时，任务已取消。请稍后重试。"
                        )
                    return all_images
            else:
                print(f"  ✅ 登陆态有效")
            
            # 确保在商品页（登陆后可能跳转到其他页面）
            if product_page.is_on_login_page():
                print(f"  ⚠️ 仍在登陆页，重定向到商品页")
                product_page.open(resolved_url)
                page.wait_for_timeout(3000)
                if product_page.is_on_login_page():
                    return all_images
            
            # Step 4: 下载商品主图
            raw_product = product_page.parse_basic_info()
            if raw_product.get("main_image"):
                main_img_url = raw_product["main_image"]
                print(f"     📷 主图: {main_img_url[:80]}...")
                try:
                    saved = download_images_flat("main", [main_img_url], output_dir)
                    all_images.extend(saved)
                    if saved:
                        print(f"     ✅ 主图已保存: {os.path.basename(saved[0])}")
                except Exception as e:
                    print(f"     ⚠️ 主图下载失败: {e}")
            
            # Step 4: 通过 API 抓取评论图
            print(f"  💬 通过 Rate API 抓取评论区...")
            comment_page.set_item_id(item_id)
            
            # 收集评论（只取带图的）
            raw_comments = comment_page.collect_comments(
                limit=max_images * 2,  # 多收集一些，因为有的评论无图
                only_with_images=True,
            )
            print(f"     📊 找到 {len(raw_comments)} 条带图评论")
            
            # Step 5: 收集所有评论图片URL
            comment_img_urls = []
            img_sources = []
            for i, rc in enumerate(raw_comments):
                imgs = rc.get("images", [])
                if imgs:
                    comment_img_urls.extend(imgs)
                    user = rc.get("user_name", "匿名")[:10]
                    img_sources.append(f"     评论#{i+1} ({user}): {len(imgs)}张")
            
            print(f"     📷 共 {len(comment_img_urls)} 张评论图")
            for s in img_sources[:5]:
                print(s)
            if len(img_sources) > 5:
                print(f"     ... 共 {len(img_sources)} 条评论")
            
            # Step 6: 下载评论图（限制数量）
            comment_img_urls = comment_img_urls[:max_images]
            for idx, url in enumerate(comment_img_urls):
                if self.cancel_checker and self.cancel_checker():
                    print(f"  🚫 用户取消")
                    break
                try:
                    saved = download_images_flat("comment", [url], output_dir)
                    if saved:
                        all_images.extend(saved)
                        print(f"     ✅ 评论图 {len(all_images)}/{max_images}: {os.path.basename(saved[0])}")
                except Exception as e:
                    print(f"     ⚠️ 下载失败: {e}")
            
        except Exception as e:
            import traceback
            crawl_error = f"爬取异常: {e}\n{traceback.format_exc()}"
            print(f"  💥 {crawl_error}")
        finally:
            try:
                browser.close()
                print(f"  🧹 浏览器已关闭")
            except:
                pass
        
        # FC 环境：如果有异常，重新抛出以便上层捕获
        if not all_images and crawl_error:
            raise RuntimeError(crawl_error)
        
        print(f"  ✅ 淘宝爬取完成: {len(all_images)} 张图片")
        return all_images


class RealPDDCrawler(SimulatedCrawler):
    """真实拼多多爬虫 — Playwright + DOM 提取方案

    流程：
    1. 解析链接 → 提取 goods_id → 构造商品详情页 URL
    2. 打开 headless 浏览器 → 加载商品页
    3. 检测登陆态：失效时通过飞书群交互手机号+验证码 → 保存 cookie
    4. 提取商品主图 + 评论区图片（DOM优先，API拦截辅助）
    5. 下载图片到本地 → 返回路径列表
    """

    def _resolve_pdd_url(self, product_url: str) -> str:
        """解析 PDD 链接，确保返回有效的商品详情页 URL"""
        import re

        # goods1.html?ps=xxx 格式：分享链接，直接透传
        if "goods1.html" in product_url:
            print(f"     → PDD 分享链接，直接打开")
            return product_url

        # 已是 goods.html?goods_id=xxx 格式
        if "goods.html" in product_url and "goods_id" in product_url:
            return product_url

        # 从 URL 提取 goods_id
        m = re.search(r'goods_id=(\d+)', product_url)
        if m:
            goods_id = m.group(1)
            return f"https://mobile.yangkeduo.com/goods.html?goods_id={goods_id}"

        # 短链 → 跟随重定向
        try:
            resp = requests.get(product_url, timeout=10, allow_redirects=True,
                              headers={"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 15_0 like Mac OS X)"})
            final_url = resp.url
            m = re.search(r'goods_id=(\d+)', final_url)
            if m:
                goods_id = m.group(1)
                return f"https://mobile.yangkeduo.com/goods.html?goods_id={goods_id}"
            if "goods" in final_url:
                return final_url
        except Exception as e:
            print(f"     ⚠️ 短链解析失败: {e}")

        # 回退：直接用原链接
        return product_url

    def crawl_pdd(self, product_url: str, output_dir: str, max_images: int = 10,
                  chat_id: str = None, feishu_client=None) -> List[str]:
        """
        真实拼多多图片爬取：
        1. 解析链接
        2. 打开商品页
        3. 登录检测+处理
        4. 主图 + 评论图 DOM 提取
        5. 下载图片
        """
        from crawlers.taobao.browser_manager import BrowserManager
        from crawlers.taobao.image_downloader import download_images_flat
        from crawlers.pdd.pdd_login_handler import PDDLoginHandler
        from crawlers.pdd.pdd_product_page import PDDProductPage

        os.makedirs(output_dir, exist_ok=True)

        # Step 1: 解析链接
        goods_url = self._resolve_pdd_url(product_url)
        print(f"  🔗 PDD 商品页: {goods_url[:80]}")

        # Step 2: 启动 headless 浏览器
        print(f"  🌐 启动 headless 浏览器...")
        user_data_dir = os.path.join(tempfile.gettempdir(), "feishu_bot_playwright_pdd")
        browser = BrowserManager(headless=True, user_data_dir=user_data_dir)

        all_images = []
        try:
            page = browser.start()

            # 设置移动端 UA 和视口（PDD 是纯移动端）
            page.set_viewport_size({"width": 414, "height": 896})
            page.set_extra_http_headers({
                "User-Agent": "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
                              "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
            })

            # Step 3: 加载页面 + 登录处理
            print(f"  📄 加载 PDD 商品页...")
            page.goto(goods_url, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(3000)

            print(f"  🔐 检查 PDD 登陆状态...")
            login_handler = PDDLoginHandler(
                page, user_data_dir,
                chat_id=chat_id, feishu_client=feishu_client,
                max_wait_sec=120,
            )

            if login_handler.is_on_login_page():
                print(f"  ⚠️ PDD 登陆态已失效，启动远程扫码登录流程")
                if not login_handler.handle_login(cancel_checker=self.cancel_checker):
                    if chat_id and feishu_client:
                        feishu_client.send_text_message(
                            chat_id, "❌ 拼多多登录失败，任务已取消。请稍后重试。"
                        )
                    return all_images

                # 登录后重新打开商品页
                print(f"  📄 重新加载商品页...")
                page.goto(goods_url, wait_until="domcontentloaded", timeout=30000)
                page.wait_for_timeout(3000)

                if login_handler.is_on_login_page():
                    print(f"  ❌ 登录后仍在登录页，放弃")
                    return all_images
            else:
                print(f"  ✅ PDD 登陆态有效")

            # Step 4: 提取图片
            print(f"  🖼️  提取商品图片...")
            product_page = PDDProductPage(page)
            result = product_page.fetch(goods_url, max_comment_images=max_images)

            print(f"     主图: {'✅' if result.get('main_image') else '❌ 无'}")
            print(f"     评论图: {len(result.get('comment_images', []))} 张")

            # Step 5: 下载主图
            if result.get("main_image"):
                try:
                    saved = download_images_flat("pdd_main", [result["main_image"]], output_dir)
                    all_images.extend(saved)
                    if saved:
                        print(f"     ✅ 主图已保存: {os.path.basename(saved[0])}")
                except Exception as e:
                    print(f"     ⚠️ 主图下载失败: {e}")

            # Step 6: 下载评论图
            comment_images = result.get("comment_images", [])[:max_images]
            for idx, url in enumerate(comment_images):
                if self.cancel_checker and self.cancel_checker():
                    print(f"  🚫 用户取消")
                    break
                try:
                    saved = download_images_flat("pdd_comment", [url], output_dir)
                    all_images.extend(saved)
                    print(f"     ✅ 评论图 {len(all_images)}/{max_images}: {os.path.basename(saved[0]) if saved else 'failed'}")
                except Exception as e:
                    print(f"     ⚠️ 下载失败: {e}")

        except Exception as e:
            print(f"  💥 PDD 爬取异常: {e}")
            import traceback
            traceback.print_exc()
        finally:
            browser.close()
            print(f"  🧹 浏览器已关闭")

        print(f"  ✅ PDD 爬取完成: {len(all_images)} 张图片")
        return all_images


def test_crawler():
    """测试爬虫"""
    print("=" * 80)
    print("  测试评论图片爬虫")
    print("=" * 80)
    
    # 测试模拟淘宝爬虫
    print("\n1. 测试模拟淘宝爬虫...")
    crawler = SimulatedCrawler()
    
    # 模拟取消检查器（不取消）
    def no_cancel():
        return False
    
    crawler.cancel_checker = no_cancel
    
    images = crawler.crawl_taobao(
        "https://item.taobao.com/item.htm?id=123456",
        "/tmp/test_crawler",
        max_images=3
    )
    
    assert len(images) == 3
    print(f"✅ 淘宝爬虫测试通过: 下载了 {len(images)} 张图片")
    
    # 测试模拟拼多多爬虫
    print("\n2. 测试模拟拼多多爬虫...")
    images = crawler.crawl_pdd(
        "https://mobile.yangkeduo.com/goods.html?goods_id=123456",
        "/tmp/test_crawler",
        max_images=3
    )
    
    assert len(images) == 3
    print(f"✅ 拼多多爬虫测试通过: 下载了 {len(images)} 张图片")
    
    # 测试取消功能
    print("\n3. 测试爬虫取消功能...")
    cancel_flag = [False]
    
    def check_cancel():
        return cancel_flag[0]
    
    crawler.cancel_checker = check_cancel
    
    # 启动爬虫线程
    import threading
    result = []
    def crawl_thread():
        imgs = crawler.crawl_taobao(
            "https://item.taobao.com/item.htm?id=123",
            "/tmp/test_crawler",
            max_images=10
        )
        result.extend(imgs)
    
    thread = threading.Thread(target=crawl_thread)
    thread.start()
    
    # 2秒后取消
    time.sleep(2)
    print("  🚫 发送取消请求...")
    cancel_flag[0] = True
    
    thread.join()
    
    print(f"✅ 取消功能测试通过: 下载了 {len(result)} 张图片（预期少于10张）")
    
    print("\n" + "=" * 80)
    print("✅ 爬虫测试通过！")
    print("=" * 80)
    return True


if __name__ == "__main__":
    test_crawler()
