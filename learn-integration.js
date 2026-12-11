(()=>{'use strict';
const STUDIO='https://pianist-studio-fay.lil-fay-1142.chatgpt.site',HOST='https://pianist-youtube-importer.onrender.com';
if(window.__pianistLearnLoaded||location.origin!==STUDIO)return;window.__pianistLearnLoaded=true;
const st=document.createElement('style');st.textContent=String.raw\`
#pls-learn,#pls-keys{font:700 12px system-ui;cursor:pointer;border-radius:10px;padding:9px 13px;border:1px solid #99c99a;background:#d5f497;color:#1c2b23}
#pls-keys{background:#20352f;border-color:#5a7466;color:#f0f5e7}
#pls-learn.pls-float,#pls-keys.pls-float{position:fixed;z-index:1400;right:14px;top:7px}#pls-keys.pls-float{right:159px}
#pls-backdrop{display:none;position:fixed;inset:56px 0 0;z-index:1800;background:#020709bf;padding:14px;backdrop-filter:blur(6px)}
#pls-backdrop.pls-open{display:flex;justify-content:flex-end}
#pls-dialog{width:min(1020px,100%);background:#101e21;border:1px solid #526b62;border-radius:16px;display:flex;flex-direction:column;overflow:hidden}
#pls-bar{flex-shrink:0;display:flex;justify-content:space-between;align-items:center;padding:12px 16px;color:#e4f7e7;font:750 14px system-ui;border-bottom:1px solid #456258}
#pls-close,#pls-keys-close{cursor:pointer;background:#273e38;border:1px solid #547a68;color:#e8f1e8;border-radius:8px;padding:7px}
#pls-frame{border:0;width:100%;flex:1;min-height:0}
#pls-live{display:none;position:fixed;z-index:1750;bottom:6px;left:50%;transform:translateX(-50%);width:min(1020px,calc(100vw - 16px));height:156px;border:1px solid #536a60;border-radius:13px;overflow:hidden;background:#0b1a1eeb;color:#e1f5e4;font:12px system-ui}
#pls-live.pls-open{display:flex;flex-direction:column}
#pls-live-head{display:flex;gap:12px;align-items:center;justify-content:space-between;padding:7px 12px;border-bottom:1px solid #344a42}#pls-live-head b{color:#d5f497}#pls-song{flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#pls-scroll{flex:1;overflow:auto hidden}#pls-piano{position:relative;width:936px;height:112px;margin:auto}
.pls-key{position:absolute;bottom:0;border-radius:0 0 3px 3px;box-sizing:border-box}
.pls-key.w{width:18px;height:110px;border:1px solid #a0b2a7;background:#f5fbef}.pls-key.b{width:12px;height:66px;z-index:2;background:#172527;border:1px solid #081013}
.pls-key.on-low{background:#8de3d0;box-shadow:0 0 15px #8de3d0b0}.pls-key.on-high{background:#f8d28c;box-shadow:0 0 15px #f8d28cb0}
@media(max-width:640px){#pls-backdrop{inset:0;padding:4px}#pls-learn.pls-float,#pls-keys.pls-float{top:60px}}
\`;document.head.appendChild(st);
const btn=(id,t)=>{const e=document.createElement('button');e.id=id;e.type='button';e.textContent=t;return e};
const learn=btn('pls-learn','♫ Learn the Song'),keysbtn=btn('pls-keys','◫ Show Keys');
function mount(){if(learn.isConnected&&keysbtn.isConnected)return;const anchor=[...document.querySelectorAll('button')].find(b=>/audio\s*to\s*piano|convert\s*&\s*play/i.test(b.textContent||'')&&b!==learn&&b!==keysbtn);if(anchor?.parentElement){anchor.parentElement.append(keysbtn,learn);learn.classList.remove('pls-float');keysbtn.classList.remove('pls-float')}else{document.body.append(keysbtn,learn);learn.classList.add('pls-float');keysbtn.classList.add('pls-float')}}mount();
const backdrop=document.createElement('div');backdrop.id='pls-backdrop',backdrop.setAttribute('aria-hidden','true');
const dialog=document.createElement('div');dialog.id='pls-dialog';dialog.setAttribute('role','dialog');dialog.setAttribute('aria-modal','true');
const bar=document.createElement('div');bar.id='pls-bar';bar.textContent='♫ Learn the Song';
const close=btn('pls-close','✕ Close');bar.append(close);
const frame=document.createElement('iframe');frame.id='pls-frame';frame.title='Piano lesson';frame.setAttribute('allow','autoplay; midi');
dialog.append(bar,frame);backdrop.append(dialog);document.body.append(backdrop);
const live=document.createElement('section');live.id='pls-live';live.innerHTML='<div id="pls-live-head"><b>LIVE KEYS</b><span id="pls-song">Waiting for the song</span></div><div id="pls-scroll"><div id="pls-piano"></div></div>';
const hide=btn('pls-keys-close','✕');live.querySelector('#pls-live-head').append(hide);document.body.append(live);
const piano=live.querySelector('#pls-piano'),scroll=live.querySelector('#pls-scroll'),keyEls=new Map(),blacks=[];let whites=0;
for(let n=21;n<=108;n++){let black=[1,3,6,8,10].includes(n%12),k=document.createElement('div');k.className='pls-key '+(black?'b':'w');k.style.left=(black?whites*18-6:whites*18)+'px';keyEls.set(n,k);if(black)blacks.push(k);else{piano.append(k);whites++}}piano.append(...blacks);
let pianoApp=null,piece=null,notes=[],events=[],cursor=0,counts=new Map(),lastTime=NaN,lessonOpen=false,keysOpen=false,frameReady=false,lastSent=null;
function app(){if(window.app?.piece)return window.app;for(const f of document.querySelectorAll('iframe')){if(f===frame)continue;try{if(f.contentWindow?.app?.piece)return f.contentWindow.app}catch(e){}}return null}
function score(p){let source=p.perf?.score?.notes,ns=Array.isArray(source)?source.map(n=>({midi:n.midi,time:n.start,duration:n.end-n.start,velocity:Math.round((n.velocity||.8)*127)})):(p.parsed?.midi?.tracks||[]).flatMap((t,i)=>(!p.tracks||p.tracks.includes(i))?(t.notes||[]).map(n=>({midi:n.midi,time:n.time,duration:n.duration,velocity:Math.round((n.velocity||.8)*127)})):[]);return ns.filter(n=>Number.isInteger(n.midi)&&n.midi>=21&&n.midi<=108&&Number.isFinite(n.time)&&n.time>=0&&Number.isFinite(n.duration)&&n.duration>0&&n.duration<=700).sort((a,b)=>a.time-b.time)}
function refresh(){const a=app();if(!a?.piece)return;pianoApp=a;if(a.piece===piece)return;piece=a.piece;notes=score(piece);events=[];for(const n of notes){events.push({t:n.time,n:n.midi,d:1},{t:n.time+n.duration,n:n.midi,d:-1})}events.sort((a,b)=>a.t-b.t||a.d-b.d);cursor=0;counts.clear();lastTime=NaN;lastSent=null;live.querySelector('#pls-song').textContent=(piece.title||'Your song')+' · '+notes.length+' notes';send()}
function midi(ns){let events=[];for(const n of ns.slice(0,85000)){let t=Math.round(n.time*960),end=Math.max(t+1,Math.round((n.time+n.duration)*960));events.push({t,s:144,p:n.midi,v:Math.max(1,Math.min(127,n.velocity||85))},{t:end,s:128,p:n.midi,v:0})}events.sort((a,b)=>a.t-b.t||a.s-b.s);const vlq=n=>{let o=[n&127];while(n>>=7)o.unshift((n&127)|128);return o},chunk=[0,255,81,3,7,161,32];let prev=0;for(const e of events){chunk.push(...vlq(e.t-prev),e.s,e.p,e.v);prev=e.t;if(chunk.length>6e6)throw Error('Too many notes')}chunk.push(0,255,47,0);const be=n=>[(n>>>24)&255,(n>>>16)&255,(n>>>8)&255,n&255];return new Uint8Array([77,84,104,100,0,0,0,6,0,0,0,1,1,224,77,84,114,107,...be(chunk.length),...chunk])}
function send(){if(!lessonOpen||!frameReady||piece===lastSent||!notes.length)return;try{const b=midi(notes);frame.contentWindow.postMessage({type:'PIANIST_LEARN_MIDI',bytes:b.buffer,name:piece.title||'Your piano song'},HOST);lastSent=piece}catch(e){console.warn('[Pianist Learn]',e)}}
function highlight(t){if(!Number.isFinite(t))return;if(!Number.isFinite(lastTime)||t<lastTime-.03||t>lastTime+2){cursor=0;counts.clear()}while(cursor<events.length&&events[cursor].t<=t){const e=events[cursor++],v=(counts.get(e.n)||0)+e.d;v>0?counts.set(e.n,v):counts.delete(e.n)}lastTime=t;for(const[n,k]of keyEls){k.classList.toggle('on-low',counts.has(n)&&n<60);k.classList.toggle('on-high',counts.has(n)&&n>=60)}if(counts.size){const q=[...counts.keys()].sort((a,b)=>a-b);scroll.scrollLeft=Math.max(0,((parseFloat(keyEls.get(q[0]).style.left)+parseFloat(keyEls.get(q[q.length-1]).style.left))/2)-scroll.clientWidth/2)}}
function openLesson(on){lessonOpen=on;backdrop.classList.toggle('pls-open',on);backdrop.setAttribute('aria-hidden',String(!on));if(on){refresh();if(!frame.src){frameReady=false;frame.src=HOST+'/learn?embed=1'}else send();close.focus()}else learn.focus()}
function showKeys(on){keysOpen=on;live.classList.toggle('pls-open',on);keysbtn.textContent=on?'◫ Hide Keys':'◫ Show Keys';if(on)refresh()}
learn.onclick=()=>openLesson(!lessonOpen);close.onclick=()=>openLesson(false);keysbtn.onclick=()=>showKeys(!keysOpen);hide.onclick=()=>showKeys(false);
backdrop.onclick=e=>{if(e.target===backdrop)openLesson(false)};
frame.addEventListener('load',()=>{frameReady=true;lastSent=null;send()});
window.addEventListener('message',e=>{if(e.origin===HOST&&e.source===frame.contentWindow&&e.data?.type==='PIANIST_LEARN_READY'){frameReady=true;lastSent=null;send()}});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&lessonOpen){e.preventDefault();openLesson(false)}},true);
setInterval(()=>{refresh();if(lessonOpen)send();if(!learn.isConnected)mount()},1000);
function tick(){if(keysOpen){refresh();highlight(Number(pianoApp?.t)||0)}requestAnimationFrame(tick)}requestAnimationFrame(tick);
window.PianistStudioLearn={showLesson:openLesson,showKeys,refresh};})();