package xiaozhi.modules.usage.vo;

import io.swagger.v3.oas.annotations.media.Schema;
import lombok.Data;

/**
 * 用量按类型汇总 VO
 */
@Data
@Schema(description = "用量按类型汇总")
public class UsageSummaryVO {

    @Schema(description = "模型类型")
    private String modelType;

    @Schema(description = "调用次数")
    private Long calls;

    @Schema(description = "输入 token 数")
    private Long promptTokens;

    @Schema(description = "输出 token 数")
    private Long completionTokens;

    @Schema(description = "总 token 数")
    private Long totalTokens;

    @Schema(description = "字符数")
    private Long characters;

    @Schema(description = "音频时长毫秒")
    private Long audioMs;
}