import importlib.util
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).parent))
from paths import real_bash

spec = importlib.util.spec_from_file_location('build_dist_coop', Path(__file__).parents[2]/'scripts/build_dist.py')
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)

PACKAGE_SH = Path(__file__).parents[1]/'packaging/windows/package.sh'


def test_stage_without_coop_server_is_refused(tmp_path):
    # 4.2.5 shipped without bin/coop-server: hosts ran BBSC's shadnet.exe and guests never joined.
    assert build.coop_server_missing(tmp_path, env={})

    server = tmp_path/'bin'/build.COOP_SERVER
    server.parent.mkdir(parents=True)
    server.write_bytes(b'MZ')
    assert not build.coop_server_missing(tmp_path, env={})


def test_package_without_coop_server_needs_opt_out(tmp_path):
    assert not build.coop_server_missing(tmp_path, env={build.NO_COOP_SERVER: '1'})
    assert build.coop_server_missing(tmp_path, env={build.NO_COOP_SERVER: '0'})


def test_package_sh_stops_without_coop_server():
    text = PACKAGE_SH.read_text(encoding='utf-8')
    block = text[text.index('if [[ -f out/coop-server/shadnet.exe ]]'):]
    block = block[:block.index('\nfi\n') + 4]
    assert 'BB_PACKAGE_NO_COOP_SERVER' in block and 'exit 1' in block
    if real_bash():
        assert subprocess.run([real_bash(), '-n', str(PACKAGE_SH)], capture_output=True).returncode == 0


BBSC_FIX = Path(__file__).parents[1]/'packaging/windows/bbsc'


def test_package_sh_ships_the_bbsc_fix():
    # The launcher puts bin/bbsc/bbsc.dll over BBSC's own before every co-op launch
    # (bbport_coop.apply_bbsc_fix): a package without it leaves guests on BBSC 0.0.2's
    # never-closing loading screen after a boss wipe.
    text = PACKAGE_SH.read_text(encoding='utf-8')
    assert 'packaging/windows/bbsc/bbsc.dll' in text
    block = text[text.index('packaging/windows/bbsc/bbsc.dll'):]
    assert '"$dest/bin/bbsc/"' in block[:400]


def test_the_vendored_bbsc_fix_is_the_build_its_readme_names():
    import hashlib
    import re
    dll = (BBSC_FIX/'bbsc.dll').read_bytes()
    assert dll[:2] == b'MZ'
    readme = (BBSC_FIX/'README.md').read_text(encoding='utf-8')
    named = re.search(r'SHA-256 `([0-9a-f]{64})`', readme)
    assert named and named.group(1) == hashlib.sha256(dll).hexdigest()
    patches = sorted(BBSC_FIX.glob('*.patch'))
    assert patches and all(p.name in readme for p in patches)
