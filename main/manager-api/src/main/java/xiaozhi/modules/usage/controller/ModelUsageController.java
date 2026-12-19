package xiaozhi.modules.usage.controller;

import java.util.List;
import java.util.Map;

import org.apache.shiro.authz.annotation.RequiresPermissions;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.Parameter;
import io.swagger.v3.oas.annotations.tags.Tag;
import lombok.AllArgsConstructor;
import xiaozhi.common.constant.Constant;
import xiaozhi.common.page.PageData;
import xiaozhi.common.utils.Result;
import xiaozhi.modules.usage.dto.UsagePageDTO;
import xiaozhi.modules.usage.dto.UsageReportDTO;
import xiaozhi.modules.usage.service.ModelUsageService;
import xiaozhi.modules.usage.vo.UsageDailyVO;
import xiaozhi.modules.usage.vo.UsageRecordVO;
import xiaozhi.modules.usage.vo.UsageSummaryVO;

/**
 * 模型用量统计控制层
 */
@AllArgsConstructor
@RestController
@RequestMapping("/usage")
@Tag(name = "模型用量统计")
public class ModelUsageController {

    private final ModelUsageService modelUsageService;

    @PostMapping("/report")
    @Operation(summary = "服务端批量上报用量（server secret 鉴权）")
    public Result<Void> report(@RequestBody List<UsageReportDTO> events) {
        modelUsageService.report(events);
        return new Result<>();
    }

    @GetMapping("/page")
    @Operation(summary = "用量明细分页")
    @RequiresPermissions("sys:role:superAdmin")
    public Result<PageData<UsageRecordVO>> page(
            @Parameter(hidden = true) @RequestParam Map<String, Object> params) {
        UsagePageDTO dto = new UsagePageDTO();
        dto.setPage((String) params.get(Constant.PAGE));
        dto.setLimit((String) params.get(Constant.LIMIT));
        dto.setModelType((String) params.get("modelType"));
        dto.setModelId((String) params.get("modelId"));
        dto.setMacAddress((String) params.get("macAddress"));
        dto.setStartDate((String) params.get("startDate"));
        dto.setEndDate((String) params.get("endDate"));
        return new Result<PageData<UsageRecordVO>>().ok(modelUsageService.page(dto));
    }

    @GetMapping("/summary")
    @Operation(summary = "按模型类型汇总")
    @RequiresPermissions("sys:role:superAdmin")
    public Result<List<UsageSummaryVO>> summary(
            @RequestParam(required = false) String startDate,
            @RequestParam(required = false) String endDate) {
        return new Result<List<UsageSummaryVO>>().ok(modelUsageService.summary(startDate, endDate));
    }

    @GetMapping("/daily")
    @Operation(summary = "按日汇总")
    @RequiresPermissions("sys:role:superAdmin")
    public Result<List<UsageDailyVO>> daily(
            @RequestParam(required = false) String startDate,
            @RequestParam(required = false) String endDate) {
        return new Result<List<UsageDailyVO>>().ok(modelUsageService.daily(startDate, endDate));
    }
}