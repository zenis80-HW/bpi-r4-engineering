'use strict';
'require view';
'require rpc';
'require poll';
'require ui';

var getStatus = rpc.declare({object:'fanr4', method:'status'});
var getConfig = rpc.declare({object:'fanr4', method:'get_config'});
var setConfig = rpc.declare({object:'fanr4', method:'set_config', params:['config']});
var service = rpc.declare({object:'fanr4', method:'service', params:['action']});

function num(value, suffix, digits) {
    return typeof value === 'number' && Number.isFinite(value) ? value.toFixed(digits || 0) + suffix : '—';
}
function input(type, value, attrs) {
    return E('input', Object.assign({'type':type, 'value':value, 'class':'cbi-input-text'}, attrs || {}));
}
function button(label, fn, cls) {
    return E('button', {'class':'cbi-button '+(cls || 'cbi-button-action'), 'type':'button',
        'click':function(e) {
            var b=e.currentTarget;
            b.disabled=true;
            Promise.resolve().then(fn).catch(function(e) {
                ui.addNotification(null,E('p',{},[String(e.message || e)]),'danger');
            }).finally(function() {b.disabled=false;});
        }}, [label]);
}
function result(r) {
    if (!r || r.ok !== true) throw new Error(r && r.error || _('Operazione non riuscita'));
    return r;
}
function curveTable(points, title) {
    var values=points.map(function(p) {
        return [input('number',p[0],{min:0,max:120,step:0.1,style:'width:6em'}),
                input('number',p[1],{min:30,max:100,step:1,style:'width:6em'})];
    });
    var rows=[E('tr',{'class':'tr table-titles'},[
        E('th',{'class':'th'},[_('Temperatura °C')]),E('th',{'class':'th'},[_('PWM %')])
    ])].concat(values.map(function(p) {
        return E('tr',{'class':'tr'},[E('td',{'class':'td'},[p[0]]),E('td',{'class':'td'},[p[1]])]);
    }));
    return {element:E('div',{'style':'flex:1;min-width:220px'},[E('h4',{},[title]),E('table',{'class':'table'},rows)]),
        read:function(){return values.map(function(row){return row.map(function(i){return i.value.trim()===''?NaN:Number(i.value);});});}};
}

return view.extend({
    load:function(){return Promise.all([getConfig(),getStatus()]);},
    render:function(data){
        var config=result(data[0]).config;
        var mode=E('select',{'class':'cbi-input-select'},[
            E('option',{'value':'auto'},[_('Automatica - curve termiche')]),
            E('option',{'value':'manual'},[_('Manuale - protezioni attive')])
        ]);
        mode.value=config.mode;
        var pwm=config.manual_pwm.map(function(v){return input('number',v,{min:30,max:100,step:1});});
        var emergency=input('number',config.emergency_c,{min:40,max:90,step:0.1});
        var minrpm=input('number',config.min_rpm,{min:100,max:10000,step:1});
        var offsets=config.ntc_offsets_c.map(function(v){return input('number',v,{min:-20,max:20,step:0.1});});
        var c1=curveTable(config.curve1,_('Ventola 1 — dissipatore 1'));
        var c2=curveTable(config.curve2,_('Ventola 2 — dissipatore 2'));
        var cells={};
        function metric(name) {
            cells[name]=E('strong',{},['—']);return cells[name];
        }
        var state=E('p',{'class':'alert-message'},[_('In attesa di dati')]);
        var warning=E('p',{'style':'white-space:pre-wrap'},['']);
        var applied=E('p',{'role':'status'},['']);
        function update(s) {
            if(!s || !s.ok) {
                state.textContent=_('RPC non disponibile');warning.textContent='';return;
            }
            var d=s.data || {}, ext=d.external_temperatures_c || {}, rpm=d.rpm || [], out=d.pwm_percent || [];
            var fresh=s.fresh && d.connected;
            state.className=fresh?'alert-message success':'alert-message warning';
            state.textContent=fresh? _('Controller attivo — dati aggiornati') :
                _('Dati assenti, non aggiornati o controller non raggiungibile');
            warning.textContent=(d.warning || '')+(d.adc_enabled===false?' | '+_('Collaudo solo CPU, sonde NTC disabilitate'):'')+(s.age!=null?' | '+_('Età dati: ')+s.age+' s':'');
            cells.cpu.textContent=fresh? num(d.temperature_c,' °C',1):'—';
            cells.ntc1.textContent=fresh?num(ext.NTC1,' °C',1):'—';
            cells.ntc2.textContent=fresh?num(ext.NTC2,' °C',1):'—';
            cells.pwm1.textContent=fresh?num(out[0],' %'):'—';
            cells.pwm2.textContent=fresh?num(out[1],' %'):'—';
            cells.rpm1.textContent=fresh?num(rpm[0],' RPM'):'—';
            cells.rpm2.textContent=fresh?num(rpm[1],' RPM'):'—';
            cells.mode.textContent=fresh?(d.mode==='manual'?_('Manuale'):_('Automatica')):'—';
        }
        function nv(i){return i.value.trim()===''?NaN:Number(i.value);}
        function settings(){
            var out={mode:mode.value,manual_pwm:pwm.map(nv),emergency_c:nv(emergency),min_rpm:nv(minrpm),
                ntc_offsets_c:offsets.map(nv),curve1:c1.read(),curve2:c2.read()};
            var all=[out.emergency_c,out.min_rpm].concat(out.manual_pwm,out.ntc_offsets_c,out.curve1.flat(),out.curve2.flat());
            if(!all.every(Number.isFinite)) throw new Error(_('Tutti i campi numerici devono essere compilati'));
            return out;
        }
        function save(){
            return setConfig(JSON.stringify(settings())).then(result).then(function(){
                applied.textContent=_('Impostazioni salvate. Applicazione al prossimo ciclo del controller.');
            });
        }
        function maximum(){
            mode.value='manual';pwm.forEach(function(i){i.value=100;});
            // Do not save unrelated unsaved edits when the emergency button is used.
            return getConfig().then(result).then(function(r) {
                r.config.mode='manual';r.config.manual_pwm=[100,100];
                return setConfig(JSON.stringify(r.config)).then(result);
            }).then(function(){
                applied.textContent=_('Richiesta 100% salvata. Verificare PWM e RPM nella telemetria.');
            });
        }
        function field(label,el,info){return E('div',{'class':'cbi-value'},[
            E('label',{'class':'cbi-value-title'},[label]),
            E('div',{'class':'cbi-value-field'},[el,info?E('div',{'class':'cbi-value-description'},[info]):''])
        ]);}
        var table=E('table',{'class':'table'},[
            E('tr',{'class':'tr'},[E('th',{'class':'th'},[_('CPU')]),E('td',{'class':'td'},[metric('cpu')]),E('th',{'class':'th'},[_('Modalità')]),E('td',{'class':'td'},[metric('mode')])]),
            E('tr',{'class':'tr table-titles'},['Sensore','Temperatura','PWM comandato','Velocità'].map(function(t){return E('th',{'class':'th'},[_(t)]);})),
            E('tr',{'class':'tr'},[E('td',{'class':'td'},[_('Dissipatore 1')]),E('td',{'class':'td'},[metric('ntc1')]),E('td',{'class':'td'},[metric('pwm1')]),E('td',{'class':'td'},[metric('rpm1')])]),
            E('tr',{'class':'tr'},[E('td',{'class':'td'},[_('Dissipatore 2')]),E('td',{'class':'td'},[metric('ntc2')]),E('td',{'class':'td'},[metric('pwm2')]),E('td',{'class':'td'},[metric('rpm2')])])
        ]);
        update(data[1]);
        poll.add(function(){return getStatus().then(update).catch(function(){update(null);});},2);
        return E('div',{'class':'cbi-map'},[
            E('h2',{},[_('FanR4 — Controllo raffreddamento')]),
            E('div',{'class':'cbi-section'},[E('h3',{},[_('Telemetria')]),state,warning,table,
                E('div',{'style':'display:flex;gap:.5em;flex-wrap:wrap;margin-top:1em'},[
                    button(_('Avvia servizio'),function(){return service('start').then(result).then(function(){applied.textContent=_('Avvio richiesto');});}),
                    button(_('Riavvia servizio'),function(){return service('restart').then(result).then(function(){applied.textContent=_('Riavvio richiesto');});}),
                    button(_('Abilita all’avvio'),function(){return service('enable').then(result).then(function(){applied.textContent=_('Avvio automatico abilitato');});}),
                    button(_('Entrambe al 100%'),maximum,'cbi-button-positive')
                ])
            ]),
            E('div',{'class':'cbi-section'},[E('h3',{},[_('Regolazione')]),
                field(_('Modalità'),mode,_('Le protezioni rimangono attive anche in manuale.')),
                field(_('PWM manuale ventola 1 (%)'),pwm[0]),
                field(_('PWM manuale ventola 2 (%)'),pwm[1]),
                field(_('Temperatura emergenza (°C)'),emergency,_('CPU o uno dei dissipatori sopra soglia: entrambe al 100%. Validare la soglia per l’hardware.')),
                field(_('RPM minimi'),minrpm),
                field(_('Correzione NTC1 (°C)'),offsets[0]),
                field(_('Correzione NTC2 (°C)'),offsets[1]),
                E('div',{'style':'display:flex;flex-wrap:wrap;gap:1em'},[c1.element,c2.element]),
                button(_('Salva e applica'),save,'cbi-button-apply'),applied
            ])
        ]);
    },
    handleSaveApply:null,handleSave:null,handleReset:null
});
