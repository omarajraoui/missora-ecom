export const MONEY = ['netRevenue', 'landedCost', 'fees', 'returns', 'target'];
export const MONEY_LABELS = {
  netRevenue: 'Recette nette de taxes', landedCost: 'Produit livré', fees: 'Frais variables',
  returns: 'Provision retours', target: 'Contribution souhaitée',
};
export function amount(value) {
  if (value === null || value === undefined || value === '') return null;
  if (typeof value !== 'number' && typeof value !== 'string') throw new Error('Montant invalide');
  if (typeof value === 'string' && !/^\d+(?:\.\d{1,2})?$/.test(value)) throw new Error('Utilise un montant positif avec deux décimales maximum.');
  const number = Number(value);
  if (!Number.isFinite(number) || number < 0 || number > 1e9 || Math.abs(number * 100 - Math.round(number * 100)) > 0.0001) throw new Error('Montant invalide');
  return Math.round(number * 100);
}
export function canonicalUrl(value) {
  const url = new URL(value);
  if (!['https:', 'http:'].includes(url.protocol) || url.username || url.password) throw new Error('URL publique HTTP ou HTTPS attendue');
  url.hash = '';
  for (const key of [...url.searchParams.keys()]) if (/^utm_|^(fbclid|gclid)$/i.test(key)) url.searchParams.delete(key);
  return url.toString().replace(/\/$/, '');
}
export function analyze(product) {
  const economics = product.economics || {};
  const values = Object.fromEntries(MONEY.map(key => [key, amount(economics[key])]));
  const missing = MONEY.filter(key => values[key] === null).map(key => MONEY_LABELS[key]);
  const evidence = [
    ['Marché cible', !!product.market], ['Source fournisseur', !!product.supplierUrl],
    ['Source de demande', !!product.demandUrl], ['Prix concurrent sourcé', !!product.competitorUrl],
    ...MONEY.map(key => [MONEY_LABELS[key], values[key] !== null]),
  ];
  let contribution = null, targetCpa = null, breakEvenCpa = null;
  if (!missing.length) {
    const cents = values.netRevenue - values.landedCost - values.fees - values.returns;
    contribution = cents / 100;
    breakEvenCpa = cents > 0 ? cents / 100 : null;
    targetCpa = cents - values.target > 0 ? (cents - values.target) / 100 : null;
  }
  const gaps = evidence.filter(([,known]) => !known).map(([label]) => label);
  const stage = product.decision === 'excluded' ? 'excluded' : missing.length ? 'incomplete' : contribution <= 0 || targetCpa === null ? 'unviable' : gaps.length ? 'document' : 'review';
  return { stage, missing: gaps, contribution, targetCpa, breakEvenCpa,
    completeness: Math.round(evidence.filter(([,known]) => known).length / evidence.length * 100),
    known: evidence.filter(([,known]) => known).length, total: evidence.length,
    scenarios: [0.005, 0.01, 0.02].map(rate => ({ rate, maxCpc: targetCpa === null ? null : Math.round(targetCpa * rate * 10000) / 10000 })),
  };
}
export function validateProduct(input) {
  if (!input || typeof input !== 'object' || Array.isArray(input)) throw new Error('Fiche produit invalide');
  if (typeof input.title !== 'string' || !input.title.trim() || input.title.length > 180) throw new Error('Nom du produit requis (180 caractères maximum).');
  const product = {};
  for (const field of ['title','category','market','currency','summary','source','sourceId','observedAt','evidenceNote','supplierUrl','demandUrl','competitorUrl','url','decision']) {
    if (input[field] !== undefined) {
      if (typeof input[field] !== 'string' || input[field].length > (field === 'summary' || field === 'evidenceNote' ? 3000 : 2000)) throw new Error('Champ invalide : '+field);
      product[field] = input[field].trim();
    }
  }
  if (!/^[A-Z]{3}$/.test(product.currency || '')) throw new Error('Devise requise, par exemple EUR.');
  for (const field of ['url','supplierUrl','demandUrl','competitorUrl']) if (product[field]) product[field] = canonicalUrl(product[field]);
  if (!['research','shortlist','excluded'].includes(product.decision || 'research')) throw new Error('Décision invalide.');
  product.decision ||= 'research';
  product.economics = Object.fromEntries(MONEY.map(key => [key, amount(input.economics?.[key]) === null ? null : amount(input.economics[key]) / 100]));
  return product;
}
function plain(xml) {
  return xml.replace(/<!\[CDATA\[([\s\S]*?)\]\]>/g, '$1').replace(/<[^>]*>/g, ' ')
    .replace(/&(amp|lt|gt|quot|apos);/g, (_,key) => ({ amp:'&',lt:'<',gt:'>',quot:'"',apos:"'" })[key])
    .replace(/&#(\d+);/g, (_,code) => Number(code) <= 0x10ffff ? String.fromCodePoint(Number(code)) : '')
    .replace(/\s+/g, ' ').trim();
}
export function parseAtom(xml, now = new Date().toISOString()) {
  if (xml.length > 1500000 || !/<(?:feed|rss)[\s>]/i.test(xml)) throw new Error('Flux Atom/RSS invalide ou trop volumineux.');
  const entries = [...xml.matchAll(/<(entry|item)\b[^>]*>([\s\S]*?)<\/\1>/gi)].slice(0,100);
  const physical = /bag|pack|pot|plant|desk|organ|travel|wallet|lamp|light|tool|bottle|kitchen|garden|chair|shelf|mat\b|game|pillow|stand|clip|case|watch|keyboard|storage|coffee|bike|pet\b|camera|pen\b/i;
  const digital = /(?:graphic novel|comic book|music album|feature film|digital download|stl files|3d.printable|software subscription)/i;
  const products = [];
  for (const [, , entry] of entries) {
    const title = plain(entry.match(/<title\b[^>]*>([\s\S]*?)<\/title>/i)?.[1] || '').slice(0,180);
    const links = [...entry.matchAll(/<link\b([^>]*?)(?:\/?>)/gi)];
    const alternate = links.find(([,attributes]) => /rel=["']alternate["']/i.test(attributes)) || links.find(([,attributes]) => /href=/i.test(attributes));
    const link = alternate?.[1].match(/href=["']([^"']+)["']/i)?.[1] || plain(entry.match(/<link>([\s\S]*?)<\/link>/i)?.[1] || '');
    let url;
    try { url = canonicalUrl(link.replace(/&amp;/g,'&')); } catch { continue; }
    const parsed = new URL(url);
    if (parsed.hostname !== 'www.kickstarter.com' && parsed.hostname !== 'kickstarter.com') continue;
    if (!parsed.pathname.startsWith('/projects/') || !title || !physical.test(title) || digital.test(title)) continue;
    const summary = plain(entry.match(/<(?:summary|description)\b[^>]*>([\s\S]*?)<\/(?:summary|description)>/i)?.[1] || '').slice(0,450);
    products.push({ key:'kickstarter:'+url, title, url, source:'Kickstarter · flux public', sourceId:'kickstarter',
      category:'À classer', market:'', currency:'EUR', observedAt:now, summary,
      evidenceNote:'Découverte automatique par mots-clés. Financement, livraison, coût fournisseur et droit de distribution non vérifiés.',
      decision:'research', economics:{},
    });
  }
  return { products, seen:entries.length, skipped:entries.length-products.length };
}
export function parseCsv(text) {
  if (text.length > 1000000) throw new Error('CSV limité à 1 Mo.');
  const rows = []; let row = [], cell = '', quoted = false;
  text = text.replace(/^\uFEFF/,'');
  for (let index=0; index<text.length; index++) {
    const char=text[index];
    if (char==='"') { if (quoted && text[index+1]==='"') {cell+='"';index++;} else quoted=!quoted; }
    else if (char===',' && !quoted) {row.push(cell);cell='';}
    else if ((char==='\n' || char==='\r') && !quoted) {
      if(char==='\r' && text[index+1]==='\n') index++;
      row.push(cell); if(row.some(value=>value.trim()))rows.push(row); row=[];cell='';
    } else cell+=char;
  }
  if(quoted) throw new Error('Guillemets CSV non fermés.');
  row.push(cell);if(row.some(value=>value.trim()))rows.push(row);
  if(rows.length>101)throw new Error('Import limité à 100 produits à la fois.');
  const headers=rows.shift() || [];
  if(!['product_id','product_name','currency'].every(key=>headers.includes(key)))throw new Error('Colonnes product_id, product_name et currency requises.');
  if(new Set(headers).size!==headers.length)throw new Error('Colonnes dupliquées.');
  return rows.map((values,index)=>{
    if(values.length!==headers.length)throw new Error('Nombre de colonnes invalide, ligne '+(index+2));
    return Object.fromEntries(headers.map((header,j)=>[header,values[j]]));
  });
}
export const CSV_MAP = { net_revenue_per_order:'netRevenue',landed_product_cost:'landedCost',variable_fees_per_order:'fees',returns_allowance_per_order:'returns',desired_contribution_after_ads:'target' };
export function csvProduct(row) {
  if(!row.product_id?.trim() || row.product_id.length>200)throw new Error('Identifiant produit manquant ou trop long.');
  return {key:row.product_id,...validateProduct({title:row.product_name,category:row.category || 'À classer',market:row.market || '',currency:row.currency,
    url:row.source_url || '',supplierUrl:row.supplier_url || '',demandUrl:row.demand_url || '',competitorUrl:row.competitor_url || '',
    source:'Import CSV',sourceId:'csv',observedAt:new Date().toISOString(),evidenceNote:row.sources_and_assumptions || '',decision:'research',
    economics:Object.fromEntries(Object.entries(CSV_MAP).map(([column,key])=>[key,row[column] || null])),
  })};
}
export function exportCsv(products) {
  const columns=['product_id','product_name','category','market','currency',...Object.keys(CSV_MAP),'source_url','supplier_url','demand_url','competitor_url','sources_and_assumptions'];
  const quote=value=>'"'+String(value??'').replace(/^[=+@-]/,"'$&").replace(/"/g,'""')+'"';
  const rows=products.map(p=>[p.key,p.title,p.category,p.market,p.currency,...Object.values(CSV_MAP).map(key=>p.economics?.[key]??''),p.url,p.supplierUrl,p.demandUrl,p.competitorUrl,p.evidenceNote]);
  return '\uFEFF'+[columns,...rows].map(row=>row.map(quote).join(',')).join('\r\n');
}
