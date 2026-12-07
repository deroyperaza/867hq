# Who's Taking Who — family board

A phone page for the kids and Sassy: each kid's activities for the next week, and who's taking them. English and Spanish (`?lang=es`).

## How it updates
- Source: the family Google Calendar, which gets every invite Deroy and Jenna share.
- A GitHub Action (`.github/workflows/board.yml`) reads the calendar's secret iCal address every 30 minutes, runs `build.py`, and publishes to GitHub Pages at a private path (repo secret `BOARD_PATH`; local copy in `.slug`, never committed). Robots are blocked and nothing links to it.
- The iCal addresses live only in the repo secret `FAMILY_ICS_URL`: several calendars (family, personal, work) go in it separated by spaces or new lines.

## Other sources
- **Team schedules (Sprocket):** in the Sprocket app, each team's schedule → Calendar → Subscribe → Copy link. Save them in the repo secret `KID_FEEDS`, one `Kid|link` per line. Games that are already on the family calendar show once. A team code in the title wins over the feed's kid (BU15 = Luco, BU13 = Naim), so one family feed can carry both boys.
- **Dinner:** an evening event titled `Dinner (Sassy cooking)`, `Dinner: takeout` or plain `Dinner` fills that night on the **Dinner** filter. Every night without one shows "Who's cooking?" there and counts in its banner; Deroy, Jenna and Sassy also see their own cooking nights in their views. Email finds sit on their own **From email** tab.
- **Vega's pickup:** every school day gets a Vega "School pickup" line (skipped on days with a "no school" / break event). An event like `Vega pickup (Sassy)` fills it in.
- **Train:** Luco's and Naim's practices show "Takes the train" and never ask for a driver; games still do.
- **Grown-ups' evenings:** non-kid events from 5pm show in a Deroy lane (Jenna's if her name is in the title), so everyone can see who's out.
- **Email:** a daily scan of deroy@hyperakt.com (school, Konstella, soccer, dance, Jenna's notes) writes dates that aren't on the calendar to the secret `SUGGESTIONS`. Parents see them on the board with **Add to calendar** (opens Google Calendar pre-filled, with `FAMILY_GUESTS` invited) or **Not needed**. A suggestion drops off once a matching event is on the calendar.

## Who's looking
`?me=sassy` (opens in Spanish), `?me=vega`, `?me=deroy`… Kids see their own things; Sassy and parents see the rides they're on plus open rides; parents also see email finds.

## Calendar conventions (the only maintenance)
- Put the kid's name in the title: "Ballet – Vega", "Naim goalie practice".
- Say who's taking in brackets: "(Sassy taking Vega)", "(Deroy taking her)". Or a description line `Driver: Megan`.
- No driver → the board flags it "Who's taking? / ¿Quién lleva?".
- Activity words also count (ballet, ABT, hip hop, Steps, goalie, piano…); edit `KIDS` in `build.py`.

## Local test
    python3 build.py --raw sample-raw.json --suggestions suggestions.json --today 2026-11-25
