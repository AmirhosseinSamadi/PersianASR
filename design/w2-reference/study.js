const layout = new URLSearchParams(location.search).get("layout") === "source" ? "source" : "decision";
const view = { version: 2, source: "s5" };
const root = document.querySelector("#study");
const fa = new Intl.NumberFormat("fa-IR", { useGrouping: false });
const tc = value => [Math.floor(value / 60), value % 60].map(n => fa.format(n).padStart(2, "۰")).join(":");
const t = value => '<bdi class="time" dir="ltr">' + tc(value) + '</bdi>';
const at = seconds => (seconds / meeting.length * 100).toFixed(2) + "%";
const personName = segment => meeting.people[segment.speaker]?.name || "گویندهٔ نامشخص";
const selectedButton = segment => '<button type="button" class="study-source-button" aria-pressed="' +
  (view.source === segment.id) + '" data-source="' + segment.id + '">' + t(segment.start) + ' <span>' + personName(segment) + '</span></button>';

function render() {
  const report = reports[view.version];
  const segment = report.segments.find(item => item.id === view.source);
  const claim = report.claims.find(item => item.refs.includes(view.source));
  const header = '<header class="study-header"><bdi>PersianASR</bdi><span>مطالعهٔ چیدمان</span>' +
    '<nav aria-label="مطالعه‌ها"><a href="?layout=decision"' + (layout === "decision" ? ' aria-current="page"' : "") +
    '>دفتر تصمیم</a><a href="?layout=source"' + (layout === "source" ? ' aria-current="page"' : "") + '>میز مرور منبع</a></nav></header>' +
    '<div class="study-context"><div><span>تیم محصول و مهندسی · دادهٔ ساختگی</span><h1>' + meeting.title + '</h1></div><div class="study-versions">' +
    [2, 1].map(version => '<button class="button compact" data-version="' + version + '" aria-pressed="' + (view.version === version) +
      '">گزارش ' + fa.format(version) + ' · ' + (version === 2 ? "فعلی" : "تاریخی") + '</button>').join("") + '</div></div>';
  const timeline = '<section class="study-timeline"><header><h2>زمان در متن جلسه</h2><span>' + t(segment.start) +
    ' از ' + t(meeting.length) + '</span></header><div class="study-scale" dir="ltr">' + report.segments.map(item =>
      '<button type="button" data-source="' + item.id + '" aria-label="' + tc(item.start) + '، ' + personName(item) +
      '" aria-pressed="' + (item.id === view.source) + '" style="--at:' + at(item.start) + '"><i></i></button>'
    ).join("") + '</div>' + (layout === "source" ? '<div class="study-topics">' +
      meeting.topics.map(topic => '<span>' + topic.short + ' ' + t(topic.start) + '</span>').join("") + '</div>' : "") + '</section>';
  const quote = '<aside class="study-quote"><div class="study-label">استناد به متن جلسه · نسخهٔ ' + fa.format(report.transcript) +
    '</div><h2>' + (claim?.title || "گزیدهٔ منتخب") + '</h2><blockquote>«' + segment.quote + '»</blockquote>' +
    '<div class="study-byline"><strong>' + personName(segment) + '</strong>' + t(segment.start) + '</div>' +
    (claim?.refs.length > 1 ? '<div class="study-other"><h3>استنادهای همین ادعا</h3>' + claim.refs.map(id =>
      selectedButton(report.segments.find(item => item.id === id))).join("") + '</div>' : "") +
    (segment.id === "s6" ? '<div class="study-other"><h3>مقایسهٔ همان استناد</h3><p>نسخهٔ ۱ · گویندهٔ نامشخص · ' + t(1320) +
    '</p><p>نسخهٔ ۲ · آرمان راد · ' + t(1325) + '</p></div>' : "") + '</aside>';
  const decisions = '<section class="study-claims"><header><h2>تصمیم‌ها و پیگیری‌ها</h2><p>' + report.brief + '</p></header><ul>' +
    report.claims.map(item => '<li' + (claim?.id === item.id ? ' class="selected"' : "") + '><div><span class="study-label">' + item.type +
      '</span><h3>' + item.title + '</h3><p>' + item.body + '</p>' +
      (item.owner ? '<small>' + item.owner + ' · ' + item.due + '</small>' : "") + '</div><div>' +
      item.refs.map(id => selectedButton(report.segments.find(segment => segment.id === id))).join("") + '</div></li>').join("") + '</ul></section>';
  const transcript = '<section class="study-claims study-excerpts"><header><h2>گزیده‌های متن</h2><p>فصل‌ها و گزیده‌های ساختگی جلسه</p></header><ul>' +
    report.segments.map(item => '<li' + (item.id === view.source ? ' class="selected"' : '') + '><div><h3>' + personName(item) +
      '</h3><p>' + item.quote + '</p></div>' + selectedButton(item) + '</li>').join("") + '</ul></section>';
  root.innerHTML = header + '<div class="study-frame ' + layout + '">' + (layout === "source" ? timeline : "") +
    '<div class="study-grid">' + (layout === "source" ? transcript : decisions) + quote + '</div>' +
    (layout === "decision" ? timeline : '<p class="study-related">' + (claim ? "ادعای مرتبط: " + claim.title : "این گزیده استناد مستقیمی ندارد.") + '</p>') +
    '<footer><a href="review.html">بازگشت به مرور طراحی</a></footer></div>';
}

root.addEventListener("click", event => {
  const button = event.target.closest("[data-source], [data-version]");
  if (!button) return;
  const { source, version } = button.dataset;
  const buttons = [...root.querySelectorAll(source ? '[data-source="' + source + '"]' : '[data-version="' + version + '"]')];
  const index = buttons.indexOf(button);
  if (source) view.source = source;
  if (version) view.version = Number(version);
  render();
  root.querySelectorAll(source ? '[data-source="' + source + '"]' : '[data-version="' + version + '"]')[index]?.focus({ preventScroll: true });
});
render();
