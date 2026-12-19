package xiaozhi.modules.usage.dto;

import io.swagger.v3.oas.annotations.media.Schema;
import jakarta.validation.constraints.NotBlank;
import lombok.Data;

/**
 * 服务端用量上报事件 DTO
 */
@Data
@Schema(description = "用量上报事件")
public class UsageReportDTO {

    @Schema(description = "设备 MAC 地址")
    private String macAddress;

    @Schema(description = "会话ID")
    private String sessionId;

    @Schema(description = "模型类型（LLM/VLLM/ASR/TTS）")
    @NotBlank(message = "modelType 不能为空")
    private String modelType;

    @Schema(description = "模型配置标识")
    private String modelId;

    @Schema(description = "模型名称/音色")
    private String modelName;

    @Schema(description = "输入 token 数")
    private Integer promptTokens;

    @Schema(description = "输出 token 数")
    private Integer completionTokens;

    @Schema(description = "总 token 数")
    private Integer totalTokens;

    @Schema(description = "字符数")
    private Integer characters;

    @Schema(description = "音频时长毫秒")
    private Long audioMs;

    @Schema(description = "事件时间（毫秒时间戳）")
    private Long reportTime;
}