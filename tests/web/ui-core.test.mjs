import test from 'node:test';
import assert from 'node:assert/strict';
import {addYears,money,errorMessage,buildBond,cashflowsCSV,readSaved,parseObservations,curvePoints,MAX_SAVED} from '../../web/ui-core.mjs';

test('sample date rolling preserves valid leap-day dates without timezone drift',()=>{
  assert.equal(addYears('2024-02-29',1),'2025-02-28');
  assert.equal(addYears('2024-02-29',4),'2028-02-29');
  assert.equal(addYears('2026-12-03',-1),'2025-12-03');
});
test('request serialization preserves decimal text and excludes stale yield in curve mode',()=>{
  const values={issue_date:'2020-01-01',settlement_date:'2026-01-01',maturity_date:'2030-01-01',coupon_rate_percent:'4.123456789123456789',face_value:'1000.0000000001',day_count:'ACT/360',stub_rule:'short_first',mode:'treasury_curve',frequency:'2',end_of_month:false,yield_percent:'5',quantity:'99',bond_name:'ignored'};
  const bond=buildBond(values);
  assert.equal(bond.face_value,values.face_value);
  assert.equal(bond.coupon_rate_percent,values.coupon_rate_percent);
  assert.equal(bond.frequency,2);
  assert.equal(bond.end_of_month,false);
  assert.equal('yield_percent' in bond,false);
  assert.equal('quantity' in bond,false);
  values.mode='flat_yield';assert.equal(buildBond(values).yield_percent,'5');
});
test('validation errors remain readable for nested API request failures',()=>{
  assert.equal(errorMessage({detail:[{loc:['body','bond','settlement_date'],msg:'Invalid date'}]}),'bond → settlement_date: Invalid date');
  assert.equal(errorMessage({detail:'Curve date cannot be after settlement'}),'Curve date cannot be after settlement');
  assert.equal(errorMessage({}),'The request could not be completed. Please check your inputs.');
});
test('CSV exports retain exact backend amounts, quote delimiters and neutralize spreadsheet formula injection',()=>{
  const output=cashflowsCSV([{payment_date:'2028-01-01',coupon:'20.12345678',principal:'0.00000000',total:'20.12345678'},{payment_date:'=HYPERLINK("bad")',coupon:'1,000',principal:'0',total:'1'}]);
  assert.ok(output.startsWith('\ufeff'));
  assert.ok(output.includes('"20.12345678"'));
  assert.ok(output.includes('"1,000"'));
  assert.ok(output.includes('"\'=HYPERLINK(""bad"")"'));
  assert.equal(output.split('\r\n').length,3);
});
test('corrupt or incompatible browser storage does not break the workspace',()=>{
  assert.deepEqual(readSaved('not JSON'),[]);
  assert.deepEqual(readSaved('{"unexpected":true}'),[]);
  assert.deepEqual(readSaved('[null,{}, {"id":"missing-results"}]'),[]);
  const valid={id:'saved',name:'Bond',bond:{mode:'flat_yield',settlement_date:'2026-12-03'},analysis:{base:{clean_price:'99.00000000',dirty_price:'100'},position:{settlement_value:'1000'}},savedAt:'2026-12-06T00:00:00Z'};
  assert.equal(readSaved(JSON.stringify(Array.from({length:20},()=>valid))).length,MAX_SAVED);
});
test('demand input rejects missing, nonfinite and nonpositive observations before network requests',()=>{
  const valid='[{"price":"99","quantity":"1200"},{"price":"100","quantity":"1100"},{"price":"101","quantity":"1000"}]';
  assert.equal(parseObservations(valid).length,3);
  for(const raw of ['[]','{}','[null,null,null]','[{"price":1,"quantity":0},{"price":2,"quantity":3},{"price":3,"quantity":4}]','[{"price":"Infinity","quantity":1},{"price":2,"quantity":3},{"price":3,"quantity":4}]']) assert.throws(()=>parseObservations(raw));
});
test('Treasury tenors are sorted by maturity with months treated as fractions of years',()=>{
  const points=curvePoints({'10Y':'4.4','1M':'3.9','6M':'4.0','2Y':'4.1','bad':'NaN'});
  assert.deepEqual(points.map(point=>point.label),['1M','6M','2Y','10Y']);
  assert.equal(points[0].years,1/12);
  assert.equal(points[1].years,.5);
});
test('display formatting makes currency and invalid data explicit',()=>{
  assert.equal(money('1234.5678'),'$1,234.57');
  assert.equal(money('not a number'),'—');
  assert.equal(money(null),'—');
  assert.equal(money(''),'—');
});
