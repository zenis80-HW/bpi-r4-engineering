const fs=require('fs'),assert=require('assert');
const path=require('path');
class Node{
 constructor(tag,attrs={},children=[]){this.tagName=tag;this.attrs=attrs||{};this.children=[];this.value=String(this.attrs.value??'');this.checked=false;this.disabled=false;this.textContent='';if(!Array.isArray(children))children=[children];children.forEach(x=>this.appendChild(x));}
 appendChild(n){this.children.push(n);return n;}
 removeChild(n){this.children.splice(this.children.indexOf(n),1);}
 get firstChild(){return this.children[0];}
 addEventListener(ev,cb){this.attrs[ev]=cb;}
 getContext(){return {fillStyle:'',fillRect:()=>{}};}
}
const E=(t,a,c)=>new Node(t,a,c);
const groups={system:'Sistema',fan:'Ventole',wan:'WAN'};
const config={display_on:true,contrast:48,flip:false,page_seconds:5,refresh_seconds:1,mode:'auto',pinned_key:'',order:Object.keys(groups),enabled_groups:Object.keys(groups),prioritize_alerts:true};
const state={ok:true,fresh:true,data:{frame:'00'.repeat(1024),title:'Sistema',page:'system',hardware_ok:true,display_on:true,items:[{key:'system',title:'Sistema',group:'system'},{key:'fan:1',title:'Ventola',group:'fan'}]}};
let saved=[],pollFn;
const rpc={declare:x=>(...args)=>Promise.resolve(x.method==='get_config'?{ok:true,config,groups}:x.method==='status'?state:x.method==='set_config'?(saved.push(JSON.parse(args[0])),{ok:true}):{ok:true})};
const ui={addNotification:(...args)=>{throw Error('Unexpected error '+args)}};
const poll={add:(fn)=>{pollFn=fn;}};
const view={extend:x=>x};
const code=fs.readFileSync(path.join(__dirname,'../root/www/luci-static/resources/view/oled/control.js'),'utf8');
const app=new Function('view','rpc','poll','ui','E',code)(view,rpc,poll,ui,E);
function find(n,tag,text){if(!(n instanceof Node))return; if(n.tagName===tag&&n.children.includes(text))return n;for(const c of n.children){const found=find(c,tag,text);if(found)return found;}}
(async()=>{let dom=app.render(await app.load()); assert(dom);assert(pollFn);await pollFn();
 const next=find(dom,'button','Avanti ▶');assert(next);next.attrs.click({currentTarget:next});
 await new Promise(r=>setImmediate(r));assert.equal(saved[0].mode,'pinned');assert.equal(saved[0].pinned_key,'fan:1');
 const resume=find(dom,'button','Riprendi rotazione');resume.attrs.click({currentTarget:resume});await new Promise(r=>setImmediate(r));assert.equal(saved[1].mode,'auto');
 console.log('LuCI mock: render, polling, pagina successiva e riprendi rotazione OK');
})().catch(e=>{console.error(e);process.exit(1)});
