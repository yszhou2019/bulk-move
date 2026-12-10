# bulk-move

把一台电脑上的整个目录批量搬到另一台电脑，只复制不删除，源目录保持原样。典型场景是一次性转移大量视频文件（如 `.mp4`），具体传什么由客户端的 `INCLUDE` / `EXCLUDE` 决定，不写死在脚本里。

仓库里有两套方案，目录名就是它们的区别：

- `public/` — 源端在 NAT / 防火墙后，两台机器无法直连。
- `lan/` — 两台机器在同一个局域网，直连即可。

## 先说区别：public 和 lan 差在哪

| 维度 | `lan/` | `public/` |
| --- | --- | --- |
| 网络前提 | 同一局域网，或能直接路由到源机 IP | 源机在 NAT 后，两边只能走公网 |
| 服务端依赖 | 只有 `rclone` | `rclone` + `cloudflared` |
| 客户端访问地址 | `http://192.168.x.x:8080/`，固定 | `https://xxx.trycloudflare.com/`，每次重启随机 |
| 服务端监听 | `0.0.0.0:8080`（所有网卡） | `127.0.0.1:8080`（只本机） |
| 速度 | 吃满内网带宽，延迟低 | 经 Cloudflare 边缘中转，受公网带宽和限流影响 |
| 主要麻烦 | 需要在防火墙放行端口 | 快速隧道创建有频率限制；换域名后要更新客户端地址 |
| 适合 | 家里 / 办公室内部转移 | 异地、两边都在 NAT 后、临时转移 |

共同点：服务端都是 `rclone serve http`，客户端都是 `rclone` 或 `aria2`，都不需要 Python，也不需要在两端装复杂的服务端软件。

## 原理：文件是怎么过去的

```
源电脑                                              目标电脑

rclone serve http  ──── HTTP Range / 206 ────>   rclone copy :http:    (rclone 后端)
监听 127.0.0.1 或 0.0.0.0:8080                    aria2c -c -i          (aria2 后端)
自动生成 HTML 目录列表页
        │
        └─ 仅 public/：cloudflared tunnel --url
             └─> https://xxx.trycloudflare.com ───────────┘
```

1. **服务端把目录变成 HTTP 文件服务器**：`rclone serve http <目录>` 启动一个带 Basic Auth 的服务，自动生成 HTML 目录列表页（浏览器打开就能看到那种），并支持 `Range` 请求 / `206 Partial Content`，这是断点续传的基础。两套服务端都加了 `--read-only`，客户端改不了源目录。
2. **寻址方式不同**：
   - `lan/`：服务器绑 `0.0.0.0:8080`，客户端直接连源机的 LAN IP，地址固定不变。
   - `public/`：服务器只绑 `127.0.0.1:8080`（不直接暴露到公网），`cloudflared` 把本地端口映射成随机的 `*.trycloudflare.com` HTTPS 地址；重启隧道会换域名。
3. **客户端拉取**：`rclone` 的 `http` 后端会解析上面的目录列表并递归遍历，等价于一个爬虫；`aria2` 路线则先用 `rclone lsf` 生成 URL 清单，再交给 `aria2c -c` 下载。

### 客户端后端怎么选：rclone 还是 aria2

这是两套方案共有的选择，跟 lan / public 无关：

| | `rclone copy`（默认） | `aria2c -c` |
| --- | --- | --- |
| 已完成文件 | 按大小 + 修改时间跳过 | 跳过 |
| 下到一半 | **下次从头重来**（`.partial` 在中断时被删） | 按 Range **续传** |
| 单文件并发 | `--multi-thread-streams` | `-x` / `-s` |
| 过滤 | `--include` / `--exclude` 原生支持 | 脚本里用 bash glob 匹配路径 |
| 额外依赖 | 无 | 需要 `aria2`，且要设 `RCLONE_USER` / `RCLONE_PASS` |

追求简单、文件小或网络稳定，用默认的 rclone；文件大、网络不稳、隧道可能中途重启，用 `CLIENT=aria2` 保住半截进度。

## 怎么用

### 服务端（源电脑）

#### public/

```bash
export RCLONE_USER=你的用户名
export RCLONE_PASS=你的密码

# 可选：SHARE_DIR（默认当前目录）、PORT（默认 8080）
./public/server.sh
```

`server.sh` 在后台启动 `rclone serve http`，在前台运行 `cloudflared tunnel --url`；Ctrl-C 会一起结束。脚本会打印一个随机的 `*.trycloudflare.com` 地址，重新运行即可换新域名。注意这个地址里不含账号密码，客户端要自己拼成 `https://USER:PASS@域名/`。快速隧道的创建有频率限制。

#### lan/

```bash
export RCLONE_USER=你的用户名
export RCLONE_PASS=你的密码

# 可选：SHARE_DIR、PORT（默认 8080）、BIND_ADDR（默认 0.0.0.0）
./lan/server.sh
```

没有隧道，也不需要 cloudflared。默认监听所有网卡；记得在防火墙放行端口，并用 `hostname -I`（Linux）或 `ipconfig`（Windows）查本机 LAN IP。

### 客户端（目标电脑）

用对应目录里的 `client.sh`（两份内容相同）：

```bash
# public：cloudflared 打印的地址，前面补上账号密码
export RCLONE_HTTP_URL="https://USER:PASS@xxx.trycloudflare.com/"

# lan：换成源电脑的 LAN IP
# export RCLONE_HTTP_URL="http://USER:PASS@192.168.1.10:8080/"

./public/client.sh /本地目标目录              # 或 ./lan/client.sh
CLIENT=aria2 ./public/client.sh /本地目标目录
```

aria2 后端还需要 `RCLONE_USER` / `RCLONE_PASS`。`RCLONE_BASE_URL` 可覆盖不含凭据的 base URL；不设置时从 `RCLONE_HTTP_URL` 推导（保留原 scheme）。

两种后端都会递归读取同一个目录列表，共用以下开关：

| 变量 | 说明 |
| --- | --- |
| `INCLUDE` / `EXCLUDE` | 扫描时的 glob 过滤规则（aria2 后端用 bash glob 匹配路径） |
| `TRANSFERS` | 并行文件数（默认 8） |
| `STREAMS` | 单文件并行流数（默认 4） |
| `RETRIES` | 重试次数（默认 10） |

**rclone 后端**执行 `rclone copy :http:`：按大小 + 修改时间跳过已完成文件；用 `copy` 而不是 `sync`，新列表里不存在的文件不会被从本地删掉。下到一半的文件下次从头重来。失败会重试并在最后汇总，其他文件继续。

**aria2 后端**用 `rclone lsf :http:` 生成 URL 清单后执行 `aria2c -c`：已完成文件跳过，未完成文件通过 HTTP Range 续传；`-j/-x/-s` 控制并发。失败文件最多重试 `RETRIES` 次，其他文件继续。路径含空格时需要 URL 编码。

换了公网隧道后更新 `RCLONE_HTTP_URL` 再跑；LAN 地址是固定的。

## 说明

- 隧道 URL 本身就是临时访问凭据，不要提交到仓库或写进日志。
- `public/` 服务端需要 `rclone` + `cloudflared`，`lan/` 只需要 `rclone`；客户端需要 `rclone`，只有 `CLIENT=aria2` 时才需要 `aria2`。
- 凭据通过环境变量传递，不要写进脚本或提交到仓库。

英文版：[README.md](README.md)
