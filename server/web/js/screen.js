/* ==========================================================================
   数据大屏 index.html 逻辑
   对齐《07 · 前端页面细节》1. 数据大屏
   ========================================================================== */
(function () {
  'use strict';
  var R = window.Radar, api = R.api;
  /* 2026-11-11 用户要求：**首页最多展示 5 个荣誉标签**（其余靠悬浮查看）。
     同时保持「绝不换行」：容器 nowrap，万一还是放不下就由 markHonorOverflow()
     打 .cut 做右侧渐隐。 */
  var HONOR_CAP = function () { return 5; };

  var App = {
    data: function () {
      return {
        ov: {}, ranks: [], movers: [], releases: [], events: [],
        langDist: [], licenseDist: [], buckets: [],
        weekly: [], online: true, err: '',
        honorCap: HONOR_CAP(window.innerWidth),
        selectedWeek: null,
        year: null, years: [], zoom: null,
        excludeMajor: false, localWatches: [], watches: [], localMeta: {},
        auth: R.auth.state
      };
    },
    computed: {
      ranksTitle: function () {
        return this.selectedWeek
          ? (weekLabel(this.selectedWeek) + ' 周榜 Top 100')
          : '总榜 Top 100';
      },
      /* 关注卡片: **统一读浏览器缓存**(用户 2026-10-23 定 —— 大屏与关注列表数据完全相同,
         管理员身份只影响按钮/入口显隐, 不影响关注数据来源)。
         结构 {full_name, lang, stars, updated, major, summary}, 按最后更新时间倒序。 */
      watchCards: function () {
        var meta = this.localMeta || {};
        var list = (this.localWatches || []).map(function (n) {
          return Object.assign({ full_name: n }, meta[n] || {});
        });
        return list.map(function (w) {
          var n = w.full_name || '';
          return {
            full_name: n,
            lang: w.lang || '',
            stars: w.stars || 0,
            updated: w.repo_updated_at || w.repo_pushed_at || null,
            major: !!w.is_major,
            summary: String(w.ai_summary || w.summary || '').trim()
          };
        }).sort(function (a, b) {
          var ta = a.updated ? Date.parse(a.updated) : 0;
          var tb = b.updated ? Date.parse(b.updated) : 0;
          if (tb !== ta) return tb - ta;
          return a.full_name.localeCompare(b.full_name);
        });
      },

      completions: function () {
        var o = this.ov, total = o.repos || 0, cov = o.coverage || {};
        return [
          { key: 'detail', label: '详情补全', done: o.detail_done || 0, total: total,
            pct: Math.round((cov.detail || 0) * 100), color: R.C.cyan },
          { key: 'history', label: '历史采集', done: o.history_done || 0, total: total,
            pct: Math.round((cov.history || 0) * 100), color: R.C.purple },
          { key: 'summary', label: 'AI 概要', done: o.summarized || 0, total: total,
            pct: Math.round((cov.summary || 0) * 100), color: R.C.green }
        ];
      }
    },
    methods: {
      fmtNum: R.num,
      fmtCompact: R.compact,
      ago: R.ago,
      pct: function (v) { return Math.round((v || 0) * 100) + '%'; },
      summaryOf: function (r) {
        var s = r.ai_summary || r.summary || r.description || '';
        return s ? s.slice(0, 60) : '暂无概要';
      },
      /* 悬浮浮层完整中文概要(用户 2026-10-29 要求, 与榜单页同口径) */
      tipText: function (r) {
        return (r.ai_summary || r.summary || r.description || '暂无概要').slice(0, 300);
      },
      openRepo: function (n) { window.location.href = R.repoUrl(n); },
      go: function (u) { window.location.href = u; },
      /* 荣誉胶囊（2026-11-11 用户要求：**尽可能全部展示、禁止换行**）
         全部 items 都渲染在同一行，项目名让位收缩；空间实在不够时由 CSS 裁切，绝不换行。 */
      honorTop: function (r) {
        return ((r && r.honor && r.honor.items) || []).slice(0, this.honorCap);
      },
      /* 超出当前屏宽可容纳的条数 → 显示 +N */
      honorOver: function (r) {
        var n = ((r && r.honor && r.honor.items) || []).length;
        return Math.max(0, n - this.honorTop(r).length);
      },
      /* 悬浮明细：一行两个、最多 5 行（= 最多 10 条） */
      honorTip: function (r) {
        return ((r && r.honor && r.honor.items) || []).slice(0, 10);
      },

      loadHealth: function () {
        var self = this;
        return api.get('/api/system/health').then(function (h) {
          self.online = !!(h && h.db && h.db.ok);
        }).catch(function () { self.online = false; });
      },
      loadOverview: function () {
        var self = this;
        return api.get('/api/stats/overview').then(function (d) { self.ov = d || {}; });
      },
      /* 大屏聚合接口(2026-10 用户要求): 一次请求拿回 概览/周趋势/语言/协议/分桶/最新版本/飙升,
         首页由 11 个 GET 降到 ~5 个, 省 HTTP 往返与连接池排队。整份结果走同一份服务端缓存。 */
      loadScreen: function () {
        var self = this;
        var params = { exclude_major: !!this.excludeMajor };
        if (this.year !== null && this.year !== undefined) params.year = this.year;
        return api.get('/api/stats/screen', params).then(function (d) {
          d = d || {};
          self.ov = d.overview || {};
          var wt = d.weekly_trend || {};
          self.weekly = wt.weeks || [];
          self.years = wt.years || self.years;
          if (wt.year !== undefined && wt.year !== null) self.year = wt.year;
          self.langDist = d.lang_distribution || [];
          self.licenseDist = d.license_distribution || [];
          self.buckets = d.star_buckets || [];
          self.releases = d.recent_releases || [];
          self.movers = (d.movers && d.movers.items) || [];
        }).catch(function (e) {
          // 频率限制时静默保留旧数据（页面会自动重试）
          if (e && e.code === 429) return;
          throw e;
        });
      },
      loadRanks: function () {
        var self = this;
        var params = { metric: 'total', page_size: 100, min_stars: 50,
                       exclude_major: !!this.excludeMajor };
        if (this.selectedWeek) {
          // 点了柱子 → 总榜切换成该周的周榜(按该周内新增 star 倒序)
          params.metric = 'gain';
          params.period_type = 'week';
          params.period_key = this.selectedWeek;
          params.sort = 'gain';
          params.order = 'desc';
        }
        return api.get('/api/ranks', params).then(function (d) { self.ranks = (d && d.items) || []; })
          .catch(function (e) {
            // IP 频率限制(同接口 1 次/秒): 快速连点时静默保留旧数据，不当成错误
            if (e && e.code === 429) return;
            throw e;
          });
      },
      clearWeek: function () {
        this.selectedWeek = null;
        return this.loadRanks().then(this.drawWeekly);
      },
      /* 本机关注(普通用户)。localStorage 只有仓库名, 中文概要要去后端批量补一份
         (POST /api/repos/batch 对普通用户开放, 纯查询)。 */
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

      loadLocalWatch: function () {
        var self = this;
        this.localWatches = R.localWatch.list();
        /* 本机关注只存仓库名 → 用纯查询接口 /api/repos/batch 批量补全项目信息
           (该接口对普通用户开放, 管理员/普通用户走同一条路径, 数据完全一致) */
        if (this.localWatches.length) {
          api.post('/api/repos/batch', { names: this.localWatches })
            .then(function (d) {
              var by = {};
              ((d && d.items) || []).forEach(function (r) { by[r.full_name] = r; });
              self.localMeta = by;
            }).catch(function () {});
        } else {
          this.localMeta = {};
        }
      },
      unwatch: function (n) {
        R.localWatch.remove(n);
        this.loadLocalWatch();
      },

      loadMovers: function () {
        var self = this;
        // 近 7 天飙升 = **滚动 7 天**(star_gain_7d)。不能用 metric=gain 的默认「本周」窗口:
        // 窗口是「本周一~今天」, 周一当天只剩 1 天数据, 数字会缩成个位数(用户实测反馈)。
        // 注意: 首屏已由 loadScreen() 一并带回 movers; 这里只用于「过滤知名」切换时的单独重拉。
        return api.get('/api/ranks', { metric: 'gain', period_type: 'rolling7', page_size: 3,
                                       min_stars: 50, exclude_major: !!this.excludeMajor })
          .then(function (d) { self.movers = (d && d.items) || []; })
          .catch(function () { self.movers = []; });
      },
      /* 关注卡片: **统一读浏览器缓存**(用户 2026-10-23 定: 大屏与关注列表数据相同,
         管理员身份只影响按钮显隐)。 */
      loadWatch: function () {
        this.loadLocalWatch();
        return Promise.resolve();
      },

      /* 每周新增柱图: 按年份拉取(默认当前年份, 可在图右上切换 / 选「全部年份」) */
      loadWeekly: function () {
        var self = this;
        var params = { exclude_major: !!this.excludeMajor };
        // ⚠️ year=0 是「全部年份」, 必须用严格判空 —— 写成 if(this.year) 会把 0 当假值丢掉
        if (this.year !== null && this.year !== undefined) params.year = this.year;
        return api.get('/api/stats/weekly-trend', params).then(function (d) {
          self.weekly = (d && d.weeks) || [];
          self.years = (d && d.years) || self.years;
          if (d && d.year !== undefined && d.year !== null) self.year = d.year;
          self.drawWeekly();
        }).catch(function () { self.weekly = []; });
      },

      /* 「过滤知名」单选框: 结果写 localStorage(用户 2026-10 定: 可被浏览器缓存),
         切换后立即重拉聚合数据 / 榜单 / 周柱图。 */
      onMajorFilterChange: function (v) {
        try { window.localStorage.setItem('ghradar.excludeMajor', v ? '1' : '0'); } catch (e) {}
        return this.loadScreen().then(this.loadRanks).then(this.drawAll);
      },

      onYearChange: function () {
        this.selectedWeek = null;                    // 换年份 → 清掉选中的周
        this.zoom = null;                            // 同时重置横轴视窗, 回到默认「停在最新」
        return this.loadWeekly().then(this.loadRanks);
      },

      loadAll: function () {
        var self = this;
        this.err = '';
        // 首屏请求: 聚合接口(1) + 榜单(1) + 健康(1) [+ 关注(仅管理员)] = 3~4 个
        // （2026-11-11 用户要求：删掉额度显示，不再请求 /api/system/rate-limit）
        return Promise.all([
          this.loadHealth(), this.loadScreen(), this.loadRanks()
        ]).then(function () {
          return self.loadWatch();
        }).then(function () {
          self.drawAll();
          self.markHonorOverflow();
        }).catch(function (e) { self.err = '数据加载失败：' + e.message; });
      },

      /* 荣誉块单行裁切：溢出就打 .cut（右侧渐隐），保证「绝不换行」又不出现半个字。
         用户口径：展示不全无所谓，鼠标悬浮能看全部。 */
      markHonorOverflow: function () {
        var self = this;
        this.$nextTick(function () {
          var els = document.querySelectorAll('.rank-row .honor-inline');
          for (var i = 0; i < els.length; i++) {
            var el = els[i];
            if (el.scrollWidth > el.clientWidth + 1) el.classList.add('cut');
            else el.classList.remove('cut');
          }
        });
      },

      /* ------------------------- 图表 ------------------------- */
      drawAll: function () {
        var self = this;
        this.$nextTick(function () {
          self.drawLang(); self.drawLicense(); self.drawWeekly();
          self.drawBucket();
        });
      },
      drawLang: function () {
        var el = document.getElementById('chart-lang');
        if (!el) return;
        var ch = R.mkChart(el, 'lang');
        var dist = this.langDist || [];
        var tot = dist.reduce(function (s, x) { return s + (x.value || 0); }, 0) || 1;
        var pmap = {};
        dist.forEach(function (x) { pmap[x.name] = Math.round((x.value || 0) / tot * 1000) / 10; });
        ch.setOption(Object.assign({}, R.baseOption, {
          tooltip: Object.assign({ trigger: 'item', formatter: '{b}<br/>{c} 个（{d}%）' },
            R.baseOption.tooltip),
          // 用户 2026-10 定: 不要颜色图例, 回到「饼图 + 扇区文字标签」的样式。
          // 用**像素半径**(而非百分比)才能把饼图撑满容器 —— ECharts 饼图 radius 的
          // 百分比是相对 min(宽,高)/2, 容器越高饼图反而越小, 顶部就留出空白。
          legend: { show: false },
          color: R.PALETTE,
          series: [{
            type: 'pie', roseType: 'radius', radius: [40, 74], center: ['50%', '50%'],
            itemStyle: { borderColor: 'rgba(7,11,22,.85)', borderWidth: 1 },
            label: {
              show: true, color: R.C.txt2, fontSize: 10, lineHeight: 13,
              formatter: function (p) { return p.name + '\n' + p.percent + '%'; }
            },
            labelLine: { show: true, length: 5, length2: 8,
              lineStyle: { color: 'rgba(148,163,184,.3)' } },
            labelLayout: { hideOverlap: true, moveOverlap: 'shiftY' },
            data: dist.map(function (x) { return { name: x.name, value: x.value }; })
          }]
        }), true);
      },
      drawLicense: function () {
        var el = document.getElementById('chart-license');
        if (!el) return;
        var ch = R.mkChart(el, 'license');
        var dist = this.licenseDist || [];
        var tot = dist.reduce(function (s, x) { return s + (x.value || 0); }, 0) || 1;
        var pmap = {};
        dist.forEach(function (x) { pmap[x.name] = Math.round((x.value || 0) / tot * 1000) / 10; });
        ch.setOption(Object.assign({}, R.baseOption, {
          tooltip: Object.assign({ trigger: 'item', formatter: '{b}<br/>{c} 个（{d}%）' },
            R.baseOption.tooltip),
          // 同 drawLang: 去掉颜色图例, 像素半径撑满, 消除顶部空白
          legend: { show: false },
          color: R.PALETTE,
          series: [{
            type: 'pie', radius: [40, 74], center: ['50%', '50%'],
            itemStyle: { borderColor: 'rgba(7,11,22,.85)', borderWidth: 1 },
            label: {
              show: true, color: R.C.txt2, fontSize: 10, lineHeight: 13,
              formatter: function (p) { return p.name + '\n' + p.percent + '%'; }
            },
            labelLine: { show: true, length: 5, length2: 8,
              lineStyle: { color: 'rgba(148,163,184,.3)' } },
            labelLayout: { hideOverlap: true, moveOverlap: 'shiftY' },
            data: dist.map(function (x) { return { name: x.name, value: x.value }; })
          }]
        }), true);
      },
      /* 周起始日 → 该周的日期区间(不带年份, 如 10-19到10-23)。
         用户 2026-10-23 要求: 柱状图悬浮提示里在「周」下面补一行日期区间。
         注意: 未走完的当周只到「今天」(示例 10-19到10-23 就是周一~周五), 不显示未来日期。 */
      weekRange: function (ws) {
        var m = String(ws || '').slice(0, 10).match(/^(\d{4})-(\d{2})-(\d{2})$/);
        if (!m) return '';
        var s = new Date(+m[1], +m[2] - 1, +m[3]);
        var e = new Date(s.getFullYear(), s.getMonth(), s.getDate() + 6);
        var n = new Date();
        var today = new Date(n.getFullYear(), n.getMonth(), n.getDate());
        if (e > today) e = today;                       // 当周截到今天
        if (s > today) return '';
        var f = function (d) {
          var mm = d.getMonth() + 1, dd = d.getDate();
          return (mm < 10 ? '0' : '') + mm + '-' + (dd < 10 ? '0' : '') + dd;
        };
        return f(s) + '到' + f(e);
      },
      drawWeekly: function () {
        var el = document.getElementById('chart-week');
        if (!el) return;
        var ch = R.mkChart(el, 'week');
        var self = this;
        var weeks = this.weekly.map(function (w) { return weekLabel(w.week_key); });
        var gains = this.weekly.map(function (w) { return w.gain; });
        // 周标签防重叠: 不旋转 + 自动抽稀; 周数 > WIN 时给横轴加 dataZoom(可拖拽),
        // 默认视窗停在最新 WIN 周(用户 2026-10 要求)。
        // 用户 2026-10 定: 默认展示全部横轴(不裁到最新 N 周), 标签靠 interval:'auto' 自动抽稀;
        // dataZoom 仍保留, 拖拽/缩放后记住视窗。
        var WIN = 14;
        var n = weeks.length;
        var needZoom = n > WIN;
        var z0 = this.zoom || {};
        var zStart = (typeof z0.start === 'number') ? z0.start : 0;
        var zEnd = (typeof z0.end === 'number') ? z0.end : 100;
        ch.setOption(Object.assign({}, R.baseOption, {
          tooltip: Object.assign({
            trigger: 'axis', axisPointer: { type: 'shadow' },
            formatter: function (ps) {
              var p = (ps && ps[0]) || {};
              var w = self.weekly[p.dataIndex] || {};
              /* 「周」下面补一行日期区间(不带年份, 如 10-19到10-23) —— 用户 2026-10-23 要求 */
              var range = self.weekRange(w.week_start);
              var head = '<b>' + (p.axisValue || '') + '</b>' + (range ? '<br/>' + range : '');
              if (w.filled) {
                return head + '<br/>'
                  + '<span style="opacity:.65">该周源数据缺失（无采集记录）</span>';
              }
              return head + '<br/>'
                + '新增 star：' + R.num(w.gain || 0) + '<br/>'
                + '涉及仓库：' + R.num(w.repos || 0) + ' 个<br/>'
                + '<span style="opacity:.65">点击柱子只看该周榜单</span>';
            }
          }, R.baseOption.tooltip),
          grid: { left: 10, right: 18, top: 34, bottom: needZoom ? 54 : 30, containLabel: true },
          xAxis: R.axisX({ data: weeks,
            axisLabel: { color: R.C.txt2, fontSize: 10, rotate: 0,
              interval: 'auto', hideOverlap: true } }),
          dataZoom: needZoom ? [
            { type: 'inside', start: zStart, end: zEnd,
              zoomOnMouseWheel: true, moveOnMouseMove: true, moveOnMouseWheel: false },
            { type: 'slider', height: 16, bottom: 8, start: zStart, end: zEnd,
              borderColor: 'rgba(84,142,255,.25)', fillerColor: 'rgba(0,229,255,.12)',
              backgroundColor: 'rgba(8,14,30,.5)',
              handleStyle: { color: '#00e5ff', borderColor: '#00e5ff' },
              moveHandleStyle: { color: 'rgba(0,229,255,.5)' },
              textStyle: { color: R.C.txt2, fontSize: 10 },
              labelFormatter: function (v) { return weeks[v] || ''; } }
          ] : [],
          yAxis: R.axisY({ axisLabel: { color: R.C.txt2, fontSize: 11,
            formatter: function (v) { return v >= 10000 ? (v / 10000) + '万' : v; } } }),
          series: [{
            type: 'bar', data: gains, barMaxWidth: 30,
            label: {
              show: true, position: 'top', color: R.C.txt2, fontSize: 10,
              formatter: function (p) {
                var w = self.weekly[p.dataIndex] || {};
                if (w.filled) return '';
                var v = p.value || 0;
                return v >= 10000 ? (v / 10000).toFixed(1) + '万' : String(v);
              }
            },
            itemStyle: {
              borderRadius: [4, 4, 0, 0],
              color: function (p) {
                var w = self.weekly[p.dataIndex] || {};
                if (self.selectedWeek && weeks[p.dataIndex] === weekLabel(self.selectedWeek))
                  return R.gradient(R.C.amber, 'rgba(255,184,77,.55)');
                if (w.filled) return 'rgba(124,144,180,.35)';
                return R.gradient(R.C.cyan, 'rgba(0,120,190,.85)');
              }
            },
            emphasis: { itemStyle: { color: R.C.amber } }
          }]
        }), true);
        // 记住用户拖拽的横轴视窗, 重绘(选柱子/自动刷新)时不跳回默认
        ch.off('dataZoom');
        ch.on('dataZoom', function () {
          var dz = (ch.getOption().dataZoom || [])[0] || {};
          if (typeof dz.start === 'number') self.zoom = { start: dz.start, end: dz.end };
        });
        ch.off('click');
        ch.on('click', function (p) {
          var w = self.weekly[p.dataIndex];
          if (!w) return;
          self.selectedWeek = (self.selectedWeek && self.selectedWeek === w.week_key)
            ? null : w.week_key;
          self.loadRanks().then(function () { self.drawWeekly(); });
        });
      },
      drawBucket: function () {
        var el = document.getElementById('chart-bucket');
        if (!el) return;
        var ch = R.mkChart(el, 'bucket');
        ch.setOption(Object.assign({}, R.baseOption, {
          tooltip: Object.assign({ trigger: 'axis' }, R.baseOption.tooltip),
          grid: { left: 22, right: 30, top: 18, bottom: 8, containLabel: true },
          // 7 个桶必须全部显示标签: 默认 interval:'auto' 在 332px 里只抽稀出 4 个,
          // 看起来像「少了几个桶」(用户反馈渲染不对)。
          xAxis: R.axisX({ data: this.buckets.map(function (b) { return b.name; }),
            axisLabel: { color: R.C.txt2, fontSize: 9, interval: 0, hideOverlap: false } }),
          // star 体量是典型长尾: <1k 桶 4.7 万, 其余桶只有几百~一千。线性轴下小桶
          // 全被压成贴地的一条线(用户反馈「渲染不对」), 必须用**对数轴**才能看清。
          yAxis: R.axisY({ type: 'log', logBase: 10,
            axisLabel: { color: R.C.txt2, fontSize: 10,
              formatter: function (v) { return v >= 10000 ? (v / 10000) + '万' : v; } } }),
          series: [{
            type: 'bar', barMaxWidth: 16,
            data: this.buckets.map(function (b) { return b.value; }),
            itemStyle: { borderRadius: [4, 4, 0, 0],
              color: R.gradient(R.C.purple, 'rgba(160,107,255,.12)') }
          }]
        }), true);
      }
    },
    mounted: function () {
      var self = this;
      /* 读回上次的「过滤知名」选择(浏览器缓存) */
      try {
        if (window.localStorage.getItem('ghradar.excludeMajor') === '1') this.excludeMajor = true;
      } catch (e) {}
      /* ⚠️ 必须先等鉴权就绪再加载数据: loadDists 里按 auth.isAdmin 决定拉「后台关注列表」
         还是「本机关注」, 若鉴权未回来就请求, 管理员会走成普通用户分支 → 卡片空。 */
      var boot = R.auth.state.ready ? Promise.resolve() : R.auth.load();
      boot.catch(function () {}).then(function () { self.loadAll(); });
      /* 视口变化时重算荣誉可展示条数（用户要求：尽可能全部展示、禁止换行） */
      window.addEventListener('resize', function () {
        var cap = HONOR_CAP(window.innerWidth);
        if (cap !== self.honorCap) self.honorCap = cap;
        self.markHonorOverflow();
      });
      /* 2026-11-11 用户要求：删除 90 秒自动刷新定时器（数据由服务端每小时预热）。 */
    }
  };

  function weekLabel(k) {
    if (!k) return '';
    var m = String(k).match(/^(\d{4})-W(\d+)$/);
    return m ? (m[1].slice(2) + '-' + m[2] + '周') : k;
  }

  var app = Vue.createApp(App);
  app.use(ElementPlus);
  app.component('radar-topbar', R.Topbar);
  app.mount('#app');
})();
