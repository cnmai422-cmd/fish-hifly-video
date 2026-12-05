#!/usr/bin/env python3
"""检查本机配置、沿用输入音频，或显式生成本人 Fish 克隆配音。"""
import argparse
from datetime import datetime
import json
import math
from pathlib import Path
import secrets
import sys
from common import api_key, fish_request, load_profile, output_dir, project_path, read_text_file


def check_profile(profile):
    voice = profile['voice']
    reference = project_path(profile, voice['reference_audio'])
    transcript = project_path(profile, voice['reference_transcript'])
    if not reference.is_file() or not reference.stat().st_size:
        raise ValueError('本人参考音频不存在或为空：' + str(reference))
    if not transcript.is_file() or not transcript.read_text(encoding='utf-8').strip():
        raise ValueError('本人参考音频的对应逐字稿不存在或为空。')
    speed = float(voice['speed'])
    if not math.isfinite(speed) or not 0.5 <= speed <= 2:
        raise ValueError('语速必须为 0.5–2.0 的有限数值。')
    api_key(profile)
    return reference, transcript


def synthesize(text, profile, reference, transcript, directory, model, speed):
    if model not in ('s3-pro-free', 's3-pro', 's2.1-pro', 'drama-3'):
        raise ValueError('不支持的 TTS 模型，请按官方接口更新配置。')
    if not math.isfinite(speed) or not 0.5 <= speed <= 2:
        raise ValueError('语速必须在 0.5–2.0 之间。')
    audio, content_type = fish_request(profile, '/v1/tts', {
        'text': text,
        'references': [{'audio': reference.read_bytes(), 'text': transcript.read_text(encoding='utf-8').strip()}],
        'format': 'mp3', 'mp3_bitrate': 128, 'prosody': {'speed': speed}
    }, model)
    if len(audio) < 128 or 'json' in content_type or 'text/' in content_type:
        raise ValueError('Fish 未返回有效音频。')
    directory.mkdir(parents=True, exist_ok=True)
    stem = datetime.now().strftime('%Y%m%d-%H%M%S') + '-Fish本人配音-' + secrets.token_hex(3)
    destination = directory / (stem + '.mp3')
    destination.write_bytes(audio)
    destination.with_suffix('.txt').write_text(text, encoding='utf-8')
    metadata = {'audio': str(destination), 'voice': profile['voice']['name'],
                'mode': 'instant_clone', 'model': model, 'speed': speed, 'characters': len(text)}
    destination.with_suffix('.generation.json').write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding='utf-8')
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', type=Path)
    parser.add_argument('--check', action='store_true')
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--text-file', type=Path)
    source.add_argument('--audio', type=Path)
    parser.add_argument('--generate', action='store_true')
    parser.add_argument('--output-dir', type=Path)
    parser.add_argument('--model')
    parser.add_argument('--speed', type=float)
    args = parser.parse_args()
    profile = load_profile(args.profile)
    if args.generate and (not args.text_file or args.check):
        raise ValueError('--generate 需要 --text-file，且不能与 --check 一起使用。')
    if args.audio:
        audio = args.audio.expanduser().resolve()
        if not audio.is_file() or not audio.stat().st_size:
            raise ValueError('输入音频不存在或为空。')
        result = {'status': 'audio_ready', 'audio': str(audio), 'preserve_original_audio': True}
    else:
        reference, transcript = check_profile(profile)
        result = {'status': 'configuration_checked', 'voice': profile['voice']['name'],
                  'avatar': profile['hifly']['material_name'], 'credentials_configured': True}
        if args.text_file:
            text = read_text_file(args.text_file)
            if not 1 <= len(text) <= 10000:
                raise ValueError('文案必须为 1–10000 个字符。')
            result.update(status='text_checked', characters=len(text))
            if args.generate:
                result.update(synthesize(text, profile, reference, transcript, output_dir(profile, args.output_dir),
                                         args.model or profile['voice']['tts_model'],
                                         float(args.speed if args.speed is not None else profile['voice']['speed'])))
                result['status'] = 'audio_ready'
    result['video_submitted'] = False
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, ImportError, KeyError) as error:
        print('准备失败：' + str(error), file=sys.stderr)
        sys.exit(1)
