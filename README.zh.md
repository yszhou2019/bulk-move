# bulk-move

用于在两台电脑之间批量转移整个目录的文件（当前场景是 `.mp4`）。只做复制，源目录保持不变。两套方案，各占一个目录：

- `public/` — 源端在 NAT/防火墙后，通过 Cloudflare 快速隧道暴露成公网 HTTPS 地址。
- `lan/` — 两台机器在同一局域网，直连 HTTP，不需要隧道。

两套方案都用 rclone（客户端也可选 aria2），不涉及 Python 代码。

## 服务端（源电脑）

### public/

```bash
export RCLONE_USER=你的用户名
export RCLONE_PASS=你的密码

# 可选：SHARE_DIR（默认当前目录）、PORT（默认 8080）
./public/server.sh
```

`server.sh` 在后台启动 `rclone serve http`，在前台运行 `cloudflared tunnel --url`；Ctrl-C 会一起结束。脚本会打印一个随机的 `*.trycloudflare.com` 地址，重新运行即可换新域名。快速隧道的创建有频率限制。

### lan/

```bash
export RCLONE_USER=你的用户名
export RCLONE_PASS=你的密码

# 可选：SHARE_DIR、PORT（默认 8080）、BIND_ADDR（默认 0.0.0.0）
./lan/server.sh
```

没有隧道，也不需要 cloudflared。默认监听所有网卡；记得在防火墙放行端口，并用 `hostname -I`（Linux）或 `ipconfig`（Windows）查本机 LAN IP。

两种服务端都提供自动生成的 HTML 目录列表，支持 HTTP Range/206。

## 客户端（目标电脑）

用对应目录里的 `client.sh`（两份内容相同）：

```bash
# public：cloudflared 打印的地址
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
| `INCLUDE` / `EXCLUDE` | 扫描时的 glob 过滤规则 |
| `TRANSFERS` | 并行文件数（默认 8） |
| `STREAMS` | 单文件并行流数（默认 4） |
| `RETRIES` | 重试次数（默认 10） |

**rclone 后端**执行 `rclone copy :http:`：按大小 + 修改时间跳过已完成文件；用 `copy` 而不是 `sync`，新列表里不存在的文件不会被从本地删掉。下到一半的文件下次从头重来。失败会重试并在最后汇总，其他文件继续。

**aria2 后端**用 `rclone lsf :http:` 生成 URL 清单后执行 `aria2c -c`：已完成文件跳过，未完成文件通过 HTTP Range 续传；`-j/-x/-s` 控制并发。失败文件最多重试 `RETRIES` 次，其他文件继续。路径含空格时需要 URL 编码。

换了公网隧道后更新 `RCLONE_HTTP_URL` 再跑；LAN 地址是固定的。

## 说明

- 隧道 URL 本身就是临时访问凭据，不要提交到仓库或写进日志。
- `public/` 服务端需要 `rclone` + `cloudflared`，`lan/` 只需要 `rclone`；客户端需要 `rclone`，只有 `CLIENT=aria2` 时才需要 `aria2`。

英文版：[README.md](README.md)
