/* ==========================================================================
   GitHub 飙升雷达 · 公共库 window.Radar
   对齐《07 · 前端页面细节》附:公共库 app-common.js
   ========================================================================== */
(function (w) {
  'use strict';

  var BASE = '';

  /* ---------------------------- 调试模式（便于开发） ----------------------------
     开启方式：URL 加 ?debug=1  或  localStorage.setItem('ghradar.debug','1')
     作用：右下角浮层显示每个 API 请求的 X-Cache（HIT/MISS/BYPASS）、TTL、命中的开关状态；
           同时把明细打到 console.table。生产可一直关着（零开销）。 */
  var DEBUG = false;
  try {
    DEBUG = /[?&]debug=1\b/.test(window.location.search) ||
            window.localStorage.getItem('ghradar.debug') === '1';
  } catch (e) { /* 隐私模式忽略 */ }
  var DEBUG_STATE = { hit: 0, miss: 0, bypass: 0, other: 0, log: [] };

  function _debugPanelRefresh() {
    if (!DEBUG) return;
    var el = document.getElementById('ghradar-debug');
    if (!el) {
      el = document.createElement('div');
      el.id = 'ghradar-debug';
      el.style.cssText = 'position:fixed;right:10px;bottom:10px;z-index:9999;' +
        'max-width:460px;max-height:40vh;overflow:auto;background:rgba(8,14,30,.94);' +
        'border:1px solid rgba(84,142,255,.35);border-radius:10px;padding:8px 10px;' +
        'font:11px/1.5 ui-monospace,Menlo,Consolas,monospace;color:#9fb0d6;';
      document.body.appendChild(el);
    }
    var rows = DEBUG_STATE.log.slice(-12).map(function (r) {
      var c = r.cache || '-';
      var color = c === 'HIT' ? '#35e08a' : (c === 'MISS' ? '#ffb84d' : (c === 'BYPASS' ? '#ff5d73' : '#6b7ba3'));
      return '<div><span style="color:' + color + ';font-weight:700">' + c.padEnd(6) + '</span> ' +
        '<span style="color:#6b7ba3">' + (r.ttl != null ? r.ttl + 's' : '') + '</span> ' +
        esc(r.url) + '</div>';
    }).join('');
    el.innerHTML =
      '<div style="color:#00e5ff;font-weight:700;margin-bottom:4px">调试面板 · X-Cache</div>' +
      '<div>命中 <b style="color:#35e08a">' + DEBUG_STATE.hit + '</b> / 未命中 <b style="color:#ffb84d">' +
      DEBUG_STATE.miss + '</b> / 直通 <b style="color:#ff5d73">' + DEBUG_STATE.bypass + '</b></div>' +
      '<div style="margin-top:6px;border-top:1px solid rgba(84,142,255,.2);padding-top:6px">' + rows + '</div>';
  }

  function _debugTrack(url, resp) {
    if (!DEBUG) return;
    var cache = resp.headers.get('X-Cache');
    var ttl = resp.headers.get('X-Cache-TTL');
    var flags = resp.headers.get('X-Debug-Flags');
    if (cache === 'HIT') DEBUG_STATE.hit++;
    else if (cache === 'MISS') DEBUG_STATE.miss++;
    else if (cache === 'BYPASS') DEBUG_STATE.bypass++;
    else DEBUG_STATE.other++;
    DEBUG_STATE.log.push({ url: url, cache: cache, ttl: ttl, flags: flags, status: resp.status });
    _debugPanelRefresh();
  }

  /* 打印当前生效的调试开关到控制台（配合 GET /api/system/debug/status） */
  function debugStatus() {
    return api.get('/api/system/debug/status').then(function (d) {
      /* eslint-disable no-console */
      console.groupCollapsed('[ghradar] 调试开关 / 缓存状态');
      console.log('flags', d && d.flags);
      console.table && console.table(d && d.cache);
      console.log('ttl', d && d.ttl, 'rate_limit', d && d.rate_limit);
      console.groupEnd();
      return d;
    });
  }

  function qs(params) {
    if (!params) return '';
    var parts = [];
    Object.keys(params).forEach(function (k) {
      var v = params[k];
      if (v === undefined || v === null || v === '') return;
      parts.push(encodeURIComponent(k) + '=' + encodeURIComponent(v));
    });
    return parts.length ? ('?' + parts.join('&')) : '';
  }

  function req(promise, url) {
    return promise.then(function (r) {
      _debugTrack(url || '', r);          // 调试面板/控制台：记录 X-Cache
      return r.json();
    }).then(function (body) {
      if (!body || typeof body !== 'object') throw new Error('响应格式错误');
      if (body.code !== 0) {
        // 带上 code，便于调用方区分「频率限制(429)」等可静默降级的情况
        var err = new Error(body.msg || '接口返回失败');
        err.code = body.code;
        throw err;
      }
      return body.data;
    });
  }

  var api = {
    get: function (path, params) {
      var url = BASE + path + qs(params);
      return req(fetch(url, { credentials: 'same-origin' }), url);
    },
    post: function (path, body) {
      return req(fetch(BASE + path, {
        method: 'POST', credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body || {})
      }), path);
    },
    put: function (path, body) {
      return req(fetch(BASE + path, {
        method: 'PUT', credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body || {})
      }), path);
    },
    del: function (path) {
      return req(fetch(BASE + path, { method: 'DELETE', credentials: 'same-origin' }), path);
    },
    raw: function (path, init) { return fetch(BASE + path, init); }
  };

  /* ---------------------------- 格式化 ---------------------------- */
  function num(v, plus) {
    var n = Number(v || 0);
    var s = n.toLocaleString('en-US');
    return (plus && n > 0) ? ('+' + s) : s;
  }

  function compact(v) {
    var n = Number(v || 0);
    var sign = n < 0 ? '-' : '';
    n = Math.abs(n);
    if (n >= 1e8) return sign + (n / 1e8).toFixed(2) + ' 亿';
    if (n >= 1e4) return sign + (n / 1e4).toFixed(1) + ' 万';
    return sign + n.toLocaleString('en-US');
  }

  function dateOnly(v) {
    if (!v) return '—';
    return String(v).slice(0, 10);
  }

  function dtShort(v) {
    if (!v) return '—';
    return String(v).slice(0, 16).replace('T', ' ');
  }

  function ago(v) {
    if (!v) return '—';
    var t = new Date(v).getTime();
    if (isNaN(t)) return '—';
    var s = Math.floor((Date.now() - t) / 1000);
    if (s < 60) return s + ' 秒前';
    if (s < 3600) return Math.floor(s / 60) + ' 分钟前';
    if (s < 86400) return Math.floor(s / 3600) + ' 小时前';
    if (s < 2592000) return Math.floor(s / 86400) + ' 天前';
    return dateOnly(v);
  }

  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  function repoUrl(name) {
    return 'detail.html?repo=' + encodeURIComponent(name || '');
  }

  function tip(name, summary, desc, extra) {
    var body = summary || desc;
    var html = '<div style="max-width:380px;line-height:1.7">';
    html += '<div style="font-weight:700;color:#00e5ff;margin-bottom:4px">' + esc(name) + '</div>';
    html += body
      ? '<div style="color:#9fb0d6">' + esc(body) + '</div>'
      : '<div style="color:#6b7ba3">暂无概要（可用模型扫描生成）</div>';
    if (extra) html += '<div style="color:#6b7ba3;margin-top:6px">' + esc(extra) + '</div>';
    html += '</div>';
    return html;
  }

  /* ---------------------------- 颜色 / 图表 ---------------------------- */
  var C = {
    cyan: '#00e5ff', amber: '#ffb84d', purple: '#a06bff', green: '#35e08a',
    red: '#ff5d73', txt: '#e8eefc', txt2: '#9fb0d6', muted: '#6b7ba3',
    line: 'rgba(84,142,255,.20)', panel: 'rgba(16,26,48,.72)'
  };
  var PALETTE = ['#00e5ff', '#ffb84d', '#a06bff', '#35e08a', '#4d8dff', '#ff7ac6',
    '#5ee7d0', '#ffd166', '#8ab4ff', '#c792ea', '#7fdbff', '#ffab91'];

  var baseOption = {
    backgroundColor: 'transparent',
    animationDuration: 600,
    grid: { left: 8, right: 14, top: 24, bottom: 6, containLabel: true },
    tooltip: {
      backgroundColor: 'rgba(8,14,30,.95)',
      borderColor: 'rgba(84,142,255,.35)',
      borderWidth: 1,
      textStyle: { color: C.txt, fontSize: 12 }
    }
  };

  function axisX(o) {
    return Object.assign({
      type: 'category',
      axisLine: { lineStyle: { color: 'rgba(84,142,255,.28)' } },
      axisTick: { show: false },
      axisLabel: { color: C.txt2, fontSize: 11 }
    }, o || {});
  }

  function axisY(o) {
    return Object.assign({
      type: 'value',
      splitLine: { lineStyle: { color: 'rgba(84,142,255,.10)' } },
      axisLabel: { color: C.txt2, fontSize: 11 }
    }, o || {});
  }

  function gradient(from, to) {
    return new echarts.graphic.LinearGradient(0, 0, 0, 1, [
      { offset: 0, color: from }, { offset: 1, color: to }
    ]);
  }

  var _charts = {};
  function mkChart(el, key) {
    if (!el) return null;
    var id = key || el.id || Math.random().toString(36).slice(2);
    var inst = echarts.getInstanceByDom(el) || echarts.init(el, null, { renderer: 'canvas' });
    _charts[id] = inst;
    // 容器为 flex 自适应高度时,首次 init 可能拿到 0 尺寸,下一帧补一次重算
    if (!inst.getWidth() || !inst.getHeight()) {
      requestAnimationFrame(function () { try { inst.resize(); } catch (e) { /* ignore */ } });
    }
    return inst;
  }

  function onResize() {
    Object.keys(_charts).forEach(function (k) {
      try { _charts[k].resize(); } catch (e) { /* ignore */ }
    });
  }
  w.addEventListener('resize', onResize);

  /* ---------------------------- 鉴权(角色: 普通用户 / 管理员) ---------------------------- */
  // 未登录 = 普通用户(guest), 只读浏览;
  // 登录成功 = 管理员(admin), 才能看到并点击「加入知名 / 任务 / 供应商显示与设置」等敏感功能。
  // 后端已用中间件对所有非 GET 的 /api 请求强制校验, 前端隐藏只是体验层。
  // ⛔ 不保存账密/账号: 前端只持角色, 账号在任何页面渲染都是禁止的。
  var AUTH = Vue.reactive({ ready: false, role: 'guest', isAdmin: false });

  function applyAuth(d) {
    d = d || {};
    AUTH.role = d.role || 'guest';
    AUTH.isAdmin = !!d.is_admin;
    AUTH.ready = true;
  }
  function authLoad() {
    return api.get('/api/auth/me').then(applyAuth).catch(function () { applyAuth(null); });
  }
  function authLogin(username, password) {
    return api.post('/api/auth/login', { username: username, password: password })
      .then(function (d) { applyAuth(d); return d; });
  }
  function authLogout() {
    return api.post('/api/auth/logout').then(function (d) { applyAuth(d); return d; });
  }

  /* ---------------------------- 公共顶栏组件 ---------------------------- */
  var NAV = [
    { key: 'screen', text: '数据大屏', href: 'index.html' },
    { key: 'rank', text: '榜单·筛选', href: 'rank.html' },
    // 仅管理员可见的入口（2026-10 用户要求：非管理员连 tab/导航都不该看到）
    { key: 'ai', text: '模型与任务', href: 'ai.html', adminOnly: true },
    { key: 'watch', text: '关注提醒', href: 'watch.html' },
    { key: 'system', text: '采集与调度', href: 'system.html', adminOnly: true }
  ];

  /* 推荐导航站（2026-11-11 用户要求）：
     放到顶栏**最左侧**（「GITHUB 飙升雷达」图标/标题的左边），点击新开标签页。
     原来它混在导航里，现在独立成位 —— 所以 NAV 里不再保留该项。 */
  var REC_SITE = { text: '推荐导航站', href: 'https://www.ldquanyi.cn' };

  var Topbar = {
    name: 'radar-topbar',
    props: { active: { type: String, default: '' } },
    template: [
      '<div class="topbar">',
      /* 顶栏最左侧：推荐导航站（2026-11-11 用户要求，放在 brand 左边，新开标签页） */
      '  <a class="nav-home" :href="recSite.href" target="_blank" rel="noopener noreferrer"',
      '     :title="recSite.text" data-rec="1">{{ recSite.text }}<span class="nav-home-arrow">↗</span></a>',
      '  <div class="brand"><i>GITHUB</i> 飙升雷达',
      '    <span class="brand-note">默认：star ≥ 50 且 3 年内有更新</span>',
      '  </div>',
      '  <nav class="nav">',
      '    <a v-for="n in visibleNav" :key="n.key" :href="n.href" :class="{on: n.key===active}"',
      '       :target="n.external ? \'_blank\' : null" :rel="n.external ? \'noopener noreferrer\' : null">{{ n.text }}</a>',
      '  </nav>',
      '  <div class="meta">',
      '    <span v-if="tokenMissing" class="token-warn" :title="tokenTip">',
      '      <i class="ico">!</i><span class="t-long">未配置 GitHub Token</span>',
      '      <span class="t-short">未配置 Token</span></span>',
      '    <slot name="meta">',
      '      <span class="dot" :class="dotClass"></span>{{ statusText }}',
      '    </slot>',
      '  </div>',
      '  <div class="auth-box">',
      '    <template v-if="auth.isAdmin">',
      '      <span class="role-pill">管理员</span>',
      '      <span class="auth-stack">',
      '        <button type="button" class="auth-btn mini" :class="{warn: credIsDefault}"',
      '                :title="credIsDefault ? \'当前仍是默认账密 github/github，建议修改\' : \'修改管理员账密\'"',
      '                @click="openPwd">改账密</button>',
      '        <button type="button" class="auth-btn mini" @click="onLogout">退出</button>',
      '        <button type="button" class="auth-btn mini" :disabled="clearingCache" @click="onClearCache">',
      '          {{ clearingCache ? "清理中…" : "清理缓存" }}</button>',
      '      </span>',
      '    </template>',
      '    <button v-else type="button" class="auth-btn primary" @click="openLogin">管理员登录</button>',
      '  </div>',
      /* 顶栏最右侧: GitHub 仓库跳转(用户 2026-10-29 要求), 新开标签页 */
      '  <a class="gh-link" href="https://github.com/ai-xiaosi/githubStar-rank"',
      '     target="_blank" rel="noopener noreferrer" title="GitHub 仓库">',
      '    <svg viewBox="0 0 16 16" width="18" height="18" aria-hidden="true"><path fill="currentColor" d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.48-1.14.1-.18.55-.94.94-1.14.49-.24 1.05-.24 1.6-.24.19 0 .64.07 1.06.37-.55-.49-.94-1.14-.94-1.6 0-.63.64-1.06 1.22-1.06.49 0 .94.07 1.42.37-.19.49-.55.94-1.06 1.14.55.49.94 1.06 1.06 1.6 0 .37-.07.82-.07 1.14 0 .19.07.44.07.55 0 .19.14.44.55.38C13.71 14.53 16 11.54 16 8c0-4.42-3.58-8-8-8z"/></svg>',
      '    <span class="gh-text">GitHub</span>',
      '  </a>',
      /* 弹窗用 teleport 挂到 body: .topbar 有 backdrop-filter, 会让内部 position:fixed
         相对顶栏定位(而不是视口) → 弹窗会被挤在顶栏里。挂 body 后才是真正的页面正中。 */
      '  <teleport to="body">',
      '  <div v-if="loginOpen" class="auth-mask" @mousedown.self="maskDown=true" @mouseup.self="maskClose(\'loginOpen\')">',
      '    <div class="auth-dialog">',
      '      <h4>管理员登录</h4>',
      '      <p class="auth-hint">普通用户可直接浏览，无需登录；登录后才显示「加入知名、任务、供应商设置」等敏感功能。</p>',
      '      <input class="auth-input" v-model="form.username" placeholder="账号"',
      '             autocomplete="username" @keyup.enter="submit">',
      '      <input class="auth-input" v-model="form.password" type="password" placeholder="密码"',
      '             autocomplete="current-password" @keyup.enter="submit">',
      '      <div class="auth-err" v-if="errMsg">{{ errMsg }}</div>',
      '      <p class="auth-hint">默认账密均为 <b>github</b>，登录后可在右上角「改账密」修改。</p>',
      '      <div class="auth-actions">',
      '        <button type="button" class="auth-btn" @click="loginOpen=false">取消</button>',
      '        <button type="button" class="auth-btn primary" :disabled="busy" @click="submit">',
      '          {{ busy ? "登录中…" : "登录" }}</button>',
      '      </div>',
      '    </div>',
      '  </div>',
      '  </teleport>',
      '  <teleport to="body">',
      '  <div v-if="pwdOpen" class="auth-mask" @mousedown.self="maskDown=true" @mouseup.self="maskClose(\'pwdOpen\')">',
      '    <div class="auth-dialog">',
      '      <h4>修改管理员账密</h4>',
      '      <p class="auth-hint" v-if="credIsDefault">⚠ 当前仍是<b>默认账密 github / github</b>，建议立刻改成你自己的。</p>',
      '      <p class="auth-hint">改完立即生效并保存在数据库里，不需要改启动命令或重启。</p>',
      '      <input class="auth-input" v-model="pwdForm.username" placeholder="新账号（至少 2 位）"',
      '             autocomplete="username">',
      '      <input class="auth-input" v-model="pwdForm.password" type="password"',
      '             placeholder="新密码（至少 4 位）" autocomplete="new-password">',
      '      <input class="auth-input" v-model="pwdForm.password2" type="password"',
      '             placeholder="再输一次新密码" autocomplete="new-password" @keyup.enter="submitPwd">',
      '      <div class="auth-err" v-if="pwdErr">{{ pwdErr }}</div>',
      '      <div class="auth-actions">',
      '        <button type="button" class="auth-btn" @click="pwdOpen=false">取消</button>',
      '        <button type="button" class="auth-btn primary" :disabled="pwdBusy" @click="submitPwd">',
      '          {{ pwdBusy ? "保存中…" : "保存" }}</button>',
      '      </div>',
      '    </div>',
      '  </div>',
      '  </teleport>',
      '</div>'
    ].join(''),
    data: function () {
      return {
        nav: NAV, online: true, auth: AUTH, recSite: REC_SITE,
        /* token_configured 默认 true(避免首帧闪一下警告); 由 /api/system/health 校正。
           没配 token 时: 服务/页面/库里的数据照常展示, 只是同步类任务不执行。 */
        tokenConfigured: true,
        loginOpen: false, form: { username: '', password: '' }, errMsg: '', busy: false,
        maskDown: false,   /* 遮罩按下标志: 按下+松开都在遮罩才算「点遮罩关闭」(修复: 框内选中文字拖出框外松手误关, click target=共同祖先) */
        clearingCache: false,
        /* 管理员账密: 页面可改(存库, 不依赖启动命令)。只存布尔状态, 不存账密明文。 */
        pwdOpen: false, pwdForm: { username: '', password: '', password2: '' },
        pwdErr: '', pwdBusy: false, credIsDefault: false
      };
    },
    computed: {
      dotClass: function () { return this.online ? '' : 'err'; },
      statusText: function () { return this.online ? '服务在线' : '服务离线'; },
      tokenMissing: function () { return this.tokenConfigured === false; },
      tokenTip: function () {
        return '未配置 GH_GITHUB_TOKEN：页面与数据库里已有的数据照常展示，'
          + '采集 / star 历史同步 / 缺口补全等同步任务会直接跳过。\n'
          + '配置方法：在项目根 .env 里填 GH_GITHUB_TOKEN=你的 GitHub PAT，'
          + '然后重建 api 容器（docker compose rm -sf api && docker compose create api && docker compose start api）。';
      },
      /* 导航按角色过滤：adminOnly 的项（模型与任务 / 采集与调度）非管理员不渲染 */
      visibleNav: function () {
        var isAdmin = this.auth.isAdmin;
        return this.nav.filter(function (n) { return !n.adminOnly || isAdmin; });
      }
    },
    methods: {
      maskClose: function (k) {
        /* 只有鼠标在该遮罩上按下并松开才关闭 —— 弹窗内输入/选中/复制拖到框外松手不再误关 */
        if (this.maskDown) { this[k] = false; }
        this.maskDown = false;
      },
      openLogin: function () {
        this.errMsg = ''; this.form.username = ''; this.form.password = ''; this.loginOpen = true;
      },
      submit: function () {
        var self = this;
        if (this.busy) return;
        this.busy = true; this.errMsg = '';
        authLogin(this.form.username, this.form.password).then(function () {
          self.busy = false; self.loginOpen = false;
          self.form.username = ''; self.form.password = '';
          ElementPlus.ElMessage.success('已登录管理员');
          /* 登录后查一次账密状态: 仍是默认 github/github 就提示修改(用户 2026-10 要求) */
          self.loadCred().then(function () {
            if (self.credIsDefault) {
              ElementPlus.ElMessage.warning('当前仍是默认账密 github / github，建议立刻修改');
              self.openPwd();
            }
          });
        }).catch(function (e) {
          self.busy = false; self.errMsg = (e && e.message) || '登录失败';
        });
      },
      /* 账密状态(只回布尔, 不含账密) */
      loadCred: function () {
        var self = this;
        if (!this.auth.isAdmin) { this.credIsDefault = false; return Promise.resolve(); }
        return api.get('/api/auth/credentials').then(function (d) {
          self.credIsDefault = !!(d && d.is_default);
        }).catch(function () { self.credIsDefault = false; });
      },
      /* 页面加载/登录后检查: 仍是默认 github/github 就提示一次(同标签页只提示一次,
         不反复打扰), 顶栏「改账密」按钮同时高亮常驻提醒。 */
      checkDefaultCred: function () {
        var self = this;
        return this.loadCred().then(function () {
          if (!self.credIsDefault) return;
          var KEY = 'ghradar.credWarned';
          try { if (sessionStorage.getItem(KEY)) return; sessionStorage.setItem(KEY, '1'); }
          catch (e) { /* 隐私模式忽略 */ }
          ElementPlus.ElMessage.warning('当前仍是默认账密 github / github，建议点右上角「改账密」修改');
        });
      },
      openPwd: function () {
        this.pwdErr = '';
        this.pwdForm = { username: '', password: '', password2: '' };
        this.pwdOpen = true;
      },
      submitPwd: function () {
        var self = this;
        if (this.pwdBusy) return;
        var u = (this.pwdForm.username || '').trim();
        var p = this.pwdForm.password || '';
        if (u.length < 2) { this.pwdErr = '账号至少 2 个字符'; return; }
        if (p.length < 4) { this.pwdErr = '密码至少 4 个字符'; return; }
        if (p !== this.pwdForm.password2) { this.pwdErr = '两次输入的密码不一致'; return; }
        this.pwdBusy = true; this.pwdErr = '';
        api.post('/api/auth/credentials', { username: u, password: p }).then(function (d) {
          self.pwdBusy = false; self.pwdOpen = false;
          self.credIsDefault = !!(d && d.is_default);
          self.pwdForm = { username: '', password: '', password2: '' };
          ElementPlus.ElMessage.success('账密已更新，下次用新账号密码登录');
        }).catch(function (e) {
          self.pwdBusy = false; self.pwdErr = (e && e.message) || '保存失败';
        });
      },
      onLogout: function () {
        authLogout().then(function () { ElementPlus.ElMessage.success('已退出登录'); });
      },
      /* 管理员手动清理页面查询缓存(2026-10 用户要求: 按钮放在「退出」下方)。
         数据采集/榜单计算等任务结束会自动清一次, 这个按钮用于「立刻看到最新数据」。 */
      onClearCache: function () {
        var self = this;
        if (this.clearingCache) return;
        this.clearingCache = true;
        api.post('/api/system/cache/invalidate').then(function (d) {
          self.clearingCache = false;
          ElementPlus.ElMessage.success('已清理 ' + ((d && d.cleared) || 0) + ' 项缓存');
          if (typeof self.$emit === 'function') self.$emit('cache-cleared');
        }).catch(function (e) {
          self.clearingCache = false;
          ElementPlus.ElMessage.error((e && e.message) || '清理失败');
        });
      }
    },
    watch: {
      /* 登录/退出/刷新都要刷新账密状态(是否仍是默认 github) */
      'auth.isAdmin': function (v) {
        if (v) this.loadCred(); else this.credIsDefault = false;
      }
    },
    mounted: function () {
      var self = this;
      api.get('/api/system/health').then(function (d) {
        self.online = !!(d && d.db && d.db.ok);
        /* 只回布尔值, 不回传 token 本身 */
        if (d && typeof d.token_configured === 'boolean') self.tokenConfigured = d.token_configured;
      }).catch(function () { self.online = false; });
      if (!AUTH.ready) {
        authLoad().then(function () { self.checkDefaultCred(); });
      } else {
        this.checkDefaultCred();
      }
    }
  };

  /* ------------------------ 本机关注(普通用户, 存浏览器) ------------------------
     榜单页的「关注」按钮: 管理员写后台(/api/watch/add), 普通用户写 localStorage。
     两条路都汇总到首页大屏「关注提醒」里展示(用户 2026-10 定)。 */
  var WATCH_KEY = 'ghradar.localWatch';
  var localWatch = {
    list: function () {
      try { return JSON.parse(w.localStorage.getItem(WATCH_KEY) || '[]') || []; }
      catch (e) { return []; }
    },
    has: function (n) { return this.list().indexOf(n) >= 0; },
    add: function (n) {
      var l = this.list();
      if (l.indexOf(n) < 0) l.unshift(n);
      this._save(l); return l;
    },
    remove: function (n) {
      var l = this.list().filter(function (x) { return x !== n; });
      this._save(l); return l;
    },
    _save: function (l) {
      try { w.localStorage.setItem(WATCH_KEY, JSON.stringify(l.slice(0, 200))); } catch (e) {}
    }
  };

  function setDebug(on) {
    try { window.localStorage.setItem('ghradar.debug', on ? '1' : '0'); } catch (e) {}
    window.location.reload();
  }

  w.Radar = {
    api: api,
    localWatch: localWatch,
    /* 调试：`?debug=1` 或 Radar.debug.set(true)；Radar.debug.status() 打印开关与缓存状况 */
    debug: { enabled: DEBUG, state: DEBUG_STATE, status: debugStatus, set: setDebug },
    auth: { state: AUTH, load: authLoad, login: authLogin, logout: authLogout },
    num: num, compact: compact, dateOnly: dateOnly, dtShort: dtShort, ago: ago,
    esc: esc, repoUrl: repoUrl, tip: tip,
    C: C, PALETTE: PALETTE,
    baseOption: baseOption, axisX: axisX, axisY: axisY, gradient: gradient,
    mkChart: mkChart, onResize: onResize,
    Topbar: Topbar, NAV: NAV
  };

  /* 调试面板：开启时立刻显示（并提示可用 Radar.debug.status() 看服务端开关） */
  if (DEBUG) {
    document.addEventListener('DOMContentLoaded', function () {
      _debugPanelRefresh();
      debugStatus().catch(function () {});
    });
  }
})(window);
