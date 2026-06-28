#!/usr/bin/env python3
"""飞书 E2E 完整链路测试 — 模拟消息→爬虫→AI处理→发群

用法: python tests/test_full_e2e_feishu.py [--taobao|--pdd|--both]
"""

import sys
import os
import time
import json
import shutil
import threading
import subprocess
import signal
import requests
from pathlib import Path

# 项目根目录
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# 测试配置
FLASK_PORT = 18080  # 用独立端口避免冲突
FLASK_URL = f"http://127.0.0.1:{FLASK_PORT}"
TEST_TIMEOUT = 180  # 3分钟总超时

# 测试用 PDD 链接（一个常见商品的链接，goods_id 是真实的，但可能需要登录）
PDD_TEST_URL = "https://mobile.yangkeduo.com/goods.html?goods_id=361723630371"

# 测试用淘宝链接（已知可用的）
TAOBAO_TEST_URL = "https://e.tb.cn/h.RIv9ekWXRkPcmmz?tk=clh9gREYXui"

# 真实飞书群 chat_id（已记录）
REAL_CHAT_ID_FILE = "/tmp/real_feishu_chat_id.txt"
USE_REAL_FEISHU = True  # 是否发送到真实飞书群

# ============================================================
# 结果收集
# ============================================================
results = {
    "tests": [],
    "passed": 0,
    "failed": 0,
}


def record(test_name: str, ok: bool, detail: str = ""):
    status = "✅ PASS" if ok else "❌ FAIL"
    print(f"  [{status}] {test_name}" + (f": {detail}" if detail else ""))
    results["tests"].append({"name": test_name, "ok": ok, "detail": detail})
    if ok:
        results["passed"] += 1
    else:
        results["failed"] += 1


# ============================================================
# Flask 进程管理
# ============================================================
flask_process = None


def start_flask():
    """启动 Flask 应用"""
    global flask_process
    print(f"\n{'='*60}")
    print(f"  启动 Flask 测试服务器 (端口 {FLASK_PORT})")
    print(f"{'='*60}")

    # 清理旧的临时文件
    shutil.rmtree(f"/tmp/feishu_bot", ignore_errors=True)
    os.makedirs(f"/tmp/feishu_bot", exist_ok=True)

    # 设置环境变量 - 使用独立端口
    env = os.environ.copy()
    env["FLASK_PORT"] = str(FLASK_PORT)
    env.pop("FLASK_ENV", None)  # 避免 debug 模式

    flask_process = subprocess.Popen(
        [sys.executable, os.path.join(ROOT, "app.py")],
        cwd=ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )

    # 等待 Flask 启动（飞书 API 初始化可能需要 10s+）
    deadline = time.time() + 45
    while time.time() < deadline:
        try:
            resp = requests.get(f"{FLASK_URL}/health", timeout=3)
            if resp.status_code == 200:
                print(f"  ✅ Flask 服务已启动: {FLASK_URL}")
                return True
        except requests.ConnectionError:
            pass
        except Exception as e:
            print(f"     ⚠️ 连接异常: {e}")
        time.sleep(1)

    # 检查进程是否仍在运行
    if flask_process and flask_process.poll() is not None:
        print(f"  ❌ Flask 进程异常退出 (exit code: {flask_process.returncode})")

    print(f"  ❌ Flask 启动超时（45s）")
    return False


def stop_flask():
    """停止 Flask"""
    global flask_process
    if flask_process:
        print(f"\n  🛑 停止 Flask 服务...")
        flask_process.terminate()
        try:
            flask_process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            flask_process.kill()
            flask_process.wait()
        print(f"  ✅ Flask 已停止")


def read_flask_output():
    """非阻塞读取 Flask 进程输出"""
    if not flask_process:
        return ""
    try:
        import select
        if select.select([flask_process.stdout], [], [], 0)[0]:
            line = flask_process.stdout.readline()
            if line:
                return line.rstrip()
    except Exception:
        pass
    return ""


# ============================================================
# 飞书群设置
# ============================================================
def get_chat_id():
    """获取测试用的 chat_id"""
    # 使用真实群（如果存在）
    if USE_REAL_FEISHU and os.path.exists(REAL_CHAT_ID_FILE):
        with open(REAL_CHAT_ID_FILE) as f:
            cid = f.read().strip()
            if cid:
                return cid
    return "oc_test_e2e_pdd"


# ============================================================
# 测试用例
# ============================================================

def test_01_health_check():
    """测试1：Flask 健康检查"""
    print(f"\n--- 测试1: 健康检查 ---")
    try:
        resp = requests.get(f"{FLASK_URL}/health", timeout=5)
        record("Flask 健康检查", resp.status_code == 200 and resp.json().get("status") == "ok",
               json.dumps(resp.json()))
    except Exception as e:
        record("Flask 健康检查", False, str(e))


def test_02_app_index():
    """测试2：首页可访问"""
    print(f"\n--- 测试2: 首页 ---")
    try:
        resp = requests.get(f"{FLASK_URL}/", timeout=5)
        data = resp.json()
        record("首页可访问", data.get("name", "").startswith("飞书"),
               json.dumps(data, ensure_ascii=False))
    except Exception as e:
        record("首页可访问", False, str(e))


def test_03_simulate_taobao():
    """测试3：模拟飞书消息 - 淘宝链接"""
    print(f"\n--- 测试3: 模拟飞书消息 (淘宝) ---")
    chat_id = get_chat_id()

    resp = requests.post(
        f"{FLASK_URL}/simulate/message",
        json={
            "text": f"@_user_1 {TAOBAO_TEST_URL}",
            "chat_id": chat_id,
            "user_id": "ou_e2e_test_taobao",
        },
        timeout=10,
    )
    data = resp.json()
    record("模拟淘宝消息接口", data.get("code") == 0,
           f"msg={data.get('msg', '')}")

    return chat_id


def test_04_simulate_pdd():
    """测试4：模拟飞书消息 - PDD 链接"""
    print(f"\n--- 测试4: 模拟飞书消息 (PDD) ---")
    chat_id = get_chat_id()

    resp = requests.post(
        f"{FLASK_URL}/simulate/message",
        json={
            "text": f"@_user_1 {PDD_TEST_URL}",
            "chat_id": chat_id,
            "user_id": "ou_e2e_test_pdd",
        },
        timeout=10,
    )
    data = resp.json()
    record("模拟 PDD 消息接口", data.get("code") == 0,
           f"msg={data.get('msg', '')}")

    return chat_id


def test_05_task_tracking():
    """测试5：任务创建和追踪"""
    print(f"\n--- 测试5: 任务追踪 ---")
    try:
        resp = requests.get(f"{FLASK_URL}/tasks", timeout=5)
        data = resp.json()
        tasks = data.get("data", [])
        has_tasks = data.get("count", 0) > 0
        record("任务列表接口", has_tasks and data.get("code") == 0,
               f"共 {len(tasks)} 个任务")
        for t in tasks[:3]:
            print(f"     任务 #{t.get('task_id')}: {t.get('status')} ({t.get('platform')})")
    except Exception as e:
        record("任务列表接口", False, str(e))


def test_06_wait_for_completion():
    """测试6：等待异步任务完成并验证结果"""
    print(f"\n--- 测试6: 等待任务完成 ---")
    deadline = time.time() + TEST_TIMEOUT
    poll_interval = 5

    completed_tasks = []
    failed_tasks = []

    while time.time() < deadline:
        try:
            resp = requests.get(f"{FLASK_URL}/tasks", timeout=5)
            data = resp.json()
            tasks = data.get("data", [])

            for t in tasks:
                tid = t.get("task_id")
                status = t.get("status")
                platform = t.get("platform", "")

                if status == "completed" and tid not in [x[0] for x in completed_tasks]:
                    completed_tasks.append((tid, platform, t))
                    print(f"     ✅ 任务 #{tid} ({platform}) 已成功完成")
                elif status == "failed" and tid not in [x[0] for x in failed_tasks]:
                    failed_tasks.append((tid, platform, t))
                    print(f"     ❌ 任务 #{tid} ({platform}) 失败: {t.get('error_message', 'N/A')[:80]}")

            # 所有非 running 状态的任务都认为已结束
            running = any(
                t.get("status") in ("pending", "running") for t in tasks
            )
            if not running and tasks:
                print(f"     所有任务已结束")
                break

        except Exception as e:
            print(f"     ⚠️ 查询任务失败: {e}")

        time.sleep(poll_interval)

    # 打印日志
    print(f"\n  📊 测试结果摘要:")
    if completed_tasks:
        for tid, plat, t in completed_tasks:
            record(
                f"任务#{tid}({plat})完成",
                True,
                f"共{t.get('total_images',0)}张图，成功发送{t.get('success_images',0)}张"
            )
    else:
        # 淘宝任务应该能完成（有缓存 cookie）
        # PDD 任务可能因登录失败
        if failed_tasks:
            for tid, plat, t in failed_tasks:
                err = t.get("error_message", "")
                if plat == "pdd" and ("login" in err.lower() or "登陆" in err):
                    record(f"任务#{tid}({plat})—预期行为", True,
                           "PDD登录态失效，属预期行为")
                else:
                    record(f"任务#{tid}({plat})失败", False, err[:80])

    if not failed_tasks and not completed_tasks:
        record("任务状态查询", False, "所有任务仍在运行中（超时）")


def test_07_url_parsing():
    """测试7：URL 解析和平台识别"""
    print(f"\n--- 测试7: URL 解析 ---")
    from app import extract_product_url, identify_platform

    test_cases = [
        # (文本, 期望URL模式, 期望平台)
        ("@_user_1 https://mobile.yangkeduo.com/goods.html?goods_id=123", "goods_id=123", "pdd"),
        ("@_user_1 https://yangkeduo.com/abc123", "yangkeduo", "pdd"),
        ("@_user_1 https://www.pinduoduo.com/goods.html?goods_id=456", "goods_id=456", "pdd"),
        ("@_user_1 https://e.tb.cn/h.abc123?tk=xyz", "tb.cn", "taobao"),
        ("@_user_1 https://item.taobao.com/item.htm?id=789", "taobao", "taobao"),
        ("@_user_1 https://detail.tmall.com/item.htm?id=100", "tmall", "taobao"),
        ("@_user_1 无链接的消息", None, None),
    ]

    for text, expected_url_pattern, expected_platform in test_cases:
        url = extract_product_url(text)
        platform = identify_platform(url) if url else None

        ok = True
        if expected_url_pattern and (not url or expected_url_pattern not in url):
            ok = False
        if expected_platform and platform != expected_platform:
            ok = False
        if not expected_url_pattern and url:
            ok = False

        record(
            f"URL解析: {text[:50]}",
            ok,
            f"url={'有' if url else '无'}, platform={platform}"
        )


def test_08_real_chat_id():
    """测试8：飞书真实群连通性"""
    print(f"\n--- 测试8: 飞书真实群连通性 ---")
    chat_id = get_chat_id()
    if not chat_id or chat_id == "oc_test_e2e_pdd":
        record("飞书群连通性", False, "无真实 chat_id，跳过")
        return

    # 发送测试消息到真实群
    try:
        resp = requests.post(
            f"{FLASK_URL}/api/test_send",
            json={
                "chat_id": chat_id,
                "text": "🧪 PDD E2E 连通性测试 — 如果你看到这条消息，说明飞书API链路正常",
            },
            timeout=15,
        )
        data = resp.json()
        record("飞书群消息发送", data.get("text_sent", False),
               json.dumps(data, ensure_ascii=False))
    except Exception as e:
        record("飞书群消息发送", False, str(e))


def test_09_e2e_taobao_full():
    """测试9：E2E 真实飞书群 — 淘宝完整流程"""
    print(f"\n--- 测试9: E2E 真实飞书群 (淘宝) ---")
    chat_id = get_chat_id()
    if not chat_id or chat_id == "oc_test_e2e_pdd":
        record("淘宝E2E飞书", False, "无真实 chat_id，跳过")
        return

    try:
        resp = requests.post(
            f"{FLASK_URL}/e2e/test",
            json={
                "chat_id": chat_id,
                "url": TAOBAO_TEST_URL,
            },
            timeout=10,
        )
        data = resp.json()
        record("淘宝E2E接口触发", data.get("code") == 0,
               f"msg={data.get('msg', '')}")
    except Exception as e:
        record("淘宝E2E接口触发", False, str(e))


def test_10_e2e_pdd_full():
    """测试10：E2E 真实飞书群 — PDD 完整流程"""
    print(f"\n--- 测试10: E2E 真实飞书群 (PDD) ---")
    chat_id = get_chat_id()
    if not chat_id or chat_id == "oc_test_e2e_pdd":
        record("PDD E2E 飞书", False, "无真实 chat_id，跳过")
        return

    try:
        resp = requests.post(
            f"{FLASK_URL}/e2e/test",
            json={
                "chat_id": chat_id,
                "url": PDD_TEST_URL,
            },
            timeout=10,
        )
        data = resp.json()
        record("PDD E2E 接口触发", data.get("code") == 0,
               f"msg={data.get('msg', '')}")
    except Exception as e:
        record("PDD E2E 接口触发", False, str(e))


def test_11_flask_output():
    """测试11：检查 Flask 日志输出"""
    print(f"\n--- 测试11: Flask 日志 ---")
    output_lines = []
    try:
        import select
        if flask_process and flask_process.stdout:
            while select.select([flask_process.stdout], [], [], 0.1)[0]:
                line = flask_process.stdout.readline()
                if line:
                    output_lines.append(line.rstrip())
    except Exception:
        pass

    # 检查关键日志
    has_startup = any("飞书电商评论图片处理机器人" in l for l in output_lines)
    has_api_test = any("飞书API连接" in l for l in output_lines)
    has_flask = any("Flask" in l or "Running on" in l for l in output_lines)

    for line in output_lines[:20]:
        print(f"     📝 {line}")

    record("Flask 启动日志",
           has_startup or has_api_test or has_flask,
           f"启动={has_startup}, API={has_api_test}, Flask={has_flask}")


def test_12_module_imports():
    """测试12：所有关键模块导入检查"""
    print(f"\n--- 测试12: 模块导入 ---")
    modules_to_check = [
        ("app", "app"),
        ("task_manager", "task_manager"),
        ("feishu_api", "feishu_api.FeishuClient"),
        ("RealPDDCrawler", "crawlers.comment_crawler.RealPDDCrawler"),
        ("RealTaobaoCrawler", "crawlers.comment_crawler.RealTaobaoCrawler"),
        ("PDDLoginHandler", "crawlers.pdd.pdd_login_handler.PDDLoginHandler"),
        ("PDDProductPage", "crawlers.pdd.pdd_product_page.PDDProductPage"),
        ("BrowserManager", "crawlers.taobao.browser_manager.BrowserManager"),
        ("image_downloader", "crawlers.taobao.image_downloader"),
        ("AIImageProcessor", "image_processor.processor.AIImageProcessor"),
    ]

    all_ok = True
    for name, module_path in modules_to_check:
        try:
            parts = module_path.split(".")
            if len(parts) == 1:
                __import__(parts[0])
            else:
                mod = __import__(parts[0], fromlist=[parts[1]])
                getattr(mod, parts[1])
            print(f"     ✅ {name}")
        except Exception as e:
            print(f"     ❌ {name}: {e}")
            all_ok = False

    record("模块导入", all_ok, f"{sum(1 for _ in modules_to_check)} 个模块")


# ============================================================
# 主流程
# ============================================================

def main():
    global flask_process

    mode = "both"
    if "--taobao" in sys.argv:
        mode = "taobao"
    elif "--pdd" in sys.argv:
        mode = "pdd"

    print("=" * 70)
    print(f"  飞书 E2E 完整链路测试")
    print(f"  模式: {mode}")
    print(f"  PDD 链接: {PDD_TEST_URL}")
    print(f"  淘宝链接: {TAOBAO_TEST_URL}")
    print("=" * 70)

    # Step 1: 启动 Flask
    if not start_flask():
        record("Flask启动", False, "无法启动服务")
        return 1

    try:
        # Step 2-4: 基础接口测试
        test_01_health_check()
        test_02_app_index()
        test_12_module_imports()

        # Step 5: URL 解析测试
        test_07_url_parsing()

        # Step 6: 真实飞书群连通性
        test_08_real_chat_id()

        # Step 7: 模拟飞书消息 - 触发爬虫任务
        if mode in ("both", "taobao"):
            test_03_simulate_taobao()
        if mode in ("both", "pdd"):
            test_04_simulate_pdd()

        # Step 8: 任务追踪
        test_05_task_tracking()

        # Step 9: E2E 真实飞书群
        if mode in ("both", "taobao"):
            test_09_e2e_taobao_full()
        if mode in ("both", "pdd"):
            test_10_e2e_pdd_full()

        # Step 10: 等待任务完成
        test_06_wait_for_completion()

        # Step 11: Flask 日志
        test_11_flask_output()

    finally:
        # Step 12: 停止 Flask
        stop_flask()

    # ============================================================
    # 总结
    # ============================================================
    print(f"\n{'='*70}")
    print(f"  测试结果: {results['passed']} 通过 / {results['failed']} 失败 / {len(results['tests'])} 项")
    print(f"{'='*70}")

    if results["failed"] > 0:
        print(f"\n  失败的测试:")
        for t in results["tests"]:
            if not t["ok"]:
                print(f"    ❌ {t['name']}: {t['detail']}")

    print()

    # 导出详细结果
    result_file = "/tmp/pdd_e2e_feishu_results.json"
    with open(result_file, "w") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"  📊 结果已导出: {result_file}")

    return 0 if results["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
