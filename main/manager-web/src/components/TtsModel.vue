<template>
  <component
    :is="inline ? 'div' : 'CustomDialog'"
    v-bind="dialogBindings"
    :class="inline ? 'voice-inline-root' : ''"
    @close="handleClose"
    @update:visible="handleVisibleUpdate"
  >
      <!-- 工具栏：检索 + 结果统计（inline 模式搜索移到页面顶部，这里只留计数） -->
      <div class="toolbar" v-if="!inline">
        <el-input v-model="innerSearchQuery" :placeholder="$t('ttsModel.searchPlaceholder')" clearable
          prefix-icon="el-icon-search" class="search-input" size="small" />
        <span class="result-count">{{ $t('ttsModel.resultCount', { count: total }) }}</span>
      </div>
      <div class="scroll-wrapper">
      <div class="table-container">
        <el-table v-loading="loading" :data="filteredTtsModels" height="100%" style="width: 100%;" class="data-table"
          header-row-class-name="table-header" :fit="true"
          @sort-change="handleSortChange"
          :element-loading-text="$t('voicePrint.loading')"
          element-loading-spinner="el-icon-loading" element-loading-background="rgba(0, 0, 0, 0.8)">
          <el-table-column :label="$t('ttsModel.select')" width="50" align="center">
            <template slot-scope="scope">
              <el-checkbox v-model="scope.row.selected"></el-checkbox>
            </template>
          </el-table-column>
          <el-table-column prop="voiceCode" :label="$t('ttsModel.voiceCode')" align="left" min-width="180"
            sortable="custom" show-overflow-tooltip>
            <template slot-scope="scope">
              <el-input v-if="scope.row.editing" v-model="scope.row.voiceCode"></el-input>
              <code v-else class="voice-code">{{ scope.row.voiceCode }}</code>
            </template>
          </el-table-column>
          <el-table-column prop="voiceName" :label="$t('ttsModel.voiceName')" align="center" min-width="120" sortable="custom">
            <template slot-scope="scope">
              <el-input v-if="scope.row.editing" v-model="scope.row.voiceName"></el-input>
              <span v-else>{{ scope.row.voiceName }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="languageType" :label="$t('ttsModel.languageType')" align="center" min-width="110" sortable="custom">
            <template slot-scope="scope">
              <el-input v-if="scope.row.editing" v-model="scope.row.languageType"></el-input>
              <span v-else>{{ scope.row.languageType }}</span>
            </template>
          </el-table-column>
          <el-table-column v-if="!showReferenceColumns" :label="$t('ttsModel.preview')" align="center" class-name="audio-column" width="190">
            <template slot-scope="scope">
              <div class="custom-audio-container">
                <el-input v-if="scope.row.editing" v-model="scope.row.voiceDemo" :placeholder="$t('ttsModel.enterMp3Url')"
                  class="audio-input">
                </el-input>
                <AudioPlayer v-else-if="isValidAudioUrl(scope.row.voiceDemo)" :audioUrl="scope.row.voiceDemo" />
              </div>
            </template>
          </el-table-column>
          <el-table-column v-if="!showReferenceColumns" prop="remark" :label="$t('ttsModel.remark')" align="left"
            min-width="220" sortable="custom" show-overflow-tooltip class-name="remark-column">
            <template slot-scope="scope">
              <el-input v-if="scope.row.editing" type="textarea" :rows="2" autosize v-model="scope.row.remark"
                  :placeholder="$t('ttsModel.enterRemark')" class="remark-input"></el-input>
              <span v-else class="remark-text">{{ scope.row.remark }}</span>
            </template>
          </el-table-column>
          <el-table-column v-if="showReferenceColumns" :label="$t('ttsModel.referenceAudioPath')" align="center">
            <template slot-scope="scope">
              <el-input v-if="scope.row.editing" v-model="scope.row.referenceAudio" :placeholder="$t('ttsModel.enterReferenceAudio')"></el-input>
              <span v-else>{{ scope.row.referenceAudio }}</span>
            </template>
          </el-table-column>
          <el-table-column v-if="showReferenceColumns" :label="$t('ttsModel.referenceText')" align="center">
            <template slot-scope="scope">
              <el-input v-if="scope.row.editing" v-model="scope.row.referenceText" :placeholder="$t('ttsModel.enterReferenceText')"></el-input>
              <span v-else>{{ scope.row.referenceText }}</span>
            </template>
          </el-table-column>
          <el-table-column :label="$t('ttsModel.operation')" align="center" width="150">
            <template slot-scope="scope">
              <template v-if="!scope.row.editing">
                <el-button type="text" size="mini" @click="startEdit(scope.row)" class="edit-btn">
                    {{ $t('ttsModel.edit') }}
                  </el-button>
                  <el-button type="text" size="mini" @click="deleteRow(scope.row)" class="delete-btn">
                    {{ $t('ttsModel.delete') }}
                  </el-button>
              </template>
              <template v-else>
                <el-button type="success" size="mini" @click="cancelEdit(scope.row)" class="save-Tts">
                  {{ $t('button.cancel') }}
                </el-button>
                <el-button type="success" size="mini" @click="saveEdit(scope.row)" class="save-Tts">
                  {{ $t('ttsModel.save') }}
                </el-button>
              </template>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </div>

    <!-- 分页器：固定在表格底部，表头固定、内容区滚动 -->
    <div class="pagination-bar">
      <span class="pagination-total">{{ $t('ttsModel.resultCount', { count: total }) }}</span>
      <CustomPagination
        :total="total"
        :current-page="currentPage"
        :page-size="pageSize"
        :page-size-options="[20, 50, 100]"
        @size-change="handleSizeChange"
        @page-change="handlePageChange"
      />
    </div>
    <div class="action-buttons">
      <CustomButton :icon="selectAll ? 'el-icon-circle-close' : 'el-icon-circle-check'" size="small" type="default" @click="toggleSelectAll">
        {{ selectAll ? $t('ttsModel.deselectAll') : $t('ttsModel.selectAll') }}
      </CustomButton>
      <CustomButton icon="el-icon-plus" size="small" type="add" @click="addNew">
        {{ $t('ttsModel.add') }}
      </CustomButton>
      <CustomButton icon="el-icon-delete" size="small" type="delete" @click="deleteRow(filteredTtsModels.filter(row => row.selected))">
        {{ $t('ttsModel.delete') }}
      </CustomButton>
    </div>
  </component>
</template>

<script>
import Api from "@/apis/api";
import AudioPlayer from './AudioPlayer.vue';
import CustomDialog from './CustomDialog.vue';
import CustomButton from './CustomButton.vue';
import CustomPagination from './CustomPagination.vue';

export default {
  components: { AudioPlayer, CustomDialog, CustomButton, CustomPagination },
  props: {
    visible: {
      type: Boolean,
      default: false
    },
    ttsModelId: {
      type: String,
      required: true
    },
    modelConfig: {
      type: Object,
      default: null
    },
    // 页内视图模式：由 ModelConfig 作为子页面渲染，搜索框移到页面顶部
    inline: {
      type: Boolean,
      default: false
    },
    // 外部（页面顶部）搜索关键字，inline 模式下使用
    searchQuery: {
      type: String,
      default: ''
    }
  },
  data() {
    return {
      localVisible: this.inline ? true : this.visible,
      innerSearchQuery: '',
      sortState: { prop: 'sort', order: 'ascending' },
      editDialogVisible: false,
      editVoiceData: {},
      ttsModels: [],
      currentPage: 1,
      pageSize: 50,
      total: 0,
      selectAll: false,
      selectedRows: [],
      loading: false,
      showReferenceColumns: false, // 控制是否显示参考列
    };
  },
  watch: {
    visible(newVal) {
      this.localVisible = newVal;
      if (newVal) {
        this.currentPage = 1;
        this.updateShowReferenceColumns(); // 更新显示状态
        this.loadData(); // 对话框显示时加载数据
      }
    },
    inline: {
      handler(val) {
        if (val) {
          this.localVisible = true;
        }
      }
    },
    modelConfig: {
      handler(newVal) {
        this.updateShowReferenceColumns();
      },
      immediate: true
    },
    // 搜索关键字变化：服务端重新检索，回到第一页
    effectiveSearchQuery() {
      this.reloadFromStart();
    },
    // 切换模型时重新加载
    ttsModelId() {
      this.reloadFromStart();
    }
  },
  computed: {
    // 弹窗模式传 CustomDialog 的 props；inline 模式直接渲染普通 div，避免 el-dialog 的固定定位遮罩
    dialogBindings() {
      if (this.inline) {
        return {};
      }
      return {
        visible: this.localVisible,
        title: this.$t('modelConfig.voiceManagement'),
        width: '80%',
        size: 'large',
        customClass: '',
        appendToBody: true,
        showClose: true,
        closeOnClickModal: true,
        destroyOnClose: false,
        footer: false
      };
    },
    // inline 模式用顶部传入的 searchQuery，弹窗模式用内部输入
    effectiveSearchQuery() {
      return (this.inline ? this.searchQuery : this.innerSearchQuery) || '';
    },
    // 搜索与排序均走服务端，分页数据直接展示；本地仅追加，不再二次过滤/排序
    filteredTtsModels() {
      return this.ttsModels;
    }
  },
  mounted() {
    // inline 模式由父级 v-if 挂载，visible 不会变化，这里主动加载一次
    if (this.inline) {
      this.updateShowReferenceColumns();
      this.loadData();
    }
  },
  methods: {
    // 表头排序（el-table sortable="custom"）：服务端排序
    handleSortChange({ prop, order }) {
      this.sortState = { prop, order };
      this.reloadFromStart();
    },

    // 分页：整页切换，由服务端返回当前页数据
    handlePageChange(page) {
      this.currentPage = page;
      this.loadData();
    },

    handleSizeChange(size) {
      this.pageSize = size;
      this.currentPage = 1;
      this.loadData();
    },

    // 重置到第一页并重新加载（搜索/排序/切换模型时调用）
    reloadFromStart() {
      this.currentPage = 1;
      this.ttsModels = [];
      this.total = 0;
      this.loadData();
    },

    // 更新是否显示参考列
    updateShowReferenceColumns() {
      if (this.modelConfig && this.modelConfig.configJson) {
        const providerType = this.modelConfig.configJson.type;
        this.showReferenceColumns = ['fishspeech', 'gpt_sovits_v2', 'gpt_sovits_v3'].includes(providerType);
      } else {
        this.showReferenceColumns = false;
      }
    },

    loadData() {
      if (this.loading) {
        return;
      }
      this.loading = true;
      const { prop, order } = this.sortState;
      const params = {
        ttsModelId: this.ttsModelId,
        page: this.currentPage,
        limit: this.pageSize,
        name: this.effectiveSearchQuery,
        orderField: prop || '',
        order: order === 'descending' ? 'desc' : 'asc'
      };
      Api.timbre.getVoiceList(params, (data) => {
        if (data.code === 0) {
          this.ttsModels = (data.data.list || []).map(item => ({
            id: item.id || '',
            voiceCode: item.ttsVoice || '',
            voiceName: item.name || this.$t('ttsModel.unnamedVoice'),
            languageType: item.languages || '',
            remark: item.remark || '',
            referenceAudio: item.referenceAudio || '',
            referenceText: item.referenceText || '',
            voiceDemo: item.voiceDemo || '',
            selected: false,
            editing: false,
            sort: Number(item.sort)
          }));
          this.total = data.data.total || 0;
        } else {
          this.$message.error({
            message: data.msg || this.$t('ttsModel.fetchVoicesFailed'),
            showClose: true
          });
        }
        this.loading = false;
      }, (err) => {
        console.error('加载失败:', err);
        this.$message.error({
          message: this.$t('ttsModel.loadVoicesFailed'),
          showClose: true
        });
        this.loading = false;
      });
    },

    handleVisibleUpdate(val) {
      this.localVisible = val;
    },

    handleClose() {
      // 重置状态
      this.ttsModels = [];
      this.currentPage = 1;
      this.total = 0;
      this.selectAll = false;
      this.innerSearchQuery = '';
      this.showReferenceColumns = false;

      this.localVisible = false;
      this.$emit('update:visible', false);
    },

    startEdit(row) {
      row.editing = true;
      this.$set(row, 'originalData', { ...row });
    },

    cancelEdit(row) {
      // 通过新增创建的数据，取消编辑时，需要从数组中移除
      if (!row.id) {
        this.ttsModels.shift(row);
      } else {
        Object.assign(row, row.originalData);
        delete row.originalData;
      }
      row.editing = false;
    },

    saveEdit(row) {
      if (!row.voiceCode || !row.voiceName || !row.languageType) {
        this.$message.error({
          message: this.$t('ttsModel.voiceCodeNameLanguageRequired'),
          showClose: true
        });
        return;
      }

      try {
        const params = {
          id: row.id,
          voiceCode: row.voiceCode,
          voiceName: row.voiceName,
          languageType: row.languageType,
          remark: row.remark,
          ttsModelId: this.ttsModelId,
          voiceDemo: row.voiceDemo || '',
          sort: row.sort
        };

        // 只有在显示参考列的情况下才添加参考字段
        if (this.showReferenceColumns) {
          params.referenceAudio = row.referenceAudio;
          params.referenceText = row.referenceText;
        }

        let res;
        if (row.id) {
          // 已有ID，执行更新操作
          Api.timbre.updateVoice(params, (response) => {
            res = response;
            this.handleResponse(res, row);
          });
        } else {
          // 没有ID，执行新增操作
          Api.timbre.saveVoice(params, (response) => {
            res = response;
            this.handleResponse(res, row);
          });
        }
      } catch (error) {
        console.error('操作失败:', error);
        // 异常情况下也恢复原始数据
        if (row.originalData) {
          Object.assign(row, row.originalData);
          row.editing = false;
          delete row.originalData;
        }
        this.$message.error({
          message: this.$t('ttsModel.operationFailed'),
          showClose: true
        });
      }
    },

    handleResponse(res, row) {
      if (res.code === 0) {
        this.$message.success({
          message: row.id ? this.$t('ttsModel.updateSuccess') : this.$t('ttsModel.saveSuccess'),
          showClose: true
        });
        row.editing = false;
        delete row.originalData;
        this.loadData(); // 刷新数据
      } else {
        // 保存失败时恢复原始数据
        if (row.originalData) {
          Object.assign(row, row.originalData);
          row.editing = false;
          delete row.originalData;
        }
        this.$message.error({
            message: res.msg || (row.id ? this.$t('ttsModel.updateFailed') : this.$t('ttsModel.saveFailed')),
            showClose: true
          });
      }
    },

    toggleSelectAll() {
      this.selectAll = !this.selectAll;
      this.filteredTtsModels.forEach(row => {
        row.selected = this.selectAll;
      });
    },

    addNew() {
      const hasEditing = this.ttsModels.some(row => row.editing);
      if (hasEditing) {
        this.$message.warning(this.$t('ttsModel.finishEditingFirst'));
        return;
      }

      const maxSort = this.ttsModels.length > 0
        ? Math.max(...this.ttsModels.map(item => Number(item.sort) || 0))
        : 0;

      const newRow = {
        voiceCode: '',
        voiceName: '',
        languageType: this.$t('editVoiceDialog.defaultLanguageType'),
        voiceDemo: '',
        remark: '',
        referenceAudio: '',
        referenceText: '',
        selected: false,
        editing: true,
        sort: 0 // 新增数据默认排序在顶部
      };

      this.ttsModels.unshift(newRow);
    },

    deleteRow(row) {
      // 处理单个音色或音色数组
      const voices = Array.isArray(row) ? row : [row];

      if (Array.isArray(row) && row.length === 0) {
        this.$message.warning(this.$t('ttsModel.selectVoiceToDelete'));
        return;
      }

      const voiceCount = voices.length;
      this.$confirm(this.$t('ttsModel.confirmDeleteVoice', {count: voiceCount}), this.$t('ttsModel.warning'), {
        confirmButtonText: this.$t('common.confirm'),
        cancelButtonText: this.$t('common.cancel'),
        type: "warning",
        distinguishCancelAndClose: true
      }).then(() => {
        const ids = voices.map(voice => voice.id);
        if (ids.some(id => !id)) {
          this.$message.error(this.$t('ttsModel.invalidVoiceId'));
          return;
        }

        Api.timbre.deleteVoice(ids, ({ data }) => {
          if (data.code === 0) {
            this.$message.success({
              message: this.$t('ttsModel.deleteVoiceSuccess', {count: voiceCount}),
              showClose: true
            });
            this.loadData(); // 刷新参数列表
          } else {
            this.$message.error({
              message: data.msg || this.$t('ttsModel.deleteFailed'),
              showClose: true
            });
          }
        });
      }).catch(action => {
        if (action === 'cancel') {
          this.$message({
            type: 'info',
            message: this.$t('ttsModel.deleteCancelled'),
            duration: 1000
          });
        } else {
          this.$message({
            type: 'info',
            message: this.$t('ttsModel.operationClosed'),
            duration: 1000
          });
        }
      });
    },

    isValidAudioUrl(url) {
      return url && (url.endsWith('.mp3') || url.endsWith('.ogg') || url.endsWith('.wav'));
    }
  }
};
</script>

<style lang="scss" scoped>
/* ========== 工具栏：检索 + 结果统计 ========== */
.toolbar {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 0 4px 14px;
  border-bottom: 1px solid #eef0f7;
  margin-bottom: 10px;
}

.search-input {
  width: 340px;
  max-width: 100%;
}

.result-count {
  font-size: 13px;
  color: #909399;
  white-space: nowrap;
}

/* ========== 表格容器：弹性填充，表头固定、内容区滚动 ========== */
.scroll-wrapper {
  display: flex;
  flex: 1;
  min-height: 0;
  position: relative;
}

/* 弹窗模式：el-dialog__body 不是 flex 容器，给表格区一个确定高度，保证表头固定生效 */
::v-deep .el-dialog .scroll-wrapper {
  height: calc(100vh - 360px);
  min-height: 260px;
}

.table-container {
  flex: 1;
  min-width: 0;
  overflow: hidden;
}

/* 分页条：固定在表格底部 */
.pagination-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 4px 2px;
  border-top: 1px solid #eef0f7;
  margin-top: 8px;
}

.pagination-total {
  font-size: 13px;
  color: #909399;
  white-space: nowrap;
}

/* ========== 表格样式 ========== */
::v-deep .data-table .el-table__header th {
  color: #303133;
  font-weight: 600;
  padding: 8px 0 !important;
  background: #f7f8fc;
}

::v-deep .data-table .el-table__row td {
  padding: 9px 0 !important;
}

::v-deep .data-table {
  border: none !important;
}

::v-deep .data-table.el-table::before {
  display: none !important;
}

::v-deep .data-table .el-table__header-wrapper {
  border-bottom: 2px solid #e8eaf6 !important;
}

::v-deep .data-table .el-table__body-wrapper .el-table__body td {
  border: none !important;
}

/* 斑马纹：提升可读性 */
::v-deep .data-table .el-table__body tr:hover > td {
  background: #f5f7ff !important;
}

/* 表头排序图标微调 */
::v-deep .data-table .caret-wrapper {
  height: 20px;
}

/* 音色编码：等宽字体 + 主色，避免换行难读 */
.voice-code {
  font-family: 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace;
  font-size: 12px;
  color: #5b6ab5;
  word-break: break-all;
  white-space: normal;
  line-height: 1.4;
}

/* 备注文本：左对齐、自动换行、限高显示 */
.remark-text {
  display: block;
  text-align: left;
  line-height: 1.5;
  color: #606266;
  word-break: break-word;
}

/* 备注列 show-overflow-tooltip：允许换行但 tooltip 展示全文 */
::v-deep .remark-column .cell {
  white-space: normal !important;
  line-height: 1.5;
}

/* ========== 备注编辑输入框 ========== */
::v-deep .remark-input .el-textarea__inner {
  border-radius: 4px;
  border: 1px solid #e6e6e6;
  padding: 8px 12px;
  resize: none;
  line-height: 1.5;
  background-color: #fff !important;
}

::v-deep .remark-input .el-textarea__inner:focus {
  border-color: #409EFF !important;
  outline: none;
}

::v-deep .remark-input .el-textarea__inner::placeholder {
  color: #c0c4cc !important;
  opacity: 1;
}

/* ========== 操作按钮 ========== */
.save-Tts {
  background: #796dea;
  border: None;
  color: #fff;
}

.save-Tts:hover {
  background: #8b80f0;
}

.edit-btn,
.delete-btn,
.save-btn {
  margin: 0 6px;
  color: #7079aa !important;
  transition: all 0.3s;
}

.edit-btn:hover,
.delete-btn:hover,
.save-btn:hover {
  color: #5f70f3 !important;
  transform: scale(1.05);
}

.save-btn {
  color: #5cca8e !important;
}

::v-deep .el-table__row .el-button {
  flex-shrink: 0;
  margin: 2px !important;
}

/* ========== 音频播放器 ========== */
.custom-audio-container audio {
  display: none;
}

.custom-audio-container {
  width: 90%;
  margin: 0 auto;
}

/* ========== 底部按钮组 ========== */
.action-buttons {
  display: flex;
  gap: 8px;
  padding-top: 12px;
  border-top: 1px solid #eef0f7;
  margin-top: 8px;
  text-align: left;
}

/* ========== 输入框自适应 ========== */
::v-deep .el-input__inner,
::v-deep .el-textarea__inner {
  width: 100% !important;
}

::v-deep .el-table td {
  white-space: pre-wrap !important;
  word-break: break-all !important;
}

/* 试听列：避免时间文本和播放器在窄列里换行，把整张表撑乱 */
::v-deep .audio-column .cell {
  white-space: nowrap !important;
  word-break: normal !important;
  padding-left: 4px !important;
  padding-right: 4px !important;
}

::v-deep .audio-column .custom-audio-container {
  width: 100%;
  margin: 0;
}

::v-deep .audio-column .audio-container {
  height: 36px;
  padding: 6px;
  box-sizing: border-box;
}

::v-deep .audio-column .custom-controls {
  flex-wrap: nowrap !important;
  gap: 6px !important;
}

::v-deep .audio-column .time-display {
  white-space: nowrap !important;
  min-width: 48px;
  flex-shrink: 0;
}

::v-deep .audio-column .progress-container {
  min-width: 20px;
  padding: 0 4px;
}

::v-deep .audio-column .play-btn,
::v-deep .audio-column .volume-control {
  flex-shrink: 0;
}

::v-deep .el-table__body-wrapper {
  overflow-x: hidden !important;
}

/* ========== 页内视图模式（inline）：直接替换右侧表格区域 ========== */
.voice-inline-root {
  flex: 1;
  min-height: 0;
  height: 100%;
  display: flex;
  flex-direction: column;
  background: #fff;
  overflow: hidden;
}
</style>
