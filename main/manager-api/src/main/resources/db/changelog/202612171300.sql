-- 设备级总结记忆：同一智能体绑定多设备时，各设备独立保存自己的聊天总结记忆
ALTER TABLE `ai_device`
    ADD COLUMN `summary_memory` text COMMENT '设备级总结记忆' AFTER `agent_id`;

-- 兼容迁移：只绑定了一个设备的智能体，把原智能体级记忆迁移到该设备，避免升级后丢失已有记忆
UPDATE `ai_device` d
JOIN `ai_agent` a ON a.id = d.agent_id
SET d.summary_memory = a.summary_memory
WHERE a.summary_memory IS NOT NULL
  AND a.summary_memory <> ''
  AND d.agent_id IN (
      SELECT agent_id FROM (
          SELECT agent_id FROM `ai_device` GROUP BY agent_id HAVING COUNT(*) = 1
      ) t
  );
