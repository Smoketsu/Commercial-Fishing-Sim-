"""Standalone review. All displayed values come from CSV, with no external dependencies."""
import json
from study import read,OUT
labels=[
'Reference rods','Learning · 25% slower','Practiced · 25% faster','Equal four-seat pace','90 s extra per tub','120 s late start','Day two tow','Day two sinking',
'Direct · two passes','Protect 30 s for return','Visual cues','65% retention','100% retention','Day two front','West lip','Sheltered mackerel','45 s extra per set','Rods · fixed attempt plan','Rods alongside nets','Day two tow','Day two sinking',
'Two sets','Three sets','Guard third set','60 s between sets','No relocation','Manual preparation','Whole cod','Hybrid line','6 s pump stop','240 s blockage','Missed pickup','Only 12 bait portions','Keep fishing Bell']
rows=read('study')
for i,r in enumerate(rows):
    r['label']=labels[i%34]
    for k in list(r):
        if k not in 'crew q plan label target clears tow_days contract_p10 contract_p50 contract_p90 mean_secured margin_s_p50 disasters aborts empty_days shortfall_p90'.split():del r[k]
html="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Minnow · Operations review 1.9</title><style>
*{box-sizing:border-box}body{margin:0;color:#102e3c;background:#f1f1e9;font:16px/1.48 system-ui,sans-serif;font-variant-numeric:tabular-nums}
header{background:#103442;color:#f7f6eb;border-top:6px solid #f2b353}main,header div{max-width:1040px;margin:auto;padding:25px}
h1,h2{font:600 2rem/1.1 Georgia,serif;margin:12px 0}h1{font-size:clamp(35px,5vw,58px)}small,.tag{font-size:12px;font-weight:750;letter-spacing:1.3px;text-transform:uppercase;color:#19675e}header small{color:#a2e5ce}
p{margin:10px 0;max-width:81ch}section{background:#fffef9;border:1px solid #d0dbd7;border-radius:9px;padding:21px;margin-bottom:18px}
select{padding:9px;color:inherit;background:white;border:1px solid #68928e;font:inherit;border-radius:5px;max-width:100%}
label{display:grid;gap:4px;font-size:14px;font-weight:650;min-width:0}.controls{display:flex;flex-wrap:wrap;gap:12px;margin:18px 0}
.chart{display:grid;gap:9px;margin:18px 0}.bar{display:grid;grid-template-columns:62px 1fr 65px;align-items:center;gap:8px}.track{height:19px;border-radius:3px;background:#e6eeea;overflow:hidden}.fill{background:#35897a;height:100%}.bar strong{text-align:right}.note{background:#fff1d6;border-left:4px solid #cc8230;padding:12px;margin:14px 0}.scroll{overflow:auto}table{width:100%;border-collapse:collapse;font-size:14px;white-space:nowrap}th,td{padding:10px 8px;text-align:right;border-bottom:1px solid #dde4df}th{background:#eaf2ee}th:first-child,td:first-child{text-align:left}.muted{color:#47616a;font-size:14px}
@media(max-width:600px){main,header div{padding:14px}section{padding:13px}h2{font-size:26px}label{width:100%}table{font-size:13px}}
</style>
<header><div><small>Commercial Fishing Simulator &nbsp; / &nbsp; 1.9</small><h1>Can we afford another haul?</h1>
<p>170,000 matched contract cases across five crew sizes. The portable tests support a Unity trial. Live progression stays on hold.</p></div></header>
<main>
<section><small>01 &nbsp; / &nbsp; Quota clearance</small><h2>How often did the plan work?</h2>
<div class="controls"><label>Contract<select id="q"><option value="1">Q1 · Gull Inlet</option><option value="2" selected>Q2 · Bell Bank</option><option value="3">Q3 · Needle Sound</option></select></label><label>Plan<select id="v"></select></label></div>
<div class="chart" id="bars"></div><div id="table" class="scroll"></div>
<p class="muted">Each bar covers 1,000 contracts. Credit spans the 10th, 50th and 90th percentiles. Tow counts are out of 3,000 days. Spare time is the median planned margin at the bell. Negative time means a missed deadline.</p><div class="note" id="info"></div></section>
<section><small>02 &nbsp; / &nbsp; Company survival</small><h2>When can the crew buy the rack?</h2>
<p>Each crew starts with $200 and buys the $600 net if possible after Q1. After Q2, crews with less than $2,250 keep fishing Bell Bank until they can afford the Heron and rack. The new boat uses manual preparation.</p>
<div class="controls"><label>Expense cap per day<select id="fee"><option value="0">$0</option><option value="100" selected>$100</option></select></label><label>Discretionary wage pool<select id="pay"><option value="0">0%</option><option value="20" selected>20%</option><option value="40">40%</option></select></label></div>
<div id="funnel" class="scroll"></div><p class="muted">Counts from 1,000 starting companies per crew size. Cash is the median among Q2 survivors. The final column includes crews buying later. Expenses and wage choices are illustrative.</p></section>
<section><small>03 &nbsp; / &nbsp; Processing trial</small><h2>Where did the time go?</h2><div class="controls"><label>Crew seats<select id="crew"><option>2</option><option>3</option><option selected>4</option><option>5</option><option>6</option></select></label></div>
<div id="work" class="scroll"></div><p>Same nine cod batches through the processing and power code. Scripted workers resolve jams, refill ice and use the bypass. Backlog can overlap machine downtime.</p>
<div class="note">On B3 the longline rack and sorter both use S1. Powered and hybrid longline plans are sensitivity tests. The current deck layout cannot support both fittings in that position.</div></section>
<section><small>04 &nbsp; / &nbsp; What the numbers mean</small><h2>Check these on the boat</h2>
<p><b>Two seats.</b> Measure travel from stowed gear to the next valid set, then time the loaded trip home. A better haul can make a crew late.</p>
<p><b>Six seats.</b> Record every reservation, transfer refusal and lost fish. Two full mackerel days only earn $1,200 toward the $1,560 opening target.</p>
<p><b>Evidence limits.</b> Q1 uses synthetic deliveries checked against the repository. Q2 resamples 100 moving school trials. Q3 resamples 16 three-set longline days with a shared practice stock. Bait availability, timing, retention and player decisions remain uncertain. These percentages describe the specified plans. No human or live multiplayer success rate has been measured.</p></section></main>
<script>
const rows=ROWS,cohort=COHORT,plant=PLANT;
const el=id=>document.getElementById(id), money=x=>'$'+Number(x).toLocaleString('en-US');
function table(id,columns,data){el(id).innerHTML='<table><thead><tr>'+columns.map(x=>'<th>'+x+'</th>').join('')+'</tr></thead><tbody>'+data.map(r=>'<tr>'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table>'}
function view(){let q=el('q').value,plan=el('v').value,items=rows.filter(r=>r.q==q&&r.plan==plan);
el('bars').innerHTML=items.map(r=>'<div class="bar"><span>'+r.crew+' crew</span><div class="track"><div class="fill" style="width:'+r.clears/10+'%"></div></div><strong>'+(r.clears/10).toFixed(1)+'%</strong></div>').join('');
table('table',['Crew','Target','Credit · p10 / median / p90','Tow days','Spare','Secured / day'],items.map(r=>[r.crew,money(r.target),[r.contract_p10,r.contract_p50,r.contract_p90].map(money).join(' / '),r.tow_days,Math.round(r.margin_s_p50)+' s',r.mean_secured]));
el('info').textContent=q==1?'Q1 follows the existing signed targets. Equal pace holds delivery speed at the four-person rate.':q==2?'Q2 uses real school movement with scripted positioning and estimated deck labor. The rod plan attempts the available casts without a return cutoff.':plan=='Inherited'?'The crew stays at Bell Bank with the existing net and the Q3 target.':'Q3 assumes 30 seconds per move and 36 bait portions unless varied. Use the manual plan for the current rack layout. Powered sorting requires an alternative fit.'}
function choose(){let q=el('q').value;el('v').innerHTML=rows.filter(r=>r.crew==2&&r.q==q).map(r=>'<option value="'+r.plan+'">'+r.label+'</option>').join('');el('v').value=['','Reference','Direct','Manual'][q];view()}
function costs(){table('funnel',['Crew','Q1','Net','Q2','Cash','Hull','Hull + rack','Q3 cleared'],cohort.filter(r=>r.cost_cap==el('fee').value&&r.pool_pct==el('pay').value).map(r=>[r.crew,r.q1,r.net,r.q2,money(r.cash_p50),r.hull,r.rack,r.q3_adaptive]))}
function service(){table('work',['Lane','First box','Last box','Backlog','Stopped','Value'],plant.filter(r=>r.crew==el('crew').value).map(r=>[r.mode=='mixed'?'hybrid':r.mode,r.first_s+' s',r.last_s+' s',r.backlog_s+' s',r.stopped_s+' s',money(r.cents/100)]))}
el('q').onchange=choose;el('v').onchange=view;el('fee').onchange=el('pay').onchange=costs;el('crew').onchange=service;choose();costs();service();
</script></html>"""
(OUT/'Minnow-1.9-Results.html').write_text(html.replace('ROWS',json.dumps(rows)).replace('COHORT',json.dumps(read('cohort'))).replace('PLANT',json.dumps([r for r in read('processing') if r['load']=='sustained'])),encoding='utf8')
