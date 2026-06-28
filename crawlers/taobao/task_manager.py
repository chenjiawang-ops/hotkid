from pathlib import Path
from crawlers.taobao.task_config import TaskConfig
from crawlers.taobao.task_result import TaskResult
from crawlers.taobao.browser_manager import BrowserManager
from crawlers.taobao.taobao_product_page import TaobaoProductPage
from crawlers.taobao.taobao_comment_page import TaobaoCommentPage
from crawlers.taobao.product_parser import parse_product
from crawlers.taobao.comment_parser import parse_comments
from crawlers.taobao.json_exporter import export_json
from crawlers.taobao.csv_exporter import export_csv
from crawlers.taobao.excel_exporter import export_excel
from crawlers.taobao.paths import ensure_task_output_dir
from crawlers.taobao.share_link import resolve_taobao_share_url


class TaskManager:
    def run(self, config: TaskConfig) -> TaskResult:
        out_dir = ensure_task_output_dir(config.output_dir)
        try:
            resolved_url, item_id = resolve_taobao_share_url(config.product_url)
        except Exception as e:
            return TaskResult(ok=False, message=f"分享链接解析失败：{e}", output_dir=str(out_dir))

        browser = BrowserManager(headless=False, user_data_dir=config.user_data_dir)
        try:
            page = browser.start()
            product_page = TaobaoProductPage(page)
            comment_page = TaobaoCommentPage(page)

            product_page.open(resolved_url)
            if not product_page.wait_for_login():
                return TaskResult(
                    ok=False,
                    message="请先在弹出的浏览器中完成淘宝登录，然后重新开始采集。",
                    output_dir=str(out_dir),
                )

            raw_product = product_page.parse_basic_info()
            comment_page.open_comments()
            raw_comments = comment_page.collect_comments(
                limit=config.max_comments,
                only_with_images=config.only_with_images,
            )

            product = parse_product(resolved_url, raw_product)
            comments = parse_comments(raw_comments)

            export_json(product, comments, str(Path(out_dir) / "result.json"))
            export_csv(comments, str(Path(out_dir) / "comments.csv"))
            export_excel(comments, str(Path(out_dir) / "comments.xlsx"))

            msg = (
                f"任务完成，输出目录：{out_dir}；"
                f"item_id：{item_id or '-'}；"
                f"商品标题：{product.title or '-'}；评论数：{len(comments)}"
            )
            return TaskResult(
                ok=True,
                message=msg,
                product=product,
                comments=comments,
                output_dir=str(out_dir),
            )
        except Exception as e:
            return TaskResult(ok=False, message=f"任务失败：{e}", output_dir=str(out_dir))
        finally:
            browser.close()
