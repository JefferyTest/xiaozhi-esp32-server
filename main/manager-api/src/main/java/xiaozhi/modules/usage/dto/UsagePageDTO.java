package xiaozhi.modules.usage.dto;

import io.swagger.v3.oas.annotations.media.Schema;
import lombok.Data;

/**
 * 用量明细分页参数 DTO
 */
@Data
@Schema(description = "用量明细分页参数")
public class UsagePageDTO {

    @Schema(description = "页数")
    private String page;

    @Schema(description = "显示列数")
    private String limit;

    @Schema(description = "模型类型（LLM/VLLM/ASR/TTS，空为全部）")
    private String modelType;

    @Schema(description = "模型配置标识")
    private String modelId;

    @Schema(description = "设备 MAC 地址")
    private String macAddress;

    @Schema(description = "开始日期（yyyy-MM-dd，含）")
    private String startDate;

    @Schema(description = "结束日期（yyyy-MM-dd，含）")
    private String endDate;
}