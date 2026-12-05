# Fish Audio 接口维护参考

接口参数发生变化或失败时查官方文档，不需要每条视频重读所有文档。

- [TTS](https://docs.fish.audio/api-reference/endpoint/openapi-v1/text-to-speech)：`POST https://api.fish.audio/v1/tts`。即时克隆使用 MessagePack，把参考音频二进制及其对应逐字稿放进 `references`；使用 `model` 请求头显式指定模型，避免服务端回退。
- [即时克隆与模型用途](https://docs.fish.audio/features/text-to-speech)：参考音频与逐字稿要对应；现有本机样本已经生成成功。`s3-pro-free` 是测试/开发模型，生产模型另行选择。
- [ASR](https://docs.fish.audio/api-reference/endpoint/openapi-v1/speech-to-text)：`POST https://api.fish.audio/v1/asr`。MessagePack 中 `audio` 为二进制，`ignore_timestamps` 为布尔值 `false`，要求真实时间戳。当前配置使用 `transcribe-2-pro`，`diarize=false`，不带说话人标签。转写存在错别字，字幕以用户原文及实际发音核验。
- [价格与限流](https://docs.fish.audio/developer-guide/models-pricing/pricing-and-rate-limits)：需要明确生产模型或处理额度错误时查询。

历史基线的音频核验使用过 `transcribe-1`；官方当时已宣布它将于 2026-12-31 退役，因此新技能默认使用 `transcribe-2-pro`。打包验证不额外发起真实生成或转写请求；本机既有转写可用于离线验证字幕对齐。

工具只读取配置指向的本机 Fish 凭据，不复制到技能包；网络失败仅显示 HTTP 状态，不输出含凭据的请求头或未经筛选的异常响应。
