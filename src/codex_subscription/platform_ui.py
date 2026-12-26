"""Local analytics views, inlined for offline and frozen installations."""

# Lucide SVGs, distributed with upstream notices.
ICONS = r'''
<!--
ISC License

Copyright (c) 2026 Lucide Icons and Contributors

Permission to use, copy, modify, and/or distribute this software for any
purpose with or without fee is hereby granted, provided that the above
copyright notice and this permission notice appear in all copies.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.



The following Lucide icons are derived from the Feather project:

airplay, alert-circle, alert-octagon, alert-triangle, aperture, arrow-down-circle, arrow-down-left, arrow-down-right, arrow-down, arrow-left-circle, arrow-left, arrow-right-circle, arrow-right, arrow-up-circle, arrow-up-left, arrow-up-right, arrow-up, at-sign, calendar, cast, check, chevron-down, chevron-left, chevron-right, chevron-up, chevrons-down, chevrons-left, chevrons-right, chevrons-up, circle, clipboard, clock, code, columns, command, compass, corner-down-left, corner-down-right, corner-left-down, corner-left-up, corner-right-down, corner-right-up, corner-up-left, corner-up-right, crosshair, database, divide-circle, divide-square, dollar-sign, download, external-link, feather, frown, hash, headphones, help-circle, info, italic, key, layout, life-buoy, link-2, link, loader, lock, log-in, log-out, maximize, meh, minimize, minimize-2, minus-circle, minus-square, minus, monitor, moon, more-horizontal, more-vertical, move, music, navigation-2, navigation, octagon, pause-circle, percent, plus-circle, plus-square, plus, power, radio, rss, search, server, share, shopping-bag, sidebar, smartphone, smile, square, table-2, tablet, target, terminal, trash-2, trash, triangle, tv, type, upload, x-circle, x-octagon, x-square, x, zoom-in, zoom-out

The MIT License (MIT) (for the icons listed above)

Copyright (c) 2013-present Cole Bemis

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

-->
<svg class="csub-icons" width="0" height="0" aria-hidden="true" xmlns="http://www.w3.org/2000/svg">
<symbol id="iPanelsTopLeft" viewBox="0 0 24 24"><rect width="18" height="18" x="3" y="3" rx="2"></rect><path d="M3 9h18"></path><path d="M9 21V9"></path></symbol>
<symbol id="iChartNoAxesCombined" viewBox="0 0 24 24"><path d="M12 16v5"></path><path d="M16 14.639V21"></path><path d="M20 10.656V21"></path><path d="m22 3-8.646 8.646a.5.5 0 0 1-.708 0L9.354 8.354a.5.5 0 0 0-.707 0L2 15"></path><path d="M4 18.463V21"></path><path d="M8 14.656V21"></path></symbol>
<symbol id="iScrollText" viewBox="0 0 24 24"><path d="M15 12h-5"></path><path d="M15 8h-5"></path><path d="M19 17V5a2 2 0 0 0-2-2H4"></path><path d="M8 21h12a2 2 0 0 0 2-2v-1a1 1 0 0 0-1-1H11a1 1 0 0 0-1 1v1a2 2 0 1 1-4 0V5a2 2 0 1 0-4 0v2a1 1 0 0 0 1 1h3"></path></symbol>
<symbol id="iKeyRound" viewBox="0 0 24 24"><path d="M2.586 17.414A2 2 0 0 0 2 18.828V21a1 1 0 0 0 1 1h3a1 1 0 0 0 1-1v-1a1 1 0 0 1 1-1h1a1 1 0 0 0 1-1v-1a1 1 0 0 1 1-1h.172a2 2 0 0 0 1.414-.586l.814-.814a6.5 6.5 0 1 0-4-4z"></path><circle cx="16.5" cy="7.5" r=".5" fill="currentColor"></circle></symbol>
<symbol id="iBoxes" viewBox="0 0 24 24"><path d="M2.97 12.92A2 2 0 0 0 2 14.63v3.24a2 2 0 0 0 .97 1.71l3 1.8a2 2 0 0 0 2.06 0L12 19v-5.5l-5-3-4.03 2.42Z"></path><path d="m7 16.5-4.74-2.85"></path><path d="m7 16.5 5-3"></path><path d="M7 16.5v5.17"></path><path d="M12 13.5V19l3.97 2.38a2 2 0 0 0 2.06 0l3-1.8a2 2 0 0 0 .97-1.71v-3.24a2 2 0 0 0-.97-1.71L17 10.5l-5 3Z"></path><path d="m17 16.5-5-3"></path><path d="m17 16.5 4.74-2.85"></path><path d="M17 16.5v5.17"></path><path d="M7.97 4.42A2 2 0 0 0 7 6.13v4.37l5 3 5-3V6.13a2 2 0 0 0-.97-1.71l-3-1.8a2 2 0 0 0-2.06 0l-3 1.8Z"></path><path d="M12 8 7.26 5.15"></path><path d="m12 8 4.74-2.85"></path><path d="M12 13.5V8"></path></symbol>
<symbol id="iSquareTerminal" viewBox="0 0 24 24"><path d="m7 11 2-2-2-2"></path><path d="M11 13h4"></path><rect width="18" height="18" x="3" y="3" rx="2" ry="2"></rect></symbol>
<symbol id="iSettings2" viewBox="0 0 24 24"><path d="M14 17H5"></path><path d="M19 7h-9"></path><circle cx="17" cy="17" r="3"></circle><circle cx="7" cy="7" r="3"></circle></symbol>
<symbol id="iNetwork" viewBox="0 0 24 24"><rect x="16" y="16" width="6" height="6" rx="1"></rect><rect x="2" y="16" width="6" height="6" rx="1"></rect><rect x="9" y="2" width="6" height="6" rx="1"></rect><path d="M5 16v-3a1 1 0 0 1 1-1h12a1 1 0 0 1 1 1v3"></path><path d="M12 12V8"></path></symbol>
<symbol id="iRefreshCw" viewBox="0 0 24 24"><path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"></path><path d="M21 3v5h-5"></path><path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"></path><path d="M8 16H3v5"></path></symbol>
<symbol id="iChevronLeft" viewBox="0 0 24 24"><path d="m15 18-6-6 6-6"></path></symbol>
<symbol id="iChevronRight" viewBox="0 0 24 24"><path d="m9 18 6-6-6-6"></path></symbol>
<symbol id="iX" viewBox="0 0 24 24"><path d="M18 6 6 18"></path><path d="m6 6 12 12"></path></symbol>
<symbol id="iArrowUpRight" viewBox="0 0 24 24"><path d="M7 7h10v10"></path><path d="M7 17 17 7"></path></symbol>
<symbol id="iSlidersHorizontal" viewBox="0 0 24 24"><path d="M10 5H3"></path><path d="M12 19H3"></path><path d="M14 3v4"></path><path d="M16 17v4"></path><path d="M21 12h-9"></path><path d="M21 19h-5"></path><path d="M21 5h-7"></path><path d="M8 10v4"></path><path d="M8 12H3"></path></symbol>
<symbol id="iWaypoints" viewBox="0 0 24 24"><path d="m10.586 5.414-5.172 5.172"></path><path d="m18.586 13.414-5.172 5.172"></path><path d="M6 12h12"></path><circle cx="12" cy="20" r="2"></circle><circle cx="12" cy="4" r="2"></circle><circle cx="20" cy="12" r="2"></circle><circle cx="4" cy="12" r="2"></circle></symbol>
<symbol id="iEye" viewBox="0 0 24 24"><path d="M2.062 12.348a1 1 0 0 1 0-.696 10.75 10.75 0 0 1 19.876 0 1 1 0 0 1 0 .696 10.75 10.75 0 0 1-19.876 0"></path><circle cx="12" cy="12" r="3"></circle></symbol>
<symbol id="iShield" viewBox="0 0 24 24"><path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"></path></symbol>
<symbol id="iPencil" viewBox="0 0 24 24"><path d="M21.174 6.812a1 1 0 0 0-3.986-3.987L3.842 16.174a2 2 0 0 0-.5.83l-1.321 4.352a.5.5 0 0 0 .623.622l4.353-1.32a2 2 0 0 0 .83-.497z"></path><path d="m15 5 4 4"></path></symbol>
<symbol id="iTrash2" viewBox="0 0 24 24"><path d="M10 11v6"></path><path d="M14 11v6"></path><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"></path><path d="M3 6h18"></path><path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path></symbol>
<symbol id="iPause" viewBox="0 0 24 24"><rect x="14" y="3" width="5" height="18" rx="1"></rect><rect x="5" y="3" width="5" height="18" rx="1"></rect></symbol>
<symbol id="iPlay" viewBox="0 0 24 24"><path d="M5 5a2 2 0 0 1 3.008-1.728l11.997 6.998a2 2 0 0 1 .003 3.458l-12 7A2 2 0 0 1 5 19z"></path></symbol>
<symbol id="iActivity" viewBox="0 0 24 24"><path d="M22 12h-2.48a2 2 0 0 0-1.93 1.46l-2.35 8.36a.25.25 0 0 1-.48 0L9.24 2.18a.25.25 0 0 0-.48 0l-2.35 8.36A2 2 0 0 1 4.49 12H2"></path></symbol>
<symbol id="iPlus" viewBox="0 0 24 24"><path d="M5 12h14"></path><path d="M12 5v14"></path></symbol>
<symbol id="iCalendarDays" viewBox="0 0 24 24"><path d="M8 2v3"></path><path d="M16 2v3"></path><rect x="3" y="3" width="18" height="18" rx="2"></rect><path d="M3 9h18"></path><path d="M8 13h.01"></path><path d="M12 13h.01"></path><path d="M16 13h.01"></path><path d="M8 17h.01"></path><path d="M12 17h.01"></path><path d="M16 17h.01"></path></symbol>
</svg>
'''

NAV = ICONS + r'''
<nav class="app-nav" aria-label="管理页面">
  <button class="app-nav-button" data-app-view="overview" aria-controls="analyticsView" onclick="showAppView('overview')"><svg class="pi" aria-hidden="true"><use href="#iPanelsTopLeft"></use></svg>概览</button>
  <button class="app-nav-button" data-app-view="usage" aria-controls="analyticsView" onclick="showAppView('usage')"><svg class="pi" aria-hidden="true"><use href="#iChartNoAxesCombined"></use></svg>用量统计</button>
  <button class="app-nav-button" data-app-view="logs" aria-controls="analyticsView" onclick="showAppView('logs')"><svg class="pi" aria-hidden="true"><use href="#iScrollText"></use></svg>请求日志</button>
  <button class="app-nav-button" data-app-view="subscription" aria-controls="analyticsView" onclick="showAppView('subscription')"><svg class="pi" aria-hidden="true"><use href="#iCalendarDays"></use></svg>订阅中心</button>
  <button class="app-nav-button" data-app-view="keys" aria-controls="keysView" onclick="showAppView('keys')"><svg class="pi" aria-hidden="true"><use href="#iKeyRound"></use></svg>API Keys</button>
  <button class="app-nav-button" data-app-view="models" aria-controls="analyticsView" onclick="showAppView('models')"><svg class="pi" aria-hidden="true"><use href="#iBoxes"></use></svg>模型管理</button>
  <button class="app-nav-button" data-app-view="console" aria-controls="consoleView" onclick="showAppView('console')"><svg class="pi" aria-hidden="true"><use href="#iSquareTerminal"></use></svg>API 调试台</button>
  <button class="app-nav-button" data-app-view="nodes" aria-controls="analyticsView" onclick="showAppView('nodes')"><svg class="pi" aria-hidden="true"><use href="#iNetwork"></use></svg>服务节点</button>
  <button class="app-nav-button" data-app-view="service" aria-controls="serviceView" onclick="showAppView('service')"><svg class="pi" aria-hidden="true"><use href="#iSettings2"></use></svg>服务配置</button>
</nav>
'''

PAGES = r'''
<div id="workerMessage" class="platform-alert" hidden>当前为工作节点，本页数据仅限本机。集群 Key、配额和用量请在中心主机管理。</div>
<section id="analyticsView" class="app-view analytics" hidden>
  <header class="platform-head">
    <h2 id="platformTitle">概览</h2>
    <div class="p-tools">
      <div class="range-switch" id="period">
        <button data-period="today">今天</button>
        <button data-period="24" class="chosen">24 小时</button>
        <button data-period="168">7 天</button>
        <button data-period="720">30 天</button>
        <button data-period="custom" title="自定义日期" aria-label="自定义日期"><svg class="pi"><use href="#iCalendarDays"/></svg></button>
      </div>
      <button class="icon-tool" id="reloadReport" aria-label="刷新数据" title="刷新数据"><svg class="pi"><use href="#iRefreshCw"/></svg></button>
    </div>
  </header>
  <div class="platform-inner">
    <div id="customPeriod" hidden>
      <input class="field" type="date" id="dayFrom" aria-label="开始日期">至
      <input class="field" type="date" id="dayTo" aria-label="结束日期">
      <button class="button primary" onclick="reload()">查询</button>
    </div>
    <div class="filters" id="filters" hidden>
      <select id="filterKey" aria-label="应用"></select>
      <select id="filterModel" aria-label="模型"></select>
      <select id="filterNode" aria-label="节点"></select>
      <select id="filterRoute" aria-label="接口"></select>
      <select id="filterOutcome" aria-label="结果"></select>
      <button class="text-action" onclick="resetFilters()">重置</button>
    </div>
    <div id="reportError" role="alert" hidden></div>
    <div id="reportContent"></div>
  </div>
</section>
<dialog id="detailDialog" class="key-dialog platform-dialog">
  <div class="dialog-head"><h2 id="detailTitle"></h2><button class="icon-tool" aria-label="关闭" onclick="$('detailDialog').close()"><svg class="pi"><use href="#iX"/></svg></button></div>
  <form id="detailForm">
    <div id="detailBody" class="dialog-body"></div>
    <div class="dialog-actions"><button class="button" type="button" onclick="$('detailDialog').close()">关闭</button><button class="button primary" id="detailSave">保存</button></div>
  </form>
</dialog>
'''

STYLES = r'''
.csub-icons{position:absolute}
:root{--ink:#19252e;--blue:#135fc7;--teal:#087e67;--line:#e1e6ea;--muted:#657482;--top:#151c23}
button:focus-visible,select:focus-visible,input:focus-visible{outline:2px solid #3487e3;outline-offset:2px}
.pi{width:17px;height:17px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linejoin:round;stroke-linecap:round;flex:none}
.brand{padding:30px 28px 24px}.brand h1{font-size:27px;display:flex;align-items:center;gap:12px}
.brand .pi{width:29px;height:29px;color:#67d9b2;stroke-width:2.2}
.topbar{background:var(--top);border:0}.topbar-inner{overflow-y:auto}
.app-nav{padding:10px 16px;gap:4px}.app-nav-button{display:flex;align-items:center;gap:13px;font-weight:500;padding:0 15px;min-height:43px;color:#b8c2ca;border:0;border-radius:6px}
.app-nav-button.active,.app-nav-button:hover{border:0;background:#29343f;color:#fff}.app-nav-button.active .pi{color:#66ddb8}
.app-nav-button:nth-child(4),.app-nav-button:nth-child(8){margin-top:19px}
.sidebar-card{background:transparent;border-width:0 0 1px;border-color:#34404a;border-radius:0;padding:11px 6px}
.sidebar-card:last-child{border:0}.sidebar-stack{padding:8px 18px 18px}.sidebar-card+.sidebar-card{margin:0}
.service-page-head,.lab-head,.key-head{min-height:82px}.service-page-head h2,.lab-title h2,.key-title h2{font-size:21px}
.analytics{font-variant-numeric:tabular-nums;--gutter:32px;min-width:0}
.analytics [hidden],.platform-dialog [hidden]{display:none!important}
.platform-head,.p-row,.p-tools,.p-title,.platform-dialog .dialog-head,.filters,#customPeriod{display:flex;align-items:center;justify-content:space-between;gap:12px}
.platform-head{padding:16px var(--gutter);min-height:82px;border-bottom:1px solid var(--line);background:#fff;position:sticky;top:0;z-index:6}
.platform-head h2,.p-title h3,.platform-dialog h2{margin:0;font-size:21px;font-weight:650}
.p-title h3,.platform-dialog h2{font-size:16px}.p-title{min-height:34px;margin:0 0 16px;flex-wrap:wrap}
.platform-inner{padding:0 var(--gutter) 40px;max-width:1960px;margin:auto}
.range-switch{display:flex;align-items:stretch;background:#f1f4f6;border-radius:6px;padding:3px;gap:2px}
.range-switch button,.icon-tool,.text-action,.rank-row,.link-button,.key-tool{font:inherit;border:0;display:inline-flex;align-items:center;justify-content:center;background:none;color:var(--muted);border-radius:4px;font-size:13px}
.range-switch button{padding:5px 13px;font-weight:550;white-space:nowrap}
.range-switch .chosen{color:var(--ink);background:white;box-shadow:0 1px 3px #1b344622}
.icon-tool,.key-tool{width:36px;height:36px;border:1px solid var(--line);color:#455764;flex:none}
.text-action,.link-button{color:var(--blue);padding:4px;gap:5px}.text-action .pi{width:15px}
.icon-tool:hover,.key-tool:hover,.link-button:hover,.range-switch button:not(.chosen):hover{background:#eff5fb;color:var(--blue)}
.key-tool{width:31px;height:31px;border:0}.key-tool.danger:hover{color:var(--red);background:var(--red-soft)}
.key-tool .pi{width:16px;height:16px}.key-actions{gap:3px;flex-wrap:wrap}
.key-usage{display:flex;flex-direction:column;align-items:flex-start;gap:4px}.key-usage button{padding:0;font-weight:600}.key-usage small{color:var(--muted)}.key-usage .warn,.warn{color:#b05c0e}
@media(min-width:981px){.control-panel{top:var(--debug-head,92px);padding-top:0;min-height:calc(100vh - var(--debug-head,92px));max-height:calc(100vh - var(--debug-head,92px));margin-top:var(--debug-head,92px)}}
.kpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));padding:29px 0;border-bottom:1px solid var(--line);gap:24px 0}
.kpi{padding:0 24px;min-width:0;border-left:1px solid var(--line)}
.kpi:nth-child(4n+1){padding-left:0;border-left:0}
.kpi strong,.kpi span,.kpi small{display:block;overflow-wrap:anywhere}
.kpi span{color:#51616e;font-size:13px}.kpi strong{font-size:29px;font-weight:600;line-height:1.3;margin:7px 0 5px}
.kpi small,.hint,.log-time,.table-name small,.rank-row small,.detail-grid small{font-size:12px;color:var(--muted);font-weight:400}
.p-section{padding:23px 0;border-bottom:1px solid var(--line)}.p-section:last-child{border-bottom:0}
.live-strip{display:flex;align-items:center;gap:14px 25px;flex-wrap:wrap;padding:15px 0;border-bottom:1px solid var(--line);font-size:13px;color:var(--muted)}
.live-strip strong{color:var(--ink);font-weight:600;margin-left:6px}.live-strip .hint{margin-left:auto}
.live-strip b,.pill{display:inline-flex;align-items:center;gap:7px;font-weight:550;color:var(--teal)}
.live-strip b:before,.pill:before{content:"";width:7px;height:7px;border-radius:50%;background:currentColor}
.pill{font-size:12px;white-space:nowrap}.pill.bad,.live-strip b.bad{color:var(--red)}.pill.idle,.live-strip b.idle{color:#7f8c96}.pill.warn{color:#b05c0e}
.trend{position:relative;height:246px;margin-top:16px;isolation:isolate}.trend canvas{width:100%;height:100%;display:block}
.trend-tip{position:absolute;top:0;padding:9px 12px;background:#18252f;color:white;border-radius:5px;pointer-events:none;font-size:12px;white-space:pre-line;z-index:2}
.blank{display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;gap:7px;min-height:145px;color:var(--muted);font-size:13px}
.blank .pi{width:27px;height:27px;color:#97a9b4}.trend .blank{position:absolute;inset:0;min-height:0;pointer-events:none}
.trend .blank span{background:#fff;padding:8px 15px}
.rankings{display:grid;grid-template-columns:1fr 1fr;gap:0 36px;border-bottom:1px solid var(--line)}
.rankings .p-section{min-width:0;border:0}.rank-row{position:relative;display:grid;grid-template-columns:minmax(0,1fr) auto;gap:7px 16px;text-align:left;padding:9px 0;width:100%;color:var(--ink)}
.rank-row:hover{color:var(--blue)}.rank-row strong{font-weight:550;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
.rank-row i{grid-column:1/-1;height:6px;background:#f0f3f6;border-radius:2px;overflow:hidden}.rank-row em{display:block;height:100%;background:#377dda}
.rankings section+section em{background:#1d9d81}
.filters,#customPeriod{padding:16px 0;justify-content:flex-start;flex-wrap:wrap;gap:9px;border-bottom:1px solid var(--line)}
.filters select,#customPeriod .field{background:#fff;width:auto;min-width:115px;max-width:210px;height:35px;border:1px solid #ced8df;color:#2b414f;padding:0 9px;font-size:13px;border-radius:5px}
.table-scroll{width:100%;overflow-x:auto}
.usage-table :is(th,td):not(:first-child){text-align:right;padding-inline:10px}
.usage-table :is(th,td):first-child{position:sticky;left:0;background:#fff;box-shadow:1px 0 var(--line);min-width:128px;max-width:185px;white-space:normal;overflow-wrap:anywhere}
.usage-table time{white-space:nowrap}
.usage-table th:first-child{background:#f6f8fa}
.usage-table tr:hover td{background:#f7fafc}
.usage-table small{display:block;font-size:11px;color:var(--muted);margin-top:3px}
.usage-table .link-button{text-align:left;overflow-wrap:anywhere;max-width:100%}
.cache-hit{color:var(--teal);font-weight:600}
.price-sheet{width:100%;border-collapse:collapse;font-size:13px;text-align:right;font-variant-numeric:tabular-nums}
.price-sheet :is(td,th){padding:8px 2px;border-bottom:1px solid var(--line)}
.price-sheet :is(td,th):first-child{text-align:left}
.price-sheet th{color:var(--muted);font-weight:500}
.price-mode{display:flex;align-items:center;gap:7px;font-size:14px;margin:18px 0 12px}
.price-mode input{accent-color:var(--blue)}
.price-fields label{min-width:0;font-size:13px}
.price-fields input{display:block;margin-top:5px;width:100%}
.analytics table{border-collapse:collapse;width:100%;text-align:left;white-space:nowrap;font-size:13px}
.analytics th,.analytics td{border-bottom:1px solid var(--line);height:55px;padding:8px 14px}
.analytics th{background:#f6f8fa;color:#61717f;font-size:12px;font-weight:550;height:38px}
.analytics td:first-child{font-weight:550}.analytics td .link-button{padding-left:0}
.analytics tr.selectable{cursor:pointer}.analytics tr.selectable:hover{background:#f8fafb}
.table-name small{display:block;margin-top:3px}.pager{display:flex;justify-content:flex-end;align-items:center;gap:12px;margin-top:15px}
.platform-dialog{width:min(560px,94vw);background:white;color:var(--ink);max-height:90vh;padding:0;border-radius:8px}
.platform-dialog .dialog-head{padding:18px 22px}.platform-dialog .dialog-body{padding:20px 22px}.platform-dialog .dialog-actions{padding:16px 22px}
.platform-dialog[open]{display:flex;flex-direction:column;overflow:hidden;max-height:90dvh}
.platform-dialog #detailForm{display:flex;flex-direction:column;min-height:0}
.platform-dialog .dialog-body{min-height:0;overflow-y:auto;overscroll-behavior:contain}
.platform-dialog .dialog-head,.platform-dialog .dialog-actions{flex:none}
.detail-grid,.limit-fields{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
.budget-fields{border-bottom:1px solid var(--line);padding-bottom:17px;margin:0 0 16px}
.budget-fields .field-label{margin:0}
.budget-fields .range-switch{flex-wrap:wrap;margin:9px 0}
.budget-fields .range-switch button{padding:6px 9px;flex:1}
.budget-custom{display:flex;gap:10px;align-items:center;margin:10px 0}
.budget-custom input{max-width:160px}
.rate-inputs{display:grid;grid-template-columns:minmax(0,1fr) minmax(100px,.8fr) 36px;align-items:center;gap:8px;margin:9px 0}
.rate-inputs input{min-width:0}
.pool-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,270px),1fr));gap:26px 40px}
.pool-grid strong{font-size:29px;font-weight:600;display:block;margin:6px 0}
.pool-meter{height:8px;position:relative;background:#eaf0f2;margin:12px 0 10px;border-radius:3px;overflow:hidden}
.pool-meter i{display:block;height:100%;background:var(--teal)}.pool-meter .low{background:#c87920}
.pool-meter b{position:absolute;width:2px;background:#263648;top:0;bottom:0}
.budget-used{min-width:132px;display:flex;align-items:center;gap:10px;font-variant-numeric:tabular-nums}
.budget-used .pool-meter{width:90px;height:6px}.budget-used i{background:var(--blue)}
.pool-grid .p-row{font-size:14px;color:#425563}
.platform-head .p-tools small{font-size:12px;color:var(--muted)}
.detail-grid strong{display:block;margin-top:4px;font-weight:550;word-break:break-all}.limit-fields .field-label{display:block;margin:0 0 5px;font-size:13px}.limit-fields small{display:block;margin-top:6px}
#reportError,.platform-alert{padding:11px 15px;border-radius:5px;margin:16px 0;background:#fff5e7;color:#94540e;font-size:13px}
@media(min-width:1181px){.key-columns,.key-row{grid-template-columns:minmax(150px,1.15fr) minmax(145px,1fr) minmax(115px,.85fr) 74px 210px}}
@media(max-width:1200px){.analytics{--gutter:22px}.kpi{padding:0 16px}.kpi strong{font-size:25px}}
@media(min-width:981px) and (max-width:1150px){.workspace,.service-config-layout{grid-template-columns:minmax(0,1fr) 305px}.lab-head{width:calc(100% + 305px);align-items:flex-start;flex-direction:column}.mode-stack{margin-left:0}.media-column{grid-template-columns:minmax(0,1fr)}.image-output-control{grid-area:auto}.control-panel .two-fields,.service-config-block .two-fields{grid-template-columns:1fr}}
@media(max-width:980px){
  .topbar-inner{display:flex;flex-direction:column;overflow:visible}.sidebar-stack{order:1;position:absolute;top:7px;right:8px;padding:0;gap:4px}.sidebar-card{border:0}
  .brand{padding:18px 20px}.brand h1{font-size:23px}.app-nav{flex-flow:row nowrap;overflow:auto;padding:6px 12px 10px;width:100%;gap:5px}
  .app-nav-button,.app-nav-button:nth-child(n){margin:0;flex:none;min-height:36px;padding:0 12px;gap:6px;font-size:13px}.p-title h3{font-size:15px}
}
@media(max-width:740px){
 .platform-head .p-tools small{display:none}.pool-grid strong{font-size:24px}
 .app-shares thead{display:none}
 .app-shares table,.app-shares tbody{display:block}
 .app-shares tr{display:grid;grid-template-columns:1fr 1fr auto;align-items:center;gap:7px;padding:14px 0;border-bottom:1px solid var(--line)}
 .app-shares td{border:0;display:block;padding:0;height:auto;white-space:normal;overflow-wrap:anywhere}
 .app-shares td:first-child{grid-column:1/3;grid-row:1;font-size:14px}
 .app-shares td:nth-child(7){grid-column:3;grid-row:1;justify-self:end}
 .app-shares td:nth-child(2){grid-column:1;grid-row:2}
 .app-shares td:nth-child(3){display:none}
 .app-shares td:nth-child(4){grid-column:1/3;grid-row:3}
 .app-shares td:nth-child(5){grid-column:2/4;grid-row:2;text-align:right;color:var(--muted)}
 .app-shares td:nth-child(5)::before{content:"剩余积分 "}
 .app-shares td:nth-child(6){grid-column:3;grid-row:3;text-align:right}
 .rate-table th,.rate-table td{padding:8px}
 .budget-fields .range-switch{display:grid;grid-template-columns:repeat(3,minmax(0,1fr))}
 .platform-dialog .dialog-body{padding:14px}.platform-dialog .dialog-actions{padding:12px 14px}
 .analytics{--gutter:16px}.kpis{grid-template-columns:1fr 1fr;gap:18px 0;padding:20px 0}.kpi:nth-child(odd){padding:0 8px 0 0;border:0}
 .kpi strong{font-size:23px}.kpi small{font-size:11px}.platform-head{min-height:60px;gap:6px;padding:12px 16px;flex-wrap:wrap}
 .platform-head h2{font-size:18px}.p-tools{gap:6px}.range-switch button{font-size:12px;padding:6px 8px}
 .rankings{grid-template-columns:1fr}.rankings section+section{border-top:1px solid var(--line)}
 .trend{height:208px}.live-strip{gap:9px 16px;font-size:12px}.live-strip .hint{margin-left:0}
 .filters select{flex:1;max-width:100%;width:40%;min-width:115px}
 .sidebar-stack{position:static;order:0;display:flex;width:100%;justify-content:space-between;gap:10px;padding:0 14px 9px}
 .sidebar-card{flex:1;min-width:0;padding:0}.sidebar-control{gap:6px}.sidebar-state,.auth-profile-trigger{font-size:12px}
 .brand{padding:13px 16px 4px}.app-nav-button .pi{display:none}.auth-profile-wrap{min-width:0}
 .key-actions{justify-content:flex-start}.key-tool{width:36px;height:36px}
 .detail-grid,.limit-fields{gap:12px}.limit-fields input{min-width:0}
 .usage-table :is(th,td):first-child{min-width:108px;max-width:114px;padding:8px}
 .usage-table .link-button{max-width:96px}
}
'''

POINTS_JS = r'''
const pts=n=>n==null?'—':n>0&&n<1?'<1':Math.round(n).toLocaleString('en-US');
'''

SCRIPT = POINTS_JS + r'''
let currentPage='overview',period='24',metric='requests',logPage=0,report=null,queryId=0,filtersPending={},trendObserver=null;
const captions={overview:'概览',usage:'用量统计',logs:'请求日志',subscription:'订阅中心',models:'模型管理',nodes:'服务节点'};
const resultLabels={success:'成功',cancelled:'客户端取消',incomplete:'响应不完整',invalid:'参数错误',denied:'拒绝',limited:'限流',timeout:'超时',upstream:'上游失败',internal:'内部错误',unavailable:'服务不可用'};
const limitNames={daily:'每日 Token',monthly:'每月 Token',total:'累计 Token',rpm:'每分钟请求数',tpm:'每分钟 Token',concurrency:'最大并发',reserve:'单次预留 Token',expires_at:'过期时间'};
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const int=v=>v==null?'—':Number(v).toLocaleString('en-US');
const ms=v=>v==null?'—':int(v)+' ms';
const pct=s=>s?.attempts?(100*s.success/s.attempts).toFixed(1)+'%':'—';
const hit=v=>v==null?'—':v.toFixed(2)+'%';
const usd=v=>v==null?'—':(v<0?'−':'')+'$'+Math.abs(v).toFixed(Math.abs(v)>=1?2:6);
const costLabel=r=>usd(r.cost_usd)+(r.priced_tokens&&r.priced_tokens<r.tokens?' *':'');
const dateTime=t=>t?new Date(t*1000).toLocaleString('zh-CN',{hour12:false}):'—';
const stamp=d=>new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,16);
const icon=name=>'<svg class="pi" aria-hidden="true"><use href="#i'+name+'"/></svg>';
const htmlBtn=(name,text,attrs='')=>'<button class="icon-tool" title="'+esc(text)+'" aria-label="'+esc(text)+'" '+attrs+'>'+icon(name)+'</button>';
const blank=msg=>'<div class="blank">'+icon('Activity')+'<span>'+esc(msg)+'</span></div>';
const section=(title,body,right='')=>'<section class="p-section"><div class="p-title"><h3>'+esc(title)+'</h3>'+right+'</div>'+body+'</section>';
const pill=(label,tone='')=>'<span class="pill '+tone+'">'+esc(label)+'</span>';
const kpi=(title,num,sub)=>'<div class="kpi"><span>'+esc(title)+'</span><strong>'+esc(num)+'</strong><small>'+esc(sub)+'</small></div>';
function table(head,rows,clickable=false){
 if(!rows.length)return blank('所选范围内暂无记录');
 return '<div class="table-scroll"><table><thead><tr>'+head.map(x=>'<th>'+esc(x)+'</th>').join('')+'</tr></thead><tbody>'+rows.map((cells,i)=>'<tr '+(clickable?'tabindex="0" class="selectable" data-log="'+i+'"':'')+'>'+cells.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>'
}
function modal(title,html,save){
 $('detailSave').textContent='保存';$('detailTitle').textContent=title;$('detailBody').innerHTML=html;$('detailSave').hidden=!save;
 $('detailForm').onsubmit=async e=>{
   e.preventDefault();if(!save)return;
   $('detailSave').disabled=true;
   try{await save();$('detailDialog').close();await refresh(true);await reload()}
   catch(err){let hint=$('modalError');if(!hint){hint=document.createElement('div');hint.className='platform-alert';hint.id='modalError';$('detailBody').append(hint)}hint.textContent=err.message}
   finally{$('detailSave').disabled=false}
 };$('detailDialog').showModal()
}
const postData=(url,body)=>request(url,{method:'POST',body:JSON.stringify(body)});
const weeklyUsed=k=>state.subscription.usage[k.id]?.spent||0;
const plus=n=>Number((n/10000).toFixed(4))+' Plus';
const presets=[0,2500,5000,10000,20000,-1];
function weeklyEditor(key){
 const saved=key.limits.weekly_points||0;
 return '<div class="budget-fields"><label class="field-label" id="weekLabel">每周预算 · 跟随订阅</label>'+
  '<div class="range-switch" id="weekChoices" role="group" aria-labelledby="weekLabel">'+
  presets.map(p=>'<button type="button" data-points="'+p+'">'+(p===0?'不限':p<0?'自定义':plus(p))+'</button>').join('')+
  '</div><label id="customBudget" class="budget-custom"><input class="field" id="weekInput" type="number" step="1" min="1" max="100000000" value="'+(saved||10000)+'">积分 / 周</label>'+
  '<div id="weeklyHint" class="hint"></div></div>'
}
function budgetValue(){
 const selected=Number($('weekChoices').querySelector('.chosen').dataset.points);
 return selected<0?Number($('weekInput').value):selected
}
function bindWeeklyEditor(key){
 const sub=state.subscription,used=weeklyUsed(key),saved=key.limits.weekly_points||0;
 const update=()=>{
   const n=budgetValue();
   $('weeklyHint').textContent=n?plus(n)+' · '+pts(n)+' 积分，已用 '+pts(used)+' · '+(sub.stale?'等待同步，暂不放行':dateTime(sub.resets)+' 重置'):'不受周预算和个人预留限制'
 };
 function select(p){
   for(const btn of $('weekChoices').children){
     const selected=+btn.dataset.points===p;
     btn.classList.toggle('chosen',selected);btn.setAttribute('aria-pressed',String(selected))
   }
   $('customBudget').hidden=$('weekInput').disabled=p!==-1;
   $('weekInput').required=p===-1;update()
 }
 $('weekChoices').onclick=e=>{const btn=e.target.closest('button');if(btn)select(+btn.dataset.points)};
 $('weekInput').oninput=update;
 select(presets.includes(saved)?saved:-1)
}
function poolBar(n,floor=0,bad=false){
 return '<div class="pool-meter" aria-hidden="true"><i class="'+(bad?'low':'')+'" style="width:'+Math.max(0,Math.min(n,100))+'%"></i>'+
  (floor?'<b style="left:'+floor+'%"></b>':'')+'</div>'
}
function renderSubscription(){
 if(currentPage!=='subscription'||!state)return;
 const s=state.subscription,root=$('reportContent');
 if(state.scope==='worker'){
   root.innerHTML=blank('订阅周预算由中心节点统一管理');$('reloadReport').disabled=true;return
 }
 const keys=state.api_keys.filter(k=>!k.is_system);
 const limited=keys.filter(k=>k.limits.weekly_points);
 const allocated=limited.reduce((sum,k)=>sum+k.limits.weekly_points,0);
 const spent=limited.reduce((sum,k)=>sum+weeklyUsed(k),0);
 const remaining=limited.reduce((sum,k)=>sum+Math.max(0,k.limits.weekly_points-weeklyUsed(k)),0);
 function windowInfo(title,used,reset,floor=0){
   const left=used==null?null:100-used,stale=s.stale||reset<=Date.now()/1000;
   return '<div><div class="p-row">'+title+pill(!reset?'未同步':stale?'已过期':left<=floor?'已保护':'已同步',stale?'idle':left<=floor?'warn':'')+'</div>'+
    '<strong>'+(left==null?'—':esc(pts(left))+'%')+'</strong>'+poolBar(left||0,floor,left<=floor)+
    '<small class="hint">'+(reset?dateTime(reset)+' 重置':'暂无窗口数据')+(floor?' · 预留 '+floor+'%':'')+'</small></div>'
 }
 const status=state.auth.profile?.plan_type||'ChatGPT';
 const current='<div class="pool-grid">'+windowInfo('官方周剩余',s.used,s.resets,s.floor)+
   (s.short_resets?windowInfo('官方 5 小时剩余',s.short_used,s.short_resets):'')+
   '<div><div class="p-row">应用周预算'+pill(limited.length+' 个受限应用','idle')+'</div><strong>'+int(allocated)+' 积分</strong>'+
   poolBar(allocated?spent/allocated*100:0,0,allocated&&spent>=allocated)+
   '<small class="hint">已用 '+esc(pts(spent))+' · 剩余 '+esc(pts(remaining))+' · 已分配 '+plus(allocated)+'</small></div></div>';
 const outdated=state.server.running&&!state.server.runtime.weighted_weekly;
 const warning=outdated?'当前后台 API 不支持加权周预算，请更新并重启服务。':!state.auth.logged_in?'尚未登录订阅账号':s.stale?'订阅窗口尚未同步或已过期，周预算 Key 暂停新请求。':100-s.used<=s.floor?'已达到个人预留，周预算 Key 暂停新请求。':s.short_used===100&&s.short_resets>Date.now()/1000?'5 小时额度已用完，周预算 Key 暂停新请求。':'';
 const sync='<span class="hint">'+(s.synced?'最近同步 '+dateTime(s.synced):'未同步')+'</span>'+
  '<button id="syncUsage" class="text-action" '+(!state.auth.logged_in||syncing?'disabled':'')+'>'+icon('RefreshCw')+(syncing?'同步中':'同步额度')+'</button>';
 const rows=keys.map(k=>{
  const cap=k.limits.weekly_points,used=weeklyUsed(k),ratio=cap?used/cap*100:0,estimate=s.usage[k.id]?.estimated;
  return [esc(k.name),cap?plus(cap):'不限',cap?int(cap):'—',
   cap?'<div class="budget-used">'+poolBar(ratio,0,ratio>=80)+esc(pts(used))+'</div>'+(estimate?'<small class="warn">含估计 '+esc(pts(estimate))+'</small>':''):'—',
   cap?esc(pts(Math.max(0,cap-used))):'—',
   !k.enabled?pill('已禁用','idle'):k.limits.expires_at<=Date.now()/1000?pill('已过期','bad'):!cap?pill('不限','idle'):ratio>=100?pill('已用尽','bad'):warning?pill('已暂停','warn'):pill(Math.floor(ratio)+'%',ratio>=80?'warn':''),
   '<button class="text-action" data-budget="'+esc(k.id)+'">'+icon('SlidersHorizontal')+'配额</button>']
 });
 const models=new Set([...Object.keys(s.rates),...Object.keys(s.weights)]);
 models.delete('*');models.add('*');
 const rates=[...models].map(m=>{
   const n=Object.hasOwn(s.rates,m)?s.rates[m]:s.rates['*'];
   const w=Object.hasOwn(s.weights,m)?s.weights[m]:s.weights['*'];
   return [m==='*'?'其他模型':esc(m),int(n),...[w.input,w.cached,w.output].map(x=>esc(pts(1e10*x/n)))]
 });
 root.innerHTML=(warning?'<div class="platform-alert">'+esc(warning)+'</div>':'')+
  section('订阅额度 · '+status,current,'<div class="p-tools">'+sync+'</div>')+
  section('应用分配',keys.length?'<div class="app-shares">'+table(['应用','周额度','预算积分','已用积分','剩余积分','状态','操作'],rows)+'</div>':blank('暂无应用 Key'),
   '<button class="text-action" data-goto="keys">API Keys '+icon('ArrowUpRight')+'</button>')+
  section('模型折算 · 积分 / 百万 Token','<div class="rate-table">'+table(['模型','缓存 Token / 份','未缓存输入','缓存读取','输出（含推理）'],rates)+'</div>'+
  '<p class="hint">1 Plus = 10,000 本地积分，不代表官方订阅容量。缓存写入按普通输入计，个人预留仅作用于设置了周预算的 Key。</p>',
  '<button class="text-action" id="editSubscription">'+icon('Settings2')+'折算与预留</button>')
}
let syncing=false,subscriptionAttempted=false;
async function syncSubscription(){
 if(syncing||state?.scope==='worker')return;
 syncing=true;renderSubscription();
 try{await postData('/api/subscription/sync',{});await refresh(true);notice('订阅额度已同步','success')}
 catch(e){notice(e.message,'error')}
 finally{syncing=false;renderSubscription()}
}
function editPolicy(){
 const s=state.subscription;
 function rate(model='',n=''){
   return '<div class="rate-inputs">'+(model==='*'?'<span>其他模型</span>':'<input class="field" list="subModels" required placeholder="模型 ID" aria-label="模型 ID" value="'+esc(model)+'">')+
   '<input type="number" class="field" aria-label="每份预算的缓存读取 Token 数" min="100000" max="1000000000000" required value="'+n+'">'+
   (model==='*'?'':'<button type="button" class="icon-tool" aria-label="删除折算" title="删除折算" data-remove>'+icon('Trash2')+'</button>')+'</div>'
 }
 modal('折算与个人预留','<label>官方周额度预留 (%)<input type="number" class="field" id="reservePct" min="0" max="100" required value="'+s.floor+'"></label>'+
  '<p class="hint">仅保护启用周预算的应用。修改折算仅影响新请求，已扣积分保持不变。</p>'+
  '<div class="p-row"><strong>模型</strong><span>缓存读取 Token / Plus</span></div><datalist id="subModels">'+subscriptionModels.map(m=>'<option value="'+esc(m.slug)+'"></option>').join('')+'</datalist>'+
  '<div id="rateRows">'+Object.entries(s.rates).map(([m,n])=>rate(m,n)).join('')+'</div>'+
  '<button type="button" class="text-action" id="newRate">'+icon('Plus')+'添加模型</button>',async()=>{
    const rates=Object.create(null);
    for(const row of $('rateRows').children){
      const name=row.querySelector('input:not([type])')?.value.trim()??'*';
      if(Object.hasOwn(rates,name))throw Error('请勿重复设置同一模型');
      rates[name]=Number(row.querySelector('input[type=number]').value)
    }
    await postData('/api/subscription/policy',{floor:Number($('reservePct').value),rates})
  });
 $('newRate').onclick=()=>{$('rateRows').insertAdjacentHTML('beforeend',rate());$('rateRows').lastElementChild.firstChild.focus()};
 $('rateRows').onclick=e=>{const del=e.target.closest('[data-remove]');if(del)del.parentElement.remove()}
}
function quotaWarnings(key){
 const used=state.balances?.[key.id]||{},limits=key.limits||{};
 const warnings=['daily','monthly','total','tpm','rpm'].filter(k=>limits[k]&&used[k]>=limits[k]*.8).map(k=>limitNames[k]+' '+Math.floor(used[k]*100/limits[k])+'%');
 if(limits.weekly_points){
   const n=weeklyUsed(key);
   if(state.subscription.stale)warnings.push('周额度待同步');
   else if(n>=limits.weekly_points*.8)warnings.push('周预算 '+Math.floor(n*100/limits.weekly_points)+'%')
 }
 return warnings
}
function editLimits(key){
 const used=state.balances?.[key.id]||{},limits=key.limits||{};
 const fields=Object.entries(limitNames).map(([k,name])=>{
   const time=k==='expires_at',value=time&&limits[k]?stamp(new Date(limits[k]*1000)):limits[k]||'';
   const hint=time?'本地时间':k==='reserve'?'默认预留 1,024':'当前 '+int(used[k]??0);
   return '<label><span class="field-label">'+name+'</span><input class="field" id="limit-'+k+'" type="'+(time?'datetime-local':'number')+'" '+(time?'':'min="1" max="100000000000000" step="1"')+' value="'+value+'" placeholder="'+(k==='reserve'?'1024':'不限')+'"><small class="hint">'+hint+'</small></label>'
 }).join('');
 modal(key.name+' · 配额与限流',weeklyEditor(key)+'<div class="limit-fields">'+fields+'</div><p class="hint">日、月按 UTC 结算。当前额度含在途预留，实际用量可能超出预留。超限后拒绝新请求。</p>'+(used.estimated?'<p class="warn">未返回用量的预留：'+int(used.estimated)+'</p>':''),async()=>{
   let limits={};for(const k in limitNames){let val=$('limit-'+k).value;if(val)limits[k]=k==='expires_at'?Math.floor(new Date(val).getTime()/1000):Number(val)}
   if(budgetValue())limits.weekly_points=budgetValue();
   await postData('/api/keys/limits',{id:key.id,limits})
 });
 bindWeeklyEditor(key)
}
function editPrice(model){
 const custom=Object.hasOwn(report.prices,model)?report.prices[model]:null;
 const standard=Object.hasOwn(report.standard_prices,model)?report.standard_prices[model]:null;
 const prices=custom||standard?.short||{};
 const fields=Object.entries({input:'普通输入',cached:'缓存读取',output:'输出（含推理）',write_30m:'写入 · 30 分钟',write_12h:'写入 · 12 小时'});
 const reference=standard?
   '<table class="price-sheet"><thead><tr><th>标准价</th><th>短上下文</th><th>长上下文</th></tr></thead><tbody>'+
   fields.map(([k,n])=>'<tr><td>'+n+'</td><td>$'+standard.short[k]+'</td><td>$'+standard.long[k]+'</td></tr>').join('')+
   '</tbody></table><p class="hint">OpenAI Standard · '+report.price_date+' · 单次输入超过 '+int(report.short_limit)+' Token 按长上下文估算。</p>':
   '<p class="hint">此模型暂无内置标准价。</p>';
 modal(model+' · 美元 / 百万 Token',reference+
   '<label class="price-mode"><input id="useCustomPrice" type="checkbox" '+(custom||!standard?'checked':'')+'>自定义单价（所有上下文）</label>'+
   '<div class="limit-fields price-fields" id="priceFields">'+fields.map(([k,n])=>'<label>'+n+'<input class="field" id="price-'+k+'" type="number" step="any" min="0" max="1000000" value="'+(prices[k]??'')+'" '+(k.startsWith('write')?'placeholder="可选"':'required')+'></label>').join('')+'</div>',async()=>{
   const body={model,remove:!$('useCustomPrice').checked};
   if(!body.remove)for(const [k] of fields)if($('price-'+k).value!=='')body[k]=Number($('price-'+k).value);
   await postData('/api/prices',body)
 });
 const toggle=()=>{
   const enabled=$('useCustomPrice').checked;
   $('priceFields').hidden=!enabled;
   for(const input of $('priceFields').querySelectorAll('input'))input.disabled=!enabled;
   $('detailSave').hidden=!enabled&&!custom;
   $('detailSave').textContent=enabled?'保存':standard?'恢复标准价':'移除单价'
 };
 $('useCustomPrice').onchange=toggle;toggle()
}
function range(){
 const now=new Date(),end=now.getTime()/1000+1,offset=-now.getTimezoneOffset()*60;
 if(period==='custom'){
   const a=new Date($('dayFrom').value+'T00:00:00'),b=new Date($('dayTo').value+'T00:00:00');
   b.setDate(b.getDate()+1);
   if(!(b>a))throw Error('请选择有效日期');
   return {start:a.getTime()/1000,end:b.getTime()/1000,offset}
 }
 return {start:period==='today'?now.setHours(0,0,0,0)/1000:end-3600*Number(period),end,offset}
}
const filterNames={Key:'key_id',Model:'model',Node:'node',Outcome:'outcome',Route:'route'};
new ResizeObserver(([entry])=>{
 if(entry.target.offsetHeight)document.documentElement.style.setProperty('--debug-head',entry.target.offsetHeight+'px')
}).observe(document.querySelector('.lab-head'));
function filterOpts(name,all,items,selected){
 const box=$('filter'+name);box.replaceChildren(new Option(all,''));
 for(const [v,t] of items)if(v)box.add(new Option(t,v));
 if(selected&&!Array.from(box.options).some(o=>o.value===selected))box.add(new Option(selected,selected));
 box.value=selected||''
}
function resetFilters(load=true){
 for(let name in filterNames)$('filter'+name).value='';
 filtersPending={};logPage=0;if(load)reload()
}
function drill(field,value,target='logs'){
 resetFilters(false);filtersPending={[field]:value};showAppView(target)
}
async function reload(reset=true){
 const id=++queryId;
 if(!captions[currentPage]||!state)return;
 if(reset)logPage=0;
 const filtered=['usage','logs'].includes(currentPage),logs=currentPage==='logs';
 $('filters').hidden=!filtered;$('filterOutcome').hidden=!logs;
 const sub=currentPage==='subscription';
 $('reloadReport').hidden=sub;
 $('period').hidden=sub;$('customPeriod').hidden=sub||period!=='custom';
 $('reportError').hidden=true;
 if(sub){
   renderSubscription();
   if(state.subscription.stale&&state.auth.logged_in&&!subscriptionAttempted&&state.scope!=='worker'){
     subscriptionAttempted=true;syncSubscription()
   }
   return
 }
 try{
   const args={...range(),page:logPage,logs};
   if(filtered)for(let name in filterNames){
     let field=filterNames[name];if(field!=='outcome'||logs)args[field]=filtersPending[field]||$('filter'+name).value
   }
   const data=await postData('/api/reports',args);
   if(id!==queryId)return;
   if(filtered){
     filterOpts('Key','所有应用',Object.entries(data.keys),args.key_id);
     filterOpts('Model','所有模型',data.models.map(x=>[x,x]),args.model);
     filterOpts('Node','所有节点',[['local','本机'],...data.nodes.map(x=>[x.name,x.name])],args.node);
     filterOpts('Route','所有接口',data.routes.map(x=>[x,x.slice(4)]),args.route);
     filterOpts('Outcome','所有结果',Object.entries(resultLabels),args.outcome)
   }
   filtersPending={};report={...data,args};renderReport()
 }catch(e){if(id===queryId){$('reportError').textContent=e.message;$('reportError').hidden=false;$('reportContent').replaceChildren()}}
}
function renderReport(){
 if(!report||!captions[currentPage])return;
 if(currentPage==='subscription'){renderSubscription();return}
 const d=report,s=d.summary,root=$('reportContent');
 trendObserver?.disconnect();
 if(currentPage==='logs'){root.innerHTML=renderLogs(d);return}
 if(currentPage==='nodes'){root.innerHTML=renderNodes(d);return}
 if(currentPage==='models'){root.innerHTML=renderCatalog(d);return}
 const usage=currentPage==='usage';
 if(!usage&&metric==='hit_rate')metric='requests';
 let warning=state.api_keys.flatMap(k=>quotaWarnings(k).map(w=>k.name+' · '+w)).join('，');
 const kpis=kpi('请求总量',int(s.requests),'推理 '+int(s.attempts)+' 次 · 限流 '+int(s.limited)+' 次')
   +kpi('Token 用量',int(s.tokens),'输入 '+int(s.input_tokens)+' / 输出 '+int(s.output_tokens))
   +kpi('推理成功率',pct(s),int(s.success)+' 次成功 · '+int(s.attempts-s.success)+' 次失败')
   +kpi('平均首字延迟',ms(s.first_ms),'P95  '+ms(s.p95));
 const chart=section('用量趋势','<div class="trend" id="trend"><canvas role="img" aria-label="按时间统计的用量趋势"></canvas><div class="trend-tip" hidden></div></div>',
   '<div class="range-switch">'+(usage?['requests','tokens','hit_rate']:['requests','tokens']).map((k,i)=>'<button class="'+(metric===k?'chosen':'')+'" aria-pressed="'+(metric===k)+'" data-metric="'+k+'">'+['请求数','Token','命中率'][i]+'</button>').join('')+'</div>');
 root.innerHTML=(!usage&&warning?'<div class="platform-alert">'+esc(warning)+'</div>':'')+
 '<div class="kpis">'+kpis+'</div>'+(usage?usageDetail(d):'<div class="live-strip" id="liveStrip"></div>')+chart+
 (usage?usageTables(d):'<div class="rankings">'+ranks(d,'model')+ranks(d,'key_id')+'</div>'+nodeSummary(d));
 live();drawChart()
}
function live(){
 const worker=state?.scope==='worker';
 if(currentPage==='subscription'&&!$('detailDialog').open&&!$('reportContent').contains(document.activeElement))renderSubscription();
 $('workerMessage').hidden=!worker;
 $('createKeyBtn').disabled=worker;
 $('newKeyName').disabled=worker;
 if(!state||!$('liveStrip'))return;
 const r=state.server.runtime||{},running=state.server.running&&r.healthy!==false,nodes=report.nodes.filter(n=>n.online&&!n.drain);
 const sum=k=>nodes.length?nodes.reduce((s,n)=>s+n[k],0):r[k];
 const up=r.uptime;
 $('liveStrip').innerHTML=pill(nodes.length?nodes.length+' 个节点在线':running?'API 运行中':'API 未运行',nodes.length||running?'':'idle')+
 '<span>并发<strong>'+int(sum('active'))+' / '+int(sum('capacity')??state.config.max_concurrency)+'</strong></span><span>排队<strong>'+int(sum('waiting'))+'</strong></span><span>输出速率<strong>'+int(report.summary.rate)+' t/s</strong></span>'+
 (sum('dropped')?'<span class="warn">统计丢失 '+int(sum('dropped'))+'</span>':'')+
 '<span class="hint">'+(nodes.length?'中心汇总 · '+int(nodes.length)+' 个可用节点':up!=null?'运行 '+Math.floor(up/3600)+' 小时 '+Math.floor(up%3600/60)+' 分钟':'本机')+'</span>'
}

function drawChart(){
 const box=$('trend'),canvas=box.querySelector('canvas'),tip=box.querySelector('.trend-tip'),{args,step,series}=report;
 const ratio=metric==='hit_rate',points=[],byTime=new Map(series.map(x=>[x.bucket,x[metric]]));
 canvas.setAttribute('aria-label',ratio?'输入 Token 缓存命中率趋势':'用量趋势');
 for(let t=Math.floor((args.start+args.offset)/step)*step-args.offset;t<args.end;t+=step){
   const d=new Date(t*1000);
   points.push({v:byTime.get(t)??(ratio?null:0),label:step===3600?String(d.getHours()).padStart(2,'0')+':00':(d.getMonth()+1)+'/'+d.getDate(),time:dateTime(t)})
 }
 const max=Math.max(4,...points.map(p=>p.v)),unit=10**Math.max(0,Math.floor(Math.log10(max/4))),top=ratio?100:4*Math.ceil(max/4/unit)*unit;
 const color=metric==='requests'?'#256fd5':'#098970';
 if(!series.length||!points.some(p=>p.v!=null))box.insertAdjacentHTML('beforeend',blank(series.length?'暂无缓存读取明细':'所选时间内暂无请求'));
 function paint(i=-1){
   const w=box.clientWidth,h=box.clientHeight,dpr=window.devicePixelRatio||1;
   if(!w)return;
   canvas.width=w*dpr;canvas.height=h*dpr;
   const c=canvas.getContext('2d');c.scale(dpr,dpr);
   const left=48,base=h-27,dx=(w-left-10)/points.length;
   c.font='11px system-ui';c.textAlign='right';
   for(let j=0;j<5;j++){
     let y=base-(base-12)*j/4;
     c.strokeStyle='#e6ebef';c.beginPath();c.moveTo(left,y);c.lineTo(w-10,y);c.stroke();
     c.fillStyle='#6b7c89';c.fillText(new Intl.NumberFormat('en',{notation:'compact'}).format(top*j/4)+(ratio?'%':''),left-9,y+4)
   }
   c.textAlign='center';
   for(let [n,p] of points.entries()){
     const x=left+dx*(n+.5),dy=(base-12)*p.v/top,bw=Math.min(46,dx*.71);
     c.fillStyle=color;c.globalAlpha=i<0||i===n?.95:.46;
     if(p.v||(ratio&&p.v===0))c.fillRect(x-bw/2,base-Math.max(2,dy),bw,Math.max(2,dy));
     c.fillStyle='#637481';c.globalAlpha=1;
     if(n%Math.ceil(66/dx)===0)c.fillText(p.label,Math.min(x,w-22),h-6)
   }
   if(i>=0){
     tip.hidden=false;tip.textContent=points[i].time+'\n'+(ratio?'缓存命中率 '+hit(points[i].v):(metric==='requests'?'请求数 ':'Token ')+int(points[i].v));
     tip.style.left=Math.max(0,Math.min(w-tip.offsetWidth,left+dx*(i+1)))+'px'
   }else tip.hidden=true;
   canvas.onpointermove=e=>paint(Math.min(points.length-1,Math.max(0,Math.floor((e.offsetX-left)/dx))));
   canvas.onpointerleave=()=>paint()
 }
 trendObserver=new ResizeObserver(()=>paint());trendObserver.observe(box);paint()
}
const keyName=(d,k)=>d.keys[k]||(!k?'未认证':'已删除 · '+k.slice(0,8));
function ranks(d,field){
 const model=field==='model',rows=(model?d.by_model:d.by_key).filter(r=>r.name&&r.attempts).sort((a,b)=>b[metric]-a[metric]).slice(0,6);
 const total=d.summary[metric];
 const content=rows.map(r=>{
   const title=model?r.name:keyName(d,r.name),ratio=total?r[metric]*100/total:0;
   return '<button class="rank-row" data-field="'+field+'" data-value="'+esc(r.name)+'"><strong title="'+esc(title)+'">'+esc(title)+'</strong><span>'+int(r[metric])+' <small> · '+ratio.toFixed(1)+'%</small></span><i><em style="width:'+ratio+'%"></em></i></button>'
 }).join('');
 return section(model?'模型排行':'应用排行',content||blank('暂无推理记录'),'<button class="text-action" data-goto="usage">查看用量 '+icon('ArrowUpRight')+'</button>')
}
function usageDetail(d){
 const s=d.summary;
 const samples='读取明细 '+int(s.read_samples)+' / '+int(s.input_samples)+' 次';
 const write=s.write_samples?int(s.cache_write):'未提供';
 const coverage=int(s.priced_tokens)+' / '+int(s.tokens)+' Token 已估价';
 const saved=s.savings_usd;
 const notes=['OpenAI 标准价或自定义价 · 非订阅账单'];
 if(s.write_samples<s.input_samples)notes.push('部分写入量未提供，未标记的写入按普通输入估算');
 if(s.priced_tokens<s.tokens)notes.push('* 仅包含可估价的用量');
 if(s.missing)notes.push(int(s.missing)+' 次成功未返回用量');
 return '<div class="kpis">'+
   kpi('缓存命中率',hit(s.hit_rate),samples)+
   kpi('缓存读取',int(s.read_samples?s.cached:null),'缓存写入 '+write)+
   kpi('参考费用',usd(s.cost_usd),coverage)+
   kpi(saved<0?'缓存净增加':'缓存净节省',usd(saved==null?null:Math.abs(saved)),'相对全部按普通输入计价')+'</div>'+
   '<div class="live-strip"><span>未命中输入<strong>'+int(s.read_samples?s.non_cached:null)+'</strong></span>'+
   '<span>推理 Token<strong>'+int(s.reasoning_samples?s.reasoning:null)+'</strong></span>'+
   '<span>图片输入 / 生成<strong>'+int(s.images_in)+' / '+int(s.images_out)+'</strong></span>'+
   '<span class="hint">'+esc(notes.join(' · '))+'</span></div>'
}
function usageTables(d){
 const cell=(value,detail)=>value+'<small>'+detail+'</small>';
 const measured=(r,k,count)=>r[count]?int(r[k])+(r[count]<r.input_samples?' †':''):'—';
 function breakdown(rows,field,title,label){
   const body=rows.map(r=>{
     const name=field==='key_id'?keyName(d,r.name):r.name;
     const heading=field==='day'?'<time>'+stamp(new Date(r.bucket*1000)).slice(0,10)+'</time>':
       (r.name?'<button class="link-button" data-field="'+field+'" data-value="'+esc(r.name)+'">'+esc(name)+'</button>':'未识别');
     return [heading,cell(int(r.requests),pct(r)),measured(r,'non_cached','read_samples'),
       cell(measured(r,'cached','read_samples'),'<span class="cache-hit">'+hit(r.hit_rate)+'</span>'),
       measured(r,'cache_write','write_samples'),cell(int(r.output_tokens),int(r.reasoning_samples?r.reasoning:null)),
       int(r.tokens),cell(costLabel(r),usd(r.savings_usd)),cell(ms(r.p95),ms(r.duration_ms))]
   });
   const partial=rows.some(r=>[r.read_samples,r.write_samples].some(n=>n>0&&n<r.input_samples));
   const note=partial?'† 仅统计有明细的请求':'';
   return section(title,'<div class="usage-table">'+table([label,'请求 / 成功率','未命中输入','读取 / 命中率','写入¹','输出 / 推理²','总 Token','费用 / 净节省','P95 首字 / 平均耗时'],body)+'</div>',
     '<span class="hint">'+note+'</span>')
 }
 return breakdown(d.daily,'day','每日用量','日期')+
   '<p class="hint">¹ 写入包含在未命中输入中。² 推理包含在输出中。横线表示无明细或无法估价。</p>'+
   breakdown(d.by_key,'key_id','按应用','应用')+breakdown(d.by_model,'model','按请求模型','模型')
}
function renderLogs(d){
 const rows=d.logs.map(r=>[
   esc(dateTime(r.at)),esc(keyName(d,r.key_id)),esc(r.model||'—'),esc(r.effort||'—'),int(r.total),ms(r.first_ms),ms(r.duration_ms),
   pill(resultLabels[r.outcome]+' · '+r.status,r.outcome==='success'?'':r.outcome==='limited'?'warn':'bad'),esc(r.node),icon('ChevronRight')
 ]);
 return section('请求明细',table(['时间','应用','模型','深度','Token','首字','耗时','结果 / HTTP','节点',''],rows,true)+
 '<div class="pager">'+htmlBtn('ChevronLeft','上一页','id="prevLogs" '+(!logPage?'disabled':''))+'第 '+(logPage+1)+' 页'+htmlBtn('ChevronRight','下一页','id="nextLogs" '+(!d.more?'disabled':''))+'</div>')
}
function logDetail(r){
 const fields={'请求 ID':r.rid,'时间':dateTime(r.at),'应用':keyName(report,r.key_id),'节点':r.node,'接口':r.route,'流式输出':r.stream?'是':'否','请求模型':r.model,'返回模型':r.actual,'推理深度':r.effort,'结果':resultLabels[r.outcome]+' · HTTP '+r.status,'错误分类':limitNames[r.reason]||r.reason||'—','排队':ms(r.queue_ms),'首字':ms(r.first_ms),'总耗时':ms(r.duration_ms),'输入 Token':int(r.input_tokens),'输出 Token':int(r.output_tokens),'未命中输入':int(r.cached==null||r.input_tokens==null?null:r.input_tokens-r.cached),'缓存读取':int(r.cached),'缓存命中率':hit(r.input_tokens&&r.cached!=null?100*r.cached/r.input_tokens:null),'缓存写入':int(r.cache_write),'写入 · 30 分钟':int(r.write_30m),'写入 · 12 小时':int(r.write_12h),'推理 Token':int(r.reasoning),'总用量':int(r.total),'速率':int(r.rate)+' t/s','输入图片':r.images_in,'生成图片':r.images_out};
 modal('请求详情','<div class="detail-grid">'+Object.entries(fields).map(([k,v])=>'<div><small>'+k+'</small><strong>'+esc(v||v===0?v:'—')+'</strong></div>').join('')+'</div>')
}
function renderCatalog(d){
 const models=new Map(subscriptionModels.map(m=>[m.slug,m]));
 for(const k of [...d.models,...Object.keys(d.prices),state.config.model])if(!models.has(k))models.set(k,{slug:k});
 const rows=Array.from(models.values()).map(m=>{
   const r=d.by_model.find(r=>r.name===m.slug)||{},status=r.last_error>(r.last_success||0)?pill('最近异常','bad'):r.last_success?pill('最近成功'):pill('未观测','idle');
   const caps=m.verified_capabilities||[];
   return ['<div class="table-name">'+esc(m.slug)+(state.config.model===m.slug?' · 默认':'')+'<small>'+esc((m.supported_reasoning_efforts||[]).join(' / '))+'</small></div>',status,
    esc(!m.input_modalities?'未知':m.input_modalities.includes('image')?'图文':'文本')+(caps.includes('image_input')?' · 识图已验证':'')+(caps.includes('image_generation')?' · 生图已验证':''),
    int(r.attempts),pct(r),ms(r.first_ms),ms(r.p95),int(r.rate),dateTime(r.last_success),
    '<button class="link-button" data-price="'+esc(m.slug)+'">'+(Object.hasOwn(d.prices,m.slug)?'自定义价':Object.hasOwn(d.standard_prices,m.slug)?'标准价':'设置单价')+'</button>'+
    '<button class="link-button" data-probe="'+esc(m.slug)+'">验证</button>']
 });
 return section('模型与可用性',table(['模型 / 推理深度','最近状态','输入 / 能力','调用','成功率','平均首字','P95 首字','t/s','最近成功',''],rows),'<button class="button" id="reloadModels">刷新目录</button>')
}
function probe(model){
 const m=subscriptionModels.find(m=>m.slug===model);
 modal('验证 '+model,'<p>将向上游发送一次真实请求，消耗订阅额度。</p><div class="limit-fields"><label>能力<select class="select" id="probeKind"><option value="text">文本</option><option value="image_input">图片输入</option><option value="image_generation">图片生成</option></select></label><label>推理深度<select class="select" id="probeEffort"></select></label></div>',async()=>{
   await postData('/api/verify',{model,effort:$('probeEffort').value,capability:$('probeKind').value});await loadModels(true);notice('验证通过','success')
 });
 $('detailSave').textContent='确认验证';
 const values=m?.supported_reasoning_efforts?.length?m.supported_reasoning_efforts:state.reasoning_efforts;
 setOptions($('probeEffort'),values,m?.default_reasoning_effort||state.config.reasoning_effort)
}
function nodeSummary(d){
 const alerts=d.nodes.filter(n=>!n.online||n.drain||n.dropped);
 return alerts.length?section('节点告警',alerts.map(n=>'<p class="warn">'+esc(n.name)+' · '+(!n.online?'心跳丢失':n.drain?'维护中':'统计丢失 '+n.dropped)+'</p>').join('')):''
}
function renderNodes(d){
 const r=state.server.runtime||{},rows=[...d.nodes];
 if(!rows.length||r.node==='local')rows.unshift({...r,name:r.node||'local',online:state.server.running&&r.healthy!==false,local:true});
 return section('服务节点',table(['节点','状态','并发','排队','运行时间','统计丢失','最近心跳','操作'],rows.map(n=>[
   esc(n.name==='local'?'本机':n.name),n.drain?pill('维护中','warn'):n.online?pill('在线'):pill('离线','bad'),int(n.active)+' / '+int(n.capacity),int(n.waiting),
   n.uptime!=null?Math.floor(n.uptime/3600)+'h '+Math.floor(n.uptime%3600/60)+'m':'—',int(n.dropped),n.seen?dateTime(n.seen):'—',
   n.local?'—':'<button class="link-button" data-node="'+esc(n.name)+'">'+(n.drain?'恢复服务':'暂停接流')+'</button>'
 ])))+section('节点流量',table(['节点','请求','成功率','总 Token','P95 首字','最近成功'],d.by_node.map(r=>[esc(r.name),int(r.requests),pct(r),int(r.tokens),ms(r.p95),dateTime(r.last_success)])))
}
$('reportContent').onclick=async e=>{
 const button=e.target.closest('button,[data-log]');if(!button)return;
 const a=button.dataset;
 if(a.budget)editLimits(state.api_keys.find(k=>k.id===a.budget));
 if(button.id==='syncUsage')syncSubscription();
 if(button.id==='editSubscription')editPolicy();
 if(a.metric){metric=a.metric;renderReport()}
 if(a.goto){resetFilters(false);showAppView(a.goto)}
 if(a.field)drill(a.field,a.value);
 if(a.log)logDetail(report.logs[+a.log]);
 if(a.price)editPrice(a.price);
 if(a.probe)probe(a.probe);
 if(a.node){
   const n=report.nodes.find(n=>n.name===a.node);
   if(confirm((n.drain?'恢复节点 ':'暂停新请求，已建立的流不受影响。确认暂停 ')+n.name+'？')){
     try{await postData('/api/nodes',{name:n.name,drain:!n.drain});await reload()}catch(error){notice(error.message,'error')}
   }
 }
 if(button.id==='prevLogs'){logPage--;reload(false)}
 if(button.id==='nextLogs'){logPage++;reload(false)}
 if(button.id==='reloadModels'){await loadModels();reload()}
};
$('reportContent').onkeydown=e=>{if(e.key==='Enter'&&e.target.dataset.log)e.target.click()};
$('period').onclick=e=>{
 const button=e.target.closest('button');if(!button)return;period=button.dataset.period;
 for(let item of $('period').children)item.classList.toggle('chosen',item===button);
 reload()
};
$('dayFrom').value=$('dayTo').value=stamp(new Date()).slice(0,10);
$('filters').onchange=()=>reload();
$('reloadReport').onclick=()=>currentPage==='subscription'?syncSubscription():reload(false);
setInterval(()=>{if(!document.hidden&&!$('detailDialog').open&&['overview','nodes'].includes(currentPage))reload()},15000);
'''
