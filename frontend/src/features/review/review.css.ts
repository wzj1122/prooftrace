export const reviewStyles = `
.review-page { min-width: 0; }
.review-heading { display:flex; align-items:flex-start; gap:16px; margin-bottom:16px; }
.review-heading h1 { font-size:24px; }
.review-session-bar { display:flex; gap:8px; align-items:end; flex-wrap:wrap; padding:12px; background:var(--surface); border:1px solid var(--border); border-radius:8px; margin-bottom:12px; }
.review-session-bar .field { min-width:260px; }
.review-grid { display:grid; grid-template-columns:minmax(250px,300px) minmax(360px,1fr) minmax(300px,380px); gap:12px; height:calc(100vh - 265px); min-height:560px; }
.review-grid > * { min-width:0; min-height:0; }
.feature-panel { min-width:0; border:1px solid var(--border); border-radius:8px; background:var(--surface); overflow:hidden; }
.feature-panel-header { display:flex; align-items:center; justify-content:space-between; gap:12px; padding:14px; border-bottom:1px solid var(--border); }
.feature-panel-header h2 { font-size:15px; }
.review-issues, .issue-detail, .review-pdf { display:flex; flex-direction:column; }
.review-filters { padding:10px 12px; border-bottom:1px solid var(--border); }
.issue-list { overflow:auto; list-style:none; margin:0; padding:8px; }
.issue-list li + li { margin-top:6px; }
.issue-card { display:block; width:100%; text-align:left; padding:12px; border:1px solid transparent; border-left:3px solid var(--severity,#8492a6); border-radius:6px; background:transparent; cursor:pointer; }
.issue-card:hover { background:var(--surface-hover,#f4f6f8); }
.issue-card.selected { background:var(--primary-soft,#eaf2ff); border-color:var(--primary,#2563eb); }
.issue-card.severity-blocker { --severity:var(--status-danger); }
.issue-card.severity-major { --severity:var(--status-warning); }
.issue-card-title { font-weight:600; display:block; }
.review-presence { display:flex; align-items:center; gap:8px; padding:10px 12px; border-bottom:1px solid var(--border); }
.presence { display:flex; }
.presence > span + span { margin-left:-5px; }
.review-live-status { min-height: 40px; }
.connection-banner { display:flex; align-items:center; gap:8px; padding:9px 12px; background:#fff7e6; border-bottom:1px solid #f0d79b; color:#7a4b00; }
.connection-offline { background:#fff0f0; color:#8c2424; }
.review-pdf .pdf-viewer { display:flex; flex:1; min-height:0; }
.issue-detail-header { padding:14px; border-bottom:1px solid var(--border); }
.issue-detail-header h2 { margin-top:10px; font-size:17px; line-height:1.45; }
.issue-detail-scroll { flex:1; overflow:auto; }
.detail-section { padding:14px; border-bottom:1px solid var(--border); }
.detail-section h3 { margin-bottom:8px; font-size:14px; }
.detail-section h4 { margin:12px 0 4px; font-size:13px; }
.detail-section p { white-space:pre-wrap; overflow-wrap:anywhere; }
.detail-list { display:grid; grid-template-columns:80px 1fr; gap:6px; font-size:13px; }
.detail-list dt { color:var(--text-secondary); }
.detail-list dd { margin:0; overflow-wrap:anywhere; }
.issue-actions { display:flex; gap:8px; padding:12px; flex-wrap:wrap; border-top:1px solid var(--border); }
.comment-thread { padding:14px; }
.comments-scroll { max-height:280px; overflow:auto; margin-bottom:12px; }
.comment-item { padding:10px 0; border-bottom:1px solid var(--border); }
.comment-item time { display:block; margin-top:2px; }
.comment-item p { margin-top:6px; white-space:pre-wrap; overflow-wrap:anywhere; }
.typing-indicator { color:var(--text-secondary); font-size:12px; }
.anchor-chip { display:inline-flex; align-items:center; gap:6px; margin:6px 0; max-width:100%; padding:4px 8px; border:1px solid var(--border); border-radius:12px; background:var(--surface-hover,#f4f6f8); font-size:12px; cursor:pointer; }
.anchor-chip button { border:0; background:none; color:var(--primary); cursor:pointer; }
.selection-quote { margin:10px 0; padding:10px; border-left:3px solid var(--primary); background:var(--surface-hover,#f4f6f8); white-space:pre-wrap; }
.paper-checklist { max-height:220px; overflow:auto; border:1px solid var(--border); border-radius:6px; padding:10px; }
.finish-checks { list-style:none; padding:0; }
.finish-checks li { display:flex; align-items:center; gap:8px; padding:8px 0; }
.mobile-panel-switch { display:none; }
@media (max-width:1100px) { .review-grid { grid-template-columns:minmax(230px,280px) minmax(320px,1fr); } .review-grid > [data-mobile-panel="detail"] { display:none; } }
@media (max-width:720px) { .review-heading { flex-wrap:wrap; } .review-heading h1 { font-size:21px; } .review-session-bar .field { min-width:0; width:100%; } .mobile-panel-switch { display:flex; gap:6px; margin-bottom:10px; } .mobile-panel-switch button { flex:1; display:flex; justify-content:center; align-items:center; gap:4px; min-height:40px; } .review-grid { display:block; height:calc(100dvh - 320px); min-height:420px; } .review-grid > [data-mobile-panel] { display:none; height:100%; } .review-grid > [data-mobile-panel][data-active="true"] { display:flex; } .review-pdf .pdf-toolbar { flex-wrap:wrap; } .issue-actions { position:sticky; bottom:0; background:var(--surface); } }
@media (prefers-reduced-motion:reduce) { .review-page *, .review-page *::before, .review-page *::after { animation:none!important; transition:none!important; scroll-behavior:auto!important; } }
`;
