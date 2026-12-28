/* Local mock of LuCI view APIs: syntax, render, polling, settings save and max request. */
const fs=require('fs'),vm=require('vm'),assert=require('assert'),path=require('path');
const cfg=JSON.parse(fs.readFileSync(path.join(__dirname,'fanr4.json')));
let controls={};
for(const k of ['mode','manual_pwm','emergency_c','min_rpm','ntc_offsets_c','curve1','curve2']) controls[k]=cfg[k];
let configured=JSON.parse(JSON.stringify(controls)), lastSave, pollFn;
const status={ok:true,fresh:true,age:1,data:{connected:true,temperature_c:57,external_temperatures_c:{NTC1:41,NTC2:43},pwm_percent:[50,55],rpm:[1200,1400],mode:'auto',adc_enabled:true}};
function E(tag,attrs,children){return {tag,attrs:attrs||{},children:children||[],value:String((attrs||{}).value??''),textContent:'',disabled:false};}
const rpc={declare:function(x){return function(arg){
    if(x.method==='get_config')return Promise.resolve({ok:true,config:JSON.parse(JSON.stringify(configured))});
    if(x.method==='status')return Promise.resolve(status);
    if(x.method==='set_config'){lastSave=JSON.parse(arg);configured=lastSave;return Promise.resolve({ok:true});}
    return Promise.resolve({ok:true});
};}};
const ctx={rpc,E,view:{extend:o=>o},poll:{add:fn=>{pollFn=fn;}},ui:{addNotification:()=>{}},_:x=>x,console};
const source=fs.readFileSync(path.join(__dirname,'luci/root/www/luci-static/resources/view/fanr4/control.js'),'utf8');
const view=vm.runInNewContext('(function(){'+source+'})()',ctx);
function find(n,text){
 if(!n||typeof n!=='object')return null;
 if(n.tag==='button'&&n.children.includes(text))return n;
 for(let c of n.children||[]){const r=find(c,text);if(r)return r;}return null;
}
(async()=>{const page=view.render(await view.load());assert(page);assert(pollFn);await pollFn();
 const save=find(page,'Salva e applica');assert(save);save.attrs.click({currentTarget:save});
 await new Promise(r=>setTimeout(r,20));assert(lastSave.mode==='auto');
 const max=find(page,'Entrambe al 100%');assert(max);max.attrs.click({currentTarget:max});
 await new Promise(r=>setTimeout(r,20));assert(lastSave.mode==='manual');assert.deepStrictEqual(lastSave.manual_pwm,[100,100]);
 console.log('LuCI mock: render, poll, save and 100% button OK');
})().catch(e=>{console.error(e);process.exit(1);});
