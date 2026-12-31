const paths = {
  grid: '<rect x="3.5" y="3.5" width="7" height="7" rx="1"/><rect x="13.5" y="3.5" width="7" height="7" rx="1"/><rect x="3.5" y="13.5" width="7" height="7" rx="1"/><rect x="13.5" y="13.5" width="7" height="7" rx="1"/>',
  file: '<path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9Zm0 0v6h6M8 13h8m-8 4h6"/>',
  timeline: '<path d="M3 5h18M3 12h18M3 19h18"/><rect x="5" y="3" width="4" height="4" rx="1" fill="currentColor" stroke="none"/><rect x="13" y="10" width="4" height="4" rx="1" fill="currentColor" stroke="none"/><rect x="8" y="17" width="4" height="4" rx="1" fill="currentColor" stroke="none"/>',
  calendar: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M7 3v4m10-4v4M3 10h18"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  people: '<circle cx="9" cy="8" r="3"/><path d="M3 20v-2a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v2m1-15a3 3 0 0 1 0 6m2 3a4 4 0 0 1 3 4v2"/>',
  history: '<path d="M3 12a9 9 0 1 1 2.5 6.2M3 5v7h7m2-5v5l3 2"/>',
  check: '<path d="m5 12 4 4L19 6"/>',
  down: '<path d="m6 9 6 6 6-6"/>',
  left: '<path d="m15 18-6-6 6-6"/>',
  right: '<path d="m9 18 6-6-6-6"/>',
  link: '<path d="M10 13a4 4 0 0 0 5.7.2l4-4a4 4 0 0 0-5.7-5.7l-2 2m2 5a4 4 0 0 0-5.7-.2l-4 4a4 4 0 1 0 5.7 5.7l2-2"/>',
  panel: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M10 4v16m3-11h5m-5 4h5"/>',
  edit: '<path d="m14 6 4 4M4 20l4.5-1 11-11a2.8 2.8 0 0 0-4-4l-11 11Z"/>',
  target: '<circle cx="12" cy="12" r="6"/><path d="M12 2v5m0 10v5M2 12h5m10 0h5"/>',
  close: '<path d="m6 6 12 12M18 6 6 18"/>',
  search: '<circle cx="10.5" cy="10.5" r="5.5"/><path d="m15 15 4 4"/>',
  help: '<circle cx="12" cy="12" r="9"/><path d="M9 9a3 3 0 0 1 6 0c0 2-3 2.6-3 4m0 3h.01"/>',
  mute: '<path d="M11 5 6 9H3v6h3l5 4Zm5 4 5 6m0-6-5 6"/>',
  menu: '<path d="M4 6h16M4 12h12M4 18h15"/>',
  swap: '<path d="M3 8h17m-4-4 4 4-4 4m5 4H4m4-4-4 4 4 4"/>',
  keys: '<rect x="3" y="6" width="18" height="12" rx="2"/><path d="M7 10h.01M10 10h.01M14 10h.01M17 10h.01M8 14h8"/>',
  flag: '<path d="M5 21V4m0 1c5-4 9 4 14 0v10c-5 4-9-4-14 0"/>',
  alert: '<path d="M12 8v5m0 4h.01"/><circle cx="12" cy="12" r="9"/>',
};
const icon = name => '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round">' + paths[name] + '</svg>';
const logo = '<span class="logo" aria-hidden="true"><svg viewBox="0 0 32 32" fill="none"><path d="M8 19v-6m5 10V9m6 16V7m5 13v-8" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg></span>';
const fa = new Intl.NumberFormat("fa-IR", { useGrouping: false });
const number = value => fa.format(value);
const timestamp = seconds => [Math.floor(seconds / 60), seconds % 60]
  .map(part => number(part).padStart(2, "۰")).join(":");
const time = seconds => '<bdi class="time" dir="ltr">' + timestamp(seconds) + '</bdi>';
const duration = seconds => number(Math.floor(seconds / 60)) + " دقیقه و " + number(seconds % 60) + " ثانیه";
const escapeText = value => String(value).replace(/[&<>"']/g, character => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
})[character]);
function formatReportText(value) {
  const mixedRuns = /(\d{1,2}:\d{2}(?:[ \t]*[–—-][ \t]*\d{1,2}:\d{2})?|[A-Za-z][A-Za-z0-9_-]*(?: [A-Za-z][A-Za-z0-9_-]*)*)/g;
  return value.split(mixedRuns).map((part, index) => index % 2 ?
    '<bdi dir="ltr">' + escapeText(part) + '</bdi>' : escapeText(part)
  ).join("");
}
const typeStyle = type => ({ "تصمیم": "blue", "معیار پذیرش": "jade", "اقدام": "slate", "مسئلهٔ باز": "amber" })[type];
const person = segment => meeting.people[segment.speaker] || { name: "گویندهٔ نامشخص", initials: "؟", role: "انتساب در این نسخه ثبت نشده", tone: "slate" };
const topic = segment => meeting.topics.find(item => item.id === segment.topic);

const storageKey = "persianasr-w20-refined-meeting-release";
function restoreData() {
  try {
    return JSON.parse(localStorage.getItem(storageKey)) ?? {};
  } catch {
    return {};
  }
}

const saved = restoreData();
const state = {
  concept: "intelligence", version: 2, selected: "s5", claim: "release",
  position: 981, filter: "all", search: "", pending: false,
  inspector: true, drawerOpen: false, commandView: "transcript", markerList: false, timelineOpen: false,
  focusOrigin: null, timelineOrigin: null, visited: new Map(),
  reviewChanges: saved.reviewChanges && typeof saved.reviewChanges === "object" ? saved.reviewChanges : {},
  lastReview: null,
  drafts: { 2: typeof saved.draft === "string" ? saved.draft.slice(0, 500) : undefined },
};
const shell = document.querySelector("#shell");
const context = document.querySelector("#context");
const canvas = document.querySelector("#concept");
const dialog = document.querySelector("#dialog");
const drawer = document.querySelector("#evidence-drawer");
const compactEvidence = matchMedia("(max-width: 1050px)");
const compactReport = matchMedia("(max-width: 650px)");
const outlineVisible = () => state.outline ?? !compactReport.matches;
const current = () => reports[state.version];
const selected = () => current().segments.find(segment => segment.id === state.selected);
const cited = id => current().segments.find(segment => segment.id === id);
const reviewKey = (claim, report = current()) => [report.number, report.transcript, claim.id, ...claim.refs].join("/");
const isReviewed = id => {
  const claim = current().claims.find(item => item.id === id);
  return state.version === 2 ? state.reviewChanges[reviewKey(claim)] ?? claim.initial : claim.initial;
};
const activeClaim = () => current().claims.find(claim => claim.id === state.claim && claim.refs.includes(state.selected));
const pendingClaims = () => current().claims.filter(claim => !isReviewed(claim.id));
const evidenceVisible = () => !!selected() && (compactEvidence.matches ? state.drawerOpen : state.inspector);
const timeWorkspace = () => state.concept === "command" || state.timelineOpen;
const segmentAtPosition = () => current().segments.find(item => state.position >= item.start && state.position <= item.end);
const isTimelineSelection = id => state.selected === id && segmentAtPosition()?.id === id;
const findKey = key => key ? document.querySelector('[data-key="' + CSS.escape(key) + '"]') : null;
const viewPositions = new Map();
const viewKey = () => state.version + "/" + state.concept;
const visibleSegments = () => current().segments.filter(segment => {
  const comparison = [person(segment).name, segment.quote, topic(segment).label, timestamp(segment.start)].join(" ");
  return (state.filter === "all" || state.filter === segment.topic) &&
    normalize(comparison).includes(normalize(state.search));
});
const normalize = value => value.trim().toLowerCase().replace(/[يى]/g, "ی").replace(/ك/g, "ک")
  .replace(/[۰-۹]/g, digit => "۰۱۲۳۴۵۶۷۸۹".indexOf(digit)).replace(/[‌\s]+/g, " ");
const sourceName = () => state.version === 2 ? "متن جلسه · نسخهٔ فعلی ۲" : "متن جلسه · نسخهٔ تاریخی ۱";
const versionName = () => "گزارش نسخهٔ " + number(state.version);
const sectionDescription = () => state.version === 2 ? "نسخهٔ فعلی" : "نسخهٔ تاریخی";
const pos = value => (value * 100 / meeting.length).toFixed(4) + "%";
const avatar = member => '<span class="avatar ' + member.tone + '" aria-hidden="true">' + member.initials + '</span>';
const badge = (label, tone) => '<span class="tag ' + tone + '">' + label + '</span>';
const updateMessage = message => { document.querySelector("#announcement").textContent = message; };

function button(label, action, options = {}) {
  const { iconName, className = "button", value = "", key = action + "-" + value, pressed, expanded, controls, labelOverride, disabled, currentPage, shortcut } = options;
  return '<button type="button" class="' + className + '" data-action="' + action + '" data-value="' + value + '" data-key="' + key + '"' +
    (pressed === undefined ? "" : ' aria-pressed="' + pressed + '"') +
    (expanded === undefined ? "" : ' aria-expanded="' + expanded + '"') +
    (controls ? ' aria-controls="' + controls + '"' : "") +
    (labelOverride ? ' aria-label="' + labelOverride + '"' : "") +
    (disabled ? ' disabled' : "") +
    (currentPage ? ' aria-current="page"' : "") +
    (shortcut ? ' aria-keyshortcuts="' + shortcut + '"' : "") +
    '>' + (iconName ? icon(iconName) : "") + label + "</button>";
}

function renderShell() {
  shell.innerHTML = '<div class="shell-inner"><div class="global-start"><a href="#intelligence" data-key="studio-home" class="brand studio-home">' + logo +
    '<strong lang="en" dir="ltr">PersianASR</strong></a><span class="global-divider"></span><span class="global-area">استودیوی جلسات</span></div>' +
    '<div class="shell-end"><span class="prototype-label"><i></i><bdi dir="ltr">W2.0.2</bdi><span>آفلاین</span></span>' +
    button("میان‌برها", "shortcuts", { iconName: "keys", className: "global-button", labelOverride: "راهنمای میان‌برهای صفحه‌کلید" }) +
    '<a class="icon-button critique-link" href="review.html" aria-label="مرور طراحی" title="مرور طراحی">' + icon("help") + '</a></div></div>' +
    (state.storageUnavailable ? '<p class="storage-status">ذخیرهٔ مرورگر در دسترس نیست. تغییرها تا بازخوانی این صفحه در دسترس‌اند.</p>' : "");
}

function renderContext() {
  const historical = state.version !== 2;
  const previous = state.concept === "command" ? button("بازگشت به استودیو", "return-timeline", {
    iconName: "right", className: "text-button context-back",
  }) : '<div class="breadcrumbs"><span>' + meeting.team + '</span><span class="breadcrumb-divider"></span><span>جلسهٔ نمونه</span></div>';
  const studio = state.concept === "intelligence";
  context.innerHTML = '<section class="meeting-context"><div class="context-main">' + previous +
    '<h1>' + meeting.title + '</h1>' + (studio ? '<p class="meeting-brief">' + current().brief + '</p>' : "") +
    '</div><div class="meeting-meta"><span>' + icon("calendar") + meeting.date + '</span><span>' + icon("clock") + duration(meeting.length) + '</span>' +
    '<span class="meeting-people">' + icon("people") + '۴ نفر</span><span class="synthetic">دادهٔ ساختگی</span></div></section>' +
    '<div class="meeting-toolbar"><nav class="meeting-navigation" aria-label="نماهای جلسه">' +
    button("تصمیم‌ها", "return-report", { iconName: "grid", className: "workspace-tab", currentPage: studio, shortcut: "Alt+Shift+D" }) +
    button("متن گزارش", "read-report", { iconName: "file", className: "workspace-tab", currentPage: state.concept === "editorial", shortcut: "Alt+Shift+R" }) +
    '</nav><div class="action-group">' +
    button(versionName() + icon("down"), "history", { iconName: "history", className: "button version-button" }) +
    button(historical ? "مشاهدهٔ وضعیت بازبینی" : "صف بازبینی", "queue", { iconName: "check", className: "button primary" }) +
    '</div></div>' + (historical ?
      '<div class="history-notice">' + icon("history") + '<span>نمای تاریخی · گزارش ۱ به متن جلسهٔ نسخهٔ ۱ ارجاع می‌دهد. این نسخه فقط خواندنی است.</span>' +
      button("بازگشت به نسخهٔ فعلی", "revision", { value: "2", className: "text-button" }) + '</div>' : "");
}

function citation(segment, claim, appearance = "", scope = "") {
  return button(time(segment.start), "citation", {
    iconName: "link", className: "citation " + appearance,
    value: segment.id + "/" + (claim || "-"), key: scope + "-citation-" + segment.id + "-" + (claim || "-"),
    labelOverride: "شاهد " + timestamp(segment.start) + "، " + person(segment).name,
    pressed: state.selected === segment.id && evidenceVisible(),
    controls: compactEvidence.matches ? "evidence-drawer" : "evidence-inspector",
  });
}

function inspectorToggle() {
  if (!selected()) return "";
  const previous = timeWorkspace() && !isTimelineSelection(state.selected);
  return button(previous ? "آخرین گزیده" : "شواهد", "inspector", {
    iconName: "panel", expanded: evidenceVisible(), controls: compactEvidence.matches ? "evidence-drawer" : "evidence-inspector", className: "button compact",
    labelOverride: previous ? "آخرین گزیدهٔ انتخاب‌شده" : undefined,
  });
}

function reviewState(claim) {
  return '<span class="review-state ' + (isReviewed(claim.id) ? "done" : "") + '">' +
    (isReviewed(claim.id) ? icon("check") + "بازبینی شده" : '<i></i>در انتظار') + '</span>';
}

function actionMetadata(claim) {
  return claim.owner ? '<div class="action-meta"><span>مسئول <strong>' + claim.owner + '</strong></span><span>موعد <strong>' + claim.due + '</strong></span></div>' : "";
}

function visitedReferences(claim) {
  return state.visited.get(reviewKey(claim)) ?? new Set();
}

function versionComparison() {
  const snapshots = [reports[1], reports[2]].map(report => ({
    report, evidence: report.segments.find(segment => segment.id === "s6"),
  }));
  return '<div class="version-comparison"><h3>همین استناد در دو نسخه</h3><ul>' + snapshots.map(({ report, evidence }) =>
    '<li' + (report.number === state.version ? ' aria-current="true"' : "") + '><span>گزارش ' + number(report.number) +
    ' · متن ' + number(report.transcript) + '<small>' + (report.number === 2 ? "فعلی" : "تاریخی") +
    '</small></span><strong>' + person(evidence).name + '</strong>' + time(evidence.start) + '</li>'
  ).join("") + '</ul></div>';
}

function undoNotice(scope) {
  if (state.version !== 2 || !state.lastReview) return "";
  const claim = current().claims.find(item => item.id === state.lastReview);
  return '<div class="undo-notice"><span>«' + claim.title + '» بازبینی شد.</span>' +
    button("واگرد", "undo-review", { key: "undo-" + scope, className: "text-button" }) + '</div>';
}

function renderEvidenceBody() {
  const segment = selected();
  const member = person(segment);
  const claim = activeClaim();
  return '<div class="evidence-head"><div><div class="section-kicker">' + icon("link") +
    'بازرس شواهد</div><h2 id="evidence-title" tabindex="-1">' + (claim?.title || "گزیدهٔ متن جلسه") + '</h2></div>' +
    button("", "close-evidence", { iconName: "close", key: "close-inspector", className: "icon-button", labelOverride: "بستن بازرس شواهد" }) + '</div>' +
    '<div class="evidence-body">' +
    (timeWorkspace() && !isTimelineSelection(segment.id) ? '<p class="last-evidence">آخرین گزیدهٔ انتخاب‌شده</p>' : "") +
    (claim?.coverage ? renderCitationIndex(claim) : "") +
    '<div class="source-excerpt"><div class="evidence-context"><span>' + topic(segment).label + '</span><span class="time-group">' +
    time(segment.start) + ' <span aria-hidden="true">–</span> ' + time(segment.end) + '</span></div>' +
    '<blockquote>«' + segment.quote + '»</blockquote><div class="speaker">' + avatar(member) +
    '<div><strong>' + member.name + '</strong><small>' + member.role + '</small></div></div></div>' +
    '<div class="evidence-source"><span>منبع نقل‌قول</span><strong>' + sourceName() + '</strong>' +
    '<span>گزارش مرتبط</span><strong>' + versionName() + ' · ' + sectionDescription() + '</strong></div>' +
    (!timeWorkspace() ? button("رفتن به " + time(segment.start) + " در متن جلسه", "locate", {
      iconName: "target", className: "button evidence-jump", value: segment.id,
    }) : "") +
    (segment.id === "s6" ? versionComparison() : "") +
    (claim ? renderReviewClaim(claim) : '<div class="linked-claim"><span>این گزیده استناد مستقیمی در این نسخهٔ گزارش ندارد.</span></div>') +
    (compactEvidence.matches ? undoNotice("drawer") : "") + '</div>';
}

function renderCitationIndex(claim) {
  const visited = visitedReferences(claim);
  return '<ul class="reference-checklist" aria-label="استنادهای این ادعا">' + claim.refs.map(id =>
    '<li' + (state.selected === id ? ' class="current-reference"' : "") + '>' +
    citation(cited(id), claim.id, "", "evidence") + '<span>' + claim.coverage[id] +
    (state.version === 2 && !isReviewed(claim.id) && visited.has(id) ? '<small>' + icon("check") + 'باز شده</small>' : "") + '</span></li>'
  ).join("") + '</ul>';
}

function renderReviewClaim(claim) {
  const visited = visitedReferences(claim);
  const complete = claim.refs.every(id => visited.has(id));
  const reviewed = isReviewed(claim.id);
  return '<div class="linked-claim"><span>وضعیت بازبینی ادعا</span>' +
    (state.version === 2 && !reviewed && !complete && claim.refs.length === 1 ?
      button("باز کردن استناد " + time(cited(claim.refs[0]).start), "citation", {
        value: claim.refs[0] + "/" + claim.id, key: "confirm-citation-" + claim.id, className: "text-button", iconName: "link",
      }) : "") +
    (state.version === 1 || reviewed ? reviewState(claim) :
      button("ثبت بازبینی ادعا", "review", { value: claim.id, iconName: "check", className: "button compact review-inline", disabled: !complete }) +
      (!complete ? '<p class="review-instruction">' + (claim.refs.length > 1 ? "برای ثبت بازبینی، هر دو استناد بالا را باز کنید." :
        "برای ثبت بازبینی، استناد این ادعا را باز کنید.") + '</p>' : "")) +
    '</div>';
}

function renderEvidence(style) {
  if (compactEvidence.matches) return "";
  return '<aside id="evidence-inspector" aria-labelledby="evidence-title" class="evidence ' + style + '"' +
    (evidenceVisible() ? '>' + renderEvidenceBody() : ' hidden>') + '</aside>';
}

function renderStudio() {
  const report = current();
  const reviewed = report.claims.length - pendingClaims().length;
  const claims = state.pending ? pendingClaims() : report.claims;
  const groups = [
    ["تصمیم و معیار انتشار", claims.filter(item => ["release", "quality"].includes(item.id))],
    ["پیگیری‌ها و مسائل باز", claims.filter(item => !["release", "quality"].includes(item.id))],
  ];
  const progress = '<div class="ledger-progress"><strong>' + number(reviewed) + ' از ' + number(report.claims.length) +
    ' ادعا بازبینی شده</strong><div class="progress-steps" role="progressbar" aria-label="پیشرفت بازبینی" aria-valuenow="' +
    reviewed + '" aria-valuemax="' + report.claims.length + '">' +
    report.claims.map((_, index) => '<i class="' + (index < reviewed ? "filled" : "") + '"></i>').join("") + '</div></div>';
  return '<div class="studio-grid' + (!compactEvidence.matches && evidenceVisible() && !state.timelineOpen ? "" : " inspector-hidden") +
    '"><section class="ledger" aria-labelledby="ledger-title"><div class="section-bar"><div><h2 id="ledger-title" tabindex="-1">دفتر تصمیم‌ها و پیگیری‌ها</h2>' +
    progress + '</div><div class="action-group">' +
    button("فقط در انتظار", "pending", { pressed: state.pending, className: "button compact filter-button" }) +
    (!state.timelineOpen ? inspectorToggle() : "") + '</div></div>' + undoNotice("ledger") +
    (claims.length ? groups.filter(([, items]) => items.length).map(([label, items]) =>
      '<section class="claim-group"><h3>' + label + '</h3><ul class="ledger-list">' + items.map(renderClaim).join("") + '</ul></section>'
    ).join("") : '<p class="empty-state">همهٔ ادعاهای این گزارش بازبینی شده‌اند.</p>') +
    '</section>' + (!state.timelineOpen ? renderEvidence("studio-evidence") : "") + '</div>';
}

function renderClaim(claim) {
  const active = state.claim === claim.id;
  const glyph = { "تصمیم": "flag", "معیار پذیرش": "target", "اقدام": "check", "مسئلهٔ باز": "alert" }[claim.type];
  const condition = { release: "مشروط به تأیید کیفیت", fallback: "موعد جایگزین باز است" }[claim.id];
  return '<li class="ledger-row' + (active ? " selected" : "") + '"><span class="claim-glyph ' + typeStyle(claim.type) + '">' + icon(glyph) + '</span>' +
    '<div class="ledger-copy"><div class="claim-kind"><span>' + claim.type + '</span>' +
    (condition ? '<span class="claim-condition">' + condition + '</span>' : "") + '</div>' +
    button(claim.title, "citation", { value: claim.refs[0] + "/" + claim.id, key: "row-" + claim.id,
      className: "row-title", pressed: active && evidenceVisible() }) +
    '<p>' + claim.body + '</p>' + actionMetadata(claim) + '</div>' +
    '<div class="claim-citations"><div class="ledger-refs" aria-label="استناد">' +
    claim.refs.map(id => citation(cited(id), claim.id, "", "ledger")).join("") + '</div>' +
    reviewState(claim) + '</div></li>';
}

function renderEditorial() {
  const report = current();
  const draft = state.version === 2 ? state.drafts[2] : undefined;
  const outline = outlineVisible();
  const sections = report.claims.map((claim, index) =>
    '<section class="doc-section" id="doc-' + claim.id + '" tabindex="-1"><div class="doc-section-main"><div class="doc-category"><span>' +
    number(index + 1).padStart(2, "۰") + '</span>' + claim.type + '</div><h3>' + claim.title + '</h3><p>' + claim.body +
    '</p>' + actionMetadata(claim) + '</div><div class="doc-citations">' +
    claim.refs.map(id => citation(cited(id), claim.id, "", "doc")).join("") + reviewState(claim) + '</div></section>').join("");
  return '<div class="editorial-toolbar"><div class="editorial-path">' + icon("file") + '<strong>گزارش جلسه</strong>' +
    '<span class="toolbar-rule"></span><span>' + sectionDescription() + '</span>' +
    (draft !== undefined ? badge("پیش‌نویس محلی", "amber") : "") + '</div><div class="action-group">' +
    button("فهرست", "outline", { iconName: "menu", expanded: outline, controls: "editorial-outline", className: "button compact" }) +
    (!state.timelineOpen ? inspectorToggle() : "") + (state.version === 2 ? button("ویرایش چکیده", "edit", { iconName: "edit", className: "button compact editorial-edit" }) : "") +
    '</div></div>' + undoNotice("secondary") + '<div class="editorial-grid' + (!compactEvidence.matches && evidenceVisible() ? "" : " inspector-hidden") + (outline ? "" : " outline-hidden") + '">' +
    '<nav id="editorial-outline" class="editorial-outline" aria-label="فهرست گزارش"' + (outline ? "" : " hidden") + '><h2>در این گزارش</h2>' +
    button("چکیده", "doc-section", { value: "intro", className: "outline-link", pressed: !state.outlineTarget || state.outlineTarget === "intro" }) +
    report.claims.map(claim => button(claim.title, "doc-section", { value: claim.id, className: "outline-link", pressed: state.outlineTarget === claim.id })).join("") +
    '<div class="outline-source">' + icon("history") + '<span>' + versionName() + '<small>' + report.date + '</small></span></div></nav>' +
    '<article class="document"><header class="doc-header" id="doc-intro" tabindex="-1"><div class="doc-eyebrow"><span>صورت‌جلسهٔ انتشار</span><span>' + meeting.date + '</span></div>' +
    '<h2 id="document-title" tabindex="-1">گزارش آمادگی انتشار</h2><div class="doc-intro lead-line"><p class="doc-lead">' + report.lead + '</p>' +
    citation(cited("s5"), "release", "", "doc-lead") + '</div>' +
    '<div class="doc-intro"><p>' + formatReportText(draft ?? report.intro) + '</p>' +
    '<div class="intro-reference">' + (draft === undefined ? "" : "<span>استناد متن مبنا</span>") +
    citation(cited("s1"), "", "", "doc-intro") + '</div></div></header>' + sections + '</article>' +
    (!state.timelineOpen ? renderEvidence("editorial-evidence") : "") + '</div>';
}

function timelineDock() {
  const evidence = selected();
  const report = current();
  return '<section class="timeline-dock' + (state.timelineOpen ? " expanded" : "") + '" aria-label="مرور زمان در متن جلسه">' +
    '<header class="dock-bar"><div class="dock-label">' + icon("timeline") + '<div><strong>' +
    (state.timelineOpen ? "مرور گزیده‌ها" : "خط زمانی جلسه") + '</strong><small>' +
    number(report.segments.length) + ' گزیده · ' + number(meeting.topics.length) + ' فصل نمونه</small></div></div>' +
    '<div class="dock-preview" dir="ltr" aria-hidden="true"><span>' + time(0) + '</span><div class="dock-scale">' +
    report.segments.map(item => '<i' + (item.id === evidence?.id ? ' class="selected"' : "") + ' style="--at:' + pos(item.start) + '"></i>').join("") +
    '<b style="--at:' + pos(state.position) + '"></b></div><span>' + time(meeting.length) + '</span></div>' +
    '<div class="dock-actions">' + (!state.timelineOpen && evidence ? '<span class="dock-current">شاهد ' + time(evidence.start) + '</span>' : "") +
    (state.timelineOpen ?
      button(state.timelineOrigin?.kind === "evidence" ? "بازگشت به شاهد" : "جمع‌کردن", "return-timeline", {
        iconName: state.timelineOrigin?.kind === "evidence" ? "right" : "close", className: "button compact dock-button",
      }) : button("باز کردن خط زمانی", "toggle-timeline", {
        iconName: "down", className: "button compact dock-button", shortcut: "Alt+Shift+T", expanded: false, controls: "timeline-dock-body",
      })) + '</div></header><div id="timeline-dock-body"' + (state.timelineOpen ? ">" + renderCommand(true) : " hidden>") + '</div></section>';
}

function renderTimeline() {
  const marks = [0, 300, 600, 900, 1200, 1500, 1800, meeting.length];
  return '<section class="timeline-workbench" aria-labelledby="timeline-title">' +
    '<div class="timeline-top"><div><div class="section-kicker">' + icon("timeline") + 'پیمایش متن · فصل‌بندی نمونه</div>' +
    '<h2 id="timeline-title" tabindex="-1">خط زمانی جلسه</h2></div><div class="timeline-position"><span>موقعیت مرور</span><span class="timeline-position-figures" dir="ltr"><strong id="position-value">' + time(state.position) +
    '</strong><span class="timeline-divider">/</span><span>' + time(meeting.length) + '</span></span></div><div class="media-note">' + icon("mute") +
    '<span>صوت در این نمونه موجود نیست</span></div></div>' +
    '<div class="chart-body"><div class="chart-labels"><span>زمان</span><span>فصل‌ها</span><span class="marker-caption">گزیده‌ها</span></div>' +
    '<div class="chart" dir="ltr"><div class="ticks">' +
    marks.map((mark, index) => '<span class="tick tick-' + index + '" style="--left:' + pos(mark) + '">' + time(mark) + '</span>').join("") + '</div>' +
    '<div class="topic-track">' + meeting.topics.map(item => '<button type="button" class="topic-button ' + item.tone +
    '" aria-label="' + item.label + '" aria-pressed="' + (state.filter === item.id) + '" data-action="timeline-topic" data-value="' + item.id + '" data-key="topic-' + item.id +
    '" style="--left:' + pos(item.start) + ';--width:' + pos(item.end - item.start) + '" dir="rtl">' +
    '<span class="topic-label">' + item.short + '</span><span class="topic-short" aria-hidden="true">' + item.compact + '</span></button>').join("") + '</div>' +
    '<div class="marker-track">' + current().segments.map(segment => '<button type="button" class="marker ' + person(segment).tone +
    '" style="--left:' + pos(segment.start) + '" aria-label="' + person(segment).name + '، ' + timestamp(segment.start) +
    '" aria-pressed="' + isTimelineSelection(segment.id) + '" data-action="marker" data-value="' + segment.id + '" data-key="mark-' + segment.id + '">' +
    '<span></span></button>').join("") + '</div><div class="playhead" style="--left:' + pos(state.position) + '" aria-hidden="true"></div></div></div>' +
    '<div class="timeline-bottom"><div class="step-buttons">' +
    button("", "step", { iconName: "left", className: "icon-button", value: "previous", labelOverride: "گزیدهٔ قبلی" }) +
    button("", "step", { iconName: "right", className: "icon-button", value: "next", labelOverride: "گزیدهٔ بعدی" }) + '</div>' +
    '<label class="sr-only" for="scrubber">موقعیت مرور متن جلسه</label><input type="range" id="scrubber" dir="ltr" min="0" max="' + meeting.length +
    '" value="' + state.position + '" aria-valuetext="' + timestamp(state.position) + '" aria-describedby="timeline-status"></div>' +
    '<div class="timeline-association"><p id="timeline-status" class="timeline-status">' + timelineStatus() +
    '</p><div id="timeline-claim-context" class="timeline-claims">' + timelineClaims() + '</div></div><p id="step-feedback" class="timeline-status" hidden></p>' +
    '<div class="mobile-markers">' + button("فهرست زمانی گزیده‌ها", "marker-list", {
      iconName: "down", expanded: state.markerList, controls: "mobile-marker-list", className: "button compact",
    }) + '<ul id="mobile-marker-list"' + (state.markerList ? "" : " hidden") + '>' +
    current().segments.map(segment => '<li>' + button(time(segment.start), "marker", {
      value: segment.id, key: "mobile-mark-" + segment.id, className: "button compact",
      pressed: isTimelineSelection(segment.id), labelOverride: timestamp(segment.start) + "، " + person(segment).name,
    }) + '</li>').join("") + '</ul></div></section>';
}

function timelineClaims() {
  const evidence = segmentAtPosition();
  const claims = evidence ? current().claims.filter(item => item.refs.includes(evidence.id)) : [];
  return claims.map(claim => button(claim.title, "citation", {
    iconName: "link", className: "timeline-claim", value: evidence.id + "/" + claim.id, key: "timeline-claim-" + claim.id,
    labelOverride: "شاهد ادعای «" + claim.title + "»",
  })).join("");
}

function timelineStatus() {
  const segment = segmentAtPosition();
  if (!segment) return "در این زمان گزیده‌ای ثبت نشده است.";
  if (!visibleSegments().some(item => item.id === segment.id)) return "گزیدهٔ این لحظه خارج از فیلتر فعلی است.";
  return "گزیدهٔ این لحظه · " + person(segment).name;
}

function renderSegments() {
  const segments = visibleSegments();
  return '<ul class="segment-list">' + (segments.length ? segments.map(segment => {
    const member = person(segment);
    const isActive = isTimelineSelection(segment.id);
    return '<li class="segment' + (isActive ? " selected" : "") + '"><button type="button" data-action="segment" data-value="' + segment.id +
      '" data-key="segment-' + segment.id + '" aria-pressed="' + isActive + '"><span class="segment-time">' +
      time(segment.start) + '</span>' + avatar(member) + '<span class="segment-copy"><strong>' + member.name + '</strong><span>' + segment.quote +
      '</span></span>' + icon("left") + '</button></li>';
  }).join("") : '<li class="empty-state">گزیده‌ای با این فیلتر پیدا نشد.</li>') + '</ul>';
}

function renderCommandLog() {
  return '<ul class="command-log">' + current().claims.map(claim => '<li>' + badge(claim.type, typeStyle(claim.type)) + '<strong>' +
    claim.title + '</strong><div class="ledger-refs">' + claim.refs.map(id => citation(cited(id), claim.id, "", "log")).join("") + '</div></li>').join("") + '</ul>';
}

function renderCommand(inline = false) {
  return renderTimeline() + '<div class="command-grid' + (!compactEvidence.matches && evidenceVisible() ? "" : " inspector-hidden") +
    '"><section class="transcript" aria-labelledby="transcript-title"><div class="section-bar"><div><h2 id="transcript-title">' +
    (state.commandView === "transcript" ? "گزیده‌های متن جلسه" : "رویدادهای گزارش") + '</h2><p>' +
    (state.commandView === "transcript" ? sourceName() + " · گزیده‌های نمونه" : versionName() + " · " + sectionDescription()) +
    '</p></div>' + inspectorToggle() + '</div>' + undoNotice(inline ? "timeline" : "secondary") + '<div class="transcript-toolbar"><div class="view-switch" aria-label="نوع نمایش">' +
    button("متن جلسه", "command-view", { value: "transcript", pressed: state.commandView === "transcript", className: "view-button" }) +
    button("رویدادهای گزارش", "command-view", { value: "log", pressed: state.commandView === "log", className: "view-button" }) +
    '</div>' + (state.commandView === "transcript" ? '<div class="transcript-filters"><label class="search-box">' + icon("search") +
      '<span class="sr-only">جست‌وجو در گزیده‌ها</span><input type="search" placeholder="جست‌وجو در گزیده‌ها" id="search" value="' + escapeText(state.search) +
      '"></label><label class="sr-only" for="topic-filter">فیلتر فصل</label><select id="topic-filter"><option value="all">همهٔ فصل‌ها</option>' +
      meeting.topics.map(item => '<option value="' + item.id + '"' + (state.filter === item.id ? " selected" : "") + '>' + item.short + '</option>').join("") +
      '</select>' + button("کل جلسه", "show-all", { className: "button compact", disabled: state.filter === "all" && !state.search }) +
      '</div>' : "") + '</div><div id="transcript-results">' +
    (state.commandView === "transcript" ? renderSegments() : renderCommandLog()) + '</div></section>' +
    renderEvidence("command-evidence") + '</div>';
}

function syncDrawer() {
  if (!compactEvidence.matches || !evidenceVisible()) {
    if (drawer.open) drawer.close();
    drawer.replaceChildren();
    return;
  }
  const scrollTop = drawer.scrollTop;
  drawer.innerHTML = renderEvidenceBody();
  if (!drawer.open) drawer.showModal();
  drawer.scrollTop = scrollTop;
}

function render({ preserveFocus = true } = {}) {
  const focused = document.activeElement;
  const transcriptScroll = canvas.querySelector("#transcript-results")?.scrollTop;
  document.body.dataset.concept = state.concept;
  document.title = "PersianASR · " + surfaces[state.concept];
  renderShell();
  renderContext();
  const scene = { intelligence: renderStudio, editorial: renderEditorial, command: renderCommand }[state.concept]();
  canvas.innerHTML = (state.concept !== "command" ? timelineDock() : "") + scene;
  if (transcriptScroll) canvas.querySelector("#transcript-results")?.scrollTo(0, transcriptScroll);
  syncDrawer();
  if (!preserveFocus || focused === document.body || dialog.contains(focused)) return;
  const replacement = findKey(focused?.dataset.key) || document.getElementById(focused?.id);
  if (replacement !== focused) replacement?.focus({ preventScroll: true });
}

function selectEvidence(id, claimId, { position = true, examine = false } = {}) {
  const segment = cited(id);
  if (!segment) return;
  state.selected = id;
  const claim = current().claims.find(item => item.id === claimId && item.refs.includes(id)) ||
    current().claims.find(item => item.refs.includes(id));
  state.claim = claim?.id ?? null;
  state.inspector = true;
  if (position) state.position = segment.start;
  if (claim && examine && state.version === 2) {
    const references = visitedReferences(claim);
    references.add(id);
    state.visited.set(reviewKey(claim), references);
  }
}

function setConcept(id, { replace = false } = {}) {
  if (state.concept !== id) {
    const trigger = state.timelineOpen ? state.timelineOrigin?.trigger : null;
    const active = document.activeElement;
    viewPositions.set(viewKey(), {
      x: trigger?.x ?? scrollX, y: trigger?.y ?? scrollY,
      key: active?.dataset.key, targetId: active?.id,
    });
    state.timelineOpen = false;
    state.timelineOrigin = null;
  }
  state.concept = id;
  syncPending();
  if (location.hash !== "#" + id) {
    if (replace) history.replaceState(null, "", "#" + id);
    else location.hash = id;
  }
  render();
}

const captureOrigin = key => ({
  key, x: scrollX, y: scrollY, top: findKey(key)?.getBoundingClientRect().top,
});
const focusEvidence = () => {
  if (drawer.open) drawer.scrollTop = 0;
  document.querySelector("#evidence-title")?.focus();
};
const scopeFor = target => target?.closest("#evidence-drawer, #evidence-inspector");
let returnFocusKey = null;
let reportOrigin = null;

function restoreOrigin(origin, fallback) {
  const original = findKey(origin?.key);
  if (original) {
    original.focus({ preventScroll: true });
    const y = origin.top === undefined ? origin.y : scrollY + original.getBoundingClientRect().top - origin.top;
    window.scrollTo(origin.x, y);
  } else if (fallback) {
    fallback.focus();
  }
}

function openEvidence(id, claimId, control, { preservePosition = false } = {}) {
  if (!scopeFor(control)) {
    const key = dialog.open ? returnFocusKey : control?.dataset.key;
    state.focusOrigin = captureOrigin(key);
  }
  if (dialog.open) {
    returnFocusKey = null;
    dialog.close();
  }
  selectEvidence(id, claimId, { examine: true, position: !preservePosition });
  if (state.concept === "intelligence" && state.pending && state.claim && isReviewed(state.claim)) state.pending = false;
  state.drawerOpen = compactEvidence.matches;
  render();
  focusEvidence();
  updateMessage("شاهد " + timestamp(selected().start) + "، " + person(selected()).name);
}

function closeEvidence() {
  state.inspector = false;
  state.drawerOpen = false;
  render({ preserveFocus: false });
  restoreOrigin(state.focusOrigin, state.pending && state.concept === "intelligence" ?
    findKey("row-" + state.claim) || document.querySelector("#ledger-title") :
    findKey("inspector-") || findKey("queue-"));
  state.focusOrigin = null;
}

function showInspector(control) {
  if (evidenceVisible()) {
    closeEvidence();
    return;
  }
  if (selected()) openEvidence(state.selected, state.claim, control, { preservePosition: timeWorkspace() });
}

function alignSegment() {
  const results = canvas.querySelector("#transcript-results");
  const row = results?.querySelector(".segment.selected");
  if (!row || results.scrollHeight <= results.clientHeight) return;
  const rowTop = row.getBoundingClientRect().top - results.getBoundingClientRect().top + results.scrollTop;
  if (matchMedia("(max-width: 650px)").matches) {
    results.scrollTop = rowTop;
  } else if (rowTop < results.scrollTop || rowTop + row.offsetHeight > results.scrollTop + results.clientHeight) {
    results.scrollTop = rowTop - Math.max(0, (results.clientHeight - row.offsetHeight) / 2);
  }
}

function enterTimeline(control, kind = "evidence") {
  state.timelineOrigin = {
    kind, version: state.version, selected: state.selected, claim: state.claim,
    origin: state.focusOrigin, trigger: captureOrigin(control.dataset.key),
    wasDrawer: state.drawerOpen, wasInspector: state.inspector,
  };
  state.timelineOpen = true;
  state.drawerOpen = false;
  if (kind === "evidence") state.position = selected().start;
  state.commandView = "transcript";
  render();
  alignSegment();
  document.querySelector("#timeline-title").focus();
}

function returnTimeline() {
  const previous = state.timelineOrigin;
  state.timelineOpen = false;
  state.timelineOrigin = null;
  if (!previous) {
    state.drawerOpen = false;
    setConcept("intelligence", { replace: true });
    document.querySelector("#ledger-title").focus();
    return;
  }

  if (previous.kind === "evidence") {
    state.version = previous.version;
    state.focusOrigin = previous.origin;
    selectEvidence(previous.selected, previous.claim);
  }
  state.inspector = previous.wasInspector;
  state.drawerOpen = previous.wasDrawer && compactEvidence.matches;
  syncPending();
  render();
  if (state.drawerOpen) {
    window.scrollTo(previous.trigger.x, previous.trigger.y);
    focusEvidence();
  } else {
    const fallback = findKey("toggle-timeline-") || document.querySelector("#ledger-title");
    restoreOrigin(previous.trigger, fallback);
  }
}

function readReport(key) {
  if (state.concept === "editorial") return;
  reportOrigin = captureOrigin(key);
  setConcept("editorial");
  const heading = document.querySelector("#document-title");
  const previous = viewPositions.get(viewKey());
  if (previous) {
    const target = findKey(previous.key) || document.getElementById(previous.targetId) || heading;
    target.focus({ preventScroll: true });
    window.scrollTo(previous.x, previous.y);
  } else {
    heading.focus();
  }
}

function returnReport() {
  if (state.concept === "intelligence") return;
  state.drawerOpen = false;
  setConcept("intelligence", { replace: true });
  restoreOrigin(reportOrigin, findKey("return-report-"));
  reportOrigin = null;
}

function dialogContent(content, openerKey) {
  if (!dialog.open) returnFocusKey = openerKey;
  dialog.innerHTML = content;
  if (!dialog.open) dialog.showModal();
  dialog.querySelector("h2").focus({ preventScroll: true });
}

function dialogHeader(title, caption) {
  return '<div class="dialog-head"><div><h2 id="dialog-title" tabindex="-1">' + title + '</h2><p>' + caption + '</p></div>' +
    button("", "close-dialog", { iconName: "close", className: "icon-button", labelOverride: "بستن پنجره" }) + '</div>';
}

function openShortcuts(key) {
  dialogContent(dialogHeader("میان‌برهای صفحه‌کلید", "در فضای جلسه و بیرون از کادرهای ورود متن") +
    '<dl class="shortcuts-list"><div><dt>رفتن به تصمیم‌ها</dt><dd><kbd dir="ltr">Alt + Shift + D</kbd></dd></div>' +
    '<div><dt>رفتن به متن گزارش</dt><dd><kbd dir="ltr">Alt + Shift + R</kbd></dd></div>' +
    '<div><dt>باز و جمع کردن خط زمانی</dt><dd><kbd dir="ltr">Alt + Shift + T</kbd></dd></div>' +
    '<div><dt>بستن شاهد یا پنجرهٔ فعال</dt><dd><kbd dir="ltr">Escape</kbd></dd></div></dl>', key);
}

function openHistory(key) {
  dialogContent(dialogHeader("تاریخچهٔ گزارش", "هر گزارش با نسخهٔ متن جلسه‌ای که به آن استناد کرده نمایش داده می‌شود.") +
    '<ul class="revision-list">' + [reports[2], reports[1]].map(report =>
      '<li><div><div class="revision-title"><strong>گزارش نسخهٔ ' + number(report.number) + '</strong>' +
      badge(report.number === 2 ? "فعلی" : "تاریخی", report.number === 2 ? "blue" : "slate") + '</div><small>' + report.date +
      ' · متن جلسه نسخهٔ ' + number(report.transcript) + '</small><p>' + report.change + '</p></div>' +
      (state.version === report.number ? '<span class="revision-current">' + icon("check") + 'در حال نمایش</span>' :
        button("مشاهده", "revision", { value: String(report.number), className: "button compact" })) + '</li>').join("") + '</ul>', key);
}

function openQueue(control) {
  if (state.version === 1) {
    dialogContent(dialogHeader("وضعیت بازبینی", "وضعیت ثبت‌شده در نسخهٔ تاریخی") + '<ul class="queue-list">' +
      current().claims.map(claim => '<li><div><strong>' + claim.title + '</strong><div class="ledger-refs">' +
        claim.refs.map(id => citation(cited(id), claim.id, "", "queue")).join("") + '</div></div>' + reviewState(claim) + '</li>').join("") + '</ul>',
      control.dataset.key);
    return;
  }
  state.pending = true;
  const claim = pendingClaims().find(item => item.id === state.claim) || pendingClaims()[0];
  setConcept("intelligence");
  if (claim) {
    openEvidence(claim.refs.includes(state.selected) ? state.selected : claim.refs[0], claim.id, findKey("queue-"));
  } else {
    clearEvidenceSelection();
    render();
    document.querySelector("#ledger-title").focus();
  }
}

function openEdit(key) {
  dialogContent(dialogHeader("ویرایش چکیده", "پیش‌نویس در این مرورگر ذخیره می‌شود. استناد متن مبنا همچنان به متن جلسهٔ نسخهٔ ۲ اشاره دارد.") +
    '<form id="draft-form"><label for="draft-text">چکیدهٔ گزارش</label><textarea id="draft-text" required maxlength="500" rows="5">' +
    escapeText(state.drafts[2] ?? reports[2].intro) + '</textarea><div class="dialog-actions">' +
    '<button class="button primary" type="submit">ذخیرهٔ پیش‌نویس</button>' +
    button("انصراف", "close-dialog") + (state.drafts[2] !== undefined ? button("بازگردانی متن گزارش", "discard-draft", { className: "text-button" }) : "") +
    '</div></form>', key);
}

function persistData() {
  try {
    localStorage.setItem(storageKey, JSON.stringify({ reviewChanges: state.reviewChanges, draft: state.drafts[2] }));
    state.storageUnavailable = false;
  } catch {
    state.storageUnavailable = true;
  }
}

function clearEvidenceSelection() {
  state.selected = null;
  state.claim = null;
  state.inspector = false;
  state.drawerOpen = false;
}

function syncPending() {
  if (state.concept !== "intelligence" || !state.pending) return;
  const claims = pendingClaims();
  if (claims.some(claim => claim.id === state.claim)) return;
  if (claims.length) selectEvidence(claims[0].refs[0], claims[0].id);
  else clearEvidenceSelection();
}

function registerReview(id) {
  const claim = activeClaim();
  if (state.version !== 2 || claim?.id !== id || isReviewed(id) || !claim.refs.every(ref => visitedReferences(claim).has(ref))) return;
  state.reviewChanges[reviewKey(claim)] = true;
  state.lastReview = id;
  persistData();
  const order = current().claims;
  const index = order.indexOf(claim);
  const next = [...order.slice(index + 1), ...order.slice(0, index)].find(item => !isReviewed(item.id));
  if (next) {
    selectEvidence(next.refs[0], next.id);
    if (state.pending && state.focusOrigin?.key === "queue-") state.focusOrigin = null;
  } else if (state.pending && state.concept === "intelligence") {
    clearEvidenceSelection();
  }
  render();
  if (next) focusEvidence();
  else (findKey("undo-drawer") || findKey("undo-timeline") || findKey("undo-ledger") || findKey("undo-secondary"))?.focus();
  updateMessage(next ? "بازبینی ثبت شد. ادعای بعدی: " + next.title : "همهٔ ادعاهای این گزارش بازبینی شدند.");
}

function undoReview() {
  if (state.version !== 2 || !state.lastReview) return;
  const claim = current().claims.find(item => item.id === state.lastReview);
  state.reviewChanges[reviewKey(claim)] = false;
  state.lastReview = null;
  persistData();
  selectEvidence(claim.refs[0], claim.id);
  render();
  if (evidenceVisible()) focusEvidence();
  else findKey("row-" + claim.id)?.focus();
  updateMessage("ادعا به صف بازبینی بازگشت.");
}

function selectRevision(version) {
  if (!Object.hasOwn(reports, version)) return;
  const previous = selected();
  state.version = version;
  const segment = cited(state.selected) || current().segments.find(item => item.id === "s5");
  const wasVisible = state.inspector;
  selectEvidence(segment.id, state.claim, { position: state.position === previous?.start });
  state.inspector = wasVisible;
  syncPending();
  const wasOpen = dialog.open;
  if (wasOpen) dialog.close();
  render();
  alignSegment();
  if (!wasOpen) findKey("history-")?.focus();
  updateMessage(versionName() + "، " + sourceName());
}

function jumpChapter(id) {
  const chapter = meeting.topics.find(item => item.id === id);
  state.commandView = "transcript";
  state.filter = state.filter === id ? "all" : id;
  const segment = visibleSegments().find(item => item.topic === id);
  if (segment) selectEvidence(segment.id);
  else state.position = chapter.start;
  render();
  alignSegment();
  updateMessage(chapter.label + "، " + timelineStatus());
}

function stepTimeline(direction) {
  const segments = visibleSegments();
  const next = direction === "next" ?
    segments.find(item => item.start > state.position) :
    segments.findLast(item => item.start < state.position);
  if (!next) {
    const feedback = document.querySelector("#step-feedback");
    feedback.textContent = "گزیدهٔ دیگری در این جهت با فیلتر فعلی وجود ندارد.";
    feedback.hidden = false;
    updateMessage(feedback.textContent);
    return;
  }
  selectEvidence(next.id);
  state.commandView = "transcript";
  render();
  alignSegment();
  updateMessage(timestamp(next.start) + "، " + person(next).name);
}

document.addEventListener("click", event => {
  if (event.target.closest(".skip-link")) {
    event.preventDefault();
    document.querySelector("#workspace").focus();
    return;
  }
  const home = event.target.closest(".studio-home");
  if (home && !(event.metaKey || event.ctrlKey || event.shiftKey || event.altKey)) {
    event.preventDefault();
    state.drawerOpen = false;
    state.timelineOrigin = null;
    setConcept("intelligence");
    window.scrollTo(0, 0);
    findKey("studio-home").focus();
    return;
  }

  const control = event.target.closest("[data-action]");
  if (!control) return;
  const { action, value, key } = control.dataset;
  switch (action) {
    case "history":
      openHistory(key);
      break;
    case "queue":
      openQueue(control);
      break;
    case "read-report":
      readReport(key);
      break;
    case "return-report":
      returnReport();
      break;
    case "return-timeline":
      returnTimeline();
      break;
    case "toggle-timeline":
      enterTimeline(control, "toolbar");
      break;
    case "shortcuts":
      openShortcuts(key);
      break;
    case "edit":
      openEdit(key);
      break;
    case "close-dialog":
      dialog.close();
      break;
    case "revision":
      selectRevision(Number(value));
      break;
    case "citation": {
      const [id, claim] = value.split("/");
      openEvidence(id, claim, control);
      break;
    }
    case "inspector":
      showInspector(control);
      break;
    case "close-evidence":
      closeEvidence();
      break;
    case "pending":
      state.pending = !state.pending;
      if (state.pending) syncPending();
      else if (!selected()) selectEvidence("s5", "release");
      render();
      updateMessage(state.pending ? "ادعاهای در انتظار بازبینی" : "همهٔ ادعاها");
      break;
    case "review":
      registerReview(value);
      break;
    case "undo-review":
      undoReview();
      break;
    case "locate":
      enterTimeline(control);
      break;
    case "timeline-topic":
      jumpChapter(value);
      break;
    case "step":
      stepTimeline(value);
      break;
    case "marker":
      selectEvidence(value);
      state.commandView = "transcript";
      render();
      alignSegment();
      updateMessage(timelineStatus());
      break;
    case "marker-list":
      state.markerList = !state.markerList;
      render();
      break;
    case "show-all":
      state.filter = "all";
      state.search = "";
      render();
      document.querySelector("#search").focus();
      alignSegment();
      updateMessage("همهٔ گزیده‌های جلسه");
      break;
    case "segment":
      openEvidence(value, undefined, control);
      break;
    case "command-view":
      state.commandView = value;
      render();
      alignSegment();
      break;
    case "outline":
      state.outline = !outlineVisible();
      render();
      break;
    case "doc-section":
      state.outlineTarget = value;
      render();
      document.getElementById("doc-" + value)?.focus();
      break;
    case "discard-draft":
      delete state.drafts[2];
      persistData();
      dialog.close();
      render();
      updateMessage("چکیدهٔ گزارش بازگردانی شد.");
      break;
  }
});

drawer.addEventListener("cancel", event => {
  event.preventDefault();
  closeEvidence();
});
document.addEventListener("keydown", event => {
  if (dialog.open || drawer.open) return;
  if (event.key === "Escape") {
    if (scopeFor(document.activeElement)) closeEvidence();
    else if (state.timelineOpen && event.target.closest(".timeline-dock")) returnTimeline();
    return;
  }
  if (!event.altKey || !event.shiftKey || event.ctrlKey || event.metaKey ||
      event.target.closest("input, select, textarea, [contenteditable]")) return;
  const key = { KeyD: "return-report-", KeyR: "read-report-", KeyT: state.timelineOpen ? "return-timeline-" : "toggle-timeline-" }[event.code];
  if (key && findKey(key)) {
    event.preventDefault();
    findKey(key).click();
  }
});
compactEvidence.addEventListener("change", () => {
  const hadFocus = scopeFor(document.activeElement);
  state.drawerOpen = compactEvidence.matches && !!hadFocus;
  render();
  if (hadFocus && evidenceVisible()) focusEvidence();
});
compactReport.addEventListener("change", () => {
  if (state.concept === "editorial" && state.outline === undefined) render();
});
dialog.addEventListener("close", () => {
  findKey(returnFocusKey)?.focus({ preventScroll: true });
  returnFocusKey = null;
});

document.addEventListener("submit", event => {
  if (event.target.id !== "draft-form") return;
  event.preventDefault();
  const field = document.querySelector("#draft-text");
  const draft = field.value.trim();
  if (!draft) {
    field.setCustomValidity("چکیده را وارد کنید.");
    field.reportValidity();
    return;
  }
  if (draft === reports[2].intro) delete state.drafts[2];
  else state.drafts[2] = draft;
  persistData();
  dialog.close();
  render();
  updateMessage(state.drafts[2] === undefined ? "چکیدهٔ گزارش بازگردانی شد." : "پیش‌نویس ذخیره شد.");
});

document.addEventListener("input", event => {
  const { id, value } = event.target;
  if (id === "search") {
    state.search = value;
    canvas.querySelector("#transcript-results").innerHTML = renderSegments();
    canvas.querySelector("#timeline-status").textContent = timelineStatus();
    canvas.querySelector("#step-feedback").hidden = true;
    findKey("show-all-").disabled = state.filter === "all" && !state.search;
    updateMessage(number(visibleSegments().length) + " گزیده یافت شد.");
  }
  if (id === "draft-text") event.target.setCustomValidity("");
  if (id === "scrubber") {
    state.position = Number(value);
    event.target.setAttribute("aria-valuetext", timestamp(state.position));
    canvas.querySelector("#position-value").innerHTML = time(state.position);
    canvas.querySelector(".playhead").style.setProperty("--left", pos(state.position));
    canvas.querySelector("#timeline-status").textContent = timelineStatus();
    canvas.querySelector("#timeline-claim-context").innerHTML = timelineClaims();
  }
});

document.addEventListener("change", event => {
  if (event.target.id === "topic-filter") {
    state.filter = event.target.value;
    render();
    canvas.querySelector("#transcript-results").scrollTop = 0;
    updateMessage(timelineStatus());
  }
  if (event.target.id === "scrubber") {
    const segment = segmentAtPosition();
    if (segment) selectEvidence(segment.id, undefined, { position: false });
    render();
    alignSegment();
    updateMessage(timelineStatus());
  }
});

window.addEventListener("hashchange", () => {
  const hash = location.hash.slice(1);
  const concept = Object.hasOwn(surfaces, hash) ? hash : "intelligence";
  if (concept === state.concept) return;
  if (state.concept === "editorial" && concept === "intelligence" && reportOrigin) {
    returnReport();
  } else {
    state.drawerOpen = false;
    state.timelineOpen = false;
    state.timelineOrigin = null;
    state.concept = concept;
    syncPending();
    render();
    alignSegment();
  }
});
state.concept = Object.hasOwn(surfaces, location.hash.slice(1)) ? location.hash.slice(1) : "intelligence";
render();
requestAnimationFrame(alignSegment);
