/* ==========================================================================
   关注提醒页逻辑
   用户 2026-10 定: 页面只保留「关注列表」(图标卡片, 一行 6 个, 按时间倒序);
   已删除「新增关注」与「提醒事件」两个模块 —— 添加关注改在「榜单·筛选」页点「关注」。
   ========================================================================== */
(function () {
  'use strict';
  var R = window.Radar, api = R.api, ElMessage = ElementPlus.ElMessage;

  var App = {
    data: function () {
      return {
        watches: [], err: '', auth: R.auth.state
      };
    },
    methods: {
      ago: R.ago,
      fmtCompact: R.compact,
      openRepo: function (n) { window.location.href = R.repoUrl(n); },
      goRank: function () { window.location.href = 'rank.html'; },
      /* 标签里的仓库名: 拆成 owner/ 与 repo 两个 span(.wc-l), 由 CSS 决定并排还是分两行 */
      tagHtml: function (n) {
        var esc = function (x) {
          return String(x == null ? '' : x).replace(/[&<>"']/g, function (c) {
            return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
          });
        };
        var p = String(n == null ? '' : n).split('/');
        if (p.length < 2) return '<span class="wc-l">' + esc(p[0]) + '</span>';
        return '<span class="wc-l">' + esc(p[0]) + '/</span>'
             + '<span class="wc-l">' + esc(p.slice(1).join('/')) + '</span>';
      },
      /* 悬浮概要: 优先 AI 中文概要, 其次摘录, 最后回落官方简介 */
      summaryOf: function (w) {
        var s = String((w && (w.ai_summary || w.summary)) || '').trim();
        if (s) return s;
        var d = String((w && w.description) || '').trim();
        return d ? ('（暂无中文概要 · 官方简介）' + d) : '暂无中文概要';
      },
      /* 关注列表: **统一读浏览器缓存**(用户 2026-10-23 定) ——
         和大屏关注模块用的是同一份数据(localStorage key ghradar.localWatch),
         管理员与普通用户看到的完全一样, 身份只影响按钮显隐。
         本机只存仓库名 → 用纯查询接口 /api/repos/batch 批量补全语言/star/概要。 */
      load: function () {
        var self = this;
        this.err = '';
        var names = R.localWatch.list();
        if (!names.length) { this.watches = []; return Promise.resolve(); }
        var meta = {};
        return api.post('/api/repos/batch', { names: names })
          .then(function (d) {
            ((d && d.items) || []).forEach(function (r) { meta[r.full_name] = r; });
            self.watches = names.map(function (n) {
              return Object.assign({ full_name: n }, meta[n] || {});
            });
          })
          .catch(function (e) {
            self.err = e.message;
            self.watches = names.map(function (n) { return { full_name: n }; });
          });
      },
      del: function (row) {
        R.localWatch.remove(row.full_name);
        ElMessage.success('已取消关注');
        this.load();
      },
    },
    mounted: function () { this.load(); }
  };

  var app = Vue.createApp(App);
  app.use(ElementPlus);
  app.component('radar-topbar', R.Topbar);
  app.mount('#app');
})();
