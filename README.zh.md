# tunnel-fetch

两个小脚本，用于在两台只能通过公网互相访问的电脑之间转移整个目录的文件（当前场景是 `.mp4`）。源端用 Cloudflare 隧道暴露目录，目标端用 rclone 或 aria2 下载，不涉及 Python 代码。

## 服务端（源电脑）

```bash
export RCLONE_USER=你的用户名
export RCLONE_PASS=你的密码

# 可选：SHARE_DIR（默认当前目录）、PORT（默认 8080）
./server.sh
```

`server.sh` 在后台启动 `rclone serve http`，在前台运行 `cloudflared tunnel --url`；Ctrl-C 会一起结束。脚本会打印一个随机的 `*.trycloudflare.com` 地址，重新运行即可换新域名。快速隧道的创建有频率限制，短时间内反复重启可能暂时失败。

服务端本质就是一个自动生成的 HTML 目录列表，支持 HTTP Range/206。

## 客户端（目标电脑）

```bash
export RCLONE_HTTP_URL="https://USER:PASS@xxx.trycloudflare.com/"
export RCLONE_USER=你的用户名   # 仅 aria2 后端需要
export RCLONE_PASS=你的密码     # 仅 aria2 后端需要

./client.sh /本地目标目录                 # rclone（默认）
CLIENT=aria2 ./client.sh /本地目标目录    # aria2
```

两种后端都会递归读取同一个目录列表，共用以下开关：

| 变量 | 说明 |
| --- | --- |
| `INCLUDE` / `EXCLUDE` | 扫描时的 glob 过滤规则 |
| `TRANSFERS` | 并行文件数（默认 8） |
| `STREAMS` | 单文件并行流数（默认 4） |
| `RETRIES` | 重试次数（默认 10） |
| `RCLONE_BASE_URL` | aria2 后端可选的不含凭据的 base URL |

**rclone 后端**执行 `rclone copy :http:`：按大小 + 修改时间跳过已完成文件；用 `copy` 而不是 `sync`，所以新隧道列表里不存在的文件不会被从本地删掉。下到一半的文件下次从头重来。失败会重试并在最后汇总，其他文件继续。

**aria2 后端**用 `rclone lsf :http:` 生成 URL 清单后执行 `aria2c -c`：已完成文件跳过，未完成文件通过 HTTP Range 续传；`-j/-x/-s` 控制文件级和单文件级并发。失败文件最多重试 `RETRIES` 次，其他文件继续。路径含空格时需要 URL 编码。

换隧道后：更新 `RCLONE_HTTP_URL`（若设置了 `RCLONE_BASE_URL` 也一并更新），再跑一次即可。

## 说明

- 隧道 URL 本身就是临时访问凭据，不要提交到仓库或写进日志。
- 服务端需要 `rclone` + `cloudflared`；客户端需要 `rclone`，只有 `CLIENT=aria2` 时才需要 `aria2`。

英文版：[README.md](README.md)
