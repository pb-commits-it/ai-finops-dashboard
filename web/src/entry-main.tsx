import { hydrate, render } from 'preact';
import { loadDashboardBundle } from './load-ledger.ts';
import { MethodView } from './pages/MethodApp.tsx';
import { OverviewView } from './pages/OverviewApp.tsx';
import { SimulatorApp } from './pages/SimulatorApp.tsx';
import { TokensLatencyApp } from './pages/TokensLatencyApp.tsx';
import './styles/p09.css';
import type { DashboardBundle, PageId } from './types.ts';

function AppDispatcher(props: { page: PageId; bundle: DashboardBundle }) {
  const { page, bundle } = props;
  if (page === 'tokens-latency') {
    return <TokensLatencyApp bundle={bundle} />;
  }
  if (page === 'simulator') {
    return <SimulatorApp bundle={bundle} />;
  }
  if (page === 'method') {
    return <MethodView bundle={bundle} />;
  }
  return <OverviewView bundle={bundle} />;
}

async function bootstrap(): Promise<void> {
  if (typeof document === 'undefined') return;
  const root = document.getElementById('app');
  if (!root) return;
  // S1 fail-closed: if WebCrypto SHA-256 is unavailable, keep build-verified prerendered HTML intact.
  if (!globalThis.crypto?.subtle) {
    return;
  }
  const rawPage = document.body.dataset.page ?? 'overview';
  const page: PageId =
    rawPage === 'tokens-latency' ||
    rawPage === 'simulator' ||
    rawPage === 'method'
      ? rawPage
      : 'overview';
  const bundle = await loadDashboardBundle();
  const vnode = <AppDispatcher page={page} bundle={bundle} />;
  if (root.firstElementChild && bundle.initialMode === 'recorded') {
    hydrate(vnode, root);
  } else {
    render(vnode, root);
  }
}

void bootstrap();
