'use strict';
'require view';
'require rpc';
'require poll';
'require ui';

var getConfig=rpc.declare({object:'oled_luci',method:'get_config'});
var status=rpc.declare({object:'oled_luci',method:'status'});
var setConfig=rpc.declare({object:'oled_luci',method:'set_config',params:['config']});
var service=rpc.declare({object:'oled_luci',method:'service',params:['action']});
function check(r) {
    if (!r || r.ok!==true) throw new Error(r && r.error || 'Operazione non riuscita');
    return r;
}
function btn(label,fn,style) {
    return E('button',{'type':'button','class':'cbi-button '+(style||'cbi-button-action'),
        'click':function(e) {
            var b=e.currentTarget;b.disabled=true;
            Promise.resolve().then(fn).catch(function(err){
                ui.addNotification(null,E('p',{},[String(err.message||err)]),'danger');
            }).finally(function(){b.disabled=false;});
        }},[label]);
}
function numberInput(v,min,max) {
    return E('input',{'class':'cbi-input-text','type':'number','min':min,'max':max,'step':1,'value':v,'style':'width:7em'});
}
function toggle(v) {
    var el=E('input',{'type':'checkbox'});el.checked=v;return el;
}
function field(name,desc,control) {
    return E('div',{'class':'cbi-value'},[
        E('label',{'class':'cbi-value-title'},[name]),
        E('div',{'class':'cbi-value-field'},[control, E('div',{'class':'cbi-value-description'},[desc])])
    ]);
}
function replace(node,children){
    while(node.firstChild)node.removeChild(node.firstChild);
    children.forEach(function(c){node.appendChild(c);});
}
function paint(canvas,frame,flip) {
    var ctx=canvas.getContext('2d');
    ctx.fillStyle='#061017';ctx.fillRect(0,0,128,64);
    if(typeof frame!=='string'||!(/^[0-9a-f]{2048}$/).test(frame))return;
    ctx.fillStyle='#87e8fa';
    for(var i=0;i<1024;i++){
        var b=parseInt(frame.slice(i*2,i*2+2),16);
        for(var bit=0;bit<8;bit++)if(b&(1<<bit)){
            var x=i%128,y=Math.floor(i/128)*8+bit;
            ctx.fillRect(flip?127-x:x,flip?63-y:y,1,1);
        }
    }
}
return view.extend({
    load:function(){return Promise.all([getConfig(),status()]);},
    render:function(data){
        var res=check(data[0]),c=res.config, labels=res.groups, order=c.order.slice(), enabled=c.enabled_groups.slice();
        var on=toggle(c.display_on), flip=toggle(c.flip), alert=toggle(c.prioritize_alerts);
        var contrast=numberInput(c.contrast,0,255), seconds=numberInput(c.page_seconds,2,120), refresh=numberInput(c.refresh_seconds,1,10);
        var mode=E('select',{'class':'cbi-input-select'},[
            E('option',{'value':'auto'},['Rotazione automatica']),
            E('option',{'value':'pinned'},['Pagina fissa'])]);
        mode.value=c.mode;
        var pin=E('select',{'class':'cbi-input-select','style':'max-width:100%'});
        var list=E('div'),pageLabel=E('strong',{},['In attesa']),state=E('p',{'class':'alert-message'},['In attesa dei dati']),
            applied=E('p',{},[]),canvas=E('canvas',{'width':128,'height':64,'aria-label':'Anteprima framebuffer OLED 128 per 64 pixel',
                'style':'width:100%;max-width:512px;aspect-ratio:2/1;border:8px solid #252a30;border-radius:8px;image-rendering:pixelated;background:#061017;box-sizing:border-box;'});
        var available=[], current=c.pinned_key||'', currentKey='', initialized=false, signature='';
        function options(items){
            var old=initialized?pin.value:current;
            var sig=JSON.stringify(items.map(function(x){return [x.key,x.title,x.group];}));
            if(initialized&&sig===signature)return;
            initialized=true;signature=sig;
            var choices=[E('option',{'value':''},['Seleziona pagina'])];
            var found=false;
            items.forEach(function(x){
                if(typeof x.key!=='string'||typeof x.title!=='string')return;
                if(x.key===old)found=true;
                choices.push(E('option',{'value':x.key},[x.title+' · '+x.key]));
            });
            if(old&&!found)choices.push(E('option',{'value':old},[old+' (non disponibile adesso)']));
            replace(pin,choices);pin.value=old;
        }
        function setNote(s){applied.textContent=s;}
        function renderOrder(){
            var rows=order.map(function(k,i){
                var ck=toggle(enabled.indexOf(k)>=0);
                ck.addEventListener('change',function(){
                    if(ck.checked&&enabled.indexOf(k)<0)enabled.push(k);
                    else if(!ck.checked)enabled=enabled.filter(function(x){return x!==k;});
                });
                function move(d){
                    var j=i+d;if(j<0||j>=order.length)return;
                    var tmp=order[j];order[j]=order[i];order[i]=tmp;renderOrder();
                }
                var up=btn('↑',function(){move(-1);}),down=btn('↓',function(){move(1);});
                up.disabled=i===0;down.disabled=i===order.length-1;
                return E('div',{'style':'display:flex;align-items:center;gap:8px;padding:4px 0;flex-wrap:wrap'},[
                    ck,E('span',{'style':'flex:1;min-width:12em'},[labels[k]||k]),up,down
                ]);
            });
            replace(list,rows);
        }
        renderOrder();options([]);
        function update(r){
            if(!r||!r.ok||!r.fresh||!r.data){
                state.textContent='Nessun dato recente: verificare oled-monitor.';
                pageLabel.textContent='—';paint(canvas,'',false);return;
            }
            var d=r.data;available=Array.isArray(d.items)?d.items:[];
            options(available);
            currentKey=d.page||'';pageLabel.textContent=d.title||d.page||'—';
            state.textContent=(d.hardware_ok?'I²C: ultimo aggiornamento senza errore':'I²C: non disponibile')+
                ' · '+(d.display_on?'Display richiesto acceso':'Display richiesto spento')+
                (d.alarm?' · '+d.alarm:'')+(d.config_error?' · '+d.config_error:'');
            paint(canvas,d.frame,d.flip);
        }
        function draft(){
            return {display_on:on.checked,contrast:Number(contrast.value),flip:flip.checked,
                page_seconds:Number(seconds.value),refresh_seconds:Number(refresh.value),mode:mode.value,
                pinned_key:pin.value,order:order.slice(),enabled_groups:enabled.slice(),prioritize_alerts:alert.checked};
        }
        function save(){
            if(!contrast.value.length||!seconds.value.length||!refresh.value.length)throw new Error('Compilare tutti i valori numerici');
            return setConfig(JSON.stringify(draft())).then(check).then(function(){setNote('Impostazioni salvate; applicate al prossimo ciclo del monitor.');});
        }
        function shift(d){
            if(!available.length)throw new Error('Nessuna pagina rilevata');
            var filtered=available.filter(function(x){return enabled.indexOf(x.group)>=0;}).sort(function(a,b){return order.indexOf(a.group)-order.indexOf(b.group);});
            if(!filtered.length)throw new Error('Nessuna pagina abilitata');
            var selected=mode.value==='auto'?currentKey:pin.value;
            var i=filtered.findIndex(function(x){return x.key===selected;});
            if(i<0)i=d>0?-1:0;
            pin.value=filtered[(i+d+filtered.length)%filtered.length].key;mode.value='pinned';
            return save();
        }
        update(data[1]);
        poll.add(function(){return status().then(update).catch(function(){update(null);});},2);
        return E('div',{},[
            E('h2',{},['OLED Monitor']),
            E('div',{'class':'cbi-section'},[
                E('h3',{},['Display in tempo reale']),state,
                E('div',{'style':'display:flex;flex-wrap:wrap;gap:18px;align-items:flex-start'},[
                    E('div',{'style':'width:100%;max-width:512px'},[canvas,E('p',{},[pageLabel]),E('p',{'class':'cbi-value-description'},['Anteprima dei pixel previsti, anche a display spento. Non verifica la luce fisica del pannello.'])]),
                    E('div',{},[btn('◀ Indietro',function(){return shift(-1);}), ' ',btn('Avanti ▶',function(){return shift(1);}),
                        E('p',{},[btn('Riprendi rotazione',function(){mode.value='auto';return save();})])])
                ])
            ]),
            E('div',{'class':'cbi-section'},[
                E('h3',{},['Display e rotazione']),
                field('Display acceso','Spegne solo il pannello; acquisizione e anteprima continuano.',on),
                field('Contrasto','0–255 (contrasto SSD1306, non percentuale di luminosità).',contrast),
                field('Rotazione 180°','Inverte l’orientamento del display.',flip),
                field('Modalità','La pagina fissa ritorna disponibile quando il relativo dispositivo ricompare.',mode),
                field('Pagina fissa','Scegli una pagina rilevata dal monitor.',pin),
                field('Tempo pagina (s)','2–120 secondi.',seconds),
                field('Aggiornamento (s)','1–10 secondi.',refresh),
                field('Priorità allarmi FanR4','Mostra l’allarme prima della rotazione quando il servizio segnala un problema.',alert)
            ]),
            E('div',{'class':'cbi-section'},[E('h3',{},['Pagine e ordine']),E('p',{},['Seleziona i gruppi da visualizzare, poi spostali con le frecce. Le pagine all’interno di ogni gruppo seguono l’inventario.']),list]),
            E('div',{'class':'cbi-section'},[
                btn('Salva impostazioni',save,'cbi-button-positive'),applied,
                E('h3',{},['Servizio OLED']),
                btn('Avvia',function(){return service('start').then(check);}), ' ',
                btn('Riavvia',function(){return service('restart').then(check);}), ' ',
                btn('Abilita avvio automatico',function(){return service('enable').then(check);})
            ])
        ]);
    },
    handleSaveApply:null,handleSave:null,handleReset:null
});
