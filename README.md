# Fish × 飞影数字人口播

一个可用于 Codex 的技能：输入文案或成品音频，使用 Fish Audio 的本人克隆音与飞影已配置的数字人，制作带中文字幕的竖屏口播视频。

- 文案 → 本人克隆配音 → 飞影音频驱动 → 视频下载 → 中文字幕。
- 已有音频 → 保留原声与语速 → 数字人视频。
- 也可只生成配音。默认一条视频、9:16、无背景音乐。
- 字幕基于实际转写时间戳，遇到识别错误先核对，保留原文中的人名。

本技能负责编排执行。飞影任务通过客户端可用的原生 MCP 工具提交，工具未加载时可通过浏览器完成；脚本本身不会独立提交飞影视频任务。

## 安装

将本仓库放到 Codex 的技能目录，例如：

```sh
git clone https://github.com/cnmai422-cmd/fish-hifly-video.git ~/.codex/skills/fish-hifly-video
cd ~/.codex/skills/fish-hifly-video
python3 -m venv .venv
.venv/bin/python -m pip install -r scripts/requirements.txt
cp references/profile.example.json references/profile.json
```

也可在仓库的「Code → Download ZIP」下载完整技能源码，解压后将目录命名为 `fish-hifly-video`，放入技能目录，再完成下面的本机配置。

## 本机配置

编辑 `references/profile.json`：

| 字段 | 填写内容 |
| --- | --- |
| `project_dir` | 保存声音样本、对应逐字稿及输出视频的本机目录 |
| `python` | 已安装依赖的 Python 路径，示例为技能目录内的 `.venv/bin/python` |
| `voice.reference_audio` | 本人声音参考文件，相对 `project_dir` 或使用绝对路径 |
| `voice.reference_transcript` | 该参考文件实际说出的对应文字，不是新视频的文案 |
| `voice.tts_model`、`voice.speed` | 配音模型和语速 |
| `hifly.avatar_name`、`hifly.material_name` | 自己的飞影数字人与具体视频素材名称 |

Fish 凭据放在本机 `FISH_API_KEY` 环境变量，或配置指定的项目 `.env` 文件中。每位使用者需提供自己的凭据和声音样本；仓库及技能包不包含它们。`references/profile.json` 已加入 `.gitignore`。

在客户端中添加名称为 `hifly`、地址为 `https://hifly.cc/mcp` 的 Streamable HTTP MCP 服务，并按客户端流程完成 OAuth 授权。

配置完成后，在技能目录运行：

```sh
.venv/bin/python scripts/fish_audio.py --check
```

此检查不会生成音频或提交视频。也可通过 `--profile /path/to/profile.json` 或 `FISH_HIFLY_PROFILE` 环境变量使用另一个本机配置。

## 使用

在 Codex 中调用：

```text
使用 $fish-hifly-video，把下面文案做成我的数字人口播视频：
……你的文案……
```

```text
使用 $fish-hifly-video，用这段音频制作视频，保留原声。
```

```text
使用 $fish-hifly-video，只生成这段文案的本人克隆配音。
```

完整执行说明见 [SKILL.md](SKILL.md)，网页细节见 [飞影执行参考](references/hifly-web.md)。

## 脚本与验证

| 脚本 | 用途 |
| --- | --- |
| `scripts/fish_audio.py` | 配置检查、输入音频核对、本人克隆配音 |
| `scripts/audio_subtitles.py` | Fish 转写、原文比对、SRT 与字幕时间轴 |
| `scripts/caption_video.py` | 将核对后的字幕烧录到原视频，保留音轨、水印及 AI 元数据 |

已在 macOS 验证 23 秒视频的完整流程，以及字幕原文核对、音轨保留和含特殊字符的文件名。字幕默认使用黑体；其他系统需有可用的中文字体。新的 API 请求、账号额度和素材权限以当前服务返回为准。

示例 TTS 模型 `s3-pro-free` 适用于测试与开发。正式公开或商业生产时按 [Fish 官方说明](https://docs.fish.audio/features/text-to-speech) 选择适用模型；Fish 配音、辅助转写及飞影视频可能消耗各自的账号额度。账户的视频时长、画质及水印限制以当前套餐为准。
