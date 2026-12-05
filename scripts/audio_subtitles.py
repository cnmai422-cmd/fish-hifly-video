#!/usr/bin/env python3
"""Fish 转写与按用户原文逐句对齐；不会按整段时长伪造字幕。"""
import argparse
import difflib
import json
from pathlib import Path
import re
import sys
from common import fish_request, load_profile, read_text_file


def normalize(value):
    return re.sub(r'[^\u4e00-\u9fffA-Za-z0-9]', '', value)


def timed_characters(segments):
    result = []
    for segment in segments:
        text = normalize(segment['text'])
        start, end = float(segment['start']), float(segment['end'])
        if not text:
            continue
        if not 0 <= start < end:
            raise ValueError('转写包含无效时间戳，需要重新核对。')
        for i, char in enumerate(text):
            result.append({'text': char, 'start': start + (end-start)*i/len(text),
                           'end': start + (end-start)*(i+1)/len(text)})
    return result


def phrase_chunks(text):
    for phrase in re.split(r'[，。！？；、,\n!?;]+', text):
        phrase = phrase.strip()
        chunk = ''
        for char in phrase:
            if len(normalize(chunk + char)) > 13:
                if normalize(chunk):
                    yield chunk.strip()
                chunk = ''
            chunk += char
        if normalize(chunk):
            yield chunk.strip()


def timestamp(value):
    milliseconds = round(value * 1000)
    hours, rest = divmod(milliseconds, 3600000)
    minutes, rest = divmod(rest, 60000)
    seconds, rest = divmod(rest, 1000)
    return f'{hours:02}:{minutes:02}:{seconds:02},{rest:03}'


def align(asr, text, prefix, allow_replacements=False):
    prefix = Path(prefix).expanduser().resolve()
    prefix.parent.mkdir(parents=True, exist_ok=True)
    chars = timed_characters(asr.get('segments', []))
    if not chars:
        raise ValueError('ASR 没有实际时间戳，不能生成同步字幕。')
    expected = normalize(text)
    spoken = ''.join(c['text'] for c in chars)
    diffs = [{'kind': tag, 'original': expected[i:j], 'recognized': spoken[k:l]}
             for tag, i, j, k, l in difflib.SequenceMatcher(a=expected, b=spoken, autojunk=False).get_opcodes()
             if tag != 'equal']
    equal_length_replacements = all(d['kind'] == 'replace' and len(d['original']) == len(d['recognized']) for d in diffs)
    report = {'requires_review': bool(diffs), 'differences': diffs,
              'has_missing_or_extra_characters': not equal_length_replacements,
              'reference_characters': len(expected), 'recognized_characters': len(spoken)}
    review_file = Path(str(prefix) + '.review.json')
    review_file.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    if not expected or not equal_length_replacements or len(expected) != len(spoken):
        raise ValueError('音频与文案有漏字、多字或时间戳不符；先核对审阅报告：' + str(review_file))
    if diffs and not allow_replacements:
        return {'status': 'review_required', 'review': str(review_file), 'differences': diffs}
    cues, offset = [], 0
    duration = float(asr['duration'])
    for phrase in phrase_chunks(text):
        count = len(normalize(phrase))
        words = chars[offset:offset+count]
        cues.append({'start': max(0, words[0]['start']-.05),
                     'end': min(duration, words[-1]['end']+.18), 'text': phrase})
        offset += count
    if offset != len(chars):
        raise ValueError('字幕文本与时间轴未完全对应。')
    for index in range(len(cues)-1):
        cues[index]['end'] = min(cues[index]['end'], cues[index+1]['start']-.02)
    if any(not 0 <= cue['start'] < cue['end'] for cue in cues):
        raise ValueError('字幕时间过密，需要核对分句。')
    timeline_file = Path(str(prefix) + '.timeline.json')
    srt_file = Path(str(prefix) + '.srt')
    timeline_file.write_text(json.dumps(cues, ensure_ascii=False, indent=2), encoding='utf-8')
    srt_file.write_text('\n\n'.join(f'{i+1}\n{timestamp(c["start"])} --> {timestamp(c["end"])}\n{c["text"]}' for i,c in enumerate(cues))+'\n', encoding='utf-8')
    report['replacements_accepted'] = bool(diffs and allow_replacements)
    review_file.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return {'status': 'subtitles_ready', 'timeline': str(timeline_file), 'srt': str(srt_file),
            'cues': len(cues), 'review': str(review_file)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    transcribe = sub.add_parser('transcribe')
    transcribe.add_argument('--profile', type=Path)
    transcribe.add_argument('--audio', type=Path, required=True)
    transcribe.add_argument('--output', type=Path, required=True)
    transcribe.add_argument('--model')
    alignment = sub.add_parser('align')
    alignment.add_argument('--asr', type=Path, required=True)
    alignment.add_argument('--text-file', type=Path, required=True)
    alignment.add_argument('--output-prefix', type=Path, required=True)
    alignment.add_argument('--allow-replacements', action='store_true')
    args = parser.parse_args()
    if args.command == 'transcribe':
        if args.output.exists():
            raise ValueError('转写输出已存在；先复用并核对，不重复发起转写。')
        profile = load_profile(args.profile)
        model = args.model or profile['asr_model']
        if model not in ('transcribe-2-pro', 'transcribe-1-pro', 'transcribe-1'):
            raise ValueError('不支持的 ASR 模型，请核对官方接口。')
        payload = {'audio': args.audio.expanduser().read_bytes(), 'language': 'zh', 'ignore_timestamps': False}
        if model != 'transcribe-1':
            payload.update(diarize=False, tag_audio_events=False)
        raw, content_type = fish_request(profile, '/v1/asr', payload, model)
        response = json.loads(raw)
        if 'duration' not in response or 'text' not in response:
            raise ValueError('ASR 响应缺少时长或文字。')
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(response, ensure_ascii=False, indent=2), encoding='utf-8')
        result = {'status': 'transcribed', 'asr': str(args.output.resolve()),
                  'model': model, 'duration': response['duration'], 'text': response['text'],
                  'segments': len(response.get('segments', []))}
    else:
        result = align(json.loads(args.asr.read_text(encoding='utf-8')), read_text_file(args.text_file),
                       args.output_prefix, args.allow_replacements)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 2 if result['status'] == 'review_required' else 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, OSError, ImportError, KeyError) as error:
        print('字幕准备失败：' + str(error), file=sys.stderr)
        sys.exit(1)
