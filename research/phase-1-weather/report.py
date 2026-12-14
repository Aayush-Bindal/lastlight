"""Local self-contained research dashboard."""

from archive import OUT

PAGE = """<!doctype html><html lang=en><meta charset=utf-8>
<meta name=viewport content="width=device-width, initial-scale=1">
<title>Saanjh · Weather study</title>
<style>
body{margin:5vh auto;padding:0 5%;max-width:960px;background:#fff8ef;color:#292439;font:16px/1.55 system-ui}
h1{font:clamp(34px,6vw,60px) Georgia;margin:12px 0}
b,h3{color:#953d29}select{margin:6px 8px 6px 0;padding:10px;border:1px solid #bbaa99;border-radius:8px;background:white;font:inherit}
section{overflow:auto;background:white;padding:18px;border-radius:14px;margin:20px 0}
.comparison{background:#302b44;color:#fff8ef;padding:22px;border-radius:16px}
.comparison h2{font:27px Georgia;margin:0 0 8px}.comparison p{margin:8px 0}
.bar{background:#59546a;height:12px;border-radius:6px}.bar span{display:block;height:100%;background:#ffb67d;border-radius:6px}
.comparison small{display:block;margin-top:16px;color:#e8d8d3}
table{border-collapse:collapse;width:100%;white-space:nowrap;font-variant-numeric:tabular-nums}
td,th{text-align:right;padding:9px;border-bottom:1px solid #eee}td:first-child,th:first-child{text-align:left}
summary{cursor:pointer;font-weight:bold;padding:10px 0}meter{width:50%;margin-right:16px;accent-color:#ba4532}
</style>
<b>SAANJH &nbsp; / &nbsp; RESEARCH 01</b>
<h1>Which evenings stand out?</h1>
<p>Stanford's top 15% by adjusted sunset posting activity in each US city. A low posting count can still coincide with a beautiful sky. These historical tests do not measure Indian forecast accuracy.</p>
<select id=source aria-label="Weather source"></select>
<select id=test aria-label="Validation"><option value=future>Later dates</option><option value=cities>Unseen cities</option></select>
<div id=results></div>
<p>Data from Emma Pierson, Stanford · Modified ERA5 via Open-Meteo and Copernicus · NCEP GFS via NSF NCAR GDEX, DOI 10.5065/D65D8PWK. See study README for methods and limitations.</p>
<script>
const data={DATA}, source=document.querySelector('#source'), test=document.querySelector('#test');
for(const k in data)source.add(new Option(k==='era'?'ERA5 · reconstructed':'GFS · archived forecasts',k));
const fmt=n=>typeof n==='number'?n.toFixed(3):n??'—';
function table(head,rows){return '<table><tr>'+head.map(h=>'<th>'+h+'</th>').join('')+'</tr>'+rows.map(r=>'<tr>'+r.map(x=>'<td>'+fmt(x)+'</td>').join('')+'</tr>').join('')+'</table>'}
function draw(){
 const d=data[source.value], rows=d[test.value], names=['Clearer sky','Local layers','Logistic','Additive','Local CatBoost','CatBoost','Ranker'];
 const full=rows.find(r=>r.model==='boost'), point=rows.find(r=>r.model==='point');
 const bar=(label,r)=>'<p>'+label+' · '+(100*r.precision).toFixed(1)+'%</p><div class=bar><span style="width:'+100*r.precision+'%"></span></div>';
 document.querySelector('#results').innerHTML=
 '<p>'+(test.value==='future'?'Four rounds of 30 later dates each, following 60 initial dates.':'Each city held out once. Dates can overlap between cities.')+'</p>'+
 '<div class=comparison><h2>How often did the top picks match Stanford?</h2>'+
 '<p>Each method picks its top 15% of evenings. Both use the same CatBoost settings.</p>'+
 bar('Local weather only',point)+bar('With clouds toward sunset',full)+
 '<small>'+(source.value==='gfs'?'Archived forecasts used six-hour cloud averages from a single daily run.':'ERA5 reconstructs weather using later information. These results cannot measure advance warning.')+'</small></div><section>'+
 '<h3>How well did the models rank the evenings?</h3>'+
 table(['Model','AUC','Precision','Recall','Spearman','Brier'],rows.map((r,i)=>[names[i],r.auc,r.precision,r.recall,r.rho,r.brier]))+
 '<p>AUC measures how often a Stanford positive ranks above a negative. Chance is 0.5. Higher is better except for Brier, which measures probability error. Precision and recall use the top 15% per city and fold. AUC covers '+rows[0].eligible+' groups with both outcomes.</p>'+
 '<p><b>Does the view toward sunset help?</b> Adding cloud measurements out to 350 km changes CatBoost AUC by '+fmt(full.auc-point.auc)+' (95% interval '+fmt(full.point_lo)+' to '+fmt(full.point_hi)+'). Both versions use the same local inputs and settings.</p>'+
 '<details><summary>95% intervals for differences in AUC</summary>'+
 table(['Model','vs clearer sky','vs local layers'], rows.map((r,i)=>[names[i],fmt(r.sky_lo)+' to '+fmt(r.sky_hi),fmt(r.lo)+' to '+fmt(r.hi)]))+
 '<p>These paired intervals resample whole weeks and hold fitted models fixed. An interval that crosses zero leaves the direction uncertain.</p></details>'+
 '<details><summary>City and date breakdown</summary>'+table(['City','Start','End','Days','Positives',...names],d.groups[test.value].map(([c,s,e,n,y,...scores])=>[c,s,e,String(n),String(y),...scores]))+'</details></section>'+
 '<section><h3>CatBoost · importance on all dates</h3>'+Object.entries(d.importance).sort((a,b)=>b[1]-a[1]).map(([k,v])=>'<div><meter max=100 value='+v+'></meter>'+k+' · '+v.toFixed(1)+'%</div>').join('')+
 '<p>Relative importance describes the fitted model. It does not establish causation.</p></section>'+
 '<section><details><summary>CatBoost misses and false alarms</summary>'+table(['City','Date','Stanford flag','Predicted probability'],d.errors[test.value].map(([city,date,y,p])=>[city,date,String(y),p]))+'</details>'+
 rows.map((r,i)=>r.calibration.length?'<details><summary>'+names[i]+' · calibration</summary>'+table(['Count','Mean prediction','Observed fraction'],r.calibration.map(([n,p,y])=>[String(n),p,y]))+'</details>':'').join('')+'</section>'
}
source.onchange=test.onchange=draw;draw()
</script></html>"""


def render():
    data = ",".join(
        f'"{name}":' + path.read_text(encoding="utf8")
        for name in ("gfs", "era")
        if (path := OUT / name / "metrics.json").exists()
    )
    (OUT / "report.html").write_text(PAGE.replace("DATA", data), encoding="utf8")


if __name__ == "__main__":
    render()
