import test from 'node:test';
import assert from 'node:assert/strict';
import {auditSource, auditHTML, auditCSS, MAX_BYTES, MAX_FINDINGS} from '../dist/audit.mjs';
test('root direction with line',()=>assert.deepEqual(auditHTML('<!doctype html>\n<html lang="ar-IQ">'),[{rule:'html-rtl-dir',line:2,language:'ar-IQ'}]));
test('valid and invalid directions',()=>{assert.equal(auditHTML('<html lang="fa" dir="rtl">').length,0);assert.equal(auditHTML('<html lang="ar" dir="auto">').length,0);assert.equal(auditHTML('<html dir="">')[0].rule,'html-invalid-dir');assert.equal(auditHTML('<html lang="ar-Latn">').length,0);});
test('duplicate root attributes keep first occurrence',()=>{
 const cases=[
  ['<html lang=ar dir=ltr DIR=rtl>',['html-rtl-dir']],
  ['<html lang=en LANG=ar>',[]],
  ['<html LANG=ar lang=en>',['html-rtl-dir']],
  ['<html dir=rtl DIR=bad>',[]],
  ['<html dir=bad DIR=rtl>',['html-invalid-dir']],
  ['<html lang=ar dir DIR=rtl>',['html-invalid-dir']],
  ['<html lang=ar dir="" DIR=rtl>',['html-invalid-dir']]
 ]; for(const [markup,expected] of cases)assert.deepEqual(auditHTML(markup).map(f=>f.rule),expected);
});
test('ignore HTML-like text',()=>{for(const s of ['<!-- <html lang="ar"> -->','<script>const x="<html lang=ar>"</script>','<textarea><html lang=ar></textarea>','<style>/* <html lang=ar> */</style>'])assert.equal(auditHTML(s).length,0);});
test('CSS physical suggestions and line numbers',()=>{const {findings}=auditCSS('a {\n margin-left: 1rem;\n text-align: RIGHT; }');assert.deepEqual(findings.map(f=>[f.line,f.suggestion]),[[2,'margin-inline-start'],[3,'text-align: end']]);});
test('ignore CSS comments, quoted values and logical props',()=>{const css='a { /* left: 0 */ content: "right: 1"; margin-inline-start: 0; }';assert.equal(auditCSS(css).findings.length,0);});
test('nested rules and URLs',()=>assert.equal(auditCSS('@media (width > 500px) { a { background: url("x;{}.png"); margin-right: 0;} }').findings.length,1));
test('input bound',()=>assert.throws(()=>auditSource('css','x'.repeat(MAX_BYTES+1))));
test('report bound',()=>{const r=auditCSS('a {left:0}'.repeat(MAX_FINDINGS+1));assert.equal(r.findings.length,MAX_FINDINGS);assert.equal(r.truncated,true);});
test('embedded CSS offsets, mixed-case tags, and root findings',()=>{
 const src='<!doctype html>\n<html lang="ar">\n<STYLE\n media="screen"> .x {\n margin-left: 0;\n text-align: right; }</STYLE>\n<style>.y { float:left }</style>';
 assert.deepEqual(auditHTML(src).map(f=>[f.rule,f.line]),[['html-rtl-dir',2],['css-physical-property',5],['css-physical-value',6],['css-physical-value',7]]);
});
test('only CSS style types, including first duplicate attribute',()=>{
 for(const attr of ['',' type',' type=""',' TYPE="Text/CsS"',' type="text/css" type="text/plain"'])assert.equal(auditHTML('<style'+attr+'>a{left:0}</style>').length,1);
 for(const attr of [' type="text/plain"',' type="text/css; charset=utf-8"',' type="text/cſs"',' type="text/plain" type="text/css"'])assert.equal(auditHTML('<style'+attr+'>a{left:0}</style>').length,0);
});
test('style-like markup in comments and other raw text is ignored',()=>{
 const s='<!-- <style>a{left:0}</style> -->\n<script>const s="<style>a{left:0}</style>"</script>\n<textarea><style>a{left:0}</style></textarea>\n<title><style>a{left:0}</style></title>\n<a style="margin-left:0">x</a>\n<style>a{right:0}</style>';
 assert.deepEqual(auditHTML(s).map(f=>f.line),[6]);
});
test('global HTML report limit across style blocks includes root hint',()=>{
 const output=auditSource('html','<html lang="ar"><style>'+ 'a{left:0}'.repeat(600)+'</style><style>'+'a{right:0}'.repeat(600)+'</style>');
 assert.equal(output.findings.length,MAX_FINDINGS); assert.equal(output.findings[0].rule,'html-rtl-dir'); assert.equal(output.truncated,true);
});
test('HTML report does not mark exactly full results as truncated',()=>{
 const output=auditSource('html','<style>'+'a{left:0}'.repeat(MAX_FINDINGS)+'</style><style>a{margin-inline-start:1rem}</style>');
 assert.equal(output.findings.length,MAX_FINDINGS);assert.equal(output.truncated,false);
});

test('asymmetric shorthand properties and logical alternatives',()=>{
 const cases={
  margin:'margin-block / margin-inline',padding:'padding-block / padding-inline',
  inset:'inset-block / inset-inline','scroll-margin':'scroll-margin-block / scroll-margin-inline',
  'scroll-padding':'scroll-padding-block / scroll-padding-inline',
  'border-width':'border-block-width / border-inline-width','border-style':'border-block-style / border-inline-style',
  'border-color':'border-block-color / border-inline-color'
 };
 for(const [property,suggestion] of Object.entries(cases)){
  const value=({'border-style':'solid dashed none dotted','border-color':'red blue green purple'})[property]??'1px 2px 3px 4px';
  assert.deepEqual(auditCSS('a {\n '+property+': '+value+'; }').findings,[{rule:'css-physical-shorthand',line:2,property,suggestion}]);
 }
});
test('shorthand functions, comments and important',()=>{
 const {findings}=auditCSS('a {\n MARGIN: 0 calc(1px + 2%) /* note */ 0 min(3px, 4%) ! IMPORTANT;}');
 assert.equal(findings.length,1);assert.equal(findings[0].rule,'css-physical-shorthand');assert.equal(findings[0].line,2);
 assert.equal(auditCSS('a {border-color: red rgb(1, 2, 3) red rgb(4, 5, 6)}').findings[0].rule,'css-physical-shorthand');
});
test('shorthand symmetric or ambiguous values',()=>{
 for(const value of ['0','0 1px','0 1px 2px','0 1px 2px 1px','0 calc(1px + 2%) 0 calc(1px + 2%)','0 1px 2px 3px 4px','var(--values) 1px 2px 3px','0 env(foo) 2px 3px','0 attr(data-x px) 2px 3px','0 1px 2px 3px / 4px','0 "1px" 2px 3px',String.raw`0 1px 2px \33px`,'0 calc(1px] 2px 3px'])
  assert.deepEqual(auditCSS('a { margin: '+value+'; }').findings,[],value);
 assert.deepEqual(auditCSS('a { margin-inline: 1px 2px; border-radius: 0 1px 2px 3px }').findings,[]);
});
test('shorthand embedded CSS document line',()=>{
 const findings=auditHTML('<style>\n a {\n padding: 1px 2px 3px 4px;\n }\n</style>');
 assert.deepEqual(findings.map(f=>[f.rule,f.line]),[['css-physical-shorthand',3]]);
});
