// Runs in an isolated world on the active main document. No network requests.
function inspectPage(cosmetic, consent, strict, selectors, weights) {
  if (!globalThis.inzyApplied) {
    globalThis.inzyApplied = true;
    if (cosmetic || consent) {
      const style = document.createElement('style');
      let css = '';
      if (cosmetic) {
        for (let i = 0; i < selectors.length; i += 128) {
          css += selectors.slice(i, i + 128).join(',') + '{display:none!important}';
        }
      }
      if (consent) {
        css += '#onetrust-banner-sdk,#onetrust-consent-sdk .onetrust-pc-dark-filter,'
             + '#cookie-law-info-bar,.cc-banner,#cookiebanner{display:none!important}';
      }
      style.textContent = css;
      (document.head || document.documentElement).append(style);
    }
    if (strict) {
      // Classify only empty or framed display slots. Never inspect page text or form values.
      let remaining = 250;
      let visits = 2000;
      const classify = slot => {
        if (!slot.matches('div[id],div[class],aside[class],ins[class]')) return;
        remaining--;
        if (slot.closest('form,article,main,nav,[role=dialog],[contenteditable]') ||
            slot.matches('[role],[aria-label],[aria-labelledby],[tabindex]')) return;
        // Do not collapse visible copy, controls or framed content with accessible labels.
        if (slot.childNodes.length) {
          const child = slot.firstChild;
          if (slot.childNodes.length !== 1 || child.nodeName !== 'IFRAME' ||
              child.matches('[title],[aria-label],[aria-labelledby],[allowfullscreen]')) return;
        }
        const tokens = new Set((slot.id + ' ' + slot.className).slice(0, 200)
          .toLowerCase().split(/[^a-z0-9]+/));
        let score = 0;
        for (const token of tokens) {
          if (Object.hasOwn(weights, token)) score += weights[token];
        }
        if (score < 5) return;
        const {width, height} = slot.getBoundingClientRect();
        if (['300x250','728x90','320x50','160x600','970x250'].includes(width+'x'+height))
          slot.style.setProperty('display', 'none', 'important');
      };
      // Bound total traversal, including added subtrees, without materializing a page-sized list.
      const inspect = root => {
        if (!(root instanceof Element)) return;
        const walker = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT);
        let slot = root;
        while (slot && remaining && visits) {
          visits--;
          classify(slot);
          slot = walker.nextNode();
        }
      };
      inspect(document.documentElement);
      if (remaining && visits) {
        const observer = new MutationObserver(records => {
          for (const record of records) {
            for (const node of record.addedNodes) {
              if (!remaining || !visits) { observer.disconnect(); return; }
              inspect(node);
            }
          }
        });
        observer.observe(document.documentElement, {subtree:true,childList:true});
        setTimeout(() => observer.disconnect(), 10000);
      }
    }
  }
  const sources = new Set();
  let protectedMedia = false;
  let checked = 0;
  const add = url => {
    if (url && url.length <= 8192 && sources.size < 32) sources.add(url);
  };
  for (const video of document.querySelectorAll('video')) {
    if (video.mediaKeys) {
      protectedMedia = true;
      continue;
    }
    if (video.srcObject || ++checked > 16) continue;
    add(video.currentSrc);
    add(video.src);
    for (const source of video.querySelectorAll('source[src]')) {
      if (sources.size === 32) break;
      add(source.src);
    }
  }
  return {protectedMedia, urls: [...sources]};
}
