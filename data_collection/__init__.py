"""
数据采集模块
============
包含图书馆座位爬虫、空闲教室爬虫、问卷数据导入。
所有爬虫遵循「低频次温和采集」原则。
"""
import time
import random
import logging
from datetime import datetime

import requests
from bs4 import BeautifulSoup

from config import CRAWL_INTERVAL, DAILY_CRAWL_LIMIT, USER_AGENTS

logger = logging.getLogger(__name__)


class GentleCrawler:
    """
    温和爬虫基类
    ============
    - 每次请求间隔 >= CRAWL_INTERVAL 秒
    - User-Agent 轮换
    - 每日同一域名的请求数控制在 DAILY_CRAWL_LIMIT 以内
    """

    def __init__(self, base_url, domain=""):
        self.base_url = base_url
        self.domain = domain
        self._request_count = 0
        self._last_request_time = 0

    def _wait(self):
        """遵守请求间隔"""
        elapsed = time.time() - self._last_request_time
        if elapsed < CRAWL_INTERVAL:
            time.sleep(CRAWL_INTERVAL - elapsed)
        self._last_request_time = time.time()

    def _get_headers(self):
        """轮换 User-Agent"""
        return {
            "User-Agent": random.choice(USER_AGENTS),
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "zh-CN,zh;q=0.9",
        }

    def fetch(self, url, retries=2):
        """
        安全爬取函数
        - 仅爬取公开页面（无需登录）
        - 失败时自动重试，最多 retries 次
        """
        if self._request_count >= DAILY_CRAWL_LIMIT:
            logger.warning(f"当日爬取次数已达上限（{DAILY_CRAWL_LIMIT}次），跳过本次请求")
            return None

        self._wait()

        for attempt in range(retries + 1):
            try:
                resp = requests.get(
                    url,
                    headers=self._get_headers(),
                    timeout=10,
                )
                resp.raise_for_status()
                self._request_count += 1
                logger.info(f"爬取成功: {url}")
                return resp.text

            except requests.RequestException as e:
                logger.warning(f"爬取失败（第{attempt + 1}次）: {url} - {e}")
                if attempt < retries:
                    time.sleep(2)
                else:
                    logger.error(f"爬取彻底失败: {url}")

        return None

    def parse_seat_html(self, html):
        """
        解析图书馆座位 HTML → 结构化列表
        （该函数需要根据实际目标网站的 HTML 结构调整）
        
        返回: [
            {
                'timestamp': '2026-06-22 10:00:00',
                'floor': '2F',
                'area': '自习区A',
                'total_seats': 100,
                'occupied': 65,
                'available': 35,
                'occupancy_rate': 0.65,
            },
            ...
        ]
        """
        records = []
        soup = BeautifulSoup(html, 'lxml')
        now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        # ===== 示例解析逻辑（需根据实际页面结构调整）=====
        # 假设页面中每个区域在一个 <div class="seat-area"> 中
        for area_div in soup.select('.seat-area'):
            record = {
                'timestamp': now,
                'floor': area_div.get('data-floor', '未知'),
                'area': area_div.get('data-area', '未知'),
                'total_seats': int(area_div.get('data-total', 0)),
                'occupied': int(area_div.get('data-occupied', 0)),
                'available': int(area_div.get('data-available', 0)),
            }
            record['occupancy_rate'] = round(
                record['occupied'] / max(record['total_seats'], 1), 4
            )
            records.append(record)

        return records

    def parse_classroom_html(self, html):
        """
        解析空闲教室 HTML → 结构化列表
        （该函数需要根据实际目标网站的 HTML 结构调整）
        
        返回: [
            {
                'timestamp': '2026-06-22 10:00:00',
                'building': '天山堂',
                'room': 'B201',
                'capacity': 120,
                'is_free': True,
                'current_status': '空闲',
            },
            ...
        ]
        """
        records = []
        soup = BeautifulSoup(html, 'lxml')
        now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        # ===== 示例解析逻辑（需根据实际页面结构调整）=====
        for room_tr in soup.select('.classroom-row'):
            record = {
                'timestamp': now,
                'building': room_tr.get('data-building', '未知'),
                'room': room_tr.get('data-room', '未知'),
                'capacity': int(room_tr.get('data-capacity', 0)),
                'is_free': room_tr.get('data-status') == 'free',
                'current_status': '空闲' if room_tr.get('data-status') == 'free' else '占用',
            }
            records.append(record)

        return records


def run_seat_crawl():
    """执行一次图书馆座位爬取"""
    from config import TARGETS

    target = TARGETS.get('library_seat', {})
    if not target.get('enabled') or not target.get('url'):
        logger.info("图书馆座位爬虫未启用，跳过")
        return []

    crawler = GentleCrawler(target['url'])
    html = crawler.fetch(target['url'])
    if html is None:
        return []

    records = crawler.parse_seat_html(html)
    logger.info(f"爬取到 {len(records)} 条座位记录")
    return records


def run_classroom_crawl():
    """执行一次空闲教室爬取"""
    from config import TARGETS

    target = TARGETS.get('classroom', {})
    if not target.get('enabled') or not target.get('url'):
        logger.info("空闲教室爬虫未启用，跳过")
        return []

    crawler = GentleCrawler(target['url'])
    html = crawler.fetch(target['url'])
    if html is None:
        return []

    records = crawler.parse_classroom_html(html)
    logger.info(f"爬取到 {len(records)} 条教室记录")
    return records
