-- ============================================================
-- 模型用量统计表（LLM/VLLM/ASR/TTS 调用明细）
-- 服务端 core/utils/usage_stats.py 批量上报，manager-web 用量统计页展示
-- ============================================================
CREATE TABLE IF NOT EXISTS ai_model_usage (
    id                VARCHAR(32)  NOT NULL COMMENT 'id',
    mac_address       VARCHAR(64)  NULL COMMENT '设备 MAC 地址',
    session_id        VARCHAR(64)  NULL COMMENT '会话ID',
    model_type        VARCHAR(16)  NOT NULL COMMENT '模型类型（LLM/VLLM/ASR/TTS）',
    model_id          VARCHAR(64)  NULL COMMENT '模型配置标识（selected_module 键）',
    model_name        VARCHAR(128) NULL COMMENT '模型名称/音色',
    prompt_tokens     INT          NULL COMMENT '输入 token 数',
    completion_tokens INT          NULL COMMENT '输出 token 数',
    total_tokens      INT          NULL COMMENT '总 token 数',
    characters        INT          NOT NULL DEFAULT 0 COMMENT '字符数',
    audio_ms          BIGINT       NOT NULL DEFAULT 0 COMMENT '音频时长毫秒（ASR）',
    creator           BIGINT       NULL COMMENT '创建者',
    create_date       DATETIME     NULL COMMENT '创建时间',
    PRIMARY KEY (id),
    KEY idx_usage_type_date (model_type, create_date),
    KEY idx_usage_mac_date (mac_address, create_date),
    KEY idx_usage_date (create_date)
) ENGINE = InnoDB DEFAULT CHARSET = utf8mb4 COMMENT = '模型用量明细';