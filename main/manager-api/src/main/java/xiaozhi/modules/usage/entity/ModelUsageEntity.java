package xiaozhi.modules.usage.entity;

import java.util.Date;

import com.baomidou.mybatisplus.annotation.FieldFill;
import com.baomidou.mybatisplus.annotation.TableField;
import com.baomidou.mybatisplus.annotation.TableName;

import io.swagger.v3.oas.annotations.media.Schema;
import lombok.Data;
import lombok.EqualsAndHashCode;

/**
 * 模型用量明细表实体类
 */
@Data
@EqualsAndHashCode(callSuper = false)
@TableName("ai_model_usage")
@Schema(description = "模型用量明细")
public class ModelUsageEntity {

    @Schema(description = "id")
    private String id;

    @Schema(description = "设备 MAC 地址")
    private String macAddress;

    @Schema(description = "会话ID")
    private String sessionId;

    @Schema(description = "模型类型（LLM/VLLM/ASR/TTS）")
    private String modelType;

    @Schema(description = "模型配置标识（selected_module 键）")
    private String modelId;

    @Schema(description = "模型名称/音色")
    private String modelName;

    @Schema(description = "输入 token 数")
    private Integer promptTokens;

    @Schema(description = "输出 token 数")
    private Integer completionTokens;

    @Schema(description = "总 token 数")
    private Integer totalTokens;

    @Schema(description = "字符数（LLM/VLLM 为输入+输出，ASR 为识别文本，TTS 为合成文本）")
    private Integer characters;

    @Schema(description = "音频时长毫秒（ASR）")
    private Long audioMs;

    @Schema(description = "创建者")
    @TableField(fill = FieldFill.INSERT)
    private Long creator;

    @Schema(description = "创建时间")
    @TableField(fill = FieldFill.INSERT)
    private Date createDate;
}