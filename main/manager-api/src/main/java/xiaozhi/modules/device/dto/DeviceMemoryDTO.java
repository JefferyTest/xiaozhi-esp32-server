package xiaozhi.modules.device.dto;

import io.swagger.v3.oas.annotations.media.Schema;
import lombok.Data;

/**
 * 设备总结记忆
 */
@Data
@Schema(description = "设备总结记忆")
public class DeviceMemoryDTO {

    @Schema(description = "总结记忆内容")
    private String summaryMemory;
}
