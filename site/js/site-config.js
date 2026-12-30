// Display ad unit codes live in build/build.py (AD_UNITS), which writes them into the pages.
window.SITE_CONFIG = {
  gamNetworkCode: "23396527670",                      // Google Ad Manager
  gamDisplayUnits: {                                  // ad position: ad unit code in Ad Manager
    bfg_top: "quizvoro.org_d1",
    bfg_quiz_start: "quizvoro.org_d2",
    bfg_result: "quizvoro.org_d2",
    bfg_quiz_home: "quizvoro.org_d3",
    bfg_content: "quizvoro.org_d3"
  },
  gamRewardedUnit: "quizvoro.org_reward",
  gamInterstitialUnit: "quizvoro.org_inter",
  gamGameInterstitialUnit: "quizvoro.org_inter",
  analyticsId: "",     // "G-XXXXXXXXXX"
  googleAdsId: "",     // "AW-XXXXXXXXXXX"
  rewardCoins: 5       // coins given for a watched rewarded ad
};
