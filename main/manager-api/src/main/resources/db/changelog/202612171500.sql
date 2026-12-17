-- 火山双流式 TTS 切换到新版控制台 API Key 鉴权
-- 新版：X-Api-Key + api_key（推荐）；旧版：X-Api-App-Key/X-Api-Access-Key + appid/access_token（兼容保留）

-- 1. 更新 provider 表单字段，在最前面增加 api_key（新版鉴权）
UPDATE `ai_model_provider`
SET `fields` = '[
  {"key": "api_key", "type": "string", "label": "API Key（新版控制台，推荐）"},
  {"key": "ws_url", "type": "string", "label": "WebSocket地址"},
  {"key": "appid", "type": "string", "label": "应用ID（旧版控制台，兼容）"},
  {"key": "access_token", "type": "string", "label": "访问令牌（旧版控制台，兼容）"},
  {"key": "resource_id", "type": "string", "label": "资源ID"},
  {"key": "speaker", "type": "string", "label": "默认音色"},
  {"key": "enable_ws_reuse", "type": "boolean", "label": "是否开启链接复用", "default": true},
  {"key": "audio_params", "type": "dict", "label": "音频输出配置"},
  {"key": "additions", "type": "dict", "label": "高级文本处理配置"},
  {"key": "mix_speaker", "type": "dict", "label": "混音控制配置"}
]'
WHERE `id` = 'SYSTEM_TTS_HSDSTTS';

-- 2. 给两个火山双流式模型配置补上 api_key 字段（默认空，使用旧版鉴权的存量配置不受影响）
UPDATE `ai_model_config`
SET `config_json` = JSON_SET(`config_json`, '$.api_key', '')
WHERE `id` IN ('TTS_HuoshanDoubleStreamTTS', 'TTS_HSDSTTS_V2')
  AND JSON_EXTRACT(`config_json`, '$.api_key') IS NULL;

-- 3. 更新说明文档：新控制台入口 + API Key 鉴权 + 资源 ID
UPDATE `ai_model_config` SET
`doc_link` = 'https://docs.volcengine.com/docs/doubao-voice/bidirectional-streaming-text-to-speech-websocket?lang=zh',
`remark` = '火山引擎双向流式TTS配置说明（新版控制台）：
1. 访问 https://console.volcengine.com/speech 登录并实名认证
2. 在"语音合成大模型"板块创建应用，服务勾选"语音合成大模型"
3. 左侧点击"API Key 管理"创建 API Key，填入下方【API Key】；或点击"语音合成"获取 APPID、AccessToken（旧版方式，兼容）
4. 资源ID：seed-tts-2.0（豆包语音合成模型2.0，推荐）；1.0 音色用 volc.service_type.10029
5. 鉴权优先级：填了 API Key 走新版 X-Api-Key；留空则用旧版 APPID + AccessToken
6. 链接复用：开启 WebSocket 连接复用，默认 true 减少连接损耗（注意：设备处于聆听状态时空闲连接会占并发数）

详细参数文档：https://docs.volcengine.com/docs/doubao-voice/bidirectional-streaming-text-to-speech-websocket?lang=zh
旧版控制台鉴权参考：https://www.volcengine.com/docs/6561/2534847

【audio_params】音频输出配置 - 可添加火山引擎支持的任何音频参数
  - speech_rate: 语速(-50~100)，默认0
  - loudness_rate: 音量(-50~100)，默认0
  - emotion: 情感类型（仅部分音色支持）：neutral、happy、sad、angry、fearful、disgusted、surprised
  - emotion_scale: 情感强度(1~5)，默认4
  示例：{"speech_rate": 10, "loudness_rate": 5, "emotion": "happy", "emotion_scale": 4}

【additions】高级文本处理配置 - JSON 字符串
  - post_process.pitch: 音高(-12~12)，默认0
  - aigc_metadata / cache_config: 元数据与缓存配置
  示例：{"post_process": {"pitch": 2}, "aigc_metadata": {}, "cache_config": {}}

【mix_speaker】混音控制配置 - 多音色混合（仅 TTS 1.0，需将 speaker 设为 custom_mix_bigtts）
  示例：{"speakers": [{"source_speaker": "zh_male_bvlazysheep", "mix_factor": 0.3}]}

注意：
- 新版控制台逐步替代旧版，旧版 service/10007、service/10035 链接已失效，请用 https://console.volcengine.com/speech
- 相关音色列表：https://www.volcengine.com/docs/6561/1257544
- 用户可根据火山引擎 API 文档自行添加更多参数
'
WHERE `id` IN ('TTS_HuoshanDoubleStreamTTS', 'TTS_HSDSTTS_V2');
