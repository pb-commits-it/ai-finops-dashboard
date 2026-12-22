import { Fragment, type VNode } from 'preact';
export { loadDashboardBundle, type TrustRootPins } from './load-ledger.ts';
import type { TrustRootPins } from './load-ledger.ts';
import { MethodView } from './pages/MethodApp.tsx';
import { OverviewView } from './pages/OverviewApp.tsx';
import { SimulatorView } from './pages/SimulatorApp.tsx';
import { TokensLatencyView } from './pages/TokensLatencyApp.tsx';
import type { DashboardBundle } from './types.ts';

const VOID_ELEMENTS = new Set([
  'area',
  'base',
  'br',
  'col',
  'embed',
  'hr',
  'img',
  'input',
  'link',
  'meta',
  'param',
  'source',
  'track',
  'wbr',
]);

const BOOLEAN_ATTRS = new Set([
  'checked',
  'disabled',
  'hidden',
  'multiple',
  'open',
  'readonly',
  'required',
  'selected',
]);

export function escapeHtml(raw: string): string {
  return raw
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;');
}

function camelToKebab(name: string): string {
  return name.replace(/[A-Z]/g, (ch) => `-${ch.toLowerCase()}`);
}

function styleObjectToCss(styleObj: Record<string, unknown>): string {
  const parts: string[] = [];
  for (const [k, v] of Object.entries(styleObj)) {
    if (v === null || v === undefined || v === false || v === '') continue;
    const prop = k.startsWith('--') ? k : camelToKebab(k);
    parts.push(`${prop}:${String(v)}`);
  }
  return parts.join(';');
}

function isVNode(node: unknown): node is VNode<Record<string, unknown>> {
  return (
    typeof node === 'object' &&
    node !== null &&
    'type' in node &&
    'props' in node
  );
}

export function renderNode(node: unknown): string {
  if (node === null || node === undefined || typeof node === 'boolean') {
    return '';
  }
  if (typeof node === 'string' || typeof node === 'number') {
    return escapeHtml(String(node));
  }
  if (Array.isArray(node)) {
    return node.map(renderNode).join('');
  }
  if (!isVNode(node)) {
    return escapeHtml(String(node));
  }

  const { type, props } = node;
  if (type === Fragment) {
    return renderNode(props.children);
  }
  if (typeof type === 'function') {
    const fn = type as (p: Record<string, unknown>) => unknown;
    return renderNode(fn(props));
  }
  if (typeof type !== 'string') {
    return '';
  }

  let attrs = '';
  for (const [rawKey, val] of Object.entries(props)) {
    if (
      rawKey === 'children' ||
      rawKey === 'key' ||
      rawKey === 'ref' ||
      typeof val === 'function' ||
      val === null ||
      val === undefined
    ) {
      continue;
    }
    const attrName =
      rawKey === 'className'
        ? 'class'
        : rawKey === 'htmlFor'
          ? 'for'
          : rawKey === 'colSpan'
            ? 'colspan'
            : rawKey;

    if (attrName === 'style' && typeof val === 'object') {
      const css = styleObjectToCss(val as Record<string, unknown>);
      if (css) attrs += ` style="${escapeHtml(css)}"`;
      continue;
    }
    if (BOOLEAN_ATTRS.has(attrName)) {
      if (val) attrs += ` ${attrName}`;
      continue;
    }
    if (typeof val === 'boolean') {
      if (attrName.startsWith('aria-') || attrName.startsWith('data-')) {
        attrs += ` ${attrName}="${String(val)}"`;
      } else if (val) {
        attrs += ` ${attrName}`;
      }
      continue;
    }
    attrs += ` ${attrName}="${escapeHtml(String(val))}"`;
  }

  if (VOID_ELEMENTS.has(type)) {
    return `<${type}${attrs}>`;
  }
  return `<${type}${attrs}>${renderNode(props.children)}</${type}>`;
}

export function renderAllScreens(
  bundle: DashboardBundle,
): Record<string, string> {
  const overviewHtml = renderNode(<OverviewView bundle={bundle} />);
  return {
    'index.html': overviewHtml,
    'overview.html': overviewHtml,
    'tokens-latency.html': renderNode(<TokensLatencyView bundle={bundle} />),
    'simulator.html': renderNode(<SimulatorView bundle={bundle} />),
    'method.html': renderNode(<MethodView bundle={bundle} />),
  };
}

export function injectPrerenderedMarkup(
  templateHtml: string,
  markup: string,
  pins: TrustRootPins,
): string {
  const metaTags = [
    `<meta name="finops-ledger-sha256" content="${escapeHtml(pins.ledgerSha256)}" />`,
    `<meta name="finops-sample-ledger-sha256" content="${escapeHtml(pins.sampleLedgerSha256)}" />`,
    `<meta name="finops-tariffs-sha256" content="${escapeHtml(pins.tariffsSha256)}" />`,
    `<meta name="finops-sources-sha256" content="${escapeHtml(pins.sourcesSha256)}" />`,
  ].join('\n    ');

  return templateHtml
    .replace('</head>', () => `    ${metaTags}\n  </head>`)
    .replace('<div id="app"></div>', () => `<div id="app">${markup}</div>`);
}
