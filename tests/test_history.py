"""Offline regression tests for the stack through 97efa6b.

Run with python3 -B -m unittest discover -s tests -p test_history.py
Only stdlib Python imports. Compose v2+ provides YAML merge and interpolation
semantics. Git checks ignore rules. Neither builds nor starts any service.
The initial license (5f5b5de) has no runtime contract. Superseded images,
removed tools and version bumps are checked through their surviving behavior.
"""

import configparser
import itertools
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]
PHP = ('workspace', 'php-fpm', 'php-worker')
RUNTIMES = PHP + ('hyperf',)
COMMON = ('RDKAFKA', 'GRPC', 'PROTOBUF', 'XLS_WRITER', 'AHOCORASICK')
OPTIONS = {name: COMMON + ('SWOOLE',) for name in PHP}
OPTIONS['workspace'] += ('NODE',)
OPTIONS['php-fpm'] += ('XDEBUG', 'XHPROF', 'MONGO')
OPTIONS['hyperf'] = COMMON


def text(path):
    return (ROOT / path).read_text(encoding='utf-8')


def dockerfile(name):
    lines = text(f'{name}/Dockerfile').splitlines()
    return '\n'.join(line for line in lines if not line.lstrip().startswith('#')).replace('\\\n', ' ')


def ini(path, section=None):
    parser = configparser.ConfigParser(interpolation=None, inline_comment_prefixes=(';',))
    parser.read_string(('' if section else '[settings]\n') + text(path))
    return parser[section or 'settings']


def option(name, flag):
    return name.upper().replace('-', '_') + '_INSTALL_' + flag


def example():
    # This example uses literal assignments. Never source shell code or read .env.
    values = {}
    for line in text('.env.example').splitlines():
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        key, sep, value = line.partition('=')
        if not sep or not re.fullmatch(r'[A-Z][A-Z_0-9]*', key) or key in values:
            raise AssertionError('Invalid or duplicate example assignment')
        if re.search('PASSWORD|SECRET|ACCESS_KEY|TOKEN|EMAIL|USERNAME|_USER$', key):
            value = 'fixture_' + key.lower()
        values[key] = value.strip().strip('"\'')
    return values


def render(changes=None, reject=False):
    values = example()
    for key, value in (changes or {}).items():
        if value is None:
            values.pop(key, None)
        else:
            values[key] = value
    # Explicit input, isolated environment and unreachable socket even if a
    # developer has a remote Docker context or a local override file.
    env = {k: os.environ[k] for k in ('PATH', 'HOME') if k in os.environ}
    env.update(values, DOCKER_HOST='unix:///nonexistent/history-test.sock',
               COMPOSE_DISABLE_ENV_FILE='1')
    result = subprocess.run(
        ['docker', 'compose', '--env-file', os.devnull, '-f', 'docker-compose.yml',
         '--profile', '*', 'config', '--format', 'json'], cwd=ROOT, env=env,
        capture_output=True, timeout=20, stdin=subprocess.DEVNULL)
    if reject:
        if not result.returncode or reject.encode() not in result.stderr:
            raise AssertionError('Missing required input must fail for ' + reject)
        return
    if result.returncode or b'is not set' in result.stderr:
        raise AssertionError('Compose config failed or has unset variables (output withheld)')
    return json.loads(result.stdout)['services']


def ports(service):
    return {p['target']: int(p['published']) for p in service.get('ports', [])}


def mounts(service):
    return {v['target']: v['source'] for v in service.get('volumes', [])}


class BuildHistory(unittest.TestCase):
    def test_switches_install_and_enable_the_right_module(self):
        # 4753276 f3cae7f 022ce45 9df9dcf 6479271 f93d52a 12f11ee
        for name, flags in OPTIONS.items():
            recipe = dockerfile(name)
            for flag in flags:
                with self.subTest(image=name, flag=flag):
                    self.assertIn(option(name, flag), example())
                    self.assertTrue(re.search(rf'(?m)^ARG INSTALL_{flag}(?:=false)?$', recipe))
                    # Exclude Hyperf's negative early-exit guard and inspect only
                    # the positive branch belonging to this particular switch.
                    bodies = re.findall(rf'if\s+\[\s*"?\$\{{?INSTALL_{flag}\}}?"?\s+==?\s+"?true"?\s*\];\s*then\b(.*?)\bfi\b', recipe, re.S)
                    body = ' '.join(bodies)
                    if flag == 'NODE':  # 775d438
                        self.assertTrue('nvm install "$NODE_VERSION"' in body)
                        self.assertTrue('nvm alias default' in body)
                        continue
                    module = 'mongodb' if flag == 'MONGO' else flag.lower().replace('_', '')
                    install = './build.sh' if flag == 'AHOCORASICK' else 'pecl install ' + module
                    enable = (f'extension={module}.so' if name == 'hyperf'
                              else f'docker-php-ext-enable {module}')
                    self.assertTrue(install in body and enable in body, 'installation or activation missing')
                    self.assertTrue(body.index(install) < body.index(enable))
                    self.assertTrue(re.search(rf'php -m\s*\|\s*grep [^;]*\b{module}\b', body[body.index(enable):]))
                    if flag == 'RDKAFKA':
                        self.assertTrue('librdkafka-dev' in body)

    def test_php_bases_and_core_extensions(self):
        # 38a50bd 3f2ca51 30615fc 59c17ed 16a9780 cf054ae 085783f
        # Debian superseded the old Alpine sockets compiler workaround.
        for name in PHP:
            recipe = dockerfile(name)
            with self.subTest(image=name):
                args, _, base = recipe.partition('FROM ')
                for var in ('PHP_VERSION', 'DEBIAN_VERSION'):
                    self.assertTrue(re.search(rf'(?m)^ARG {var}=\S+', args))
                variant = 'fpm' if name == 'php-fpm' else 'cli'
                self.assertEqual(base.split()[0], 'php:${PHP_VERSION}-' + variant + '-${DEBIAN_VERSION}')
                self.assertFalse(re.search(r'(?m)^ENV\s+\w+\s+', recipe))  # a70b340 0180f55
                core = re.search(r'for extension in (.*?);\s*do\s+install_php_ext', recipe)
                self.assertIsNotNone(core)
                for ext in ('sockets', 'pdo_mysql', 'pdo_pgsql', 'pcntl', 'intl', 'zip'):
                    self.assertIn(ext, core[1].split())
                self.assertTrue('docker-php-ext-install' in recipe and 'liblz4-dev' in recipe)
                for codec in ('igbinary', 'lz4'):
                    self.assertTrue(f'enable-redis-{codec}="yes"' in recipe)
                self.assertTrue('docker-php-ext-enable igbinary redis' in recipe)
                for ext in ('sockets', 'msgpack', 'pdo_odbc', 'pdo_pgsql', 'opcache'):
                    self.assertTrue(re.search(rf'php -m\s*\|\s*grep [^;]*\b{ext}\b', recipe))

    def test_worker_and_workspace_tools(self):
        # 9f3b8f5 19f33bd 022ce45 12f11ee
        worker = dockerfile('php-worker')
        for token in ('nodejs', 'npm', 'supervisor', 'groupadd', 'useradd', '${PUID}', '${PGID}'):
            self.assertTrue(token in worker)
        self.assertTrue(re.search(r'ENTRYPOINT .*supervisord.*-n.*/etc/supervisord.conf', worker))
        config = 'php-worker/supervisord.conf'
        self.assertEqual(ini(config, 'include')['files'], 'supervisord.d/*.conf')
        self.assertTrue(ini(config, 'supervisord').getboolean('nodaemon'))
        self.assertEqual(ini(config, 'supervisord')['childlogdir'], '/var/log/supervisor')
        workspace = dockerfile('workspace')
        self.assertTrue('COPY --from=composer:' in workspace)
        self.assertFalse(re.search(r'(?im)^(COPY|ADD).*?(id_rsa|insecure|\s\.\s)', workspace))

    def test_hyperf_version_and_entrypoint(self):
        recipe = dockerfile('hyperf')
        for part in ('PHP_MAJOR_VERSION', 'PHP_MINOR_VERSION', 'php${PHP_BUILD_VERSION}-pdo_pgsql',
                     'phpize${PHP_BUILD_VERSION}', 'pecl${PHP_BUILD_VERSION}', 'apk del .build-deps'):
            self.assertTrue(part in recipe)
        guard = recipe.split('exit 0')[0]
        for flag in COMMON:
            self.assertTrue(f'INSTALL_{flag}' in guard.split('if [')[-1])
        entry = json.loads(recipe.split('ENTRYPOINT ')[-1])
        self.assertEqual(entry[:2], ['sh', '-c'])
        self.assertTrue('exec php "${HYPERF_APP_PATH}/bin/hyperf.php" ${HYPERF_START_COMMAND}' in entry[-1])

    def test_fpm_logging_and_slow_trace(self):
        # 7252bb9 4f8cb9b 0180f55 f7a72fd
        path = 'php-fpm/xlaravel.pool.conf'
        pool = ini(path, 'www')
        self.assertFalse(any(key.startswith('env[db_1_') for key in pool))
        self.assertTrue(pool.getboolean('catch_workers_output'))
        self.assertTrue(pool.getboolean('process.dumpable'))
        self.assertTrue(pool.getboolean('php_admin_flag[log_errors]'))
        self.assertFalse(pool.getboolean('php_admin_flag[display_errors]'))
        self.assertEqual(pool['php_admin_value[error_reporting]'], 'E_ALL')
        self.assertEqual(pool['request_slowlog_timeout'], '5s')
        self.assertGreaterEqual(pool.getint('request_slowlog_trace_depth'), 50)
        logs = {ini(path, 'global')['error_log'], pool['php_admin_value[error_log]'],
                pool['access.log'], pool['slowlog']}
        self.assertEqual(len(logs), 4)
        self.assertTrue(all(Path(log).parent == Path('/var/log/php-fpm') for log in logs))
        fmt = pool['access.format']
        for token in ('%R', '%{HTTP_HOST}e', '%m', '%r', '%s', '%f', '%{milliseconds}d',
                      '%{kilobytes}M', '%{total}C%%', '%l', '%u', '%{HTTP_USER_AGENT}e', '%{HTTP_X_REQUEST_ID}e'):
            with self.subTest(field=token):
                self.assertIn(token, re.sub(r'%\{[^}]*\}t', '', fmt))
        self.assertTrue('xlaravel.pool.conf /usr/local/etc/php-fpm.d/' in dockerfile('php-fpm'))

    def test_development_ini(self):
        # 7b9b50d 59c17ed 573fb0a 085783f
        limits = ini('php-fpm/laravel.ini')
        for key, value in [('memory_limit', '4096M'), ('upload_max_filesize', '100M'),
                           ('post_max_size', '100M'), ('max_execution_time', '3600')]:
            self.assertEqual(limits[key], value)
        cache = ini('php-fpm/opcache.ini')
        self.assertTrue(cache.getboolean('opcache.validate_timestamps'))
        self.assertEqual(cache.getint('opcache.revalidate_freq'), 0)
        self.assertNotIn('opcache.jit_buffer_size', cache)
        debug = ini('php-fpm/xdebug.ini')
        self.assertEqual(debug['xdebug.mode'], 'off')
        self.assertEqual(debug['xdebug.start_with_request'], 'trigger')

    def test_database_images(self):
        # ea7e5ef 5558487 d0d9443 4a58083 573fb0a 67930bb
        for image in ('mysql', 'mariadb', 'postgres'):
            with self.subTest(image=image):
                recipe = dockerfile(image)
                var = image.upper() + '_VERSION'
                self.assertTrue('ARG ' + var in recipe.partition('FROM')[0])
                self.assertTrue(f'FROM {image}:${{{var}}}' in recipe)
                if image != 'postgres':
                    self.assertTrue('my.cnf /etc/mysql/conf.d/my.cnf' in recipe)
        mysql = ini('mysql/my.cnf', 'mysqld')
        self.assertEqual(mysql['character-set-server'], 'utf8mb4')
        self.assertNotIn('default-authentication-plugin', mysql)
        self.assertTrue('STRICT_TRANS_TABLES' in mysql['sql-mode'])

    def test_gateways(self):
        # 488ba5d 4f8cb9b 9df9dcf 2b014fa fcb7ce1
        nginx = dockerfile('nginx')
        for value in ('FROM openresty/openresty:', 'COPY mime.types /etc/nginx/mime.types',
                      'PHP_UPSTREAM_CONTAINER', 'PHP_UPSTREAM_PORT', '/etc/nginx/conf.d/upstream.conf',
                      'rm -f /etc/nginx/conf.d/default.conf', 'COPY logrotate/nginx'):
            self.assertTrue(value in nginx, value)
        conf = text('nginx/nginx.conf')
        for value in ('include /etc/nginx/conf.d/*.conf', 'include /etc/nginx/sites-available/*.conf',
                      'TLSv1.3', '$request_time', '$upstream_response_time'):
            self.assertTrue(value in conf, value)
        self.assertTrue(re.search(r'(?m)^exec .*openresty .*daemon off;', text('nginx/startup.sh')))
        self.assertTrue('github.com/caddy-dns/cloudflare' in dockerfile('caddy'))
        caddy = text('caddy/caddy/Caddyfile')
        self.assertTrue(re.search(r'(?m)^\s*import\s+sites/\*', caddy))
        self.assertTrue('php_fastcgi php-fpm:9000' in caddy)

    @unittest.skipUnless(shutil.which('git') and (ROOT / '.git').exists(), 'requires Git checkout')
    def test_local_files_are_ignored(self):
        # 5558487 4a58083 a2ce999
        for path, ignored in [('.env', True), ('logs/probe', True), ('data/probe', True),
                              ('.env.example', False), ('caddy/caddy/sites/private', True),
                              ('caddy/caddy/sites/test', False), ('caddy/caddy/sites/.gitignore', False)]:
            with self.subTest(path=path):
                code = subprocess.run(['git', '-c', 'core.excludesFile=' + os.devnull,
                                       'check-ignore', '--quiet', '--no-index', '--', path],
                                      cwd=ROOT, capture_output=True).returncode
                self.assertEqual(code, 0 if ignored else 1)


@unittest.skipUnless(shutil.which('docker'), 'requires Docker Compose config CLI')
class ComposeHistory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.services = render()

    def test_php_version_matrix(self):
        # 7252bb9 16a9780 cf054ae 085783f 0180f55 fcb7ce1
        for version in ('7.4', '8.0', '8.1', '8.2', '8.3', '8.4', '8.5'):
            with self.subTest(version=version):
                services = render({'PHP_VERSION': version, 'DEBIAN_VERSION': 'test-suite'})
                for name in PHP:
                    args = services[name]['build']['args']
                    self.assertEqual(args['PHP_VERSION'], version)
                    self.assertEqual(args['DEBIAN_VERSION'], 'test-suite')
                source = Path(mounts(services['php-fpm'])['/usr/local/etc/php/php.ini'])
                self.assertEqual(source, ROOT / 'php-fpm' / f'php{version}.ini')
                self.assertTrue(source.is_file() and '[PHP]' in text(source))

    def test_independent_switches(self):
        # Unique binary signatures detect swapped, constant and coupled flags
        # with logarithmically many renders. Include both polarities per bit.
        pairs = [(name, flag) for name in RUNTIMES for flag in OPTIONS[name]]
        for bit, invert in itertools.product(range(len(pairs).bit_length()), (False, True)):
            changes = {option(*pair): str(bool(index & (1 << bit)) ^ invert).lower()
                       for index, pair in enumerate(pairs)}
            services = render(changes)
            for name, flag in pairs:
                with self.subTest(image=name, flag=flag, bit=bit, invert=invert):
                    args = services[name]['build']['args']
                    self.assertEqual(args['INSTALL_' + flag], changes[option(name, flag)])
                    self.assertNotIn('INSTALL_XLSWRITER', args)

    def test_dependency_health(self):
        # 238b725 67930bb 47f87ec 12f11ee
        edges = {'php-worker': 'workspace', 'php-fpm': 'workspace', 'nginx': 'php-fpm',
                 'caddy': 'php-fpm', 'hyperf': 'redis', 'opensearch-dashboards': 'opensearch',
                 'rabbitmq': 'php-fpm', 'opensearch': 'php-fpm'}
        for child, parent in edges.items():
            with self.subTest(child=child):
                service = self.services[child]
                self.assertEqual(service['depends_on'][parent]['condition'], 'service_healthy')
                self.assertTrue(set(service['networks']).intersection(self.services[parent]['networks']))
        for name, probe in {'workspace': 'php -v', 'php-fpm': 'php-fpm -t', 'mysql': 'mysqladmin ping',
                            'redis': 'PONG', 'postgres': 'pg_isready', 'opensearch': ':9200',
                            'mongo': 'ping', 'rabbitmq': 'rabbitmq-diagnostics', 'rustfs': '/health/ready'}.items():
            with self.subTest(service=name):
                health = self.services[name]['healthcheck']
                self.assertTrue(probe in ' '.join(health['test']))
                self.assertFalse(health.get('disable'))
                self.assertGreater(health['retries'], 0)
                for field in ('interval', 'timeout', 'start_period'):
                    self.assertTrue(health[field])

    def test_healthcheck_credentials_expand_at_runtime(self):
        for name, key in [('mysql', 'MYSQL_ROOT_PASSWORD'), ('redis', 'REDIS_PASSWORD')]:
            with self.subTest(service=name):
                service = self.services[name]
                command = ' '.join(service['healthcheck']['test'])
                self.assertFalse(service['environment'][key] in command)
                self.assertTrue('$' + key in command or '${' + key + '}' in command)

    def test_port_overrides_are_independent(self):
        mapping = {
            'PHP_FPM_XDEBUG_PORT': ('php-fpm', 9003), 'HYPERF_HOST_HTTP_PORT': ('hyperf', 9501),
            'NGINX_HOST_HTTP_PORT': ('nginx', 80), 'NGINX_HOST_HTTPS_PORT': ('nginx', 443),
            'CADDY_HOST_HTTP_PORT': ('caddy', 80), 'CADDY_HOST_HTTPS_PORT': ('caddy', 443),
            'MYSQL_PORT': ('mysql', 3306), 'POSTGRES_PORT': ('postgres', 5432),
            'REDIS_PORT': ('redis', 6379), 'MONGODB_PORT': ('mongo', 27017),
            'RABBITMQ_NODE_HOST_PORT': ('rabbitmq', 5672),
            'RABBITMQ_MANAGEMENT_HTTP_HOST_PORT': ('rabbitmq', 15672),
            'RABBITMQ_MANAGEMENT_HTTPS_HOST_PORT': ('rabbitmq', 15671),
            'RABBITMQ_WEB_STOMP_HOST_PORT': ('rabbitmq', 15674),
            'OPENSEARCH_HOST_HTTP_PORT': ('opensearch', 9200),
            'OPENSEARCH_HOST_TRANSPORT_PORT': ('opensearch', 9300),
            'OPENSEARCH_DASHBOARDS_HTTP_PORT': ('opensearch-dashboards', 5601),
        }
        changes = {key: str(21000 + i) for i, key in enumerate(mapping)}
        services = render(changes)
        for key, (name, port) in mapping.items():
            with self.subTest(variable=key):
                self.assertEqual(ports(services[name])[port], int(changes[key]))

    def test_application_paths_and_identity(self):
        changes = {'APP_CODE_PATH_HOST': './fixture-code', 'APP_CODE_PATH_CONTAINER': '/srv/app',
                   'NGINX_PHP_UPSTREAM_CONTAINER': 'fixture-fpm', 'NGINX_PHP_UPSTREAM_PORT': '9100'}
        for i, name in enumerate(('php-worker', 'php-fpm')):
            for j, key in enumerate(('PUID', 'PGID')):
                changes[name.upper().replace('-', '_') + '_' + key] = str(2000 + 2*i + j)
        services = render(changes)
        for name in RUNTIMES + ('nginx', 'caddy'):
            with self.subTest(service=name):
                self.assertTrue(Path(mounts(services[name])['/srv/app']) == ROOT / 'fixture-code')
        self.assertEqual(services['hyperf']['working_dir'], '/srv/app')
        for name in ('php-worker', 'php-fpm', 'nginx'):
            args = services[name]['build']['args']
            keys = ('PHP_UPSTREAM_CONTAINER', 'PHP_UPSTREAM_PORT') if name == 'nginx' else ('PUID', 'PGID')
            for key in keys:
                with self.subTest(service=name, arg=key):
                    self.assertEqual(args[key], changes[name.upper().replace('-', '_') + '_' + key])
                    self.assertTrue(re.search(rf'\$\{{?{key}\b', dockerfile(name)))

    def test_ports_and_mounts(self):
        # ea7e5ef 9088c6a 4f8cb9b 6479271 1351a91 f7a72fd
        targets = {'workspace': {6001, 6666}, 'php-fpm': {9003}, 'php-worker': set(),
                   'mailhog': {1025, 8025}, 'mysql': {3306}, 'redis': {6379}, 'postgres': {5432},
                   'mongo': {27017}, 'rabbitmq': {5672, 15671, 15672, 15674}, 'hyperf': {9501},
                   'nginx': {80, 443}, 'caddy': {80, 443, 10080}, 'opensearch': {9200, 9300},
                   'opensearch-dashboards': {5601}, 'rustfs': {9000, 9001}}
        for name, expected in targets.items():
            with self.subTest(service=name):
                self.assertEqual(set(ports(self.services[name])), expected)
        self.assertIn('caddy', self.services['caddy']['profiles'])
        self.assertIn('SYS_PTRACE', self.services['php-fpm']['cap_add'])
        self.assertIn('9000', self.services['php-fpm']['expose'])
        self.assertTrue('rabbitmq_management' in dockerfile('rabbitmq'))
        self.assertTrue('cd2team/mailhog' in dockerfile('mailhog'))
        for name, paths in {'php-fpm': ['/var/log/php-fpm'], 'php-worker': ['/etc/supervisord.d', '/var/log/supervisor'],
                            'mysql': ['/var/lib/mysql', '/docker-entrypoint-init-db.d'], 'redis': ['/data'],
                            'mongo': ['/data/db', '/data/configdb'], 'rabbitmq': ['/var/lib/rabbitmq', '/etc/rabbitmq/rabbitmq.conf'],
                            'postgres': ['/var/lib/postgresql', '/docker-entrypoint-initdb.d'],
                            'nginx': ['/etc/nginx/sites-available', '/etc/nginx/lua', '/etc/nginx/ssl'],
                            'caddy': ['/etc/caddy', '/var/log/caddy']}.items():
            with self.subTest(service=name):
                self.assertTrue(set(paths) <= mounts(self.services[name]).keys())

    def test_alternative_services(self):
        # d0d9443 517a40e 59c17ed aeee11d 47f87ec 1351a91
        services = render({'MYSQL_VERSION': '9.1', 'REDIS_VERSION': '8.2', 'POSTGRES_VERSION': '18',
                           'OPENSEARCH_VERSION': '3.1', 'HYPERF_VERSION': '8.3', 'HYPERF_APP_PATH': '/var/www/probe',
                           'HYPERF_START_COMMAND': 'start', 'WORKSPACE_NODE_VERSION': '22'})
        self.assertFalse({'elasticsearch', 'kibana', 'minio', 'certbot'} & services.keys())
        for name, version, var, image in [('mysql', '9.1', 'MYSQL', 'mysql'), ('postgres', '18', 'POSTGRES', 'postgres'),
                                          ('redis', '8.2', 'REDIS', 'valkey/valkey'), ('hyperf', '8.3', 'HYPERF', 'hyperf/hyperf'),
                                          ('opensearch', '3.1', 'OPENSEARCH', 'opensearchproject/opensearch'),
                                          ('opensearch-dashboards', '3.1', 'OPENSEARCH', 'opensearchproject/opensearch-dashboards')]:
            with self.subTest(service=name):
                build = services[name]['build']
                key = var + '_VERSION'
                self.assertEqual(build['args'][key], version)
                self.assertTrue('FROM ' + image + ':${' + key + '}' in dockerfile(build['context']))
        self.assertEqual(services['workspace']['build']['args']['NODE_VERSION'], '22')
        self.assertEqual(services['hyperf']['environment']['HYPERF_APP_PATH'], '/var/www/probe')
        self.assertEqual(services['hyperf']['environment']['HYPERF_START_COMMAND'], 'start')
        self.assertEqual(services['mysql']['environment']['MYSQL_ROOT_HOST'], '%')
        redis = services['redis']
        self.assertTrue(redis['command'][-2:] == ['--requirepass', redis['environment']['REDIS_PASSWORD']])
        search = services['opensearch']
        self.assertEqual(search['environment']['discovery.type'], 'single-node')
        self.assertEqual(search['environment']['cluster.default_number_of_replicas'], '0')
        self.assertIn('/usr/share/opensearch/data', mounts(search))
        self.assertIn('/usr/share/opensearch/config/analysis', mounts(search))
        ui = services['opensearch-dashboards']['environment']
        self.assertEqual(ui['OPENSEARCH_HOSTS'], 'http://opensearch:9200')
        self.assertEqual(ui['DISABLE_SECURITY_DASHBOARDS_PLUGIN'], search['environment']['DISABLE_SECURITY_PLUGIN'])

    def test_s3_compatibility(self):
        # 7b9b50d fcb7ce1 97efa6b. A versioned RustFS image replaces the
        # source build. Existing S3 clients still need both MinIO DNS aliases.
        service = self.services['rustfs']
        self.assertRegex(service['image'], r'^rustfs/rustfs:(?:v?\d+\.){2}\d+')
        for network in ('frontend', 'backend'):
            self.assertIn('minio', service['networks'][network]['aliases'])
        self.assertEqual(mounts(service)['/data'], 'rustfs')
        env = service['environment']
        self.assertEqual(env['RUSTFS_VOLUMES'], '/data')
        self.assertEqual(env['RUSTFS_ADDRESS'], ':9000')
        self.assertEqual(env['RUSTFS_CONSOLE_ADDRESS'], ':9001')
        self.assertEqual(env['RUSTFS_CONSOLE_ENABLE'], 'true')

    def test_s3_precedence(self):
        fields = [('RUSTFS_PORT', 'MINIO_PORT', '19000', '29000', 9000),
                  ('RUSTFS_CONSOLE_PORT', 'MINIO_CONSOLE_PORT', '19001', '29001', 9001),
                  ('RUSTFS_ACCESS_KEY', 'MINIO_ROOT_USER', 'new-id', 'old-id', None),
                  ('RUSTFS_SECRET_KEY', 'MINIO_ROOT_PASSWORD', 'new-secret', 'old-secret', None)]
        for state in ('both', 'new', 'legacy', 'blank', 'defaults'):
            with self.subTest(state=state):
                changes = {}
                for key, old, new_value, old_value, port in fields:
                    changes[key] = new_value if state in ('both', 'new') else ('' if state == 'blank' else None)
                    changes[old] = None if state == 'new' or (state == 'defaults' and port) else old_value
                service = render(changes)['rustfs']
                for key, old, _, _, port in fields:
                    expected = changes[key] or changes[old] or str(port)
                    actual = str(ports(service)[port]) if port else service['environment'][key]
                    self.assertTrue(actual == expected, key)
        for key, old, _, _, _ in fields[2:]:
            for missing in (None, ''):
                with self.subTest(required=key, blank=missing == ''):
                    render({key: missing, old: missing}, reject=key)


if __name__ == '__main__':
    unittest.main()
