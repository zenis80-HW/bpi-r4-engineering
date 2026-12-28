const fs=require('fs'),assert=require('assert'),path=require('path');
class Node{
 constructor(tag,attrs={},children=[]){this.tagName=tag;this.attrs=attrs||{};this.children=[];this.value=String(this.attrs.value??'');this.checked=false;this.disabled=false;this.textContent='';this.style={};this.width=attrs.width||800;this.height=attrs.height||280;if(!Array.isArray(children))children=[children];children.forEach(x=>this.appendChild(x));}
 appendChild(n){this.children.push(n);return n;}
 removeChild(n){this.children.splice(this.children.indexOf(n),1);}
 get firstChild(){return this.children[0];}
 addEventListener(ev,cb){this.attrs[ev]=cb;}
 getContext(){return {fillStyle:'',strokeStyle:'',clearRect(){},fillRect(){},beginPath(){},moveTo(){},lineTo(){},stroke(){},fillText(){},arc(){},fill(){}};}
}
const E=(t,a,c)=>new Node(t,a,c);
const cfg={cpu_warn:75,cpu_crit:85,ntc_warn:65,ntc_crit:75,ram_warn:90,conntrack_warn:85,disk_warn:90,fan_min_rpm:500,fan_min_pwm:35,expect_fan:false,watched_wans:[],alarm_samples:3,mm_id:'auto',optics_devices:[]};
const s={timestamp:Date.now()/1000,version:'1.0.0',cpu:{cpu:18,cpu0:10},cpu_temp_c:54,cpu_temp_source:'CPU/SoC',ram:{},memory:{used_pct:42,available:1000000000},conntrack:{count:100,max:10000,pct:1},load:[1,0.5,0.2],uptime_s:5000,alarms:[],links:[{name:'wan',rx_mbps:100,tx_mbps:50}],thermals:[],frequencies:[],disks:[],nvme:[],fan:{fresh:true,connected:true,mode:'auto',rpm:[1000,1200],pwm:[30,40],ntc1_c:42,ntc2_c:44},details:{network:{fresh:true,data:{interfaces:[{name:'wan',proto:'dhcp',device:'wan',up:true,ipv4:[],ipv6:[]}]}},wifi:{fresh:true,data:{radios:[]}},modem:{fresh:true,data:{available:true,bands:[]}},vpn:{fresh:true,data:{}},optics:{fresh:true,data:{ports:[]}}}};
const acfg={probe_wans:[],probe_targets:['1.1.1.1','9.9.9.9'],probe_interval:60,loss_warn:50,latency_warn_ms:150,probe_alarm_samples:3,nvme_mount:'',wifi_detail:true,mm_detail:true};
let saved=[],history=[],advancedSaved=[],pollFn;
const rpc={declare:x=>(...args)=>Promise.resolve(x.method==='get_advanced'?{ok:true,config:acfg}:x.method==='set_advanced'?(advancedSaved.push(JSON.parse(args[0])),{ok:true}):x.method==='get_config'?{ok:true,config:cfg}:x.method==='status'?{ok:true,fresh:true,data:s}:x.method==='set_config'?(saved.push(JSON.parse(args[0])),{ok:true}):x.method==='history'?(history.push(args),{ok:true,data:[[1700000000,40,41,42],[1700000030,41,42,43]],bucket_seconds:30}):{ok:true,events:[]})};
const ui={addNotification:(...args)=>{throw Error('Unexpected error '+args)}};
const poll={add:(fn)=>{pollFn=fn;}};
const view={extend:x=>x};
const code=fs.readFileSync(path.join(__dirname,'../root/www/luci-static/resources/view/bpi-health/dashboard.js'),'utf8');
const app=new Function('view','rpc','poll','ui','E',code)(view,rpc,poll,ui,E);
function find(n,tag,text){if(!(n instanceof Node))return; if(n.tagName===tag&&n.children.includes(text))return n;for(const c of n.children){const found=find(c,tag,text);if(found)return found;}}
const wait=()=>new Promise(r=>setImmediate(r));
async function click(dom,label){const x=find(dom,'button',label);assert(x,label);x.attrs.click({currentTarget:x});await wait();}
(async()=>{
 let dom=app.render(await app.load());assert(dom);assert(pollFn);await pollFn();
 for(const x of ['Rete e SFP','5G e Wi-Fi','VPN','Storico','Allarmi','Impostazioni'])await click(dom,x);
 assert(history.length);assert.equal(history[0][0],1);assert.deepEqual(JSON.parse(history[0][1]),['cpu.temp_c','fan.ntc1_c','fan.ntc2_c']);
 await click(dom,'Salva impostazioni');assert.deepEqual(saved[0],cfg);
 await click(dom,'Impostazioni avanzate');await click(dom,'Salva impostazioni avanzate');assert.deepEqual(advancedSaved[0],acfg);
 await click(dom,'Panoramica');await pollFn();
 console.log('LuCI mock: 8 sezioni, polling, grafico storico e salvataggio impostazioni OK');
})().catch(e=>{console.error(e);process.exit(1)});
