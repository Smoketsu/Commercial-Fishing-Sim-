"""Regenerate the standalone review after run.py."""
import csv,json,html
from pathlib import Path
from collections import defaultdict
root=Path(__file__).resolve().parent
def load(n):
    with open(root/'results'/n,newline='') as f:return list(csv.DictReader(f))
D={'Q1':defaultdict(list),'Q2':defaultdict(list),'Q3':defaultdict(list)}
for z in load('Q1-reproduced.csv')+load('Commercial-scenarios.csv'):
    D[z.get('contract','Q1')][z['scenario']].append(z)
P=load('Progression.csv')
def matrix(q):
    a='<div class="scroll"><table><thead><tr><th>Three-day contract</th>'+''.join('<th>'+str(n)+' crew</th>' for n in range(2,7))+'</tr></thead><tbody>'
    for i,(v,rows) in enumerate(D[q].items()):
        assert [int(r['crew']) for r in rows]==list(range(2,7))
        a+='<tr><th>'+labels[v]+'</th>'
        for row in rows:
            b=float(row['clear_pct']);a+=f'<td style="background:linear-gradient(90deg,#bee1d5 {b}%,#f4f6ed {b}%)">{b:.1f}%</td>'
        a+='</tr>'
    return a+'</tbody></table></div>'
labels=dict(line.split(' ',1) for line in """Reference Earlier rod baseline
SlowFishing 25% longer delivery
FastFishing 25% shorter delivery
SlowIce Extra icing delay
EarlyTurn Turn 30 seconds earlier
LateTurn Turn 50 seconds later
OneTow Tow on day 2
EqualThroughput Everyone at four-player pace
Direct Two direct sets · 85% retained
GullRods Stay at Gull Inlet with rods
Blind Blind placement
Visual Visual cues only
OneSet One set per day
EmptyFirst First set empty on day 2
LowRetention 65% retained
PerfectRetention 100% retained
Guard30 Time check before set 2
Front Day 2 front · +120 seconds
WestLip West lip · two sets
Wipe Wipe on day 2
Relocate60 Find second set · +60 seconds
FixedDeck All crews at two-player pace
TwoSets Two sets · 60 s soak
ThreeSets Three sets · 60 s soak
Whole Two sets · whole cod
MissPickup Two sets · missed pickup
PumpPause Two sets · 60 s pump pause
ShortSoak Two sets · 10 s soak
LongSoak Two sets · 180 s soak
OffContour First set off contour each day
ThirdIfTime Time check before set 3
Extra30 Three sets · 30 s between
Extra60 Three sets · 60 s between
ThreeWhole Three sets · whole cod
ThreePerfect Three sets · 100% retained
ThreePump Three sets · 60 s pump pause""".splitlines())
doc="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Minnow 1.9 · Commercial trials</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f4f1e7;color:#103248;font:16px/1.52 system-ui,sans-serif}header{background:#0b2b3e;border-top:6px solid #efb65b;color:white}main,.wrap{max-width:1110px;padding:26px;margin:auto}h1,h2,p{margin:0 0 10px}h1{font:700 clamp(34px,5vw,55px)/1.1 Georgia}h2{font:700 27px Georgia}.k{font-size:12px;font-weight:800;letter-spacing:.13em;color:#146357;text-transform:uppercase}header .k{color:#a9e1d3;margin-bottom:10px}article{border:1px solid #bfd0c9;border-radius:10px;background:#fffdf8;padding:21px;margin-bottom:20px}.grid,.controls{display:grid;grid-template-columns:repeat(3,1fr);gap:13px;margin:10px 0 18px}.controls{grid-template-columns:1fr 2.6fr 1fr}.grid div{background:#e6eee9;padding:13px;border-radius:5px}b.metric{display:block;font-size:26px;line-height:1.25}select{display:block;font:inherit;border:1px solid #71958c;background:white;color:#103248;border-radius:5px;padding:9px;width:100%}label{font-size:15px;font-weight:650}.scroll{overflow:auto}table{width:100%;border-spacing:3px;min-width:700px;font-size:14px;font-variant-numeric:tabular-nums}th,td{text-align:right;padding:6px 10px}th:first-child{text-align:left;width:36%}thead th{background:#143e52;color:white}tbody th{background:#edf0eb}td{font-weight:600}.sub,footer{font-size:14px;color:#496274}.callout{border-left:5px solid #d79941;padding:11px 17px;background:#fff0d8;margin:15px 0}a{color:#0d5b58}details{margin:12px 0}summary{cursor:pointer;font-weight:bold}details p{margin-top:8px} @media(max-width:670px){main,.wrap{padding:14px}article{padding:14px}.controls{grid-template-columns:1fr}.grid{grid-template-columns:1fr 1fr}b.metric{font-size:21px}}@media print{article{break-inside:avoid}*{print-color-adjust:exact}.scroll{overflow:visible}table{min-width:0;font-size:10px}}
</style>
<header><div class="wrap"><div class="k">Commercial Fishing Simulator &nbsp; / &nbsp; 1.9 &nbsp; / &nbsp; Review</div><h1>Can the crew make payroll?</h1><p>Five crew sizes &nbsp; · &nbsp; Three contracts &nbsp; · &nbsp; 1,000 paired trials per setting</p></div></header>
<main><article><div class="k">Balance review &nbsp; / &nbsp; No quota changes</div><h2>What matters on the next trip</h2>
<p><b>Q1.</b> The independent Python replay matches the earlier rod benchmark across all 40 rows. The same catch pace does not work equally well for every crew size.</p>
<p><b>Q2.</b> One perfect 12-fish herring set per day pays $1,350 over three days. Three players already need $1,360. Measure how long it takes to find another fishable group.</p>
<p><b>Q3.</b> For four players the three-set model falls from 99.4% to 10.5% when finding each subsequent set costs a minute. Time the move between sets before adjusting targets.</p>
<div class="callout">These are offline sensitivity tests. Q2 and Q3 use small practice samples and hypothetical handling rates. No combined Unity campaign or player success rate was measured.</div></article>
<article><h2>Inspect a scenario</h2><div class="controls">
<label>Contract<select id="phase"><option>Q1</option><option selected>Q2</option><option>Q3</option></select></label><label>Plan<select id="plan"></select></label>
<label>Crew<select id="crew"><option>2</option><option>3</option><option selected>4</option><option>5</option><option>6</option></select></label></div>
<div id="detail" aria-live="polite"></div><p class="sub">The middle 80% spans the 10th to 90th percentile of total quota credit. Gross includes half-price late sales, before spending. Late percentage counts days. Clearance counts contracts.</p></article>
<article><h2>Who can buy the Heron and rack?</h2><p>Start with $200. Follow the Q1 reference crew, buy the $600 kit if eligible, then run the Q2 direct plan. The $1,800 Heron and $450 rack require $2,250 together after Q2.</p>
<label>Illustrative expenses and total crew pay<select id="pay"><option>No costs, no pay</option><option>Up to $100 per day, no pay</option><option selected>Up to $100 per day, 20% of remainder</option><option>Up to $100 per day, 40% of remainder</option></select></label>
<div id="funnel" class="scroll" aria-live="polite"></div><p class="sub">Each row starts with 1,000 companies. Later columns count survivors from that same group. Wages remain discretionary. This tests buying both immediately, without leasing or earning more next trip.</p></article>
"""
for q,desc in [('Q1','Tin Minnow · Mackerel rods. Extra icing delay is 90 seconds per full tub. OneTow forces day 2 late and prevents other tows.'),('Q2','Tin Minnow · Bell Bank herring. Assume two separate 12-fish opportunities per day, two-pass targeting and direct travel unless varied. Extra icing delay is 45 seconds per set. Gull Inlet reuses the earlier mackerel deliveries against Q2 targets.'),('Q3','Blue Heron · Needle Sound. Unless labeled otherwise, use two 12-hook sets per day with 60-second soaks, 90% retention and fresh prepared cod. Three-set cases assume no extra relocation unless specified. No prior purchase gate is applied to these tables.')]:
    doc+='<article><div class="k">Share meeting target</div><h2>'+q+' · Three-day results</h2><p>'+desc+'</p><p class="sub">Targets for 2–6 players &nbsp; '+ ' &nbsp; / &nbsp; '.join('$'+format(int(r['quota']),',') for r in next(iter(D[q].values())))+'</p>'+matrix(q)+'</article>'
doc+='<article><h2>Read before tuning</h2><details open><summary>Where the estimates come from</summary><p>Q1 reproduces the repository’s 0.7.1 synthetic delivery model. Q2 resamples 100 Bell Bank seeds per strategy. Q3 resamples 16 longline seeds per condition. A reservation is only a chance to land a fish. Costs, repeated sets, retention, handling, travel variation, species mix and fresh grades are scenario inputs. Independent set draws omit local depletion, search and repeated-set interference. Q3 uses a fixed handling allowance even when changing the number of fish or bypassing preparation.</p></details><p>Use the companion ZIP for the input CSVs, scenario definitions, source links and a deterministic rerun. Treat the large rate changes as questions for the Unity test crew.</p></article></main>'
doc+='<script>const data='+json.dumps(D)+',labels='+json.dumps(labels)+',progression='+json.dumps(P)+''';
const $=id=>document.getElementById(id),money=x=>'$'+Number(x).toLocaleString('en-US',{maximumFractionDigits:2});
function update(){
 const q=$('phase').value,s=$('plan').value,r=data[q][s][Number($('crew').value)-2];
 let items=[['Contracts cleared',r.clear_pct+'%'],['Signed target',money(r.quota)],['Median credit',money(r.p50_credit??r.credit_p50)],['Mean gross',money(r.mean_sales??r.gross_cash_mean)],['Late days',Number(r.late_day_pct??(r.tow_days/30)).toFixed(1)+'%'],['Fish per day',Number(r.landed_per_day??(r.mean_fish/3)).toFixed(1)]];
 $('detail').innerHTML='<div class="grid">'+items.map(([k,v])=>'<div>'+k+'<b class="metric">'+v+'</b></div>').join('')+'</div><p>Middle 80% of credit &nbsp; <b>'+money(r.p10_credit??r.credit_p10)+' – '+money(r.p90_credit??r.credit_p90)+'</b></p>';
}
function setPlans(){let q=$('phase').value; $('plan').innerHTML=Object.keys(data[q]).map(k=>'<option value="'+k+'">'+labels[k]+'</option>').join('');$('plan').value={Q1:'Reference',Q2:'Direct',Q3:'TwoSets'}[q];update()}
function showPay(){let i=$('pay').selectedIndex; $('funnel').innerHTML='<table><thead><tr><th>Crew</th><th>Clear Q1</th><th>Get kit</th><th>Clear Q2</th><th>Heron</th><th>Both</th><th>Both / starts</th></tr></thead><tbody>'+progression.filter((_,j)=>j%4===i).map(r=>'<tr><th>'+r.crew+' players</th>'+[r.q1_clear,r.bought_net,r.q2_clear,r.can_buy_heron,r.can_buy_heron_and_rack,r.both_pct_all+'%'].map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table>'}
$('pay').onchange=showPay;$('phase').onchange=setPlans;$('plan').onchange=$('crew').onchange=update;setPlans();showPay()
</script></html>'''
(root/'Minnow-1.9-Economy-Review.html').write_text(doc,encoding='utf-8')
