-- 为 OpenAI 兼容接口(LLM)配置表单新增 thinking 字段
-- 服务端 core/providers/llm/openai/openai.py 读取该字段控制思考模式：
--   off/disabled/none/disable：显式禁用思考
--   low/medium/high：开启思考并设置 reasoning_effort
--   keep/passthrough/default：不注入思考参数，交给模型默认行为
--   留空：按域名默认规则（DeepSeek 等默认禁用思考）
UPDATE `ai_model_provider`
SET `fields` = JSON_ARRAY_APPEND(
    `fields`,
    '$',
    JSON_OBJECT(
        'key', 'thinking',
        'label', '思考模式(off/low/medium/high/keep)',
        'type', 'string'
    )
)
WHERE `id` = 'SYSTEM_LLM_openai'
  AND JSON_SEARCH(`fields`, 'one', 'thinking', NULL, '$[*].key') IS NULL;
