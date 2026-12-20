# Plan 12: the permission email

For Peter to change and send (plan 12, stage A; Q-0024). Nothing is sent by a session.

**To:** info@nwac.us (the address NWAC's terms name for questions about them)
**Cc:** nac@avalanche.org (the National Avalanche Center, which runs the avalanche.org API)
**Subject:** Permission to show West Slopes South danger ratings on a free Mount St. Helens page

Hello,

I run a free page about snow and weather on Mount St. Helens, at https://msh-weather.nodecreek.com. It has no ads, no sign-up and nothing for sale. It already links to your avalanche and mountain weather forecasts. I would like your permission to show a little of the avalanche forecast on the page itself, and I want to ask before fetching anything.

What I would show, for the West Slopes South zone only: the danger rating at each of your three elevation bands for the day the forecast is valid, in the standard colors with the number and name, beside your elevation ranges for the zone; your bottom line, word for word; your name as the source, the zone's name, when the forecast was issued and when it expires; and a clear link to the full forecast on nwac.us. The page also has a 3D model of the mountain, and I would like to tint it by the same three ratings at your elevation ranges.

What I would not do: reword, shorten or summarize your text, by AI or otherwise; show the avalanche problems, discussion, photos or observations; or show a rating after it expires. The moment a forecast expires the page takes it down and shows only the link to you. When you are not issuing daily ratings, the page says so and links to your statement. It says the rating is yours and is for the whole zone, not for Mount St. Helens alone.

How it would work: my server would read the zone's forecast from the avalanche.org API three times a day, shortly after your 6 PM issue, once more that evening in case it was late, and after 7:30 AM to catch an update. Readers' browsers would never call the API.

Three questions. Is this all right with you? If you would rather I show less, such as the ratings and the link without the bottom line, or credit you in a particular way, I will do that instead. Is the forecast product address on api.avalanche.org the right one to read for this, or is there another you would prefer? And may I use the danger scale's official icons beside the ratings?

I may later add a page for Mt. Hood done the same way, from the Mt Hood zone, if that is also acceptable.

The site's code is public at https://github.com/doredesign/msh-weather if it helps to see how anything is handled.

Thank you for the forecasts,

Peter Dore
