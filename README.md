# TamaDock

[![Stack checks](https://github.com/reneiw/tamadock/actions/workflows/check.yml/badge.svg)](https://github.com/reneiw/tamadock/actions/workflows/check.yml)
[![Docker Compose](https://img.shields.io/badge/Docker%20Compose-v2-2496ED.svg?logo=docker&logoColor=white)](https://docs.docker.com/compose/)
[![PHP](https://img.shields.io/badge/PHP-7.4--8.5-777BB4.svg?logo=php&logoColor=white)](#php-版本与扩展)
[![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg)](https://github.com/the-shop/mitnc/blob/main/LICENSE)

TamaDock 是一套基于 Docker Compose 的 PHP 本地开发环境，覆盖传统 PHP-FPM / Laravel、Hyperf 协程服务以及常用的数据库、缓存、队列和对象存储组件。各组件按需启动，代码目录通过 bind mount 挂载进容器。

## 特性

- **PHP 运行时可选**：支持 PHP 7.4–8.5 配置模板，内置 `workspace`、`php-fpm` 和基于 Supervisord 的 `php-worker`。
- **Swoole / Hyperf**：独立 `hyperf` 服务，支持自定义应用入口与启动命令。
- **常用扩展开关**：通过环境变量按需编译 rdkafka、gRPC、Protobuf、Swoole、Xdebug、XLSWriter、XHProf、MongoDB、Aho-Corasick 等扩展。
- **Web 网关二选一**：默认 OpenResty / Nginx，另提供带 Cloudflare DNS 插件的 Caddy（`caddy` profile，支持 DNS-01 证书）。
- **完整周边服务**：MySQL、PostgreSQL、Redis（Valkey 镜像）、MongoDB、RabbitMQ、OpenSearch、OpenSearch Dashboards、RustFS（兼容 S3，并保留 `minio` 网络别名）和 MailHog。
- **启动依赖与健康检查**：核心服务带 healthcheck，按 `workspace → php-fpm → nginx` 的顺序等待就绪后启动。
- **离线回归测试**：测试只解析 Compose 配置和检查 Dockerfile / ini，不构建镜像、不启动或改动现有容器。

## 环境要求

- Docker Engine / Docker Desktop
- Docker Compose **v2**（`docker compose version` 可用，需支持 healthcheck `start_interval`）
- Python 3（仅运行测试时需要，全部使用标准库）

> OpenSearch 默认配置为 `-Xms2048m -Xmx2048m`，并启用 `bootstrap.memory_lock`。Docker Desktop 需要预留足够内存；不需要搜索功能时建议只启动所需服务，而不是裸跑 `docker compose up -d`。

## 服务一览

除 `caddy` 属于 Compose profile（默认不启动）外，下表服务都在主 Compose 配置中定义。端口均为宿主机默认映射，可在 `.env` 中调整带变量名的端口。

| 服务 | 说明 | 默认宿主机端口 / 访问方式 |
| --- | --- | --- |
| `workspace` | PHP CLI、Composer、Git、常用扩展与别名，可选 Node.js | `6001`、`6666`；平时用 `exec` 进入 |
| `php-fpm` | PHP-FPM，挂载 `php${PHP_VERSION}.ini` | 内部 `9000`；Xdebug 宿主机 `${PHP_FPM_XDEBUG_PORT}`（默认 `9003`） |
| `php-worker` | Supervisord 托管的队列消费者 / 定时任务 | 无对外端口 |
| `hyperf` | Hyperf 应用服务 | `${HYPERF_HOST_HTTP_PORT}`（默认 `9501`） |
| `nginx` | OpenResty，站点配置挂载到 `sites-available` | `${NGINX_HOST_HTTP_PORT}`（`80`）、`${NGINX_HOST_HTTPS_PORT}`（`443`） |
| `caddy` | Caddy + `caddy-dns/cloudflare`，仅在 `--profile caddy` 下启用 | `${CADDY_HOST_HTTP_PORT}`（`8080`）、`${CADDY_HOST_HTTPS_PORT}`（`8443`）、固定 `10080` |
| `mysql` | MySQL | `${MYSQL_PORT}`（默认 `3306`） |
| `postgres` | PostgreSQL | `${POSTGRES_PORT}`（默认 `5432`） |
| `redis` | 使用 `valkey/valkey` 镜像，开启密码认证 | `${REDIS_PORT}`（默认 `6379`） |
| `mongo` | MongoDB | `${MONGODB_PORT}`（默认 `27017`） |
| `rabbitmq` | RabbitMQ | AMQP `5672`、管理后台 `15672`、管理 HTTPS `15671`、Web STOMP `15674` |
| `opensearch` | OpenSearch 单节点，安全插件关闭，副本数默认 `0` | HTTP `9200`、transport `9300` |
| `opensearch-dashboards` | OpenSearch Dashboards（目录名为 `kibana/`） | `${OPENSEARCH_DASHBOARDS_HTTP_PORT}`（默认 `5601`） |
| `rustfs` | RustFS 对象存储，兼容 S3；网络别名为 `minio` | S3 API `9000`、控制台 `9001` |
| `mailhog` | 本地邮件捕获 | SMTP `1025`、Web UI `8025`（固定映射） |

仓库还保留了 `mariadb/Dockerfile` 与配置，但当前 `docker-compose.yml` 未定义 `mariadb` 服务；需要时请在 Compose override 文件中自行添加。

### 为什么 `redis` 服务默认使用 Valkey？

TamaDock 的 `redis` 服务实际构建的是 [`valkey/valkey`](https://github.com/valkey-io/valkey) 镜像（见 `redis/Dockerfile`），而不是 `redis` 官方镜像。主要有这么几点考虑：

1. **避开 Redis 服务端许可证反复变动带来的合规不确定性**
   - Redis 从 7.4 起把核心服务端从 BSD-3-Clause 改为 RSALv2 / SSPLv1 双许可；这两者都不是 OSI 认可的开源许可证（尤其 SSPL 常被归类为 source-available），在二次分发、托管服务或公司内部开源合规审查中容易额外添麻烦。
   - Redis 8 后续虽然新增了 AGPLv3 选项，但 AGPL 的网络 copyleft 条款同样不是每个项目都愿意接受的义务。Valkey 则是社区从 **BSD-3-Clause 许可的 Redis OSS 7.2.4** fork 出来的分支，继续沿用宽松的 BSD-3-Clause，许可证预期稳定。
2. **治理更中立，不被单一厂商 license 策略牵着走**
   - Valkey 由 Linux Foundation 托管、社区共同维护。对本地开发环境和团队通用脚手架来说，基础缓存组件换个上游治理模式，比每次跟着厂商调整服务条款更省心。
3. **主流应用基本零改动平替**
   - Valkey 兼容 Redis 的 RESP 协议、核心数据结构、常用命令和持久化模型。对 Laravel（session / cache / queue）、Symfony、普通 PHP 应用以及 PhpRedis / Predis 来说，连接地址填 `redis:6379` 就能用。
   - 注意区分「客户端」和「服务端」：`php-fpm` 里安装的 PHP 扩展 `redis`（`ext-redis`）只是客户端驱动，名字里带 Redis 不代表服务端必须用 Redis 官方镜像。

**为什么服务名、环境变量和目录还叫 `redis`？**

这是故意的兼容层命名，不是写漏了：

- 保留 Compose 服务名 `redis`，应用容器内继续连 `redis:6379`，已有项目的 `REDIS_HOST=redis` 不用改。
- 保留 `REDIS_PORT`、`REDIS_PASSWORD`、`REDIS_VERSION` 以及 `${DATA_PATH_HOST}/redis` 数据目录，老 `.env` 和 Laravel / Hyperf 配置可以直接沿用。
- PHP 扩展名本来就是 `ext-redis`，保持这一套名字反而比把服务改叫 `valkey` 再让所有业务项目跟着改更合理。

**使用上的两个注意点：**

- `REDIS_VERSION` 现在控制的是 **Valkey 镜像 tag**（`valkey/valkey:${REDIS_VERSION}`），不是 Redis 官方版本号；`.env.example` 默认 `latest`，想要可复现的环境建议显式 pin 成具体 Valkey 版本。
- 「平替」指的是 RESP 协议与 Redis 7.2 世代的核心能力兼容，不代表 Redis 7.4 / 8.x 后来新增的专属功能或专有模块在 Valkey 里都有。健康检查已明确使用镜像自带的 `valkey-cli` 探测，服务端密码仍通过 `REDIS_PASSWORD` 注入。

## 快速开始

以下示例以 **Laravel / 普通 PHP-FPM 项目 + Nginx + MySQL + Redis** 为例。

### 1. 准备配置

```bash
cp .env.example .env
```

至少检查并修改这些项：

- `APP_CODE_PATH_HOST`：宿主机代码根目录，默认 `../`。容器内统一挂载到 `APP_CODE_PATH_CONTAINER`（默认 `/var/www`）。
  - 例如 TamaDock 与项目同在 `code/` 下：`code/tamadock` 的默认 `../` 对应 `code/`，项目 `code/laravel` 在容器里就是 `/var/www/laravel`。
  - 如果项目在其他位置，改成绝对路径或正确的相对路径。
- 数据库密码、`REDIS_PASSWORD`、`RUSTFS_SECRET_KEY`：`.env.example` 只提供本地占位值，非本地环境务必改掉。
- `WORKSPACE_TIMEZONE` / `PUID` / `PGID`：按本机时区和当前用户 ID 调整，减少挂载目录权限问题。

### 2. 添加 Nginx 站点

`nginx.conf` 只会加载 `/etc/nginx/sites-available/*.conf`（对应仓库的 `nginx/sites/`），不会自动加载 `.example` 文件。复制一个模板：

```bash
cp nginx/sites/laravel.conf.example nginx/sites/laravel.conf
```

默认模板的关键值为：

- `server_name laravel.test;`
- `root /var/www/laravel/public;`

按你的实际目录修改 `root` 和 `server_name`，然后把域名指向本机：

```text
127.0.0.1 laravel.test
```

将上面一行加入系统 `hosts` 文件（macOS / Linux 为 `/etc/hosts`）。`nginx/sites/*.conf` 已被 `.gitignore` 忽略，不会被误提交。其他模板（`app`、`symfony`、`octane`、`node` 等）同样复制为 `.conf` 后使用。HTTPS 证书可放入 `nginx/ssl/`（挂载到容器 `/etc/nginx/ssl`），再在站点配置中开启 `443 ssl`。

### 3. 构建并启动

```bash
docker compose up -d --build workspace php-fpm nginx mysql redis
docker compose ps
```

建议显式列出要启动的服务：不带服务名执行 `docker compose up -d` 会启动所有非 profile 服务（包括 Hyperf、OpenSearch、Dashboards、RabbitMQ、MongoDB、PostgreSQL、RustFS 等）。

### 4. 进入容器与验证

```bash
# 进入 workspace 安装依赖、执行迁移等
docker compose exec workspace bash

# 在 workspace 内（路径按实际项目调整）
cd /var/www/laravel
composer install

# 查看服务状态与日志
docker compose ps
docker compose logs -f php-fpm nginx
```

hosts 配置好后访问 `http://laravel.test`。PHP-FPM 容器内的连接地址使用 Compose 服务名：

- MySQL：`mysql:3306`（库名/用户见 `MYSQL_DATABASE`、`MYSQL_USER`）
- PostgreSQL：`postgres:5432`
- Redis / Valkey：`redis:6379`（必须填写 `REDIS_PASSWORD`）
- MongoDB：`mongo:27017`
- RabbitMQ：`rabbitmq:5672`
- OpenSearch：`http://opensearch:9200`
- MailHog SMTP：`mailhog:1025`，Web 查看 `http://localhost:8025`
- RustFS：`http://rustfs:9000` 或兼容别名 `http://minio:9000`

## Web 入口：Caddy（可选）

Caddy 位于 `caddy` profile，镜像内通过 `xcaddy` 编译了 `caddy-dns/cloudflare`：

```bash
docker compose --profile caddy up -d --build caddy
```

- `.env.example` 把 Caddy 映射到 `8080` / `8443`，所以默认不会和 Nginx 的 `80` / `443` 冲突。若要独占 80/443，请先停掉 Nginx 或调整两组端口变量。
- 站点文件放在 `caddy/caddy/sites/` 下，主 `Caddyfile` 末尾通过 `import sites/*` 引入。公共 PHP 片段 `common_php` 已定义 `php_fastcgi php-fpm:9000`、请求体上限和日志格式。
- 需要 Cloudflare DNS-01 证书时，在 `.env` 中配置真实的 `CADDY_CF_DNS_EMAIL` 和 `CADDY_CF_API_TOKEN`；容器内分别接收为 `EMAIL` 和 `CF_API_TOKEN`。
- Caddy 同样依赖 `php-fpm` 健康检查通过后才启动，并挂载同一份代码目录（容器内路径由 `APP_CODE_PATH_CONTAINER` 决定，站点配置里要对应写成 `/var/www/...`）。

## Hyperf

`hyperf` 服务通过以下变量控制启动：

| 变量 | `.env.example` 默认值 | 作用 |
| --- | --- | --- |
| `HYPERF_VERSION` | `latest` | `hyperf/hyperf` 镜像 tag |
| `HYPERF_APP_PATH` | `/var/www/troy` | 容器内 Hyperf 项目根目录，入口为 `${HYPERF_APP_PATH}/bin/hyperf.php` |
| `HYPERF_START_COMMAND` | `server:watch` | 传给 `hyperf.php` 的启动命令 |
| `HYPERF_HOST_HTTP_PORT` | `9501` | 宿主机映射端口（容器内固定监听 `9501`） |

确认 `HYPERF_APP_PATH` 指向挂载后的项目路径，并检查项目监听端口与容器 `9501` 一致，然后启动：

```bash
docker compose up -d --build hyperf
```

该服务默认依赖 `redis` 健康检查通过。Hyperf 镜像支持 `HYPERF_INSTALL_RDKAFKA`、`HYPERF_INSTALL_GRPC`、`HYPERF_INSTALL_PROTOBUF`、`HYPERF_INSTALL_XLS_WRITER`、`HYPERF_INSTALL_AHOCORASICK` 开关。

## 队列与定时任务（php-worker）

`php-worker` 使用 Supervisord 前台运行，挂载：

- 配置目录：`./php-worker/supervisord.d` → `/etc/supervisord.d`（仅加载 `*.conf`）
- 日志目录：`./logs/php-worker` → `/var/log/supervisor`

仓库提供了两个示例：

- `laravel-worker.conf.example`：`artisan queue:work`
- `laravel-scheduler.conf.example`：循环执行 `artisan schedule:run`

复制为 `.conf` 后启用。**注意把示例里的 `user=laradock` 改成容器内实际存在的用户 `tamadock`**（镜像默认创建的用户名为 `tamadock`），并按项目路径检查 `command` 与日志权限：

```bash
cp php-worker/supervisord.d/laravel-worker.conf.example \
   php-worker/supervisord.d/laravel-worker.conf
# 编辑 user / command 后构建并启动
docker compose up -d --build php-worker

# 后续只改了 supervisord 配置时
docker compose restart php-worker
```

## 常用配置

### 路径与项目名

| 变量 | 说明 |
| --- | --- |
| `COMPOSE_PROJECT_NAME` | Compose 项目名，默认 `tamadock` |
| `APP_CODE_PATH_HOST` | 宿主机代码根目录，默认 `../` |
| `APP_CODE_PATH_CONTAINER` | 容器内挂载目标，默认 `/var/www` |
| `APP_CODE_CONTAINER_FLAG` | 挂载 flag，默认 `:cached` |
| `DATA_PATH_HOST` | 数据持久化根目录，默认 `~/.tamadock/data` |
| `DEBIAN_VERSION` | `workspace` / `php-fpm` / `php-worker` 的 Debian 基础镜像代号，默认 `bookworm` |

### PHP 版本与扩展

`.env` 中的 `PHP_VERSION` 同时传给 `workspace`、`php-fpm` 和 `php-worker`（Hyperf 使用自己的 `HYPERF_VERSION` 基础镜像）。仓库提供 `php-fpm/php7.4.ini` 到 `php-fpm/php8.5.ini` 模板，`php-fpm` 会把 `php-fpm/php${PHP_VERSION}.ini` 挂载为容器内的 `php.ini`。

可选扩展通过 `<组件前缀>_INSTALL_<扩展名>` 控制：

| 前缀 | 可用开关 |
| --- | --- |
| `WORKSPACE_` | `RDKAFKA`、`GRPC`、`PROTOBUF`、`XLS_WRITER`、`AHOCORASICK`、`SWOOLE`、`NODE`（版本由 `WORKSPACE_NODE_VERSION` 指定） |
| `PHP_FPM_` | `RDKAFKA`、`GRPC`、`PROTOBUF`、`XLS_WRITER`、`AHOCORASICK`、`SWOOLE`、`XDEBUG`、`XHPROF`、`MONGO` |
| `PHP_WORKER_` | `RDKAFKA`、`GRPC`、`PROTOBUF`、`XLS_WRITER`、`AHOCORASICK`、`SWOOLE` |
| `HYPERF_` | `RDKAFKA`、`GRPC`、`PROTOBUF`、`XLS_WRITER`、`AHOCORASICK` |

例如开启 Xdebug：

```dotenv
PHP_FPM_INSTALL_XDEBUG=true
PHP_FPM_XDEBUG_PORT=9003
```

修改后需要重新构建并替换容器：

```bash
docker compose up -d --build php-fpm
```

注意：

- `php-fpm/xdebug.ini` 默认 `xdebug.mode=off`、`start_with_request=trigger`；开启扩展后还需按调试需求调整 `xdebug.mode` / IDE 配置。
- Dockerfile 中 Xdebug 固定为 `3.4.0`，更换较老或较新的 `PHP_VERSION` 时请确认扩展版本兼容性。
- 核心扩展（如 `pdo_mysql`、`pdo_pgsql`、`redis`、`igbinary`、`msgpack`、`gd`、`intl`、`sockets`、`opcache` 等）默认已编译启用。

### 数据与日志持久化

- **绑定目录（位于 `DATA_PATH_HOST` 下）**：`mysql/`、`postgres/`、`redis/`、`mongo/`、`mongo_config/`、`rabbitmq/`。
- **命名卷**：`rustfs`、`opensearch`（卷名带 Compose 项目前缀）。查看可用 `docker volume ls`。
- **本地日志目录**：`./logs/php-fpm/`、`./logs/nginx/`、`./logs/php-worker/`、`./logs/caddy/`。
- `.env`、`logs/`、`data/` 均已被 `.gitignore` 忽略。

## 常用命令

```bash
# 校验配置（含 caddy profile）
docker compose --env-file .env.example --profile '*' config --quiet

# 查看运行状态与健康状态
docker compose ps

# 重建指定服务
docker compose up -d --build php-fpm php-worker

# 查看日志
docker compose logs -f php-fpm
docker compose logs -f php-worker

# 在 workspace 执行一次性命令
docker compose exec workspace php -v
docker compose exec workspace composer --version

# 停止服务（保留数据卷和 bind mount 数据）
docker compose down

# 连命名卷一起清理（会删除 RustFS / OpenSearch 命名卷中的数据，谨慎使用）
docker compose down -v
```

`docker compose down -v` 不会删除 MySQL、PostgreSQL、Redis、MongoDB 等存放在 `DATA_PATH_HOST` 下的 bind mount 数据；如需彻底清理，请先备份再手动处理对应目录。

## 测试与 CI

测试只依赖 Docker Compose CLI 和 Python 3 标准库，不需要先复制 `.env`，也不会启动容器：

```bash
docker compose --env-file .env.example --profile '*' config --quiet
python3 -B -m unittest discover -s tests -v
```

覆盖内容包括：

- `.env.example` 变量与 Compose / Dockerfile `ARG` 的完整接线，端口冲突与配置缺省报错
- PHP 7.4–8.5 版本矩阵、扩展开关与启用逻辑、基础镜像与工具链约束
- 健康检查、启动顺序、含特殊字符密码下的 healthcheck 稳定性
- 镜像版本参数、日志 / OPcache / Xdebug 配置与启动耗时基准回归

GitHub Actions 工作流见 [`.github/workflows/check.yml`](.github/workflows/check.yml)，在 push 和 pull request 时自动执行以上检查。

## 目录结构

```text
tamadock/
├── docker-compose.yml        # 服务编排、healthcheck 与 caddy profile
├── .env.example              # 环境变量模板
├── workspace/                # PHP CLI + Composer 开发容器与别名
├── php-fpm/                  # PHP-FPM 镜像、各版本 php.ini、Xdebug/OPcache 配置
├── php-worker/               # Supervisord 队列/调度容器与配置模板
├── hyperf/                   # Hyperf 镜像
├── nginx/                    # OpenResty 镜像、主配置、站点模板、SSL 与日志轮转
├── caddy/                    # Caddy + Cloudflare DNS 插件及站点目录
├── mysql/ postgres/          # 数据库镜像与配置
├── mariadb/                  # MariaDB Dockerfile（当前未接入 Compose）
├── redis/                    # Valkey/Redis 配置与镜像
├── mongo/ rabbitmq/          # MongoDB 与 RabbitMQ
├── elasticsearch/            # OpenSearch Dockerfile（含 analysis 目录挂载）
├── kibana/                   # OpenSearch Dashboards Dockerfile
├── mailhog/                  # MailHog 镜像
├── tests/                    # 离线回归测试与启动基准脚本
└── LICENSE                   # MITNC-1.0 许可证
```

## 许可证

本项目采用 [`MIT + NO CLAUDE License (MITNC-1.0)`](LICENSE)，SPDX 标识为 `LicenseRef-MITNC-1.0`，许可证来源：[the-shop/mitnc](https://github.com/the-shop/mitnc)。

- **条款概要**：对除 `Excluded Party`（包括 Anthropic, PBC 及其关联方、代表其行事的 crawlers / 训练评估流水线 / 产品与内部研究模型等）以外的使用者，授予 MIT 风格的复制、修改、合并、发布、分发、再许可和销售权限；完整边界、TDM opt-out 与 flow-down 要求以 [`LICENSE`](LICENSE) 原文为准。
- **Source-available，而非 OSI Open Source**：由于针对特定组织限制授权，MITNC-1.0 不符合 OSI 开源定义；GitHub 会将其显示为 `Other` / 自定义许可证。
- **第三方代码与镜像**：各基础镜像、软件包和第三方组件仍受各自原始许可证约束，本许可证不替代或移除其原有声明。
