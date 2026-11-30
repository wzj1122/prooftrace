export const reviewStyles = `
.review-page{padding:var(--space-3) var(--space-4);max-width:1600px;margin-inline:auto;min-width:0;display:flex;flex-direction:column;height:calc(100vh - var(--topbar-h));overflow:hidden}
.review-heading { display:flex; align-items:flex-start; gap:16px; margin-bottom:16px; }
.review-session-bar { display:flex; gap:8px; align-items:end; flex-wrap:wrap; padding:12px; background:var(--bg-surface); border:1px solid var(--border-default); border-radius:8px; margin-bottom:12px; }
.review-session-bar .field { min-width:260px; }
.review-grid { display:grid; grid-template-columns:minmax(250px,300px) minmax(360px,1fr) minmax(300px,380px); gap:12px; height:auto; flex:1; min-height:0; }
.review-grid > * { min-width:0; min-height:0; }
.review-grid > [data-mobile-panel] { display:flex; flex-direction:column; min-height:0; }
.review-issues, .issue-detail, .review-pdf { display:flex; flex-direction:column; min-height:0; }
.review-filters { padding:10px 12px; border-bottom:1px solid var(--border-default); }
.issue-list { overflow:auto; flex:1; min-height:0; list-style:none; margin:0; padding:8px 8px 64px; }
.issue-list li + li { margin-top:6px; }
.issue-card { display:block; width:100%; text-align:left; padding:12px; border:1px solid transparent; border-left:3px solid var(--severity,#8492a6); border-radius:6px; background:transparent; cursor:pointer; }
.issue-card:hover { background:var(--bg-hover); }
.issue-card.selected { background:var(--primary-100); border-color:var(--primary-600); }
.issue-card.severity-blocker { --severity:var(--status-danger); }
.issue-card.severity-major { --severity:var(--status-warning); }
.issue-card-title { font-weight:600; display:block; }
.review-presence { display:flex; align-items:center; gap:8px; padding:10px 12px; border-bottom:1px solid var(--border-default); }
.presence { display:flex; }
.presence > span + span { margin-left:-5px; }
.review-live-status { min-height: 40px; }
.connection-banner { display:flex; align-items:center; gap:8px; padding:9px 12px; background:#fff7e6; border-bottom:1px solid #f0d79b; color:#7a4b00; }
.connection-offline { background:#fff0f0; color:#8c2424; }
.review-pdf { flex:1; }
.review-pdf .pdf-viewer { flex:1; min-height:0; flex-direction:column; }
.review-pdf .pdf-scroll { flex:1; min-height:0; }
.issue-detail-header { padding:14px; border-bottom:1px solid var(--border-default); }
.issue-detail-header h2 { margin-top:10px; font-size:17px; line-height:1.45; }
.issue-detail-scroll { flex:1; overflow:auto; padding-bottom:64px; }
.detail-section { padding:14px; border-bottom:1px solid var(--border-default); }
.detail-section h3 { margin-bottom:8px; font-size:14px; }
.detail-section h4 { margin:12px 0 4px; font-size:13px; }
.detail-section p { white-space:pre-wrap; overflow-wrap:anywhere; }
.issue-actions { display:flex; gap:8px; padding:12px 12px 48px; flex-wrap:wrap; border-top:1px solid var(--border-default); }
.comment-thread { padding:14px; }
.comments-scroll { max-height:280px; overflow:auto; margin-bottom:12px; }
.comment-item { padding:10px 0; border-bottom:1px solid var(--border-default); }
.comment-item time { display:block; margin-top:2px; }
.comment-item p { margin-top:6px; white-space:pre-wrap; overflow-wrap:anywhere; }
.typing-indicator { color:var(--text-secondary); font-size:12px; }
.anchor-chip { display:inline-flex; align-items:center; gap:6px; margin:6px 0; max-width:100%; padding:4px 8px; border:1px solid var(--border-default); border-radius:12px; background:var(--bg-hover); font-size:12px; cursor:pointer; }
.anchor-chip button { border:0; background:none; color:var(--primary-600); cursor:pointer; }
.paper-checklist { max-height:220px; overflow:auto; border:1px solid var(--border-default); border-radius:6px; padding:10px; }
.finish-checks { list-style:none; padding:0; }
.finish-checks li { display:flex; align-items:center; gap:8px; padding:8px 0; }
.mobile-panel-switch { display:none; }
@media (max-width:1024px) { .review-page { height:auto; min-height:calc(100vh - var(--topbar-h)); overflow:visible; padding-bottom:72px; } .mobile-panel-switch { display:flex; gap:6px; margin-bottom:10px; } .mobile-panel-switch button { flex:1; display:flex; justify-content:center; align-items:center; gap:4px; min-height:40px; } .review-grid { grid-template-columns:minmax(230px,280px) minmax(320px,1fr); } .review-grid > [data-mobile-panel="detail"] { display:none; } .review-grid > [data-mobile-panel="detail"][data-active="true"] { display:flex; flex-direction:column; grid-column:1 / -1; height:min(70vh,640px); } }
@media (max-width:720px) { .review-page { height:auto; min-height:calc(100vh - var(--topbar-h)); overflow:visible; padding-bottom:72px; } .review-heading { flex-wrap:wrap; } .review-session-bar .field { min-width:0; width:100%; } .review-grid { display:block; height:calc(100dvh - 320px); min-height:420px; } .review-grid > [data-mobile-panel] { display:none; height:100%; } .review-grid > [data-mobile-panel][data-active="true"] { display:flex; height:100%; } .review-pdf .pdf-toolbar { flex-wrap:wrap; } .issue-actions { position:sticky; bottom:0; background:var(--bg-surface); } }
@media (prefers-reduced-motion:reduce) { .review-page *, .review-page *::before, .review-page *::after { animation:none!important; transition:none!important; scroll-behavior:auto!important; } }
`;