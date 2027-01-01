(() => {
  'use strict';
  const id = document.body.dataset.ga4Id || '';
  if (!/^G-[A-Z0-9]{6,20}$/.test(id) || ['localhost', '127.0.0.1'].includes(location.hostname)) return;
  window.dataLayer = window.dataLayer || [];
  window.gtag = window.gtag || function () { window.dataLayer.push(arguments); };
  window.gtag('js', new Date());
  // A search can contain personal information. Do not send the query or fragment.
  let referrer = '';
  try { referrer = new URL(document.referrer).origin; } catch { /* No referring page. */ }
  window.gtag('config', id, {
    page_location: location.origin + location.pathname,
    page_referrer: referrer,
    allow_google_signals: false,
    allow_ad_personalization_signals: false,
  });
  const script = document.createElement('script');
  script.async = true;
  script.referrerPolicy = 'no-referrer';
  script.src = `https://www.googletagmanager.com/gtag/js?id=${encodeURIComponent(id)}`;
  document.head.append(script);
})();
