/* ==========================================================================
   榜单 · 筛选页逻辑
   维度合并：日榜 / 周榜 / 月榜 / 总榜（四选一），总榜不再单列在下拉里。
   ========================================================================== */
(function () {
  'use strict';
  var R = window.Radar, api = R.api, ElMessage = ElementPlus.ElMessage;

  /* 列宽权重(手册 §2 COLW) */
  var COLW = { no: 3, repo: 19, honor: 13, lang: 6.5, lic: 7, stars: 7.5, gain: 7.5,
               d7: 7, d30: 7, ver: 8, upd: 8.5, ops: 18 };

  /* 榜单维度 → 请求参数映射。默认排序即该维度的天然倒序：
     日榜按日新增倒序 / 周榜按周新增倒序 / 月榜按月新增倒序 / 总榜按 star 总量倒序。
     日榜已恢复(用户 2026-10 重定)：窗口 = 单日（今天无事实数据则回退最近有 delta 的日期）。 */
  var MODE = {
    day:   { period_type: 'day',   metric: 'gain',  gainLabel: '日新增' },
    week:  { period_type: 'week',  metric: 'gain',  gainLabel: '周新增' },
    month: { period_type: 'month', metric: 'gain',  gainLabel: '月新增' },
    total: { period_type: 'week',  metric: 'total', gainLabel: '周期新增' }
  };

  var App = {
    data: function () {
      return {
        tab: 'rank',
        /* 2026-11-11 用户要求：榜单查询**默认总榜**（原来默认周榜） */
        f: { mode: 'total', periodKey: null, q: '', langs: [], license: '', excludeMajor: false },
        items: [], total: 0, page: 1, pageSize: 100, pages: 0,
        coverage: {}, sortProp: null, sortOrder: null,
        periods: [], langOpts: [], err: '', loading: true, sourceHint: '',
        snapType: 'week', snapMetric: 'total', snaps: [],
        whitelist: [], wlNew: '', wlNote: '', wlSel: [],
        auth: R.auth.state
      };
    },
    computed: {
      isTotal: function () { return this.f.mode === 'total'; },
      showGain: function () { return !this.isTotal; },
      /* 荣誉列：**仅当关键字非空时**出现（用户口径：「当搜索字段不为空，增加荣誉字段」） */
      showHonor: function () { return !!String(this.f.q || '').trim(); },
      showD7: function () { return true; },
      showD30: function () { return true; },
      gainColLabel: function () { return (MODE[this.f.mode] || MODE.week).gainLabel; },
      visibleCols: function () {
        var c = ['no', 'repo'];
        if (this.showHonor) c.push('honor');
        if (this.show('lang')) c.push('lang');
        if (this.show('lic')) c.push('lic');
        c.push('stars');
        if (this.showGain) c.push('gain');
        if (this.showD7) c.push('d7');
        if (this.showD30) c.push('d30');
        if (this.show('ver')) c.push('ver');
        if (this.show('upd')) c.push('upd');
        c.push('ops');
        return c;
      }
    },
    methods: {
      fmt: R.num, dateOnly: R.dateOnly, repoUrl: R.repoUrl,
      /* 列可见性:结合后端 coverage 智能隐藏空列 */
      show: function (key) {
        var cov = this.coverage || {};
        var map = { lang: 'lang', lic: 'license_spdx', ver: 'latest_version', upd: 'repo_updated_at' };
        var k = map[key];
        if (k && cov[k] !== undefined && cov[k] === 0) return false;
        return true;
      },
      colW: function (key) {
        var vis = this.visibleCols;
        var sum = vis.reduce(function (a, k) { return a + (COLW[k] || 5); }, 0);
        return ((COLW[key] || 5) / sum * 100).toFixed(3);
      },
      summaryOf: function (r) {
        var s = r.ai_summary || r.summary || r.description || '';
        return s ? s.slice(0, 70) : '暂无概要';
      },
      tipText: function (r) {
        return (r.ai_summary || r.summary || r.description || '暂无概要').slice(0, 300);
      },
      /* 荣誉胶囊（2026-11-11）：每行最多 2 个，悬浮看全部；top200 加粗标红 */
      honorTop: function (r) {
        return ((r && r.honor && r.honor.items) || []).slice(0, 2);
      },
      honorAll: function (r) {
        return (r && r.honor && r.honor.items) || [];
      },
      /* 悬浮明细：一行两个、最多 5 行（= 最多 10 条） */
      honorTip: function (r) {
        return ((r && r.honor && r.honor.items) || []).slice(0, 10);
      },
      sa: function (prop) {
        if (this.sortProp !== prop) return '⇅';
        return this.sortOrder === 'desc' ? '▼' : '▲';
      },

      /* ---------------- 查询 ---------------- */
      load: function () {
        var self = this;
        this.loading = true; this.err = '';
        var m = MODE[this.f.mode] || MODE.week;
        var params = {
          period_type: m.period_type,
          metric: m.metric,
          period_key: this.isTotal ? undefined : (this.f.periodKey || undefined),
          q: this.f.q || undefined,
          langs: (this.f.langs || []).join(',') || undefined,
          license: this.f.license || undefined,
          exclude_major: this.isTotal ? false : this.f.excludeMajor,
          page: this.page,
          page_size: this.pageSize
        };
        /* 总榜同样走默认口径: star ≥ 50 且 3 年内有更新(用户 2026-10 定)。
           原来这里显式传 0 把门槛清零, 会让长期停更 / 零 star 的无意义项目挤进总榜。
           不传 = 后端用 DEFAULT_MIN_STARS / DEFAULT_MAX_AGE_DAYS, 与核心指标口径一致。 */
        /* 显式排序（点列头）才传，否则由后端按维度给默认倒序 */
        if (this.sortProp) { params.sort = this.sortProp; params.order = this.sortOrder || 'desc'; }

        return api.get('/api/ranks', params).then(function (d) {
          self.items = (d && d.items) || [];
          self.total = (d && d.total) || 0;
          self.pages = (d && d.pages) || 0;
          self.coverage = (d && d.coverage) || {};
          self.sourceHint = (d && d.source === 'rollup_avg7')
            ? '日粒度增量尚未积累（需连续多日的每日快照）——当前按「近 7 天日均」折算排序'
            : ((d && (d.source === 'repo_index' || d.source === 'repo_index+sql'))
              ? ('关键字搜索：直接查基础信息仓库（分词 + 近义词 + 模糊匹配'
                 + (d.source === 'repo_index+sql' ? '，内存索引未命中已扩到全库兜底' : '')
                 + '，命中 ' + ((d.total || 0)) + ' 条，' + ((d.elapsed_ms || 0)) + 'ms）')
              : '');
          self.loading = false;
          self.ensureData();
        }).catch(function (e) {
          self.loading = false; self.err = e.message;
        });
      },
      /* 切换榜单维度 */
      onMode: function () {
        this.f.periodKey = null;
        this.page = 1;
        this.loadPeriods();
        return this.load();
      },
      reload: function () { this.page = 1; return this.load(); },
      go: function (p) {
        if (p < 1 || (this.pages && p > this.pages)) return;
        this.page = p; return this.load();
      },
      onSize: function (s) { this.pageSize = s; this.page = 1; return this.load(); },
      reset: function () {
        this.f = { mode: 'total', periodKey: null, q: '', langs: [], license: '', excludeMajor: false };
        this.sortProp = null; this.sortOrder = null;
        return this.reload();
      },
      /* 点列头排序：重置到第 1 页并重新向后端查询（不是只排当前页） */
      sortBy: function (prop) {
        if (this.sortProp !== prop) { this.sortProp = prop; this.sortOrder = 'desc'; }
        else if (this.sortOrder === 'desc') { this.sortOrder = 'asc'; }
        else { this.sortProp = null; this.sortOrder = null; }
        this.page = 1;
        return this.load();
      },
      ensureData: function () {
        /* 总榜是纯只读的全量榜单，不触发采集补齐 */
        if (this.isTotal) return;
        /* 补齐快照会触发采集，属管理员操作 —— 普通用户不调用(后端也会拦) */
        if (!this.auth.isAdmin) return;
        var m = MODE[this.f.mode] || MODE.week;
        var key = [m.period_type, m.metric, this.f.periodKey || ''].join('|');
        if (this._ensured === key) return;
        this._ensured = key;
        api.post('/api/ranks/ensure', {
          period_type: m.period_type, metric: m.metric,
          period_key: this.f.periodKey || undefined,
          exclude_major: this.f.excludeMajor,
          collect: true, max_collect: 20
        }).then(void 0).catch(void 0);
      },

      loadPeriods: function () {
        var self = this;
        if (this.isTotal) { this.periods = []; return Promise.resolve(); }
        var m = MODE[this.f.mode] || MODE.week;
        return api.get('/api/ranks/periods', { period_type: m.period_type, limit: 60 })
          .then(function (d) { self.periods = d || []; }).catch(function () {});
      },
      loadLangs: function () {
        var self = this;
        return api.get('/api/repos/meta/langs', { min_stars: 50, limit: 60 })
          .then(function (d) { self.langOpts = d || []; }).catch(function () {});
      },

      /* ---------------- 行内操作 ---------------- */
      goDetail: function (n) { window.location.href = R.repoUrl(n); },
      /* 关注: **统一写浏览器缓存**(用户 2026-10-23 定) ——
         管理员与普通用户关注同一份数据, 身份只影响「采集 / 加为知名」等按钮显隐。 */
      watch: function (n) {
        R.localWatch.add(n);
        ElMessage.success('已加入关注（本机浏览器）:' + n);
      },
      collect: function (n) {
        api.post('/api/repos/' + n + '/refresh-history')
          .then(function () { ElMessage.success('已触发历史采集:' + n); })
          .catch(function (e) { ElMessage.error(e.message); });
      },
      makeMajor: function (n) {
        api.post('/api/whitelist', { full_name: n, list_type: 'major', note: '从榜单加入' })
          .then(function () { ElMessage.success('已加入熟知名单'); })
          .catch(function (e) { ElMessage.error(e.message); });
      },

      /* ---------------- 快照 ---------------- */
      loadSnaps: function () {
        var self = this;
        return api.get('/api/ranks/snapshot-periods',
          { period_type: this.snapType, metric: this.snapMetric, limit: 200 })
          .then(function (d) { self.snaps = d || []; }).catch(function () {});
      },
      computeSnap: function (row) {
        var self = this;
        var key = (row && row !== true) ? row.period_key : (this.f.periodKey || null);
        return api.post('/api/ranks/compute', {
          period_type: (row && row.period_type) || this.snapType,
          metric: (row && row.metric) || this.snapMetric,
          period_key: key, force: true
        }).then(function (d) {
          ElMessage.success('计算完成:' + (d && d.status) + ' ' + ((d && d.rows) || 0) + ' 行');
          self.loadSnaps();
        }).catch(function (e) { ElMessage.error(e.message); });
      },
      computeAll: function () {
        var self = this;
        api.post('/api/ranks/compute-all', {}).then(function (d) {
          ElMessage.success('批量完成:计算 ' + d.computed + ' · 跳过 ' + d.skipped);
          self.loadSnaps();
        }).catch(function (e) { ElMessage.error(e.message); });
      },
      viewSnap: function (row) {
        var self = this;
        api.get('/api/ranks/snapshot', {
          period_type: row.period_type, period_key: row.period_key,
          metric: row.metric, page_size: 100
        }).then(function (d) {
          /* 快照口径映射回新的四维度 */
          self.f.mode = (row.metric === 'total') ? 'total' : row.period_type;
          self.f.periodKey = row.period_key;
          self.page = 1; self.sortProp = null; self.sortOrder = null;
          self.items = d.items || []; self.total = d.total || 0;
          self.pages = d.pages || 0; self.coverage = {};
          self.tab = 'rank';
        }).catch(function (e) { ElMessage.error(e.message); });
      },

      /* ---------------- 白名单 ---------------- */
      loadWl: function () {
        var self = this;
        return api.get('/api/whitelist', { limit: 500 })
          .then(function (d) { self.whitelist = d || []; }).catch(function () {});
      },
      addWl: function () {
        var self = this;
        if (!this.wlNew || this.wlNew.indexOf('/') < 0) {
          ElMessage.warning('请输入 owner/repo'); return;
        }
        api.post('/api/whitelist', { full_name: this.wlNew, list_type: 'major', note: this.wlNote })
          .then(function () {
            ElMessage.success('已新增'); self.wlNew = ''; self.wlNote = ''; self.loadWl();
          }).catch(function (e) { ElMessage.error(e.message); });
      },
      delWl: function () {
        var self = this;
        api.post('/api/whitelist/delete', { ids: this.wlSel.map(function (x) { return x.id; }) })
          .then(function () { ElMessage.success('已删除'); self.wlSel = []; self.loadWl(); })
          .catch(function (e) { ElMessage.error(e.message); });
      },
      toggleWl: function (row, v) {
        var self = this;
        api.post('/api/whitelist/' + row.id + '/toggle?enabled=' + v)
          .then(function () { row.enabled = v; self.loadWl(); })
          .catch(function (e) { ElMessage.error(e.message); });
      }
    },
    watch: {
      tab: function (v) {
        if (v === 'snap') this.loadSnaps();
        if (v === 'wl') this.loadWl();
      }
    },
    mounted: function () {
      this.loadPeriods(); this.loadLangs(); this.load();
    }
  };

  var app = Vue.createApp(App);
  app.use(ElementPlus);
  app.component('radar-topbar', R.Topbar);
  app.mount('#app');
})();
