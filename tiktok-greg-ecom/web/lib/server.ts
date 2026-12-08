import { env } from 'cloudflare:workers';
import resources from './resources.json';
import candidates from './candidates.json';
import { analyze, validateProduct, canonicalUrl, parseAtom, parseCsv, csvProduct, exportCsv } from './engine.mjs';

type Product = Record<string, any>;
class ApiError extends Error { constructor(public status:number, message:string) { super(message); } }
const now = () => new Date().toISOString();
function database() { if (!env.DB) throw new ApiError(503,'Le stockage est indisponible. Réessaie dans quelques instants.'); return env.DB; }
function json(data:unknown,status=200) { return Response.json(data,{status,headers:{'Cache-Control':'no-store'}}); }
export function api(handler:(request:Request,user:string)=>Promise<Response>) {
  return async(request:Request) => {
    try {
      const user=request.headers.get('oai-authenticated-user-id');
      if(!user) throw new ApiError(401,'Connecte-toi pour accéder à ton espace.');
      if(!['GET','HEAD'].includes(request.method)) {
        const origin=request.headers.get('origin');
        if(origin && origin!==new URL(request.url).origin)throw new ApiError(403,'Origine refusée.');
        if(!request.headers.get('content-type')?.includes('application/json'))throw new ApiError(415,'Une requête JSON est requise.');
      }
      return await handler(request,user);
    } catch(error) {
      if(error instanceof ApiError)return json({error:error.message},error.status);
      console.error('Product Radar API:', error instanceof Error ? error.name : 'UnknownError');
      return json({error:'L’opération n’a pas abouti. Tes dernières données restent disponibles.'},500);
    }
  };
}
async function body(request:Request) {
  const text=await request.text();
  if(text.length>1100000)throw new ApiError(413,'Envoi limité à 1 Mo.');
  try{const parsed=JSON.parse(text);if(!parsed||typeof parsed!=='object'||Array.isArray(parsed))throw new Error();return parsed;}catch{throw new ApiError(400,'Objet JSON requis.');}
}
async function allProducts(user:string):Promise<Product[]> {
  const result=await database().prepare('SELECT id, external_key, payload, updated_at FROM products WHERE user_id = ? ORDER BY updated_at DESC').bind(user).all();
  return result.results.map((row:any)=>({...JSON.parse(row.payload),id:row.id,key:row.external_key,updatedAt:row.updated_at}));
}
async function recoverRuns(user:string) {
  await database().prepare("UPDATE pipeline_runs SET status = 'interrupted', active_key = NULL, finished_at = ? WHERE user_id = ? AND active_key IS NOT NULL AND started_at < ?")
    .bind(now(),user,new Date(Date.now()-120000).toISOString()).run();
}
export const dashboard=api(async(_request,user)=>{
  await recoverRuns(user);
  const products=await allProducts(user);
  const history=await database().prepare('SELECT id,status,started_at,finished_at,report FROM pipeline_runs WHERE user_id = ? ORDER BY started_at DESC LIMIT 12').bind(user).all();
  return json({products:products.map(product=>({...product,analysis:analyze(product)})),resources,budget:500,
    runs:history.results.map((row:any)=>({...row,report:JSON.parse(row.report)}))});
});
export const initialize=api(async(_request,user)=>{
  const db=database();
  const workspace=await db.prepare('SELECT user_id FROM workspaces WHERE user_id = ?').bind(user).first();
  if(workspace)return json({initialized:true});
  const stamp=now();
  await db.batch([
    db.prepare('INSERT OR IGNORE INTO workspaces (user_id,created_at) VALUES (?,?)').bind(user,stamp),
    ...candidates.map(candidate=>db.prepare('INSERT OR IGNORE INTO products (id,user_id,external_key,payload,updated_at) VALUES (?,?,?,?,?)')
      .bind(crypto.randomUUID(),user,candidate.key,JSON.stringify(validateProduct(candidate)),stamp)),
  ]);
  return json({initialized:true,seeded:candidates.length});
});
export const saveProduct=api(async(request,user)=>{
  const input=await body(request);
  if(input.id!==undefined && typeof input.id!=='string')throw new ApiError(400,'Identifiant invalide.');
  const db=database(); let previous:Product={};
  if(input.id) {
    const stored:any=await db.prepare('SELECT payload,external_key FROM products WHERE id = ? AND user_id = ?').bind(input.id,user).first();
    if(!stored)throw new ApiError(404,'Produit introuvable.');
    previous=JSON.parse(stored.payload);
  }
  let product;
  try { product=validateProduct({...previous,...input,economics:{...previous.economics,...input.economics}}); }
  catch(error) {throw new ApiError(400,(error as Error).message);}
  const id=input.id || crypto.randomUUID(), stamp=now();
  if(input.id) await db.prepare('UPDATE products SET payload = ?, updated_at = ? WHERE id = ? AND user_id = ?').bind(JSON.stringify(product),stamp,id,user).run();
  else await db.prepare('INSERT INTO products (id,user_id,external_key,payload,updated_at) VALUES (?,?,?,?,?)').bind(id,user,'manual:'+id,JSON.stringify(product),stamp).run();
  return json({product:{...product,id,updatedAt:stamp,analysis:analyze(product)}});
});
export const importProducts=api(async(request,user)=>{
  const input=await body(request);
  if(typeof input.csv!=='string')throw new ApiError(400,'Fichier CSV requis.');
  let imports:Product[];
  try { imports=parseCsv(input.csv).map(csvProduct); }
  catch(error) {throw new ApiError(400,(error as Error).message);}
  if(new Set(imports.map(p=>p.key)).size!==imports.length)throw new ApiError(400,'Identifiants dupliqués dans le CSV.');
  const db=database(), stamp=now();
  const existing=new Map((await allProducts(user)).map(product=>[product.key,product]));
  imports=imports.map(imported=>{
    const previous=existing.get(imported.key);
    if(!previous)return imported;
    if(previous.currency!==imported.currency && Object.values(previous.economics||{}).some(value=>value!==null && value!=='') && Object.values(imported.economics).some(value=>value===null))
      throw new ApiError(400,'Pour changer de devise, renseigne tous les montants ou modifie la fiche manuellement.');
    return {...previous,...Object.fromEntries(Object.entries(imported).filter(([key,value])=>value!==''&&!['source','sourceId','observedAt','decision','economics'].includes(key))),
      economics:{...previous.economics,...Object.fromEntries(Object.entries(imported.economics).filter(([,value])=>value!==null))}};
  });
  if(imports.length) await db.batch(imports.map(({key,id:ignoredId,updatedAt:ignoredDate,analysis:ignoredAnalysis,...product})=>db.prepare(`INSERT INTO products (id,user_id,external_key,payload,updated_at) VALUES (?,?,?,?,?)
    ON CONFLICT(user_id,external_key) DO UPDATE SET payload=excluded.payload,updated_at=excluded.updated_at`)
    .bind(crypto.randomUUID(),user,key,JSON.stringify(product),stamp)));
  return json({imported:imports.length});
});
export const exportProducts=api(async(request,user)=>{
  const template=new URL(request.url).searchParams.get('template')==='1';
  return new Response(exportCsv(template?[]:await allProducts(user)),{headers:{'Content-Type':'text/csv; charset=utf-8','Content-Disposition':'attachment; filename="product-radar.csv"','Cache-Control':'no-store'}});
});
export const pipeline=api(async(_request,user)=>{
  const db=database(); await recoverRuns(user);
  const id=crypto.randomUUID(), startedAt=now();
  const admitted=await db.prepare("INSERT OR IGNORE INTO pipeline_runs (id,user_id,active_key,status,started_at,report) VALUES (?,?,?,'running',?,?)")
    .bind(id,user,user,startedAt,JSON.stringify({events:[{step:'start',message:'Collecte et analyse démarrées.',at:startedAt}]})).run();
  if(!admitted.meta.changes)throw new ApiError(409,'Une analyse est déjà en cours. Recharge le suivi dans quelques instants.');
  const report:any={events:[],discovery:{status:'not_checked',added:0},analyzed:0,ready:0};
  const event=(step:string,message:string)=>report.events.push({step,message,at:now()});
  let status='succeeded';
  try {
    const previous:any=await db.prepare("SELECT report FROM pipeline_runs WHERE user_id = ? AND id != ? AND status IN ('succeeded','partial') ORDER BY started_at DESC LIMIT 1").bind(user,id).first();
    const prior=previous?JSON.parse(previous.report).discovery:null;
    const products=await allProducts(user);
    if(prior?.checkedAt && Date.now()-Date.parse(prior.checkedAt)<15*60000) {
      report.discovery={...prior,added:0,cached:true};
      if(prior.status==='error')status='partial';
      event('discover','Dernière collecte réutilisée (moins de 15 minutes). Aucun nouvel appel au flux.');
    } else {
      try {
        const response=await fetch('https://www.kickstarter.com/projects/feed.atom',{
          headers:{'Accept':'application/atom+xml,application/rss+xml','User-Agent':'ProductRadar/1.0 (personal product research)'},
          signal:AbortSignal.timeout(8000),redirect:'error',
        });
        if(!response.ok)throw new Error('Source indisponible : HTTP '+response.status);
        if(Number(response.headers.get('content-length')||0)>1500000)throw new Error('Flux trop volumineux.');
        if(!response.body)throw new Error('Flux vide.');
        const reader=response.body.getReader(); let length=0, text='';const decoder=new TextDecoder();
        try { while(true) {const {done,value}=await reader.read();if(done)break;length+=value.length;if(length>1500000)throw new Error('Flux trop volumineux.');text+=decoder.decode(value,{stream:true});}text+=decoder.decode(); }
        finally {await reader.cancel();}
        const parsed=parseAtom(text);
        const known=new Set(products.filter(p=>p.url).map(p=>canonicalUrl(p.url)));
        const keys=new Set(products.map(p=>p.key));
        const fresh:Product[]=[];
        for(const product of parsed.products) {
          if(known.has(product.url)||keys.has(product.key))continue;
          known.add(product.url);keys.add(product.key);fresh.push(product);
          if(fresh.length>=25)break;
        }
        if(fresh.length)await db.batch(fresh.map(({key,...product})=>db.prepare('INSERT OR IGNORE INTO products (id,user_id,external_key,payload,updated_at) VALUES (?,?,?,?,?)')
          .bind(crypto.randomUUID(),user,key,JSON.stringify(validateProduct(product)),now())));
        report.discovery={status:'ok',checkedAt:now(),seen:parsed.seen,matched:parsed.products.length,added:fresh.length,skipped:parsed.skipped};
        event('discover',`${parsed.seen} entrées lues, ${parsed.products.length} pistes retenues par mots-clés, ${fresh.length} nouvelles fiches.`);
      } catch(error) {
        status='partial';report.discovery={status:'error',checkedAt:now(),added:0,error:(error as Error).message.slice(0,180)};
        event('discover','Le flux Kickstarter n’a pas répondu. Les fiches existantes sont conservées.');
      }
    }
    const current=await allProducts(user);
    const analyses=current.map(product=>analyze(product));
    report.analyzed=current.length;report.ready=analyses.filter(result=>result.stage==='review').length;
    report.incomplete=analyses.filter(result=>result.missing.length).length;
    event('deduplicate','Liens normalisés et doublons de collecte ignorés ; aucune fiche existante écrasée.');
    event('qualify',`${report.analyzed} fiches examinées, ${report.incomplete} avec informations manquantes.`);
    event('economics',`${report.ready} dossiers documentés à vérifier. Les coûts absents restent inconnus.`);
    event('finish','Analyse terminée. Aucun achat ou budget publicitaire engagé.');
  } catch {
    status='failed';event('error','L’analyse a été interrompue. Les données déjà enregistrées restent disponibles.');
  }
  await db.prepare('UPDATE pipeline_runs SET status=?,active_key=NULL,finished_at=?,report=? WHERE id=? AND user_id=?').bind(status,now(),JSON.stringify(report),id,user).run();
  return json({id,status,report});
});
