# syntax=docker/dockerfile:1

ARG PHP_VERSION=8.3
ARG DEBIAN_VERSION=bookworm

FROM php:${PHP_VERSION}-fpm-${DEBIAN_VERSION}

RUN set -eu; \
    export DEBIAN_FRONTEND=noninteractive; \
    apt-get update; \
    apt-get install -y --no-install-recommends \
            curl \
            git \
            libcurl4-openssl-dev \
            libfreetype6-dev \
            libicu-dev \
            libjpeg-dev \
            liblz4-dev \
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
ARG INSTALL_SWOOLE=false
ARG INSTALL_XDEBUG=false
ARG INSTALL_XLS_WRITER=false
ARG INSTALL_XHPROF=false
ARG INSTALL_MONGO=false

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
    if [ "${INSTALL_SWOOLE}" = true ]; then \
        pecl install swoole; \
        docker-php-ext-enable swoole; \
        echo "swoole.use_shortname='Off'" > /usr/local/etc/php/conf.d/zz-swoole.ini; \
        php -m | grep -qi '^swoole$'; \
    fi; \
    if [ "${INSTALL_XDEBUG}" = true ]; then \
        pecl install xdebug-3.4.0; \
        docker-php-ext-enable xdebug; \
        php -m | grep -qi '^xdebug$'; \
    fi; \
    if [ "${INSTALL_XLS_WRITER}" = true ]; then \
        pecl install xlswriter; \
        docker-php-ext-enable xlswriter; \
        php -m | grep -qi '^xlswriter$'; \
    fi; \
    if [ "${INSTALL_XHPROF}" = true ]; then \
        pecl install xhprof; \
        docker-php-ext-enable xhprof; \
        php -m | grep -qi '^xhprof$'; \
    fi; \
    if [ "${INSTALL_MONGO}" = true ]; then \
        pecl install mongodb; \
        docker-php-ext-enable mongodb; \
        php -m | grep -qi '^mongodb$'; \
    fi; \
    rm -rf /tmp/* /var/tmp/*

COPY ./laravel.ini ./opcache.ini ./xdebug.ini /usr/local/etc/php/conf.d/
COPY ./xlaravel.pool.conf /usr/local/etc/php-fpm.d/

ARG PUID=1000
ARG PGID=1000
ENV PUID=${PUID} PGID=${PGID}

RUN mkdir -p /var/log/php-fpm && \
    groupmod -o -g "${PGID}" www-data && \
    usermod -o -u "${PUID}" -g www-data www-data

# Configure locale.
ARG LOCALE=POSIX
ENV LC_ALL=${LOCALE}

WORKDIR /var/www

CMD ["php-fpm"]

EXPOSE 9000
