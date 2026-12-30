# quizvoro site

A static website. Upload the contents of `site/` to the root of your domain.

Preview locally, from this folder:

    python -m http.server 8357 --directory site

## Flow

`/` (2-question welcome quiz) → `/intro/success` → `/home` → quiz entry → play → result.
Also: games (6), blog (10 posts), sign-up, FAQ, rules, contact, partner and legal pages.

## Ads

Google Ad Manager, network code `23396527670`. The ad unit codes are set in `build/js/site-config.js`.

| Ad unit code | Format | Where |
|---|---|---|
| quizvoro.org_d1 | Display, responsive | Top of home, welcome questions, quiz questions |
| quizvoro.org_d2 | Display, 300x250 | Quiz start, welcome result, quiz result, home |
| quizvoro.org_d3 | Display, responsive | Home quiz list, games, info pages |
| quizvoro.org_inter | Web interstitial and game manual interstitial | Link clicks and click rules |
| quizvoro.org_reward | Rewarded (web) | Claim and watch-ad buttons |

Without access to the game manual interstitial format, "interstitial on every click" cannot be done:
only the standard web interstitial appears. Local previews request Google's sample ad units.

## Needs a real server before launch

Coins, scores, sign-in and forms are not real. `site/js/mock-api.js` keeps coins and scores in the
visitor's browser, and sign-in and forms only say they are not connected.

## Check before publishing

- Legal, About and Contact pages: replace `[Your company name]`, `[Your city]`, and set up the
  `@quizvoro.org` email addresses they list.
- Social links point to `#`.
- Claims such as "20M+ players" came from the original. Change them to what is true for you.
- As on the original, the first answer option is always the correct one.
