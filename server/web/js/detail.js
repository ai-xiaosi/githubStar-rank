/* ==========================================================================
   项目详情页逻辑
   对齐《07 · 前端页面细节》3. 项目详情
   ========================================================================== */
(function () {
  'use strict';
  var R = window.Radar, api = R.api, ElMessage = ElementPlus.ElMessage;

  function param(name) {
    var m = new RegExp('[?&]' + name + '=([^&]*)').exec(location.search);
    return m ? decodeURIComponent(m[1]) : '';
  }

  var App = {
    data: function () {
      return {
        name: '', repo: null, err: '',
        auth: R.auth.state,
        busy: { detail: false, hist: false, ai: false }
      };
    },
    methods: {
      fmt: R.num, dateOnly: R.dateOnly,
      load: function () {
        var self = this;
        this.err = '';
        var raw = this.name.replace(/^https?:\/\/github\.com\//, '').replace(/\/+$/, '');
        this.name = raw;
        if (!raw) { this.err = '缺少 ?repo=owner/name 参数'; return Promise.resolve(); }
        return api.get('/api/repos/' + raw).then(function (d) {
          self.repo = d;
          self.$nextTick(self.drawAll);
        }).catch(function (e) {
          self.err = '加载失败:' + e.message; self.repo = null;
        });
      },
      refreshDetail: function () {
        var self = this;
        this.busy.detail = true;
        api.post('/api/repos/' + this.name + '/refresh?with_readme=true&with_contributors=true')
          .then(function (d) { ElMessage.success('详情已补全'); self.busy.detail = false; return self.load(); })
          .catch(function (e) { ElMessage.error(e.message); self.busy.detail = false; });
      },
      refreshHistory: function () {
        var self = this;
        this.busy.hist = true;
        api.post('/api/repos/' + this.name + '/refresh-history')
          .then(function (d) {
            ElMessage.success('已采集 ' + ((d && d.weekly) || 0) + ' 周 / ' + ((d && d.daily) || 0) + ' 天');
            self.busy.hist = false; return self.load();
          }).catch(function (e) { ElMessage.error(e.message); self.busy.hist = false; });
      },
      genSummary: function () {
        var self = this;
        this.busy.ai = true;
        api.post('/api/ai/tasks/run', {
          task_key: 'repo_ai_summary', ids: [this.repo.id], allow_overwrite: true
        }).then(function (d) {
          ElMessage.success('概要生成完成:成功 ' + ((d && d.processed) || 0));
          self.busy.ai = false; return self.load();
        }).catch(function (e) { ElMessage.error(e.message); self.busy.ai = false; });
      },
      toggleWatch: function () {
        var self = this;
        if (this.repo.watch && this.repo.watch.id) {
          api.del('/api/watch/' + this.repo.watch.id)
            .then(function () { ElMessage.success('已取消关注'); self.load(); })
            .catch(function (e) { ElMessage.error(e.message); });
        } else {
          api.post('/api/watch/add', { full_name: this.name, watch_type: 'any', threshold: 50 })
            .then(function () { ElMessage.success('已关注'); self.load(); })
            .catch(function (e) { ElMessage.error(e.message); });
        }
      },
      pick: function () {
        var n = window.prompt('输入 owner/repo', this.name);
        if (n) { window.location.href = R.repoUrl(n.trim()); }
      },

      /* ------------------------- 图表 ------------------------- */
      drawAll: function () { this.drawWeekly(); this.drawDaily(); },
      drawWeekly: function () {
        var el = document.getElementById('chart-weekly');
        if (!el) return;
        var ch = R.mkChart(el, 'd-weekly');
        var rows = (this.repo.weekly || []).slice().reverse();
        ch.setOption(Object.assign({}, R.baseOption, {
          tooltip: Object.assign({ trigger: 'axis' }, R.baseOption.tooltip),
          legend: { data: ['每周新增', '累计'], textStyle: { color: R.C.txt2, fontSize: 11 },
            right: 10, top: 0 },
          grid: { left: 8, right: 14, top: 30, bottom: 6, containLabel: true },
          xAxis: R.axisX({ data: rows.map(function (w) { return w.week_key || w.week_start; }) }),
          yAxis: [R.axisY(), R.axisY({ splitLine: { show: false } })],
          series: [
            { name: '每周新增', type: 'bar', barMaxWidth: 16,
              data: rows.map(function (w) { return w.weekly_new; }),
              itemStyle: { borderRadius: [4, 4, 0, 0],
                color: R.gradient(R.C.cyan, 'rgba(0,229,255,.08)') } },
            { name: '累计', type: 'line', yAxisIndex: 1, smooth: true,
              data: rows.map(function (w) { return w.cumulative; }),
              lineStyle: { color: R.C.amber, width: 2 }, itemStyle: { color: R.C.amber },
              symbolSize: 4 }
          ]
        }), true);
      },
      drawDaily: function () {
        var el = document.getElementById('chart-daily');
        if (!el) return;
        var ch = R.mkChart(el, 'd-daily');
        var rows = (this.repo.daily || []).slice().reverse();
        ch.setOption(Object.assign({}, R.baseOption, {
          tooltip: Object.assign({ trigger: 'axis' }, R.baseOption.tooltip),
          grid: { left: 8, right: 14, top: 20, bottom: 6, containLabel: true },
          xAxis: R.axisX({ data: rows.map(function (d) { return String(d.stat_date).slice(0, 10); }) }),
          yAxis: R.axisY(),
          series: [{
            type: 'bar', barMaxWidth: 10,
            data: rows.map(function (d) {
              return { value: d.delta_stars,
                itemStyle: { color: (d.delta_stars || 0) >= 0 ? R.C.green : R.C.red } };
            })
          }]
        }), true);
      }
    },
    mounted: function () {
      this.name = param('repo') || 'torvalds/linux';
      this.load();
    }
  };

  var app = Vue.createApp(App);
  app.use(ElementPlus);
  app.component('radar-topbar', R.Topbar);
  app.mount('#app');
})();
