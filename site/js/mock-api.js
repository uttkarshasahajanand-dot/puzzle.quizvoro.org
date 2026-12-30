// Stands in for the server: coins, scores and quiz paging are kept in this browser only.
// Replace these handlers with real endpoints before coins need to be trustworthy.
(function () {
  var realFetch = window.fetch.bind(window);
  var store = window.localStorage;

  function coins() { return parseInt(store.getItem("bfg_coins") || "0", 10); }
  function setCoins(n) {
    store.setItem("bfg_coins", String(n));
    var el = document.getElementById("headerCoinBalance");
    if (el) { el.textContent = n.toLocaleString(); el.setAttribute("data-amount", n); }
    return n;
  }
  function reply(body) {
    return Promise.resolve(new Response(JSON.stringify(body), { headers: { "Content-Type": "application/json" } }));
  }

  var cards;
  var tokens = {}, issued = 0; // one credit for each ad
  function loadMore(url) {
    cards = cards || realFetch("/data/quiz-cards.json").then(function (r) { return r.json(); }).then(function (d) {
      var box = document.createElement("div");
      box.innerHTML = d.html;
      return Array.prototype.slice.call(box.querySelectorAll(".quiz-item"));
    });
    var offset = +url.searchParams.get("offset") || 0;
    var limit = +url.searchParams.get("limit") || 5;
    var cat = url.searchParams.get("category_id");
    return cards.then(function (all) {
      var list = all.filter(function (c) {
        return cat === "all" || !!c.querySelector('[data-category-id="' + cat + '"]');
      });
      // the home script starts counting at 2
      var start = Math.max(0, offset - 2);
      var batch = list.slice(start, start + limit);
      return reply({
        success: true,
        html: batch.map(function (c) { return c.outerHTML; }).join(""),
        has_more: start + limit < list.length,
        next_offset: offset + batch.length
      });
    });
  }

  function submitAnswers(id, body) {
    return realFetch("/storage/quizzes/quiz_" + id + ".json").then(function (r) { return r.json(); }).then(function (quiz) {
      var correct = 0, score = 0;
      quiz.questions.forEach(function (q) {
        var given = body.answers.filter(function (a) { return a.question_id === q.id; })[0];
        if (!given) return;
        var option = q.options.filter(function (o) { return o.id === given.option_id; })[0];
        if (option && option.order === 1) {
          correct++;
          var left = Math.max(0, 1 - (given.time_taken || 0) / (q.time_limit || 30));
          score += Math.round(q.points * (0.5 + 0.5 * left));
        }
      });
      var earned = correct * 5;
      sessionStorage.setItem("bfg_result", JSON.stringify({
        score: score, coins: earned, correct: correct,
        wrong: quiz.questions.length - correct, balance: setCoins(coins() + earned)
      }));
      return reply({ success: true });
    });
  }

  window.fetch = function (input, init) {
    var url = new URL(typeof input === "string" ? input : input.url, location.href);
    var path = url.pathname;
    var body = {};
    try { body = JSON.parse((init && init.body) || "{}"); } catch (e) {}
    var reward = window.SITE_CONFIG.rewardCoins, m;

    if (path === "/home/load-more") return loadMore(url);
    if (path === "/reward-ads/intents") {
      var token = Date.now() + "-" + (++issued);
      tokens[token] = true;
      return reply({ success: true, token: token, amount: reward });
    }
    if (path === "/award-coins") {
      if (!tokens[body.token]) return reply({ success: false, message: "This reward was already added." });
      delete tokens[body.token];
      return reply({ success: true, amount: reward, new_balance: setCoins(coins() + reward) });
    }
    if (path === "/intro/persist-coins") {
      var badge = document.querySelector(".coin-badge-amount");
      if (badge) badge.textContent = +body.amount || 0;
      if (!store.getItem("bfg_welcome")) { store.setItem("bfg_welcome", "1"); setCoins(coins() + (+body.amount || 0)); }
      return reply({ success: true });
    }
    if (path === "/games/start") return reply({ success: true, session_id: Date.now(), new_balance: coins() });
    if (path === "/games/complete") {
      var won = +body.score > 0 ? 10 : 0;
      return reply({ success: true, coins_earned: won, new_balance: setCoins(coins() + won), message: "Saved" });
    }
    if ((m = path.match(/^\/quiz\/(\d+)\/submit-answers$/))) return submitAnswers(m[1], body);
    return realFetch(input, init);
  };

  document.addEventListener("DOMContentLoaded", function () {
    setCoins(coins());

    var result = JSON.parse(sessionStorage.getItem("bfg_result") || "null");
    if (result) document.querySelectorAll("[data-result]").forEach(function (el) {
      el.textContent = result[el.getAttribute("data-result")];
    });

    var tpl = document.getElementById("insufficientTpl");
    if (tpl && /insufficient/.test(location.search)) document.body.appendChild(tpl.content.cloneNode(true));

    function notice(what) { window.alert(what + " is not connected yet."); }

    document.addEventListener("submit", function (e) {
      var form = e.target;
      if (form.hasAttribute("data-entry-fee")) {
        var fee = +form.getAttribute("data-entry-fee");
        e.preventDefault();
        if (coins() < fee) return void (location.href = "/home/?insufficient=1");
        setCoins(coins() - fee);
        sessionStorage.removeItem("bfg_result");
        location.href = form.getAttribute("action");
        return;
      }
      e.preventDefault();
      notice("This form");
    }, true);

    document.querySelectorAll("[data-not-connected]").forEach(function (a) {
      a.addEventListener("click", function (e) { e.preventDefault(); notice(a.getAttribute("data-not-connected")); });
    });
  });
})();
