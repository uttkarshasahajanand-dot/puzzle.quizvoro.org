// Ads through Google Ad Manager (Google Publisher Tag). The display <div>s are written into each
// page's HTML by build.py. window.adBreak() is kept as the one call the rest of the site uses for
// rewarded and interstitial ads. Local previews request Google's sample ad units only.
(function () {
  var C = window.SITE_CONFIG;
  var googletag = window.googletag = window.googletag || { cmd: [] };
  var local = /^(localhost|127\.0\.0\.1|\[::1\])$/.test(location.hostname);
  var SAMPLE = {
    display: "/6355419/Travel/Europe/France/Paris",
    interstitial: "/6355419/Travel/Europe/France/Paris",
    rewarded: "/22639388115/rewarded_web_example"
  };
  function path(kind, name) { return local ? SAMPLE[kind] : "/" + C.gamNetworkCode + "/" + name; }

  var reward = null;      // the rewarded request in progress
  var game = null;        // on-demand interstitial slot
  var gameReady = null;   // its "ready" event once an ad has loaded
  var gameBreak = null;   // the request currently showing it

  function call(o, key, arg) { if (o && o[key]) o[key](arg); }

  function finishReward(status) {
    var r = reward;
    if (!r) return;
    reward = null;
    clearTimeout(r.timer);
    if (r.slot) googletag.destroySlots([r.slot]);
    call(r.o, "adBreakDone", { breakStatus: status });
  }

  function rewardedBreak(o) {
    if (reward) return call(o, "adBreakDone", { breakStatus: "other" });
    var r = reward = { o: o };
    r.timer = setTimeout(function () { finishReward("timeout"); }, 4500);
    googletag.cmd.push(function () {
      if (reward !== r) return;
      r.slot = googletag.defineOutOfPageSlot(path("rewarded", C.gamRewardedUnit),
        googletag.enums.OutOfPageFormat.REWARDED);
      if (!r.slot) return finishReward("notSupported");
      r.slot.addService(googletag.pubads());
      googletag.display(r.slot);
    });
  }

  function defineOutOfPage(format, name) {
    if (format === undefined) return null;
    var slot = googletag.defineOutOfPageSlot(path("interstitial", name), format);
    if (slot) {
      slot.addService(googletag.pubads());
      googletag.display(slot);
    }
    return slot;
  }

  // limited-access format: if Google has not enabled it for the network, it simply never fills
  function loadGameInterstitial() {
    game = defineOutOfPage(googletag.enums.OutOfPageFormat.GAME_MANUAL_INTERSTITIAL, C.gamGameInterstitialUnit);
  }

  function finishGame(status) {
    var o = gameBreak;
    gameBreak = null;
    call(o, "afterAd");
    call(o, "adBreakDone", { breakStatus: status });
  }

  function interstitialBreak(o) {
    gameBreak = o;
    if (!gameReady) return finishGame("notReady");
    var ready = gameReady;
    gameReady = null;
    call(o, "beforeAd");
    if (!ready.makeGameManualInterstitialVisible()) finishGame("other");
  }

  window.adConfig = function () {};
  window.adBreak = function (o) {
    if (o.type === "reward") rewardedBreak(o);
    else interstitialBreak(o);
  };
  window.BFG_GAM = { interstitialReady: function () { return !!gameReady; } };

  googletag.cmd.push(function () {
    var ads = googletag.pubads();
    ads.addEventListener("rewardedSlotReady", function (e) {
      var r = reward;
      if (!r || e.slot !== r.slot) return;
      clearTimeout(r.timer);
      call(r.o, "beforeReward", function () {
        if (reward !== r) return;
        call(r.o, "beforeAd");
        e.makeRewardedVisible();
      });
    });
    ads.addEventListener("rewardedSlotGranted", function (e) {
      if (reward && e.slot === reward.slot) reward.granted = true;
    });
    ads.addEventListener("rewardedSlotClosed", function (e) {
      var r = reward;
      if (!r || e.slot !== r.slot) return;
      call(r.o, r.granted ? "adViewed" : "adDismissed");
      call(r.o, "afterAd");
      finishReward(r.granted ? "viewed" : "dismissed");
    });
    ads.addEventListener("gameManualInterstitialSlotReady", function (e) {
      if (e.slot === game) gameReady = e;
    });
    ads.addEventListener("gameManualInterstitialSlotClosed", function (e) {
      if (e.slot !== game) return;
      googletag.destroySlots([game]);
      finishGame("viewed");
      loadGameInterstitial();
    });
    ads.addEventListener("slotRenderEnded", function (e) {
      if (!e.isEmpty) return;
      if (reward && e.slot === reward.slot) return finishReward("noAdPreloaded");
      var box = document.getElementById(e.slot.getSlotElementId());
      if (box && box.hasAttribute("data-gam-unit")) box.parentNode.style.display = "none";
    });
    googletag.enableServices();
    // the standard web interstitial: Ad Manager shows it by itself when a link is followed
    defineOutOfPage(googletag.enums.OutOfPageFormat.INTERSTITIAL, C.gamInterstitialUnit);
    loadGameInterstitial();
  });

  // Request each display unit once, after the page is revealed, so its width is known.
  function showUnit(box, index) {
    var fixed = box.hasAttribute("data-gam-fixed");
    var width = box.parentNode.offsetWidth || Math.min(window.innerWidth, 420);
    var sizes = fixed ? [[300, 250]] : [[728, 90], [468, 60], [336, 280], [300, 250], [320, 100], [320, 50]]
      .filter(function (size) { return size[0] <= width; });
    box.id = "gam-unit-" + index;
    googletag.cmd.push(function () {
      var slot = googletag.defineSlot(path("display", C.gamDisplayUnits[box.getAttribute("data-gam-unit")]), sizes, box.id);
      if (!slot) return;
      slot.addService(googletag.pubads());
      googletag.display(slot);
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    var units = document.querySelectorAll("[data-gam-unit]");
    var started = Date.now();
    (function wait() {
      var visible = Array.prototype.every.call(units, function (u) { return u.parentNode.offsetWidth > 0; });
      if (document.documentElement.classList.contains("app-ready") && visible || Date.now() - started > 4000) {
        units.forEach(showUnit);
      } else {
        setTimeout(wait, 50);
      }
    })();
  });

  if (C.analyticsId || C.googleAdsId) {
    window.dataLayer = window.dataLayer || [];
    window.gtag = function () { window.dataLayer.push(arguments); };
    window.gtag("js", new Date());
    if (C.analyticsId) window.gtag("config", C.analyticsId);
    if (C.googleAdsId) window.gtag("config", C.googleAdsId);
    var s = document.createElement("script");
    s.async = true;
    s.src = "https://www.googletagmanager.com/gtag/js?id=" + (C.analyticsId || C.googleAdsId);
    document.head.appendChild(s);
  }
})();

// ---------------------------------------------------------------- ad and reward rules
// UTM visitor = arrived with utm_campaign=allcountry (remembered for the session).
//   UTM mobile:     rewarded ad 1.2s after load (once), clicks 1-4 rewarded, 5+ interstitial
//   Non-UTM mobile: interstitial on every click
//   PC:             interstitial on every 5th click, with or without UTM
// A "click" is a tap on a button or link. The welcome quiz and watch-ad buttons have their own ads.
(function () {
  var store = window.sessionStorage;
  if (new URLSearchParams(location.search).get("utm_campaign") === "allcountry") store.setItem("bfg_utm", "1");
  var utm = store.getItem("bfg_utm") === "1";
  var mobile = /Android|iPhone|iPad|iPod|Mobi/i.test(navigator.userAgent) ||
    (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);

  // If Google never answers (blocked, offline, not approved), finish the ad break anyway
  // so that a button can never stay stuck on "Loading ad".
  var request = window.adBreak;
  var pending = 0; // ads that are loading or on screen
  window.adBreak = function (o) {
    var started = false, expired = false, done = false;
    function settle() { if (!done) { done = true; pending--; } }
    pending++;
    var timer = setTimeout(function () {
      if (started) return;
      expired = true;
      settle();
      if (o.adBreakDone) o.adBreakDone({ breakStatus: "timeout" });
      else if (o.afterAd) o.afterAd();
    }, 5000);
    var copy = Object.assign({}, o);
    ["beforeAd", "beforeReward", "adBreakDone"].forEach(function (key) {
      copy[key] = function (arg) {
        if (expired) return;
        started = true;
        clearTimeout(timer);
        if (key === "adBreakDone") settle();
        if (o[key]) o[key](arg);
      };
    });
    request(copy);
  };

  function once(fn) {
    var called = false;
    return function (arg) { if (!called) { called = true; fn(arg); } };
  }

  function interstitial(name, done) {
    var finish = once(done);
    try { window.adBreak({ type: "next", name: name, afterAd: finish, adBreakDone: finish }); }
    catch (e) { finish(); }
  }

  // rewarded ad with no popup of its own; done(true) only if it was watched to the end
  function rewarded(name, done) {
    if (pending) return void setTimeout(function () { rewarded(name, done); }, 300);
    var viewed = false, finish = once(done);
    try {
      window.adBreak({
        type: "reward", name: name,
        beforeReward: function (show) { show(); },
        adViewed: function () { viewed = true; },
        adDismissed: function () { viewed = false; },
        adBreakDone: function () { finish(viewed); }
      });
    } catch (e) { finish(false); }
  }

  function post(url, body) {
    var token = document.querySelector('meta[name="csrf-token"]');
    return window.fetch(url, {
      method: "POST", credentials: "same-origin", body: JSON.stringify(body),
      headers: { "Content-Type": "application/json", "X-CSRF-TOKEN": token ? token.content : "",
        "X-Requested-With": "XMLHttpRequest" }
    }).then(function (r) { return r.json(); }).then(function (data) {
      if (!data.success) throw new Error(data.message || "Reward request failed");
      return data;
    });
  }

  // rewarded ad shown directly; coins are added only after it was watched to the end
  function rewardedForCoins(name, done) {
    var urls = window.REWARD_AD_CONFIG || {}, finish = once(done);
    var intent = post(urls.intentUrl || "/reward-ads/intents", { source: "Rewarded Ad Reward", ad_name: name });
    intent.catch(function () {});
    rewarded(name, function (viewed) {
      if (!viewed) return finish();
      setTimeout(finish, 3000); // never hold the visitor on a slow server
      intent.then(function (data) { return post(urls.awardUrl || "/award-coins", { token: data.token }); })
        .then(function (data) {
          var el = document.getElementById("headerCoinBalance");
          if (el) { el.textContent = Number(data.new_balance).toLocaleString(); el.setAttribute("data-amount", data.new_balance); }
          finish();
        }).catch(finish);
    });
  }

  window.BFG_ADS = { utm: utm, mobile: mobile, rewarded: rewarded };

  var CLICKABLE = 'a[href], button, input[type="submit"], input[type="button"], [role="button"], [onclick], [data-bs-toggle], .header-menu-icon';
  var NOT_COUNTED = '#rewardAdConsentModal, #rewardAdStatusModal, #introQuickStart, #introWonCoinsModal, ' +
    '#introWrongAnswerModal, #earnFreeCoinsBtn, #homeEarnFreeCoinsBtn, #quizResultBonusBtn, #watchAdForHintBtn, ' +
    '#quizContinueAdBtn, .btn-close, [data-bs-dismiss]';
  var busy = false;

  function adFor(count) {
    if (!mobile) return count % 5 === 0 ? "interstitial" : "";
    if (utm && count <= 4) return "rewarded";
    return "interstitial";
  }

  window.addEventListener("click", function (e) {
    if (!e.isTrusted || !e.target.closest) return;
    var el = e.target.closest(CLICKABLE);
    if (!el || e.target.closest(NOT_COUNTED)) return;
    function hold() { e.preventDefault(); e.stopImmediatePropagation(); }
    if (busy) return hold();

    if (pending) return; // another ad is loading or showing: no second one, click not counted

    var count = (parseInt(store.getItem("bfg_clicks"), 10) || 0) + 1;
    store.setItem("bfg_clicks", String(count));
    var type = adFor(count);
    // keep Ad Manager's own link interstitial out of clicks that are not interstitial clicks
    if (el.tagName === "A") {
      if (type === "interstitial") el.removeAttribute("data-google-interstitial");
      else el.setAttribute("data-google-interstitial", "false");
    }
    if (!type) return;
    // no on-demand interstitial loaded: let the click through untouched, so that Ad Manager's
    // own interstitial can still appear on a link
    if (type === "interstitial" && !window.BFG_GAM.interstitialReady()) return;

    // show the ad first, then carry out what was clicked
    hold();
    busy = true;
    var resume = function () {
      setTimeout(function () { busy = false; el.click(); }, type === "rewarded" ? 400 : 0);
    };
    if (type === "rewarded") rewardedForCoins("click-reward", resume);
    else interstitial("click-interstitial", resume);
  }, true);

  // UTM visitors see the coin amount on the other watch-ad popups too
  document.addEventListener("DOMContentLoaded", function () {
    if (!utm) return;
    var coins = " (+" + window.SITE_CONFIG.rewardCoins + " coins)";
    ["quizContinueAdBtn", "watchAdForHintBtn"].forEach(function (id) {
      var button = document.getElementById(id);
      if (button) button.appendChild(document.createTextNode(coins));
    });
  });

  if (utm && mobile) {
    window.addEventListener("load", function () {
      setTimeout(function show() {
        if (store.getItem("bfg_load_ad")) return;
        if (busy || pending || document.querySelector(".modal.show")) return void setTimeout(show, 1000);
        store.setItem("bfg_load_ad", "1");
        busy = true;
        rewardedForCoins("pageload-reward", function () { busy = false; });
      }, 1200);
    });
  }
})();
