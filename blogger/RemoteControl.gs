/**
 * Kartvizit Tasarım Rehberi - mevcut Blogger otomasyonuna ek dosya.
 * Code.gs dosyasını değiştirmez. Mevcut bloggerGunlukYayin() işlevini kullanır.
 * Sadece status ve ensure_today komutları kabul edilir.
 */
const KM_BLOGGER_CONTROL = Object.freeze({
  blogId: "4728071488087618020",
  timezone: "Europe/Istanbul",
  secretKey: "BLOGGER_CONTROL_SECRET",
  nonceKey: "KM_BLOGGER_NONCES",
  leaseKey: "KM_BLOGGER_LEASE",
  resultKey: "KM_BLOGGER_LAST_RESULT",
  leaseMs: 12 * 60 * 1000
});

function kmAssertConfig_() {
  if (typeof BLOG_ID === "undefined" ||
      String(BLOG_ID) !== KM_BLOGGER_CONTROL.blogId ||
      typeof bloggerGunlukYayin !== "function") {
    throw new Error("BLOGGER_CONFIG_MISMATCH");
  }
}

function kmDay_(date) {
  return Utilities.formatDate(date || new Date(), KM_BLOGGER_CONTROL.timezone, "yyyy-MM-dd");
}

function kmWithLock_(fn) {
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(5000)) throw new Error("BUSY");
  try { return fn(); } finally { lock.releaseLock(); }
}

// Yalnızca gerçek, yayındaki Blogger kayıtlarını kontrol et.
// Liste okunamazsa yayınlama; belirsiz durumlarda ikinci makale oluşturma.
function kmFindPublishedPost_(day) {
  kmAssertConfig_();
  const base = "https://www.googleapis.com/blogger/v3/blogs/" +
    KM_BLOGGER_CONTROL.blogId + "/posts";
  let pageToken = "";
  const seen = {};
  for (let page = 0; page < 20; page++) {
    const url = base + "?view=ADMIN&status=live&fetchBodies=false&orderBy=published&maxResults=50" +
      (pageToken ? "&pageToken=" + encodeURIComponent(pageToken) : "");
    const res = UrlFetchApp.fetch(url, {
      headers: { Authorization: "Bearer " + ScriptApp.getOAuthToken() },
      muteHttpExceptions: true
    });
    if (res.getResponseCode() !== 200) throw new Error("BLOGGER_READ_" + res.getResponseCode());
    const data = JSON.parse(res.getContentText());
    if (!data || typeof data !== "object" || Array.isArray(data) ||
        (data.items !== undefined && !Array.isArray(data.items))) {
      throw new Error("BLOGGER_READ_INVALID");
    }
    const items = data.items || [];
    let older = false;
    for (const p of items) {
      const date = new Date(p.published);
      if (!p.id || !p.published || isNaN(date.getTime())) throw new Error("BLOGGER_DATE_INVALID");
      const localDay = kmDay_(date);
      if (localDay === day) {
        if (!p.url) throw new Error("BLOGGER_URL_MISSING");
        return { id: String(p.id), title: String(p.title || ""), url: String(p.url), published: String(p.published) };
      }
      if (localDay < day) older = true;
    }
    // Blogger published sırasıyla en yeni yazıları döndürür.
    if (older || !data.nextPageToken) return null;
    pageToken = String(data.nextPageToken);
    if (seen[pageToken]) throw new Error("BLOGGER_PAGINATION_LOOP");
    seen[pageToken] = true;
  }
  throw new Error("BLOGGER_PAGINATION_LIMIT");
}

function kmErrorCode_(err) {
  const msg = String(err && err.message || "");
  return /^(BUSY|BLOGGER_CONFIG_MISMATCH|BLOGGER_READ_\d{3}|BLOGGER_READ_INVALID|BLOGGER_DATE_INVALID|BLOGGER_URL_MISSING|BLOGGER_PAGINATION_LOOP|BLOGGER_PAGINATION_LIMIT)$/.test(msg)
    ? msg : "PUBLISH_OR_VERIFY_FAILED";
}

function kmRecord_(result) {
  const safe = Object.assign({}, result, { checkedAt: new Date().toISOString() });
  PropertiesService.getScriptProperties().setProperty(KM_BLOGGER_CONTROL.resultKey, JSON.stringify(safe));
  return safe;
}

function kmClaim_() {
  return kmWithLock_(function () {
    const props = PropertiesService.getScriptProperties();
    const current = JSON.parse(props.getProperty(KM_BLOGGER_CONTROL.leaseKey) || "null");
    if (current && current.until > Date.now()) return null;
    const id = Utilities.getUuid();
    props.setProperty(KM_BLOGGER_CONTROL.leaseKey, JSON.stringify({
      id: id, until: Date.now() + KM_BLOGGER_CONTROL.leaseMs
    }));
    return id;
  });
}

function kmRelease_(id) {
  try {
    kmWithLock_(function () {
      const props = PropertiesService.getScriptProperties();
      const current = JSON.parse(props.getProperty(KM_BLOGGER_CONTROL.leaseKey) || "null");
      if (current && current.id === id) props.deleteProperty(KM_BLOGGER_CONTROL.leaseKey);
    });
  } catch (_) {
    // Süresi dolan kilit sonraki kontrolde kendiliğinden yenilenir.
  }
}

function kmStatus_() {
  const day = kmDay_();
  try {
    const post = kmFindPublishedPost_(day);
    const props = PropertiesService.getScriptProperties();
    const previous = JSON.parse(props.getProperty(KM_BLOGGER_CONTROL.resultKey) || "null");
    const lease = JSON.parse(props.getProperty(KM_BLOGGER_CONTROL.leaseKey) || "null");
    return {
      ok: true, day: day, state: post ? "published" : "missing",
      post: post, busy: Boolean(lease && lease.until > Date.now()),
      lastResult: previous ? { code: previous.code || "", checkedAt: previous.checkedAt || "" } : null
    };
  } catch (err) {
    return { ok: false, day: day, code: kmErrorCode_(err) };
  }
}

function kmEnsureToday_() {
  const day = kmDay_();
  let claim = null;
  try {
    kmAssertConfig_();
    claim = kmClaim_();
    if (!claim) return { ok: false, day: day, code: "BUSY" };
    const existing = kmFindPublishedPost_(day);
    if (existing) return kmRecord_({ ok: true, day: day, state: "published", code: "ALREADY_PUBLISHED", post: existing });

    // Mevcut yayın işlevinin kendi günlük kilidini koru.
    // API ile günlük kilit çelişirse otomatik olarak kilidi silme.
    const props = PropertiesService.getScriptProperties();
    if (props.getProperty("lastPublishedDate") === day) {
      return kmRecord_({ ok: false, day: day, code: "DAILY_GUARD_MISMATCH" });
    }

    // Mevcut işlev kendi ScriptLock'unu alır; dışarıda ikinci bir lock tutulmaz.
    let failed = false;
    try { bloggerGunlukYayin(); } catch (_) { failed = true; }
    // İstek hata vermiş olsa bile yazı gerçekte yayımlanmış olabilir.
    const published = kmFindPublishedPost_(day);
    if (published) return kmRecord_({ ok: true, day: day, state: "published", code: "VERIFIED", post: published });
    return kmRecord_({ ok: false, day: day, code: failed ? "PUBLISH_FAILED" : "PUBLISH_NOT_VERIFIED" });
  } catch (err) {
    return kmRecord_({ ok: false, day: day, code: kmErrorCode_(err) });
  } finally {
    if (claim) kmRelease_(claim);
  }
}

function kmHex_(bytes) {
  return bytes.map(function (b) { return ("0" + (b & 255).toString(16)).slice(-2); }).join("");
}

function kmEqual_(a, b) {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

function kmAuthenticate_(req) {
  const props = PropertiesService.getScriptProperties();
  const secret = props.getProperty(KM_BLOGGER_CONTROL.secretKey);
  if (!secret || secret.length < 32) return false;
  if (!req || !["status", "ensure_today"].includes(req.action) ||
      !Number.isSafeInteger(req.ts) || Math.abs(Math.floor(Date.now() / 1000) - req.ts) > 300 ||
      typeof req.nonce !== "string" || !/^[a-f0-9]{32}$/.test(req.nonce) ||
      typeof req.sig !== "string" || !/^[a-f0-9]{64}$/.test(req.sig)) return false;
  const message = ["v1", String(req.ts), req.nonce, req.action].join("\n");
  const expected = kmHex_(Utilities.computeHmacSha256Signature(message, secret, Utilities.Charset.UTF_8));
  if (!kmEqual_(expected, req.sig)) return false;
  // İmzalanmış bir isteğin tekrar kullanılmasını engelle.
  return kmWithLock_(function () {
    const now = Math.floor(Date.now() / 1000);
    const nonces = JSON.parse(props.getProperty(KM_BLOGGER_CONTROL.nonceKey) || "{}");
    for (const key of Object.keys(nonces)) if (nonces[key] < now - 600) delete nonces[key];
    if (Object.prototype.hasOwnProperty.call(nonces, req.nonce) || Object.keys(nonces).length >= 100) return false;
    nonces[req.nonce] = now;
    props.setProperty(KM_BLOGGER_CONTROL.nonceKey, JSON.stringify(nonces));
    return true;
  });
}

function kmJson_(value) {
  return ContentService.createTextOutput(JSON.stringify(value)).setMimeType(ContentService.MimeType.JSON);
}

// Web uygulaması: Google OAuth/Gemini anahtarı hiçbir yanıtta dışarı verilmez.
function doPost(e) {
  try {
    const body = e && e.postData && e.postData.contents;
    if (!body || body.length > 2048) return kmJson_({ ok: false, code: "INVALID_REQUEST" });
    const req = JSON.parse(body);
    if (!kmAuthenticate_(req)) return kmJson_({ ok: false, code: "UNAUTHORIZED" });
    return kmJson_(req.action === "status" ? kmStatus_() : kmEnsureToday_());
  } catch (err) {
    return kmJson_({ ok: false, code: kmErrorCode_(err) });
  }
}

// Yerel otomatik yedek: 10.00 sonrasında her yarım saatte gerçek yayını kontrol eder.
function bloggerGuvenliKontrol() {
  const hour = Number(Utilities.formatDate(new Date(), KM_BLOGGER_CONTROL.timezone, "HH"));
  if (hour < 10) return;
  const result = kmEnsureToday_();
  if (!result.ok && result.code !== "BUSY") throw new Error(result.code);
}

// Bir defa çalıştır. Yeni tetikleyici kurulmadan eskisi silinmez.
function bloggerGuvenliOtomasyonuKur() {
  kmAssertConfig_();
  kmFindPublishedPost_(kmDay_()); // OAuth ve blog erişimini doğrula; yayın yapmaz.
  const trigger = ScriptApp.newTrigger("bloggerGuvenliKontrol").timeBased().everyMinutes(30).create();
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getUniqueId() !== trigger.getUniqueId() &&
        ["bloggerGunlukYayin", "bloggerGuvenliKontrol"].includes(t.getHandlerFunction())) {
      ScriptApp.deleteTrigger(t);
    }
  });
  console.log("Güvenli Blogger kontrolü kuruldu. " + KM_BLOGGER_CONTROL.timezone);
}
