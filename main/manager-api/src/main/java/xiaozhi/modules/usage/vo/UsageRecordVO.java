package xiaozhi.modules.usage.vo;

import java.util.Date;

import io.swagger.v3.oas.annotations.media.Schema;
import lombok.Data;

/**
 * 用量明细 VO
 */
@Data
@Schema(description = "用量明细")
public class UsageRecordVO {

    @Schema(description = "id")
    private String id;

    @Schema(description = "设备 MAC 地址")
    private String macAddress;

    @Schema(description = "会话ID")
    private String sessionId;

    @Schema(description = "模型类型")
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

    @Schema(description = "创建时间")
    private Date createDate;
}