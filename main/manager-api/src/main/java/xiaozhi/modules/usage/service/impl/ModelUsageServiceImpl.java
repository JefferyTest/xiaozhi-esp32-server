package xiaozhi.modules.usage.service.impl;

import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.apache.commons.lang3.StringUtils;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.baomidou.mybatisplus.core.conditions.query.QueryWrapper;
import com.baomidou.mybatisplus.core.metadata.IPage;

import lombok.AllArgsConstructor;
import xiaozhi.common.constant.Constant;
import xiaozhi.common.page.PageData;
import xiaozhi.common.service.impl.BaseServiceImpl;
import xiaozhi.common.utils.ConvertUtils;
import xiaozhi.modules.usage.dao.ModelUsageDao;
import xiaozhi.modules.usage.dto.UsagePageDTO;
import xiaozhi.modules.usage.dto.UsageReportDTO;
import xiaozhi.modules.usage.entity.ModelUsageEntity;
import xiaozhi.modules.usage.service.ModelUsageService;
import xiaozhi.modules.usage.vo.UsageDailyVO;
import xiaozhi.modules.usage.vo.UsageRecordVO;
import xiaozhi.modules.usage.vo.UsageSummaryVO;

/**
 * 模型用量业务层实现
 */
@AllArgsConstructor
@Service
public class ModelUsageServiceImpl extends BaseServiceImpl<ModelUsageDao, ModelUsageEntity>
        implements ModelUsageService {

    private static final Set<String> MODEL_TYPES = Set.of("LLM", "VLLM", "ASR", "TTS");
    private static final int MAX_BATCH = 500;

    private final ModelUsageDao modelUsageDao;

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void report(List<UsageReportDTO> events) {
        if (events == null || events.isEmpty()) {
            return;
        }
        int inserted = 0;
        for (UsageReportDTO dto : events) {
            if (dto == null || !MODEL_TYPES.contains(dto.getModelType())) {
                continue;
            }
            ModelUsageEntity entity = ConvertUtils.sourceToTarget(dto, ModelUsageEntity.class);
            modelUsageDao.insert(entity);
            if (++inserted >= MAX_BATCH) {
                break;
            }
        }
    }

    @Override
    public PageData<UsageRecordVO> page(UsagePageDTO dto) {
        Map<String, Object> params = new HashMap<>();
        params.put(Constant.PAGE, dto.getPage());
        params.put(Constant.LIMIT, dto.getLimit());

        QueryWrapper<ModelUsageEntity> wrapper = rangeWrapper(dto.getStartDate(), dto.getEndDate());
        wrapper.eq(StringUtils.isNotBlank(dto.getModelType()), "model_type", dto.getModelType());
        wrapper.eq(StringUtils.isNotBlank(dto.getModelId()), "model_id", dto.getModelId());
        wrapper.eq(StringUtils.isNotBlank(dto.getMacAddress()), "mac_address", dto.getMacAddress());

        IPage<ModelUsageEntity> page = baseDao.selectPage(getPage(params, "create_date", false), wrapper);
        return getPageData(page, UsageRecordVO.class);
    }

    @Override
    public List<UsageSummaryVO> summary(String startDate, String endDate) {
        QueryWrapper<ModelUsageEntity> wrapper = rangeWrapper(startDate, endDate);
        wrapper.select(
                "model_type AS modelType",
                "COUNT(*) AS calls",
                "SUM(IFNULL(prompt_tokens,0)) AS promptTokens",
                "SUM(IFNULL(completion_tokens,0)) AS completionTokens",
                "SUM(IFNULL(total_tokens,0)) AS totalTokens",
                "SUM(IFNULL(characters,0)) AS characters",
                "SUM(IFNULL(audio_ms,0)) AS audioMs");
        wrapper.groupBy("model_type");
        List<UsageSummaryVO> result = new ArrayList<>();
        for (Map<String, Object> row : modelUsageDao.selectMaps(wrapper)) {
            UsageSummaryVO vo = new UsageSummaryVO();
            vo.setModelType((String) row.get("modelType"));
            vo.setCalls(longOf(row.get("calls")));
            vo.setPromptTokens(longOf(row.get("promptTokens")));
            vo.setCompletionTokens(longOf(row.get("completionTokens")));
            vo.setTotalTokens(longOf(row.get("totalTokens")));
            vo.setCharacters(longOf(row.get("characters")));
            vo.setAudioMs(longOf(row.get("audioMs")));
            result.add(vo);
        }
        return result;
    }

    @Override
    public List<UsageDailyVO> daily(String startDate, String endDate) {
        QueryWrapper<ModelUsageEntity> wrapper = rangeWrapper(startDate, endDate);
        wrapper.select(
                "DATE_FORMAT(create_date,'%Y-%m-%d') AS day",
                "model_type AS modelType",
                "COUNT(*) AS calls",
                "SUM(IFNULL(total_tokens,0)) AS totalTokens",
                "SUM(IFNULL(characters,0)) AS characters",
                "SUM(IFNULL(audio_ms,0)) AS audioMs");
        wrapper.groupBy("day", "model_type");
        wrapper.orderByAsc("day");
        List<UsageDailyVO> result = new ArrayList<>();
        for (Map<String, Object> row : modelUsageDao.selectMaps(wrapper)) {
            UsageDailyVO vo = new UsageDailyVO();
            vo.setDay(String.valueOf(row.get("day")));
            vo.setModelType((String) row.get("modelType"));
            vo.setCalls(longOf(row.get("calls")));
            vo.setTotalTokens(longOf(row.get("totalTokens")));
            vo.setCharacters(longOf(row.get("characters")));
            vo.setAudioMs(longOf(row.get("audioMs")));
            result.add(vo);
        }
        return result;
    }

    private QueryWrapper<ModelUsageEntity> rangeWrapper(String startDate, String endDate) {
        QueryWrapper<ModelUsageEntity> wrapper = new QueryWrapper<>();
        if (StringUtils.isNotBlank(startDate)) {
            wrapper.ge("create_date", startDate + " 00:00:00");
        }
        if (StringUtils.isNotBlank(endDate)) {
            String next = LocalDate.parse(endDate).plusDays(1)
                    .format(DateTimeFormatter.ISO_LOCAL_DATE);
            wrapper.lt("create_date", next + " 00:00:00");
        }
        return wrapper;
    }

    private Long longOf(Object value) {
        return value instanceof Number ? ((Number) value).longValue() : 0L;
    }
}