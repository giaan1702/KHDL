import json
import asyncio
import random
from pathlib import Path

import pandas as pd
from playwright.async_api import async_playwright
from playwright_stealth import Stealth

# -----------------------------
# CẤU HÌNH CHẠY
# -----------------------------
TARGET_ITEMS = 1500
BASE_URL = "https://alonhadat.com.vn/can-ban-nha/da-nang"
OUTPUT_FILE = "../raw_data/alonhadat_nha_1500.csv"
STATE_FILE = "../raw_data/alonhadat_nha_1500_state.json"

START_PAGE = 1
HEADLESS = False

MAX_PAGE_RETRIES = 6
MAX_CONSEC_EMPTY_PAGES = 6
WAIT_BETWEEN_PAGES_MS = (1800, 3500)
WAIT_AFTER_GOTO_MS = (1200, 2600)

# Nếu True: khi nghi ngờ dính CAPTCHA sẽ yêu cầu bạn nhấn Enter sau khi giải xong
MANUAL_CAPTCHA_CONFIRM = True

COLUMNS = [
    "URL",
    "Tieu_De",
    "Gia_Ban",
    "Loai_Hinh",
    "Dien_Tich",
    "Kich_Thuoc_Va_Huong",
    "Duong_Rong",
    "So_Tang",
    "So_Phong_Ngu",
    "Phuong",
]

def load_checkpoint_data(output_file: str):
    output_path = Path(output_file)
    if not output_path.exists():
        return [], set()

    try:
        old_df = pd.read_csv(output_path).fillna("")
        records = old_df.to_dict("records")
        known_urls = {
            str(url).strip()
            for url in old_df.get("URL", pd.Series(dtype=str)).tolist()
            if str(url).strip()
        }
        print(f"📂 Nạp dữ liệu cũ: {len(records)} dòng từ {output_file}")
        return records, known_urls
    except Exception as error:
        print(f"⚠️ Không đọc được file cũ {output_file}: {error}")
        return [], set()


def load_next_page_from_state(default_start_page: int, state_file: str):
    state_path = Path(state_file)
    if not state_path.exists():
        return default_start_page

    try:
        state = json.loads(state_path.read_text(encoding="utf-8"))
        next_page = int(state.get("next_page", default_start_page))
        print(f"📌 Resume theo state: bắt đầu từ trang {next_page}")
        return max(default_start_page, next_page)
    except Exception as error:
        print(f"⚠️ Không đọc được state file {state_file}: {error}")
        return default_start_page


def save_checkpoint(records, output_file: str, state_file: str, next_page: int):
    df = pd.DataFrame(records)
    for col in COLUMNS:
        if col not in df.columns:
            df[col] = None
    df = df[COLUMNS]
    df.to_csv(output_file, index=False, encoding="utf-8-sig")

    state = {
        "next_page": next_page,
        "saved_rows": int(len(df)),
        "output_file": output_file,
    }
    Path(state_file).write_text(
        json.dumps(state, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def build_candidate_urls(base_url: str, page_number: int):
    if page_number == 1:
        return [base_url]

    return [
        f"{base_url}/trang-{page_number}",
        f"{base_url}/trang-{page_number}.html",
        f"{base_url}/trang--{page_number}.html",
    ]


async def fetch_items_on_current_page(page):
    return await page.eval_on_selector_all(
        "article.property-item",
        """
        (items) => items.map((item) => {
            const txt = (selector) => {
                const value = item.querySelector(selector)?.textContent;
                return value ? value.replaceAll(String.fromCharCode(10), ' ').trim() : null;
            };
            const href = item.querySelector('a.link')?.getAttribute('href') ?? null;
            return {
                URL: href ? `https://alonhadat.com.vn${href}` : null,
                Tieu_De: txt('h3.property-title'),
                Gia_Ban: txt('span.price'),
                Loai_Hinh: 'Nhà',
                Dien_Tich: txt('span.area'),
                Kich_Thuoc_Va_Huong: txt('span.size'),
                Duong_Rong: txt('span.street-width'),
                So_Tang: txt('span.floors'),
                So_Phong_Ngu: txt('span.bedroom'),
                Phuong: txt("p.new-address span[itemprop='addressLocality']")
            }
        })
        """,
    )



async def likely_captcha(page):
    captcha_hint_count = await page.locator(
        "text=CAPTCHA, text=Mã bảo vệ, text=Nhập mã, iframe[src*='captcha'], img[src*='captcha']"
    ).count()
    return captcha_hint_count > 0


async def go_to_valid_url_and_collect(page, candidate_urls):
    for url in candidate_urls:
        try:
            response = await page.goto(url, wait_until="domcontentloaded", timeout=60000)
            status = response.status if response else "N/A"
            print(f"🔗 Thử URL: {url} | status={status}")

            await page.wait_for_timeout(random.randint(*WAIT_AFTER_GOTO_MS))
            article_count = await page.locator("article.property-item").count()

            if article_count > 0:
                items = await fetch_items_on_current_page(page)
                return url, items
        except Exception:
            continue

    return None, []


async def scrape_house_items(
    target_items=TARGET_ITEMS,
    start_page=START_PAGE,
    output_file=OUTPUT_FILE,
    state_file=STATE_FILE,
):
    scraped_data, known_urls = load_checkpoint_data(output_file)
    current_page = load_next_page_from_state(start_page, state_file)
    consecutive_empty_pages = 0

    if len(scraped_data) >= target_items:
        print(f"✅ Dữ liệu đã đủ {len(scraped_data)}/{target_items}. Không cần crawl thêm.")
        return scraped_data

    stealth = Stealth()

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=HEADLESS)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            viewport={"width": 1920, "height": 1080},
        )

        async def block_heavy_resources(route):
            if route.request.resource_type in {"media", "font"}:
                await route.abort()
            else:
                await route.continue_()

        await context.route("**/*", block_heavy_resources)

        page = await context.new_page()
        await stealth.apply_stealth_async(page)

        print(f"🚀 BẮT ĐẦU CRAWL NHÀ | Mục tiêu: {target_items} mẫu")
        print(f"📊 Hiện có sẵn: {len(scraped_data)} mẫu | Bắt đầu từ trang: {current_page}")

        while len(scraped_data) < target_items:
            print(f"\n⏳ Trang {current_page} | Tổng hiện tại: {len(scraped_data)}/{target_items}")
            candidate_urls = build_candidate_urls(BASE_URL, current_page)

            page_items = []
            used_url = None

            for attempt in range(1, MAX_PAGE_RETRIES + 1):
                used_url, page_items = await go_to_valid_url_and_collect(page, candidate_urls)

                if page_items:
                    break

                captcha_now = await likely_captcha(page)
                print(
                    f"⚠️ Trang {current_page} chưa lấy được dữ liệu (lần {attempt}/{MAX_PAGE_RETRIES})."
                )

                if captcha_now:
                    print("🧩 Phát hiện dấu hiệu CAPTCHA.")
                    if MANUAL_CAPTCHA_CONFIRM:
                        input("👉 Hãy giải CAPTCHA trên trình duyệt, rồi nhấn Enter để bot thử lại...")
                    else:
                        print("⏱️ Chờ 20 giây để bạn giải CAPTCHA...")
                        await page.wait_for_timeout(20000)
                else:
                    wait_ms = random.randint(5000, 9000)
                    print(f"⏱️ Chờ {wait_ms / 1000:.1f}s rồi thử lại cùng trang...")
                    await page.wait_for_timeout(wait_ms)

            if not page_items:
                consecutive_empty_pages += 1
                print(
                    f"🚧 Bỏ qua trang {current_page} sau {MAX_PAGE_RETRIES} lần thử thất bại. "
                    f"Empty liên tiếp: {consecutive_empty_pages}/{MAX_CONSEC_EMPTY_PAGES}"
                )

                save_checkpoint(scraped_data, output_file, state_file, current_page + 1)

                if consecutive_empty_pages >= MAX_CONSEC_EMPTY_PAGES:
                    print("🛑 Quá nhiều trang liên tiếp không lấy được dữ liệu. Tạm dừng an toàn.")
                    break

                current_page += 1
                continue

            consecutive_empty_pages = 0
            if used_url:
                print(f"✅ URL hợp lệ: {used_url}")

            added_count = 0
            for item in page_items:
                if len(scraped_data) >= target_items:
                    break

                url = (item.get("URL") or "").strip()
                if url and url in known_urls:
                    continue

                scraped_data.append(item)
                if url:
                    known_urls.add(url)
                added_count += 1

            print(f"🧾 Trang {current_page}: thêm {added_count} tin mới | Tổng: {len(scraped_data)}/{target_items}")

            save_checkpoint(scraped_data, output_file, state_file, current_page + 1)

            current_page += 1
            await page.wait_for_timeout(random.randint(*WAIT_BETWEEN_PAGES_MS))

        await browser.close()
        return scraped_data


def main():
    print("Khởi động crawler NHÀ (resilient mode)...")

    data = asyncio.run(
        scrape_house_items(
            target_items=TARGET_ITEMS,
            start_page=START_PAGE,
            output_file=OUTPUT_FILE,
            state_file=STATE_FILE,
        )
    )

    if data:
        final_df = pd.DataFrame(data)
        for col in COLUMNS:
            if col not in final_df.columns:
                final_df[col] = None
        final_df = final_df[COLUMNS]
        final_df.to_csv(OUTPUT_FILE, index=False, encoding="utf-8-sig")

        print(f"\n✅ HOÀN TẤT! Đã lưu {len(final_df)} dòng tại: {OUTPUT_FILE}")
        print(f"📌 State resume tại: {STATE_FILE}")
    else:
        print("\n❌ Không thu thập được dữ liệu.")


if __name__ == "__main__":
    main()