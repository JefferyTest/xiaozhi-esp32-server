package xiaozhi.modules.usage.vo;

import io.swagger.v3.oas.annotations.media.Schema;
import lombok.Data;

/**
 * 用量按日汇总 VO
 */
@Data
@Schema(description = "用量按日汇总")
public class UsageDailyVO {

    @Schema(description = "日期（yyyy-MM-dd）")
    private String day;

    @Schema(description = "模型类型")
    private String modelType;

    @Schema(description = "调用次数")
    private Long calls;

    @Schema(description = "总 token 数")
    private Long totalTokens;

    @Schema(description = "字符数")
    private Long characters;

    @Schema(description = "音频时长毫秒")
    private Long audioMs;
}