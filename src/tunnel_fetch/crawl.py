import os
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from collections import deque

# ========== Config ==========
OUTPUT_FILE = "urls.txt"
# ============================


def main() -> None:
    base = os.getenv("RCLONE_BASE_URL")
    user = os.getenv("RCLONE_USER")
    password = os.getenv("RCLONE_PASS")
    if not base:
        raise SystemExit("RCLONE_BASE_URL is required (tunnel URL, ending with /)")

    visited = set()
    mp4_urls = []
    queue = deque([base])

    session = requests.Session()
    session.headers.update({"User-Agent": "Mozilla/5.0"})
    if user and password:
        session.auth = (user, password)

    print("Recursively scanning directories...")
    while queue:
        url = queue.popleft()
        if url in visited:
            continue
        visited.add(url)
        try:
            r = session.get(url, timeout=30)
            r.raise_for_status()
        except Exception as e:
            print(f"Skipping {url}: {e}")
            continue

        soup = BeautifulSoup(r.text, "html.parser")
        for a in soup.find_all("a", href=True):
            href = a["href"]
            # Skip sorting/parent-dir and other useless links
            if href in ("../", "..", "?", "/") or href.startswith("?"):
                continue
            full = urljoin(url, href)
            if full in visited:
                continue
            if href.endswith("/"):
                # Subdirectory: enqueue and keep crawling
                queue.append(full)
            elif full.lower().endswith(".mp4"):
                mp4_urls.append(full)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        for u in mp4_urls:
            f.write(u + "\n")

    print(f"✅ Found {len(mp4_urls)} mp4 files, written to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
