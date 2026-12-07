# bulk-move

One-off bulk transfer of a whole directory of files (currently `.mp4`) between two machines. The source is copied, not moved — it stays intact. Two setups, one per directory:

- `public/` — the source is behind NAT/firewall; a Cloudflare quick tunnel exposes it at a public HTTPS URL.
- `lan/` — both machines are on the same LAN; direct HTTP, no tunnel.

Both use rclone (or aria2 on the client). No Python code is involved.

## Server (source machine)

### public/

```bash
export RCLONE_USER=<username>
export RCLONE_PASS=<password>

# Optional: SHARE_DIR (default: current directory), PORT (default: 8080)
./public/server.sh
```

`server.sh` starts `rclone serve http` in the background and `cloudflared tunnel --url` in the foreground; Ctrl-C stops both. It prints a random `*.trycloudflare.com` URL — re-run to get a new one. Quick tunnels are rate-limited on creation.

### lan/

```bash
export RCLONE_USER=<username>
export RCLONE_PASS=<password>

# Optional: SHARE_DIR, PORT (default 8080), BIND_ADDR (default 0.0.0.0)
./lan/server.sh
```

No tunnel and no cloudflared. It binds all interfaces; open the port in the firewall and find this machine's LAN IP with `hostname -I` (Linux) or `ipconfig` (Windows).

Both servers serve an auto-generated HTML directory listing with HTTP Range/206 support.

## Client (destination machine)

Use the `client.sh` from the matching directory (the two are identical):

```bash
# public: URL printed by cloudflared
export RCLONE_HTTP_URL="https://USER:PASS@xxx.trycloudflare.com/"

# lan: LAN IP of the source machine instead
# export RCLONE_HTTP_URL="http://USER:PASS@192.168.1.10:8080/"

./public/client.sh /path/to/dest              # or ./lan/client.sh
CLIENT=aria2 ./public/client.sh /path/to/dest
```

The aria2 backend also needs `RCLONE_USER` / `RCLONE_PASS`. `RCLONE_BASE_URL` can override the credential-free base URL; otherwise it is derived from `RCLONE_HTTP_URL` with the scheme preserved.

Both backends recursively read the same directory listing. Shared knobs:

| Variable | Meaning |
| --- | --- |
| `INCLUDE` / `EXCLUDE` | glob filters applied while scanning |
| `TRANSFERS` | parallel files (default 8) |
| `STREAMS` | parallel streams per file (default 4) |
| `RETRIES` | retry count (default 10) |

**rclone backend** runs `rclone copy :http:`. Completed files are skipped by size + modtime; `copy` (not `sync`) means files missing from a new listing are never deleted locally. A file interrupted mid-transfer restarts from scratch. Failures are retried and reported at the end while other files continue.

**aria2 backend** builds a URL list with `rclone lsf :http:` and runs `aria2c -c`. Completed files are skipped and partial files resume via HTTP Range; `-j/-x/-s` control parallelism. Failed files are retried up to `RETRIES` while other files continue. Paths with spaces need URL escaping.

After switching a public tunnel, update `RCLONE_HTTP_URL` and re-run. The LAN address is stable.

## Notes

- The tunnel URL is a temporary access credential — keep it out of commits and logs.
- Server needs `rclone` + `cloudflared` for `public/`, only `rclone` for `lan/`; client needs `rclone`, plus `aria2` only for `CLIENT=aria2`.

中文版：[README.zh.md](README.zh.md)
