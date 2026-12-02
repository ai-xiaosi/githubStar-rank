/* ==========================================================================
   模型与任务页逻辑
   对齐《07 · 前端页面细节》4. 模型与任务
   ========================================================================== */
(function () {
  'use strict';
  var R = window.Radar, api = R.api;
  var ElMessage = ElementPlus.ElMessage, ElMessageBox = ElementPlus.ElMessageBox;

  var App = {
    data: function () {
      return {
        tab: 'prov', provs: [], models: [], tasks: [], runs: [], stats: {},
        err: '', auth: R.auth.state,
        taskDialogVisible: false, runDialogVisible: false, provDialogVisible: false,
        currentTask: null, currentRun: null, currentProv: null
      };
    },
    methods: {
      dt: R.dtShort,

      /* ---------------- 供应商 ---------------- */
      loadProvs: function () {
        var self = this;
        return api.get('/api/ai/providers').then(function (list) {
          self.provs = (list || []).map(hydrate);
        }).catch(function (e) { self.err = e.message; });
      },
      loadModels: function () {
        var self = this;
        return api.get('/api/ai/models').then(function (d) { self.models = d || []; })
          .catch(function () {});
      },
      newProv: function () {
        this.provs.unshift(hydrate({
          id: null, name: '新供应商', provider_type: 'openai_response', base_url: '',
          api_prefix: '/v1', enabled: true, models: []
        }));
        this.provs[0]._isNew = true;
      },
      saveProv: function (p) {
        var self = this;
        var body = {
          name: p.name, provider_type: p.provider_type || 'openai_response', base_url: p.base_url,
          api_prefix: p.api_prefix, timeout_s: p.timeout_s, max_retries: p.max_retries,
          proxy: p.proxy, enabled: p.enabled, is_default: p.is_default,
          model_names: p._modelNames || []
        };
        if (p._key) body.api_key = p._key;   // 留空 = 不改
        var req = p.id
          ? api.put('/api/ai/providers/' + p.id, body)
          : api.post('/api/ai/providers', body);
        return req.then(function () {
          ElMessage.success('已保存'); self.loadProvs(); self.loadModels();
        }).catch(function (e) {
          p._msg = '保存失败:' + e.message; p._msgBad = true;
        });
      },
      delProv: function (p) {
        var self = this;
        ElMessageBox.confirm('确定删除供应商「' + p.name + '」及其全部模型?', '确认',
          { type: 'warning' }).then(function () {
          return api.del('/api/ai/providers/' + p.id).then(function () {
            ElMessage.success('已删除'); self.loadProvs(); self.loadModels();
          });
        }).catch(function () {});
      },
      setDefault: function (p) {
        var self = this;
        p.is_default = !p.is_default;
        // 取消其他所有供应商的默认
        self.provs.forEach(function (x) {
          if (x.id !== p.id) x.is_default = false;
        });
        ElMessage.success(p.is_default ? '已设为默认' : '已取消默认');
        self.saveProv(p);
      },
      viewProvDetail: function (p) {
        this.currentProv = p;
        this.provDialogVisible = true;
      },
      testProv: function (p) {
        var self = this;
        if (!p.id) { p._msg = '请先保存后再测试'; p._msgBad = true; return; }
        p._msg = '测试中…'; p._msgBad = false;
        api.post('/api/ai/providers/' + p.id + '/test').then(function (d) {
          if (d && d.ok) {
            p._msg = '连通正常,远端 ' + (d.count || 0) + ' 个模型 · ' + (d.url || '');
            p._msgBad = false; p._remote = d.models || [];
          } else {
            p._msg = '失败:' + ((d && d.error) || '未知'); p._msgBad = true;
          }
        }).catch(function (e) { p._msg = '失败:' + e.message; p._msgBad = true; });
      },
      pullRemote: function (p) {
        var self = this;
        var body = {
          name: p.name, provider_type: p.provider_type || 'openai_response', base_url: p.base_url,
          api_prefix: p.api_prefix, proxy: p.proxy
        };
        if (p.id) body.id = p.id;          // 已保存 → 密钥由后端回落, 不必重输
        if (p._key) body.api_key = p._key;
        p._msg = '拉取中…'; p._msgBad = false;
        api.post('/api/ai/pull-models', body).then(function (d) {
          if (d && d.ok) {
            p._remote = d.models || [];
            p._msg = '拉到 ' + (d.count || 0) + ' 个模型'; p._msgBad = false;
          } else {
            p._msg = '拉取失败:' + ((d && d.error) || '未知'); p._msgBad = true;
          }
        }).catch(function (e) { p._msg = '拉取失败:' + e.message; p._msgBad = true; });
      },

      /* ---------------- 任务 ---------------- */
      loadTasks: function () {
        var self = this;
        return api.get('/api/ai/tasks').then(function (d) { self.tasks = d || []; })
          .catch(function () {});
      },
      saveTask: function (row, patch) {
        var self = this;
        var body = Object.assign({ task_key: row.task_key }, patch);
        return api.put('/api/ai/tasks/' + row.id, body).then(function () {
          ElMessage.success('已更新'); self.loadTasks();
        }).catch(function (e) { ElMessage.error(e.message); });
      },
      editPrompt: function (row) {
        var self = this;
        ElMessageBox.prompt('编辑提示词模板（占位符:{full_name} {lang} {license} ' +
          '{description} {readme} {release_body} {latest_version} {period_label}）',
          row.name, {
          inputType: 'textarea', inputValue: row.prompt_template || '',
          confirmButtonText: '保存', cancelButtonText: '取消'
        }).then(function (r) {
          return api.put('/api/ai/tasks/' + row.id, { prompt_template: r.value })
            .then(function () { ElMessage.success('已保存'); self.loadTasks(); });
        }).catch(function () {});
      },
      runTask: function (row) {
        var self = this;
        ElMessageBox.prompt('本次处理数量（limit）', '执行 ' + row.name,
          { inputValue: String(row.batch_size || 20), inputPattern: /^\d+$/,
            inputErrorMessage: '请输入数字' }).then(function (r) {
          ElMessage.info('已提交，正在后台执行…');
          return api.post('/api/ai/tasks/run', {
            task_key: row.task_key, limit: Number(r.value),
            group_size: 10, concurrency: row.concurrency || 4, allow_overwrite: false
          }).then(function (d) {
            ElMessage.success('完成：处理 ' + ((d && d.processed) || 0) +
              ' · 失败 ' + ((d && d.failed) || 0));
            self.loadRuns(); self.loadTasks();
          }).catch(function (e) { ElMessage.error(e.message); });
        }).catch(function () {});
      },
      viewTaskDetail: function (row) {
        this.currentTask = row;
        this.taskDialogVisible = true;
      },
      delTask: function (row) {
        var self = this;
        ElMessageBox.confirm(
          '确定删除任务「' + row.name + '」（' + row.task_key + '）？此操作会物理删除任务定义，不可恢复。',
          '删除任务', { type: 'warning', confirmButtonText: '确认删除', cancelButtonText: '取消' }
        ).then(function () {
          return api.del('/api/ai/tasks/' + row.id).then(function (d) {
            if (d && d.deleted) {
              ElMessage.success('已删除');
              self.loadTasks(); self.loadModels();
            } else {
              ElMessage.error('删除失败:未找到该任务');
            }
          });
        }).catch(function (e) {
          if (e && e.message && e !== 'cancel') ElMessage.error('删除失败:' + e.message);
        });
      },
      viewRunDetail: function (row) {
        this.currentRun = row;
        this.runDialogVisible = true;
      },

      /* ---------------- 记录 ---------------- */
      loadRuns: function () {
        var self = this;
        return Promise.all([
          api.get('/api/ai/runs', { limit: 100 }),
          api.get('/api/ai/run-stats')
        ]).then(function (r) { self.runs = r[0] || []; self.stats = r[1] || {}; })
          .catch(function () {});
      }
    },
    watch: {
      tab: function (v) {
        if (v === 'prov') { this.loadProvs(); this.loadModels(); }
        if (v === 'task') { this.loadTasks(); this.loadModels(); }
        if (v === 'run') this.loadRuns();
      }
    },
    mounted: function () {
      var self = this;
      // 非管理员直接输 URL 进入 → 静默回首页（用户 2026-10：这些页面非管理员不可见，不留空白页）
      var boot = R.auth.state.ready ? Promise.resolve() : R.auth.load();
      boot.then(function () {
        if (!R.auth.state.isAdmin) { window.location.replace('index.html'); return; }
        self.loadProvs(); self.loadModels();
      }).catch(function () { self.loadProvs(); self.loadModels(); });
    }
  };

  /* 本地态:密钥留空 + 远端模型 + 消息 */
  function hydrate(p) {
    var q = Object.assign({}, p);
    delete q.api_key;          // ⛔ 密钥永不进前端对象, 只保留 has_key
    q._key = '';
    q._remote = [];
    q._msg = '';
    q._msgBad = false;
    q._modelNames = (p.models || []).map(function (m) { return m.model_name; });
    return q;
  }

  var app = Vue.createApp(App);
  app.use(ElementPlus);
  app.component('radar-topbar', R.Topbar);
  app.mount('#app');
})();
