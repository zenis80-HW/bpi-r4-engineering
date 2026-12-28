'use strict';
'require view';
'require rpc';
'require poll';
'require ui';

var getStatus=rpc.declare({object:'bpi_health',method:'status'});
var getConfig=rpc.declare({object:'bpi_health',method:'get_config'});
var getEvents=rpc.declare({object:'bpi_health',method:'events'});
var getHistory=rpc.declare({object:'bpi_health',method:'history',params:['hours','series']});
var saveConfig=rpc.declare({object:'bpi_health',method:'set_config',params:['config']});
var getAdvanced=rpc.declare({object:'bpi_health',method:'get_advanced'});
var saveAdvanced=rpc.declare({object:'bpi_health',method:'set_advanced',params:['config']});
var colors=['#1482c4','#d48315','#12a17a','#b367cf'];
function ok(r){if(!r||r.ok!==true)throw new Error(r&&r.error||'RPC non riuscita');return r;}
function n(v,u,d){return typeof v==='number'&&Number.isFinite(v)?v.toFixed(d==null?1:d)+(u||''):'N/D';}
function size(v){if(typeof v!=='number'||!Number.isFinite(v))return 'N/D';return (v/1073741824).toFixed(2)+' GiB';}
function text(v){return v===null||v===undefined||v===''?'N/D':String(v);}
function yes(v){return v===true?'UP':v===false?'DOWN':'N/D';}
function time(v){return typeof v==='number'?new Date(v*1000).toLocaleString():'N/D';}
function uptime(v){if(typeof v!=='number')return 'N/D';v=Math.floor(v);return Math.floor(v/86400)+'g '+Math.floor(v%86400/3600)+'h '+Math.floor(v%3600/60)+'m';}
function clear(el,children){while(el.firstChild)el.removeChild(el.firstChild);children.forEach(function(c){el.appendChild(c);});}
function button(label,fn,cls){return E('button',{'type':'button','class':'cbi-button '+(cls||'cbi-button-action'),'click':function(e){var b=e.currentTarget;b.disabled=true;Promise.resolve().then(fn).catch(function(err){ui.addNotification(null,E('p',{},[String(err.message||err)]),'danger');}).finally(function(){b.disabled=false;});}},[label]);}
function select(opts,val){var e=E('select',{'class':'cbi-input-select'},opts.map(function(x){return E('option',{'value':x[0]},[x[1]]);}));e.value=val;return e;}
function table(head,rows){
 if(!rows.length)return E('p',{},['Nessun dato disponibile.']);
 return E('div',{'style':'overflow-x:auto'},[E('table',{'class':'table'},[
   E('tr',{'class':'tr table-titles'},head.map(function(x){return E('th',{'class':'th'},[x]);}))
 ].concat(rows.map(function(row){return E('tr',{'class':'tr'},row.map(function(x){return E('td',{'class':'td'},[text(x)]);}));})))]);
}
function section(title,children){return E('div',{'class':'cbi-section'},[E('h3',{},[title])].concat(children));}
function card(label,value,detail){
 return E('div',{'style':'border:1px solid #9995;border-radius:8px;padding:12px;min-width:0;flex:1 1 155px'},[
   E('div',{'style':'font-size:.88em;opacity:.8'},[label]),
   E('strong',{'style':'font-size:1.55em;display:block;margin:6px 0;font-variant-numeric:tabular-nums'},[value]),
   E('div',{'style':'font-size:.8em;opacity:.8'},[detail||''])
 ]);
}
function grid(cards){return E('div',{'style':'display:flex;flex-wrap:wrap;gap:12px;margin:12px 0'},cards);}
function detail(s,k){var d=(s.details||{})[k];return d&&d.fresh&&d.data?d.data:{};}
function source(s,k){var d=(s.details||{})[k];return d&&d.fresh?'Aggiornato '+time(d.timestamp)+(d.error?' · '+d.error:''):'Non disponibile / obsoleto';}
function byLink(s,name){return (s.links||[]).find(function(x){return x.name===name;})||{};}
function makeOverview(s){
 var f=s.fan||{},cpu=s.cpu||{},mem=s.memory||{},ct=s.conntrack||{};
 var fc=f.fresh&&f.connected, rpm=f.rpm||[],pwm=f.pwm||[];
 var a=(s.alarms||[]);
 return [
   grid([card('CPU',n(cpu.cpu,'%',0),'Carico medio: '+(s.load||[]).map(function(v){return n(v,'',2);}).join(' / ')),
     card('Temperatura CPU/SoC',n(s.cpu_temp_c,' °C'),s.cpu_temp_source||'N/D'),
     card('RAM',n(mem.used_pct,'%',0),size(mem.available)+' disponibili'),
     card('Uptime',uptime(s.uptime_s),''),
     card('Conntrack',n(ct.pct,'%',0),n(ct.count,'',0)+' / '+n(ct.max,'',0)),
     card('Allarmi',s.timestamp?String(a.length):'N/D',!s.timestamp?'Collector non disponibile':(a.length?'Vedi la sezione Allarmi':'Nessun allarme rilevato dai controlli attivi'))]),
   section('Raffreddamento FanR4',[
     E('p',{},[fc?'Dati recenti · '+text(f.mode):'FanR4 non disponibile o dati obsoleti. Il monitor non invia comandi.']),
     grid([card('Dissipatore 1',fc?n(f.ntc1_c,' °C'):'N/D','Sonda di contatto'),card('Dissipatore 2',fc?n(f.ntc2_c,' °C'):'N/D','Sonda di contatto'),
           card('Ventola 1',fc?n(rpm[0],' RPM',0):'N/D',fc?'PWM '+n(pwm[0],'%',0):''),card('Ventola 2',fc?n(rpm[1],' RPM',0):'N/D',fc?'PWM '+n(pwm[1],'%',0):'')]),
     E('p',{},[fc&&f.warning?f.warning:''])
   ]),
   section('Temperature e frequenze Linux',[table(['Sensore','Tipo','Temperatura'],(s.thermals||[]).map(function(x){return [x.zone,x.type,n(x.temp_c,' °C')];})),
     table(['Core','Utilizzo','Frequenza'],Object.keys(cpu).filter(function(k){return k!=='cpu';}).map(function(k){
         var fq=(s.frequencies||[]).find(function(x){return x.core===k;});return [k,n(cpu[k],'%',0),fq?n(fq.mhz,' MHz',0):'N/D'];}))]),
   section('Servizi OpenWrt',[E('p',{},[source(s,'services')+' · Stato procd; non è un test funzionale del servizio.']),table(['Servizio','Istanze','In esecuzione'],(detail(s,'services').services||[]).map(function(x){return [x.name,x.instances,x.running];}))]),
   section('Storage',[table(['Mount','Device','Tipo','Totale','Disponibile','Usato'],(s.disks||[]).map(function(x){return [x.mount,x.device,x.type,size(x.total),size(x.free),n(x.used_pct,'%')];})),
      table(['Sensore NVMe','Temperatura'],(s.nvme||[]).map(function(x){return [x.sensor,n(x.temp_c,' °C')];}))])
 ];
}
function makeAdvancedWAN(s){
 var d=detail(s,'wan_probe'),m=d.mwan3||{},probes=d.probes||[];
 return [
  section('Disponibilità e qualità multi-WAN',[E('p',{},[source(s,'wan_probe')+' · ICMP IPv4 dal device WAN selezionato. Nessuna modifica alle route o alle policy. Jitter = differenza media fra RTT consecutivi.']),
   grid([card('WAN misurate',String(probes.filter(function(p){return typeof p.loss_pct==='number';}).length)+' / '+probes.length,'Target espliciti in Impostazioni avanzate'),card('mwan3',m.available?'Disponibile':'N/D','Stato passivo, non prova del percorso dei client')]),
   table(['WAN','Device','Risultato','RTT medio','Perdita','Jitter RTT'],probes.map(function(p){return [p.name,p.device,p.state,n(p.rtt_ms,' ms'),n(p.loss_pct,'%'),n(p.jitter_ms,' ms')];})),
   table(['WAN','Target IPv4','Stato','Pacchetti','RTT','Perdita'],probes.flatMap(function(p){return (p.targets||[]).map(function(t){return [p.name,t.target,t.state,t.sent==null?'N/D':t.received+'/'+t.sent,n(t.rtt_ms,' ms'),n(t.loss_pct,'%')];});})),
   E('p',{},['La mancata risposta ICMP può dipendere dal target o dal filtraggio. Non equivale necessariamente a WAN guasta.'])]),
  section('Routing e failover (osservazione)',[
   table(['Route IPv4 default'],(d.default_routes||[]).map(function(x){return [x];})),
   table(['Stato interfacce mwan3'],(m.interfaces||[]).map(function(x){return [x];})),
   table(['Policy IPv4 mwan3'],(m.policies||[]).map(function(x){return [x];}))])
 ];
}
function makeNetwork(s){
 var nd=detail(s,'network'),opt=detail(s,'optics');
 return [
  section('Interfacce logiche (netifd)',[E('p',{},[source(s,'network')+' · La route di default non prova il percorso effettivo delle policy multi-WAN.']),
    table(['Interfaccia','Protocollo','Device','Stato','Default IPv4/IPv6','IPv4','IPv6','RX Mb/s','TX Mb/s'],(nd.interfaces||[]).map(function(i){var l=byLink(s,i.device);return [i.name,i.proto,i.device,i.pending?'CONNECTING':yes(i.up),(i.default4?'4 ':'')+(i.default6?'6':''),i.ipv4.join(', '),i.ipv6.join(', '),n(l.rx_mbps,'',2),n(l.tx_mbps,'',2)];}))]),
  ...makeAdvancedWAN(s),
  section('Interfacce Linux',[E('p',{},['Traffico dei contatori kernel; errori e scarti cumulativi. Bridge/VLAN e porte possono contare lo stesso traffico.']),
    table(['Device','Link','Velocità','RX Mb/s','TX Mb/s','RX err','TX err','RX drop','TX drop'],(s.links||[]).map(function(x){return [x.name,x.carrier===null?text(x.state):yes(x.carrier),n(x.speed_mbps,' Mb/s',0),n(x.rx_mbps,'',2),n(x.tx_mbps,'',2),x.rx_errors,x.tx_errors,x.rx_drops,x.tx_drops];}))]),
  section('Ottica SFP/SFP+',[E('p',{},[text(opt.source)+' · '+source(s,'optics')]),
    table(['Porta','TX dBm (lane)','RX dBm (lane)','Temperatura','Vcc','Bias mA (lane)'],(opt.ports||[]).map(function(x){return [x.port,(x.tx_dbm||[]).map(function(v){return n(v,'',2);}).join(', '),(x.rx_dbm||[]).map(function(v){return n(v,'',2);}).join(', '),n(x.temp_c,' °C'),n(x.voltage_v,' V',2),(x.bias_ma||[]).map(function(v){return n(v,'');}).join(', ')];}))])
 ];
}
function makeAdvancedRadio(s){
 var mm=detail(s,'mm_detail'),at=detail(s,'at'),w=detail(s,'wifi_detail');
 return [
  section('Diagnostica Quectel / ModemManager',[
   E('p',{},[source(s,'mm_detail')+' · Informazioni MM già esposte; nessun IMEI, IMSI o ICCID incluso.']),
   grid([card('Modello',text(mm.model),text(mm.manufacturer)),card('Firmware',text(mm.revision),text(mm.state)),card('Tecnologie / bande',text(mm.access_technologies),text(mm.current_bands))]),
   E('p',{},['AT: '+text(at.reason)+' · '+source(s,'at')+' · Porta dedicata esplicita, disabilitata di default.']),
   table(['RAT','Stato','Banda','PCI','ARFCN','Cell ID','RSRP','RSRQ','SINR / codice LTE'],(at.cells||[]).map(function(x){return [x.rat,at.state,x.band,x.pci,x.arfcn,x.cell_id,x.rsrp,x.rsrq,x.sinr||x.sinr_code];})),
   table(['Carrier','ARFCN','Banda','Codice larghezza'],(at.carriers||[]).map(function(x){return [x.role,x.arfcn,x.band,x.bandwidth_code];})),
   grid([card('IMS configurato',text(at.ims_enabled),'Valore riportato da QCFG'),card('IMS stato',text(at.ims_status_code),'Codice firmware, verificare su RM502Q-GL')])]),
  section('Wi-Fi 7 / EHT / MLO',[
    E('p',{},[source(s,'wifi_detail')+' · Link ID riportati da iw, non inferiti. PHY rate ≠ throughput. Conteggi e contatori non sono necessariamente client/link unici.']),
    table(['Device','Link ID','EHT riportato','Larghezze MHz','RSSI medio','TX PHY Mb/s','RX PHY Mb/s','Retry cumulativi','TX falliti'],(w.interfaces||[]).map(function(x){return [x.device,(x.link_ids||[]).join(', '),x.eht_reported?'Sì':'N/D',(x.channel_widths||[]).join(', '),n(x.mean_signal_dbm,' dBm'),n(x.mean_tx_phy_mbps),n(x.mean_rx_phy_mbps),x.tx_retries,x.tx_failed];}))])
 ];
}
function makeRadio(s){
 var m=detail(s,'modem'),w=detail(s,'wifi');
 return [
  section('Modem 5G / LTE',[E('p',{},[text(m.source)+' · '+source(s,'modem')]),
   grid([card('Operatore',text(m.operator),text(m.registration)),card('Tecnologia',text(m.technology),'Dati esposti dal modem'),card('Qualità',n(m.quality_pct,'%',0),'Indicatore del backend')]),
   table(['Tecnologia','RSRP dBm','RSSI dBm','RSRQ dB','SINR dB','SNR dB'],(m.bands||[]).map(function(x){return [x.tech,n(x.rsrp),n(x.rssi),n(x.rsrq),n(x.sinr),n(x.snr)];})),
   E('p',{},['Nessun accesso QMI aggiuntivo. Il bridge OLED riutilizza le misure già acquisite; in alternativa ModemManager.'])]),
  ...makeAdvancedRadio(s),
  section('Wi-Fi (BE14 / altre radio)',[E('p',{},[source(s,'wifi')+' · Conteggi per interfaccia, non necessariamente client unici con MLO.']),
    table(['Device','SSID','Banda','Canale','Larghezza','Modalità PHY','Stazioni','RSSI medio dBm','RX Mb/s','TX Mb/s'],(w.radios||[]).map(function(x){
        var l=byLink(s,x.device);return [x.device,x.ssid,x.band,n(x.channel,'',0),n(x.bandwidth_mhz,' MHz',0),x.htmode,n(x.stations,'',0),n(x.mean_rssi_dbm),n(l.rx_mbps,'',2),n(l.tx_mbps,'',2)];
    }))])
 ];
}
function makeVPN(s){
 var v=detail(s,'vpn'),net=detail(s,'network'),oc=v.ocserv||{};
 return [
  section('VPN',[E('p',{},[source(s,'vpn')]),
    grid([card('OpenConnect server',oc.available?n(oc.clients,'',0):'N/D','Sessioni connesse (ocserv)'),card('OpenVPN',v.openvpn_available?String((v.openvpn||[]).filter(function(x){return x.running;}).length):'N/D','Processi in esecuzione, non verifica tunnel'),card('WireGuard',v.wireguard_available?String((v.wireguard||[]).length):'N/D','Interfacce con peer e handshake esposti')]),
    table(['Istanza OpenVPN','Processo'],(v.openvpn||[]).map(function(x){return [x.name,x.running?'RUN':'STOP'];})),
    table(['WireGuard','Peer','Handshake ≤180 s','Ultimo handshake'],(v.wireguard||[]).map(function(x){return [x.device,x.peers,x.recent,x.last_handshake_s===null?'N/D':uptime(x.last_handshake_s)];})),
    table(['OpenConnect client (netifd)','Device','Stato'],(net.interfaces||[]).filter(function(x){return x.proto==='openconnect';}).map(function(x){return [x.name,x.device,x.pending?'CONNECTING':yes(x.up)];})),
    E('p',{},['Handshake e stato del processo non dimostrano raggiungibilità end-to-end. Nessuna chiave o identità dei peer esposta.'])])
 ];
}
function draw(canvas,data,keys,unit,bucketSeconds){
 var ctx=canvas.getContext('2d'),W=canvas.width,H=canvas.height;
 ctx.clearRect(0,0,W,H);ctx.fillStyle='#182331';ctx.fillRect(0,0,W,H);
 var valid=[];data.forEach(function(row){row.slice(1).forEach(function(v){if(typeof v==='number'&&Number.isFinite(v))valid.push(v);});});
 ctx.font='14px sans-serif';ctx.fillStyle='#cbd5e1';
 if(!valid.length){ctx.fillText('In attesa di campioni storici',24,42);return;}
 var lo=Math.min.apply(null,valid),hi=Math.max.apply(null,valid);
 if(unit==='%'){lo=0;hi=100;}else{var pad=Math.max(1,(hi-lo)*.1);lo-=pad;hi+=pad;}
 if(lo===hi){lo-=1;hi+=1;}
 var l=72,r=W-20,t=20,b=H-40, minT=data[0][0],maxT=data[data.length-1][0];if(maxT===minT)maxT+=30;
 var x=function(v){return l+(v-minT)/(maxT-minT)*(r-l);}, y=function(v){return b-(v-lo)/(hi-lo)*(b-t);};
 for(var i=0;i<5;i++){var yy=t+(b-t)*i/4;ctx.strokeStyle='#344254';ctx.beginPath();ctx.moveTo(l,yy);ctx.lineTo(r,yy);ctx.stroke();ctx.fillStyle='#cbd5e1';ctx.fillText((hi-(hi-lo)*i/4).toFixed(1),5,yy+4);}
 ctx.fillText((maxT-minT>86400?new Date(minT*1000).toLocaleDateString():new Date(minT*1000).toLocaleTimeString().slice(0,5)),l,b+23);ctx.fillText((maxT-minT>86400?new Date(maxT*1000).toLocaleDateString():new Date(maxT*1000).toLocaleTimeString().slice(0,5)),r-80,b+23);
 var gap=Math.max(30,Number(bucketSeconds)||30)*1.5;
 keys.forEach(function(k,j){
    ctx.strokeStyle=colors[j];ctx.fillStyle=colors[j];ctx.lineWidth=2;ctx.beginPath();var last=null;
    data.forEach(function(row){var v=row[j+1];if(typeof v!=='number'||!Number.isFinite(v)){last=null;return;}
      if(last===null||row[0]-last>gap)ctx.moveTo(x(row[0]),y(v));else ctx.lineTo(x(row[0]),y(v));last=row[0];
    });ctx.stroke();
    if(data.length===1&&typeof data[0][j+1]==='number'){ctx.beginPath();ctx.arc(x(data[0][0]),y(data[0][j+1]),3,0,Math.PI*2);ctx.fill();}
 });
}
var PRESETS={
 temperature:{label:'Temperature CPU e dissipatori',unit:'°C',keys:['cpu.temp_c','fan.ntc1_c','fan.ntc2_c'],names:['CPU/SoC','Dissipatore 1','Dissipatore 2']},
 load:{label:'Utilizzo e conntrack',unit:'%',keys:['cpu.pct','ram.pct','conntrack.pct'],names:['CPU','RAM','Conntrack']},
 rpm:{label:'Velocità ventole',unit:'RPM',keys:['fan.rpm1','fan.rpm2'],names:['Ventola 1','Ventola 2']},
 pwm:{label:'PWM ventole',unit:'%',keys:['fan.pwm1','fan.pwm2'],names:['Ventola 1','Ventola 2']},
 radio:{label:'Potenza radio',unit:'dBm',keys:['modem.5g.rsrp','modem.lte.rsrp','modem.5g.rssi','modem.lte.rssi'],names:['5G RSRP','LTE RSRP','5G RSSI','LTE RSSI']},
 snr:{label:'Qualità radio',unit:'dB',keys:['modem.5g.rsrq','modem.5g.sinr','modem.lte.rsrq','modem.lte.sinr'],names:['5G RSRQ','5G SINR','LTE RSRQ','LTE SINR']}
};
return view.extend({
 load:function(){return Promise.all([getStatus(),getConfig(),getAdvanced()]);},
 render:function(result){
    var acfg=ok(result[2]).config,cfg=ok(result[1]).config, activeTab='overview', last={}, req=0,lastHist=0;
    var heading=E('p',{'class':'alert-message'},['In attesa dei dati']),
        live=E('div'),hist=E('div'),settings=E('div'),advanced=E('div'),events=E('div'),tabs=E('div',{'style':'display:flex;gap:8px;flex-wrap:wrap;margin:12px 0'});
    var range=select([['1','1 ora'],['6','6 ore'],['24','24 ore'],['168','7 giorni (NVMe)'],['720','30 giorni (NVMe)']],'1');
    var preset=select(Object.keys(PRESETS).map(function(k){return [k,PRESETS[k].label];}).concat([['traffic','Traffico interfaccia'],['wanrtt','WAN RTT e jitter'],['wanloss','WAN perdita ICMP'],['sfp','SFP potenza ottica (lane 1)']]),'temperature');
    var device=select([['','Nessuna interfaccia']],'');
    var canvas=E('canvas',{width:800,height:280,'aria-label':'Grafico storico delle metriche selezionate','style':'width:100%;height:auto;max-width:1000px;border-radius:6px;'});
    var legend=E('div'),stat=E('div'),histNote=E('p',{},['Storico in RAM, un campione ogni 30 secondi.']);
    function chartSpec(){
        if(['traffic','wanrtt','wanloss','sfp'].indexOf(preset.value)<0)return PRESETS[preset.value]||PRESETS.temperature;
        var d=device.value;if(!d)return null;
        if(preset.value==='wanrtt')return {unit:'ms',keys:['probe.'+d+'.rtt_ms','probe.'+d+'.jitter_ms'],names:['RTT '+d,'Jitter '+d]};
        if(preset.value==='wanloss')return {unit:'%',keys:['probe.'+d+'.loss_pct'],names:['Perdita '+d]};
        if(preset.value==='sfp')return {unit:'dBm',keys:['sfp.'+d+'.rx_dbm','sfp.'+d+'.tx_dbm'],names:['RX '+d,'TX '+d]};
        return {unit:'Mb/s',keys:['net.'+d+'.rx_mbps','net.'+d+'.tx_mbps'],names:['RX '+d,'TX '+d]};
    }
    function refreshHist(){
        var spec=chartSpec(),id=++req;
        device.disabled=['traffic','wanrtt','wanloss','sfp'].indexOf(preset.value)<0;
        if(!spec){draw(canvas,[],[],'');clear(legend,[]);clear(stat,[]);return Promise.resolve();}
        lastHist=Date.now();
        return getHistory(Number(range.value),JSON.stringify(spec.keys)).then(ok).then(function(r){
            if(id!==req)return;
            var data=Array.isArray(r.data)?r.data:[];
            draw(canvas,data,spec.keys,spec.unit,r.bucket_seconds);
            clear(legend,spec.names.map(function(name,i){return E('span',{'style':'display:inline-block;margin:8px 14px 8px 0'},[E('span',{'style':'display:inline-block;width:12px;height:12px;background:'+colors[i]+';margin-right:5px'}),name]);}));
            clear(stat,[table(['Serie','Ultimo ('+spec.unit+')','Min. visibile','Max. visibile'],spec.names.map(function(name,i){
                var values=data.map(function(row){return row[i+1];}).filter(function(v){return typeof v==='number'&&Number.isFinite(v);});
                return [name,n(data.length?data[data.length-1][i+1]:null),values.length?n(Math.min.apply(null,values)):'N/D',values.length?n(Math.max.apply(null,values)):'N/D'];
            }))]);
            histNote.textContent=(r.persistent?'Storico NVMe · campioni aggregati 5 min · ':'Storico volatile · campioni 30 s · ')+(r.bucket_seconds?'media su '+r.bucket_seconds+' s · ':'')+data.length+' punti disponibili. I valori assenti interrompono la linea.';
        }).catch(function(e){if(id===req){histNote.textContent='Storico non disponibile: '+String(e.message||e);draw(canvas,[],[],'');}});
    }
    [range,device].forEach(function(el){el.addEventListener('change',refreshHist);});
    preset.addEventListener('change',function(){updateDevices();return refreshHist();});
    clear(hist,[section('Grafici storici',[E('div',{'style':'display:flex;gap:10px;flex-wrap:wrap;align-items:center'},[preset,range,device,button('Aggiorna grafico',refreshHist)]),histNote,canvas,legend,stat])]);
    var fields=[
        ['cpu_warn','Avviso CPU/SoC (°C)',40,100],['cpu_crit','Critico CPU/SoC (°C)',45,105],
        ['ntc_warn','Avviso dissipatori (°C)',30,95],['ntc_crit','Critico dissipatori (°C)',35,100],
        ['ram_warn','Avviso RAM (%)',50,99],['conntrack_warn','Avviso conntrack (%)',50,99],['disk_warn','Avviso disco (%)',50,99],
        ['fan_min_rpm','RPM minimi',100,10000],['fan_min_pwm','Controllo RPM da PWM (%)',20,100],
        ['alarm_samples','Campioni consecutivi',1,12]
    ], inputs={};
    function field(name,control,help){return E('div',{'class':'cbi-value'},[E('label',{'class':'cbi-value-title'},[name]),E('div',{'class':'cbi-value-field'},[control,E('div',{'class':'cbi-value-description'},[help||''])])]);}
    var form=fields.map(function(f){var e=E('input',{'type':'number','class':'cbi-input-text','value':cfg[f[0]],'min':f[2],'max':f[3],'step':1,'style':'width:8em'});inputs[f[0]]=e;return field(f[1],e,'');});
    var expect=E('input',{'type':'checkbox'});expect.checked=cfg.expect_fan;
    var wans=E('input',{'type':'text','class':'cbi-input-text','value':cfg.watched_wans.join(', ')});
    var optics=E('input',{'type':'text','class':'cbi-input-text','value':cfg.optics_devices.join(', ')});
    var mm=E('input',{'type':'text','class':'cbi-input-text','value':cfg.mm_id});
    var saveNote=E('p',{},[]);
    function list(s){return s.split(',').map(function(x){return x.trim();}).filter(Boolean);}
    function save(){
        var d={};
        fields.forEach(function(f){if(!inputs[f[0]].value.trim())throw new Error('Compilare '+f[1]);d[f[0]]=Number(inputs[f[0]].value);});
        d.expect_fan=expect.checked;d.watched_wans=list(wans.value);d.optics_devices=list(optics.value);d.mm_id=mm.value.trim();
        return saveConfig(JSON.stringify(d)).then(ok).then(function(){saveNote.textContent='Impostazioni salvate. Applicazione al prossimo ciclo (circa 10 s).';});
    }
    clear(settings,[section('Soglie e sorgenti',[E('p',{},['Allarmi diagnostici: non comandano le ventole e non cambiano la rete. I dati non disponibili non sono considerati misure valide.'])].concat(form).concat([
        field('Segnala FanR4 assente',expect,'Abilitare dopo aver installato e collaudato la scheda.'),
        field('WAN da sorvegliare',wans,'Nomi logici netifd separati da virgola, es. wan, wwan; vuoto = nessun allarme WAN.'),
        field('Porte SFP per lettura diretta',optics,'Preferire bridge OLED; solo nomi device Linux, vuoto = nessuna interrogazione ethtool -m.'),
        field('ID ModemManager',mm,'auto = un solo modem; non usa QMI direttamente.'),
        button('Salva impostazioni',save,'cbi-button-positive'),saveNote
    ]))]);
    var storageStatus=E('div'),notifyStatus=E('div'),advNote=E('p'),ai={};
    function inputAdv(k,type){
        var e=E('input',{'type':type,'class':'cbi-input-text','value':Array.isArray(acfg[k])?acfg[k].join(', '):acfg[k]});
        if(type==='checkbox')e.checked=acfg[k];ai[k]=e;return e;
    }
    function advSave(){
        var v={};Object.keys(acfg).forEach(function(k){
            if(Array.isArray(acfg[k]))v[k]=list(ai[k].value);
            else if(typeof acfg[k]==='boolean')v[k]=ai[k].checked;
            else if(typeof acfg[k]==='number')v[k]=Number(ai[k].value);
            else v[k]=ai[k].value.trim();
        });
        return saveAdvanced(JSON.stringify(v)).then(ok).then(function(){acfg=v;advNote.textContent='Configurazione salvata. Applicazione al prossimo ciclo di raccolta.';});
    }
    clear(advanced,[
      section('Multi-WAN: misure attive opzionali',[
        field('WAN logiche (max 4)',inputAdv('probe_wans','text'),'Vuoto = disattivato. Esempio: wan, wwan; usare i nomi netifd.'),
        field('Target IPv4 (1–3)',inputAdv('probe_targets','text'),'Separati da virgola. Verranno inviati ping solo dopo aver selezionato WAN.'),
        field('Intervallo (s)',inputAdv('probe_interval','number'),'30–300 secondi; tre pacchetti per target.'),
        field('Perdita: avviso (%)',inputAdv('loss_warn','number'),'100% su tutti i target misurati = critico.'),
        field('RTT: avviso (ms)',inputAdv('latency_warn_ms','number'),'Avviso qualità, non modifica failover.'),
        field('Misure consecutive',inputAdv('probe_alarm_samples','number'),'2–10 cicli distinti, non polling della GUI.')]),
      section('Diagnostica radio',[field('Statistiche iw dettagliate',inputAdv('wifi_detail','checkbox'),'EHT / MLO dove disponibili.'),
        field('Dettagli ModemManager',inputAdv('mm_detail','checkbox'),'Solo proprietà già esposte da ModemManager.'),
        E('p',{},['AT opzionale: impostare /etc/bpi-health-at.json da SSH solo con porta dedicata, libera e non gestita da ModemManager.'])]),
      section('Storico persistente NVMe',[storageStatus,field('Mount NVMe',inputAdv('nvme_mount','text'),'Es. /mnt/nvme. Deve essere un mount reale ext4, f2fs o xfs. Vuoto = disabilitato. Retention 30 giorni.'),
        E('p',{},['Non viene montato né formattato alcun disco; i campioni vengono aggregati ogni 5 minuti.'])]),
      section('Notifiche',[notifyStatus,E('p',{},['Telegram e email opzionali: credenziali solo in /etc/bpi-health-notify.json (chmod 600). Syslog locale sempre disponibile; nessuna credenziale passa da LuCI.'])]),
      button('Salva impostazioni avanzate',advSave,'cbi-button-positive'),advNote]);
    function showEvents(){
        return getEvents().then(ok).then(function(r){
            clear(events,[section('Eventi recenti (in RAM)',[table(['Ora','Livello','Evento','Valore'],(r.events||[]).map(function(e){return [time(e.t),e.level==='ok'?'RIENTRATO':e.level,e.label,n(e.value)];}))])]);
        }).catch(function(){clear(events,[E('p',{},['Eventi non disponibili.'])]);});
    }
    function renderCurrent(){
        var s=last;
        if(activeTab==='overview')clear(live,makeOverview(s));
        if(activeTab==='network')clear(live,makeNetwork(s));
        if(activeTab==='radio')clear(live,makeRadio(s));
        if(activeTab==='vpn')clear(live,makeVPN(s));
        if(activeTab==='alerts')clear(live,[section('Allarmi attivi',[table(['Livello','Allarme','Valore','Ultima verifica','Dal'],(s.alarms||[]).map(function(a){return [a.level,a.label,n(a.value),a.observed?'Dati presenti':'Non verificato',time(a.t)];}))])]);
    }
    function changeTab(k){
        activeTab=k;live.style.display=(k==='history'||k==='settings'||k==='advanced')?'none':'';hist.style.display=k==='history'?'':'none';
        settings.style.display=k==='settings'?'':'none';advanced.style.display=k==='advanced'?'':'none';events.style.display=k==='alerts'?'':'none';
        renderCurrent();if(k==='history')return refreshHist();if(k==='alerts')return showEvents();
    }
    var nav=[['overview','Panoramica'],['network','Rete e SFP'],['radio','5G e Wi-Fi'],['vpn','VPN'],['history','Storico'],['alerts','Allarmi'],['settings','Impostazioni'],['advanced','Impostazioni avanzate']];
    clear(tabs,nav.map(function(x){return button(x[1],function(){return changeTab(x[0]);});}));
    var devSig='';
    function updateDevices(){
        var devs=(last.links||[]).map(function(x){return x.name;});
        if(preset.value==='wanrtt'||preset.value==='wanloss')devs=acfg.probe_wans||[];
        if(preset.value==='sfp')devs=(detail(last,'optics').ports||[]).map(function(x){return x.port;});
        var sig=devs.join('|');
        if(sig!==devSig){var before=device.value;clear(device,devs.map(function(d){return E('option',{'value':d},[d]);}));device.value=devs.indexOf(before)>=0?before:(devs[0]||'');devSig=sig;}
    }
    function update(r){
        if(!r||!r.ok||!r.fresh){heading.textContent='Collector non raggiungibile o dati obsoleti. Verifica bpi-health.';last={};renderCurrent();return;}
        last=r.data||{};heading.textContent='Ultima raccolta: '+time(last.timestamp)+' · '+(last.version||'')+(last.config_error?' · '+last.config_error:'');
        updateDevices();
        var st=detail(last,'storage'),nt=detail(last,'notifications');
        clear(storageStatus,[E('p',{},['Stato: '+text(st.state)+' · '+source(last,'storage')])]);
        clear(notifyStatus,[E('p',{},['Stato: '+text(nt.state)+' · '+source(last,'notifications')+' · Telegram: '+(nt.telegram?'attivo':'non attivo')+' · Email: '+(nt.email?'attivo':'non attiva')]),
          E('p',{},['Ultimo invio: '+Object.entries(nt.last_result||{}).map(function(x){return x.join(': ');}).join(', ')])]);
        renderCurrent();if(activeTab==='history'&&Date.now()-lastHist>30000)return refreshHist();
        if(activeTab==='alerts')return showEvents();
    }
    changeTab('overview');update(result[0]);
    poll.add(function(){return getStatus().then(update).catch(function(){update(null);});},5);
    return E('div',{},[E('h2',{},['BPI-R4 Health Monitor']),heading,tabs,live,hist,events,settings,advanced]);
 },
 handleSaveApply:null,handleSave:null,handleReset:null
});
