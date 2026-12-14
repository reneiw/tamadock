import random
import re
import unittest
from pathlib import Path

from test_history import example, render, text


class ComposeTests(unittest.TestCase):
    def test_example_settings_are_wired(self):
        referenced = set(re.findall(r'\$\{(\w+)', text('docker-compose.yml')))
        self.assertEqual({k for k in example() if not k.startswith('COMPOSE_')} - referenced, set())
        for name, service in render().items():
            build = service.get('build', {})
            if build.get('args'):
                recipe = Path(build['context']) / build.get('dockerfile', 'Dockerfile')
                declared = set(re.findall(r'^ARG (\w+)', recipe.read_text(), re.M))
                self.assertEqual(set(build['args']) - declared, set(), name)

    def test_published_ports_are_unique_with_caddy(self):
        owners = {}
        for name, spec in render().items():
            for port in spec.get('ports', []):
                if 'published' in port:
                    key = port['published'], port.get('protocol', 'tcp')
                    self.assertNotIn(key, owners, f'{name} conflicts with {owners.get(key)}')
                    owners[key] = name

    def test_health_commands_do_not_depend_on_password_contents(self):
        rng = random.Random(137)
        keys = {'redis': 'REDIS_PASSWORD', 'mysql': 'MYSQL_ROOT_PASSWORD'}
        base = render()
        for _ in range(12):
            value = 'test-' + ''.join(rng.choices('aZ0! $"`\\&();#', k=24))
            specs = render(dict.fromkeys(keys.values(), value))
            for name, key in keys.items():
                self.assertIn(specs[name]['environment'][key], (value, value.replace('$', '$$')))
                command = specs[name]['healthcheck']['test']
                self.assertEqual(command, base[name]['healthcheck']['test'])
                self.assertIn('"$' + key + '"', command[1].replace('$$', '$'))

    def test_fast_probes_only_during_startup(self):
        specs = render()
        ini, = [v for v in specs['php-fpm']['volumes'] if v['target'] == '/usr/local/etc/php/php.ini']
        self.assertFalse(ini['bind'].get('create_host_path', False))
        for name in ('workspace', 'php-fpm'):
            health = specs[name]['healthcheck']
            self.assertEqual(health['start_interval'], '200ms')
            self.assertEqual(health['interval'], '30s')
        for name, parent in [('php-fpm', 'workspace'), ('nginx', 'php-fpm')]:
            self.assertEqual(specs[name]['depends_on'][parent]['condition'], 'service_healthy')
