/*!
 * CloudSchool form: sends a <form class="csai-form"> to assist.cloudschool.ai behind a Cloudflare Turnstile check.
 * The visitor stays on the page. Source: github.com/cloudschoolai/sitemap network/brand/csai-form.js
 *
 *   <form class="csai-form" action="https://assist.cloudschool.ai/v1/contact" method="post" data-sitekey="...">
 *     fields..., <div class="csai-form__check"></div>, a submit button, <p class="csai-form__status" role="status"></p>
 *   </form>
 * Topics (optional): radio buttons named "topic". An element with data-for="bug content" shows only for those topics,
 *   and a field with data-need="message" is required only for that topic.
 *   A link with data-topic="bug", or ?topic=bug&about=<page> in the address, fills them in.
 * CSP: script-src and frame-src https://challenges.cloudflare.com; connect-src https://assist.cloudschool.ai.
 * The site must be in FORM_HOSTS (assist/src/lib.js).
 */
(function () {
  'use strict';
  var form = document.querySelector('form.csai-form');
  if (!form) return;
  var root = document.documentElement;
  var button = form.querySelector('[type="submit"]');
  var status = form.querySelector('.csai-form__status');
  var box = form.querySelector('.csai-form__check');
  var token = '', widget = null, loading = false, busy = false;
  var EL = /^el/i.test(root.lang || '');

  var T = EL ? {
    sending: 'Το μήνυμά σας στέλνεται…',
    sent: 'Ευχαριστούμε. Λάβαμε το μήνυμά σας.',
    check: 'Μια στιγμή: περιμένετε να ολοκληρωθεί ο έλεγχος πάνω από το κουμπί και στείλτε ξανά.',
    noCheck: 'Ο έλεγχος ασφαλείας δεν φορτώθηκε. Απενεργοποιήστε το content blocking για αυτή τη σελίδα και φορτώστε την ξανά.',
    email: 'Ελέγξτε τη διεύθυνση email σας.',
    limit: 'Στάλθηκαν πολλά μηνύματα σε λίγο χρόνο. Περιμένετε ένα λεπτό και στείλτε ξανά.',
    failed: 'Λυπούμαστε, το μήνυμά σας δεν στάλθηκε. Το κείμενό σας είναι ακόμα εδώ. Δοκιμάστε ξανά αργότερα.'
  } : {
    sending: 'Sending your message…',
    sent: 'Thank you. Your message has reached us.',
    check: 'One moment: please wait for the "you are human" check above the button, then send again.',
    noCheck: 'The "you are human" check could not load. Please turn off content blocking for this page and reload it.',
    email: 'Please check your email address.',
    limit: 'Too many messages in a short time. Please wait a minute and send again.',
    failed: 'Sorry, your message could not be sent. Your text is still here. Please try again later.'
  };

  function say(text, kind) {
    status.textContent = text;
    status.setAttribute('data-kind', kind || '');
  }
  function each(sel, fn) { Array.prototype.forEach.call(document.querySelectorAll(sel), fn); }

  // ---- topics ----
  function topic() {
    var r = form.querySelector('input[name="topic"]:checked');
    return r ? r.value : '';
  }
  function showTopic() {
    var t = topic();
    each('form.csai-form [data-for]', function (n) { n.hidden = n.getAttribute('data-for').split(' ').indexOf(t) < 0; });
    each('form.csai-form [data-need]', function (n) { n.required = n.getAttribute('data-need').split(' ').indexOf(t) >= 0; });
  }
  function pick(value) {
    each('form.csai-form input[name="topic"]', function (r) { if (r.value === value) r.checked = true; });
    showTopic();
  }
  form.addEventListener('change', function (e) { if (e.target.name === 'topic') showTopic(); });
  each('a[data-topic]', function (a) { a.addEventListener('click', function () { pick(a.getAttribute('data-topic')); }); });
  var query = new URLSearchParams(location.search);
  if (query.get('about') && form.elements.about) form.elements.about.value = query.get('about').slice(0, 300);
  pick(query.get('topic') || topic());

  // ---- human check: loads only when someone starts to use the form ----
  function loadCheck() {
    if (loading) return;
    loading = true;
    var s = document.createElement('script');
    s.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';
    s.async = true;
    s.onload = function () {
      // No turnstile.ready() here: it throws for scripts that load async.
      widget = window.turnstile.render(box, {
        sitekey: form.getAttribute('data-sitekey'),
        action: 'contact',
        language: EL ? 'el' : 'en',
        theme: root.getAttribute('data-theme') === 'dark' ? 'dark' : 'light',
        callback: function (t) { token = t; if (status.textContent === T.check) say(''); },
        'expired-callback': function () { token = ''; },
        'error-callback': function () { token = ''; say(T.noCheck, 'error'); return true; }
      });
    };
    s.onerror = function () { loading = false; s.remove(); say(T.noCheck, 'error'); };
    document.head.appendChild(s);
  }
  form.addEventListener('focusin', loadCheck);

  form.addEventListener('submit', function (e) {
    e.preventDefault();
    if (busy) return;
    if (!token) { say(T.check); loadCheck(); return; }
    var data = { token: token, page: location.href, lang: root.lang };
    new FormData(form).forEach(function (v, k) {
      var field = form.elements[k];
      if (!(k in data) && !(field.closest && field.closest('[hidden]'))) data[k] = v;
    });
    busy = true;
    button.disabled = true;
    say(T.sending);
    fetch(form.action, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) })
      .then(function (r) { return r.json(); })
      .then(function (r) {
        if (r.ok) { var t = topic(); form.reset(); pick(t); say(T.sent, 'ok'); return; }
        say({ email: T.email, rate_limited: T.limit, check: T.check }[r.error] || T.failed, 'error');
      })
      .catch(function () { say(T.failed, 'error'); })
      .then(function () {
        // A token works once, so ask for a new one.
        token = '';
        if (widget !== null) window.turnstile.reset(widget);
        busy = false;
        button.disabled = false;
      });
  });
})();
