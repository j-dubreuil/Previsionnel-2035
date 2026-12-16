// ---- verrou ----
// Le mot de passe n'est jamais enregistré : seule la clé dérivée, non exportable, est conservée (IndexedDB).
if(ENC&&!DATA){$('lock').hidden=false;
if(SHARED){$('pwr').closest('label').hidden=true;$('pwmsg').textContent='Sur cette adresse, le déverrouillage n’est pas conservé : il faudra ressaisir le mot de passe à chaque ouverture.'}
$('lock').addEventListener('submit',async e=>{e.preventDefault();const pw=$('pw').value;$('pwmsg').textContent='Vérification…';
try{const key=await deriveKey(pw);await openData(key);await keySave(key,$('pwr').checked);$('pw').value='';location.reload()}
catch(err){$('pwmsg').textContent='Mot de passe incorrect.'}})}
if(ENC&&DATA){$('relock').hidden=false;$('relock').addEventListener('click',async()=>{await keyDel();try{sessionStorage.removeItem('benef2035-session')}catch(_){}location.reload()})}

// ---- classement automatique ----
const GEN=[
[/CFE|COTISATION FONCIERE/,'impots'],
[/RBT ERREUR|ERREUR PAIEMENT/,'hon'],
[/^CHEQUE \d/,'retro'],
[/^VIR PERSO|^VIR INST PERSO|APPORT PERSO|PRELEVEMENT A LA SOURCE|DGFIP|DIR\. GENE\. DES FINANCES|ANCV|SARCEL|LIVRET|EPARGNE|EUROCOMPTE SERENITE|\bSIP\b/,'perso'],
[/TROP PERCU BUREAU CPTS/,'gains'],
[/COTISATION CPTS|ORDRE DES MEDECINS|COTIS ORDRE|CNOM/,'cotpro'],
[/CPTS|SISA|\bMSP\b|IND SNP|\bACI\b|^FORFAIT (JANVIER|FEVRIER|MARS|AVRIL|MAI|JUIN|JUILLET|AOUT|SEPTEMBRE|OCTOBRE|NOVEMBRE|DECEMBRE)|INDEMNITE|^IK |CHARGES CABINET|REDEVANCE/,'gains'],
[/RETRO|TROP PERCU|RBT ERREUR|REMPLA/,'retro'],
[/COMPTA|EXPERT.?COMPTABLE|\bSCP\b|HUISSIER|NOTAIRE|AVOCAT/,'honoraires'],
[/URSSAF|CARMF|CARPIMKO|CIPAV|CNAVPL|CARCDSF|CARPV/,'urssaf'],
[/AUTOMOBILE AA/,'vehicule'],
[/MACSF|ASSUR/,'assurances'],
[/EURO-INFORMATION/,'location'],
[/BOUYGUES|ORANGE|\bSFR\b|FREE MOBILE|BUREAU VALLEE|PAIEMENT CB .* GIVORS/,'bureau'],
[/INTERETS/,'financiers'],
[/INDY|FACT SGT|FORFAIT COM|COMM INTERVENTION|COMCB|FRAIS|COTIS(ATION)? CARTE/,'gestion']];
const RULES=[...(DATA?.rules||[]).map(([r,c])=>[new RegExp(r),c]),...GEN];
const HON=/REMCB|CPAM|C\.P\.A\.M|\bMSA\b|MGEN|CAMIEG|MUTUELLE|PREVOYANCE|REM CHQ|VRST|VERSEMENT ESP|INTERIALE|CPRPF|PAYPAL|CAISSE/;
// Classement d'une opération : règles personnelles (données chiffrées) d'abord, puis règles génériques.
// Le texte analysé contient le libellé et les lignes de détail du relevé. Un crédit non reconnu va en « à vérifier ».
function classify(lib,a){if(/DOCTOLIB/.test(lib))return a>0?'hon':'gestion';if(a<0&&/CPTS|SISA|\bMSP\b/.test(lib)&&!/COTISATION|TROP PERCU/.test(lib))return'verif';for(const[r,c]of RULES)if(r.test(lib))return c;return a>0&&HON.test(lib)?'hon':'verif'}

// ---- outils ----
const AMT=/^\d{1,3}(?:\.\d{3})*,\d{2}$/,DT=/^(\d\d)\/(\d\d)\/(\d{4})$/;
const pa=x=>{x=String(x).replace(/[\s  €]/g,'');if(!x)return 0;if(x.includes(','))x=x.replace(/\./g,'').replace(',','.');return parseFloat(x)||0};
const iso=d=>{let m=String(d).trim().match(/^(\d{1,2})[\/.-](\d{1,2})[\/.-](\d{2,4})$/);if(m){const y=m[3].length===2?'20'+m[3]:m[3];return `${y}-${m[2].padStart(2,'0')}-${m[1].padStart(2,'0')}`}m=String(d).trim().match(/^(\d{4})-(\d{2})-(\d{2})/);return m?m[0]:null};
const nk=(d,l,a)=>d+'|'+Math.round(a*100)+'|'+String(l).toUpperCase().replace(/[^A-Z0-9]/g,'').slice(0,10);

// ---- lecture PDF (Crédit Mutuel) ----
let PJ=null;
// pdf.js est servi avec l'application (aucun repli vers un CDN : un import dynamique ne permet pas de vérifier l'intégrité).
// Le « worker » est chargé dans la page (globalThis.pdfjsWorker) : la lecture se fait sans Web Worker séparé.
async function pdfjs(){if(PJ)return PJ;const base=new URL('.',location.href).href;
try{globalThis.pdfjsWorker=await import(base+'pdf.worker.min.mjs');PJ=await import(base+'pdf.min.mjs')}
catch(e){throw new Error('lecteur PDF indisponible (fichiers pdf.min.mjs et pdf.worker.min.mjs introuvables à côté de la page)')}
return PJ}
// Lecture d'un relevé PDF du Crédit Mutuel : les colonnes Débit et Crédit sont repérées par la position horizontale
// de leurs en-têtes ; le texte vertical de la marge gauche est ignoré ; les totaux du relevé servent de contrôle.
async function parsePdf(buf){const lib=await pdfjs();
const doc=await lib.getDocument({data:buf,isEvalSupported:false,disableFontFace:true}).promise;
const out=[];let tot=null,cur=null,dR=null,cR=null,lx=null,fin=null;
for(let p=1;p<=doc.numPages;p++){const tc=await(await doc.getPage(p)).getTextContent();
const its=tc.items.filter(i=>i.str&&i.str.trim()).map(i=>({s:i.str.trim(),x:i.transform[4],y:i.transform[5],r:i.transform[4]+i.width}));
const lines=[];for(const it of its){let L=lines.find(l=>Math.abs(l.y-it.y)<2.5);if(!L){L={y:it.y,it:[]};lines.push(L)}L.it.push(it)}
lines.sort((a,b)=>b.y-a.y);
for(const L of lines){let f=L.it.sort((a,b)=>a.x-b.x);const fd=f.findIndex(i=>DT.test(i.s));f=fd>0&&f.slice(0,fd).every(i=>i.x<40)?f.slice(fd):f.filter(i=>i.x>=40||f.length===1);if(!f.length)continue;const txt=f.map(i=>i.s).join(' ');
const di=f.findIndex(i=>/^Débit/.test(i.s)),ci=f.findIndex(i=>/^Crédit/.test(i.s));
if(di>=0&&ci>=0){const edge=k=>f[k+1]&&/^EUROS$/.test(f[k+1].s)?f[k+1].r:f[k].r;dR=edge(di);cR=edge(ci);cur=null;continue}
if(/Total des mouvements/.test(txt)){const am=f.filter(i=>AMT.test(i.s)).map(i=>pa(i.s));tot=[am[0]||0,am[1]||0];cur=null;continue}
const sm=txt.match(/SOLDE (CREDITEUR|DEBITEUR) AU (\d\d\/\d\d\/\d{4})/);if(sm){fin=sm[2];cur=null;continue}
if(/Information sur la protection|Sous réserve|^HT\.|RELEVE ET INFORMATIONS/.test(txt)){cur=null;continue}
const m=txt.match(/^(\d\d\/\d\d\/\d{4})\s+(\d\d\/\d\d\/\d{4})\s+(.*?)\s*(\d{1,3}(?:\.\d{3})*,\d{2})$/);
if(m&&dR!=null){const last=f[f.length-1],a=pa(m[4]),deb=Math.abs(last.r-dR)<Math.abs(last.r-cR);
const li=f.find(i=>!DT.test(i.s)&&i.x>f[0].x+20);lx=li?li.x:null;
cur={d:iso(m[1]),lib:m[3].replace(/\s+/g,' ').trim(),a:deb?-a:a,det:[]};out.push(cur);continue}
if(cur&&lx!=null&&Math.abs(f[0].x-lx)<15&&!/^(ICS|RUM) :/.test(txt))cur.det.push(txt)}}
const D=out.reduce((s,o)=>s+(o.a<0?-o.a:0),0),C=out.reduce((s,o)=>s+(o.a>0?o.a:0),0);
const ok=tot?Math.abs(D-tot[0])<0.01&&Math.abs(C-tot[1])<0.01:null;
return{ops:out.map(o=>{let lib=o.lib;if(/^VIR INST (MSP|SISA)/.test(lib)&&o.det.length)lib+=' — '+o.det[o.det.length-1];if(/DIR\. GENE|DGFIP/.test(lib)&&/CFE|COTISATION FONCIERE/.test(o.det.join(' ')))lib+=' — CFE';return[o.d,lib.slice(0,70),Math.round(o.a*100)/100,o.det.join(' ')]}),ok,fin,D,C}}

// ---- lecture CSV ----
// Lecture d'un export CSV : séparateur deviné (; tabulation ,), colonnes reconnues par leur intitulé,
// montant unique ou colonnes Débit / Crédit, nombres au format français.
function parseCsv(text){const lines=text.replace(/^﻿/,'').split(/\r?\n/).filter(l=>l.trim());if(lines.length<2)throw new Error('fichier vide');
const sep=[';','\t',','].map(c=>[c,(lines[0].split(c).length)]).sort((a,b)=>b[1]-a[1])[0][0];
const split=l=>{const o=[];let c='',q=false;for(const ch of l){if(ch==='"'){q=!q;continue}if(ch===sep&&!q){o.push(c);c=''}else c+=ch}o.push(c);return o.map(x=>x.trim())};
const H=split(lines[0]).map(h=>h.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g,''));
const fi=re=>H.findIndex(h=>re.test(h));
const iD=H.findIndex(h=>/date/.test(h)&&!/valeur/.test(h)),iL=fi(/libelle|operation|description|intitule|motif/),iDe=fi(/debit/),iCr=fi(/credit/),iM=fi(/montant|amount|somme/);
if(iD<0||iL<0||(iM<0&&iDe<0&&iCr<0))throw new Error('colonnes date, libellé et montant introuvables');
const ops=[];for(const l of lines.slice(1)){const c=split(l);const d=iso(c[iD]);if(!d)continue;
let a=iM>=0?pa(c[iM]):(iCr>=0?Math.abs(pa(c[iCr])):0)-(iDe>=0?Math.abs(pa(c[iDe])):0);if(!a)continue;
ops.push([d,(c[iL]||'').replace(/\s+/g,' ').trim().slice(0,70),Math.round(a*100)/100])}
return{ops,ok:null}}

// ---- import ----
function log(msg,cl){const p=document.createElement('div');if(cl)p.className=cl;p.textContent=msg;$('implog').appendChild(p)}
$('bImp').addEventListener('click',()=>$('imp').click());
$('imp').addEventListener('change',async e=>{const files=[...e.target.files];e.target.value='';if(!files.length)return;$('implog').innerHTML='';
// Doublons : même date, montant et début de libellé. Entre un PDF et un CSV les libellés diffèrent :
// on compare alors seulement la date et le montant aux opérations venues de l'autre format.
const cnt=new Map();OPS.forEach(o=>{const k=nk(o[0],o[1],o[2]);cnt.set(k,(cnt.get(k)||0)+1)});
const src=o=>o[4]==='m'?'m':o[4]==='csv'?'csv':'pdf',ak=(d,a)=>d+'|'+Math.round(a*100);
const cntA={pdf:new Map(),csv:new Map()};OPS.forEach(o=>{const s=src(o);if(s!=='m'){const k=ak(o[0],o[2]);cntA[s].set(k,(cntA[s].get(k)||0)+1)}});
let added=0,maxD=null;const spent={};
for(const f of files){try{log(`Lecture de ${f.name}…`);
const isPdf=/\.pdf$/i.test(f.name)||f.type==='application/pdf';
const r=isPdf?await parsePdf(new Uint8Array(await f.arrayBuffer())):parseCsv(await f.text());const me=isPdf?'pdf':'csv',other=isPdf?'csv':'pdf';
let n=0,dup=0,xdup=0;for(const[d,l,a,h]of r.ops){const k=nk(d,l,a);if(cnt.get(k)>0){cnt.set(k,cnt.get(k)-1);dup++;continue}
const k2=ak(d,a);if(cntA[other].get(k2)>0){cntA[other].set(k2,cntA[other].get(k2)-1);xdup++;continue}
const c=classify((l+' '+(h||'')).toUpperCase(),a);S.extra.push([d,l,a,c,me]);n++;added++;if(!maxD||d>maxD)maxD=d;if(a<0&&d.startsWith(String(timeInfo().y)))(spent[c]=(spent[c]||0)-a)}
const chk=r.ok===true?' Totaux du relevé vérifiés.':r.ok===false?' Attention : les totaux ne correspondent pas au relevé, vérifiez les lignes.':'';
$('implog').lastChild.textContent=`${f.name} : ${r.ops.length} opérations lues, ${n} ajoutées, ${dup+xdup} déjà présentes${xdup?` (dont ${xdup} reconnues par date et montant dans l’autre format)`:''}.${chk}${isPdf?'':' Un CSV ne contient pas les lignes de détail du relevé : vérifiez le classement des versements CPTS, SISA et des prélèvements des impôts (CFE).'}`;
$('implog').lastChild.className=r.ok===false||!r.ops.length?'ko':'ok'}
catch(err){$('implog').lastChild.textContent=`${f.name} : lecture impossible (${err.message||err}).`;$('implog').lastChild.className='ko'}}
if(added){S.fromOps=true;if(maxD&&maxD>S.date)S.date=maxD;for(const[c,v]of Object.entries(spent)){const m=consumeReste(c,v);if(m)log(m)}refreshOps();applyOps();renderForms();renderSum();renderOps();update();
log(`${added} opération${added>1?'s':''} ajoutée${added>1?'s':''}. Vérifiez leur classement ci-dessous (filtre « Exclu : à vérifier »).`);
const yI=maxD&&+maxD.slice(0,4),yS=timeInfo().y;if(yI&&yI!==yS)log(`Ces relevés concernent ${yI} alors que l’exercice affiché est ${yS} : pour les voir dans l’estimation, réglez la date de situation au 31/12/${yI} (onglet Estimation, Paramètres).`,'ko')}});
$('bRmImp').addEventListener('click',()=>{const n=S.extra.length;if(!n){$('implog').textContent='Aucune opération importée.';return}
prev=JSON.stringify(S);const mx=S.extra.reduce((m,o)=>o[0]>m?o[0]:m,'');S.extra=[];refreshOps();
if(S.date===mx){const rest=OPS.reduce((m,o)=>o[0]>m?o[0]:m,'');if(rest)S.date=rest}applyOps();renderForms();renderSum();renderOps();update();
$('implog').innerHTML=`<div>${n} opérations importées retirées. <button type="button" class="lk" id="undoImp" style="color:var(--pink)">Annuler</button></div>`;
$('undoImp').addEventListener('click',()=>{S=JSON.parse(prev);prev=null;refreshOps();applyOps();renderForms();renderSum();renderOps();update();$('implog').textContent='Retrait annulé.'})});
