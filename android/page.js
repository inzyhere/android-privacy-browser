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
    if (strict && cosmetic) {
      // Classify only empty or framed display slots. Never inspect page text or form values.
      let remaining = 250;
      const inspect = root => {
        if (!remaining || !(root instanceof Element)) return;
        const selector = 'div[id],div[class],aside[class],ins[class]';
        const children = root.querySelectorAll(selector);
        const candidates = root.matches(selector) ? [root, ...children] : children;
        for (const slot of candidates) {
          if (--remaining <= 0) break;
          if (slot.closest('form,article,main,nav,[role=dialog],[contenteditable]') ||
              slot.querySelector('video,audio,button,input,a,form,article,main,[role=button]')) continue;
          const tokens = new Set((slot.id + ' ' + slot.className).slice(0, 200)
            .toLowerCase().split(/[^a-z0-9]+/));
          let score = 0;
          for (const token of tokens) {
            if (Object.hasOwn(weights, token)) score += weights[token];
          }
          if (score < 5) continue;
          // Keep text and editorial content, even when names and geometry resemble ad slots.
          if (slot.childNodes.length &&
              !(slot.childNodes.length === 1 && slot.firstChild.nodeName === 'IFRAME')) continue;
          const {width, height} = slot.getBoundingClientRect();
          if (['300x250','728x90','320x50','160x600','970x250'].includes(width+'x'+height))
            slot.style.setProperty('display', 'none', 'important');
        }
      };
      inspect(document.documentElement);
      if (remaining) {
        const observer = new MutationObserver(records => {
          for (const record of records) {
            for (const node of record.addedNodes) {
              if (!remaining) { observer.disconnect(); return; }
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
  for (const video of Array.from(document.querySelectorAll('video')).slice(0, 16)) {
    if (video.mediaKeys) {
      protectedMedia = true;
      continue;
    }
    if (video.srcObject) continue;
    sources.add(video.currentSrc);
    sources.add(video.src);
    for (const source of video.querySelectorAll('source[src]')) sources.add(source.src);
  }
  return {protectedMedia, urls: [...sources].filter(url => url && url.length <= 8192).slice(0, 32)};
}
