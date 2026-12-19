package xiaozhi.modules.usage.dao;

import org.apache.ibatis.annotations.Mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;

import xiaozhi.modules.usage.entity.ModelUsageEntity;

/**
 * 模型用量持久层定义
 */
@Mapper
public interface ModelUsageDao extends BaseMapper<ModelUsageEntity> {
}