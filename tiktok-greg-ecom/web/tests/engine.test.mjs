import test from 'node:test';
import assert from 'node:assert/strict';
import {analyze,amount,parseAtom,parseCsv,csvProduct,exportCsv,canonicalUrl,validateProduct} from '../lib/engine.mjs';
const product={title:'Test réel à documenter',currency:'EUR',market:'France',url:'https://example.com/product',economics:{netRevenue:250,landedCost:130,fees:10,returns:10,target:40}};
test('unit economics and conversion sensitivity',()=>{
 const a=analyze(product);assert.equal(a.contribution,100);assert.equal(a.targetCpa,60);assert.equal(a.breakEvenCpa,100);
 assert.deepEqual(a.scenarios.map(s=>s.maxCpc),[.3,.6,1.2]);assert.equal(a.stage,'document');
});
test('no readiness from economics alone or missing inputs',()=>{
 const missing=analyze({...product,economics:{}});assert.equal(missing.contribution,null);assert.equal(missing.stage,'incomplete');
 assert.equal(analyze({...product,supplierUrl:'https://supplier.test/',demandUrl:'https://demand.test/',competitorUrl:'https://competitor.test/'}).stage,'review');
 assert.equal(analyze({...product,decision:'excluded'}).stage,'excluded');
});
test('explicit zero, exact cents, non-finite and sub-cent amounts',()=>{
 assert.equal(amount(0),0);assert.equal(amount('0'),0);assert.equal(amount('10.10'),1010);assert.equal(amount(''),null);
 for(const input of [NaN,Infinity,-1,'1e300','NaN','4.001',false])assert.throws(()=>amount(input));
 assert.equal(analyze({...product,economics:{...product.economics,fees:'10.10'}}).contribution,99.9);
});
test('no positive target budget with insufficient contribution',()=>{
 const a=analyze({...product,economics:{...product.economics,target:100}});assert.equal(a.targetCpa,null);assert.equal(a.stage,'unviable');
});
test('URL schemes and unknown costs are not fabricated',()=>{
 assert.equal(canonicalUrl('https://example.com/p?utm_source=x&color=red#part'),'https://example.com/p?color=red');
 for(const url of ['javascript:alert(1)','file:///tmp/a','https://user:pass@example.com'])assert.throws(()=>canonicalUrl(url));
 const p=validateProduct({title:'Bag',currency:'EUR',economics:{landedCost:''}});assert.equal(p.economics.landedCost,null);
});
test('Atom only retains matching public Kickstarter project entries',()=>{
 const xml=`<feed><entry><title>Travel &amp; desk bag</title><link rel="self" href="https://api.invalid/a"/><link rel="alternate" href="https://www.kickstarter.com/projects/maker/travel-bag?utm_source=rss"/><summary><![CDATA[<p>Useful &amp; compact.</p>]]></summary></entry><entry><title>Travel bag external</title><link href="https://internal.test/project"/></entry><entry><title>New music album</title><link href="https://www.kickstarter.com/projects/m/a"/></entry><entry><title>3D-printable desk STL files</title><link href="https://www.kickstarter.com/projects/m/b"/></entry></feed>`;
 const result=parseAtom(xml,'2026-11-25');assert.equal(result.seen,4);assert.equal(result.products.length,1);assert.equal(result.products[0].title,'Travel & desk bag');assert.equal(result.products[0].url,'https://www.kickstarter.com/projects/maker/travel-bag');assert.equal(result.products[0].summary,'Useful & compact.');
 assert.deepEqual(result.products[0].economics,{});assert.throws(()=>parseAtom('<html>Blocked</html>'));
});
test('CSV supports quotes, newlines, BOM, strict bounds and unknown values',()=>{
 const rows=parseCsv('\uFEFFproduct_id,product_name,currency,sources_and_assumptions\r\na,"Travel, bag",EUR,"Line one\nLine ""two"""');
 assert.equal(rows[0].product_name,'Travel, bag');assert.equal(rows[0].sources_and_assumptions,'Line one\nLine "two"');
 assert.equal(csvProduct(rows[0]).economics.netRevenue,null);
 assert.throws(()=>parseCsv('product_id,product_name,currency\na,"unclosed,EUR'));
 assert.throws(()=>parseCsv('product_id,product_name,currency\na,b,EUR,extra'));
 assert.throws(()=>csvProduct({product_id:'',product_name:'a',currency:'EUR'}));
});
test('CSV round trip preserves a known zero and protects spreadsheet formula injection',()=>{
 const csv=exportCsv([{...product,key:'test',economics:{...product.economics,fees:0},evidenceNote:'=SUM(A1)'}]);
 const rows=parseCsv(csv);assert.equal(csvProduct(rows[0]).economics.fees,0);assert.equal(rows[0].sources_and_assumptions,"'=SUM(A1)");
});
