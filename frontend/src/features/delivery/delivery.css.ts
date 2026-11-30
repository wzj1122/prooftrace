export const deliveryStyles = `
.delivery-page{padding:var(--space-3) var(--space-4);max-width:1600px;margin-inline:auto;min-width:0}
.delivery-heading { display:flex; gap:14px; align-items:flex-start; margin-bottom:16px; }
.delivery-stats { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:10px; margin-bottom:16px; }
.stat-card { text-align:left; min-width:0; padding:12px 14px; border:1px solid var(--border-default); border-radius:8px; background:var(--bg-surface); cursor:pointer; }
.stat-card:hover,.stat-card[aria-pressed="true"] { border-color:var(--primary-600); }
.stat-card-label { font-size:12px; color:var(--text-secondary); }
.stat-card-value { display:block; font-size:22px; font-weight:700; margin:2px 0; }
.stat-card-note { display:block; font-size:12px; color:var(--text-secondary); }
.delivery-toolbar { display:flex; gap:8px; align-items:center; flex-wrap:wrap; margin-bottom:12px; }
.delivery-toolbar .field { min-width:140px; }
.delivery-toolbar>.input { flex:0 0 240px; }
.delivery-grid { display:grid; grid-template-columns:minmax(0,1fr) 340px; gap:14px; align-items:start; }
.delivery-board-panel { min-width:0; border:1px solid var(--border-default); border-radius:8px; background:var(--bg-surface); padding:12px; }
.task-board { display:grid; grid-template-columns:repeat(5,minmax(150px,1fr)); gap:10px; min-width:790px; }
.task-board-scroll { overflow:auto; max-height:calc(100vh - 320px); padding-bottom:56px; }
.task-column { min-height:360px; border:1px solid var(--border-default); border-radius:7px; background:var(--bg-canvas); }
.task-column-header { display:flex; align-items:center; justify-content:space-between; padding:10px; border-bottom:1px solid var(--border-default); }
.task-column-header h3 { font-size:13px; }
.task-column-body { padding:8px; }
.task-card { padding:10px; border:1px solid var(--border-default); border-left:3px solid var(--sev-minor); border-radius:6px; background:var(--bg-surface); margin-bottom:8px; }
.task-card + .task-card { margin-top:8px; }
.task-title { display:block; width:100%; padding:0; text-align:left; border:0; background:none; font-weight:600; cursor:pointer; }
.task-move { display:block; margin-top:8px; }
.task-move select { width:100%; min-height:34px; }
.task-done { opacity:1; }
.report-sidebar { position:sticky; top:72px; min-height:260px; }
.report-sidebar .empty-state { flex:1; justify-content:center; padding:var(--space-8) var(--space-4); }
.report-sidebar-scroll { padding:14px 14px 64px; max-height:530px; overflow:auto; }
.report-sidebar-scroll h3 { margin-bottom:6px; }
.report-sidebar-scroll h4 { margin:16px 0 6px; }
.report-sidebar-scroll ul { padding-left:18px; }
.report-sidebar-scroll .btn { margin-top:16px; }
.report-stats { display:grid; grid-template-columns:1fr auto; gap:7px; margin:12px 0; font-size:13px; }
.report-stats dt { color:var(--text-secondary); }
.report-stats dd { margin:0; font-weight:600; }
.report-history ul { list-style:none; margin:0; padding:8px; max-height:320px; overflow:auto; }
.report-history li { padding:8px; border-bottom:1px solid var(--border-default); }
.report-history li.selected { background:var(--primary-50,#eef4ff); }
.report-history-select { display:block; width:100%; border:0; background:none; text-align:left; cursor:pointer; }
.report-history-actions { margin-top:4px; }
.report-document { line-height:1.65; }
.report-document > header { padding-bottom:16px; border-bottom:2px solid var(--text-primary); }
.report-document section { padding:16px 0; border-bottom:1px solid var(--border-default); }
.report-document h3 { margin-bottom:8px; }
.report-issue-list,.report-timeline { list-style:none; padding:0; }
.report-issue-list li,.report-timeline li { padding:10px 0; border-bottom:1px solid var(--border-default); }
.report-issue-list li > * { display:block; }
.report-timeline time { display:block; font-size:12px; color:var(--text-secondary); }
.export-formats { display:grid; grid-template-columns:1fr 1fr; gap:8px; border:0; padding:0; }
.export-format { display:flex; gap:8px; padding:10px; border:1px solid var(--border-default); border-radius:6px; }
.export-format strong,.export-format small { display:block; }
.export-jobs { margin-top:16px; }
.export-jobs article { padding:10px 0; border-bottom:1px solid var(--border-default); }
@media (max-width:1280px) { .delivery-stats { grid-template-columns:repeat(2,minmax(0,1fr)); } .delivery-grid { grid-template-columns:minmax(0,1fr); } .report-sidebar { position:static; } }
@media (max-width:720px) { .delivery-heading { flex-wrap:wrap; } .delivery-toolbar .field { flex:1; min-width:120px; } .delivery-toolbar>.input { flex:1 1 100%; } .delivery-grid { display:block; } .task-board { grid-template-columns:1fr; min-width:0; } .task-column { min-height:0; } .task-board-scroll { overflow:visible; max-height:none; } .task-card { opacity:1; } .report-sidebar { margin-top:12px; min-height:0; } .export-formats { grid-template-columns:1fr; } }
@media (prefers-reduced-motion:reduce) { .delivery-page *,.delivery-page *::before,.delivery-page *::after { animation:none!important; transition:none!important; } }
`;