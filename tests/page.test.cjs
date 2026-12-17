const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const code = fs.readFileSync('android/page.js','utf8');

function fixture() {
  const styles = [];
  const slots = [];
  const videos = [
    {currentSrc:'https://video.example/a.mp4',src:'',querySelectorAll:()=>[]},
    {currentSrc:'https://video.example/hidden.m3u8',mediaKeys:{},querySelectorAll:()=>[]},
  ];
  class Element {
    matches() { return false; }
    querySelectorAll() { return slots; }
  }
  const document = {
    head:{append:e=>styles.push(e.textContent)},
    createElement:()=>({}),
    documentElement:new Element(),
    querySelectorAll:()=>videos,
  };
  const context = vm.createContext({document,Element,MutationObserver:class {observe(){}},setTimeout(){}});
  vm.runInContext(code,context);
  return {styles,slots,inspect:context.inspectPage};
}

test('Media probing skips protected sources and applies no CSS for a site exception',()=>{
  const f=fixture();
  const result=f.inspect(false,false,false,[],{});
  assert.equal(result.protectedMedia, true);
  assert.deepEqual(Array.from(result.urls),['https://video.example/a.mp4']);
  assert.equal(f.styles.length,0);
});

test('CSS is installed once per document. Consent handling is opt-in',()=>{
  const f=fixture();
  f.inspect(true,false,false,['.ad'],{});
  f.inspect(true,false,false,['.ad'],{});
  assert.deepEqual(f.styles,['.ad{display:none!important}']);
  const g=fixture();
  g.inspect(false,true,false,[],{});
  assert.match(g.styles[0],/#cookiebanner/);
});

test('Strict classifier requires both a layout match and label, and spares interactive content',()=>{
  const f=fixture();
  const hidden=[];
  function slot(id,interactive=false,width=300) {
    return {id,className:'',childNodes:[],closest:()=>null,querySelector:()=>interactive,
      getBoundingClientRect:()=>({width,height:250}),style:{setProperty:()=>hidden.push(id)}};
  }
  const text = {...slot('ad-editorial'), childNodes:[{}], firstChild:{nodeName:'#text'}};
  f.slots.push(text, slot('ad-frame'),slot('video'),slot('ad-action',true),slot('ad-story',false,740));
  f.inspect(true,false,true,[],{ad:6});
  assert.deepEqual(hidden,['ad-frame']);
});
