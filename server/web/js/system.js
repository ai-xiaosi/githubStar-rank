/* ==========================================================================
   采集与调度页逻辑（2026-12-03 重新设计）
   口径：四条核心任务 —— 每日拉取 / 每日榜单 / 每周榜单 / 基础信息+中文概要
   参数与调度任务共用 collect.* 配置键，页面改的 = 后端跑的。
   ========================================================================== */
(function () {
  'use strict';
  var R = window.Radar, api = R.api, ElMessage = ElementPlus.ElMessage;

  var CARDS = [
    {
      id: 'collect', job: 'collect_history', icon: '↓', title: '每日拉取 star 历史',
      desc: '每天同步全池 star 数，采完立即重算当日、本周、本月榜。',
      params: [
        { key: 'collect.history_limit', label: '条数', min: 1, max: 2000, step: 100, def: 2000 },
        { key: 'collect.history_concurrency', label: '并发', min: 1, max: 20, step: 1, def: 3 }
      ]
    },
    {
      id: 'daily', job: 'daily_rank', icon: '▤', title: '每日榜单更新',
      desc: '每天 01:00 重算日榜、当前周榜、当前月榜快照。',
      params: [], rhythm: '每天 01:00'
    },
    {
      id: 'weekly', job: 'weekly_rank', icon: '▦', title: '每周榜单更新',
      desc: '每周一 01:00 算最近 12 周 gain 榜，并封榜写荣誉。',
      params: [], rhythm: '每周一 01:00'
    },
    {
      id: 'enrich', job: 'collect_detail', icon: '✎', title: '基础信息补全 + 中文概要',
      desc: '补贡献者、版本、发布时间，未生成概要的项目用模型写中文简介。',
      params: [
        { key: 'collect.detail_limit', label: '补全', min: 1, max: 2000, step: 50, def: 200 },
        { key: 'collect.ai_limit', label: '概要', min: 0, max: 2000, step: 50, def: 300 }
      ],
      toggle: { key: 'collect.ai_enabled', label: '中文概要' }
    }
  ];

  var App = {
    data: function () {
      return {
        ready: false, online: true, err: '', tab: 'task',
        rate: {}, overview: {}, jobs: [], logs: [], vals: {},
        auth: R.auth.state, cards: CARDS
      };
    },
    computed: {
      bgJobs: function () {
        return this.jobs.filter(function (j) { return j.group === 'bg'; });
      }
    },
    methods: {
      fmt: R.num, dt: R.dtShort,

      jobOf: function (c) {
        return this.jobs.filter(function (j) { return j.name === c.job; })[0] || {};
      },
      jobLabel: function (name) {
        var MAP = {
          collect_history: '每日拉取', daily_rank: '每日榜单',
          weekly_rank: '每周榜单', weekly_honor: '荣誉回填',
          collect_detail: '基础信息补全', rollup: '增量回填',
          watch_check: '关注检查', warm_cache: '缓存预热',
          doc_sync: '周榜文档同步'
        };
        return MAP[name] || name;
      },
      stateOf: function (c) {
        var j = this.jobOf(c);
        if (j.running) return { cls: 'major', text: '运行中' };
        if (j.needs_token && !j.token_ready) return { cls: 'major', text: '待配 token' };
        var r = String(j.last_result || '');
        if (r.indexOf('failed') === 0) return { cls: 'major', text: '上次失败' };
        if (r === 'partial') return { cls: 'major', text: '部分失败' };
        if (!j.last_run_at) return { cls: '', text: '等待首次' };
        return { cls: 'gain', text: '正常' };
      },
      statusText: function (s) {
        return ({ success: '成功', partial: '部分', failed: '失败', running: '运行中' })[s] || s;
      },
      tagCls: function (s) {
        return s === 'success' ? 'gain' : 'major';
      },

      loadHeader: function () {
        var self = this;
        return Promise.all([
          api.get('/api/system/health'),
          api.get('/api/system/rate-limit')
        ]).then(function (r) {
          self.online = !!(r[0] && r[0].db && r[0].db.ok);
          self.rate = r[1] || {};
        }).catch(function () { self.online = false; });
      },
      loadOverview: function () {
        var self = this;
        return api.get('/api/system/collect/overview')
          .then(function (d) { self.overview = d || {}; })
          .catch(function () {});
      },
      loadJobs: function () {
        var self = this;
        return api.get('/api/system/jobs')
          .then(function (d) { self.jobs = d || []; })
          .catch(function () {});
      },
      loadLogs: function () {
        var self = this;
        return api.get('/api/system/logs', { limit: 60 })
          .then(function (d) { self.logs = d || []; })
          .catch(function () {});
      },
      loadSettings: function () {
        var self = this;
        var fill = function (map) {
          CARDS.forEach(function (c) {
            (c.params || []).forEach(function (p) {
              var v = map[p.key];
              self.vals[p.key] = (v === undefined || v === null || v === '')
                ? p.def : Number(v);
            });
            if (c.toggle) {
              var t = map[c.toggle.key];
              self.vals[c.toggle.key] = (t === undefined || t === null)
                ? true : !(t === false || t === 'false' || t === 0);
            }
          });
        };
        return api.get('/api/system/settings').then(function (rows) {
          var map = {};
          (rows || []).forEach(function (r) {
            map[r.key] = (r.value && typeof r.value === 'object' && 'v' in r.value)
              ? r.value.v : r.value;
          });
          fill(map);
        }).catch(function () { fill({}); });
      },

      saveParams: function (c) {
        var self = this, tasks = [];
        (c.params || []).forEach(function (p) {
          tasks.push(api.post('/api/system/settings', { key: p.key, value: self.vals[p.key] }));
        });
        if (c.toggle) {
          tasks.push(api.post('/api/system/settings',
            { key: c.toggle.key, value: !!self.vals[c.toggle.key] }));
        }
        if (!tasks.length) return;
        Promise.all(tasks).then(function () {
          ElMessage.success('参数已保存，下一轮自动执行按新参数');
        }).catch(function (e) {
          ElMessage.error((e && e.message) || '保存失败');
        });
      },
      runNow: function (c) {
        var self = this;
        api.post('/api/system/jobs/' + c.job + '/run').then(function (d) {
          if (d && d.skipped) {
            ElMessage.warning((d && d.message) || '任务已跳过');
            return;
          }
          ElMessage.success((d && d.message) || '已触发');
          setTimeout(function () { self.loadJobs(); self.loadLogs(); }, 1500);
        }).catch(function (e) { ElMessage.error(e.message); });
      }
    },
    mounted: function () {
      var self = this;
      var boot = R.auth.state.ready ? Promise.resolve() : R.auth.load();
      boot.then(function () {
        if (!R.auth.state.isAdmin) { window.location.replace('index.html'); return; }
        self.ready = true;
        self.loadHeader(); self.loadOverview();
        self.loadJobs(); self.loadLogs(); self.loadSettings();
      }).catch(function () { self.loadHeader(); });
    }
  };

  var app = Vue.createApp(App);
  app.use(ElementPlus);
  app.component('radar-topbar', R.Topbar);
  app.mount('#app');
})();
