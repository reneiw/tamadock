"""Time the two health gates before nginx, using local images without host data or ports."""
import json
import statistics
import subprocess
import time
import uuid


def measure():
    project = 'bench' + uuid.uuid4().hex[:10]
    cmd = ['docker', 'compose', '--env-file', '.env.example']
    source = json.loads(subprocess.check_output(cmd + ['config', '--format', 'json']))
    services = {}
    for name in ('workspace', 'php-fpm'):
        spec = source['services'][name]
        services[name] = {key: spec[key] for key in ('tty', 'healthcheck', 'depends_on') if key in spec}
        services[name].update(image='tamadock-' + name, network_mode='none')
    services['php-fpm']['tmpfs'] = ['/var/log/php-fpm']

    def compose(*args):
        subprocess.run(cmd + ['-p', project, '-f', '-', *args], input=json.dumps({'services': services}),
                       text=True, check=True, capture_output=True)

    results = {key: [] for key in ('default', '1s', '200ms')}
    for i in range(3):
        for interval in list(results)[i:] + list(results)[:i]:
            for service in services.values():
                check = service['healthcheck']
                if interval == 'default':
                    check.pop('start_interval', None)
                else:
                    check['start_interval'] = interval
            try:
                start = time.monotonic()
                compose('up', '--pull', 'never', '--wait', '--wait-timeout', '45')
                elapsed = time.monotonic() - start
                results[interval].append(elapsed)
                print(interval, round(elapsed, 3), flush=True)
            finally:
                compose('down', '-v', '-t', '1')
    for key, runs in results.items():
        print(key, 'median seconds', round(statistics.median(runs), 3))


if __name__ == '__main__':
    measure()
