import json, subprocess, sys, os, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]

def run(*args):
    env = os.environ.copy(); env['PYTHONPATH']=str(ROOT/'src')
    return subprocess.run([sys.executable,'-m','falsework',*args], text=True, capture_output=True, env=env)


def test_scan_bad_fails():
    p = run('scan', str(ROOT/'examples/test_bad.py'), '--json')
    assert p.returncode == 1
    data = json.loads(p.stdout)
    assert data['ok'] is False
    assert len(data['findings']) >= 3


def test_scan_good_passes():
    p = run('scan', str(ROOT/'examples/test_good.py'), '--json')
    assert p.returncode == 0
    data = json.loads(p.stdout)
    assert data['ok'] is True
