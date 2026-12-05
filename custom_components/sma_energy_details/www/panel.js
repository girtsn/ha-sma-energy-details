// Versioned managed sidebar. Native Lovelace card configs, no third-party cards.
const VERSION = import.meta.url.match(/\/assets\/([^/]+)\//)?.[1] || "0.1.0";
const TAG = "sma-energy-details-v" + VERSION.replace(/\./g,"-");
const el = (tag, text, cls) => {const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;};
const fmt = n => Number(n).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2});
const timeout = (p, ms=6000) => Promise.race([p,new Promise((_,reject)=>setTimeout(()=>reject(new Error("Native dashboard cards not loaded")),ms))]);
async function cardHelpers(){
  if(!window.loadCardHelpers){
    // Best-effort bootstrap; fallback is to open a normal HA dashboard once.
    await timeout(customElements.whenDefined("partial-panel-resolver"));
    const resolver=document.createElement("partial-panel-resolver");
    const getRoutes=resolver._getRoutes||resolver.getRoutes;
    const route=getRoutes?.call(resolver,[{component_name:"lovelace",url_path:"sma-native-loader"}]);
    await timeout(Promise.resolve(route?.routes?.["sma-native-loader"]?.load?.()));
  }
  if(!window.loadCardHelpers)throw new Error("Open your normal Home Assistant dashboard once, then return and retry.");
  return timeout(window.loadCardHelpers());
}
class SMAEnergyDetails extends HTMLElement {
  constructor(){
    super();this.attachShadow({mode:"open"});this._active="overview";this._cards=[];this._epoch=0;
    this.shadowRoot.innerHTML='<style>:host{display:block;color:var(--primary-text-color);font-family:Roboto,sans-serif}header{display:flex;align-items:center;gap:12px;padding:12px 20px;border-bottom:1px solid var(--divider-color)}h1{font-size:21px;margin:0;font-weight:500}small,.muted{color:var(--secondary-text-color);font-size:13px}nav{display:flex;gap:4px;overflow-x:auto;border-bottom:1px solid var(--divider-color);padding:0 12px}button{background:transparent;color:var(--primary-text-color);border:0;border-bottom:3px solid transparent;padding:12px 15px;cursor:pointer;font:inherit;white-space:nowrap}button.active{color:var(--primary-color);border-bottom-color:var(--primary-color);font-weight:600}button.action{background:var(--primary-color);color:var(--text-primary-color,white);border-radius:8px;border:0;margin:12px 0}button:disabled{opacity:.5;cursor:default}.content{padding:16px;max-width:1700px;margin:auto}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,390px),1fr));gap:12px;align-items:start}.card{background:var(--ha-card-background,var(--card-background-color));border:1px solid var(--divider-color);border-radius:12px;padding:16px}.meter{max-width:680px;margin:auto}.dates{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}label{display:flex;flex-direction:column;gap:6px;color:var(--secondary-text-color);font-size:13px}input{font:inherit;color:var(--primary-text-color);background:var(--secondary-background-color);border:1px solid var(--divider-color);border-radius:6px;padding:10px;min-width:0}table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}td{padding:8px 0;border-bottom:1px solid var(--divider-color)}td:last-child{text-align:right}h2{font-size:18px;margin:0 0 16px}.total{font-size:34px;font-weight:600;font-variant-numeric:tabular-nums;margin:4px 0 12px}.error{color:var(--error-color,#b00020);white-space:pre-wrap}p{line-height:1.45}ha-menu-button{flex:none}</style><header><ha-menu-button></ha-menu-button><h1>SMA Energy Details</h1><small>v'+VERSION+'</small></header><nav></nav><main class="content"></main>';
  }
  set hass(v){this._hass=v;const menu=this.shadowRoot.querySelector("ha-menu-button");menu.hass=v;menu.narrow=this._narrow;for(const card of this._cards)card.hass=v;if(this.isConnected&&!this._model&&!this._loading&&!this._failed)this._load();}
  set narrow(v){this._narrow=v;this.shadowRoot.querySelector("ha-menu-button").narrow=v;}
  connectedCallback(){if(this._hass&&!this._model&&!this._loading)this._load();}
  disconnectedCallback(){this._epoch++;this._loading=false;this._cards=[];this._model=null;this._failed=false;}
  get main(){return this.shadowRoot.querySelector("main");}
  async _load(){
    this._failed=false;this._loading=true;const epoch=++this._epoch;this.main.replaceChildren(el("p","Loading SMA sensor mappings…","muted"));
    try{
      const data=await this._hass.callWS({type:"sma_energy_details/dashboard"});
      if(epoch!==this._epoch||!this.isConnected)return;
      this._model=data;this._loading=false;this._drawNav();this._render();
    }catch(e){if(epoch===this._epoch){this._failed=true;this.main.replaceChildren(el("p",e.message||String(e),"error"));const retry=el("button","Retry","action");retry.onclick=()=>this._load();this.main.append(retry);}}
    finally{if(epoch===this._epoch)this._loading=false;}
  }
  _drawNav(){
    const nav=this.shadowRoot.querySelector("nav");nav.replaceChildren();
    const tabs=[...this._model.tabs,...(this._model.greenmeter?[{id:"greenmeter",title:"GreenMeter"}]:[])];
    if(!tabs.some(t=>t.id===this._active))this._active=tabs[0].id;
    for(const t of tabs){const b=el("button",t.title,t.id===this._active?"active":"");b.type="button";b.setAttribute("aria-selected",String(t.id===this._active));b.onclick=()=>{this._active=t.id;this._drawNav();this._render();};nav.append(b);}
  }
  async _render(){
    const epoch=++this._epoch;this._cards=[];this.main.replaceChildren();
    this.main.append(this._exportControl());
    if(this._active==="greenmeter"){this._meter();return;}
    const tab=this._model.tabs.find(t=>t.id===this._active);
    const grid=el("div",undefined,"grid");this.main.append(grid);
    let helpers;
    try{helpers=await cardHelpers();}catch(e){if(epoch!==this._epoch)return;
      const warning=el("div",undefined,"card");warning.append(el("p","Native card initialization failed. Open a normal Home Assistant dashboard once and retry. GreenMeter works independently.","error"));const retry=el("button","Retry","action");retry.onclick=()=>this._render();warning.append(retry);this.main.prepend(warning);
    }
    if(epoch!==this._epoch)return;
    for(const entry of tab.cards){
      const wrapper=el("div");grid.append(wrapper);
      if(helpers&&entry.config.entities.length){
        try{
          const card=await helpers.createCardElement(entry.config);
          if(epoch!==this._epoch)return;
          card.hass=this._hass;this._cards.push(card);wrapper.append(card);
        }catch(e){wrapper.append(el("div",entry.config.title+": "+(e.message||String(e)),"card error"));}
      }else{
        const fallback=el("div",undefined,"card");fallback.append(el("h2",entry.config.title));
        if(entry.config.type==="entities"){const table=el("table");for(const item of entry.config.entities){const state=this._hass.states[item.entity];const tr=el("tr");tr.append(el("td",item.name),el("td",state?state.state+" "+(state.attributes.unit_of_measurement||""):"Unavailable"));table.append(tr);}fallback.append(table);}
        else fallback.append(el("p","Chart unavailable until native cards and mapped sensors are loaded.","muted"));
        wrapper.append(fallback);
      }
      if(entry.missing.length)wrapper.append(el("p","Not mapped: "+entry.missing.join(", "),"muted"));
    }
  }
  _exportControl(){
    const box=el("section",undefined,"card");box.style.marginBottom="12px";
    box.append(el("h2","Diagnostic JSON export"));
    const today=this._today(),d=new Date(today+"T00:00:00Z");d.setUTCDate(d.getUTCDate()-6);
    this._exportDates??={start_date:d.toISOString().slice(0,10),end_date:today};
    const dates=el("div",undefined,"dates");for(const [key,title] of [["start_date","First day"],["end_date","Last day (inclusive)"]]){
      const label=el("label",title),input=el("input");input.type="date";input.max=today;input.value=this._exportDates[key];
      input.onchange=()=>{this._exportDates[key]=input.value;};input.disabled=!!this._exportBusy;input.dataset.exportDate="";label.append(input);dates.append(label);
    }
    const button=el("button",this._exportBusy?"Preparing JSON export…":"Download JSON","action");button.type="button";button.disabled=!!this._exportBusy;button.dataset.exportButton="";
    button.onclick=()=>this._downloadJson();const status=el("p",this._exportMessage||"","muted");status.dataset.exportStatus="";status.setAttribute("role","status");
    box.append(dates,button,status,el("small","Export dates apply to all diagnostic tabs, not the native chart windows or GreenMeter reading dates."));return box;
  }
  _exportStatus(message,busy){
    this._exportBusy=busy;this._exportMessage=message;
    for(const node of this.shadowRoot.querySelectorAll("[data-export-date],[data-export-button]"))node.disabled=busy;
    for(const node of this.shadowRoot.querySelectorAll("[data-export-button]"))node.textContent=busy?"Preparing JSON export…":"Download JSON";
    for(const node of this.shadowRoot.querySelectorAll("[data-export-status]"))node.textContent=message;
  }
  async _downloadJson(){
    if(this._exportBusy)return;
    const dates={...this._exportDates};this._exportStatus("Preparing JSON export…",true);
    try{
      const data=await this._hass.callWS({type:"sma_energy_details/export",...dates});
      const ids=data.categorical_ids||[];delete data.categorical_ids;data.events={};
      if(ids.length){try{data.events=await this._hass.callWS({type:"history/history_during_period",start_time:data.period.start,end_time:data.period.observed_end_exclusive,entity_ids:ids,include_start_time_state:true,significant_changes_only:true,minimal_response:true,no_attributes:true});data.coverage.raw_history_status="fulfilled";}catch(e){data.coverage.raw_history_status="rejected";}}
      else data.coverage.raw_history_status="not_requested";
      if(this._lastGreenMeter)data.greenmeter_separate_calculation=this._lastGreenMeter;
      const filename="sma-energy-details_"+dates.start_date+"_to_"+dates.end_date+".json";
      const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:"application/json"})),a=document.createElement("a");a.href=url;a.download=filename;document.body.append(a);
      try{a.click();}finally{a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);}
      this._exportStatus("Download started: "+filename,false);
    }catch(e){this._exportStatus("Export failed: "+String(e?.message||e),false);}
  }
  _today(){
    const parts=new Intl.DateTimeFormat("en-CA",{timeZone:this._model.timezone,year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(new Date());
    const get=t=>parts.find(p=>p.type===t).value;return get("year")+"-"+get("month")+"-"+get("day");
  }
  _meter(){
    const box=el("section",undefined,"card meter");box.append(el("h2","GreenMeter reference"));
    const dates=el("div",undefined,"dates");
    const d=new Date(this._today()+"T00:00:00Z");d.setUTCDate(d.getUTCDate()-1);
    const endDefault=d.toISOString().slice(0,10);
    d.setUTCDate(d.getUTCDate()-29);
    const startDefault=d.toISOString().slice(0,10);
    const inputs={};
    for(const [key,title,def] of [["start_date","First day",startDefault],["end_date","Last day (inclusive)",endDefault]]){
      const l=el("label",title),input=el("input");input.type="date";input.max=endDefault;input.value=this._dates?.[key]||def;
      inputs[key]=input;l.append(input);dates.append(l);
    }
    box.append(dates,el("p","Both selected dates are included, as in the Home Assistant Energy dashboard ("+this._model.timezone+"). For meter verification, select the previous reading date through the day before the current reading. Completed days only (through yesterday).","muted"));
    const btn=el("button","Calculate","action");btn.type="button";box.append(btn);
    const out=el("div");box.append(out);out.setAttribute("aria-live","polite");this.main.append(box);
    const invalidate=()=>{this._dates={start_date:inputs.start_date.value,end_date:inputs.end_date.value};out.replaceChildren();};
    for(const input of Object.values(inputs))input.addEventListener("change",invalidate);
    btn.onclick=async()=>{
      const payload={start_date:inputs.start_date.value,end_date:inputs.end_date.value};this._dates=payload;
      if(!payload.start_date||!payload.end_date||payload.start_date>payload.end_date||payload.end_date>endDefault){out.replaceChildren(el("p","Select a valid inclusive range ending yesterday or earlier.","error"));return;}
      out.replaceChildren(el("p","Reading long-term statistics…","muted"));btn.disabled=true;Object.values(inputs).forEach(i=>i.disabled=true);
      try{
        const r=await this._hass.callWS({type:"sma_energy_details/calculate",...payload});
        this._lastGreenMeter={...r,calculated_at:new Date().toISOString(),note:"Separate inclusive GreenMeter dates; not the diagnostic export period."};
        out.replaceChildren(el("div","Estimated external meter net production","muted"),el("div",fmt(r.net)+" kWh","total"));
        const table=el("table");const add=(name,value)=>{const tr=el("tr");tr.append(el("td",name),el("td",value));table.append(tr);};
        add("PV generation",fmt(r.pv)+" kWh");add("Battery charging","−"+fmt(r.charge)+" kWh");add("Battery discharging","+"+fmt(r.discharge)+" kWh");
        if(r.cross!==null){add("Household/grid cross-check",fmt(r.cross)+" kWh");add("Estimate minus cross-check",fmt(r.net-r.cross)+" kWh");}
        out.append(table,el("p",r.start_date+" through "+r.end_date_inclusive+" (inclusive) · "+r.days+" complete daily buckets per primary sensor. This is an estimate, not a certified meter reading; battery/conversion effects and unknown physical reading times may introduce differences.","muted"));
        if(r.cross_warning)out.append(el("p","Optional cross-check unavailable: "+r.cross_warning,"muted"));
        const details=el("details");details.append(el("summary","Calculation sources"));for(const [k,v] of Object.entries(r.sources))details.append(el("p",k+": "+v,"muted"));if(r.cross_sources)for(const [k,v] of Object.entries(r.cross_sources))details.append(el("p",k+": "+v,"muted"));out.append(details);
      }catch(e){out.replaceChildren(el("p",e.message||String(e),"error"));}
      finally{btn.disabled=false;Object.values(inputs).forEach(i=>i.disabled=false);}
    };
  }
}
if(!customElements.get(TAG))customElements.define(TAG,SMAEnergyDetails);
