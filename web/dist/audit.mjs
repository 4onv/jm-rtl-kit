export const MAX_BYTES = 1024 * 1024;
export const MAX_FINDINGS = 1000;
const rtlLangs = new Set(['ar','fa','he','iw','ur','ps','dv','yi','ug','sd','ckb']);
const rtlScripts = new Set(['arab','hebr','thaa','nkoo','adlm','syrc','samr','mand']);
const ltrScripts = new Set(['latn','cyrl','grek','deva']);
const physical = Object.fromEntries([
 ['left','inset-inline-start'],['right','inset-inline-end'],
 ...['margin','padding','border','scroll-margin','scroll-padding'].flatMap(p=>[['left','start'],['right','end']].map(([s,l])=>[p+'-'+s,p+'-inline-'+l])),
 ...[['left','start'],['right','end']].flatMap(([s,l])=>['color','style','width'].map(p=>['border-'+s+'-'+p,'border-inline-'+l+'-'+p])),
 ['border-top-left-radius','border-start-start-radius'],['border-top-right-radius','border-start-end-radius'],
 ['border-bottom-left-radius','border-end-start-radius'],['border-bottom-right-radius','border-end-end-radius']
]);
const lines = s => (s.match(/\n/g)||[]).length;
function rtlExpected(lang) {
 const parts=lang.toLowerCase().split('-'); let n=1;
 if(parts[0].length>=2&&parts[0].length<=3) while(n<=3&&/^[a-z]{3}$/.test(parts[n]||'')) n++;
 if(rtlScripts.has(parts[n]))return true;
 if(ltrScripts.has(parts[n]))return false;
 return rtlLangs.has(parts[0]);
}
function decodeAttr(s) {
 return s.replace(/&(?:#(x[0-9a-f]+|[0-9]+)|([a-z]+));/gi,(all,num,name)=>{
  if(num){const cp=num[0].toLowerCase()==='x'?parseInt(num.slice(1),16):Number(num);return cp>0&&cp<=0x10ffff?String.fromCodePoint(cp):'\uFFFD';}
  return ({amp:'&',lt:'<',gt:'>',quot:'"',apos:"'"})[name.toLowerCase()]??all;
 });
}
function attrs(text) {
 const map=new Map(); const re=/([^\s"'=<>\x60\/]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>\x60]+)))?/g;
 for(const m of text.matchAll(re)){const name=m[1].toLowerCase();if(!map.has(name))map.set(name,decodeAttr(m[2]??m[3]??m[4]??''));}
 return map;
}
function endTag(source, i) {
 let quote=''; for(;i<source.length;i++){const c=source[i];if(quote){if(c===quote)quote='';}else if(c==='"'||c==="'")quote=c;else if(c==='>')return i;}
 return -1;
}
function documentReview(source) {
 const re=/<!--|<!|<\?|<\/?([a-z][a-z0-9:-]*)/gi;
 const raw=new Set(['script','style','textarea','title','xmp','iframe','noembed','noframes','plaintext']);
 let last=0,line=1,m,root=null,truncated=false;
 const styleFindings=[];
 while((m=re.exec(source))){
  line+=lines(source.slice(last,m.index)); last=m.index;
  if(m[0]==='<!--'){
   const end=source.indexOf('-->',re.lastIndex);if(end<0)break;re.lastIndex=end+3;continue;
  }
  const end=endTag(source,re.lastIndex);if(end<0)break;
  if(m[1]&&!m[0].startsWith('</')&&/^[\s/>]$/.test(source[re.lastIndex]||'>')){
   const tag=m[1].toLowerCase();
   if(tag==='html'&&!root)root={line,attrs:attrs(source.slice(re.lastIndex,end))};
   if(raw.has(tag)){
    if(tag==='plaintext')break;
    const closing=new RegExp('</'+tag+'(?=[\\s/>])','gi');closing.lastIndex=end+1;
    const close=closing.exec(source);if(!close)break;
    const closeEnd=endTag(source,closing.lastIndex);if(closeEnd<0)break;
    if(tag==='style'&&!truncated){
     const styleType=attrs(source.slice(re.lastIndex,end)).get('type')??'';
     if(styleType===''||/^[\x00-\x7f]+$/.test(styleType)&&styleType.toLowerCase()==='text/css'){
      const offset=line-1+lines(source.slice(m.index,end+1));
      const r=auditCSS(source.slice(end+1,close.index));
      for(const f of r.findings){
       if(styleFindings.length===MAX_FINDINGS){truncated=true;break;}
       styleFindings.push({...f,line:f.line+offset});
      }
      truncated ||= r.truncated;
     }
    }
    re.lastIndex=closeEnd+1;continue;
   }
  }
  re.lastIndex=end+1;
 }
 const findings=[];
 if(root){
  const {line,attrs:a}=root,lang=(a.get('lang')||'').trim(),dir=(a.get('dir')||'').trim().toLowerCase();
  if(a.has('dir')&&!['rtl','ltr','auto'].includes(dir))findings.push({rule:'html-invalid-dir',line,language:lang});
  else if(lang&&rtlExpected(lang)&&['','ltr'].includes(dir))findings.push({rule:'html-rtl-dir',line,language:lang});
 }
 const all=findings.concat(styleFindings);
 return {findings:all.slice(0,MAX_FINDINGS),truncated:truncated||all.length>MAX_FINDINGS};
}
export function auditHTML(source) {return documentReview(source).findings;}
function* segments(source) {
 let buf=[],depth=0,groups=0,startLine=1,line=1,i=0;
 while(i<source.length){
  const ch=source[i];
  if(source.startsWith('/*',i)){
   const close=source.indexOf('*/',i+2),end=close<0?source.length:close+2,chunk=source.slice(i,end);
   buf.push(chunk.replace(/[^\n]/g,' '));line+=lines(chunk);i=end;continue;
  }
  if(ch==='"'||ch==="'"){
   let end=i+1;while(end<source.length){if(source[end]==='\\'){end=Math.min(source.length,end+2);continue;}if(source[end]===ch){end++;break;}end++;}
   const chunk=source.slice(i,end);buf.push(chunk.replace(/[^\n]/g,'~'));line+=lines(chunk);i=end;continue;
  }
  if(ch==='\\'){const chunk=source.slice(i,i+2);buf.push(chunk.replace(/[^\n]/g,'~'));line+=lines(chunk);i+=chunk.length;continue;}
  if(ch==='('||ch==='[')groups++;
  else if(ch===')'||ch===']')groups=Math.max(0,groups-1);
  if(groups===0&&'{};'.includes(ch)){
   if(depth&&ch!=='{')yield [startLine,buf.join('')];
   if(ch==='{')depth++;else if(ch==='}')depth=Math.max(0,depth-1);
   buf=[];startLine=line;
  }else buf.push(ch);
  if(ch==='\n')line++;i++;
 }
}
// Four-value physical shorthands are ordered top, right, bottom, left.
const shorthands=Object.fromEntries([
 ...['margin','padding','inset','scroll-margin','scroll-padding'].map(p=>[p,p+'-block / '+p+'-inline']),
 ...['width','style','color'].map(p=>['border-'+p,'border-block-'+p+' / border-inline-'+p])
]);
const cssSpace=' \t\n\r\f';
function asymmetricShorthand(value){
 value=value.replace(/[ \t\n\r\f]*![ \t\n\r\f]*important[ \t\n\r\f]*$/i,'').replace(/^[ \t\n\r\f]+|[ \t\n\r\f]+$/g,'');
 if(value.includes('~')||/\b(?:var|env|attr)[ \t\n\r\f]*\(/i.test(value))return false;
 const tokens=[],stack=[];let start=0;
 for(let i=0;i<value.length;i++){
  const ch=value[i];
  if(ch==='('||ch==='[')stack.push(ch==='('?')':']');
  else if(ch===')'||ch===']'){if(!stack.length||stack.pop()!==ch)return false;}
  else if(!stack.length){
   if(',/!'.includes(ch))return false;
   if(cssSpace.includes(ch)){
    if(start<i)tokens.push(value.slice(start,i));
    start=i+1;
    if(tokens.length>=4)return false;
   }
  }
 }
 if(stack.length)return false;
 if(start<value.length)tokens.push(value.slice(start));
 return tokens.length===4&&tokens[1]!==tokens[3];
}
export function auditCSS(source) {
 const findings=[];let truncated=false;
 for(const [start,segment] of segments(source)){
  const m=/^(\s*)([a-zA-Z-]+)\s*:\s*([\s\S]*?)\s*$/.exec(segment);if(!m)continue;
  const property=m[2].toLowerCase(),value=m[3];const line=start+lines(m[1]);let f=null;
  if(Object.hasOwn(physical,property))f={rule:'css-physical-property',line,property,suggestion:physical[property]};
  else if(Object.hasOwn(shorthands,property)&&asymmetricShorthand(value))f={rule:'css-physical-shorthand',line,property,suggestion:shorthands[property]};
  else if(['text-align','float','clear'].includes(property)){
   const v=/^(left|right)\s*(?:!\s*important)?$/i.exec(value);
   if(v){const side=v[1].toLowerCase(),logical=(property==='text-align'?'':'inline-')+(side==='left'?'start':'end');f={rule:'css-physical-value',line,property,value:side,suggestion:property+': '+logical};}
  }
  if(f){if(findings.length===MAX_FINDINGS){truncated=true;break;}findings.push(f);}
 }
 return {findings,truncated};
}
export function auditSource(type,source){
 if(typeof source!=='string')throw new Error('Invalid input');
 if(new TextEncoder().encode(source).length>MAX_BYTES)throw new Error('Source exceeds 1 MiB');
 if(type==='html')return documentReview(source);
 if(type==='css')return auditCSS(source);
 throw new Error('Unknown file type');
}
