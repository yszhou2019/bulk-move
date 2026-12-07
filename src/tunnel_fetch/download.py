import os
import time
import random
import queue
import requests
from urllib.parse import unquote, urlparse
from concurrent.futures import ThreadPoolExecutor
from tqdm import tqdm

# ========== Configurable parameters ==========
URLS_FILE = "urls.txt"
OUTPUT_DIR = "downloads"
CONCURRENCY = 3          # Number of concurrent files (1 = sequential)
MIN_WAIT = 0             # Minimum wait in seconds after each file
MAX_WAIT = 60            # Maximum wait in seconds
MAX_RETRIES = 0          # 0 = unlimited retries
CHUNK_SIZE = 1024 * 1024 # 1 MB per read
TIMEOUT = 60
USER = os.getenv("RCLONE_USER")  # rclone --user, None to disable auth
PASS = os.getenv("RCLONE_PASS")  # rclone --pass, None to disable auth
# ============================================

os.makedirs(OUTPUT_DIR, exist_ok=True)


def get_filename(url):
    return unquote(os.path.basename(urlparse(url).path)) or "index.html"


def get_remote_size(url, session):
    """Get the remote file size to decide whether a download is complete."""
    try:
        r = session.head(url, timeout=TIMEOUT, allow_redirects=True)
        r.raise_for_status()
        return int(r.headers.get("content-length", 0))
    except Exception:
        return None


def download_one(url, session):
    filename = get_filename(url)
    filepath = os.path.join(OUTPUT_DIR, filename)
    tmp_path = filepath + ".part"

    remote_size = get_remote_size(url, session)

    # Skip files that are already complete
    if os.path.exists(filepath):
        if remote_size and os.path.getsize(filepath) == remote_size:
            print(f"✅ Already complete, skipping: {filename}")
            return
        else:
            print(f"⚠️ Incomplete, re-downloading: {filename}")
            os.remove(filepath)

    retries = 0
    while True:
        try:
            headers = {}
            mode = "wb"
            downloaded = 0

            # Resume from the last byte
            if os.path.exists(tmp_path):
                downloaded = os.path.getsize(tmp_path)
                headers["Range"] = f"bytes={downloaded}-"
                mode = "ab"

            r = session.get(url, headers=headers, stream=True, timeout=TIMEOUT)
            r.raise_for_status()

            total = int(r.headers.get("content-length", 0))
            if r.status_code == 206:
                total += downloaded  # On resume: downloaded + remaining
            elif r.status_code == 200 and downloaded > 0:
                # Server does not support resume, start over
                downloaded = 0
                mode = "wb"
                os.remove(tmp_path) if os.path.exists(tmp_path) else None

            # Progress bar
            with tqdm(
                total=total if total else None,
                initial=downloaded,
                unit="B",
                unit_scale=True,
                unit_divisor=1024,
                desc=filename[:40],
                ncols=100,
                leave=False,
            ) as pbar:
                with open(tmp_path, mode) as f:
                    for chunk in r.iter_content(chunk_size=CHUNK_SIZE):
                        if chunk:
                            f.write(chunk)
                            pbar.update(len(chunk))

            os.rename(tmp_path, filepath)
            print(f"✅ Done: {filename}")

            # Random wait
            wait = random.uniform(MIN_WAIT, MAX_WAIT)
            if wait > 0:
                print(f"⏳ Waiting {wait:.1f}s before continuing...")
                time.sleep(wait)
            return

        except Exception as e:
            retries += 1
            print(f"\n❌ Failed: {filename} -> {e}")
            if MAX_RETRIES > 0 and retries >= MAX_RETRIES:
                print(f"⛔ Giving up: {filename}")
                return
            wait = random.uniform(5, 30)
            print(f"🔁 Retrying in {wait:.1f}s...")
            time.sleep(wait)


def worker(q):
    session = requests.Session()
    session.headers.update({"User-Agent": "Mozilla/5.0"})
    if USER and PASS:
        session.auth = (USER, PASS)
    while True:
        try:
            url = q.get_nowait()
        except queue.Empty:
            break
        download_one(url, session)
        q.task_done()


def main():
    if not os.path.exists(URLS_FILE):
        print(f"{URLS_FILE} not found")
        return

    with open(URLS_FILE, encoding="utf-8") as f:
        urls = [line.strip() for line in f if line.strip()]

    if not urls:
        print("urls.txt is empty")
        return

    print(f"{len(urls)} files | concurrency {CONCURRENCY} | random wait {MIN_WAIT}~{MAX_WAIT}s after each file")
    q = queue.Queue()
    for u in urls:
        q.put(u)

    with ThreadPoolExecutor(max_workers=CONCURRENCY) as ex:
        for _ in range(CONCURRENCY):
            ex.submit(worker, q)

    print("🎉 All done")


if __name__ == "__main__":
    main()
