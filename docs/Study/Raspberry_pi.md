# 树莓派部署自己的网站：烧录、域名、部署

> 本文是「关于网站」系列的一篇番外，记录的是一次真实的「把网站搬回家」：把 [pzprjs](https://github.com/robx/pzprjs) 的一个魔改版部署到树莓派 5 上，用 Cloudflare Tunnel 打通公网，最终上线为 [pzpr-trace.net](https://pzpr-trace.net)。
>
> 这个网站是做啥的，后续写个小文再说。感谢 DeepSeek Harness，我觉得它这个文章写得还行，凑合能看，反正是给Agent读的。

!!! abstract "说在最前面"

    一个周末晚上，把这个网站从 GitHub 搬到了家里的树莓派 5 上——从第一次 SSH 登录到公网可访问，大约用了一个半小时。走完这一篇笔记，预期可以实现：

    1. 一台不需要显示器、不需要公网 IP 的树莓派服务器；
    2. 一个自动有 HTTPS、可以从外网打开的自有域名；
    3. 一套「一条命令更新、失败自动回滚、每天自动备份」的最小运维流程。

    文中的硬件和系统版本来自我的真实配置；账号、密钥、内网 IP 等已替换为占位符（`<TUNNEL_TOKEN>`、`<YOUR_PUBKEY>`、`<PI_LAN_IP>` 之类），换成你自己的即可。
    
    项目、端口和路径都来自 pzpr-trace 这个案例，移植到自己的网站时，主要替换仓库地址、启动命令和端口。**现在，我们直接开始。**

!!! note "本文命令在哪里执行"

    默认都在**树莓派**上执行（提示符类似 `pi@pzpr:~ $`）。标了 `# Mac` 的几段在你自己电脑上执行。`pi`、`pzpr` 是占位符，换成你在烧录时设置的用户名和主机名即可。

---

## 一、先看全貌：四个零件，一条隧道

这个网站其实只有四个零件，真正需要长期照顾的只有数据库那一个文件：

| 零件 | 是什么 | 放在哪 |
| --- | --- | --- |
| 静态前端 | pzprjs 的解题器页面，构建后就是一堆 HTML/JS | `/opt/pzprjs/current/dist/` |
| 后端 | 一个只用 Python 标准库写的 `trace_server.py`，同时提供静态文件和 `/api/traces` 接口 | `/opt/pzprjs/current/` |
| 数据库 | SQLite 单文件，存分享出去的求解轨迹 | `/var/lib/pzprjs/traces.sqlite` |
| 域名与公网入口 | Cloudflare 边缘 + Pi 上常驻的 `cloudflared` | 配置一次，之后基本不用动 |

```text
  我的 Mac ──git push──► GitHub ──git fetch──► 树莓派 5
     │                                           │
     │ scp deploy/                               ├─ /opt/pzprjs/repo       构建缓存
     └──────────────────────────────────────────►├─ /opt/pzprjs/current    运行代码
                                                 └─ /var/lib/pzprjs/       SQLite 数据库

  浏览器 ──https──► Cloudflare 边缘 ◄──出站隧道── cloudflared（跑在 Pi 上）
```

注意两个箭头方向：访问者连的是 Cloudflare，树莓派是**主动向外**连 Cloudflare 的。所以家里路由器不需要任何端口映射，也不需要公网 IP。

!!! question "「内网穿透」到底在做什么？"

    家里宽带没有（或拿不到）固定公网 IP，就算有，路由器多半也不在你手里。Cloudflare Tunnel 的办法是：让 Pi 上的 `cloudflared` 主动向 Cloudflare 的边缘节点建立一条加密长连接，然后 Cloudflare 把这根「管子」的出口绑定到你的域名上。访客请求先到 Cloudflare，再沿着管子回到 Pi 的 `127.0.0.1:8765`。

    对访客来说，这就是一个普通的 HTTPS 网站：不用装任何东西，也不用知道你的 IP。

!!! question "为什么一个「静态网站」还需要后端和数据库？"

    大部分页面确实是纯静态的。但「求解轨迹分享」需要把记录存在服务器上，别人打开 `/p?trace=<12位ID>` 才能重放你的解题过程；另一部分「盘面状态分享」则把数据直接编码在 URL 里，不依赖服务器。这也是为什么整站真正要备份的只有 SQLite 那一个文件。

---

## 二、准备清单

### 2.1 硬件与软件

| 项目 | 我用的 | 说明 |
| --- | --- | --- |
| 树莓派 | Raspberry Pi 5，**4GB** 版 | 构建峰值内存不到 1GB，4GB 完全够；8GB 更从容 |
| 电源 | 27W USB-C（5V/5A） | 欠压会导致莫名重启和 SD 卡损坏；优先用官方电源，不要用手机充电器凑合 |
| 存储 | 套件自带 SanDisk 64GB microSD | 先用卡跑通；长期大量写库再考虑 NVMe 或高耐久 A2 卡 |
| 散热 | 主动散热风扇 | Pi 5 满载会热；低温时风扇不转是正常的 |
| 读卡器 | 任意 | 烧录用 |
| 网络 | 家用 WiFi | 有线更稳；本文按「只能 WiFi」的情况写 |

软件和账号：

- [x] 一台日常用的电脑（本文以 macOS 为例）；
- [ ] [Raspberry Pi Imager](https://www.raspberrypi.com/software/)；
- [ ] Cloudflare 账号；
- [ ] 一个域名（下面解释怎么选、在哪买）；
- [ ] 一个能敲命令的终端。

### 2.2 域名：怎么选、在哪买

我用的是 `pzpr-trace.net`，省事的朋友在 **Cloudflare Registrar** 购买。在乎三件事：好记、能长期续费、国内能打开。

- **后缀**：`.net` 和 `.com` 一样由 Verisign 运营，续费机制同级，长期可靠性没有区别。2026 年 11 月起 `.com` 约 $11–12/年，`.net` 与它价格接近（不同注册商含的税费不一样，以结账页为准）。不建议用「首年几块钱、续费翻几倍」的便宜后缀当长期入口。

### 2.3 成本与耗时（参考）

一次性硬件按购买渠道；域名约 ¥80–90/年；Cloudflare Tunnel、DNS、TLS 证书都是 ¥0；电费约 ¥15–40/年（整机 2–6W 估算）；首次部署约 2–3 小时（含烧录、装系统、排错）。

---

## 三、烧录系统，无头开机

### 3.1 用 Imager 写卡并预配置

打开 Raspberry Pi Imager，依次选择：

1. **Choose Device**：Raspberry Pi 5；
2. **Choose OS**：`Raspberry Pi OS (other)` → `Raspberry Pi OS Lite (64-bit)`。**必须是 64 位**，Node 24 没有 32 位 ARM 版本；
3. **Choose Storage**：整张 SD 卡（核对容量，别选成某个分区）。

然后打开「设置」，把这些一次性填好，之后插电就能直接 SSH，不需要显示器：

| 设置项 | 填什么 |
| --- | --- |
| Hostname | `pzpr`（局域网里就是 `pzpr.local`，和公网域名无关） |
| Username | `pi`（本文示例） |
| Wireless LAN | 家里 WiFi 的 SSID 和密码，**Country 选 CN** |
| Locale | Time zone `Asia/Shanghai`，Keyboard `us` |
| Services | **Enable SSH** → **Allow public-key authentication only** → 粘贴公钥 |

公钥如果没有，先在  PC端 生成一把专用的：

```shell
# Mac
ssh-keygen -t ed25519 -N "" -C "mac-to-pi" -f ~/.ssh/pzpr_ed25519
cat ~/.ssh/pzpr_ed25519.pub
```

把输出的整行（从 `ssh-ed25519` 开头，形如 `ssh-ed25519 <YOUR_PUBKEY> mac-to-pi`）粘进 Imager 的 SSH 设置里。

!!! warning "看完 `user-data` 记得 eject"

    Imager 2.0 把这些设置写进 `cloud-init` 的 `user-data` 文件，里面有你的密码哈希和公钥。写完卡后 macOS 可能弹「无法读取此磁盘」——点**忽略**，千万不要点「初始化」。写完卡通常会自动卸载；想检查配置的话，先 `diskutil list` 找到 `bootfs` 分区，`diskutil mount /dev/diskNXsY` 挂载后看 `sed -n '1,60p' /Volumes/bootfs/user-data`，看完 `diskutil eject /dev/diskX` 再拔卡。

### 3.2 首次登录与体检

散热器在上电前装好，插卡，接电源。首次开机会扩展分区、生成 SSH 主机密钥、运行 cloud-init，等 2–3 分钟。

```shell
# Mac
ssh -i ~/.ssh/pzpr_ed25519 pi@pzpr.local
```

第一次连接会让你确认主机指纹，输 `yes`。登录后先做个快速体检：

```shell
id && hostnamectl
vcgencmd get_throttled        # 0x0 表示没有欠压
vcgencmd measure_temp         # 35–50°C 都正常
df -h / && free -h
```

!!! tip "把 `ssh pzpr` 配成一键登录"

    在 Mac 的 `~/.ssh/config` 里加一段，之后 `ssh pzpr`、`scp 文件 pzpr:/tmp/` 都能直接用：

    ```text
    Host pzpr
        HostName pzpr.local
        User pi
        IdentityFile ~/.ssh/pzpr_ed25519
        ServerAliveInterval 30
    ```

### 3.3 更新系统

```shell
sudo NEEDRESTART_MODE=a apt update
sudo NEEDRESTART_MODE=a apt full-upgrade -y
sudo reboot
```

`NEEDRESTART_MODE=a` 是为了让 needrestart 不要弹交互菜单。第一次升级会顺带更新内核，重启后重新登录即可。

!!! note "locale 警告是什么"

    从 macOS SSH 登录后，Pi 上常刷 `LC_CTYPE=UTF-8` 之类的警告。原因是 macOS 把本地终端的环境变量转发给了 Pi，而 Pi 上没有叫 `UTF-8` 的 locale。**它只影响显示，不影响部署**；想消掉的话：

    ```shell
    sudo tee /etc/ssh/sshd_config.d/10-acceptenv.conf >/dev/null <<'EOF'
    AcceptEnv LANG COLORTERM NO_COLOR
    EOF
    sudo sshd -t && sudo systemctl restart ssh
    ```

---

## 四、运行时：Node 24 与基础工具

```shell
sudo apt install -y git sqlite3 curl xz-utils util-linux ca-certificates
```

Node **只在构建时用一次**，不会常驻。官方提供 ARM64 的 tarball，下面用 [npmmirror 镜像](https://npmmirror.com/mirrors/node/)加速下载；想走官方源，把 `npmmirror.com/mirrors/node` 换成 `nodejs.org/dist` 即可：

```shell
NODE_VER=v24.22.2        # 换成你需要的 24.x 版本
cd /tmp
curl -fSL -o "node-${NODE_VER}-linux-arm64.tar.xz" \
  "https://npmmirror.com/mirrors/node/${NODE_VER}/node-${NODE_VER}-linux-arm64.tar.xz"
curl -fSL -o SHASUMS256.txt \
  "https://npmmirror.com/mirrors/node/${NODE_VER}/SHASUMS256.txt"
grep "node-${NODE_VER}-linux-arm64.tar.xz" SHASUMS256.txt | sha256sum -c -

sudo mkdir -p /usr/local/lib/nodejs
sudo tar -xJf "node-${NODE_VER}-linux-arm64.tar.xz" -C /usr/local/lib/nodejs
for b in node npm npx; do
  sudo ln -sf "/usr/local/lib/nodejs/node-${NODE_VER}-linux-arm64/bin/$b" "/usr/local/bin/$b"
done
node -v && npm -v
```

看到 `node-v24.22.2-linux-arm64.tar.xz: OK`、`v24.22.2` 就可以了。`curl` 一定要带 `-L`，镜像站会做 302 跳转，不加会下载到一个几百字节的错误页。

---

## 五、应用：构建、发布、交给 systemd

### 5.1 目录与权限：代码和数据分开

| 路径 | 作用 |
| --- | --- |
| `/opt/pzprjs/repo` | `git clone` 的构建仓库，可随时重置 |
| `/opt/pzprjs/releases/<sha>/` | 每次发布的产物（`dist/` + `trace_server.py` + `REVISION`） |
| `/opt/pzprjs/current` | 软链接，指向当前正在运行的 release |
| `/opt/pzprjs/deploy/` | 部署脚本与 systemd 单元 |
| `/var/lib/pzprjs/traces.sqlite` | SQLite 数据库，**唯一需要备份的数据** |
| `/var/backups/pzprjs/` | 数据库备份 |

一次性建好用户和目录：

```shell
sudo useradd --system --home-dir /var/lib/pzprjs --shell /usr/sbin/nologin pzprjs || true
sudo mkdir -p /opt/pzprjs/releases /opt/pzprjs/deploy \
  /var/lib/pzprjs /var/backups/pzprjs /etc/pzprjs
sudo chmod 755 /opt/pzprjs
sudo chown -R root:root /opt/pzprjs
sudo chown -R pzprjs:pzprjs /var/lib/pzprjs /var/backups/pzprjs
sudo chmod 750 /var/lib/pzprjs /var/backups/pzprjs
```

!!! question "为什么代码归 root、数据归单独的用户？"

    服务进程以 `pzprjs` 用户运行，只能写 `/var/lib/pzprjs`，改不了 `/opt/pzprjs` 里的代码；这样即使服务被攻破，攻击者也改不了程序。备份文件里可能有昵称和备注，所以权限收到 `600`。

### 5.2 克隆代码

```shell
sudo git clone --depth 1 https://github.com/SmilingWayne/pzprjs-trace.git /opt/pzprjs/repo
cd /opt/pzprjs/repo && git log --oneline -1
```

国内访问 GitHub 偶尔会超时，报 `RPC failed; curl 28 ...` 时重新执行一次通常就好。连续失败可以在 Mac 上浅克隆、打包后 `scp` 过去，或者用 `git -c http.version=HTTP/1.1 clone ...` 重试。**不建议用第三方加速镜像**：代码是你自己的，没必要交给陌生代理。

如果走「Mac 打包 → scp」这条路，解压后记得把 remote 指回 GitHub，否则部署脚本的 `git fetch` 会失败：

```shell
sudo git -C /opt/pzprjs/repo remote set-url origin https://github.com/SmilingWayne/pzprjs-trace.git
```

### 5.3 用 systemd 托管服务

在 Mac 上新建一个 `deploy/` 目录，先把服务单元保存为 `pzprjs.service`：

```ini title="/etc/systemd/system/pzprjs.service" linenums="1"
[Unit]
Description=pzprjs-trace (static pages + trace API)
After=network.target
StartLimitBurst=10
StartLimitIntervalSec=300

[Service]
Type=simple
User=pzprjs
Group=pzprjs
WorkingDirectory=/opt/pzprjs/current
Environment=PYTHONDONTWRITEBYTECODE=1
Environment=PYTHONUNBUFFERED=1
EnvironmentFile=-/etc/pzprjs/env
ExecStart=/usr/bin/python3 /opt/pzprjs/current/trace_server.py \
    --host 127.0.0.1 \
    --port 8765 \
    --db /var/lib/pzprjs/traces.sqlite \
    --dist /opt/pzprjs/current/dist
Restart=always
RestartSec=3
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ReadWritePaths=/var/lib/pzprjs
ProtectHome=yes
PrivateDevices=yes
StandardOutput=journal
StandardError=journal
SyslogIdentifier=pzprjs

[Install]
WantedBy=multi-user.target
```

其中四个关键点，值得逐行看一遍：

- **`--db` 和 `--dist` 必须写绝对路径**。程序的默认数据库是相对于当前目录的 `data/traces.sqlite`，不指定的话库会落在 release 目录里，换一次版本就会「数据消失」。
- **`--host 127.0.0.1`**：只监听本机。局域网访问不到是故意的，公网入口只留给第六节的隧道。
- **`ProtectSystem=strict` + `ReadWritePaths=/var/lib/pzprjs`**：整个文件系统对服务只读，唯一可写的是数据库目录。
- **`Restart=always` + `StartLimitBurst`**：崩了 3 秒后自动拉起；如果是配置错误，连续失败 10 次就停手，方便你从日志里发现问题。

!!! warning "首次启动的顺序不能反"

    必须先跑一次部署脚本生成第一个 release，再 `systemctl enable --now pzprjs`。反过来会因为 `/opt/pzprjs/current` 这个软链接还不存在而启动失败。

### 5.4 一条命令更新：原子发布脚本

更新代码最怕的不是「新版本有 bug」，而是「新版本把服务弄得起不来」。所以我没有直接在原地构建，而是用一个小小的发布脚本：**在 repo 里构建 → 把产物复制到一个全新的 release 目录 → 原子切换软链接 → 重启后做健康检查 → 失败自动切回旧版本**。

核心逻辑：`git fetch` 拿最新 commit → 在 repo 里构建、把产物复制到新的 `releases/<sha>/` → 用 `ln -sfn` + `mv -T` 原子切换 `current` → 重启并做 30 秒健康检查 → 失败回滚、成功写 `.complete`（下次同版本跳过）→ 只保留最近 5 个版本。数据库**全程不碰**。

展开下面的折叠块，把脚本存为 `deploy/deploy.sh`：

??? example "展开：deploy.sh（约 80 行，可直接保存取用）"

    ```bash
    #!/usr/bin/env bash
    # 在 Pi 上以 root 运行：构建 → 发布到 releases/<sha> → 原子切换 → 健康检查 → 失败回滚
    set -euo pipefail

    APP_DIR=/opt/pzprjs
    REPO_DIR=$APP_DIR/repo
    RELEASES_DIR=$APP_DIR/releases
    CURRENT_LINK=$APP_DIR/current
    SERVICE=pzprjs
    KEEP_RELEASES=5
    HEALTH_URL=http://127.0.0.1:8765/list.html
    HEALTH_API=http://127.0.0.1:8765/api/traces/aaaaaaaaaaaa   # 合法但不存在，期望 404

    log() { printf '[%s] %s\n' "$(date '+%F %T')" "$*"; }
    die() { log "错误: $*" >&2; exit 1; }

    [ "$(id -u)" -eq 0 ] || die "请用 sudo 运行"
    [ -d "$REPO_DIR/.git" ] || die "找不到仓库: $REPO_DIR"

    exec 9>/var/lock/pzprjs-deploy.lock
    flock -n 9 || { log "已有部署在运行，退出"; exit 0; }

    cd "$REPO_DIR"
    log "拉取 origin/main ..."
    git fetch --prune origin main
    SHA=$(git rev-parse --short=12 origin/main)
    REV=$(git rev-parse origin/main)
    RELEASE_DIR=$RELEASES_DIR/$SHA
    [ -f "$RELEASE_DIR/.complete" ] && { log "版本 $SHA 已部署，跳过"; exit 0; }

    log "构建 $SHA ..."
    git checkout -q -B deploy-main origin/main
    git reset -q --hard origin/main && git clean -qfd
    npm ci --no-audit --no-fund
    rm -rf dist git.json          # 构建不会清理旧产物，先删干净
    npm run build
    [ -f dist/p.html ] && [ -f dist/list.html ] || die "构建产物缺失"

    log "生成发布目录 $SHA ..."
    mkdir -p "$RELEASE_DIR"
    cp -a dist "$RELEASE_DIR/dist"
    cp trace_server.py "$RELEASE_DIR/trace_server.py"
    printf '%s\n' "$REV" > "$RELEASE_DIR/REVISION"
    printf '<!doctype html><meta http-equiv="refresh" content="0;url=list.html">\n' \
      > "$RELEASE_DIR/dist/index.html"
    chmod -R a+rX "$RELEASE_DIR"

    PREV=""
    [ -L "$CURRENT_LINK" ] && PREV=$(readlink -f "$CURRENT_LINK")
    switch_current() { ln -sfn "$1" "$CURRENT_LINK.tmp"; mv -Tf "$CURRENT_LINK.tmp" "$CURRENT_LINK"; }
    rollback() {
      if [ -n "$PREV" ] && [ -d "$PREV" ]; then
        log "回滚到 $PREV"; switch_current "$PREV"; systemctl restart "$SERVICE" || true
      else
        log "没有可回滚的旧版本"; rm -f "$CURRENT_LINK"
      fi
    }

    log "切换 current 并重启 ..."
    switch_current "$RELEASE_DIR"
    systemctl restart "$SERVICE" || { rollback; rm -rf "$RELEASE_DIR"; die "重启失败"; }

    ok=0
    for _ in $(seq 1 30); do
      code=$(curl -s -m 2 -o /dev/null -w '%{http_code}' "$HEALTH_URL" || true)
      api=$(curl -s -m 2 -o /dev/null -w '%{http_code}' "$HEALTH_API" || true)
      [ "$code" = 200 ] && [ "$api" = 404 ] && { ok=1; break; }
      sleep 1
    done
    if [ "$ok" -ne 1 ]; then
      rollback; rm -rf "$RELEASE_DIR"
      die "健康检查失败，已回滚；查看 journalctl -u $SERVICE -n 100"
    fi

    touch "$RELEASE_DIR/.complete"
    ls -1dt "$RELEASES_DIR"/*/ | tail -n +$((KEEP_RELEASES + 1)) | xargs -r rm -rf || true
    log "部署成功: $SHA（current -> $RELEASE_DIR）"
    ```

!!! question "健康检查为什么要查一个不存在的 ID？"

    请求 `/api/traces/aaaaaaaaaaaa`（12 位、合法、但一定不存在），期望返回 **404**。这一条请求同时验证了三件事：服务活着、API 路由正常、数据库能打开。如果数据库路径错了或者没权限，这里会变成 500，脚本就会自动回滚。

### 5.5 把文件放上去，然后第一次部署

除了 `pzprjs.service` 和 `deploy.sh`，第七节还会用到两个备份单元（`pzprjs-backup.service`、`pzprjs-backup.timer`）和 `backup-traces.sh`。先把它们都放在 Mac 的 `deploy/` 目录里，然后：

```shell
# Mac
scp -r deploy pzpr:/tmp/

# Pi
sudo mkdir -p /opt/pzprjs/deploy
sudo cp -a /tmp/deploy/. /opt/pzprjs/deploy/
sudo chmod +x /opt/pzprjs/deploy/*.sh
sudo cp /opt/pzprjs/deploy/pzprjs.service /etc/systemd/system/
sudo systemctl daemon-reload
```

第一次部署：

```shell
sudo /opt/pzprjs/deploy/deploy.sh
sudo systemctl enable --now pzprjs
systemctl status pzprjs --no-pager
```

看到最后一行是 `部署成功: <sha>` 就说明构建、发布、切换、健康检查都过了。第一次在 Pi 5 上大约需要 40 秒（其中 `npm ci` 十几秒），以后每次更新也是这个量级。

### 5.6 三段验收

```shell
curl -fsS -o /dev/null http://127.0.0.1:8765/list.html && echo "static OK"
test "$(curl -s -o /dev/null -w '%{http_code}' \
  http://127.0.0.1:8765/api/traces/aaaaaaaaaaaa)" = 404 && echo "api OK"
curl -s http://127.0.0.1:8765/p | grep -oE 'version [0-9a-f]+'
```

三条都通过，说明服务、静态页、API、数据库都正常了。

!!! success "小贴士：先在 Mac 上看到效果，再折腾公网"

    服务只监听 `127.0.0.1`，所以 Mac 直接访问 `http://<PI_LAN_IP>:8765` 是打不开的。用 SSH 端口转发：

    ```shell
    # Mac
    ssh -N -L 8765:127.0.0.1:8765 pzpr
    ```

    然后浏览器打开 <http://127.0.0.1:8765/list.html>。**这一步成功了，再去配域名和隧道**——否则你分不清问题出在服务还是出在隧道。

---

## 六、公网：域名 + Cloudflare Tunnel

### 6.1 把域名接进 Cloudflare

=== "在 Cloudflare Registrar 买"

    域名天生就在 Cloudflare 的 NS 下，**不需要 Add site，也不需要改 NS**。买完后只要做三件事：

    1. 点掉邮箱里的 ICANN 注册人验证链接（不点域名会被 hold）；
    2. 确认域名状态是 Active，打开 Auto-Renew，顺手把年限加到 2–3 年；
    3. 到 **DNS → Records** 删掉根域残留的 A/AAAA/停车页记录（不然下一步建根域 CNAME 会冲突）。

=== "在别的注册商买"

    1. Cloudflare 控制台 → **Add a site** → 输入根域名 → 选 **Free**；
    2. 记下 Cloudflare 给你的两个 nameserver；
    3. 回注册商后台，把 NS 改成这两个，保存；
    4. 回 Cloudflare 点检查，等状态变成 **Active**（通常几分钟到几小时）；
    5. 同样删掉根域残留的 A/AAAA 记录。

顺手把 Cloudflare 账号的 **2FA** 打开。域名、DNS、隧道都在这个账号里，它比树莓派本身更值得保护。

### 6.2 在 Pi 上安装 cloudflared

```shell
sudo mkdir -p --mode=0755 /usr/share/keyrings
curl -fsSL https://pkg.cloudflare.com/cloudflare-main.gpg \
  | sudo tee /usr/share/keyrings/cloudflare-main.gpg >/dev/null
echo "deb [signed-by=/usr/share/keyrings/cloudflare-main.gpg] https://pkg.cloudflare.com/cloudflared any main" \
  | sudo tee /etc/apt/sources.list.d/cloudflared.list
sudo apt update && sudo apt install -y cloudflared
cloudflared --version
```

如果 apt 源不可用，也可以去 GitHub Releases 下载 `cloudflared-linux-arm64.deb`，`scp` 到 Pi 上 `sudo dpkg -i` 安装。

### 6.3 建隧道：Dashboard 一条命令

1. Cloudflare 控制台 → **Zero Trust → Networks → Tunnels**（不同版本入口略有差异，也可能在域名页的 Networking 下）→ Create a tunnel；
2. 类型选 **Cloudflared**，起个名字（比如 `pzpr`）；
3. 页面会给出一条安装命令，形如 `sudo cloudflared service install <TUNNEL_TOKEN>`，复制到 Pi 上执行；
4. `sudo systemctl status cloudflared --no-pager` 看到 active，日志里 DNS / QUIC / TCP / Cloudflare API 四项预检都通过，就说明隧道通了。

!!! danger "token 等于隧道密码"

    拿到 token 的人可以把流量引到自己的机器。它只应该出现在 Pi 的 `/etc/cloudflared/token`（权限 600）里，**不要**贴进聊天、截图或 Git 仓库。

    注意：`sudo cloudflared service install <TOKEN>` 这一行本身会被记进 shell 历史。请**先 SSH 登录 Pi 再粘贴执行**，不要在 Mac 上 `ssh pzpr '...<TOKEN>'`；执行完可以用 `history -d` 删掉那一条，或者先 `export HISTCONTROL=ignorespace`、在命令前加一个空格再执行。万一泄露：在 Dashboard 里 Rotate token，然后在 Pi 上 `sudo cloudflared service uninstall && sudo cloudflared service install <新TOKEN>`。

### 6.4 把公网主机名指向 127.0.0.1:8765

还是同一个隧道，**Routes → Add route → Published application**：

| 字段 | 填什么 |
| --- | --- |
| Subdomain | **留空**（表示根域 `pzpr-trace.net`） |
| Domain | `pzpr-trace.net` |
| Path | 留空 |
| Service URL | `http://127.0.0.1:8765` |

保存后等隧道状态变成 **Healthy**。Cloudflare 会自动建好 CNAME 并在边缘签发证书，Pi 上不用管任何证书。

!!! note "根域不让填、或者只想用 www？"

    我实测根域留空是可以的。如果界面非要求子域，填 `www`，再用一条 Redirect Rule 把根域 301 到 `www`；或者改用「本地 config.yml」的命名隧道方式，在 `ingress` 里直接写 `hostname: pzpr-trace.net`。

### 6.5 最后一段验收

```shell
# Pi 上
curl -sSI https://pzpr-trace.net/list.html | head -3    # 期望 HTTP/2 200
```

然后**手机关掉 WiFi、用 4G/5G 打开** <https://pzpr-trace.net/list.html>。能打开，就是真正上线了。

排错顺序永远是：服务 → SSH 端口转发 → 隧道 → DNS。服务起不来先看 `journalctl -u pzprjs`；本机能开、Mac 打不开，检查端口转发；Mac 能开、域名打不开，检查隧道和 DNS。**别一上来就怀疑域名。**


### 6.7 国内访问的真实情况

能打开，但**不保证快**。Cloudflare 免费套餐没有大陆节点，流量通常走香港、日本或美西，晚高峰可能变慢甚至偶发中断。我当晚在 Mac 上用 `curl` 实测公网首屏 1.63 秒，手机 4G 只验证了能正常打开（没有计时）。

如果以后觉得慢，可以先把 `cloudflared` 改成 HTTP/2：编辑 `/etc/systemd/system/cloudflared.service`，在 `ExecStart` 的 `tunnel run` 前加 `--protocol http2`，然后 `sudo systemctl daemon-reload && sudo systemctl restart cloudflared`。再不行就租一台香港 VPS 走 frp。好消息是：**域名和所有已经分享出去的链接都不用改**，只需要改 DNS 指向。这也是把域名和树莓派解耦的价值。

---

## 七、日常运维：更新、回滚、备份

### 7.1 更新：一条命令

```shell
# Mac：写完代码先本地构建自检，再提交推送
cd pzprjs && npm run build && git add -A && git commit -m "..." && git push origin main

# Mac → Pi：构建、发布、重启、健康检查，失败自动回滚
ssh -t pzpr 'sudo /opt/pzprjs/deploy/deploy.sh'
```

Pi 只跟踪 `origin/main`：不执行 `deploy.sh`，线上就永远是旧版本；分支怎么折腾都不影响。注意 `deploy/` 不在代码仓库里，改了部署脚本要重新 `scp`。

核对线上版本，三处应该对得上：

```shell
ssh pzpr 'readlink -f /opt/pzprjs/current'
curl -s https://pzpr-trace.net/p | grep -oE 'version [0-9a-f]+'
```

### 7.2 回滚

```shell
ssh pzpr
ls -1dt /opt/pzprjs/releases/*/ | head        # 看历史版本
sudo ln -sfn /opt/pzprjs/releases/<旧sha> /opt/pzprjs/current
sudo systemctl restart pzprjs
```

健康检查能发现「服务起不来」，但发现不了「页面逻辑不对」，后者用这个最快。

!!! note "回滚之后想再更新回最新版"

    直接再跑一次 `deploy.sh` 是没用的：目标 release 已经带 `.complete`，脚本会打印「版本已存在，无需部署」然后退出，线上还是旧版。两种回到最新版的办法：

    ```shell
    # 1) 把 current 指回最新 release
    LATEST=$(ls -1dt /opt/pzprjs/releases/*/ | head -n 1)
    sudo ln -sfn "${LATEST%/}" /opt/pzprjs/current
    sudo systemctl restart pzprjs

    # 2) 或者删掉标记，让 deploy.sh 重新构建一次
    sudo rm -f "$LATEST/.complete" && sudo /opt/pzprjs/deploy/deploy.sh
    ```

### 7.3 备份：每天自动，也能一条命令手动

把这两个单元保存到本地 `deploy/` 目录。如果 5.5 已经把它们连同 `backup-traces.sh` 一起传上去了，这里直接安装即可；还没传的话，补一次 `scp` 再继续：

```ini title="/etc/systemd/system/pzprjs-backup.service"
[Unit]
Description=Backup pzprjs trace SQLite database

[Service]
Type=oneshot
ExecStart=/opt/pzprjs/deploy/backup-traces.sh
UMask=0077
```

```ini title="/etc/systemd/system/pzprjs-backup.timer"
[Unit]
Description=Nightly pzprjs trace backup

[Timer]
OnCalendar=*-*-* 03:30:00
RandomizedDelaySec=300
Persistent=true

[Install]
WantedBy=timers.target
```

备份脚本本身只有几十行，思路是「在线快照 → 校验 → 压缩 → 保留 7 天 / 最多 14 份」。展开折叠块，把它存为 `deploy/backup-traces.sh`：

??? example "展开：backup-traces.sh（约 45 行，可直接保存取用）"

    ```bash
    #!/usr/bin/env bash
    # 以 root 运行：一致性备份 /var/lib/pzprjs/traces.sqlite
    set -euo pipefail

    DB=/var/lib/pzprjs/traces.sqlite
    DEST=/var/backups/pzprjs
    KEEP_DAYS=7
    KEEP_COUNT=14
    MIN_FREE_MB=1024

    [ -f "$DB" ] || { echo "数据库不存在: $DB" >&2; exit 1; }
    mkdir -p "$DEST"
    TS=$(date '+%Y%m%d-%H%M%S')-$$
    TMP="$DEST/traces-$TS.sqlite"
    OUT="$TMP.gz"
    trap 'rm -f "$TMP" "$OUT"' EXIT

    # 至少给磁盘留 1GB：不够就先删最旧的备份
    while [ "$(df -Pk "$DEST" | awk 'NR==2{print $4}')" -lt $((MIN_FREE_MB * 1024)) ]; do
      OLDEST=$(ls -1 "$DEST"/traces-*.sqlite.gz 2>/dev/null | head -n 1 || true)
      [ -n "$OLDEST" ] || { echo "空间不足且没有旧备份可删" >&2; exit 1; }
      rm -f "$OLDEST"
    done

    # 在线一致性快照：不要直接 cp 正在写入的数据库
    sqlite3 "$DB" ".backup '$TMP'"
    [ "$(sqlite3 "$TMP" 'PRAGMA integrity_check;')" = "ok" ]
    COUNT=$(sqlite3 "$TMP" 'SELECT COUNT(*) FROM traces;')
    gzip -6 "$TMP"
    chmod 600 "$OUT"
    trap - EXIT
    echo "[$(date '+%F %T')] 备份完成：$OUT（$COUNT 条记录）"

    # 保留策略：7 天 + 最多 14 份
    find "$DEST" -maxdepth 1 -name 'traces-*.sqlite.gz' -mtime +"$KEEP_DAYS" -delete
    TOTAL=$(ls -1 "$DEST"/traces-*.sqlite.gz | wc -l | tr -d ' ')
    if [ "$TOTAL" -gt "$KEEP_COUNT" ]; then
      ls -1 "$DEST"/traces-*.sqlite.gz | head -n $((TOTAL - KEEP_COUNT)) | xargs -r rm -f
    fi
    ```

安装定时器并手动跑一次：

```shell
sudo cp /opt/pzprjs/deploy/pzprjs-backup.service \
        /opt/pzprjs/deploy/pzprjs-backup.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now pzprjs-backup.timer
systemctl list-timers 'pzprjs-*' --no-pager

sudo /opt/pzprjs/deploy/backup-traces.sh     # 手动备份一次
sudo ls -lh /var/backups/pzprjs/
```

!!! question "为什么备份不能直接 `cp traces.sqlite`？"

    SQLite 开了 WAL 模式，最新的写入可能还在同目录的 `-wal` 文件里。直接拷贝数据库文件，很可能拷到一个「缺了最后几笔」的版本。`.backup` 会在数据库打开时做一致性快照，这是官方推荐的在线备份方式。

### 7.4 恢复

```shell
sudo systemctl stop pzprjs
sudo gunzip -c /var/backups/pzprjs/traces-<TS>.sqlite.gz > /tmp/restore.sqlite
sqlite3 /tmp/restore.sqlite 'PRAGMA integrity_check;'      # 必须输出 ok

sudo mv /var/lib/pzprjs/traces.sqlite /var/lib/pzprjs/traces.sqlite.broken-<TS>
sudo rm -f /var/lib/pzprjs/traces.sqlite-wal /var/lib/pzprjs/traces.sqlite-shm
sudo install -o pzprjs -g pzprjs -m 640 /tmp/restore.sqlite \
  /var/lib/pzprjs/traces.sqlite
sudo systemctl start pzprjs
curl -fsS -o /dev/null http://127.0.0.1:8765/list.html && echo "static OK"
test "$(curl -s -o /dev/null -w '%{http_code}' \
  http://127.0.0.1:8765/api/traces/aaaaaaaaaaaa)" = 404 && echo "api OK"
sqlite3 /var/lib/pzprjs/traces.sqlite 'SELECT COUNT(*) FROM traces;'   # 对照备份日志里的记录数
sudo chown pzprjs:pzprjs /var/lib/pzprjs && sudo chmod 750 /var/lib/pzprjs
```

**`list.html` 返回 200 只能说明服务起来了，不能说明数据库恢复成功**——静态页不经过 SQLite，库坏了它也照样 200。

!!! warning "恢复时的两个细节"

    - 替换数据库前**先删掉旧的 `-wal` / `-shm`**，否则 SQLite 可能把旧日志回放到新库上；
    - 备份文件是 `600 root`，普通用户直接 `scp` 会 `Permission denied`。先 `sudo cp` 到 `/tmp`、改属主，再从 Mac 拉。

    另外建议每季度做一次**恢复演练**：把最新备份解压到 `/tmp`，跑一遍 `integrity_check` 和 `COUNT(*)`，**不要动线上库**。

### 7.5 数据与批量导入

数据库只有一个文件，路径固定。更新代码不会碰它；反过来，删掉 `/var/lib/pzprjs` 就是删库。

如果要批量导入几万条轨迹，**不要**走公网一条条 POST。正确姿势是：停服务 → 先备份 → 用 `pzprjs` 用户跑 `sqlite3` 事务批量 INSERT（每 500–1000 条 commit 一次）→ `integrity_check` + `COUNT(*)` → 起服务。或者**不停服务**，用 SSH 端口转发把 Pi 的 `127.0.0.1:8765` 映到本机，再写脚本 POST（本机来源免限流，服务端还会帮你校验字段、生成 ID）。

!!! note "SD 卡会不会被写坏？"

    读不磨损，写才磨损。一次保存几 KB、一天几十次，可以忽略。真正伤卡的是：断电时正在写入、廉价卡加欠压电源、日志刷屏、数据库无限膨胀。所以：用官方电源、断电前 `sudo poweroff`、gzip 备份并限制份数、顺手看一眼 `journalctl --disk-usage` 别让日志无限增长。

    数据库真涨到 1–2GB 时，再考虑换 NVMe，或者上 Litestream 做增量备份——那是下一阶段的事，不影响现在的方案。

---

## 八、断电、搬家和换 WiFi

这是我在开工前最关心的几个问题，也是「自建」和「云服务」最不一样的地方：

| 场景 | 会发生什么 | 你要做什么 |
| --- | --- | --- |
| 停电 / 忘记交电费 | 网站暂时打不开；来电后 Pi 自动开机，systemd 拉起服务，隧道重连、通常几分钟内自动恢复（预期值，本文未实测） | 开电费自动缴费；做一次「拔电重启」演练确认真的会自动恢复 |
| 室友重启路由器 / 换路由器 | 不需要改任何路由器设置；Pi 重新联网后隧道自动重连 | 无 |
| WiFi 密码变了 | Pi 连不上网，站点失联 | 提前用 `nmcli` 把手机热点存成一个 autoconnect 的备用连接；密码变了就靠它连进去改 WiFi |
| 搬家 / 换住处 | 域名、隧道、数据库全不变；停机时间 = 搬家 + 新宽带开通 | 带走 Pi、电源和 SD 卡，新家重新配 WiFi 即可 |
| SD 卡坏了 | 站点失联，数据可能全丢 | 重烧系统、重跑部署（约 1 小时），再用备份恢复数据库 |

!!! tip "树莓派不是备份"

    每周把 `/var/backups/pzprjs/` 里最新的 `.gz` 拷回你的电脑或网盘（备份是 `600 root`，先 `sudo cp` 到 `/tmp` 并改属主，再在 Mac 上 `scp`）。数据库很小，成本可以忽略。我这次上线是凌晨两点半，异地备份和断电演练都顺手留给了「明天」——**它们其实也是上线的一部分，别拖。**

---

## 九、当晚踩过的坑

| 坑 | 现象 | 解法 |
| --- | --- | --- |
| GitHub 克隆超时 | `RPC failed; curl 28 ...` | 直接重试；或 `git -c http.version=HTTP/1.1 clone`；或在 Mac 上打包后 `scp` |
| `scp` 被拒 | `Permission denied (publickey)` | 私钥不是默认名，`scp` 也要加 `-i ~/.ssh/pzpr_ed25519`，或配好 `~/.ssh/config` |
| Pi 上没有 `dig` | `dig: command not found` | Lite 镜像不带 dnsutils；用 `curl -sSI` 验证，或 `apt install -y dnsutils` |
| `pzpr.local` 连不上 | 路由器 AP 隔离、macOS 本地网络权限、首启未完成 | 路由器后台按主机名/MAC 找 IP，`ssh pi@<PI_LAN_IP>`；macOS 系统设置里允许「终端」访问本地网络 |
| 把 Mac 命令粘到 Pi | `brew: command not found` | `brew` 是 macOS 的，Pi 上用 apt 装 cloudflared |
| locale 警告刷屏 | `LC_CTYPE=UTF-8 ... cannot change locale` | 不影响部署；想消掉就改 `AcceptEnv`（见 3.3） |
| 先 enable 后部署 | 服务启动失败，`current` 不存在 | 顺序反过来：先 `deploy.sh`，再 `enable --now` |
| 数据库「消失」 | 换版本后记录没了 | unit 里的 `--db` 必须写绝对路径 |
| 根路径是文件列表 | 打开域名看到目录 | 发布脚本生成一个跳转到 `list.html` 的 `index.html` |
| Cloudflare 邮箱登录没密码 | 改密码却要求旧密码 | 别走「修改密码」，走登录页的「忘记密码」流程首次设置 |
| 旧数据库没迁移 | 旧分享链接 404 | 上线前先迁；没迁的话新库从空开始，旧链接会失效 |
| 担心根域不能留空 | Dashboard 看起来必填子域 | 实测留空可以；不行就用 `www` + 301，或本地 config 隧道 |

---

## 十、上线检查清单

- [ ] Mac 上的代码已经 `git push` 到 GitHub；
- [ ] Pi 是 64 位系统，SSH 公钥登录可用，时间已同步；
- [ ] `node -v` 输出 ≥ 24；
- [ ] `systemctl status pzprjs` 是 `active` 且 `enabled`；
- [ ] `curl http://127.0.0.1:8765/list.html` 返回 200；
- [ ] `/api/traces/aaaaaaaaaaaa` 返回 404；
- [ ] `readlink -f /opt/pzprjs/current` 有值；
- [ ] 备份 timer 已 enable，手动备份成功，`PRAGMA integrity_check` 输出 `ok`；
- [ ] `deploy.sh` 再跑一次会输出「版本已存在，无需部署」（要验证更新链路，得先 push 一个新 commit）；
- [ ] 域名 Active，隧道 Healthy，主机名指向 `127.0.0.1:8765`；
- [ ] 手机关 WiFi 用 4G 能打开 `https://pzpr-trace.net`；
- [ ] `sudo reboot` 后两分钟，公网自动恢复；
- [ ] 最新备份已拷回自己的电脑；
- [ ] Cloudflare 开了 2FA；域名自动续费已开，日历里有到期提醒。

---

## 参考

- [Cloudflare Tunnel 文档](https://developers.cloudflare.com/tunnel/)
- [Cloudflare Registrar](https://developers.cloudflare.com/registrar/)
- [Raspberry Pi 官方文档](https://www.raspberrypi.com/documentation/)
- [pzprjs-trace 仓库](https://github.com/SmilingWayne/pzprjs-trace)（本文部署的项目）
- [pzprjs 上游项目](https://github.com/robx/pzprjs)

!!! note "END"
