// Minimal-DOM smoke test for web/plan-panel.js against the live server API.
// Not a real browser; it exercises the module's fetch + render logic.
const BASE = 'http://127.0.0.1:8080';

function makeNode(tag) {
  return {
    tagName: tag, className: '', textContent: '', innerHTML: '',
    children: [], childNodes: [],
    append(...kids) {
      for (const k of kids) {
        if (k == null) continue;
        this.children.push(k);
        this.childNodes.push(k);
      }
    },
    replaceChildren() { this.children = []; this.childNodes = []; },
    addEventListener() {},
    setAttribute() {},
  };
}

const root = makeNode('section');
globalThis.document = {
  getElementById(id) { return id === 'plan-panel' ? root : null; },
  createElement: makeNode,
};
const realFetch = globalThis.fetch;
globalThis.fetch = (u, opts) => realFetch(new URL(u, BASE).toString(), opts);

await import('file:///workspace/web/plan-panel.js');
await new Promise(r => setTimeout(r, 2500));

function walk(n, depth = 0, out = []) {
  out.push('  '.repeat(depth) + `<${n.tagName} class="${n.className}">` +
    (n.textContent ? ` ${String(n.textContent).slice(0, 90).replace(/\n/g, ' ') }` : '') +
    (n.innerHTML && n.innerHTML.startsWith('<svg') ? ' [SVG innerHTML]' : ''));
  for (const c of n.children) walk(c, depth + 1, out);
  return out;
}
const lines = walk(root);
console.log(lines.slice(0, 60).join('\n'));
const flat = JSON.stringify(root, (k, v) => (k === 'childNodes' ? undefined : v));
const hasError = lines.some(l => l.includes('plan-error'));
const hasScenarios = flat.includes('G3-无法交稿组');
const hasTraps = flat.includes('陷阱二');
const hasSvg = root.children.some(c => c.className === 'plan-svg-wrap' && c.innerHTML.includes('<svg'));
console.log('\nSMOKE:', { hasError, hasScenarios, hasTraps, hasSvg, topLevelChildren: root.children.length });
if (hasError || !hasScenarios || !hasTraps || !hasSvg) process.exit(1);
console.log('PANEL_SMOKE_OK');
