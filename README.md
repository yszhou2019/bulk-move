# bulk-move

Bulk-copy a whole directory from one machine to another. Files are copied, never moved — the source stays intact. The typical case is a large batch of videos (e.g. `.mp4`), but what actually gets transferred is decided by the client's `INCLUDE` / `EXCLUDE`, not hardcoded in the scripts.

There are two setups; the directory names are the whole difference:

- `public/` — the source is behind NAT/firewall, so the two machines cannot reach each other directly.
- `lan/` — both machines are on the same LAN and can connect directly.

## First: what's the difference between public and lan

| Aspect | `lan/` | `public/` |
| --- | --- | --- |
| Network requirement | Same LAN, or the source IP is routable | Source is behind NAT; must go over the public internet |
| Server dependencies | `rclone` only | `rclone` + `cloudflared` |
| Client address | `http://192.168.x.x:8080/`, stable | `https://xxx.trycloudflare.com/`, changes on every restart |
| Server bind | `0.0.0.0:8080` (all interfaces) | `127.0.0.1:8080` (localhost only) |
| Speed | Full LAN bandwidth, low latency | Via Cloudflare edge; limited by WAN bandwidth and rate limits |
| Main hassle | Open the port in the firewall | Quick tunnels are rate-limited on creation; update the URL after a restart |
| Good for | Transfers inside a home/office | Remote sites, both sides behind NAT, one-off transfers |

What they share: the server is `rclone serve http` in both cases, the client is either `rclone` or `aria2`, no Python is involved, and neither side needs heavy server software installed.

## How it works

```
Source machine                                          Destination machine

rclone serve http  ──── HTTP Range / 206 ────>      rclone copy :http:    (rclone backend)
listening on 127.0.0.1 or 0.0.0.0:8080               aria2c -c -i          (aria2 backend)
auto-generated HTML directory listing
        │
        └─ public/ only: cloudflared tunnel --url
             └─> https://xxx.trycloudflare.com ───────────┘
```

1. **The server turns a directory into an HTTP file server.** `rclone serve http <dir>` starts a Basic-Auth-protected HTTP server, generates an HTML directory listing automatically (the kind you see in a browser), and supports `Range` requests / `206 Partial Content` — the basis for resuming. Both servers pass `--read-only`, so the client cannot modify the source.
2. **Addressing is the only real difference.**
   - `lan/`: bind `0.0.0.0:8080`, client connects to the source machine's LAN IP. The address is stable.
   - `public/`: bind only `127.0.0.1:8080` (never exposed directly), then `cloudflared` maps that local port to a random `*.trycloudflare.com` HTTPS URL. Restarting the tunnel gives a new domain.
3. **The client pulls the files.** rclone's `http` backend parses the directory listing and walks it recursively — effectively a built-in crawler. The aria2 route first generates a URL list with `rclone lsf`, then hands it to `aria2c -c`.

### Choosing the client backend: rclone or aria2

This choice is shared by both setups and is unrelated to lan vs public:

| | `rclone copy` (default) | `aria2c -c` |
| --- | --- | --- |
| Completed files | Skipped by size + modtime | Skipped |
| Interrupted file | **Restarts from scratch** (`.partial` is deleted on interrupt) | **Resumes** via HTTP Range |
| Per-file parallelism | `--multi-thread-streams` | `-x` / `-s` |
| Filtering | Native `--include` / `--exclude` | bash glob matching inside the script |
| Extra dependency | None | Requires `aria2`, plus `RCLONE_USER` / `RCLONE_PASS` |

Use the default rclone backend for simplicity, small files, or a stable network. Use `CLIENT=aria2` when files are large, the network is flaky, or the tunnel may be restarted mid-transfer — it keeps partial progress.

## Usage

### Server (source machine)

#### public/

```bash
export RCLONE_USER=<username>
export RCLONE_PASS=<password>

# Optional: SHARE_DIR (default: current directory), PORT (default: 8080)
./public/server.sh
```

`server.sh` starts `rclone serve http` in the background and `cloudflared tunnel --url` in the foreground; Ctrl-C stops both. It prints a random `*.trycloudflare.com` URL — re-run to get a new one. The printed URL has no credentials, so the client URL must be assembled as `https://USER:PASS@domain/`. Quick tunnels are rate-limited on creation.

#### lan/

```bash
export RCLONE_USER=<username>
export RCLONE_PASS=<password>

# Optional: SHARE_DIR, PORT (default 8080), BIND_ADDR (default 0.0.0.0)
./lan/server.sh
```

No tunnel and no cloudflared. It binds all interfaces; open the port in the firewall and find this machine's LAN IP with `hostname -I` (Linux) or `ipconfig` (Windows).

### Client (destination machine)

Use the `client.sh` from the matching directory (the two are identical):

```bash
# public: URL printed by cloudflared, with credentials added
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
| `INCLUDE` / `EXCLUDE` | glob filters applied while scanning (bash glob for the aria2 backend) |
| `TRANSFERS` | parallel files (default 8) |
| `STREAMS` | parallel streams per file (default 4) |
| `RETRIES` | retry count (default 10) |

**rclone backend** runs `rclone copy :http:`. Completed files are skipped by size + modtime; `copy` (not `sync`) means files missing from a new listing are never deleted locally. A file interrupted mid-transfer restarts from scratch. Failures are retried and reported at the end while other files continue.

**aria2 backend** builds a URL list with `rclone lsf :http:` and runs `aria2c -c`. Completed files are skipped and partial files resume via HTTP Range; `-j/-x/-s` control parallelism. Failed files are retried up to `RETRIES` while other files continue. Paths with spaces need URL escaping.

After switching a public tunnel, update `RCLONE_HTTP_URL` and re-run. The LAN address is stable.

## Notes

- The tunnel URL is a temporary access credential — keep it out of commits and logs.
- Server needs `rclone` + `cloudflared` for `public/`, only `rclone` for `lan/`; client needs `rclone`, plus `aria2` only for `CLIENT=aria2`.
- Pass credentials via environment variables, never in scripts or committed files.

中文版：[README.zh.md](README.zh.md)
