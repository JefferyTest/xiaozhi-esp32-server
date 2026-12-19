package xiaozhi.modules.usage.service;

import java.util.List;

import xiaozhi.common.page.PageData;
import xiaozhi.modules.usage.dto.UsagePageDTO;
import xiaozhi.modules.usage.dto.UsageReportDTO;
import xiaozhi.modules.usage.vo.UsageDailyVO;
import xiaozhi.modules.usage.vo.UsageRecordVO;
import xiaozhi.modules.usage.vo.UsageSummaryVO;

/**
 * 模型用量业务层
 */
public interface ModelUsageService {

    /**
     * 服务端批量上报用量事件
     */
    void report(List<UsageReportDTO> events);

    /**
     * 用量明细分页
     */
    PageData<UsageRecordVO> page(UsagePageDTO dto);

    /**
     * 按模型类型汇总（可选日期范围）
     */
    List<UsageSummaryVO> summary(String startDate, String endDate);

    /**
     * 按日 + 模型类型汇总（可选日期范围）
     */
    List<UsageDailyVO> daily(String startDate, String endDate);
}