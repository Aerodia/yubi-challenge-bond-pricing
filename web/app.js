import {STORAGE_KEY,MAX_SAVED,addYears,money,number,shortDate,errorMessage,buildBond,cashflowsCSV,readSaved,parseObservations,curvePoints} from './ui-core.mjs';

const $ = id => document.getElementById(id);
const form = $('price-form');
let market = null;
let current = null;
let revision = 0;
let analyzeController = null;
let yieldController = null;
let elasticityController = null;
let elasticityRevision = 0;
let saved = [];
try { saved = readSaved(localStorage.getItem(STORAGE_KEY)); } catch { /* Browser storage can be unavailable. */ }
const text = (id,value) => { $(id).textContent = value; };
function node(tag, content, className) {
  const element = document.createElement(tag);
  if (content !== undefined) element.textContent = content;
  if (className) element.className = className;
  return element;
}
function status(message, error = false) { text('status',message); $('status').classList.toggle('error',error); }
function controls(disabled) {
  ['save-analysis','export-cashflows'].forEach(id=>$(id).disabled=disabled);
}
function values() {
  const data = Object.fromEntries(new FormData(form));
  data.end_of_month = $('end_of_month').checked;
  return data;
}
async function post(url,payload,signal) {
  const response = await fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload),signal});
  const body = await response.json();
  if (!response.ok) throw new Error(errorMessage(body));
  return body;
}
function showPage(name) {
  ['analysis','compare','demand'].forEach(page=>$(`page-${page}`).hidden=page!==name);
  document.querySelectorAll('[data-page]').forEach(button=>{
    const selected = button.dataset.page===name;
    button.classList.toggle('active',selected);
    if (selected) button.setAttribute('aria-current','page'); else button.removeAttribute('aria-current');
  });
  text('breadcrumb-current',{analysis:'Bond analytics',compare:'Saved comparisons',demand:'Demand lab'}[name]);
  if (name==='compare') renderSaved();
}
document.querySelectorAll('[data-page]').forEach(button=>button.addEventListener('click',()=>showPage(button.dataset.page)));
const tabs = [...document.querySelectorAll('[role=tab]')];
function activateTab(tab,focus=false) {
  tabs.forEach(candidate=>{
    const selected=candidate===tab;
    candidate.setAttribute('aria-selected',String(selected));
    candidate.tabIndex=selected?0:-1;
    $(candidate.getAttribute('aria-controls')).hidden=!selected;
  });
  if (focus) tab.focus();
}
tabs.forEach((tab,index)=>{
  tab.addEventListener('click',()=>activateTab(tab));
  tab.addEventListener('keydown',event=>{
    let next;
    if (event.key==='ArrowRight') next=(index+1)%tabs.length;
    if (event.key==='ArrowLeft') next=(index-1+tabs.length)%tabs.length;
    if (event.key==='Home') next=0;
    if (event.key==='End') next=tabs.length-1;
    if (next!==undefined) {event.preventDefault();activateTab(tabs[next],true);}
  });
});
function updateMode() {
  const isFlat=$('mode').value==='flat_yield';
  $('yield-field').hidden=!isFlat;
  $('yield_percent').required=isFlat;
  $('coupon-field').classList.toggle('wide',!isFlat);
  text('curve-hint',isFlat?'Nominal yield, compounded at the coupon frequency.':'Uses the frozen Treasury curve. Settlement must be on or after its market date. No issuer spread is included.');
}
function markChanged() {
  revision++;
  analyzeController?.abort();
  yieldController?.abort();
  $('submit-button').disabled=false;
  $('submit-button').firstChild.textContent='Calculate price & risk ';
  $('yield-button').disabled=false;
  current=null;
  controls(true);
  $('page-analysis').classList.add('stale');
  text('price-state','Inputs changed');
  status('Inputs changed. Recalculate to update your analysis.');
  text('yield-result','Inputs changed. Solve again with the current terms.');
  updateMode();
}
form.addEventListener('input',markChanged);
form.addEventListener('change',updateMode);
function setSample() {
  const asOf=market?.as_of_date || '2026-12-03';
  const defaults={bond_name:'Treasury benchmark · 5Y',issue_date:addYears(asOf,-1),settlement_date:asOf,maturity_date:addYears(asOf,5),coupon_rate_percent:'4.25',face_value:'1000',quantity:'10',frequency:'2',day_count:'ACT/ACT ICMA',stub_rule:'short_first',mode:'flat_yield',yield_percent:'4.5'};
  for (const [key,value] of Object.entries(defaults)) $(key).value=value;
  $('end_of_month').checked=true;
  updateMode();
}
$('reset-sample').addEventListener('click',()=>{markChanged();setSample();$('target_price').value='';analyze();});
async function analyze() {
  if (!form.reportValidity()) return;
  analyzeController?.abort();
  const controller=new AbortController();
  analyzeController=controller;
  const startRevision=revision;
  const data=values();
  const bond=buildBond(data);
  $('submit-button').disabled=true;
  $('submit-button').firstChild.textContent='Calculating… ';
  controls(true);
  status('Pricing cash flows and testing rate scenarios…');
  try {
    const analysis=await post('/api/analyze',{bond,quantity:Number(data.quantity),shocks_basis_points:['-100','-50','0','50','100']},controller.signal);
    if (startRevision!==revision) return;
    current={name:data.bond_name.trim()||'Untitled bond',bond,analysis};
    renderAnalysis(current);
    $('page-analysis').classList.remove('stale');
    status('Valuation updated. Amounts rounded for display; exact values in the tables.');
    text('price-state','Valued');
    controls(false);
  } catch(error) {
    if(error.name==='AbortError') return;
    current=null;
    controls(true);
    $('page-analysis').classList.add('stale');
    text('price-state','Check inputs');
    status(error.message,true);
  } finally {
    if (analyzeController===controller) {
      $('submit-button').disabled=false;
      $('submit-button').firstChild.textContent='Calculate price & risk ';
    }
  }
}
form.addEventListener('submit',event=>{event.preventDefault();analyze();});
function renderAnalysis(item) {
  const {base,position,scenarios}=item.analysis;
  const formatted={ 'clean-price':money(base.clean_price),'settlement-value':money(position.settlement_value),'position-dv01':money(position.dv01),'dirty-price':money(base.dirty_price),'accrued-interest':money(base.accrued_interest),'clean-value':money(position.clean_value),'position-accrued':money(position.accrued_interest),'quantity-label':`${position.quantity.toLocaleString()} bonds`,'par-price':`${number(Number(base.clean_price)/Number(item.bond.face_value)*100)}% of ${money(item.bond.face_value)} face`,'convexity-mini':`Convexity ${number(base.convexity_years_squared)}`,'result-basis':base.mode==='flat_yield'?'Flat yield':'Treasury curve','cashflow-count':`${base.cashflows.length} future payments · per bond · USD · exact API amounts`,'valuation-label':`${item.name} · settles ${shortDate(item.bond.settlement_date)}`,'risk-basis':`${base.risk_measure_basis}. No issuer spread, default risk or trading fees modeled.`};
  Object.entries(formatted).forEach(([id,value])=>text(id,value));
  $('duration').replaceChildren(document.createTextNode(number(base.modified_duration_years)),node('small',' yrs'));
  ['clean-price','dirty-price','accrued-interest','position-dv01','settlement-value','duration'].forEach(id=>{
    const exact={'clean-price':base.clean_price,'dirty-price':base.dirty_price,'accrued-interest':base.accrued_interest,'position-dv01':position.dv01,'settlement-value':position.settlement_value,duration:base.modified_duration_years}[id];
    $(id).title=`Exact API value: ${exact}`;
  });
  if (!$('target_price').value) $('target_price').value=Number(base.clean_price).toFixed(2);
  $('cashflows').replaceChildren(...base.cashflows.map(flow=>{
    const row=node('tr');
    [flow.payment_date,flow.coupon,flow.principal,flow.total].forEach(value=>row.append(node('td',value)));
    return row;
  }));
  renderScenarios(scenarios);
}
function renderScenarios(scenarios) {
  const maximum=Math.max(...scenarios.map(row=>Math.abs(Number(row.position_pnl))),1e-12);
  $('scenario-chart').replaceChildren(...scenarios.map(scenario=>{
    const pnl=Number(scenario.position_pnl),shock=Number(scenario.shock_basis_points);
    const row=node('div',undefined,'scenario-row');
    const label=node('span',`${shock>0?'+':''}${number(shock,0)} bp`,'shock-label');
    const track=node('div',undefined,'scenario-track');
    track.setAttribute('aria-hidden','true');
    const bar=node('div',undefined,`scenario-bar ${pnl>0?'positive-bg':pnl<0?'negative-bg':'neutral-bg'}`);
    const width=Math.max(0.5,Math.abs(pnl)/maximum*47);
    bar.style.width=`${width}%`;
    bar.style.left=`${pnl<0?50-width:50}%`;
    track.append(bar);
    const value=node('span',`${pnl>0?'+':''}${money(pnl)}`,`scenario-value ${pnl>0?'positive':pnl<0?'negative':''}`);
    value.title=`Exact position P&L: ${scenario.position_pnl} USD`;
    row.append(label,track,value);
    return row;
  }));
  $('scenario-table').replaceChildren(...scenarios.map(scenario=>{
    const row=node('tr');
    [scenario.shock_basis_points,scenario.clean_price,scenario.position_pnl,scenario.price_change_percent].forEach(value=>row.append(node('td',value)));
    return row;
  }));
}
function svgElement(tag,attrs,content) {
  const element=document.createElementNS('http://www.w3.org/2000/svg',tag);
  for(const [key,value] of Object.entries(attrs)) element.setAttribute(key,String(value));
  if(content!==undefined) element.textContent=content;
  return element;
}
function renderCurve() {
  const points=curvePoints(market.par_yields_percent);
  if(points.length<2) {text('yield-curve','Insufficient curve observations.');return;}
  const width=Math.max(280,$('yield-curve').clientWidth),height=Math.max(150,$('yield-curve').clientHeight),left=37,right=17,top=14,bottom=30;
  const low=Math.floor((Math.min(...points.map(point=>point.value))-.15)*2)/2;
  const high=Math.ceil((Math.max(...points.map(point=>point.value))+.15)*2)/2;
  const x=index=>left+index/(points.length-1)*(width-left-right);
  const y=value=>top+(high-value)/(high-low)*(height-top-bottom);
  const svg=svgElement('svg',{viewBox:`0 0 ${width} ${height}`,'aria-hidden':'true',preserveAspectRatio:'none'});
  const defs=svgElement('defs',{}),gradient=svgElement('linearGradient',{id:'curve-gradient',x1:'0',x2:'0',y1:'0',y2:'1'});
  gradient.append(svgElement('stop',{offset:'0%','stop-color':'#ed7249','stop-opacity':'.13'}),svgElement('stop',{offset:'100%','stop-color':'#ed7249','stop-opacity':'.01'}));defs.append(gradient);svg.append(defs);
  for(let index=0;index<4;index++) {
    const value=low+(high-low)*index/3;
    svg.append(svgElement('line',{x1:left,x2:width-right,y1:y(value),y2:y(value),stroke:'#edf0f4','stroke-dasharray':'3 4'}));
    svg.append(svgElement('text',{x:left-9,y:y(value)+3,'text-anchor':'end',fill:'#8a95a5','font-size':12},value.toFixed(1)));
  }
  const path=points.map((point,index)=>`${index?'L':'M'} ${x(index)} ${y(point.value)}`).join(' ');
  svg.append(svgElement('path',{d:`${path} L ${x(points.length-1)} ${height-bottom} L ${left} ${height-bottom} Z`,fill:'url(#curve-gradient)'}));
  svg.append(svgElement('path',{d:path,fill:'none',stroke:'#ed7249','stroke-width':2,'stroke-linejoin':'round'}));
  points.forEach((point,index)=>{
    const circle=svgElement('circle',{cx:x(index),cy:y(point.value),r:2.8,fill:'#fff',stroke:'#ed7249','stroke-width':1.5});
    circle.append(svgElement('title',{},`${point.label}: ${point.value}%`));svg.append(circle);
    if([0,4,6,8,10,12].includes(index)) svg.append(svgElement('text',{x:x(index),y:height-7,'text-anchor':'middle',fill:'#8a95a5','font-size':12},point.label));
  });
  $('yield-curve').replaceChildren(svg);
  $('yield-curve').setAttribute('aria-label',`U.S. Treasury par yield curve for ${market.as_of_date}, tenors equally spaced: ${points.map(point=>`${point.label}: ${point.value}%`).join(', ')}`);
}
async function loadMarket() {
  try {
    const response=await fetch('/api/market/latest');
    if(!response.ok) throw new Error('Market snapshot unavailable.');
    market=await response.json();
    text('snapshot-date',`Snapshot · ${shortDate(market.as_of_date)}`);
    text('market-context',`U.S. Treasury · ${Number(market.observation_count).toLocaleString()} daily observations`);
    text('curve-asof',shortDate(market.as_of_date));
    renderCurve();
    const forecast=market.forecast;
    $('market-table').replaceChildren(...curvePoints(market.par_yields_percent).map(point=>{
      const row=node('tr');
      [point.label,market.par_yields_percent[point.label],forecast?.next_observation_yields_percent?.[point.label]??'Unavailable'].forEach(value=>row.append(node('td',value)));
      return row;
    }));
    const metrics=forecast?.validation;
    text('forecast-note',metrics?`Auxiliary next-observation model; excluded from pricing. Trained through ${forecast.trained_through}. Held-out MAE ${number(metrics.model_mae_percentage_points,6)} percentage points versus persistence ${number(metrics.persistence_mae_percentage_points,6)}; ${Number(metrics.test_predictions).toLocaleString()} predictions. ${Number(metrics.model_mae_percentage_points)>=Number(metrics.persistence_mae_percentage_points)?'The model does not improve on the persistence baseline.':''}`:'No trained forecast artifact is available. Deterministic pricing remains available.');
  } catch(error) {
    $('yield-curve').setAttribute('role','status');
    $('yield-curve').setAttribute('aria-live','polite');
    $('yield-curve').setAttribute('aria-label','Treasury market snapshot unavailable. Flat-yield analysis remains available.');
    text('forecast-note','Treasury market data could not be loaded. Forecast diagnostics and curve valuation are unavailable; reload to retry.');
    text('snapshot-date','Snapshot unavailable');
    text('market-context','Treasury data unavailable · flat-yield analysis remains available');
    text('yield-curve','Market snapshot could not be loaded. Reload the page to retry.');
  }
  if(revision===0) {setSample();await analyze();}
}
$('yield-form').addEventListener('submit',async event=>{
  event.preventDefault();
  const previousYieldRequired=$('yield_percent').required;
  $('yield_percent').required=false;
  const validTerms=form.reportValidity();
  $('yield_percent').required=previousYieldRequired;
  if(!validTerms) return;
  yieldController?.abort();
  const controller=new AbortController();yieldController=controller;
  const startRevision=revision;
  const bond=buildBond(values());bond.mode='flat_yield';delete bond.yield_percent;
  $('yield-button').disabled=true;
  text('yield-result','Solving the yield that reproduces your target clean price…');
  try {
    const result=await post('/api/yield',{bond,clean_price:$('target_price').value},controller.signal);
    if(revision!==startRevision) return;
    const note=node('p',`Nominal yield, compounded ${bond.frequency}× / year. Repriced clean value ${result.repriced_clean_price} USD; absolute error ${result.error}; ${result.iterations} iterations.`);
    $('yield-result').replaceChildren(node('strong',`${number(result.yield_percent,6)}%`),note);
    $('yield-result').title=`Exact API yield: ${result.yield_percent}%`;
  } catch(error) {
    if(error.name!=='AbortError') text('yield-result',error.message);
  } finally {if(yieldController===controller)$('yield-button').disabled=false;}
});
$('target_price').addEventListener('input',()=>{yieldController?.abort();$('yield-button').disabled=false;text('yield-result','Target changed. Solve again to update the yield.');});
function persistSaved() {
  try {localStorage.setItem(STORAGE_KEY,JSON.stringify(saved));return true;}
  catch {text('save-status','Browser storage is unavailable. These snapshots are kept only until this page closes.');return false;}
}
function renderSaved() {
  text('saved-count',saved.length);
  $('clear-saved').disabled=saved.length===0;
  const host=$('comparison-content');
  if(!saved.length) {
    const empty=node('div',undefined,'empty-state');
    empty.append(node('div','▤','empty-icon'),node('h2','Good decisions start with a comparison.'),node('p','Calculate a bond, then save its valuation to compare prices and risk side by side.'));
    const button=node('button','Analyze a bond →','button primary');button.addEventListener('click',()=>showPage('analysis'));empty.append(button);host.replaceChildren(empty);return;
  }
  const heading=node('div',undefined,'comparison-toolbar');heading.append(node('span',`${saved.length} of ${MAX_SAVED} snapshot slots used`),node('span','Amounts in USD'));
  const wrapper=node('div',undefined,'table-wrap');
  const table=node('table',undefined,'comparison-table'),thead=node('thead'),headrow=node('tr');
  ['Analysis','Clean / bond','Settlement value','Quantity','Duration','Position DV01','Actions'].forEach(label=>headrow.append(node('th',label)));thead.append(headrow);table.append(thead);
  const tbody=node('tbody');
  saved.forEach(item=>{
    const row=node('tr'),identity=node('td');identity.append(node('strong',item.name),node('small',`${item.bond.mode==='flat_yield'?`Yield ${item.bond.yield_percent}%`:`Treasury · market ${item.analysis.base.market_data_as_of}`} · ${shortDate(item.bond.settlement_date)} settlement`),node('small',`Face ${money(item.bond.face_value)} · coupon ${item.bond.coupon_rate_percent}% · maturity ${item.bond.maturity_date}`));row.append(identity);
    const {base,position}=item.analysis;
    [money(base.clean_price),money(position.settlement_value),String(position.quantity),`${number(base.modified_duration_years)} yrs`,money(position.dv01)].forEach(value=>row.append(node('td',value)));
    const actions=node('td'),button=node('button','Remove','button secondary small');button.setAttribute('aria-label',`Remove ${item.name}`);button.addEventListener('click',()=>{saved=saved.filter(candidate=>candidate.id!==item.id);persistSaved();renderSaved();text('save-status',`Removed ${item.name}.`);});actions.append(button);row.append(actions);tbody.append(row);
  });
  table.append(tbody);wrapper.append(table);host.replaceChildren(heading,wrapper);
}
$('save-analysis').addEventListener('click',()=>{
  if(!current) return;
  if(saved.length>=MAX_SAVED) {status(`All ${MAX_SAVED} comparison slots are full. Remove a snapshot in Saved comparisons first.`,true);return;}
  saved.push({...structuredClone(current),id:crypto.randomUUID(),savedAt:new Date().toISOString()});
  persistSaved();renderSaved();status(`Saved “${current.name}” to comparisons on this browser.`);
});
$('clear-saved').addEventListener('click',()=>{saved=[];persistSaved();renderSaved();text('save-status','Saved comparisons cleared.');});
$('export-cashflows').addEventListener('click',()=>{
  if(!current) return;
  const url=URL.createObjectURL(new Blob([cashflowsCSV(current.analysis.base.cashflows)],{type:'text/csv;charset=utf-8;'}));
  const link=node('a');link.href=url;link.download=`bond-cashflows-${current.bond.settlement_date}.csv`;document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
});
$('elasticity-data').addEventListener('input',()=>{
  elasticityRevision++;
  elasticityController?.abort();
  $('elasticity-button').disabled=false;
  text('elasticity-result','Observations changed. Estimate again to update the result.');
});
$('elasticity-form').addEventListener('submit',async event=>{
  event.preventDefault();
  elasticityController?.abort();
  const controller=new AbortController();elasticityController=controller;
  const startRevision=elasticityRevision;
  const button=$('elasticity-button');button.disabled=true;
  text('elasticity-result','Estimating the log-log relationship…');
  try {
    const observations=parseObservations($('elasticity-data').value);
    const result=await post('/api/elasticity',{observations},controller.signal);
    if(startRevision!==elasticityRevision)return;
    $('elasticity-result').replaceChildren(node('strong',number(result.price_elasticity,4)),node('p',`R² ${number(result.r_squared,4)} · ${result.observations} paired observations`),node('p','A 1% price difference is associated with approximately this percentage difference in quantity in the fitted sample. This is a descriptive association.'));
  } catch(error) {if(error.name!=='AbortError')text('elasticity-result',error instanceof SyntaxError?'Invalid JSON. Paste an array of objects with price and quantity fields.':error.message);}
  finally {if(elasticityController===controller)button.disabled=false;}
});
renderSaved();
setSample();
loadMarket();
if (typeof ResizeObserver!=='undefined') {
  const curveResize=new ResizeObserver(()=>{if(market)renderCurve();});
  curveResize.observe($('yield-curve'));
}
