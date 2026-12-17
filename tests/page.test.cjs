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

  }
  const document = {
    head:{append:e=>styles.push(e.textContent)},
    createTreeWalker:root=>{
      let i=0;
      return {nextNode:()=>root===document.documentElement ? slots[i++] : null};
    },
    createElement:()=>({}),
    documentElement:new Element(),
    querySelectorAll:()=>videos,
  };
  let added;
  const context = vm.createContext({document,Element, NodeFilter:{SHOW_ELEMENT:1},
    MutationObserver:class {
      constructor(callback) { added = node => callback([{addedNodes:[node]}]); }
      observe() {}
      disconnect() { added = undefined; }
    },setTimeout(){}});
  vm.runInContext(code,context);
  return {styles,slots,videos,Element,insert:node=>added(node),inspect:context.inspectPage};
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

function slot(f, hidden, id, options={}) {
  const firstChild=options.child;
  return Object.assign(new f.Element(), {
    id, className:'', childNodes:firstChild?[firstChild]:[], firstChild,
    matches:s=>s.startsWith('div') || !!options.labelled,
    closest:()=>options.parent,
    getBoundingClientRect:()=>({width:options.width||300,height:250}),
    style:{setProperty:()=>hidden.push(id)}
  });
}

test('Pinned model protects controls, framed players, labelled regions and editorial content',()=>{
  const {execFileSync}=require('node:child_process');
  const weights=JSON.parse(execFileSync('python3',['-c',
    'import json; from tools import browser, page_tools; browser.CACHE.mkdir(parents=True, exist_ok=True); print(json.dumps(page_tools.model(browser.filters(browser.CACHE))[1]))'
  ],{encoding:'utf8'}));
  const f=fixture(), hidden=[];
  const iframe={nodeName:'IFRAME',matches:()=>true};
  for(const id of ['ad','ads','advert']) {
    for(const options of [{child:{nodeName:'#text'}},{child:{nodeName:'BUTTON'}},
      {child:{nodeName:'VIDEO'}},{child:iframe},{labelled:true},{parent:'main'},{width:740}]) {
      f.slots.push(slot(f,hidden,id+'-example',options));
    }
  }
  for(const id of ['player','navigation','video','ad-editor','ad-toolbar','ads-dialog']) {
    f.slots.push(slot(f,hidden,id));
  }
  f.slots.push(slot(f,hidden,'ad-banner'),slot(f,hidden,'ads-slot',
    {child:{nodeName:'IFRAME',matches:()=>false}}));
  f.inspect(false,false,true,[],weights);
  f.insert(slot(f,hidden,'advert'));
  assert.deepEqual(hidden,['ad-banner','ads-slot','advert']);
  assert.equal(f.styles.length,0);
});

test('Classifier has a document budget and stays off in Standard',()=>{
  const standard=fixture(), hidden=[];
  standard.slots.push(slot(standard,hidden,'ad'));
  standard.inspect(true,false,false,[],{ad:7});
  assert.equal(hidden.length,0);
  const f=fixture();
  for (let i=0;i<500;i++) f.slots.push(slot(f,hidden,'ad-'+i));
  f.inspect(true,false,true,[],{ad:7});
  assert.equal(hidden.length,250);
});

test('Media protection still detects keys beyond the source limit',()=>{
  const f=fixture();
  f.videos.unshift(...Array(35).fill(f.videos[0]));
  assert.equal(f.inspect(false,false,false,[],{}).protectedMedia,true);
});

test('Device probe touches only its own markers and reports blocked storage',()=>{
  const html=fs.readFileSync('tests/device/tools.html','utf8');
  const probe=html.split('<script id="profile-probe">')[1].split('</script>')[0];
  const values=new Map([['other','unrelated']]);
  const elements={}, cookies=new Map([['other','unrelated']]);
  const document={
    getElementById:id=>elements[id]??={},
    get cookie(){return Array.from(cookies,([k,v])=>k+'='+v).join('; ');},
    set cookie(line){
      const [key,value]=line.split(';')[0].split('=');
      if (line.includes('Max-Age=0')) cookies.delete(key);
      else cookies.set(key,value);
    }
  };
  const localStorage={getItem:key=>values.get(key),setItem:(k,v)=>values.set(k,v),removeItem:k=>values.delete(k)};
  vm.runInNewContext(probe,{document,localStorage,window:{addEventListener(){}}});
  assert.equal(elements.cookie.textContent,'Empty');
  for (const kind of ['regular','private','reset']) {
    elements[kind].onclick();
    const expected=kind==='reset'?'Empty':kind;
    assert.equal(elements.cookie.textContent,expected);
    assert.equal(elements.storage.textContent,expected);
  }
  assert.deepEqual([...cookies],[['other','unrelated']]);
  assert.deepEqual([...values],[['other','unrelated']]);
  localStorage.getItem=()=>{throw new Error('disabled');};
  elements.reset.onclick();
  assert.equal(elements.storage.textContent,'Unavailable');
});
