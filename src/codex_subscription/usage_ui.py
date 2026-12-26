"""Standalone, same-origin key holder view. No management routes or stored credentials."""

from .platform_ui import ICONS, POINTS_JS


USAGE_HTML = r'''<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>我的用量 · csub</title>
<style nonce="__NONCE__">
:root{--ink:#162d32;--muted:#556b73;--line:#dce5e7;--brand:#097763;--tint:#edf8f4;
 --blue:#517ad5;--read:#1ca38a;--out:#ec9749;--warn:#a3471b}
*{box-sizing:border-box}
body{margin:0;color:var(--ink);font:14px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;
 font-variant-numeric:tabular-nums;background:white}
[hidden]{display:none!important}
.csub-icons{position:absolute}
svg{fill:none;stroke:currentColor;stroke-width:1.8;stroke-linejoin:round;stroke-linecap:round;width:18px;height:18px;flex:none}
.wrap{width:min(1140px,92%);margin:auto}
.row,button,.brand,.legend,summary{display:flex;align-items:center;gap:10px}
.row{justify-content:space-between;flex-wrap:wrap}
header{border-bottom:1px solid var(--line)}
header>.wrap{min-height:66px}
.brand{font-size:15px;font-weight:600;gap:18px}
.brand b{font-size:24px;letter-spacing:0;line-height:1;border-right:1px solid var(--line);padding-right:18px}
.brand svg{width:25px;height:25px;color:var(--brand);margin-right:-11px}
h1,h2,p,dl,dd{margin:0}
h1{font-size:24px;line-height:1.35}
h2{font-size:17px}
small,dt,.note{color:var(--muted);font-size:13px;font-weight:400}
button,input{font:inherit;color:inherit;border-radius:6px;background:white;border:1px solid var(--line);height:38px}
button{padding:0 14px;cursor:pointer;justify-content:center;white-space:nowrap;font-weight:500}
button:hover{background:#f1f6f6}
button:disabled{cursor:wait;opacity:.65}
:focus-visible{outline:3px solid #50b49f;outline-offset:3px}
#refresh{width:38px;padding:0}
#access{max-width:390px;margin:clamp(52px,16vh,200px) auto 0}
#access>svg{width:36px;height:36px;color:var(--brand);margin-bottom:18px}
#access label{display:block;margin:30px 0 8px;font-weight:600}
input{width:100%;height:46px;padding:0 14px;border-color:#b5c4c9;font-size:16px}
#access button{height:46px;background:var(--brand);color:white;width:100%;margin-top:18px;border:0;font-size:15px}
#access button:hover{background:#065c4d}
#access p{display:flex;align-items:center;justify-content:center;gap:6px;margin-top:15px}
#access p svg{width:15px}
#notice{margin:20px auto;max-width:470px;text-align:center;color:#a83428}
#notice:empty{display:none}
main{padding:30px 0 60px}
#status{color:var(--brand);display:inline-flex;align-items:center;gap:7px;font-weight:600}
#status:before,.legend span:before{content:"";width:8px;height:8px;display:inline-block;background:currentColor;border-radius:50%}
#status.warn{color:var(--warn)}
#budget{margin:18px 0 0;background:var(--tint);border-block:1px solid #d6eae1;padding:22px 24px;
 display:grid;grid-template-columns:1fr 1fr;gap:36px;align-items:center}
#budget strong{font-size:30px;line-height:1.4;color:var(--brand);overflow-wrap:anywhere}
#budget b{font-size:15px}
#budget small{display:block;overflow-wrap:anywhere}
#budget p{font-size:13px;color:#3e625d}
#week_info{display:grid;grid-template-columns:1fr 1fr;gap:10px 22px}
progress{width:100%;height:7px;display:block;margin:8px 0 10px;border:none;border-radius:7px;
 overflow:hidden;background:#cde4db;accent-color:var(--brand)}
progress::-webkit-progress-bar{background:#cde4db}
progress::-webkit-progress-value{background:var(--brand);border-radius:7px}
details{border-bottom:1px solid var(--line)}
summary{padding:14px 0;cursor:pointer;list-style:none;gap:6px;flex-wrap:wrap;font-weight:500}
summary::-webkit-details-marker{display:none}
details[open] summary svg{transform:rotate(90deg)}
summary small{margin-left:auto}
#periods{background:#f2f5f6;border-radius:7px;padding:3px;display:flex;gap:2px}
#periods button{font-size:13px;border:1px solid transparent;height:30px;padding:0 13px;background:transparent}
#periods [aria-pressed=true]{border-color:var(--line);background:white;color:var(--brand);font-weight:600;box-shadow:0 1px 2px #162d3210}
section{margin-top:26px}
#metrics{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:18px;margin:22px 0 24px}
#metrics>div:not(:first-child){border-left:1px solid var(--line);padding-left:24px}
dd{font-size:24px;font-weight:650;line-height:1.4;margin:4px 0;overflow-wrap:anywhere}
.legend{gap:17px;font-size:12px;color:var(--muted);flex-wrap:wrap}
.legend span:before{background:var(--blue);margin-right:6px;border-radius:2px}
.legend span:nth-child(2):before,.cached{background:var(--read)}
.legend span:nth-child(3):before,.output{background:var(--out)}
#chart{height:170px;display:flex;margin-top:14px;align-items:stretch;
 background:repeating-linear-gradient(to top,var(--line),var(--line) 1px,transparent 1px,transparent 25%)}
#chart button{flex:1;min-width:0;border:none;padding:0;height:100%;display:flex;flex-direction:column-reverse;
 border-radius:0;justify-content:flex-start;background:transparent;gap:0}
#chart button:hover,#chart button:focus{background:#edf2f580}
#chart i{width:min(60%,52px);display:block}
#chart i:first-child{background:var(--blue)}
#chart .empty{margin:auto;color:var(--muted);background:white;padding:6px}
#axis{display:grid;grid-auto-flow:column;grid-auto-columns:1fr;text-align:center;margin-top:7px;font-size:12px;color:var(--muted)}
#axis.month{display:flex;justify-content:space-between}
#point{min-height:22px;display:block;text-align:center;margin-top:5px}
.tabs{display:flex;gap:22px;border-bottom:1px solid var(--line)}
.tabs button{border:0;border-radius:0;padding:0 1px 10px;font-weight:600;border-bottom:2px solid transparent}
.tabs [aria-pressed=true]{border-color:var(--brand);color:var(--brand)}
.scroll{overflow:auto}
table{border-collapse:collapse;width:100%;text-align:right;white-space:nowrap}
th,td{padding:12px 14px;border-bottom:1px solid #e8edef;font-size:13px}
th{font-weight:500;color:var(--muted);background:#f7f9fa}
th:first-child,td:first-child{text-align:left;position:sticky;left:0;max-width:270px;overflow:hidden;text-overflow:ellipsis}
td{background:white}
tbody tr:hover td{background:#f5faf9}
#caption{margin-top:10px;display:block}
@media(max-width:830px){
 #budget{grid-template-columns:1fr;gap:14px;padding:16px}
 #metrics{grid-template-columns:1fr 1fr;gap:15px}
 #metrics>div:not(:first-child){padding-left:0;border:0}
 dd{font-size:20px}
 th:first-child,td:first-child{max-width:156px}
}
@media(max-width:520px){
 .wrap{width:91%}main{padding-top:22px}
 .brand{gap:12px;font-size:14px}.brand b{font-size:21px;padding-right:12px}.brand svg{display:none}
 header>.wrap{min-height:58px}
 small,dt,.note{font-size:12px}
 #periods button{padding:0 9px}
 .legend{gap:10px}
 #chart{height:132px}
 #chart i{width:72%}
 th,td{padding:10px}
 #access{margin-top:52px}
 #point{min-height:37px}
}
</style>
</head><body>''' + ICONS + r'''
<header><div class="row wrap">
 <div class="brand"><svg aria-hidden="true"><use href="#iChartNoAxesCombined"/></svg><b>csub</b>用量中心</div>
 <div class="row" id="session" hidden>
  <button id="refresh" title="刷新用量" aria-label="刷新用量"><svg><use href="#iRefreshCw"/></svg></button>
  <button id="exit">退出</button>
 </div>
</div></header>
<main class="wrap">
 <form id="access" autocomplete="off">
  <svg aria-hidden="true"><use href="#iKeyRound"/></svg>
  <h1>查询我的用量</h1>
  <label for="secret">API Key</label>
  <input id="secret" type="password" placeholder="csub_live_…" required autocomplete="off" spellcheck="false" maxlength="512">
  <button>查询用量<svg aria-hidden="true"><use href="#iChevronRight"/></svg></button>
  <p class="note"><svg aria-hidden="true"><use href="#iShield"/></svg>密钥仅在当前页面临时使用</p>
 </form>
 <p id="notice" role="alert"></p>
 <div id="report" hidden>
  <div class="row"><h1>我的额度</h1><span id="status" role="status"></span></div>
  <div id="budget" hidden>
   <div><p>本周剩余积分</p><strong id="left"></strong>
    <progress id="meter" aria-label="本周剩余积分"></progress>
    <small id="reset"></small></div>
   <div id="week_info"></div>
  </div>
  <details id="limits">
   <summary><svg aria-hidden="true"><use href="#iChevronRight"/></svg>额度明细 <small id="expiry"></small></summary>
   <div class="scroll"><table id="counters"></table></div>
  </details>
  <section>
   <div class="row">
    <h2>用量概览 <small>UTC</small></h2>
    <div id="periods" role="group" aria-label="统计范围">
     <button data-days="1">今天</button><button data-days="7">近 7 天</button><button data-days="30">近 30 天</button>
    </div>
   </div>
   <dl id="metrics"></dl>
   <div class="row"><h2>Token 趋势</h2><div class="legend"><span>其余输入</span><span>缓存读取</span><span>输出</span></div></div>
   <div id="chart"></div><div id="axis"></div><small id="point"></small>
  </section>
  <section>
   <div class="tabs" role="group" aria-label="统计维度">
    <button data-tab="by_model">按模型</button><button data-tab="daily">按日期</button>
   </div>
   <div class="scroll"><table id="breakdown"></table></div>
   <small id="caption"></small>
  </section>
 </div>
</main>
<script nonce="__NONCE__">
(() => {
 'use strict';
''' + POINTS_JS + r'''
 const el = id => document.getElementById(id);
 const fmt = n => n == null ? '—' : n.toLocaleString('zh-CN',{maximumFractionDigits:6});
 const pct = n => n == null ? '—' : n.toFixed(1)+'%';
 const ms = n => n == null ? '—' : fmt(n)+' ms';
 const stamp = n => n ? new Date(n*1000).toLocaleString('zh-CN',{hour12:false}) : '—';
 const fields = {concurrency:'并发请求', rpm:'每分钟请求', tpm:'每分钟 Token',
                 daily:'每日 Token', monthly:'每月 Token', total:'累计 Token'};
 const node = (tag, text) => {
   const entry = document.createElement(tag);
   entry.textContent = text;
   return entry;
 };
 let key = '', stats, current, tab = 'by_model';
 function table(id, headings, rows) {
   const target = el(id);
   target.replaceChildren();
   const head = target.createTHead().insertRow(), body = target.createTBody();
   headings.forEach(label => head.append(node('th',label)));
   for (const data of rows) {
     const tr = body.insertRow();
     for (const value of data) tr.append(node('td', value));
     tr.cells[0].title = data[0];
   }
   if (!rows.length) {
     const cell = body.insertRow().insertCell();
     cell.colSpan = headings.length;
     cell.textContent = '该时段暂无记录';
   }
 }
 function renderQuota(q) {
   const w = q.weekly, state = el('status');
   const reason = fields[q.reason] || '周积分';
   state.textContent = q.status === 'available' ? '额度可用' :
     q.status === 'limited' ? reason + '已达上限' :
     q.reason === 'subscription_unavailable' ? '额度待同步' : '暂不可用';
   state.classList.toggle('warn', q.status !== 'available');
   el('budget').hidden = !w;
   if (w) {
     el('left').textContent = pts(w.remaining_points);
     el('meter').hidden = w.remaining_points == null;
     el('meter').max = w.limit_points;
     el('meter').value = w.remaining_points ?? 0;
     el('reset').textContent = w.resets_at ? '下次重置 · '+stamp(w.resets_at)+'（本地时间）' : '重置时间待同步';
     el('week_info').replaceChildren();
     for (const [name,value] of [['每周额度',w.limit_points],['已结算',w.used_points],
                                  ['在途预留',w.reserved_points],['其中估算',w.estimated_points]]) {
       const block = node('div','');
       block.append(node('small',name), node('b',pts(value)));
       el('week_info').append(block);
     }
   }
   el('expiry').textContent = (w ? '' : '未设周限额 · ')+(q.expires_at ? '到期 '+stamp(q.expires_at) : '未设到期日');
   const rows = Object.entries(fields).map(([field,label]) => {
     const {used,limit,remaining,resets_at} = q.limits[field];
     return [label,fmt(used),limit == null ? '不限' : fmt(limit),fmt(remaining),stamp(resets_at)];
   });
   table('counters',['周期','已用（含预留）','上限','剩余','重置（本地时间）'],rows);
 }
 function renderTable() {
   const daily = tab === 'daily';
   document.querySelectorAll('[data-tab]').forEach(b => b.setAttribute('aria-pressed',b.dataset.tab === tab));
   const rows = daily ? [...stats.daily].reverse() : stats.by_model;
   table('breakdown',[daily?'日期 (UTC)':'请求模型','总 Token','输入','缓存读取','命中率','输出','推理',
                      '请求','成功率','限流','拒绝','首字 P95','平均用时'],
     rows.map(r => [daily ? r.date : r.model || '未指定',fmt(r.tokens),fmt(r.input_tokens),fmt(r.cached),
       pct(r.hit_rate),fmt(r.output_tokens),fmt(r.reasoning),fmt(r.requests),pct(r.success_rate),
       fmt(r.limited),fmt(r.rejected),ms(r.p95_first_ms),ms(r.duration_ms)]));
   const notes = ['更新于 '+stamp(stats.as_of)];
   if (!daily && stats.models_truncated) notes.push('仅展示用量前 50 个模型');
   if (stats.summary.missing) notes.push(fmt(stats.summary.missing)+' 次成功请求缺失用量');
   if (stats.summary.read_samples < stats.summary.input_samples) notes.push('部分输入未返回缓存明细');
   el('caption').textContent = notes.join(' · ');
 }
 function renderChart(rows) {
   const chart = el('chart'), axis = el('axis');
   chart.replaceChildren();
   axis.replaceChildren();
   axis.classList.toggle('month', rows.length === 30);
   el('point').textContent = '';
   const peak = Math.max(...rows.map(r=>r.input_tokens+r.output_tokens));
   if (!peak) {
     const empty = node('span','该时段暂无输入输出明细');
     empty.className = 'empty';
     chart.append(empty);
     return;
   }
   function show(row) {
     el('point').textContent = row.date+' · 输入 '+fmt(row.input_tokens)+' · 缓存读取 '+fmt(row.cached)+' · 输出 '+fmt(row.output_tokens);
   }
   rows.forEach((r,i) => {
     const bar = node('button','');
     bar.setAttribute('aria-label',r.date+'，共 '+fmt(r.tokens)+' Token');
     for (const [name,n] of [['input',r.input_tokens-(r.cached||0)],['cached',r.cached],['output',r.output_tokens]]) {
       const piece = node('i','');
       piece.className = name;
       piece.style.height = (100*n/peak)+'%';
       bar.append(piece);
     }
     bar.onclick = bar.onfocus = bar.onmouseenter = () => show(r);
     chart.append(bar);
     if (rows.length <= 7 || i === rows.length-1 || (i < 28 && i % 7 === 0))
       axis.append(node('span',r.date.slice(5)));
   });
   show(rows[rows.length-1]);
 }
 function renderStats(s) {
   stats = s;
   document.querySelectorAll('[data-days]').forEach(b => b.setAttribute('aria-pressed',Number(b.dataset.days) === s.days));
   const t = s.summary;
   el('metrics').replaceChildren();
   for (const [name,value,note] of [
     ['总 Token',fmt(t.tokens),'输入 '+fmt(t.input_tokens)+' · 输出 '+fmt(t.output_tokens)],
     ['缓存命中率',pct(t.hit_rate),'读取 '+fmt(t.cached)+' Token'],
     ['请求次数',fmt(t.requests),'推理成功率 '+pct(t.success_rate)],
     ['平均首字',ms(t.first_ms),'首字 P95 '+ms(t.p95_first_ms)]]) {
     const item = node('div','');
     item.append(node('dt',name),node('dd',value),node('small',note));
     el('metrics').append(item);
   }
   renderChart(s.daily);
   renderTable();
 }
 function busy(active) {
   document.querySelectorAll('#refresh,#periods button,#access button,#secret').forEach(b=>b.disabled=active);
   el('access').setAttribute('aria-busy',active);
   el('report').setAttribute('aria-busy',active);
 }
 function clear() {
   current?.abort();
   current = stats = null;
   key = el('secret').value = '';
   tab = 'by_model';
   el('report').hidden = el('session').hidden = true;
   el('access').hidden = false;
   el('notice').textContent = '';
   el('limits').open = false;
   for (const id of ['week_info','left','reset','status','expiry','counters','metrics','chart',
                     'axis','point','breakdown','caption']) el(id).replaceChildren();
   el('meter').removeAttribute('value');
   el('meter').removeAttribute('max');
   busy(false);
 }
 async function load(days) {
   if (!key || current) return;
   const controller = current = new AbortController();
   const timer = setTimeout(() => controller.abort(),15000);
   el('notice').textContent = '';
   busy(true);
   async function read(path) {
     const response = await fetch(path, {headers:{Authorization:'Bearer '+key},redirect:'error',
       credentials:'omit',mode:'same-origin',cache:'no-store',signal:controller.signal});
     if (!response.ok) throw new Error('Usage unavailable',{cause:response.status});
     return response.json();
   }
   try {
     const [quota, data] = await Promise.all([read('../usage'),read('./stats?days='+days)]);
     if (current !== controller) return;
     renderQuota(quota);
     renderStats(data);
     el('access').hidden = true;
     el('session').hidden = el('report').hidden = false;
     el('secret').value = '';
   } catch (e) {
     if (current !== controller) return;
     controller.abort();
     if (!stats || [401,403].includes(e.cause)) clear();
     el('notice').textContent = e.cause === 401 ? 'API Key 无效或已停用' :
       e.cause === 403 ? 'API Key 已过期或无权访问' :
       stats ? '刷新失败，当前展示上次查询结果' : '暂时无法获取用量，请稍后再试';
   } finally {
     clearTimeout(timer);
     if (current === controller) {
       current = null;
       busy(false);
     }
   }
 }
 if (!window.isSecureContext) {
   el('access').hidden = true;
   el('notice').textContent = '仅支持 HTTPS 或本机访问';
   return;
 }
 el('access').onsubmit = event => {
   event.preventDefault();
   key = el('secret').value.trim();
   el('secret').value = '';
   if (key) load(7);
 };
 el('refresh').onclick = () => load(stats.days);
 el('exit').onclick = () => { clear(); el('secret').focus(); };
 window.addEventListener('pagehide',clear);
 document.querySelectorAll('[data-days]').forEach(b => b.onclick = () => load(Number(b.dataset.days)));
 document.querySelectorAll('[data-tab]').forEach(b => b.onclick = () => { tab=b.dataset.tab; renderTable(); });
})();
</script>
</body></html>'''
