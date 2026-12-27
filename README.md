# Wisp

Wisp is a Discord Tamagotchi for a music community. The whole server shares one
pet: members feed him by dropping tracks in the track channel and by buying
snacks from the ViiBR Vault, and he grows from an egg to a rockstar as long as
he is fed. If he is neglected he dies. If he lives a full life he grows old
and passes on as a lump of coal. After every ending Wisp's House asks "Do you
want to begin again?", and the next egg comes only when staff press **Begin
again**; after a full life the coal becomes that egg. Members can also talk to
him in Wisp's House.

## The Status post

The Status post in the Studio is the control panel. Its first message is
Myra's Status banner for his stage. Its live card shows the Health and Wellbeing bars, who fed him today and how many tracks,
then a **right now** heading: what he needs, worst first, one line each.

- hungry, with the track drop channel to post in
- lonely, with what fills Wellbeing: chat, play, poke, or a snack or gift
- a mess is waiting, he is having a tantrum, or it is nap time and the
  lights need turning off, each pointing at his House

When there is nothing to do it says `happy`. The last line is his next nap,
such as `next nap 2:00 PM`, or, while he naps, when he wakes, such as
`napping until 2:00 PM`, or, while a poke has him up from a nap, when he
dozes off again, such as `back to sleep 2:00 PM`. All are Discord
timestamps, so each member sees the
time in their own time zone. A line under the card points at `/wisp menu`,
and its one button, **WiSP's House**, links to the House (there is no button
before staff set a House). While no Wisp is here the card carries only
**Begin again** (see below).

## The menu

`/wisp menu` (`cogs/interaction.py`) posts everything a member can do with
Wisp where it is typed: one message of Myra's lines, each with its button on
the row under it. Inside a Studio post only the member sees it, and from the
track drop it goes to the House. Menus and refusals are private; what you do
to him shows in his House:

- **Feed WiSP** opens the snack menu, as `/wisp feed` does.
- **Poke** pokes him, as everywhere else.
- **ViiBR Vault** opens what `/wisp vault` opens.
- **Snack Pack** opens what `/wisp snackpack` opens.
- **Games** opens a games menu with two games, **Rhyme Duel** and
  **Wisp's Craving**. They start exactly as `/wisp play rhyme` and
  `/wisp play craving` do.
- **ViiBeeZ** opens your ViiBeeZ binder, as `/wisp cards` does (see ViiBeeZ).
- **Lunchbox** shows his lunchbox to you alone. `/wisp lunchbox` still posts
  it in the channel.

The buttons have fixed custom ids, so they work after a restart and on menus
and status cards posted long ago.

Menus the buttons open never time out on their own. After the bot restarts, a
press on one opened before the restart says the menu closed when Wisp
restarted (`cogs/menus.py`).

## ViiBeeZ

ViiBeeZ (`cogs/viibeez.py`, the cards in `wisp/viibeez.py`, the pictures in
`ASSETS/viibeez/<key>.jpg`) are trading cards of WiSP's favorite creators and
the server's lore: 119 cards, 17 of them rare and 4 ultra rare (mostly
mashups of two members, `CARD_ULTRA_CHANCE`, 1%). Cards
belong to the member for good, across every life; wisp coins do not.

- **Binder:** the ViiBeeZ button or `/wisp cards` shows your binder only to
  you: how many of the cards you have, your wisp coins, then your rare cards
  and the rest with each copy's number ("Lang x2 ・ #3, #17"). The first time,
  WiSP hands you a free common card.
- **Packs:** Open a pack in the binder costs `CARD_PACK_COST` (30) WC for
  `CARDS_PER_PACK` (4) random cards, each rare with `CARD_RARE_CHANCE` (10%).
  Doubles happen on purpose: they are what you trade. Buying needs what
  buying in the Vault needs. A rare pull is announced in the House with its
  picture.
- **Numbers:** every copy is printed with the next number for its card on the
  server ("Toot #3"), so only WiSP's records say who owns which copy.
- **Showing off:** `/wisp card` posts one of your cards where you are, with
  its picture and number.
- **Trading:** `/wisp trade member give want` offers one of your cards for one
  of theirs, card for card (the lists fill in as you type). The offer is
  posted in the House and pings them; only they can Accept, and either of you
  can Decline. If either card changed hands before it is accepted, the trade
  is called off. Cards are never sold for WC.
- **Appeals:** someone kept out of the game can write an appeal on the card
  site (`cogs/appeals.py`). WiSP picks new ones up every `APPEALS_EVERY` and
  messages them to the person the site names. It is the only direct message he
  sends. He makes his own key for the site (the `site_key` table), and the
  site answers it only once it is approved there.

## Begin again

- Every ending (a death, a cold egg, an old-age farewell) is announced as
  before: the ending post and its picture, the Last Embers with their goodbyes,
  the line naming the game's winner (the top of that life's Leaderboard),
  the badge roles taken back and the Leaderboard refreshed. Then the House posts
  `♪ Do you want to begin again?` with a **Begin again** button. Nobody is
  pinged.
- Only staff (the app owner, Manage Server, or a staff role) can press it;
  anyone else is told privately that only staff can start a new Wisp.
- A press lays the next egg the way the automatic path used to: the next
  version, a coal egg halfway hatched after a full life, the new-egg post with
  its picture and Poke Wisp button, the status card and the House panel. The
  question's button is then disabled. A press that finds Wisp already here,
  from a second staff member or an old question, lays nothing and disables
  that button too.
- Until someone presses it there is no Wisp: the status card says
  `♪ No Wisp right now. Waiting for staff to begin again.`, and
  tracks, snacks, gifts, pokes and duels answer as they do with no living Wisp.
  The waiting status card carries its own Begin again button (and no Feed or
  Poke buttons) under the banner of the stage he ended at, so staff can always begin
  again even if the House question was never posted or was deleted; the
  life loop puts it back if the card is gone. A restart lays nothing and every
  button still works. No favorite song is picked and `!wisp punish` says
  nothing in his voice while he is gone.
- A brand-new server still gets its first egg on the first tick after setup,
  with no button.

## His two meters

The status card shows two meters, Health then Wellbeing, each from 0 to 100
and starting at 50 when he hatches, plus a line while he has Monster Pox or a
cold.
They move in steps: a plus for something done, a minus when a stretch of
counted time passes with nothing done. There is no slow drain. A stretch counts
only time he is alive and not frozen. All the numbers are starting values in
`wisp/rules.py`.

- **Health** is his body (`Life.health` in the code, stored in the old
  `lives.care` column). Each fed track adds Health, inside each member's
  daily track limit (15 meal points), and a mess cleaned up adds 5; snacks do
  not fill it, so coins can never keep him alive instead of music. A track's
  Health follows how many members fed him a track in the last 7 days
  (`track_health`): he holds steady when half of them feed one viibrmusic.com
  track a day, so that track gives his day's Health loss (32) shared among
  half of them, kept between 2 and 20, and a Suno track the same per meal
  point. Meal points, leaderboard points and wisp coins never shift. Snacks
  have their own daily limit (`DAILY_SNACK_CAP`, 15 of the snacks' meal
  sizes), so a snack never stops a track. Every 6 hours with no
  track fed costs 8 (6 as an Old Fogey). While he has Monster Pox, a cold or
  both, that penalty is 1.5 times as big (once, not once each), but it never
  takes Health below 1. Below 30 he is hangry, below 10 he is fading, and at 0
  he dies. Only Health can kill him.
- **Wellbeing** is his heart (`Life.wellbeing`, stored in the old
  `lives.fondness` column). A chat adds 5 (a member's first 3 chats of the UTC
  day), a poke 5 (a member's first 3 pokes of the UTC day; a poke that wakes
  him from a nap adds nothing), a rhyme duel that counts as play 10 (at most 5
  a day per member), a snack 8 and a gift bought 8 (kept or not). An unscolded
  tantrum costs 15 and lights left on at a nap cost 10. Every 6 hours with no
  credited chat, poke, duel, snack, gift or cleanup costs 10. Below 30 he is
  lonely and pissed off about it in what he says and posts once in the House
  with his stage's crying gif (see Mood gifs). Hangry beats lonely beats happy
  for his mood (and his pre-written lines), but his AI voice is told about both
  when he is hangry and lonely at once, and Wellbeing never hurts him: no
  death, no growth penalty. Wellbeing at 80 or more for four days is
  what makes an Adult a Rockstar.

He used to have a third meter, Mood; it folded into Wellbeing on 2026-11-06.
Its `mood_meter` and `mood_stretch` columns stay in the table, unread, and a
living Wisp's Rockstar streak started over once then (a one-time data fix,
recorded in the `data_fixes` table).

Only credited actions end a stretch: a fed track ends Health's, and a chat,
poke, duel, snack or gift that earned its plus, or a cleanup (whose plus goes
to Health), ends Wellbeing's. A member's first poke or mention of the UTC day
also earns 1 Vault point. Only members who can feed Wisp and are not banned earn
pluses and points, though anyone can still poke and chat. A chat counts toward
Wisp learning a member's name, but not toward bond, growth, caretakers, the
"fed by" line or the stage-up keepsake.

## His chores

Each chore is a post in Wisp's House with its button; the nap post has
**Poke Wisp** too. When staff set a helper
role (`!wisp helperrole @role`), the mess, tantrum and lights off posts start
with that role and ping it, and nobody else; with none set, or during a staff
test life, they ping nobody. No other House post ever pings it. The
first member who can feed him to press it earns Vault points (2 for each chore),
the post is edited to say who did it, and the button goes. A press after that is
told it is already done. Chore timers count only unfrozen time, nothing happens
while he is an egg, and the buttons keep working after a restart.

- **Messes** come a random 30 to 90 minutes after a fed track, one at a time
  and at least 6 hours apart. The mess grows up with him, and each stage has its
  own button label (`MESSES` in `wisp/rules.py`): poop for Baby and Child
  (Clean up), a zit breakout for a Teen (Hand him face wash), takeout boxes and
  dirty dishes for an Adult (Take out the trash), the green room he trashed after
  a show for a Rockstar (Clean the green room) and dentures that need a soak for
  an Old Fogey (Soak his teeth). A cleanup earns 2 points and adds 5 Health.
  Left for 6 hours, the mess gives him a cold and its post is edited to say so.
- **A cold** (`sniffles` in the code, so it is never mistaken for Monster Pox)
  lasts 48 hours, makes the Health penalty 1.5 times as big (never below 1
  Health), makes his voice stuffy and shows on the status card. It never kills
  him and cannot start while he has Monster Pox. **Medicine** in the Vault
  (10 WC, shown only while he has a cold) cures it at once: the first buyer
  gets 3 points and he posts a thank-you with the bottle.
- **Tantrums** come about once a day while he is awake, never during a nap or
  in the 4 hours before one. With 4 h 30 min naps that leaves about 25
  minutes twice a day (just after the 1pm and 10pm naps end). If a day ever
  has no such time, the quiet time before a nap halves until some appears,
  down to none. Scold him within 4 hours for 2 points; if nobody does he
  loses 15 Wellbeing and is spoiled (extra bratty) for the rest of the UTC
  day.
- **Naps** are at 7am, 1pm and 10pm Pacific, 4 h 30 min each; they follow the
  Pacific clock through daylight saving (so they move by an hour in UTC), and
  everything else stays on UTC. Members see nap times, and when the daily
  limits reset, as timestamps in their own time zone. Turn the lights off
  within 4 hours for 2 points; otherwise he loses 10 Wellbeing and is cranky
  for an hour after the nap. While he sleeps he answers only with sleepy
  noises. A poke wakes him for 30 minutes (`WOKEN_FOR`), cranky for an hour,
  with no Wellbeing plus: he talks, chimes in and plays as usual, then dozes
  off again for what is left of the nap. The nap keeps counting down while
  he is up, so if less than 30 minutes were left he just stays up. Poking
  him while he is up is an ordinary poke and does not keep him up longer.
  The lights keep their own window, and turning them off while he is up
  still counts (`woken_left` on the life). A Rhyme
  Duel is refused with `♪ Wisp is napping until 2:00 PM. Poke him awake
  first.` Snacks, gifts and medicine still work, and he answers them with
  sleepy lines. A nap whose start falls while he is frozen or the bot is down
  is skipped without a penalty.

**Monster Pox**, his childhood sickness (`is_sick` and the `SICK_*` rules in
the code), comes once per life, at a random time between day 1 and day 5,
and only while he is a Baby or Child. A Teen never catches it, so a Wisp who
skipped those days (a staff stage jump) never has it. He is spotty, itchy and
feverish. It lasts up to 48 hours (it carries on if he grows a stage), and each
meal point fed while he has it takes 15 minutes off (`POX_HEALED_PER_MEAL_POINT`),
so the more he is fed the sooner he is better. While he has it the status
card's Right now block says so, in place of the hungry line. While sick the
Health penalty is 1.5 times as big, but Health never drops below 1, so he
cannot die of it; he can still be hangry and fading. Only Monster Pox (not a
cold) raises each member's daily track limit from 15 to 30 meal points, room
for about three extra songs; the snack limit stays at 15. He posts once when he catches it
(with his sick picture) and once when he is better, and the Poke Wisp panel
shows his sick picture meanwhile.

While he has Monster Pox or a cold, anyone who talks to him or pokes him gets a
reply that says plainly what he has and how many hours are left, and that
the Wisp FAQ answers questions about his sickness. With chance
`SICK_TALK_PICTURE_CHANCE` (0.35) the reply carries a picture: his sick
picture or `sneeze.gif` for Monster Pox, `wispsick.gif` or `sneeze.gif` for a
cold. Otherwise it has no picture (never a mood gif while he is sick). Monster
Pox wins when he has both. If Discord refuses the picture, the words are sent
without it.

## Mood gifs

Myra's transparent gifs of each stage showing a feeling live in
`ASSETS/wispmoods/gifs/`, named `<stage><mood>.gif` with the stage run
together (`baby`, `child`, `teen`, `adult`, `rockstar`, `oldfogey`) and the
mood one of `angry`, `annoyed`, `lol`, `cry`. A numbered copy
(`teenlol2.gif`) is one more option, picked at random; a new file is used as
soon as it is on disk, and a missing one never breaks a post
(`mood_image` in `cogs/assets.py`). The source videos (`ASSETS/wispmoods/*.mp4`
and `mp4s/`) are not committed.

- **Lonely post:** the crying gif. Child has none yet, so he shows
  `grumpy.gif` (`LONELY_PICTURES` holds only the stages without a crying gif)
  until `childcry.gif` is added.
- **Hungry post:** the annoyed gif. **Fading post:** the angry gif.
- **Tantrum post:** the angry gif. With it missing he shows his stage's old
  tantrum picture (`TANTRUM_PICTURES`, see Assets), else words and button.
- **A poke that wakes him** (from a nap, or a quiet House): the annoyed gif,
  else the nap picture while he is young enough to have one.
- **Answers to mentions and pokes:** while he is sick, a sick picture with
  chance `SICK_TALK_PICTURE_CHANCE` (0.35) and otherwise none. Otherwise, with
  chance `MOOD_TALK_PICTURE_CHANCE` (0.35), he shows the gif of what he feels:
  angry while starving or throwing a tantrum, else annoyed while cranky or
  with an open mess, else crying while lonely, else lol when his answer laughs
  (lol, lmao, haha, hehe, `*giggles*`). The egg never shows one. The canned
  lines used when the AI is down follow the same rule.

## Meter drop posts, receipts and reasons

- **Meter drops.** When a stretch with nothing done runs out and a meter
  loses points, Wisp posts once in his House, whatever the number of meters:
  `♪ Wisp's meters dropped`, then a line for each, such as
  `・Health -8 (now 42): nobody fed him a track for 6 hours.` It says what
  to do about it, links the track drop and carries the buttons that fill
  those meters (Feed WiSP, Poke Wisp, Games). The number is
  what was really lost (never below Health 1 while he is sick). Nobody is
  pinged. A drop that kills him posts only the death.
- **Receipts.** What you do to him says what it did where everyone can see:
  on his House post for a snack (`Wellbeing +8 (now 66)`), a gift (that, and
  the bond if he kept it), a counted poke (and how many pokes are left today)
  and a chore (its wisp coins, and Health for a cleanup), and in your room
  for a Rhyme Duel (Wellbeing, the Vault point and games left today) or a
  Wisp's Craving (Wellbeing, bond and wisp coins).
- **Reasons.** When you press a button or use a command and it cannot work,
  you are told the exact reason in a private message: banned, no feeding role
  (naming the server's feeding roles), the board not opened with `/wisp board`,
  no living Wisp, frozen, daily limit, not enough wisp coins (with the price
  and your balance), or already done. A duel or poke that did not count says
  why. While he is frozen, snacks, gifts, medicine, pokes, duels and chores
  are refused; tracks, badge buys and magazine buys still work.
- **Tracks.** A track that feeds him gets his `wisp_happy` reaction. One
  that does not feed him gets no reaction and no post anywhere, so a busy
  track drop never floods his House: no feeding role, board not opened, banned,
  no living Wisp, daily limit, link already fed, a share link for no song, or
  staff set that kind of track to 0 meal points. Wisp still never posts in the
  track drop.

## Setup

1. Install Python 3.13 and create a virtual environment:

   ```
   py -3.13 -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   ```

   For tests and the quality tools, also run
   `.venv\Scripts\python -m pip install -r requirements-dev.txt`.

2. Create a `.env` file next to `app.py` with these keys (values stay in `.env`
   and are never committed):

   - `DISCORD_BOT_TOKEN`
   - `MYSQL_HOST`
   - `MYSQL_PORT`
   - `MYSQL_USER`
   - `MYSQL_PASSWORD`
   - `MYSQL_DATABASE`
   - `WISP_TABLE_PREFIX` (optional, defaults to `wisp_`)
   - Optional, for his talking, sight and drawings: `GOOGLE_API_KEY`,
     `GOOGLE_CHAT_MODEL`, `GOOGLE_FALLBACK_MODEL`, `GOOGLE_VISION_MODEL`,
     `GOOGLE_EMBEDDING_MODEL`,
     `GROQ_API_KEY`, `GROQ_MODEL`, `OPENROUTER_API_KEY`, `OPENROUTER_MODEL`,
     `ELECTRONHUB_API_KEY`, `ELECTRONHUB_MODEL`,
     `NVIDIA_API_KEY` (optional `NVIDIA_MODEL`), `SAMBANOVA_API_KEY` (optional
     `SAMBANOVA_MODELS`), and the extra free models `GROQ_EXTRA_MODELS` and
     `GOOGLE_EXTRA_MODELS` (comma lists with built-in defaults; `none` turns
     one off). Every free provider is tried before ElectronHub, and one
     without a key is skipped. Cloudflare is kept for drawings only.
     and `CF_IMAGE_WORKER_URL` (the picture worker, whose source is
     `tools/cloudflare_wispimages_worker.js`; it has no sign-in, so keep its
     address in `.env` only)

3. Tables are created on startup.

## Running

```
.venv\Scripts\python app.py
```

## Discord setup checklist

- Developer Portal, Bot tab: turn on the Message Content intent.
- Developer Portal, Installation: User Install off. Public Bot off.
- Bot permissions: Send Messages, Send Messages in Threads, Create Public
  Threads, Create Private Threads (each member's room off his House), Manage
  Threads, Pin Messages, Read Message History, Attach Files
  (event art, eating GIFs, Studio thumbnails, the status card's
  picture, the FAQ pictures) and Embed Links (the "no u" GIF, track previews).
  Manage Threads also lets Wisp post in the Wisp FAQ thread he locks.
  Manage Messages, to delete chat typed in the Status and Leaderboard posts.
  Mention @everyone in the general chat, for the new-stage posts.
  Manage Channels, to show Wisp's Studio forum as a gallery; without it
  every setup posts an error.
  Add Reactions, to react on a track post that fed him.
  Manage Roles, to make the badge roles and give and take them, and to give
  the helper role; Wisp's own role must sit above the badge roles and the
  helper role.
- Upload the app emojis listed under Assets.
- In the server, run `!wisp setup #house #studio #tracks #general`, then
  `!wisp roles add @role` for each role allowed to feed Wisp.

## Commands

Members use `/wisp` slash commands. Staff type `!wisp <command>` text
commands, so they never dig through slash menus. Staff are Wisp's app owner
(in every server), members with Manage Server, and members holding one of the
server's staff roles. Anyone else is ignored without a word. Bare `!wisp` is
kept free for the help menu.

The moody phrases are managed only with `/wispadmin moody` (see Moody
phrases). Setup and the FAQ rebuild also work as slash commands,
`/wispadmin setup` and `/wispadmin faq`. They do exactly what `!wisp setup` and `!wisp faq` do, but
answer privately. Discord shows them to members with Manage Server; a server
admin can show them to a staff role under Server Settings, Integrations. Anyone
who is not staff gets a private "That command is for staff."

Staff commands answer publicly in the channel they were used in; from the
track drop the answer goes to Wisp's House. Wrong arguments get one usage
line, an unknown command gets the list of commands, and a failure is posted
where the command was used.

- `!wisp setup #house #studio #tracks [#general]` (or `/wispadmin setup`) sets
  Wisp's House, the Studio forum, the track drop channel and, optionally, the
  server's general chat (mentions, ids or names). When he hatches or reaches a
  new stage, he posts his stage picture in general chat with "@everyone" and
  "# Wisp just became a teen today! Go give him a birthday poke!", pinging
  everyone (he needs Mention @everyone there); leaving `#general` out
  turns that off. Setup also creates the Studio threads that are missing (see
  Wisp's Studio). It also pins one panel in the House: "♪ Take care of Wisp"
  with the Feed WiSP, Poke Wisp, ViiBR Vault and Games buttons. The panel shows Wisp's current picture (the egg,
  the coal egg or his stage), and the life loop swaps it when the picture
  changes. A rerun leaves a panel that still exists alone, pins it again or
  gives back its button if needed, and posts a new one if it was deleted.
- `!wisp roles add @role [@role...]`, `!wisp roles remove @role [@role...]`
  (several roles at once, such as every Mee6 level reward from Level 5 up)
  and `!wisp roles list`
  choose which roles can feed Wisp. Adding or removing one brings the rules
  post at the end of the Wisp FAQ up to date, and a refusal for a missing role
  names the server's feeding roles (up to two, then "or N more").
- `!wisp helperrole @role` sets the helper role, pinged by the mess, tantrum
  and lights off posts (see His chores), and gives it at once to every member
  who opened `/wisp board`, is still in the server and has not turned help
  pings off; the answer says how many got it. A failure to give it is posted
  where the command was used as `Error in giving the helper role: ...`, and a
  Forbidden stops the rest (Wisp needs Manage Roles and his own role above the
  helper role). @everyone is refused. `!wisp helperrole off` clears it, so the
  posts ping nobody; members keep the role. `!wisp setup` names the helper
  role, or says none is set or that it was deleted. A role ping only notifies
  anyone when the role has "Allow anyone to @mention this role" on or Wisp has
  Mention Everyone in his House, so both commands warn when neither is true.
- `!wisp staff add @role`, `!wisp staff remove @role`, `!wisp staff list`
  choose which roles are Wisp staff. The owner or a Manage Server member adds
  the first one.
- `!wisp food <viibr> <suno>` sets how many meal points a viibrmusic.com
  track and a Suno track feed Wisp (0 to 50 each; leaderboard points match),
  and updates the quick rules post at the end of the Wisp FAQ. Until staff
  set them, the starting values in `wisp/rules.py` apply. The rules post is
  also brought up to date on each server's first tick after a restart, so a
  new release's rules show without a command.
- `!wisp polls #channel` sets the polls channel: a member's first vote in
  each poll there pays 2 WC (`POLL_VOTE_POINTS`), counted on the Leaderboard,
  for members who can feed him. Nothing is posted. `!wisp polls off` stops it.
- `!wisp faq` (or `/wispadmin faq`) rebuilds the Wisp FAQ in place: it deletes
  Wisp's own FAQ pictures (one per question, or one per section from before)
  and rules post, posts them fresh and updates the table of contents. Run it
  after the FAQ pictures change in a new release.
- `!wisp freeze` and `!wisp unfreeze` pause and resume his meters, chores and
  age. Tracks still feed him while he is frozen.
- `!wisp begin` does what the Begin again button does, for when no button
  can be pressed: it lays the next egg after an ending, or answers
  `♪ Wisp is already here.`
- `!wisp testlife` plays one whole life on the server's real Wisp, one step
  after another, through the real code, so every post, picture, button and
  meter change is the real one. Before each step Wisp posts in his House
  `♪ Test life, step N of 17: <what happens>`. The steps: a new egg is laid; it
  is fed until it hatches; Monster Pox, caught and got over; a mess with its
  button; a second mess left too long, so he catches a cold; medicine cures it;
  a tantrum with Scold; a nap with Lights off; his meters drop; he gets lonely;
  Child, Teen and Adult, each with its keepsake; a drawing for you; Rockstar,
  with the Guitar Pick and the magazines on the shelf; Old Fogey, with the Time
  Piece; his farewell and Last Ember, then Begin again.
  - A button step waits, with no time limit, until the staff member who
    started the run presses the button. Anyone else who presses it is told
    privately `♪ This button is for <name>'s test run.` and nothing happens.
    Every other step holds 8 seconds so its posts can be read.
  - It is real: you get the feed, the points, the keepsakes and the drawing,
    and the life joins the history. The feed is lifted past the daily track
    limit and the medicine is free, for the test only. General chat is not
    told: his hatching and new stages are announced in his House only.
  - Without `CF_IMAGE_WORKER_URL` the drawing step fails with
    `Wisp made no drawing: the picture worker address (CF_IMAGE_WORKER_URL)
    is not set.`
  - While it runs, Wisp's own five-minute tick leaves the server alone, so
    nothing runs out or drains behind the test's back.
  - A step that fails, for any reason, posts
    `Error in test life step N: <Type>: <message>` and the run goes on. It
    ends with, for example, `♪ Test life done: 17 steps passed, 0 failed.` or
    `♪ Test life done: 16 steps passed, 1 failed (step 14).` (or
    `(steps 3, 5)` for more than one).
  - One run per server at a time; a second gets
    `♪ A test life is already running.` It will not start while Wisp is frozen,
    and freezing him during a run ends it before the next step. A freeze during
    a button wait keeps the step waiting, and the press is refused with the
    frozen reason until he is unfrozen.
  - It is refused before anything is asked or changed when you can't feed Wisp
    (`♪ You can't run a test life: <why>`, such as no feeding role), or when
    the server has no House or Status post
    (`♪ You can't run a test life: Wisp's House is not set. Run !wisp setup
    first.`).
  - During a run, `!wisp begin` from anyone but you is refused with
    `♪ A test life is running, so only <name> can begin again.`
- `!wisp testlife starve` plays the egg and the hatching, then lets his Health
  run out (he dies), then waits for your Begin again.
- `!wisp testlife confirm`: when the server has a living Wisp past the egg,
  `!wisp testlife` (or `starve`) first asks
  `♪ This ends the current Wisp (vN). Type !wisp testlife confirm to go on.`
  and does nothing else. Confirm ends him (he dies, with no Last Ember) and runs
  the test that was asked for. An egg, an ended life or no life needs no
  confirm. A confirm that is refused (say, he was frozen meanwhile) can be typed
  again; a restart forgets what was asked.
- `!wisp testlife stop` ends a run after its current step, or at once while it
  waits for a button. The summary still posts, the life is left as it is and
  the tick picks the server up again.
- `!wisp punish @member <reason>` bans a member from Wisp, on a rising ladder
  of offenses. The reason is the rest of the line, and the answer, reason
  included, is public.
- `!wisp block @member <reason>` bans a member from Wisp for good at once,
  skipping the ladder, for jailbreaking him or using him to cause harm.
- `!wisp unban @member` lifts a member's ban.
- `!wisp strip @member <points>` takes leaderboard points from a member.
- `!wisp resetname @member` makes Wisp forget a member's name.
- `!wisp say [#channel] <words...>` makes Wisp post the words and any
  pictures attached to the command, in that channel or thread (or where it was
  used), then deletes the command. Member mentions ping; nothing else does.
  Name a forum and he starts a new post there: the first line is its title,
  the rest is the post. A forum that requires a tag gets its first one.
- `!wisp song <link> <words...>` makes Wisp post the words and, underneath,
  the link (http or https) in the Jam Space thread, exactly as typed: no
  prefix, flair or AI line, no pings, and the link's player still shows.
  Staff's command message is deleted afterwards (a failed delete is
  ignored). A missing or bad link or missing words get the usage line; a
  Jam Space that cannot be reached is reported where the command was used
  and nothing is posted.

Member commands:

- `/wisp board` shows the leaderboard and Wisp's past versions, privately,
  with the shop and Snack Pack buttons. Open it once to join in. With a helper
  role set, opening it gives you that role right away, and the buttons end
  with **Stop help pings** (or **Get help pings** when you don't have it),
  which takes the role off or gives it back, says so privately and relabels
  itself to match. Once you
  stop them, Wisp never gives the role back on his own; pressing Get help
  pings does. A role Wisp cannot give is only logged, and the board still
  shows.
- `/wisp vault` (also the **ViiBR Vault** button) is the shop, where you spend
  wisp coins (WC, the points you can spend). It is one private Components V2
  message that turns its pages in place. The front page says what Wisp wants
  right now and has a button for each section, and each section has a **Back
  to the Vault** button:
  - **Snack Bar**: the snacks, and medicine while he has a cold. Picking the
    free Sine Wave feeds it to Wisp right away; the others go into your Snack
    Pack.
  - **Merch Table**: badges, and his magazine covers while he is a Rockstar.
  - **This Stage**: the gifts for the stage he is at, and TV Shows.
- `/wisp gift` opens This Stage directly. Each stage has one collection
  (`GIFT_COLLECTIONS` in `wisp/rules.py`): Alien Dolls for the Baby,
  Tamagotchis for the Child, Games for the Teen, Books for the Adult and
  Pastimes for the Old Fogey. A Rockstar has none, since he has his covers.
  TV Shows are sold at every stage, one episode per stage. He might not like
  a gift, and he keeps at most 2 a day (`GIFTS_KEPT_PER_DAY`); anyone can
  give as many as they like.
- `/wisp snackpack` (also the **Snack Pack** button) shows your Snack Pack:
  your saved snacks, keepsakes like a Last Ember, every badge you ever wore,
  any magazine covers you bought and how many drawings Wisp has made you, with
  a button to shop the Vault.
- `/wisp feed` (also the **Feed WiSP** button) opens your snack menu: pick
  a snack from your Snack Pack, or the free Sine Wave, to feed Wisp.

Magazines: while the living Wisp is a Rockstar, the Merch Table has a Magazines
part selling two covers, the VIIBRATIONS cover and the Music & Science
cover, at 100 wisp coins each (`MAGAZINE_COST` and `MAGAZINES` in
`wisp/rules.py`), with its own menu under it. Each can be bought once per
member per Wisp life, recorded in the `magazines` table. The buyer gets the
cover's picture in a private message and keeps the cover in their Snack Pack
forever (`Wisp v3's VIIBRATIONS cover`). At any other stage, or once he is
Old Fogey, it is gone, and a menu left open from before answers
`♪ The magazines are gone from the shelf.`

Badges: the Vault sells four badge roles (Pickle Diplomat at 25 points,
Flame Keeper at 100, Team ViiBR at 175, Bandmate at 250; Bandmate only for
members at the Bandmate bond tier). Each raises your
bond, outside the daily cap, and shows by your name for the current Wisp
only: when his life ends the roles come off, and the next Wisp sells them
again. `!wisp setup` makes the roles, with `ASSETS/badges/<key>.png` as
the role icon when it exists and the server can show role icons. Setup
also renames a badge role whose name is not its badge's, and deletes the
roles Wisp made for badges no longer sold. A badge bought before it was
retired stays in the buyer's Snack Pack. If Discord will not give the role,
the purchase is undone and the points come back.
- `/wisp lunchbox` (the **Lunchbox** button shows it to you alone) shows
  Wisp's lunchbox, **WiSP'S FAVORITES**, in Myra's layout
  (`DOCS/specs/2026-11-23-wisps-favorites-layout.md`): his top songs (his
  favorite of each day, picked at random from that UTC day's viibrmusic.com
  tracks, newest three shown, as `01 · NOV 13 — @member` over the song's
  name and a `♫ listen here` link), his favorite snacks (the one he picked
  when he hatched, then the one he ate most this life if it differs), the
  expression he uses most with its name in code, and the gifts this life
  kept as their emojis on one line, trimmed to fit. Every heading spells him
  `WiSP`. Its emojis (`headerbarright`, `headerbar`, `headerbarleft`,
  `wisp_waveform`, `boing_bass`, `portable_speaker`, `wisp_play`,
  `wisp_pause`, `wisp_stop`, `mic2`) are Wisp's app emojis, and any not
  uploaded is left out. It is one Components V2 message of text, with no
  header picture. When he keeps a favorite he reads the song's name from the
  JSON-LD of its viibrmusic.com page (a share link at the song it redirects
  to) and keeps it; the Mealtime post names it. A page that cannot be read
  is tried again the next time the lunchbox shows that song; one with no
  name leaves the song unnamed. It is posted publicly
  where it was asked for, pinging nobody; asked for in the track drop,
  it is posted in Wisp's House instead (or shown only to the member when there
  is no House). Anyone can look, banned members included.
- `/wisp play rhyme` (also Games, then **Rhyme Duel**, in
  `/wisp menu`) starts a Rhyme Duel with Wisp in your storage locker. A duel that counts as play
  (a scored rhyme, a member who can feed Wisp, at most 5 a day) fills his
  Wellbeing and pays 1 Vault point. `/wisp play rhyme language:` (English,
  Español or Français) saves that language and starts a duel in it (see
  Rhyme Duel languages below).
- `/wisp play craving` (also Games, then **Wisp's Craving**) starts today's
  Wisp's Craving in your storage locker (see below).

## Limits

Wisp's AI runs on free tiers, so a day's answers are shared by the whole
server (`wisp/limits.py`, numbers in `wisp/rules.py`). Staff are never limited.

| `!wisp limits` name | Default | What it caps |
|---|---|---|
| `member-day` | 35 | AI answers one member gets a UTC day |
| `server-day` | 350 | AI answers the whole server gets a UTC day |
| `server-minute` | 20 | AI answers the whole server gets a minute |
| `member-minute` | 6 | AI answers one member gets a minute |
| `chat-chars` | 600 | characters of a message his AI reads |
| `game-gap` | 30 | seconds between one member's Rhyme Duel starts |

Mentions, pokes and chime-ins all count. Past a daily cap he says once that
he's talked out for today; past a minute cap he says slow down at most once a
minute; otherwise he says nothing. A poke past a cap still counts, without his
AI reaction. Pokes and chime-ins ask Gemini Flash-Lite first. Pressing the
same button again within 1.5 seconds, or more than 8 buttons in 10 seconds,
does nothing but a rare private "Easy there!". `!wisp limits` shows the limits
and today's use; `!wisp limits set <name> <number>` and
`!wisp limits reset <name|all>` change them. Counts start over at midnight UTC
and when Wisp restarts.

## Storage lockers (rooms)

Each member gets one private thread off Wisp's House, their storage locker
(a "room" in the code), made the first time they run `/wisp board`.
`/wispadmin setup` (or `!wisp setup`) makes one for every member who has run
`/wisp board` and has none, once the House permissions below are in place,
skipping members who left the server; its answer says how many it made. It is named
`<name>'s Storage Locker` for the name Wisp knows them by, and renamed when
he learns a new one. A room from before storage lockers (`♪ <name>'s room`)
is renamed the next time Wisp opens it; a failed rename is reported and the
game goes on. Only the member, Wisp
and staff who can manage threads see it. Every game happens there, one at a
time: starting a duel or a Craving while one is running is refused. The room
is reused forever; one that was deleted, or sits under an old House, is made
again on next use, and an archived one is reopened. Someone who has not run
`/wisp board` never gets a room, and games tell them to open it first.

Opening your Snack Pack anywhere (`/wisp snackpack` or a Snack Pack button)
also posts it in your room and pins it, deleting the last one. So each open
adds a new message and a pin notice to the room (see the build notes in
`DOCS/specs/2026-11-23-rooms-and-wisps-craving-design.md`). When a room
cannot be made, the error is posted and the room is tried again next time.

## Rhyme Duel languages

A Rhyme Duel can be played in English, Español or Français. The first time a
member starts one (`players.rhyme_language` is still NULL), Wisp posts a
picker in their storage locker with three buttons, English, Español and Français, and
the private reply points there. Posting it does not hold the storage locker. Until they
pick, every start posts the picker again; nothing is guessed. Pressing a
button runs the same start as `/wisp play rhyme language:`: every refusal is
checked again, and only then is the language saved (by Discord ID) and the
picker edited to a one-line note with no buttons, before the duel starts.
Only the member can press their own buttons. After that, `/wisp play rhyme`
and the Play menu use the saved language, and `language:` changes it.

In the chosen language Wisp checks the rhymes, picks his opener and answers,
says his start and stuck lines, and gives the verdicts and the score line.
The receipt, the private replies and the refusals stay English, since their
reasons are shared with feeding and the Craving. Scoring is the same in every
language (perfect 2, slant 1), and there is one best score per member across
all three.

- **English** uses the CMU dictionary, and for the words it lacks (about
  35,000, such as `lollygag`) WikiPron's English (US) list in
  `wisp/data/wikipron_en.txt`, its IPA mapped to CMU's phones. WikiPron has no
  stress marks, so the stress goes on the last full vowel (not a schwa, a lax
  `ɪ`/`ʊ` or a final `i`; with none, the first lax vowel). Its British-style
  vowels join the way CMU writes them: `ə ʊ` is OW (`accoast` rhymes with
  `coast`), and the NEAR, SQUARE and CURE diphthongs are IH R, EH R and UH R
  (`wayfare` and `chair`), except a two-syllable `-ia`, `-ial` or `-ual`. A
  word CMU knows is read exactly as before. Curly quotes and edge punctuation such as `«hat»` or
  `hat !` are stripped.
- **Spanish** (`wisp/rhymes_es.py`) reads stress and sound from spelling,
  for every known word.
  Perfect is rima consonante (`canción`/`corazón`), slant is rima asonante
  (`casa`/`cama`). Homophones (`casa`/`caza`) are not rhymes.
- **French** (`wisp/rhymes_fr.py`) reads phones from spelling, with a table
  of exceptions and elision (`l'été` reads `été`). Perfect is rime suffisante
  or better (`parler`/`aller`), slant is rime pauvre or assonance
  (`chanter`/`parler`). A word in Lexique 3.83 (`wisp/data/lexique_fr.txt`)
  is heard as Lexique says, so `compte` rhymes with `raconte`; any other
  known word is read by the rules. Whether a final `-ent` is silent comes
  from `wisp/data/silent_ent_fr.txt`.
- **Known words.** Spanish accepts the words in
  `wisp/data/known_words_es.txt` and WikiPron's Latin American Spanish list
  (`wisp/data/wikipron_es.txt`, about 147,000 words in all); French accepts
  `wisp/data/known_words_fr.txt` and every Lexique word form (about 129,000).
  Made-up words (`xuego`, `blorp'été`) are still rejected, as CMU and WikiPron
  do for English. A real word in none of them (`goûtu`, `curr`) is still
  unknown. Wisp's own words still come only from the common word lists.
- **No accents needed.** `wisp/data/accents_<es|fr>.txt` maps an unaccented
  spelling to its accented forms, so `cancion` reads as `canción` and
  `garcon` as `garçon`. `corazon` after `corazón` counts as already used.
- **Openers** in Spanish and French need 8 perfect rhymes
  (`RHYME_OPENER_RHYMES`), at least `RHYME_OPENER_MIN_LETTERS` letters, and
  must not be among the first `RHYME_OPENER_SKIP_TOP` words of
  `common_words_<es|fr>.txt`.

The word lists are built offline with the dev-only `wordfreq` package and
committed; the bot reads only `wisp/data/`, each file the first time a duel
needs it. The pronunciation files come from raw downloads put in the
gitignored `tools/raw/` (`lexique/Lexique383.tsv`,
`wikipron/eng_latn_us_broad.tsv`, `wikipron/spa_latn_la_broad.tsv`; the
sources are in `tools/build_pronunciations.py`). Rebuild a language from the
repo root with `python -m tools.build_pronunciations <en|es|fr>`, then
`python -m tools.build_common_words <en|es|fr>` (its accent map reaches the
new words). It prints what it keeps for review; the English rebuild must
leave `common_words.txt` byte-identical.

Credits: the French pronunciations are from Lexique 3.83 (New, Pallier et
al.), the English and Spanish extras from WikiPron (Wiktionary data), both
CC BY-SA 4.0, and English from the CMU Pronouncing Dictionary. Details and
licenses are in `wisp/data/CREDITS.md`.

## Wisp's Craving

Once a day (UTC), Wisp craves one of the snacks you can buy, never the free
Sine Wave. He posts a hint and a menu of those snacks in your room. You get
3 guesses (`CRAVING_GUESSES`); each wrong one leaves the menu and gets a
"nope" and a clearer hint. A right guess wins: the snack goes into your Snack
Pack free, and when you feed it to him he knows it is the one you won for
him. Three misses, or 5 minutes without a guess (`CRAVING_TIMEOUT`), lose,
and he says what it was. The snack and the guesses used are stored when the
round starts, so starting again (or a bot restart) picks up the same round.
Win or lose, a finished round raises his Wellbeing and bond like a counted
duel and pays its wisp coins, sharing the daily bond cap. He notes what he
craved and whether you guessed it, and, if you lost and then buy that snack
yourself the same UTC day, that you bought it anyway. The first time you feed
him that snack the same UTC day you bought it, he says it is the one he was
craving and you got it for him anyway (`cravings.fed_at` keeps it to once); a
won one of that snack is eaten first and keeps its own line. The same refusals as
the duel apply: banned, not joined, no living Wisp, frozen, napping, or no
feeding role.

## Moody phrases

An Easter egg: name the song Wisp just grumbled. Staff write the content with
`/wispadmin moody` (private answers, staff only, each server its own):

- `/wispadmin moody add stage phrase artist song year` saves a song line for
  Child, Teen, Adult, Rockstar or Old Fogey and answers with its id. A phrase
  is at most 300 characters and needs at least one word (not only
  punctuation or symbols), an artist or song 100, the year 1000 to 2100
  (`MOODY_PHRASE_MAX`, `MOODY_CREDIT_MAX`, `MOODY_YEAR_MIN`/`MAX`).
- `/wispadmin moody list stage` lists them as `#id ・ phrase ・ Artist, Song
  (Year)`, split over several messages when long, and says when the stage
  still needs more different songs.
- `/wispadmin moody remove id` deletes one.

When Wisp answers someone through his AI (or chimes in) while he is in a bad
way, hangry, lonely, sick with Monster Pox or a cold, spoiled, cranky, or
with a tantrum or a mess waiting, and his stage has at least 3 phrases from
different songs, there is a 25% chance (`MOODY_PHRASE_CHANCE`) he works one
of them into the answer word for word, at most once every 30 minutes per
server (`MOODY_PHRASE_GAP`) and never the same phrase twice in a row. If the
AI leaves it out, it is added as the last line; a long answer is cut, never
the phrase, and never says it twice. A round whose answer never goes out
(the AI failed, Discord refused it, or anything else stopped it) is deleted
(`cogs.moody.moody_round`), so it holds back nothing. A menu, "♪ Name that song", sits under the answer with that song and
two others from the stage, shuffled. Anyone who opened /wisp board gets one
guess per round; the first right one wins 3 wisp coins
(`MOODY_PHRASE_REWARD`), the menu is shut and the answer shows
"♪ @winner named it: Artist, Song (Year)". After a win, or 2 hours
(`MOODY_ROUND_FOR`), the round is done. Rounds and guesses are stored
(`moody_phrases`, `moody_rounds`, `moody_guesses`), so the menu works after a
restart.

Talking: mention Wisp or reply to him in Wisp's House (the channel itself, not
its threads). He never answers in the Studio. He answers with AI at every stage: the egg wobbles or crackles in
reply to how warm and fed it is (and now and then posts its `wisp_egg` emoji),
the baby answers with noises and single words, and from Child on he talks. If
the AI is down, the egg and baby fall back to their pre-written lines. From
Adult on he sometimes chimes in on his own and remembers things people
tell him. At every stage from Baby on he is told his life so far (`wisp/story.py`):
when he hatched, each stage, Monster Pox and colds and who helped, whether he is
sick now, and how the last few Wisps before him ended, since fire sprites remember
their past lives. Staff test lives are left out.

Grumpiness: when a need goes unmet he is openly pissed off, not politely
sad. Hangry, lonely (also stacked on hangry), starving (below 10 Health, his
angriest), Monster Pox, a cold, spoiled, cranky, an open mess nobody has
cleaned and a tantrum nobody has scolded each add a layer to his AI voice
(`feelings_of` in `wisp/voice.py`). He aims it at the neglect and the House
and may call out whoever shows up empty-handed, never anyone's identity,
looks or music, never with slurs, and he drops it and says sorry if someone
is really upset. Swearing by stage: the Baby swears only with Myra's baby
swears (`BABY_SWEARS`: oogie mess, cockadoodie, fork this and the rest),
furious but weird and wholesome; the Child keeps to damn, crap, heck and the
baby swears; from Teen on he swears for real, more and harder when a need
goes unmet. Teen, Adult, Rockstar (the zen cracks into a diva) and Old Fogey
(dagnabbit, horse's ass, kids these days) each have their own grumpy voice.
Hangry or starving, only a shared track calms him down, unless someone is
genuinely upset. His canned lines for unmet needs are angry too, and when he
is lonely the quiet House, a fed track, a snack, every gift answer (kept,
passed on, lunchbox full), a poke and a fallback reply each have their own
angry-lonely lines instead of the happy ones.

From Baby on he also has a long memory of his House (`db/memories.py`, a ChromaDB
folder at `data/memory`, searched with Gemini embeddings). When someone talks to
him, what they said and what he answered are saved, tagged with their Discord ID
and the life he was living. Each answer he recalls the few closest moments: that
member's own first, then the rest of the House. Memories fade unless they come
up, and coming up makes them last longer; none are deleted and every life's
stay. Test lives are not saved. If the memory cannot open or a search fails, the
error is posted once and he keeps talking without it.

Talking earns no bond. A member's first mention or poke of the UTC
day also earns 1 Vault point, and the first 3 chats of the day fill his Wellbeing
(see His two meters).

Poking: the Poke Wisp button pokes him at every stage. It is on the House's
pinned panel, on its lonely and Wellbeing-drop posts, on its new-egg posts,
on its nap and quiet posts (where he is
shown asleep; the nap post keeps it after the lights go off) and on
`/wisp menu`. The House sees who poked him and his AI
reaction (a pre-written line if the AI is down), which is usually a giggle,
now and then a startle or a curious look; a House that has been quiet for
2 hours (counted from real talk there) wakes him up, and a flurry of pokes
annoys him. Being hangry, lonely, cranky or spoiled each make an annoyed poke
likelier, and they add up (`POKE_MOOD_WEIGHT`, `POKE_LONELY_WEIGHT`,
`POKE_CRANKY_WEIGHT`, `POKE_SPOILED_WEIGHT`). He naps at the timed naps (see His chores), and a poke
then wakes him cranky for 30 minutes before he dozes off again. Pokes and mentions share one cooldown per
member; a member's first 3 pokes of the day fill his Wellbeing and only the
first poke or mention earns a point.

Sight: when a message that mentions or replies to him in his House has a
picture or a GIF (an attachment, a sticker or a picture link whose preview
shows), he looks at it and answers what he sees. A late preview is waited for
2 seconds. If he cannot see it he says so instead of guessing. He does not look
at pictures in chat he was not spoken to in, in pokes, or as an egg, and only
png, jpeg, webp and gif pictures up to 8 MB.

Questions about how Wisp works: when he is not sure how something in the game
works, or someone asks him about his sickness and he doesn't know, he points
them to the Wisp FAQ in the Studio instead of guessing.

No AI provider is asked to think first, and an answer that was cut off at the
length limit is never posted: the next provider answers instead.

Wisp knows his own emojis: when a message to him uses one of his app emojis
or any emote with "wisp" in its name, his AI is told which of his faces,
gifts, keepsakes or snacks it shows.

## Feeding

Wisp eats the first track link in a qualifying member's post in the track
drop: a viibrmusic.com song (`https://viibrmusic.com/songs/<id>` or the site's
share link `https://viibrmusic.com/s/<code>`) or a Suno song. For a share
link Wisp asks viibrmusic.com which song it names (one request, 5 second
timeout) before feeding, so a share link and the song's own link are the same
track. A share link for no song feeds nothing. If the site
cannot be reached the post is not fed and the error goes to Wisp's House. A fed
track gets his `wisp_happy` reaction and is forwarded to Mealtime; a track that
did not feed him gets nothing (see Meter drop posts, receipts and reasons). A track feeds each Wisp once: reposting it does
nothing, but a new Wisp can eat the tracks an earlier one ate.

## Keepsakes

Wisp's big moments give a keepsake to the member who was there, kept in their
Snack Pack and announced in Wisp's House:

- the Eggshell, when the egg starts hatching, to the member whose feed filled
  it;
- the First Spark, Teen Spark and Adult Spark when he grows into a Child, Teen
  and Adult, and the Guitar Pick when he becomes a Rockstar, to the member who
  last interacted with him;
- the Time Piece when he grows old, to the member who last interacted
  with him;
- the Last Ember after a full life, to that life's top sharers.

Nobody gets one when nobody was there or the member is banned.

## His drawings

Wisp draws members pictures as presents. Members never ask for one. He makes one when a member gives him a gift he loves, when a member's
bond reaches a new tier, for the member who fed the most tracks the day before
(at the first tick of the UTC day), and, once a UTC day at a random time, for a
member who fed him, chatted with him or played with him in the last 24 hours.
At most 2 per server each UTC day, and a member who got one waits 3 days for
the next (`DRAWINGS_PER_DAY`, `DRAWING_REST`), only while he is alive and
not frozen, for members who can feed him and are not banned. He posts it in the
House with a line to the member (pinging them), and the same post in the
member's room. A room post that fails is reported in the House; the drawing
still counts. A drawing that fails is posted
as `Error in making a drawing for <name>: ...` and does not use up the day's
limit. Without `CF_IMAGE_WORKER_URL` he makes none: nothing is asked of his AI
and nothing is posted. A member's Snack Pack shows how many he has made them. `!wisp testlife`
makes one too.

His AI writes the scene, with Wisp as the only character: no people. The image
worker (FLUX.2 klein 4B on Cloudflare) gets his picture for his current stage
from `ASSETS/stages` as a reference and draws him from it, so he looks like
himself at every stage. In the prompt his name is swapped for "the fire
sprite" (a name invites the image model to write letters). The style is always
a polished 2D illustration with neon orange, magenta and purple light, never a
child's crayon doodle, and never any words or signature in the picture. A
missing stage picture is reported as an error before his AI is asked anything.
The worker's code is `tools/cloudflare_wispimages_worker.js`, pasted by hand
into the Cloudflare dashboard.

- `!wisp testdrawing [@member] [stage]` (staff) draws one right where it is
  typed, for the member (you, when left out) with Wisp as he looks at the stage
  (his stage now, when left out; one must be named when he has no life). The
  image prompt comes with the picture. It skips the daily limits, is not posted
  in the House, is not counted and pings nobody.

## Wisp's Studio

The Studio forum holds six threads, named exactly as Myra wrote them, each with a short
note in small caps. Status is the one post pinned to the top of the forum;
setup unpins any other post first, since Discord pins one per forum.

- `☀️ | STATUS (ʜᴇᴀʟᴛʜ | ᴡᴇʟʟʙᴇɪɴɢ | ʟɪꜰᴇ ꜱᴛᴀɢᴇ)`: the live status card and its button to the House (see The
  Status post). Its first message is the Status banner for his stage
  (`wisp-studio-rooms/<stage>-status.png`, the stage's name run together as
  in `oldfogey-status.png`; the egg's for any egg), and it stays on the
  stage he ended at once his life is over.
- `🧡 | MEALTIME (ᴡʜᴀᴛ ᴡiꜱᴘ ᴀᴛᴇ)`: every track that feeds him.
- `🏆 | LEADERBOARD (ᴡʜᴏ ɪꜱ ᴡɪɴɴɪɴɢ)`: the leaderboard (not pinned; it is always the last
  post). Its card has no buttons. When the board's text changes, Wisp posts a fresh header and card at
  the bottom of the thread and deletes the old pair, so the thread always ends
  with the current board; text that did not change posts nothing, and a
  delete that fails is reported in the thread. The post was
  `🔒| The ViiBR Vault`; setup renames it in place.

Status, the Leaderboard and the ViiBR Vault stay unlocked, since a locked
post's buttons don't work for members. Wisp deletes
anything a member types in them and posts "This post is just for Wisp's
status" (Status), "just for the leaderboard" or "just for window
shopping" (ViiBR Vault) for a few seconds; staff and bots may post there.

- `⚡｜JAM SPACE (ᴡiꜱᴘ'ꜱ ᴍᴜꜱɪᴄ)`: his favorite songs and lyrics.
- `🎨 | GALLERY (ᴡiꜱᴘ'ꜱ ᴅʀᴀᴡɪɴɢꜱ)`: every drawing he makes, with his line
  naming who it is for. Nobody is pinged there; the House and the member's
  room still get the drawing too.
- `🛍️ | ViiBR VAULT (ꜱʜᴏᴘ ꜰᴏʀ ᴛᴏʏꜱ | ꜱɴᴀᴄᴋꜱ | ᴇɴᴛᴇʀᴛᴀɪɴᴍᴇɴᴛ)`: the shop's
  window (`cogs/shop.py`), with nothing to press. Its first post is Myra's
  ViiBR Vault banner and where to shop (`/wisp menu`); under it the life loop
  posts her four shelf pictures in order: Snacks, Tamagotchis and Tech, Alien
  Dolls and Books, and Vanity Roles. Their ids are stored in
  `settings.shop_message_ids`, and the shelves are posted again whenever that
  is not one per picture. Member chat here is deleted like on Status.
- `📙｜WiSP FAQ (ʀᴜʟᴇꜱ | ɪɴꜰᴏ)`: a locked thread. Its first post is a table of contents
  linking to each section's first picture, then one banner picture per
  question, each in a message of its own, and its last post is the quick rules
  with the current numbers.

Each thread's first post carries one picture, Myra's banner for it
(`ASSETS/wisp-studio-rooms/`), which the forum gallery shows as the thumbnail
(Discord splits a post with two pictures, so there is one). The Status
post's banner is the status card's, since it follows his stage. The banner is
the post's one header, so the Status, Leaderboard and Hall of Fame cards under
it have no title line. A banner is
uploaded under its path in ASSETS with `_` for `/` plus the first 8 hex
digits of its SHA-256 (`wisp-studio-rooms_mealtime_1a2b3c4d.png`): the folder
keeps it apart from older art of the same file name (`mealtime.png`), and the
digits change when Myra redraws a banner, so the new one is swapped in on the
life loop's first tick after a restart, or by setup. Setup renames a
thread whose name differs, makes the banner a first post's only picture
(replacing what else is there), and fills a Wisp FAQ whose stored pictures are not the
current set (46), such as an older How Wisp Works thread or the earlier
one-picture-per-section FAQ.

## Errors

There is no errors channel. Every error is posted as plain text,
`Error in <context>: <Type>: <message>`, in the channel or thread where it
happened, and the member who hit it is told so privately. Wisp never posts in
the track drop: errors there, and errors with no channel at all (the life loop,
startup, the AI voice), go to Wisp's House. If the post fails where it
happened, the House is tried once; after that the error is only logged.

## Assets

Graphics live in `ASSETS/` and are all optional. Where one is missing, Wisp
posts text only.

- `eating/eat_<snack>.gif` for each snack key (`sinewave`, `cloudwave`,
  `jellywave`, `juicewave`, `spicywave`, `glitterwave`, `viibrwave`, `cheese`,
  `pickles`), plus `eating/eat_pickles_love.gif` and
  `eating/eat_pickles_hate.gif` for pickles with a member whose pickle stance he
  knows.
- `wispmoods/gifs/<stage><mood>.gif`, Myra's mood gifs for the lonely,
  hungry, fading and tantrum posts, a poke that wakes him and his answers
  (see Mood gifs).
- `moments/` pictures for his lonely and sick posts: `grumpy.gif` stands in
  for Child's crying gif until `childcry.gif` is added, and `sick_baby.png`,
  `sick_child.png` and `sick_teen.png` are for his Monster Pox. The sick picture
  is also on the status card and the Poke Wisp panel while he is sick, and
  `sneeze.gif` joins the pictures his sick replies pick from, with
  `childpox.png` (Child) and `teenpox.png` (Teen) for Monster Pox replies only.
  All the pox pictures are sticker sized, 320 by 320.
- `moments/` pictures for his chores: `poop.gif` (Baby and Child),
  `pimple.gif` (Teen), `trash_adult.gif` (Adult), `trash_rockstar.gif`
  (Rockstar) and `dentures.gif` (Old Fogey) for the messes; `wispsick.gif` for a
  cold and `medicine.png` for the medicine's thank-you; and, only when his
  angry gif is missing, the old tantrum pictures `tantrum_baby.gif` (Baby),
  `grumpy.gif` (Child), `cry_teen.gif` (Teen), `grumpy_adult.gif` (Adult and
  Rockstar) and `grumpy_old_fogey.gif` (Old Fogey). A missing picture means
  the post is words and a button.
- `stages/<stage>.png` for `egg`, `baby`, `child`, `teen`, `adult`,
  `rockstar`, `old_fogey`, plus `stages/coal_egg.png` for the egg after a full
  life (the egg's picture stands in when it is missing). The status card and
  the House's announcements use them.
- `events/died.png`, `events/egg_cold.png`, `events/hatched.png`,
  `events/farewell.gif` (each may be a GIF or a PNG).
- `badges/<key>.png` for each badge key (`pickle_diplomat`,
  `flame_keeper`, `team_viibr`, `bandmate`), the badge role icons, and the
  app emojis `badge_<key>` for the Vault and Snack Pack.
- `mags/viibrations_cover.jpg` and `mags/musicnscience_cover.jpg`, the
  magazine covers sent to their buyers (posting copies, 1200px tall, of the
  full-size `mags/viibrations_mag.png` and `mags/musicNscience_mag.png`).
- `wisp-studio-rooms/*.png`, Myra's banner for each Studio post, its
  gallery thumbnail (square, 1400 x 1400: the gallery crops to a square),
  and `wisp-studio-rooms/<stage>-status.png` (egg, baby, child, teen, adult,
  rockstar, oldfogey) for the Status post. `vault.png` and `thumbs/*.png`, the Studio posts' old
  art, are no longer posted; Myra keeps them for promos.
- Menus have no header picture: the title line is the one header. Each menu is
  one message in WiSP's Favorites style (its title line, its sections, then
  the footer line with the site), then its buttons. The old footer picture,
  `box_footer.png`, and the old header pictures (`leaderboard_title.png`,
  `lunchbox_title.png`, `snack_pack_title.png`, `stats_title.png`,
  `vault_title.png`) are no
  longer used.
- `faq/<NN>_<section>_<k>.png`, the Wisp FAQ's banner pictures, one per
  question: `00_how_wisp_works_1`, `01_basics_1` to `_4`, `02_feeding_1` to
  `_4`, `03_vault_1` to `_5`, `04_lunchbox_1` to `_3`, `05_bond_1` to `_3`,
  `06_growing_1` to `_4`, `07_chores_1` to `_6`, `08_talking_1` to `_6`,
  `09_games_1` to `_5`, `10_ending_1` to `_3`, `11_fair_1` and `_2` (46 in
  all). These are required: without all of them the FAQ is not built and the
  error is posted in its thread. `tools/render_faq.py` renders them all from
  `DOCS/wisp_faq.html` (run it with a Python that has Playwright), so edit
  the page, then render, then run `!wisp faq`.
- `gifts/<key>.gif` or `gifts/<key>.png` (512px) for each gift, attached
  when Wisp keeps it. An animated GIF is used before a PNG. The TV changes
  with his stage, so it has one per stage instead: `gifts/tech_tv_baby.png`
  to `gifts/tech_tv_old_fogey.png`.
- `keepsakes/<kind>.gif` or `.png` for `eggshell`, `first_spark`,
  `teen_spark`, `adult_spark`, `guitar_pick`, `time_piece` and `last_ember`,
  attached when the keepsake is given.

App emojis (uploaded to the application in the Developer Portal):
`snack_<key>` for each snack key, `gift_<key>` for each gift key (one not
uploaded shows as the gift's name alone; the TV
is `gift_tech_tv_<stage>` for each stage from `baby` to `old_fogey`),
`keepsake_<kind>` for each keepsake kind (shown in the Snack Pack),
`wisp_coin`, `wisp_coin_mini` (prices and balances), `medicine` (the Vault's
medicine option), the status card's meters
`full_full` / `full_left` (Health) and `care_full` / `care_left` (Wellbeing),
`happiness_full` / `happiness_left` (the egg's Hatching and Emerging bars),
`wisp_happy`, `wisp_hangry`, `wisp_sad`, and the menu style's
`headerbarright`, `wisp_waveform`, `headerbarleft`, `headerbar`, `mic2`,
`boing_bass`, `wisp_play`, `wisp_pause` and `wisp_stop` (one not uploaded is
left out of its line; with none, a menu is plain text). The layouts are
Myra's house style v4, WiSP's Favorites style, in
`DOCS/specs/2026-11-24-house-style-v4-favorites.md`. The v3 emoji frame's
`header_edge`, `header`, `header2`, `header3`, `rest_bar` and `clef` are no
longer used.

## Testing

```
.venv\Scripts\python -m pytest -q
```

Tests run against the real MySQL database using their own `wisptest_` tables,
so the `.env` must be filled in. Quality checks:

```
.venv\Scripts\python -m black --check .
.venv\Scripts\python -m isort --check-only .
.venv\Scripts\python -m flake8
.venv\Scripts\python -m mypy --strict wisp db cogs app.py config.py
```

Set `PYTHONUTF8=1` when running them, or isort skips files containing Unicode.
