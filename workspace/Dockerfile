# syntax=docker/dockerfile:1

ARG PHP_VERSION=8.3
ARG DEBIAN_VERSION=bookworm

FROM php:${PHP_VERSION}-cli-${DEBIAN_VERSION}

RUN set -eu; \
    export DEBIAN_FRONTEND=noninteractive; \
    apt-get update -qq; \
    apt-get install -yqq \
    apt-utils \
    curl \
    git \
    gnupg2 \
    libcurl4-openssl-dev \
    libfreetype6-dev \
    libicu-dev \
    libjpeg-dev \
    liblz4-dev \
    libmcrypt-dev \
    libmemcached-dev \
    libonig-dev \
    libpng-dev \
    libpq-dev \
    libreadline-dev \
    libsqlite3-dev \
    libssl-dev \
    libwebp-dev \
    libxpm-dev \
    libxml2-dev \
    zlib1g-dev \
    libzip-dev \
    unixodbc-dev \
    zip \
    unzip; \
    rm -rf /var/lib/apt/lists/*; \
    pecl channel-update pecl.php.net; \
    install_php_ext() { \
      extension="$1"; \
      if ! php -m | grep -qi "^${extension}$"; then \
        docker-php-ext-install -j"$(nproc)" "${extension}"; \
      fi; \
    }; \
    for extension in \
      bcmath curl dom exif fileinfo intl mbstring mysqli pcntl \
      pdo_mysql pdo_pgsql pdo_sqlite pgsql readline simplexml sockets \
      sysvmsg sysvsem sysvshm xml xmlreader xmlwriter zip; do \
      install_php_ext "${extension}"; \
    done; \
    if ! php -m | grep -qi 'pdo_odbc'; then \
      docker-php-ext-configure pdo_odbc --with-pdo-odbc=unixODBC,/usr; \
      docker-php-ext-install -j"$(nproc)" pdo_odbc; \
    fi; \
    docker-php-ext-configure gd \
      --prefix=/usr \
      --with-jpeg \
      --with-webp \
      --with-xpm \
      --with-freetype; \
    docker-php-ext-install -j"$(nproc)" gd; \
    pecl install igbinary; \
    pecl install -D 'enable-redis-igbinary="yes" enable-redis-lz4="yes"' redis; \
    docker-php-ext-enable igbinary redis; \
    if ! php -m | grep -qi '^msgpack$'; then \
      pecl install msgpack; \
      docker-php-ext-enable msgpack; \
    fi; \
    php -m | grep -qi 'intl'; \
    php -m | grep -qi 'msgpack'; \
    php -m | grep -qi 'pdo_odbc'; \
    php -m | grep -qi 'pdo_pgsql'; \
    php -m | grep -qi 'sockets'; \
    php -m | grep -qi 'opcache'; \
    rm -rf /tmp/* /var/tmp/*; \
    rm -f /var/log/lastlog /var/log/faillog

ARG INSTALL_RDKAFKA=false
ARG INSTALL_GRPC=false
ARG INSTALL_PROTOBUF=false
ARG INSTALL_AHOCORASICK=false
ARG INSTALL_XLS_WRITER=false
ARG INSTALL_SWOOLE=false

RUN set -eu; \
    if [ "${INSTALL_RDKAFKA}" = true ]; then \
        apt-get update -qq; \
        DEBIAN_FRONTEND=noninteractive apt-get install -yqq --no-install-recommends librdkafka-dev; \
        rm -rf /var/lib/apt/lists/*; \
        pecl install rdkafka; \
        docker-php-ext-enable rdkafka; \
        php -m | grep -qi '^rdkafka$'; \
    fi; \
    if [ "${INSTALL_GRPC}" = true ]; then \
        pecl install grpc; \
        docker-php-ext-enable grpc; \
        php -m | grep -qi '^grpc$'; \
    fi; \
    if [ "${INSTALL_PROTOBUF}" = true ]; then \
        pecl install protobuf; \
        docker-php-ext-enable protobuf; \
        php -m | grep -qi '^protobuf$'; \
    fi; \
    if [ "${INSTALL_AHOCORASICK}" = true ]; then \
        git clone --depth 1 https://git.papamk.com/packagist/aho-corasick.git /tmp/aho-corasick; \
        (cd /tmp/aho-corasick && ./build.sh); \
        cp /tmp/aho-corasick/.libs/ahocorasick.so "$(php-config --extension-dir)/ahocorasick.so"; \
        docker-php-ext-enable ahocorasick; \
        php -m | grep -qi '^ahocorasick$'; \
    fi; \
    if [ "${INSTALL_XLS_WRITER}" = true ]; then \
        pecl install xlswriter; \
        docker-php-ext-enable xlswriter; \
        php -m | grep -qi '^xlswriter$'; \
    fi; \
    if [ "${INSTALL_SWOOLE}" = true ]; then \
        pecl install swoole; \
        docker-php-ext-enable swoole; \
        php -m | grep -qi '^swoole$'; \
    fi; \
    rm -rf /tmp/* /var/tmp/*

ARG INSTALL_NODE=false
ARG NODE_VERSION=node
ENV NVM_DIR="/root/.nvm"

RUN <<'EOF'
#!/bin/bash
set -eo pipefail
if [ "${INSTALL_NODE}" = true ]; then
    mkdir -p "$NVM_DIR"
    curl -fsSL https://raw.githubusercontent.com/nvm-sh/nvm/v0.39.2/install.sh | PROFILE=/dev/null bash
    . "$NVM_DIR/nvm.sh"
    nvm install "$NODE_VERSION"
    nvm use "$NODE_VERSION"
    nvm alias default "$NODE_VERSION"
    npm cache clean --force
    echo 'export NVM_DIR="$NVM_DIR"' >> ~/.bashrc
    echo '[ -s "$NVM_DIR/nvm.sh" ] && . "$NVM_DIR/nvm.sh"' >> ~/.bashrc
fi
EOF

COPY --from=composer:2 /usr/bin/composer /usr/local/bin/composer

ARG TZ=UTC
ENV TZ=${TZ}

RUN ln -snf /usr/share/zoneinfo/"$TZ" /etc/localtime && echo "$TZ" > /etc/timezone

COPY ./laravel.ini /usr/local/etc/php/conf.d/
COPY ./aliases.sh /root/aliases.sh
COPY ./aliases.sh /home/laradock/aliases.sh

RUN sed -i 's/\r//' /root/aliases.sh && \
  echo "" >> ~/.bashrc && \
  echo "# Load Custom Aliases" >> ~/.bashrc && \
  echo "source ~/aliases.sh" >> ~/.bashrc && \
  echo "export PS1='[\u@\h \W]$'" >> ~/.bashrc && \
  echo "" >> ~/.bashrc

ARG PUID=1000
ARG PGID=1000
RUN groupadd -o -g "${PGID}" tamadock && \
    useradd -o -u "${PUID}" -g tamadock -m -s /bin/bash tamadock

WORKDIR /var/www
