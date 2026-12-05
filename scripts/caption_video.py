#!/usr/bin/env python3
"""把已核对的逐句字幕烧录到飞影视频；保留原画幅、原音轨和水印。"""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
import imageio_ffmpeg


def ass_time(value):
    centiseconds = round(value * 100)
    hours, rest = divmod(centiseconds, 360000)
    minutes, rest = divmod(rest, 6000)
    seconds, rest = divmod(rest, 100)
    return f'{hours}:{minutes:02}:{seconds:02}.{rest:02}'


def write_ass(cues, width, height, destination):
    font_size = round(width * 0.061)
    margin_v = round(height * 0.105)
    margin_h = round(width * 0.07)
    outline = max(2, round(width / 240))
    header = f'''[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Heiti SC,{font_size},&H00FFFFFF,&H00FFFFFF,&H00101010,&H80000000,0,0,0,0,100,100,0,0,1,{outline},0,2,{margin_h},{margin_h},{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
'''
    lines = []
    previous_end = -1
    for cue in cues:
        start, end = float(cue['start']), float(cue['end'])
        if start < previous_end or not 0 <= start < end:
            raise ValueError('字幕时间轴重叠或无效。')
        previous_end = end
        text = str(cue['text'])
        if any(char in text for char in '{}\\\r\n'):
            raise ValueError('字幕含不支持的格式字符，请使用纯文本逐句字幕。')
        lines.append(f'Dialogue: 0,{ass_time(start)},{ass_time(end)},Default,,0,0,0,,{text}')
    destination.write_text(header + '\n'.join(lines) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('video', type=Path)
    parser.add_argument('timeline', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError('输出文件已存在，请使用新文件名。')
    if args.video.resolve() == args.output.resolve():
        raise ValueError('输出文件不能覆盖原片。')
    reader = imageio_ffmpeg.read_frames(str(args.video))
    try:
        metadata = next(reader)
    finally:
        reader.close()
    width, height = metadata['size']
    cues = json.loads(args.timeline.read_text(encoding='utf-8'))
    if not cues or cues[-1]['end'] > metadata['duration'] + 0.25:
        raise ValueError('字幕时间超出视频或字幕为空。')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    ass_file = args.output.with_suffix('.ass').resolve()
    write_ass(cues, width, height, ass_file)
    # 用临时 ASCII 文件名隔离滤镜语法；用户片名可以有空格、逗号、冒号。
    with tempfile.TemporaryDirectory(prefix='fish-hifly-captions-') as temporary:
        Path(temporary, 'captions.ass').write_text(ass_file.read_text(encoding='utf-8'), encoding='utf-8')
        subprocess.run([
            imageio_ffmpeg.get_ffmpeg_exe(), '-hide_banner', '-n', '-i', str(args.video.resolve()),
            '-vf', 'ass=captions.ass',
            '-map', '0:v:0', '-map', '0:a:0', '-c:v', 'libx264', '-preset', 'medium',
            '-crf', '18', '-pix_fmt', 'yuv420p', '-c:a', 'copy', '-movflags', '+faststart+use_metadata_tags',
            str(args.output.resolve())
        ], cwd=temporary, check=True)
    print(args.output.resolve())


if __name__ == '__main__':
    main()
