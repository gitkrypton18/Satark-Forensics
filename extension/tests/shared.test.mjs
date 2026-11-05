import test from "node:test";
import assert from "node:assert/strict";
import { isCurrentNavigation, isQuietHost, redactSensitive, remember, sendableUrl, startNavigation, t, TEXT } from "../shared.js";

test("only public http(s) addresses are sent, without query, fragment or credentials", () => {
  assert.equal(sendableUrl("https://user:pw@evil.example/login?token=abc#frag"), "https://evil.example/login");
  assert.equal(sendableUrl("http://localhost:3000/x"), null);
  assert.equal(sendableUrl("http://192.168.1.4/admin"), null);
  assert.equal(sendableUrl("chrome://settings"), null);
  assert.equal(sendableUrl("javascript:alert(1)"), null);
  assert.equal(sendableUrl("not a url"), null);
});

test("carrier-grade NAT, unique-local IPv6 and local-only names are never sent", () => {
  for (const url of ["https://[fd00::1]/private", "https://[fe80::1]/x", "https://[::]/x", "https://[::ffff:7f00:1]/x",
    "https://100.64.0.1/private", "https://100.127.255.254/x", "http://0.0.0.0/x", "http://printer.local/x", "http://nas/x"]) {
    assert.equal(sendableUrl(url), null, url);
  }
  assert.equal(sendableUrl("https://100.128.0.1/x"), "https://100.128.0.1/x");     // just outside 100.64.0.0/10
  assert.equal(sendableUrl("https://evil.example/login"), "https://evil.example/login");
});

test("an answer for an old navigation cannot act on a newer one", () => {
  const latest = new Map();
  startNavigation(latest, 7, 1);
  assert.equal(isCurrentNavigation(latest, 7, 1), true);
  startNavigation(latest, 7, 2);                       // the person went somewhere else while token 1 was waiting
  assert.equal(isCurrentNavigation(latest, 7, 1), false);
  assert.equal(isCurrentNavigation(latest, 7, 2), true);
  assert.equal(isCurrentNavigation(latest, 8, 2), false);   // other tabs are independent
});

test("the verdict cache is bounded and keeps the newest entries", () => {
  const cache = new Map();
  for (let i = 0; i < 10; i++) remember(cache, `a${i}`, i, 4);
  assert.deepEqual([...cache.keys()], ["a6", "a7", "a8", "a9"]);
  remember(cache, "a6", 60, 4);                        // touching an entry makes it newest
  assert.deepEqual([...cache.keys()], ["a7", "a8", "a9", "a6"]);
});

test("quiet hosts match on a dot boundary so look-alikes are still checked", () => {
  assert.equal(isQuietHost("mail.google.com"), true);
  assert.equal(isQuietHost("google.com"), true);
  assert.equal(isQuietHost("google.com.evil.example"), false);
  assert.equal(isQuietHost("notgoogle.com"), false);
  assert.equal(isQuietHost("kachchh.gov.in"), true);
});

test("no wording claims anything is safe", () => {
  for (const lang of Object.keys(TEXT)) {
    const blob = JSON.stringify(TEXT[lang].levels) + JSON.stringify(TEXT[lang].advice);
    assert.ok(!/\bsafe\b/i.test(JSON.stringify(TEXT[lang].levels)), `${lang} level labels`);
    assert.ok(blob.length > 20);
  }
  assert.ok(/not a guarantee/i.test(TEXT.en.advice.insufficient_evidence));
});

test("every language defines every level and the same keys as English", () => {
  for (const lang of ["hi", "gu"]) {
    assert.deepEqual(Object.keys(TEXT[lang]).sort(), Object.keys(TEXT.en).sort());
    assert.deepEqual(Object.keys(TEXT[lang].levels).sort(), Object.keys(TEXT.en.levels).sort());
  }
  assert.equal(t("xx"), TEXT.en);
});

test("pasted text loses card numbers, Aadhaar-style numbers and one-time codes but keeps phone numbers and links", () => {
  const out = redactSensitive("Card 4111 1111 1111 1111, Aadhaar 1234 5678 9012. Your OTP is 482913. Call 9876543210 or open http://sbi-kyc.top/x");
  assert.ok(!/4111|1234 5678|482913/.test(out));
  assert.ok(out.includes("9876543210") && out.includes("http://sbi-kyc.top/x") && /OTP/.test(out));
  assert.equal(redactSensitive("Pay Rs 5000 to 9876543210"), "Pay Rs 5000 to 9876543210");
  assert.ok(!redactSensitive("482913 is your OTP, do not share").includes("482913"));
});
