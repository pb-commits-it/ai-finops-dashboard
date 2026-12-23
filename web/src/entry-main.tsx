import { render } from 'preact';

function SkeletonShell(props: { page: string }) {
  return (
    <main id="main">
      <h1>Project 9 · AI FinOps ({props.page})</h1>
      <p>Demo · fictional client · Synthetic data</p>
    </main>
  );
}

if (typeof document !== 'undefined') {
  const root = document.getElementById('app');
  const page = document.body.dataset.page ?? 'overview';
  if (root) {
    render(<SkeletonShell page={page} />, root);
  }
}
