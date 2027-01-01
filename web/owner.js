var P=2n**255n-19n,Q=2n**252n+27742317777372353535851937790883648493n,D=((-121665n*pw(121666n,P-2n))%P+P)%P;
function md(a){return((a%P)+P)%P}function pw(b,e){var r=1n;b=md(b);while(e>0n){if(e&1n)r=r*b%P;b=b*b%P;e>>=1n}return r}
function add(p,q){var A=md((p[1]-p[0])*(q[1]-q[0])),B=md((p[1]+p[0])*(q[1]+q[0])),C=md(2n*p[3]*q[3]*D),Dd=md(2n*p[2]*q[2]),E=B-A,F=Dd-C,G=Dd+C,H=B+A;return[md(E*F),md(G*H),md(F*G),md(E*H)]}
function mul(s,p){var r=[0n,1n,1n,0n];while(s>0n){if(s&1n)r=add(r,p);p=add(p,p);s>>=1n}return r}
var GY=md(4n*pw(5n,P-2n)),I2=pw(2n,(P-1n)/4n);
function rx(y,sg){var x2=md((y*y-1n)*pw(D*y*y+1n,P-2n)),x=pw(x2,(P+3n)/8n);if(md(x*x-x2)!=0n)x=md(x*I2);return(x&1n)!=BigInt(sg)?P-x:x}
var GX=rx(GY,0),G=[GX,GY,1n,md(GX*GY)];
function le(b){var r=0n;for(var i=b.length-1;i>=0;i--)r=(r<<8n)|BigInt(b[i]);return r}
function tole(n,len){var o=[];for(var i=0;i<len;i++){o.push(Number(n&255n));n>>=8n}return o}
function comp(p){var zi=pw(p[2],P-2n),x=md(p[0]*zi),y=md(p[1]*zi);return tole(y|((x&1n)<<255n),32)}
var K512=[];(function(){var p=2,c=0;while(c<80){var ok=true;for(var i=2;i*i<=p;i++)if(p%i==0){ok=false;break}if(ok){K512.push(cbrt64(p));c++}p++}})();
function cbrt64(p){var n=BigInt(p),lo=0n,hi=1n<<72n;var t=n<<192n;while(lo<hi){var m=(lo+hi+1n)>>1n;if(m*m*m<=t)lo=m;else hi=m-1n}return lo&0xffffffffffffffffn}
function sqrt64(p){var t=BigInt(p)<<128n,lo=0n,hi=1n<<80n;while(lo<hi){var m=(lo+hi+1n)>>1n;if(m*m<=t)lo=m;else hi=m-1n}return lo&0xffffffffffffffffn}
var H512=[2,3,5,7,11,13,17,19].map(sqrt64),M=0xffffffffffffffffn;
function sha512(b){var l=b.length,n=Math.ceil((l+17)/128)*128,w=new Array(n).fill(0);for(var i=0;i<l;i++)w[i]=b[i];w[l]=128;var bl=BigInt(l)*8n;for(i=0;i<16;i++)w[n-1-i]=Number((bl>>BigInt(8*i))&255n);
var h=H512.slice(),R=function(x,k){return((x>>BigInt(k))|(x<<BigInt(64-k)))&M};
for(var o=0;o<n;o+=128){var m=[];for(i=0;i<16;i++){var v=0n;for(var j=0;j<8;j++)v=(v<<8n)|BigInt(w[o+i*8+j]);m.push(v)}
for(i=16;i<80;i++){var s0=R(m[i-15],1)^R(m[i-15],8)^(m[i-15]>>7n),s1=R(m[i-2],19)^R(m[i-2],61)^(m[i-2]>>6n);m.push((m[i-16]+s0+m[i-7]+s1)&M)}
var a=h.slice();for(i=0;i<80;i++){var S1=R(a[4],14)^R(a[4],18)^R(a[4],41),ch=(a[4]&a[5])^(~a[4]&M&a[6]),t1=(a[7]+S1+ch+K512[i]+m[i])&M,S0=R(a[0],28)^R(a[0],34)^R(a[0],39),mj=(a[0]&a[1])^(a[0]&a[2])^(a[1]&a[2]),t2=(S0+mj)&M;
a=[(t1+t2)&M,a[0],a[1],a[2],(a[3]+t1)&M,a[4],a[5],a[6]]}for(i=0;i<8;i++)h[i]=(h[i]+a[i])&M}
var out=[];for(i=0;i<8;i++)for(j=7;j>=0;j--)out.push(Number((h[i]>>BigInt(8*j))&255n));return out}
function edSign(seed,msg){var h=sha512(seed),a=le(h.slice(0,32));a=(a&((1n<<254n)-8n))|(1n<<254n);var A=comp(mul(a,G)),r=le(sha512(h.slice(32).concat(msg)))%Q,Rs=comp(mul(r,G)),s=(r+(le(sha512(Rs.concat(A,msg)))%Q)*a)%Q;return Rs.concat(tole(s,32))}
function utf8(s){return Array.from(new TextEncoder().encode(s))}
function hex(a){return a.map(function(x){return("0"+x.toString(16)).slice(-2)}).join("")}
function unhex(h){var o=[];for(var i=0;i<h.length;i+=2)o.push(parseInt(h.substr(i,2),16));return o}
function sign(key,action,to,urgent,text,ts,nonce,ttl){return hex(edSign(unhex(key),utf8([__DOMAIN__,action,to,urgent?"1":"0",String(ttl),text,String(ts),nonce].join("\n"))))}
var $=function(i){return document.getElementById(i)};
function store(k,v){try{if(v===null)localStorage.removeItem(k);else if(v===undefined)return localStorage.getItem(k)||"";else localStorage.setItem(k,v)}catch(e){}return""}
var KEYRE=/^[0-9a-f]{64}$/,QUICK={work:"Ask the PM for work now and take it (board.py say lead-agent), then keep a wait running.",
status:"Report your status in one board line: what you hold, what is done, what is blocked.",
wait:"Start a board wait now if none is running (board.py wait, in the background)."};
var DATA={agents:[],waits:null,control:{},ages:{}},AT=Date.now(),SEL="all",pokedAt={};
function keyNow(){return $("key").value.trim()}
function keyState(){var k=KEYRE.test(keyNow());$("keyok").textContent=k?"(saved)":"(needed before anything can be sent)";return k}
$("key").value=store("key");if(!keyState())$("setup").open=true;
$("auto").checked=store("auto")==="1";$("automin").value=store("automin")||"15";
function say(t,c){$("st").className=c||"";$("st").textContent=t}
function nonce(){var a=new Uint8Array(16);crypto.getRandomValues(a);return hex(Array.from(a))}
function api(path,body){var o={method:body?"POST":"GET",headers:{"Content-Type":"application/json"}};if(body)o.body=JSON.stringify(body);
return fetch(path,o).then(function(r){return r.json().then(function(j){return{ok:r.ok,j:j}})})}
function send(action,o){o=o||{};var to=o.to||$("to").value,text=o.text!==undefined?o.text:$("txt").value.trim(),urgent=o.urgent!==undefined?o.urgent:$("urg").checked,ttl=(action=="stop"||action=="pause")?Math.max(0,Math.min(1440,parseInt($("ttl").value)||0)):0,ts=Math.floor(Date.now()/1000),n=nonce();
if(action=="say"&&!text)return say("Write a message first.","bad");
if(!KEYRE.test(keyNow())){$("setup").open=true;$("key").focus();return say("Paste your 64-character owner key first.","bad")}
api(action=="say"?"/owner/say":"/owner/control",{agent:"owner",action:action,to:to,text:text,urgent:urgent,ts:ts,nonce:n,ttl:ttl,host:"owner page",sig:sign($("key").value.trim(),action,to,urgent,text,ts,n,ttl)})
.then(function(r){if(r.ok){say((o.label||action.toUpperCase())+" sent to "+to+" (#"+r.j.id+")"+(r.j.note?". "+r.j.note:""),"ok");if(action=="say"&&o.text===undefined)$("txt").value="";refresh()}else say("Refused: "+(r.j.error||"error"),"bad")})
.catch(function(){say("Board unreachable.","bad")})}
var POKE=__POKE__;
function poke(to){send("say",{to:to,text:POKE,urgent:true,label:"POKE"})}
function put(id,h){var e=$(id);if(e.getAttribute("data-h")!==h){e.innerHTML=h;e.setAttribute("data-h",h)}}
function esc(s){return String(s).replace(/[&<>"']/g,function(c){return"&#"+c.charCodeAt(0)+";"})}
function icon(n){return/(^|-)(pm|lead)($|-)/.test(n)?"\u{1F9ED}":/^windows|^win-/.test(n)?"\u{1FA9F}":/^mac/.test(n)?"\u{1F34E}":/^(omv|linux)/.test(n)?"\u{1F427}":/boardcode/.test(n)?"\u{1F9F0}":"\u{1F916}"}
function dur(s){if(s===null)return"?";s=Math.max(0,Math.floor(s));return s<60?s+"s":s<3600?Math.floor(s/60)+"m "+(s%60)+"s":s<86400?Math.floor(s/3600)+"h "+Math.floor(s%3600/60)+"m":Math.floor(s/86400)+"d "+Math.floor(s%86400/3600)+"h"}
function info(n){var a=DATA.ages&&DATA.ages[n],late=(Date.now()-AT)/1000,w=Array.isArray(DATA.waits)?DATA.waits.indexOf(n)>=0:null,c=DATA.control[n]||DATA.control.all;
var idle=a?a.acted+late:null,seen=a?a.seen+late:null,state=c?"held":idle!==null&&idle<120?"working":w?"listening":seen!==null&&seen>3600?"gone":w===null?"unknown":"deaf";
return{idle:idle,wait:w,ctl:c,state:state}}
var LABEL={working:"working, last action",listening:"waiting, idle",deaf:"no wait - open its chat, idle",gone:"gone, idle",unknown:"this board does not say, idle"};
function box(n){var i=info(n),id=esc(n),held=!!i.ctl;
return'<div class="box '+i.state+(SEL===n?" sel":"")+'" data-agent="'+id+'"><div class="top"><span class="ic" aria-hidden="true">'+icon(n)+'</span><span class="nm">'+id+'</span></div>'+
'<div class="idle" data-idle="'+id+'"></div><div class="mu">'+(held?esc(i.ctl.mode.toUpperCase())+(i.ctl.reason?": "+esc(i.ctl.reason):""):LABEL[i.state])+'</div>'+
'<div class="acts"><button data-poke="'+id+'">Poke</button><button data-msg="'+id+'">Message</button>'+(held?'<button data-do="resume" data-on="'+id+'">Resume</button>':'<button data-do="pause" data-on="'+id+'">Pause</button><button class="stop" data-do="stop" data-on="'+id+'">STOP</button>')+'</div></div>'}
var ORDER={held:0,deaf:1,listening:2,working:3,unknown:4,gone:5};
function paint(){if(!LOADED){put("roll",'<span class="mu">waiting for the board</span>');return}var names=DATA.agents.slice().sort(function(a,b){return ORDER[info(a).state]-ORDER[info(b).state]||a.localeCompare(b)});
var here=names.filter(function(n){return info(n).state!=="gone"}),gone=names.filter(function(n){return info(n).state==="gone"});
put("roll",here.length?here.map(box).join(""):'<span class="mu">nobody is connected</span>');put("gone",gone.map(box).join(""));
$("offline").hidden=!gone.length;$("offsum").textContent="Gone for over an hour ("+gone.length+")";
var count={};here.forEach(function(n){var s=info(n).state;count[s]=(count[s]||0)+1});
$("sum").textContent=here.length+" connected"+Object.keys(count).map(function(s){return", "+count[s]+" "+(s==="deaf"?"without a wait":s==="held"?"held":s)}).join("");
Array.prototype.forEach.call(document.querySelectorAll("[data-idle]"),function(e){e.textContent=dur(info(e.getAttribute("data-idle")).idle)});
var k=Object.keys(DATA.control);put2("ctl",k.length?k.map(function(x){var c=DATA.control[x];return"<div><b>"+esc(x)+"</b>: "+esc(c.mode.toUpperCase())+(c.until?" until "+new Date(c.until*1000).toLocaleTimeString():"")+(c.reason?" - "+esc(c.reason):"")+"</div>"}).join(""):"nobody")}
function put2(id,h){var e=$(id);if(e.innerHTML!==h)e.innerHTML=h}
function autoPoke(){if(!$("auto").checked||!KEYRE.test(keyNow()))return;var after=Math.max(5,parseInt($("automin").value)||15)*60;
DATA.agents.forEach(function(n){var i=info(n);if(i.state!=="listening"||i.idle===null||i.idle<after)return;if(pokedAt[n]&&Date.now()-pokedAt[n]<after*1000)return;pokedAt[n]=Date.now();poke(n)})}
var BUSY=0,LOADED=false;
function refresh(){if(BUSY&&Date.now()-BUSY<60000){if(Date.now()-BUSY>5000)$("sum").textContent="the board is slow to answer, still waiting";return}BUSY=Date.now();
api("/owner/state").then(function(r){BUSY=0;if(!r.ok){$("sum").textContent="the board answered with an error, retrying";return}LOADED=true;DATA=r.j;AT=Date.now();var cur=$("to").value,names=r.j.agents,
h='<option value="all">all agents</option>'+names.map(function(x){return'<option>'+esc(x)+'</option>'}).join("");if($("to").getAttribute("data-h")!==h){$("to").innerHTML=h;$("to").setAttribute("data-h",h);$("to").value=cur||"all"}paint();autoPoke()})
.catch(function(){BUSY=0;$("sum").textContent="board unreachable, retrying"})}
function select(n){SEL=n;$("to").value=n;paint()}
function arm(b){if(b.getAttribute("data-armed"))return true;var t=b.textContent;b.setAttribute("data-armed","1");b.className+=" armed";b.textContent="Sure?";
setTimeout(function(){b.removeAttribute("data-armed");b.className=b.className.replace(" armed","");b.textContent=t},3000);return false}
function click(e){var t=e.target.closest&&e.target.closest("button,[data-agent]");if(!t)return;var g=function(a){return t.getAttribute(a)};
if(g("data-poke"))return poke(g("data-poke"));
if(g("data-msg")){select(g("data-msg"));$("txt").focus();return}
if(g("data-do")){if(g("data-do")==="stop"&&!arm(t))return;return send(g("data-do"),{to:g("data-on"),text:""})}
if(g("data-agent"))select(g("data-agent"))}
$("roll").onclick=click;$("gone").onclick=click;
document.querySelector(".panel").addEventListener("click",function(e){var q=e.target.getAttribute&&e.target.getAttribute("data-quick");if(q)send("say",{text:QUICK[q],urgent:true,label:"Message"})});
$("to").onchange=function(){SEL=$("to").value;paint()};
$("send").onclick=function(){send("say")};$("poke").onclick=function(){poke($("to").value)};
$("pokeidle").onclick=function(){var l=DATA.agents.filter(function(n){return info(n).state==="listening"});if(!l.length)return say("No agent is idle with a wait open.","mu");l.forEach(poke)};
$("stop").onclick=function(){if($("to").value!=="all"||arm(this))send("stop")};$("pause").onclick=function(){send("pause")};$("resume").onclick=function(){send("resume")};
$("txt").onkeydown=function(e){if(e.key==="Enter"&&(e.ctrlKey||e.metaKey))send("say")};
function keep(){if(keyState()){store("key",keyNow());return true}return false}
$("key").oninput=function(){if(keep())say("Key saved in this browser.","ok")};
$("save").onclick=function(){if(keep())say("Saved in this browser.","ok");else say("That is not a 64-character key.","bad")};
$("forget").onclick=function(){store("key",null);$("key").value="";keyState();say("Forgotten.","ok")};
$("auto").onchange=function(){store("auto",$("auto").checked?"1":"0");autoPoke()};$("automin").onchange=function(){store("automin",$("automin").value)};
refresh();setInterval(refresh,5000);setInterval(paint,1000);
