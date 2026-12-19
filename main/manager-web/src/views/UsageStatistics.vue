<template>
  <div class="usage-page">
    <HeaderBar />
    <div class="usage-container">
      <div class="page-title">{{ $t('usage.title') }}</div>

      <div class="filter-bar">
        <el-select v-model="query.modelType" clearable size="small" style="width: 130px"
          :placeholder="$t('usage.allTypes')">
          <el-option v-for="t in types" :key="t" :label="t" :value="t" />
        </el-select>
        <el-date-picker v-model="dateRange" type="daterange" size="small" value-format="yyyy-MM-dd"
          style="width: 260px" :start-placeholder="$t('usage.startDate')" :end-placeholder="$t('usage.endDate')" />
        <el-input v-model="query.macAddress" clearable size="small" style="width: 190px"
          :placeholder="$t('usage.macPlaceholder')" />
        <el-button type="primary" size="small" @click="loadAll">{{ $t('usage.search') }}</el-button>
        <el-button size="small" @click="resetQuery">{{ $t('usage.reset') }}</el-button>
      </div>

      <div class="summary-cards">
        <div v-for="t in types" :key="t" class="summary-card">
          <div class="card-type">{{ t }}</div>
          <div class="card-row">
            <span>{{ $t('usage.calls') }}</span><b>{{ summaryOf(t).calls }}</b>
          </div>
          <div v-if="t === 'LLM' || t === 'VLLM'" class="card-row">
            <span>{{ $t('usage.totalTokens') }}</span><b>{{ summaryOf(t).totalTokens }}</b>
          </div>
          <div class="card-row">
            <span>{{ $t('usage.characters') }}</span><b>{{ summaryOf(t).characters }}</b>
          </div>
          <div v-if="t === 'ASR'" class="card-row">
            <span>{{ $t('usage.audioDuration') }}</span><b>{{ minutesOf(summaryOf(t).audioMs) }}</b>
          </div>
        </div>
      </div>

      <div class="section-title">{{ $t('usage.dailyTitle') }}</div>
      <el-table :data="daily" size="small" border max-height="300" v-loading="dailyLoading">
        <el-table-column prop="day" :label="$t('usage.day')" width="120" />
        <el-table-column prop="modelType" :label="$t('usage.type')" width="90" />
        <el-table-column prop="calls" :label="$t('usage.calls')" width="100" />
        <el-table-column prop="totalTokens" :label="$t('usage.totalTokens')" width="120" />
        <el-table-column prop="characters" :label="$t('usage.characters')" width="120" />
        <el-table-column :label="$t('usage.audioDuration')">
          <template slot-scope="s">{{ secondsOf(s.row.audioMs) }}</template>
        </el-table-column>
      </el-table>

      <div class="section-title">{{ $t('usage.detailTitle') }}</div>
      <el-table :data="records" size="small" border v-loading="loading">
        <el-table-column :label="$t('usage.time')" width="160">
          <template slot-scope="s">{{ formatDate(s.row.createDate) }}</template>
        </el-table-column>
        <el-table-column prop="modelType" :label="$t('usage.type')" width="80" />
        <el-table-column prop="modelId" :label="$t('usage.modelConfig')" width="140" show-overflow-tooltip />
        <el-table-column prop="modelName" :label="$t('usage.modelName')" width="140" show-overflow-tooltip />
        <el-table-column prop="macAddress" :label="$t('usage.device')" width="140" show-overflow-tooltip />
        <el-table-column prop="promptTokens" :label="$t('usage.promptTokens')" width="100" />
        <el-table-column prop="completionTokens" :label="$t('usage.completionTokens')" width="100" />
        <el-table-column prop="totalTokens" :label="$t('usage.totalTokens')" width="100" />
        <el-table-column prop="characters" :label="$t('usage.characters')" width="90" />
        <el-table-column :label="$t('usage.audioDuration')" width="100">
          <template slot-scope="s">{{ secondsOf(s.row.audioMs) }}</template>
        </el-table-column>
      </el-table>
      <el-pagination background layout="total, prev, pager, next" :total="total" :page-size="query.limit"
        :current-page.sync="query.page" @current-change="loadRecords" style="margin-top: 12px; text-align: right" />
    </div>
    <VersionFooter />
  </div>
</template>

<script>
import Api from "@/apis/api";
import HeaderBar from "@/components/HeaderBar.vue";
import VersionFooter from "@/components/VersionFooter.vue";
import { formatDate } from "@/utils/format";

export default {
  name: "UsageStatistics",
  components: { HeaderBar, VersionFooter },
  data() {
    return {
      types: ["LLM", "VLLM", "ASR", "TTS"],
      query: { page: 1, limit: 20, modelType: "", macAddress: "" },
      dateRange: null,
      summary: [],
      daily: [],
      records: [],
      total: 0,
      loading: false,
      dailyLoading: false,
    };
  },
  created() {
    const end = new Date();
    const start = new Date();
    start.setDate(start.getDate() - 6);
    const fmt = (d) =>
      `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
    this.dateRange = [fmt(start), fmt(end)];
    this.loadAll();
  },
  methods: {
    formatDate,
    rangeParams() {
      const p = {};
      if (this.dateRange && this.dateRange.length === 2) {
        p.startDate = this.dateRange[0];
        p.endDate = this.dateRange[1];
      }
      return p;
    },
    pageParams() {
      return {
        page: this.query.page,
        limit: this.query.limit,
        modelType: this.query.modelType || "",
        macAddress: this.query.macAddress || "",
        ...this.rangeParams(),
      };
    },
    loadAll() {
      this.query.page = 1;
      this.loadSummary();
      this.loadDaily();
      this.loadRecords();
    },
    resetQuery() {
      this.query.modelType = "";
      this.query.macAddress = "";
      this.dateRange = null;
      this.loadAll();
    },
    loadSummary() {
      Api.usage.getUsageSummary(this.rangeParams(), (res) => {
        this.summary = (res.data && res.data.data) || [];
      });
    },
    loadDaily() {
      this.dailyLoading = true;
      Api.usage.getUsageDaily(this.rangeParams(), (res) => {
        this.daily = (res.data && res.data.data) || [];
        this.dailyLoading = false;
      });
    },
    loadRecords() {
      this.loading = true;
      Api.usage.getUsagePage(this.pageParams(), (res) => {
        const data = (res.data && res.data.data) || {};
        this.records = data.list || [];
        this.total = data.total || 0;
        this.loading = false;
      });
    },
    summaryOf(type) {
      return (
        this.summary.find((s) => s.modelType === type) || {
          calls: 0,
          totalTokens: 0,
          characters: 0,
          audioMs: 0,
        }
      );
    },
    secondsOf(ms) {
      return `${((ms || 0) / 1000).toFixed(1)}${this.$t("usage.seconds")}`;
    },
    minutesOf(ms) {
      return `${((ms || 0) / 60000).toFixed(1)}${this.$t("usage.minutes")}`;
    },
  },
};
</script>

<style scoped>
.usage-page {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  background: #f5f7fa;
}

.usage-container {
  flex: 1;
  width: 100%;
  max-width: 1400px;
  margin: 0 auto;
  padding: 20px 24px 40px;
  box-sizing: border-box;
}

.page-title {
  font-size: 20px;
  font-weight: 600;
  margin-bottom: 16px;
}

.filter-bar {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  align-items: center;
  margin-bottom: 16px;
}

.summary-cards {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 12px;
  margin-bottom: 20px;
}

.summary-card {
  background: #fff;
  border-radius: 8px;
  padding: 14px 16px;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.08);
}

.card-type {
  font-weight: 600;
  margin-bottom: 8px;
  color: #409eff;
}

.card-row {
  display: flex;
  justify-content: space-between;
  font-size: 13px;
  color: #606266;
  line-height: 24px;
}

.section-title {
  font-size: 15px;
  font-weight: 600;
  margin: 18px 0 10px;
}

@media (max-width: 900px) {
  .summary-cards {
    grid-template-columns: repeat(2, 1fr);
  }
}
</style>