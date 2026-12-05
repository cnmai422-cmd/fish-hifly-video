"""Local profile and Fish request helpers. No credentials are bundled."""
import json
import os
from pathlib import Path
import urllib.error
import urllib.request

DEFAULT_PROFILE = Path(__file__).resolve().parent.parent / 'references' / 'profile.json'


def load_profile(path=None):
    selected = Path(path or os.environ.get('FISH_HIFLY_PROFILE') or DEFAULT_PROFILE).expanduser()
    if not selected.is_file():
        raise ValueError('尚未建立本机配置：复制 references/profile.example.json 为 references/profile.json 并填写，或通过 --profile 指定配置。')
    return json.loads(selected.read_text(encoding='utf-8'))


def project_path(profile, value):
    path = Path(value).expanduser()
    return path if path.is_absolute() else Path(profile['project_dir']).expanduser() / path


def output_dir(profile, override=None):
    return Path(override).expanduser().resolve() if override else project_path(profile, profile['output_dir'])


def api_key(profile):
    name = profile.get('credential_env_name', 'FISH_API_KEY')
    value = os.environ.get(name, '').strip()
    if value:
        return value
    source = project_path(profile, profile.get('credential_file', '.env'))
    if source.is_file():
        for line in source.read_text(encoding='utf-8').splitlines():
            if '=' not in line or line.lstrip().startswith('#'):
                continue
            key, value = line.split('=', 1)
            if key.strip() == name and value.strip():
                return value.strip().strip('\"\'')
    raise ValueError('配置指向的 Fish 凭据未设置；请使用已有应用的授权配置。')


def fish_request(profile, endpoint, payload, model):
    import msgpack
    request = urllib.request.Request(
        'https://api.fish.audio' + endpoint,
        data=msgpack.packb(payload, use_bin_type=True),
        headers={'Authorization': 'Bearer ' + api_key(profile),
                 'Content-Type': 'application/msgpack', 'model': model})
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            return response.read(), response.headers.get('Content-Type', '')
    except urllib.error.HTTPError as error:
        raise ValueError('Fish Audio HTTP %s；未重试或切换模型。' % error.code) from None
    except (urllib.error.URLError, TimeoutError):
        raise ValueError('Fish Audio 网络结果不明；先核对服务与已保存文件，再决定是否重试。') from None


def read_text_file(path):
    import sys
    return (sys.stdin.read() if str(path) == '-' else Path(path).expanduser().read_text(encoding='utf-8')).strip()
