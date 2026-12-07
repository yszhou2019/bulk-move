# tunnel-fetch

Two small scripts for transferring a whole directory of files (currently `.mp4`) between two machines that can only reach each other over the public internet. The source exposes a directory through a Cloudflare tunnel; the destination downloads it with rclone or aria2. No Python code is involved.

## Server (source machine)

```bash
export RCLONE_USER=<username>
export RCLONE_PASS=<password>

# Optional: SHARE_DIR (default: current directory), PORT (default: 8080)
./server.sh
```

`server.sh` starts `rclone serve http` in the background and runs `cloudflared tunnel --url` in the foreground; Ctrl-C stops both. It prints a random `*.trycloudflare.com` URL — re-run to get a new one. Quick tunnels are rate-limited on creation, so repeated restarts in a short time may fail temporarily.

The server is just an auto-generated HTML directory listing with HTTP Range/206 support.

## Client (destination machine)

```bash
export RCLONE_HTTP_URL="https://USER:PASS@xxx.trycloudflare.com/"
export RCLONE_USER=<username>   # only needed by the aria2 backend
export RCLONE_PASS=<password>   # only needed by the aria2 backend

./client.sh /path/to/dest                 # rclone (default)
CLIENT=aria2 ./client.sh /path/to/dest    # aria2
```

Both backends recursively read the same directory listing. Shared knobs:

| Variable | Meaning |
| --- | --- |
| `INCLUDE` / `EXCLUDE` | glob filters applied while scanning |
| `TRANSFERS` | parallel files (default 8) |
| `STREAMS` | parallel streams per file (default 4) |
| `RETRIES` | retry count (default 10) |
| `RCLONE_BASE_URL` | optional credential-free base URL override for aria2 |

**rclone backend** runs `rclone copy :http:`. Completed files are skipped by size + modtime; `copy` (not `sync`) means files missing from a new tunnel's listing are never deleted locally. A file interrupted mid-transfer is restarted from scratch. Failures are retried and reported at the end while other files continue.

**aria2 backend** builds a URL list with `rclone lsf :http:` and runs `aria2c -c`. Completed files are skipped and partial files resume via HTTP Range; `-j/-x/-s` control file and per-file parallelism. Failed files are retried up to `RETRIES` while other files keep going. Paths with spaces need URL escaping.

After switching tunnels: update `RCLONE_HTTP_URL` (and `RCLONE_BASE_URL` if set) and re-run.

## Notes

- The tunnel URL is a temporary access credential — keep it out of commits and logs.
- Server needs `rclone` + `cloudflared`; client needs `rclone`, plus `aria2` only for `CLIENT=aria2`.

中文版：[README.zh.md](README.zh.md)
