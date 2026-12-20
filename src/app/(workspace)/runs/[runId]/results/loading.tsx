import "@/presentation/features/results/results.css";

export default function ResultsLoading() {
  return (
    <main id="main-content" className="workspace-main result-loading">
      <h1>Results overview</h1>
      <p role="status">Loading the saved result…</p>
      <div className="result-loading-grid" aria-hidden="true">
        <div />
        <div />
        <div />
        <div />
      </div>
    </main>
  );
}
