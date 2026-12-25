from flask import Flask, jsonify, render_template_string, request
import os

from airbnb_ops.brief_routes import bp as airbnb_brief_bp
from airbnb_ops.dashboard_routes import bp as airbnb_dashboard_bp
from airbnb_ops.finance_routes import bp as airbnb_finance_bp
from airbnb_ops.github_webhook import bp as github_webhook_bp
from airbnb_ops.routes import bp as airbnb_ops_bp
from airbnb_ops.persistent_routes import bp as airbnb_persistent_bp
from chief_of_staff.dashboard import bp as chief_of_staff_dashboard_bp
from timeoe_api import bp as timeoe_api_bp
from timeoe_chamber_api import bp as timeoe_chamber_bp
from timeoe_temporal_routes import bp as timeoe_temporal_bp
from vercel_path import RestorePublicPath

app = Flask(__name__)
app.wsgi_app = RestorePublicPath(app.wsgi_app)
app.register_blueprint(airbnb_ops_bp)
app.register_blueprint(airbnb_persistent_bp)
app.register_blueprint(airbnb_finance_bp)
app.register_blueprint(airbnb_dashboard_bp)
app.register_blueprint(airbnb_brief_bp)
app.register_blueprint(github_webhook_bp)
app.register_blueprint(chief_of_staff_dashboard_bp)
app.register_blueprint(timeoe_api_bp)
app.register_blueprint(timeoe_chamber_bp)
app.register_blueprint(timeoe_temporal_bp)

@app.route('/health')
def health():
    return jsonify({"status": "ok"})

@app.route('/')
def home():
    return render_template_string("""
<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>TIMEŒ APP — Temporal Intelligence</title>
<style>
:root{color-scheme:dark;--bg:#080b12;--panel:#111827;--line:#263247;--muted:#9aa8bb;--accent:#8cf0b5;--blue:#93c5fd}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at 80% 0%,#142a35 0,transparent 35%),var(--bg);color:#f5f7fb;font:15px Inter,system-ui,-apple-system,sans-serif}
.shell{max-width:1180px;margin:auto;padding:26px 20px 60px}.top{display:flex;justify-content:space-between;align-items:center;gap:16px;border-bottom:1px solid var(--line);padding-bottom:18px}
.brand{font-weight:900;letter-spacing:.13em;color:var(--accent)}.sub{color:var(--muted);font-size:13px;margin-top:5px}
button,input,textarea,select{font:inherit}button{cursor:pointer;border:1px solid #426653;background:#173629;color:#d9ffea;padding:11px 15px;border-radius:10px;font-weight:700}button.secondary{background:#172235;border-color:var(--line);color:#dce6f4}button:disabled{opacity:.45;cursor:not-allowed}
.hero{padding:34px 0 24px}.eyebrow{color:var(--accent);font-size:12px;font-weight:800;letter-spacing:.14em}h1{font-size:clamp(30px,5vw,48px);line-height:1.04;margin:10px 0}.lead{color:var(--muted);max-width:680px;line-height:1.65}
.grid{display:grid;grid-template-columns:repeat(12,1fr);gap:15px}.card{background:linear-gradient(145deg,#121c2b,#0e1521);border:1px solid var(--line);border-radius:17px;padding:19px;min-width:0}.wide{grid-column:span 8}.side{grid-column:span 4}.half{grid-column:span 6}.full{grid-column:span 12}
.card h2{font-size:17px;margin:0 0 8px}.muted{color:var(--muted);line-height:1.55}.stat{font-size:27px;font-weight:800;margin-top:12px}.pill{display:inline-block;border:1px solid #355b4a;color:var(--accent);padding:4px 9px;border-radius:99px;font-size:11px}
.field{display:grid;gap:6px;margin:10px 0}.field label{color:#b8c5d6;font-size:12px}.field input,.field textarea,.field select{width:100%;background:#0a111c;border:1px solid var(--line);color:#f5f7fb;border-radius:9px;padding:11px}.field textarea{min-height:80px;resize:vertical}
.row{display:flex;gap:9px;flex-wrap:wrap;align-items:center}.list{display:grid;gap:9px;margin-top:13px}.item{padding:12px;border:1px solid var(--line);border-radius:11px;background:#0b1320}.item strong{display:block}.item small{color:var(--muted)}
#workspace{display:none}.notice{padding:12px;border:1px solid #4c5669;border-radius:10px;color:#c5d1e0;margin:12px 0}.error{color:#ffb4b4}.empty{color:var(--muted);padding:18px;border:1px dashed var(--line);border-radius:11px}
@media(max-width:760px){.wide,.side,.half{grid-column:span 12}.shell{padding:18px 14px 40px}.top{align-items:flex-start}}
</style></head><body><main class="shell">
<header class="top"><div><div class="brand">TIMEŒ / APP</div><div class="sub">Temporal intelligence workspace</div></div><div class="row"><span id="sessionState" class="pill">SIGNED OUT</span><button id="signOut" class="secondary" style="display:none">Sign out</button></div></header>
<section class="hero"><p class="sub">Temporal intelligence for operations.</p><div class="eyebrow">INTELLIGENCE ACROSS TIME</div><h1>Understand events.<br>Explore what comes next.</h1><p class="lead">A secure workspace for historical analysis, scenario design and evidence-aware simulation. Start with TIMEŒ CHAMBER.</p></section>
<section id="login" class="card" style="max-width:520px"><h2>Sign in to TIMEŒ</h2><p class="muted">Use your existing TIMEŒ Supabase account. Your password is sent directly to Supabase Auth and is not stored by this page.</p>
<div class="field"><label>Email</label><input id="email" type="email" autocomplete="username" placeholder="you@example.com"></div>
<div class="field"><label>Password</label><input id="password" type="password" autocomplete="current-password" placeholder="Your password"></div>
<div class="row"><button id="signIn">Sign in</button><button id="signUp" class="secondary">Create account</button></div><p id="loginMsg" class="muted" role="status"></p></section>
<section id="workspace">
<div class="grid">
<article class="card wide"><div class="row" style="justify-content:space-between"><div><span class="pill">MODULE 01 · ACTIVE FOUNDATION</span><h2 style="margin-top:12px">TIMEŒ CHAMBER</h2><p class="muted">Create a chamber, add a scenario and record a simulation run.</p></div><div class="stat">01</div></div>
<div class="row"><button id="newChamber">＋ New chamber</button><button class="secondary" id="refresh">Refresh</button></div><div id="chambers" class="list"><div class="empty">Loading your chambers…</div></div></article>
<article class="card side"><span class="pill">SYSTEM STATUS</span><h2 style="margin-top:12px">Workspace health</h2><p class="muted">Authenticated access with owner-scoped database policies.</p><div id="health" class="notice">Checking session…</div><p class="muted">Forecast, causal and counterfactual modes remain gated until validated models are available.</p></article>
<article class="card half"><h2>Create a scenario</h2><p class="muted">Choose a chamber first, then describe the question you want to investigate.</p>
<div class="field"><label>Chamber</label><select id="scenarioChamber"><option value="">Select a chamber</option></select></div>
<div class="field"><label>Scenario name</label><input id="scenarioName" placeholder="e.g. Revenue decline investigation"></div>
<div class="field"><label>Analysis mode</label><select id="scenarioMode"><option value="historical">Historical analysis</option><option value="forecast">Forecast (model pending)</option><option value="causal">Causal investigation (model pending)</option><option value="counterfactual">Counterfactual (model pending)</option></select></div>
<div class="field"><label>Question / description</label><textarea id="scenarioDescription" placeholder="What happened, when, and what evidence is available?"></textarea></div><div class="field"><label>Timeline events (JSON array)</label><textarea id="scenarioEvents" placeholder='[{"type":"booking","timestamp":"2026-12-01T10:00:00Z"},{"type":"check-in","timestamp":"2026-12-02T15:00:00Z"}]'></textarea><small class="muted">Historical events only. TIMEŒ keeps synthetic event IDs, approved event types and valid timestamps; arbitrary event details are discarded.</small></div><button id="createScenario">Create scenario</button></article>
<article class="card half"><h2>Scenario workspace</h2><p class="muted">Select a scenario to review its records and queue a run.</p><div class="field"><label>Scenario</label><select id="scenarioSelect"><option value="">Select a scenario</option></select></div><button id="runScenario">Queue simulation run</button><div id="runResult" class="list"></div></article>
<article class="card full"><h2>Research integrity</h2><div class="grid"><div class="card half"><strong>Evidence labels</strong><p class="muted">Established · Supported · Inconclusive · Refuted · Theoretical · Experimental target · Speculative</p></div><div class="card half"><strong>Clear limitations</strong><p class="muted">A simulation does not change actual history. Correlation is not proof of causation. Outputs must include assumptions, provenance, uncertainty and limitations.</p></div></div></article>
</div></section><p id="globalMsg" class="muted" role="status"></p>
</main>
<script src="https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2"></script>
<script>
const SUPABASE_URL = {{ supabase_url|tojson }};
const SUPABASE_KEY = {{ supabase_key|tojson }};
const apiBase = '/timeoe/chamber';
let supabaseClient = null, accessToken = null, chamberCache = [], scenarioCache = [];
const el = id => document.getElementById(id);
function message(text, error=false){el('globalMsg').textContent=text;el('globalMsg').className=error?'error':''}
function setSession(on){el('login').style.display=on?'none':'block';el('workspace').style.display=on?'block':'none';el('signOut').style.display=on?'inline-block':'none';el('sessionState').textContent=on?'SIGNED IN':'SIGNED OUT'}
async function api(path, options={}){const response=await fetch(apiBase+path,{...options,headers:{'Content-Type':'application/json','Authorization':'Bearer '+accessToken,...(options.headers||{})}});const data=await response.json().catch(()=>({error:'Invalid server response'}));if(!response.ok)throw new Error(data.error||('Request failed: '+response.status));return data}
function option(select,label,value){const o=document.createElement('option');o.value=value;o.textContent=label;select.appendChild(o)}
async function loadChambers(){const data=await api('/chambers');chamberCache=data.items||[];const list=el('chambers');list.replaceChildren();el('scenarioChamber').replaceChildren();option(el('scenarioChamber'),'Select a chamber','');if(!chamberCache.length){list.innerHTML='<div class="empty">No chambers yet. Create your first TIMEŒ Chamber.</div>';return}
chamberCache.forEach(c=>{const item=document.createElement('div');item.className='item';const title=document.createElement('strong');title.textContent=c.title;const meta=document.createElement('small');meta.textContent=(c.status||'draft').toUpperCase()+' · Updated '+new Date(c.updated_at||c.created_at).toLocaleString();item.append(title,meta);list.appendChild(item);option(el('scenarioChamber'),c.title,c.id)});await loadScenarios()}
async function loadScenarios(){scenarioCache=[];el('scenarioSelect').replaceChildren();option(el('scenarioSelect'),'Select a scenario','');for(const c of chamberCache){const data=await api('/chambers/'+encodeURIComponent(c.id));for(const s of data.scenarios||[]){scenarioCache.push({...s,chamber_title:c.title});option(el('scenarioSelect'),c.title+' — '+s.name+' ('+s.mode+')',s.id)}}}
async function initialise(){const {data}=await supabaseClient.auth.getSession();accessToken=data.session?.access_token||null;if(!accessToken){setSession(false);return}setSession(true);el('health').textContent='Signed in · loading owner-scoped records';try{await loadChambers();el('health').textContent='Authenticated · CHAMBER API ready'}catch(e){el('health').textContent=e.message;message(e.message,true)}}
async function signIn(){el('loginMsg').textContent='Signing in…';try{const {data,error}=await supabaseClient.auth.signInWithPassword({email:el('email').value.trim(),password:el('password').value});if(error)throw error;accessToken=data.session.access_token;setSession(true);await loadChambers();el('health').textContent='Authenticated · CHAMBER API ready';el('loginMsg').textContent=''}catch(e){el('loginMsg').textContent=e.message}}
async function signUp(){el('loginMsg').textContent='Creating your account…';try{const email=el('email').value.trim(),password=el('password').value;if(!email||!password)throw new Error('Enter your email and choose a password.');if(password.length<8)throw new Error('Use a password with at least 8 characters.');const {data,error}=await supabaseClient.auth.signUp({email,password,options:{emailRedirectTo:'https://time-randy.vercel.app/'}});if(error)throw error;if(data.session?.access_token){accessToken=data.session.access_token;setSession(true);await loadChambers();el('health').textContent='Account created · authenticated';el('loginMsg').textContent=''}else{el('loginMsg').textContent='Account request submitted. Check your email for the verification link, then return here to sign in.'}}catch(e){el('loginMsg').textContent=e.message}}\nel('signIn').onclick=signIn;el('signUp').onclick=signUp;el('password').addEventListener('keydown',e=>{if(e.key==='Enter')signIn()});
el('signOut').onclick=async()=>{await supabaseClient.auth.signOut();accessToken=null;setSession(false);message('Signed out.')};
el('refresh').onclick=()=>loadChambers().then(()=>message('Workspace refreshed.')).catch(e=>message(e.message,true));
el('newChamber').onclick=async()=>{const title=prompt('Name your new TIMEŒ Chamber:');if(!title?.trim())return;try{await api('/chambers',{method:'POST',body:JSON.stringify({title:title.trim()})});await loadChambers();message('Chamber created.')}catch(e){message(e.message,true)}};
el('createScenario').onclick=async()=>{const chamberId=el('scenarioChamber').value,name=el('scenarioName').value.trim(),mode=el('scenarioMode').value,description=el('scenarioDescription').value.trim(),rawEvents=el('scenarioEvents').value.trim();if(!chamberId||!name){message('Select a chamber and enter a scenario name.',true);return}let events=[];if(rawEvents){try{events=JSON.parse(rawEvents)}catch(e){message('Timeline events must be valid JSON.',true);return}if(!Array.isArray(events)){message('Timeline events must be a JSON array.',true);return}}try{await api('/chambers/'+encodeURIComponent(chamberId)+'/scenarios',{method:'POST',body:JSON.stringify({name,mode,events,assumptions:description?[description]:[]})});await loadScenarios();message('Scenario created with '+events.length+' timeline event(s).')}catch(e){message(e.message,true)}};
el('runScenario').onclick=async()=>{const id=el('scenarioSelect').value;if(!id){message('Select a scenario first.',true);return}try{const data=await api('/scenarios/'+encodeURIComponent(id)+'/runs',{method:'POST',body:JSON.stringify({model_version:'timeoe-chamber-v1'})});el('runResult').textContent='';const box=document.createElement('div');box.className='item';const strong=document.createElement('strong');strong.textContent='Run status: '+data.item.status;const small=document.createElement('small');const traceStatus=data.hauntrace?.status||'unknown';small.textContent='HAUNTRACE: '+traceStatus+(data.hauntrace?.error?' · '+data.hauntrace.error:'')+(data.execution==='worker_invoked'?' · Worker invoked.':(data.worker_error?' · Worker invocation failed: '+data.worker_error:' · Worker pending.'));box.append(strong,small);el('runResult').append(box);if(traceStatus==='recorded'){const trace=await api('/scenarios/'+encodeURIComponent(id)+'/runs/'+encodeURIComponent(data.item.id)+'/trace');const details=document.createElement('pre');details.className='item';details.style.whiteSpace='pre-wrap';details.style.overflowWrap='anywhere';details.textContent=JSON.stringify(trace,null,2);el('runResult').append(details);message('Run recorded; HAUNTRACE trace retrieved successfully.')}else{message('Run recorded. HAUNTRACE did not record a trace: '+traceStatus+(data.hauntrace?.error?' — '+data.hauntrace.error:''),traceStatus!=='no_events')}}catch(e){message(e.message,true)}};
if(SUPABASE_URL&&SUPABASE_KEY&&window.supabase){supabaseClient=window.supabase.createClient(SUPABASE_URL,SUPABASE_KEY);initialise()}else{el('health').textContent='Supabase public configuration missing';el('loginMsg').textContent='The application administrator must configure Supabase URL and publishable key.'}
</script></body></html>
""", supabase_url=os.getenv("SUPABASE_URL",""), supabase_key=os.getenv("SUPABASE_PUBLISHABLE_KEY") or os.getenv("SUPABASE_ANON_KEY",""))

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080, debug=True)
