/** Display and input utilities. All financial valuation stays on the Decimal backend. */
export const STORAGE_KEY = 'bondwise.comparisons.v1';
export const MAX_SAVED = 8;
export function addYears(iso, years) {
  const [year, month, day] = iso.split('-').map(Number);
  const date = new Date(Date.UTC(year + years, month - 1, day));
  if (date.getUTCMonth() !== month - 1) date.setUTCDate(0);
  return date.toISOString().slice(0, 10);
}
export function money(value, places = 2) {
  const number = value === null || value === undefined || String(value).trim() === '' ? NaN : Number(value);
  return Number.isFinite(number) ? new Intl.NumberFormat('en-US', {style:'currency', currency:'USD', minimumFractionDigits:places, maximumFractionDigits:places}).format(number) : '—';
}
export function number(value, places = 2) {
  const numeric = value === null || value === undefined || String(value).trim() === '' ? NaN : Number(value);
  return Number.isFinite(numeric) ? new Intl.NumberFormat('en-US', {minimumFractionDigits:places, maximumFractionDigits:places}).format(numeric) : '—';
}
export function shortDate(iso) {
  const parsed = new Date(`${iso}T00:00:00Z`);
  return Number.isFinite(parsed.getTime()) ? parsed.toLocaleDateString('en-GB', {day:'2-digit',month:'short',year:'numeric',timeZone:'UTC'}) : iso;
}
export function errorMessage(body, fallback = 'The request could not be completed. Please check your inputs.') {
  if (typeof body?.detail === 'string') return body.detail;
  if (Array.isArray(body?.detail)) return body.detail.map(error => `${(error.loc || []).filter(key=>key!=='body').join(' → ')}: ${error.msg || 'Invalid value'}`).join('; ');
  return fallback;
}
export function buildBond(values) {
  const payload = Object.fromEntries(['issue_date','settlement_date','maturity_date','coupon_rate_percent','face_value','day_count','stub_rule','mode'].map(key=>[key,String(values[key])]));
  payload.frequency = Number(values.frequency);
  payload.end_of_month = Boolean(values.end_of_month);
  if (payload.mode === 'flat_yield') payload.yield_percent = String(values.yield_percent);
  return payload;
}
export function csvCell(value) {
  let safe = String(value ?? '');
  if (/^[\s]*[=+\-@]/.test(safe)) safe = `'${safe}`;
  return `"${safe.replaceAll('"','""')}"`;
}
export function cashflowsCSV(flows) {
  return '\ufeff' + [['Payment date','Coupon (USD)','Principal (USD)','Total per bond (USD)'],...flows.map(flow=>[flow.payment_date,flow.coupon,flow.principal,flow.total])].map(row=>row.map(csvCell).join(',')).join('\r\n');
}
export function readSaved(serialized) {
  try {
    const parsed = JSON.parse(serialized);
    if (!Array.isArray(parsed)) return [];
    return parsed.filter(item => item && typeof item.id === 'string' && typeof item.name === 'string' && item.name.length <= 60 && item.bond && item.analysis?.base && item.analysis?.position && typeof item.bond.mode === 'string' && typeof item.bond.settlement_date === 'string' && typeof item.savedAt === 'string' && Number.isFinite(Number(item.analysis.base.clean_price)) && Number.isFinite(Number(item.analysis.base.dirty_price)) && Number.isFinite(Number(item.analysis.position.settlement_value))).slice(0,MAX_SAVED);
  } catch { return []; }
}
export function parseObservations(raw) {
  const observations = JSON.parse(raw);
  if (!Array.isArray(observations) || observations.length < 3 || observations.length > 5000) throw new Error('Provide an array of 3 to 5,000 price/quantity observations.');
  for (const point of observations) {
    if (!point || !['string','number'].includes(typeof point.price) || !['string','number'].includes(typeof point.quantity) || !Number.isFinite(Number(point.price)) || !Number.isFinite(Number(point.quantity)) || Number(point.price) <= 0 || Number(point.quantity) <= 0) throw new Error('Every observation needs a positive, finite price and quantity.');
  }
  return observations;
}
export function tenorYears(label) {
  const normalized = label.trim().toLowerCase();
  const value = Number.parseFloat(normalized);
  if (!Number.isFinite(value)) return NaN;
  return /m$|mo|month/.test(normalized) ? value / 12 : value;
}
export function curvePoints(yields) {
  return Object.entries(yields || {}).map(([label,value])=>({label,years:tenorYears(label),value:Number(value)})).filter(point=>Number.isFinite(point.value)&&Number.isFinite(point.years)).sort((a,b)=>a.years-b.years);
}
