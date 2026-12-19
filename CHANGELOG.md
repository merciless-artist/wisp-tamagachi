# Changelog

## 2026-12-19 (Baby's bounce)

- **Asked:** Myra: `babybounce2.gif` after Baby keeps a gift, as a second
  post so the gift's picture still shows.
- **Gifts:** a gift he keeps while awake is followed by his stage's happy gif
  in a post of its own (`GIFT_KEPT_GIFS` in `wisp/rules.py`, Baby only).
- **Shows:** Zorgon is the cat in the salad bowl costume, Weirdo is
  Zephyrine T. Weirdo (the T stands for The), and he knows she, Llama Brain,
  Lemon and Toot come from the same world.

## 2026-12-18 (Gallery)

- **Asked:** Myra (IDEAS): every drawing WiSP makes goes in a new Studio
  post, saying who it's for.
- **Gallery:** the Studio has an eighth post, Gallery. Each drawing is hung
  there with the same line as in the House, pinging nobody. The House post
  and the member's room keep theirs. The post is made the first time he
  draws, or when staff run setup.
- **Open:** it has no banner yet, so its first message is a plain line.

## 2026-12-18 (He knows his shows)

- **Asked:** Myra (IDEAS, Dec 12): he talks about what happens in his shows'
  episodes; before, he only knew their names.
- **Shows:** each episode has what happens in it, taken from Myra's TV quiz
  (`TvShow.plots` in `wisp/rules.py`). He knows an episode only once TV Shows
  bought it for him this life, and he is told never to make up more.
- **Open:** a TV quiz is not built, so nothing is spoiled today. When it is,
  Myra decides whether he may give answers away.

## 2026-12-18 (WiSP, spelled right)

- **Asked:** Myra: his name is WiSP. Titles already said so; the sentences
  members read still said "Wisp".
- **Text:** every sentence, button, menu line, command description, keepsake
  title and canned line now says WiSP, and so do his AI prompts. Nothing
  changes length, so every size limit holds. Left alone: `@Wisp` (his
  Discord name), emoji and file names, and the FAQ pictures, which need
  redrawing.

## 2026-12-18 (ViiBeeZ cards)

- **Asked:** Myra: build the ViiBeeZ trading cards for Beta: collecting and
  trading card for card, packs bought with WC, random pulls with doubles, a
  free first card, cards kept across lives, every member card equal (only
  lore characters and a few special people are rare). Battling is parked.
- **Cards:** 105 cards from Myra's master folder, 12 rare (every card that
  says Special Edition). New ViiBeeZ button in `/wisp menu` and
  `/wisp cards` open the binder; first open gives a free common card.
- **Packs:** 30 WC for 3 cards, 10% rare each. Rare pulls are announced in
  the House; the Blue Hermit is HIS EXCELLENCY.
- **Trading:** `/wisp trade` posts an offer in the House pinging the other
  member, with Accept and Decline. `/wisp card` shows one card off.
- **Numbers:** each copy has its own print number, so a card can't be faked.

## 2026-12-18 (Coins for voting in polls)

- **Asked:** Myra (decided Dec 2): 2 coins for voting in a poll in the polls
  channel, once per poll.
- **Votes:** a member's first vote in each poll in the polls channel pays
  2 WC, which also counts on the Leaderboard. Changing the vote or picking a
  second answer pays nothing more. Only members who can feed him are paid,
  and he posts nothing in the polls channel.
- **Staff:** `!wisp polls #channel` sets the channel; `!wisp polls off` stops
  the pay. Nothing is paid until staff set it.

## 2026-12-18 (Buttons out in the open)

- **Asked:** Myra, Dec 12: "we need to have all the interaction buttons out
  there... people arent gong to go hunt them down".
- **House posts:** each post that asks for something now carries the button
  that answers it. Hungry and fading: Feed WiSP. Lonely: Poke Wisp and Games
  (with the Caretaker pings switch after them). His TV wish: ViiBR Vault.
  "Wisp's meters dropped": Feed WiSP for Health, Poke Wisp and Games for
  Wellbeing. The TV wish and the meters post say to use the buttons instead
  of `/wisp menu`.
- **The pinned House panel** has Feed WiSP, Poke Wisp, ViiBR Vault and Games
  instead of Poke alone, and reads "Take care of Wisp". An older panel is
  updated the next time staff run setup.
- The button ids are unchanged, so old posts and `/wisp menu` keep working.

## 2026-12-18 (The winner)

- **Asked:** Myra: the top of the Leaderboard when he says goodbye is the
  winner. Nothing said so.
- **Goodbye:** after the Last Embers and before "Do you want to begin
  again?", his House gets one line naming who earned the most WC that life
  and how much. A banned member is skipped, a staff test life names nobody,
  and so does a life where nobody earned any. Nobody is pinged.

## 2026-12-18 (Child's crying gif)

- **Asked:** Myra: Child already has a crying gif (`ASSETS/moments/grumpy.gif`,
  his lonely and tantrum picture), so copy it for his moods.
- **Art:** `ASSETS/wispmoods/gifs/childcry.gif` is that gif at 160 x 160, so
  Child shows it for sad moments in chat too. No code change.

## 2026-12-17 (Rate limits and chat limits)

- **Asked:** Myra: set up rate limits and chat limits before Beta goes to the
  big server. Cost isn't the worry (his AI is free tiers); not draining the
  chain in one day, and fairness between players, are. No canned lines at
  the cap: he says he's tired once, then stays quiet for that member.
- **His AI:** each member gets 35 AI answers a UTC day, the server 350, at
  most 20 a minute server-wide and 6 a minute per member. Mentions, pokes and
  chime-ins all count. Past a daily cap he says (once a day) he's talked out,
  come back tomorrow; past a minute cap he says slow down or "everyone's
  talking at once" (at most once a minute); otherwise he's quiet. A poke past
  the cap still counts, just without his AI reaction.
- **Cheaper calls:** pokes and chime-ins ask Gemini Flash-Lite first, the
  free model with the biggest daily allowance. His prompt keeps the last 10
  House lines (was 12) and 12 story entries (was 20), so each reply uses
  fewer of Groq's daily tokens.
- **Input:** his AI reads only the first 600 characters of a message.
- **Too fast:** a mention he skips because it came within 4 s of his last
  answer to that member (or past a minute limit, after the one slow-down
  line) gets a ⏳ reaction, so they know to wait a moment.
- **Buttons:** the same button again inside 1.5 s, or more than 8 presses in
  10 s, is quietly ignored, with a private "Easy there!" now and then.
- **Games:** 30 s between one member's Rhyme Duel starts.
- **Staff:** never limited. `!wisp limits` shows the limits and today's AI
  use; `!wisp limits set <name> <number>` and `!wisp limits reset <name|all>`
  change them per server. Counts start over at midnight UTC and on restart.
## 2026-12-17 (Simple feed receipts and the AI disclaimer)

- **Asked:** Myra: drop the canned lines on track drop receipts (they didn't
  match his stages) and add an AI disclaimer, with a way to block misusers.
- **Receipts:** a fed track's Mealtime post now says "This fed Wisp. Here's
  what it earned you:" with the WC, the bond (viibrmusic.com tracks) and the
  slot spin (first 3 tracks of the day). The TRACK_FED lines are gone.
- **Disclaimer:** shown once per member, the first time they mention Wisp in
  his House or run `/wisp board`; saved as `players.disclaimer_seen_at`.
  New FAQ question "Can I trust what he says?" (08_talking_7.png).
- **Block:** `!wisp block @member <reason>` bans a member for good at once,
  skipping the ladder; `!wisp unban` lifts it.

## 2026-12-17 (One header on the Studio posts)

- **Asked:** Myra's one-header rule: keep the card's title, never a picture
  title over it.
- **Changed:** the Status, Leaderboard, Hall of Fame and ViiBR Vault posts
  no longer show their banners (STATUS, LEADERBOARD, HALL OF FAME, ViiBR
  VAULT spelled the card's own title). Their first message is a plain line
  of text instead, and setup takes an old banner off. Mealtime, Jam Space
  and FAQ keep theirs. The banner files stay in ASSETS.

## 2026-12-17 (Ready for Beta's launch on the real server)

- **Asked:** Myra: audit WiSP before his Beta debut (private on the ViiBR
  server before Jan 1, public that day), then fix the launch blockers.
- **No egg until launch:** a server that has never had a real Wisp no longer
  lays an egg by itself as soon as `!wisp setup` runs, even frozen. Staff
  set `!wisp launch YYYY-MM-DD HH:MM Beta` (UTC) and the first egg comes at
  that time, or lay it any time with `!wisp begin` (or `!wisp launch now`).
  `!wisp launch` alone says where the launch stands and what is still
  missing. Servers that already had a Wisp are unchanged.
- **Named first life:** the name given with `!wisp launch` goes on the first
  life (`lives.name`), shown as "v1 Beta" in his House lines, the Versions
  list and his memory of past lives.
- **Testing never counts:** staff test lives played before the launch are
  forgotten when the first real egg is laid: they no longer use up version
  numbers, and every WC, bond, Rhyme Duel score and keepsake from before the
  launch is wiped, so the Hall of Fame starts clean.
- **Name That Song on a new server:** `/wispadmin moody copy` copies the
  lyrics from another server Wisp is in (for staff of both). Setup and
  `!wisp launch` say which stages still need songs.
- **One header, enforced:** every page Wisp builds goes through
  `one_header` (`cogs/one_header.py`): a second title line becomes a section
  heading. `tests/test_headers.py` now fails on any layout built without it,
  any embed with a title or author, and any Studio banner used outside the
  Studio posts. The race board's embed lost its title (its turn line is the
  header).
- **Tests on GitHub:** `.github/workflows/tests.yml` runs black, isort,
  flake8, mypy and every test against MySQL on each pull request and push.
- **FAQ:** seven Studio posts (Hall of Fame), a refused gift keeps the WC,
  new questions for the slots and Name That Song, `!wisp launch` for staff.
  Redrawn: `01_basics_1`, `04_lunchbox_2`, `09_games_4` to `09_games_7`.
  Run `!wisp faq` after it is live.

## 2026-12-17 (More free AI providers)

- **Asked:** Myra: hook up every free AI provider we can, to raise how many
  replies Wisp can give a day. Free tiers only; ElectronHub stays last.
- **Chain now:** Groq (qwen, then gpt-oss-120b and gpt-oss-20b, each with
  its own daily allowance), Gemini 3.6 and 3.8 flash then 2.5 flash and 2.5
  flash-lite, NVIDIA (Llama 3.3 70B), SambaNova (Gemma 4 31B, gpt-oss-120b),
  OpenRouter, ElectronHub. A provider with no key is skipped; an expired key
  just fails over to the next one.
- **Left out:** Cloudflare (kept for drawings only, Myra's call), Cerebras,
  GitHub Models, Mistral, Hugging Face, Z.ai, Cohere (no usable free tier
  as of Dec 2026).

## 2026-12-14 ("i'll be bach" after every ending)

- **Asked:** Myra: after Wisp dies each time, before it asks to start again,
  have him drop her "i'll be bach" picture.
- **Rule:** every ending (death, a cold egg, a farewell) posts
  `ASSETS/events/ill_be_bach.png` on its own, no words and no title, after
  any Last Embers and right before the Begin again question. With the file
  missing, nothing extra is posted.

## 2026-12-14 (Fresh game each life, Hall of Fame)

- **Asked:** Myra: everything members do counts toward the leaderboard. Each
  new Wisp is a fresh game with its own leaderboard; Wisp still remembers
  players, and the all time totals go in a Hall of Fame.
- **Leaderboard:** "This life" now ranks every WC earned in the current life
  (feeding, chores, games, slots, Name That Song, medicine, the daily chat or
  poke), from the new `earnings` table. Spending never lowers it; staff
  strips do. Rhyme Duel and Versions stay. All time moved off this card.
- **Hall of Fame:** a new Studio post with its own card, the all time top
  ten and their bond tier. Banner: `ASSETS/wisp-studio-rooms/halloffame.png`
  (Myra's art). Run `!wisp setup` once after this is live to make the post.
- **New game:** each Begin again resets every wallet to the starter coins
  (0 for members who never opened /wisp board) and empties every Snack Pack.
  Keepsakes, pictures, bond and Hall of Fame totals stay. A staff test life
  resets nothing.
- **Wording:** members see "WC" instead of "points" for coins (rules post,
  slots, strip, Poke panel, not-enough lines). Rhyme Duel scores are still
  points. Slot gifs still say points in the art.

## 2026-12-14 (Slot machine)

- **Asked:** Myra: a slot machine button. Each of a member's first 3 tracks
  fed a day earns a spin; a spin earned by a ViiBR track pays 1.5x. Payouts
  from her chart: notes or helmets 1, cheese or hearts 2, NO U or CDs 3,
  stars or flames 5, three ViiBR logos the 10-point jackpot. The bomb is
  wild, but never for the jackpot.
- **Play:** a Slots button in the games menu (and `/wisp play slots`). The
  result posts in the member's room as Myra's gif for it
  (`ASSETS/slotmachine`), with what it paid and a Spin again button while
  spins are left. The 1.5x is rounded up (2, 3, 5, 8, 15) and shown in text
  under the gif. Winnings are points, as every reward is.
- **Odds:** `SLOT_*` in `wisp/rules.py`: 54.5% loss, about 1 point a spin,
  jackpot 0.5%. Spins are stored in the new `slot_spins` table.

## 2026-12-13 (Landmine coin flip in the Music Fest race)

- **Asked:** Myra (decided 2026-12-06, built now): a racer who hits the
  landmine gets a coin flip. Tails, they're out; heads, they stay in.
- **Rule:** landing on the landmine flips Wisp's coin
  (`RACE_MINE_SURVIVE_ODDS`, 50%). Heads posts "hit the landmine! Wisp
  flipped his coin: heads, they stay in!" (`MINE_SURVIVED`); tails knocks
  them out as before (`MINE`). Both show the landmine gif, in every racer's
  language. The mine stays on the board either way.
- **FAQ:** the race answer in `DOCS/wisp_faq.html` says so. Its pictures in
  `ASSETS/faq` still need `python tools/render_faq.py` on Myra's PC, then
  `/wispadmin faq`.

## 2026-12-13 (One header per menu; the free Sine Wave is in the Snack Bar)

- **Reported:** surj, in the bug reports channel: the Vault and the Snack
  Pack show their title twice (picture, then title line), the Snack Bar sits
  under a "ViiBR Vault" picture, and the Snack Bar lists the free Sine Wave
  but its menu doesn't offer it.
- **Headers:** Myra had raised this several times and it was fixed one menu at
  a time. Now no menu can have a header picture: `send_framed`,
  `framed_layout` and `HeadedCard` (`cogs/headers.py`) don't take one. The
  title line is the only header on the Vault's pages, the Snack Pack and the
  status card, as on the Leaderboard since 2026-12-05. `tests/test_headers.py`
  fails if a cog adds one back, and the rule is in the house style v4 spec.
  The pictures stay in `ASSETS`. A Snack Pack already pinned in a room changes the next
  time it is opened.
- **Sine Wave:** the Snack Bar's menu offered only snacks with a price. It now
  starts with Sine Wave. It can't be saved, so picking it feeds WiSP on the
  spot (the same as Feed WiSP, with the same limits) and the Snack Bar stays
  open. A second one the same day is refused, privately. The menu says "Get a
  snack" now, since one of them is free.

## 2026-12-12 (Wisp stops parroting people back)

- **Asked:** Myra: adjany wrote "pides más que Hacienda, sabes?" and Wisp
  answered "Jon: pides más que Hacienda, sabes?", a copy of their line with
  their name in front.
- **Cause:** the AI wrote the member's line back like a chat log line. The
  prompt already says no name labels; nothing in code checked for a copy.
- **Fix:** an AI line that only repeats a line from the chat (ignoring a
  "Name:" label, case and punctuation) is asked for once more, then dropped
  for his canned line (`echoes` in `wisp/voice.py`, `ai_reply` in
  `cogs/speech.py`). Answers, chime-ins and pokes all check. Lines under 3
  words never count, so "hola" can still answer "hola".
- "Jon" is the name adjany saved with Wisp, not a mix-up.

## 2026-12-12 (Poke Wisp where he sleeps; Margy Don't)

- **Asked:** Myra: people won't go hunting for the buttons, so poke must be
  out in the main channel when he sleeps. She also said her Margy art is a
  Teen game.
- **Nap post:** it now has **Poke Wisp** next to **Lights off**. When someone
  turns the lights off, or nobody does in time, Lights off goes and Poke Wisp
  stays, since he is still asleep (`_ended_view` in `cogs/chores.py`).
- **"The House has gone quiet" post:** it shows him dozing too, so it carries
  Poke Wisp.
- The button is the same one as everywhere else (custom id `wisp:poke`), so it
  works after a restart. Poke rules did not change.
- **New Teen game:** Margy Don't Game (`tech_margydont`), so the Teen's Games
  are a set of 4. Until its app emoji `gift_tech_margydont` is uploaded it
  shows by name. A Teen who had already finished Games has one more to find.
- **FAQ fixes:** the chores answers were out of date. Naps are 4 and a half
  hours (it said one), Lights off and Scold are open for 4 hours (it said 55
  minutes and an hour), and chore posts do tag the Caretakers. The nap answer
  says where to poke him. **Staff: run `/wispadmin faq` to post them.**
- Tests: the nap, missed-lights, lights-off and quiet posts check for Poke
  Wisp; the Games tests know the fourth game.

## 2026-12-12 (Fewer drawings)

- **Asked:** Myra wants WiSP to make pictures less often.
- A member who got a drawing waits 3 days for their next one
  (`DRAWING_REST`); it was 1 a day per member. The server gets at most 2 a
  UTC day (`DRAWINGS_PER_DAY`), down from 6. With three active members that
  is about 1 drawing a day, down from up to 3.
- The four reasons he draws, and the staff `!wisp testdrawing`, are the same.
- FAQ: the "draw me a picture" answer.

## 2026-12-12 (The Vault opens from the menu, a section at a time)

- **Asked:** Myra wanted the Vault to open from `/wisp menu` on a first page
  with a button for each shopping section, each section showing only when
  someone picks it. She also wanted gifts split by life stage, magazines
  shown only while he's a Rockstar, and no daily limit that gets in the way.
- **Front page:** the ViiBR Vault button, `/wisp vault` and the Snack Pack's
  Shop the Vault button open one private message. It says what WiSP wants
  right now (medicine, his next TV episode, the gifts he's missing), then
  what each section sells. A section's page takes its place, with **Back to
  the Vault** under it.
  - **Snack Bar**: snacks, and medicine while he has a cold.
  - **Merch Table**: badges, and his magazine covers while he's a Rockstar.
  - **This Stage**: the gifts of his stage, and TV Shows. `/wisp gift` opens
    this page directly.
  - A Gift Shop section was planned too; Myra dropped it on 2026-12-10, as
    with every collection tied to a stage it had nothing left to sell.
- **Gifts by stage** (`GiftCollection.stage` in `wisp/rules.py`): Baby Alien
  Dolls, Child Tamagotchis, Teen Games, Adult Books, Old Fogey Pastimes. The
  Rockstar has his magazine covers. Tech is gone: Tetris Handheld and Arcade
  are Games now, and TV Shows stands alone, sold at every stage, one episode
  per stage, never counting as a finished collection.
- **4 new gifts**, Myra's art: Don't Wake the Dragon Game (Teen), and Bingo
  Card, Crossword and ViiBR Times (Old Fogey). Until their app emojis are
  uploaded (`gift_teen_dontwakethedragon`, `gift_old_bingo`,
  `gift_old_crossword`, `gift_old_newspaper`) they show by name.
- **Limit dropped:** a collection can be bought from as often as members
  like. He still keeps at most 2 gifts a day. A gift of another stage, as
  when he grows while the Vault is open, is refused before paying.
- **ViiBR Vault post:** pictures only (Myra, 2026-12-12). The next life loop
  tick deletes the five shelves with menus, posts her four shelf pictures
  and edits the first post to say where to shop. `ShelfMenu` and the
  `cogs.shop` extension are gone; chat there is told the post is "just for
  window shopping".
- A Vault page left open over a restart answers with the same "menu closed"
  line as the other menus (`ClosedPage` in `cogs/menus.py`).
- FAQ: the Vault, snack, magazine, gift, limit, medicine and "Where does
  Wisp live" answers. **Staff: run `/wispadmin faq` to post them.**
- README: the menu, Vault and Studio sections, which still described the
  Interaction post.
- Tests: gift, snack, badge and magazine tests open the Vault through its
  front page; new tests for turning pages, the front page's wants, gifts of
  another stage, and the pictures-only post.

## 2026-12-09 (/wisp menu replaces the INTERACT post)

- **Asked:** Myra found it awkward to feed, poke, shop and play in a Studio
  post away from the chat. She asked for a slash command that drops the
  buttons right in the channel, and for the INTERACT post to go.
- New member command `/wisp menu` (`cogs/interaction.py`): it posts Myra's
  six lines, each with its button (Feed, Poke, ViiBR Vault, Snack Pack,
  Games, Lunchbox), as one Components V2 message where it was typed. It
  pings nobody. Every button keeps its old custom id, so menus already
  posted and presses after a restart still work, and each press is still
  answered only to the presser.
- Where it shows is shared with `/wisp lunchbox` (`show_where_asked` in
  `cogs/channels.py`, one helper for both): in the channel where it was
  asked; only to the member inside a Studio post; in the House (with a
  private "Wisp's menu is open in #house") when asked in the track drop.
- The INTERACT post is retired. The first `/wispadmin setup` or Studio
  check after this release unpins it, then locks and archives it, so its
  old buttons stop and it sinks out of sight. Staff may delete it by hand.
  The `interaction_thread_id` setting is cleared after that, so it is done
  once; a failure is reported in the House once. The
  `interaction_message_id` column stays in the database, unread.
- The Status post takes the forum's one pin back (`pinned_post=True`). The
  old post loses its pin first, since Discord pins one post per forum.
- Everything that said "the Interaction post" now says `/wisp menu`: the
  meters-dropped notice, the TV wish, the Vault card's intro, the "menu
  closed when Wisp restarted" line and the docstrings. The status card line
  is now "Type /wisp menu in #house to feed, shop and play!", and its
  button is **WiSP's House**, a link to the House (no button before staff
  set a House).
- The boards no longer watch the old post. The `studio_ensured` event and
  the code that drew the INTERACT card are gone.
- FAQ: the join and check-on-him answers, the Vault, Snack Pack and Rhyme
  Duel answers and the sample card point to `/wisp menu`.
- Tests: new `/wisp menu` tests (posted where asked, House from the track
  drop, private in the Studio); five tests for closing the old post (unpin,
  lock and archive; once only; unpinned before Status is pinned; already
  deleted; failure reported once); pin tests now check Status.

## 2026-12-09 (Race board: the turn on top, and who is still picking)

- **Asked:** players found the race confusing: the countdown was hard to
  find, and nobody could tell whose turn it was or whether it was turn
  based. Myra OK'd putting the turn on top with a list of who still has to
  pick.
- The board message now has text above the board (`turn_header`):
  "### Turn 3 of 20 ・ everyone picks a move ・ ends <countdown>" in big
  heading text, with the race's other languages as small lines, then
  "・Still picking:" and the racers who haven't picked, in their colors. Once
  all have picked it says "・Everyone has picked!". Racers sitting out,
  waiting on their shot or out of the race are never listed, matching who
  the turn waits for (`game.can_move`).
- The line updates each time a racer picks a move (`_refresh_header` edits
  only the text, inside the race lock so edits land in order). It pings
  nobody. When the race ends the text goes and only the final board stays.
- The old "**Turn N** ends ..." line is gone from the embed
  (`turn_ends` replaced by `turn_header`, `still_picking`, `all_picked` in
  English, Spanish and French).
- Tests: 5 header tests; the board-length tests now look for the sitting
  out line instead of the old turn line, and the all-English fallback test
  uses 48 news lines (the shorter board fits 40 now). Race tests: 173 passed.

## 2026-12-08 (Race joining is 5 minutes; a Start now button)

- **Asked:** Myra asked for 5 minutes to join every race (was 10, her
  2026-12-07 pick) and a Start now button on every race, which anyone can
  press once 3 players have joined.
- `RACE_JOIN_TIME` is 5 minutes, for scheduled races and `!wisp race`. A
  test race (`!wisp racetest`) keeps its 2 minutes. The last call still
  comes a minute before the start.
- The invite has a blue **Start now** button next to Join
  (`StartNowButton`, custom id `wisp:race:start:<race>`, registered so it
  works after a restart), labeled "Start now ・ Empezar ya ・ Commencer".
  With enough racers (3, or 1 for a test race) it moves the join deadline
  to now and tells the presser "The race is starting!"; the next race tick
  (3 seconds) starts the race as if time had run out. With fewer it says
  privately how many are needed and how many joined, and the race keeps
  waiting. After joining closes it says joining is closed. Answers are in
  the presser's Rhyme Duel language, like Join.
- **FAQ:** the race answer says 5 minutes and mentions Start now. Only
  picture `09_games_4.png` changed. The FAQ thread updates when staff run
  `/wispadmin faq`.
- Tests: 7 new Start now tests, a label test, and the template test checks
  a Start now id isn't read as a board button.

## 2026-12-08 (Lonely tags the Caretakers; an on/off switch under every tag)

- **Asked:** Myra wants WiSP to tag the Caretakers when he's lonely too, and
  a button under every post that tags them to turn the pings off, working
  as an on/off switch (press again to turn them back on).
- The lonely post now starts with the helper role and pings only it (not
  for a staff test life). Hungry, fading and sick still ping nobody
  (`_CALLS_CARETAKERS` in `cogs/announce.py`).
- Every House post that tags the Caretakers (mess, tantrum, lights off,
  lonely, a new TV episode) gets a gray "Caretaker pings on/off" button,
  after the post's own button. Pressing it flips the presser's own help
  pings, the same as the board's button, and tells them privately which way
  they went. The shared post's label never changes. It's a persistent
  button (`CaretakerPingsButton`, custom id `wisp:caretakerpings`), so old
  posts keep working after a restart. Built by `with_caretaker_pings` in
  `cogs/studio.py`, so announce, chores and gifts can add it without an
  import loop.
- The board button and the switch share one flip (`_flip` in
  `cogs/help_pings.py`).
- When a chore ends, its post loses its buttons as before, the switch
  included.
- Texts that list what pings the role now include lonely and new episodes:
  "Help pings are on" and the `!wisp helperrole` reply.

## 2026-12-07 (Episodes are bought: WiSP begs for each one)

- **Asked:** Myra: episodes must be bought so people even know about them,
  and WiSP is supposed to request them, obsessed like people get over their
  favorite shows. Buying the TV Shows item gives the next episode. She
  confirmed one episode per stage (6 stages, 6 links).
- Nothing airs on its own anymore: growing up plays no episode
  (`_next_episode` is gone from `cogs/announce.py`).
- TV Shows stays in the ViiBR Vault while an episode is due: one per stage,
  the next one of his stage's show he hasn't seen (`due_episode` in
  `wisp/gifts.py`; Llama Brain while little, Zephyrine Show once grown). A
  stage nobody bought one at skips no episode. Once this stage's is bought,
  the Vault takes TV Shows away until he grows; a stale menu gets "Wisp
  already watched this stage's episode."
- Every kept TV Shows plays its episode in the gift post, tags the
  Caretakers and is pinned (`_episode_line`, `_pin_episode`, moved to
  `cogs/gifts.py`). His reaction is a new fan line (`Moment.EPISODE_KEPT`,
  6 lines) instead of the usual gift line.
- At each new stage with an episode due he asks: the old TV wish before his
  first TV Shows of the life, then a begging line (`Moment.EPISODE_WISH`,
  6 lines) plus "Wisp wants episode N of <show>."
- His chat prompt now says he's obsessed with his shows and begs for TV
  Shows to get the next episode, still never making up what happens.
- A second TV Shows no longer finishes the Tech collection again (no double
  collection bonus).
- Removed `skipped_stages` (`wisp/life.py`): nothing uses it now.
- Live life 5 (Rockstar): TV Shows kept as an Adult (episode 1); episode 2
  aired on its own under the old rule. Under the new rule his Rockstar
  episode is still unbought, so the next TV Shows plays Zephyrine episode 2
  again.

## 2026-12-07 (New TV episodes tag the Caretakers)

- **Asked:** Myra wants members alerted to each new episode, since they'll
  be quizzed on the shows. She picked tagging the Caretakers (the helper
  role) over pinging everyone.
- Every new episode post now starts with the helper role and pings only it
  (and, on the gift post, the giver too). That covers both places an episode
  airs: growing into a stage, and episode 1 inside the "kept your TV" gift
  post.
- Fixed a gap in the pin change below: episode 1 airs in the gift post, which
  was never pinned. It is now pinned like the others (`pin_episode`, now
  public in `cogs/announce.py`, used by `cogs/gifts.py`).
- A staff test life (`!wisp testlife`) neither tags nor pins, so a test can't
  take a real episode's pin.
- `help_ping_role` moved from `cogs/help_pings.py` to `cogs/studio.py` next
  to `helper_role`: announce can't import help_pings without a loop. The
  "Help pings are on" message now mentions new TV episodes too.
- Live check (read-only database query): this life got the TV as an Adult
  on Dec 6, so Zephyrine Show episodes 1 and 2 have aired. Both went up
  before pinning existed and are not pinned.
- Tests: 4 new (episode post tags and pins, test life doesn't, gift post
  tags the role, a non-TV gift isn't pinned).

## 2026-12-07 (WiSP pins each TV episode in the House)

- **Asked:** Myra asked that WiSP pin his TV shows so people can find them
  to watch for the quiz. She picked pinning each "Now on Wisp's TV" post
  over one TV Guide post with all six episodes, so members only find the
  episodes he has actually watched.
- When he grows and his TV plays the next episode, the House post is now
  pinned (`_pin_episode` in `cogs/announce.py`).
- Each episode keeps one pin: WiSP's older pinned post with the same
  episode link, from an earlier life, is unpinned first, so a new life
  doesn't pile up duplicates. At most six TV pins, one per episode.
- A pin Discord refuses is reported as an error; the episode post stays.
  Setup already asks for Pin Messages in the House.
- Tests: 2 new pin tests; the fake House's posts can now be pinned. Announce
  153 passed. flake8, black, isort clean; `mypy --strict` clean for the bot.

## 2026-12-07 (Staff help menu on bare !wisp)

- **Asked:** Myra asked for a help menu she can open with a bang command,
  plain text for now (a .png header may come later).
- Bare `!wisp` from staff now posts the menu: every staff command grouped
  (Setup, WiSP, Members, Races and tests, Slash commands), how to type it
  and a few words on what it does. Members get no answer, as before. An
  unknown `!wisp <word>` from staff gets the menu too, in place of the old
  comma list of command names (`command_list`, removed).
- How to type each command comes from the command's own `usage`, so it
  can't drift; the words are written in `cogs/staff.py` (`_MENU`). A test
  fails when a staff command is added without a menu line, or when the menu
  grows past one message (it is 1,814 of 2,000 characters now).
- A menu Discord refuses to post is reported in the channel.
- Tests: staff and app 169 passed. flake8, black, isort clean;
  `mypy --strict` clean for the bot.

## 2026-12-07 (Race songs go to the winner's locker and Jam Space; FAQ says 10 minutes)

- **Asked:** Myra asked that the songs Wisp makes for race winners go to his
  Jam Space and to the winner's private thread, and that the FAQ say 10
  minutes.
- Before, the song link was posted only in the Music Fest Races thread. Now
  `deliver_song` also posts it in the winner's storage locker (pinging them,
  same line as the Races thread) and in Jam Space, pinging no one:
  "♪ @winner won the Music Fest race, so Wisp made them a song: <link>"
  (`jam_song`, with Spanish and French lines like the rest of the race).
- Each place is posted on its own: a locker that can't be opened (the winner
  never opened /wisp board) or a Jam Space that can't be reached is reported
  as an error, and the other places still get the song. A winner who left
  the server gets no locker post.
- **FAQ:** the race answer now says the Caretakers are tagged 10 minutes
  before the start and once more a minute before, that Join works until it
  starts, and where the song is dropped. The FAQ pictures are re-rendered;
  the ones after the race answer changed only because the page got longer.
  The FAQ thread updates when staff run `/wispadmin faq`.
- Tests: 4 new delivery tests. Race cog 76 passed, race and race text 83
  passed. flake8, black, isort clean; `mypy --strict` clean for the bot (the
  only errors are in the art scripts under ASSETS).

## 2026-12-07 (Race joining opens 10 minutes early, with a last call)

- **Asked:** Myra asked that the race ping people once with "Race starts in
  10 minutes!" and again with "Race starts in one minute!". She picked
  opening joining early over adding warnings before the 2-minute join.
- Joining now lasts 10 minutes (`RACE_JOIN_TIME`, was 2). The invite pings
  the Caretakers as before and now leads with "Race starts <countdown>!", a
  Discord timestamp that reads "in 10 minutes" and counts down.
- **Last call:** a minute before the start (`RACE_LAST_CALL`) the House gets
  one more Caretaker ping: "Race starts <countdown>!", how many have joined
  and how many are needed, and a link to the invite. There is one per race,
  and none if the race is already full. It is saved in the new
  `races.last_call_message_id` column, so a restart doesn't ping twice.
- **My call:** a staff test race (`!wisp racetest`) keeps a 2-minute join
  (`RACE_TEST_JOIN_TIME`) and still pings nobody. Its last call posts
  without a ping, so it can be checked.
- The scheduled start is still random inside its window, ending at least 10
  minutes before the window closes, so the race fits.
- Not changed: `DOCS/wisp_faq.html` still says "press Join within 2
  minutes". That's left for Myra.

## 2026-12-07 (The Studio shows as a list)

- **Asked:** Myra asked that the Studio forum default to list view, not
  gallery (gallery was her call on 2026-10-31).
- Setup now makes list view the Studio forum's default layout
  (`_show_as_list` in `cogs/studio.py`, was `_show_as_gallery`), once, and
  turns a gallery Studio into a list. A failure, such as a missing Manage
  Channels permission, is still posted in Wisp's House. The live forum was
  switched by hand the same day so it doesn't wait for the next setup.

## 2026-12-05 (Wisp asks for his TV each stage, no Leaderboard banner)

- **Asked:** Myra said Wisp kept refusing the TV Shows gift and nobody had
  seen any of the shows, with him almost a Rockstar. She asked that he
  request a TV show once per stage cycle. She also asked to take the
  banner off the Leaderboard card in its thread, like `/wisp board`.
- **Why he refused it:** every gift was a 50/50 roll, and after any Tech
  gift the whole Tech shelf closed for the UTC day, so the TV got about one
  coin flip a day.
- **The request:** each new stage (hatching, growing up, growing old) ends
  with Wisp asking the House for TV Shows (`Moment.TV_WISH`, six lines),
  plus a line saying to give them with the Vault button on the Interaction
  post and he keeps them for sure, with his stage's TV picture. He asks once
  even when he grew twice at once, and stops once he has kept the TV this
  life. `_ask_for_tv` in `cogs/announce.py`.
- **Sure keep:** the gift he asks for (`WANTED_GIFT = "tech_tv"` in
  `wisp/rules.py`) is always kept: no roll, and the daily limit of kept
  gifts does not count. `decide` now takes the gift. The Tech shelf still
  closes for the day after any Tech gift.
- **Banner:** the Leaderboard card in its thread has no header picture now
  either (`HeadedCard.header` can be None). The card there swaps to the new
  look the next time the leaderboard changes.

## 2026-12-04 (No banner on /wisp board)

- **Asked:** Myra asked to remove the Leaderboard banner picture from the top
  of `/wisp board`.
- `/wisp board` now sends its card with no header picture; the card's own
  LEADERBOARD title line opens it. `send_framed` and `framed_layout` take a
  header of None for a menu with no picture.
- The Leaderboard card posted in its Studio thread is unchanged and still has
  its banner.

## 2026-12-04 (Cleanup gifs, who is out of the race, the race in the FAQ)

- **Asked:** Myra asked Claude to go over Wisp alone and do the half of the
  open items that need no decision from her.
- **Cleanup gifs (Myra, 2026-11-28):** when someone cleans up his mess, the
  post swaps the mess picture for his stage's happy gif: Baby `babybounce`,
  Child `childthumbsup`, Teen `teenrocknroll`, Adult `adulthumbsup`,
  Rockstar `rockstarpeace`, Old Fogey `oldfogeythumbsup`
  (`CLEANED_GIFS` in `wisp/rules.py`, `cleaned_gif` in `cogs/assets.py`). A
  missing gif leaves the picture as it was. The gift gif (`babybounce2` for
  a Baby) is not built yet: where it goes is still Myra's call.
- **Race (surjikal's report):** a racer the landmine knocked out still saw
  Forward, Gamble and Wait and wondered if the game was waiting on them.
  The board now has a line "Out of the race, Sabotage only: ..." (in the
  race's other languages too). Discord cannot hide buttons from one person.
- **FAQ:** a new question, "What's the Music Fest race?" (schedule, joining,
  the moves, Bonus and Sabotage, the landmine and rat tiles, the end). The
  Games pictures are re-rendered from `DOCS/wisp_faq.html`, which also
  brings in the Rhyme Duel languages, Wisp's Craving and rooms; Games is 5
  pictures now (`cogs/faq.py`). The other sections were already current.
  Staff run `!wisp faq` to repost them.
- **Tests:** the old mypy errors in `tests/test_life.py`, `test_story.py`,
  `test_drawings.py`, `test_menus.py` and `test_lifetester.py` are fixed;
  `mypy --strict .` is clean outside the local race drawing scripts. The
  lifetester fix keeps calling the command's function with the cog (the
  tests never add the cog to a bot, so calling the command itself lost it).
  `tests/test_studio.py` knows the FAQ is 46 pictures now.
- **Docs:** `DOCS/ArtToMake.md` lists what is really still missing: mood
  gifs (happy, confused, sus, cocky, sleepy, surprised, gg) for Baby,
  Child, Rockstar and Old Fogey, and a cry gif for Child.

## 2026-12-03 (The race in French and Spanish)

- **Asked:** members who speak French or Spanish should get the race in
  their language, using the Rhyme Duel language they picked.
- **Which languages:** when joining closes, the race takes English plus the
  Rhyme Duel language of every racer who picked Español or Français
  (`cogs/race.py` `race_languages`). It is saved in the race's state
  (`Race.languages`), so a restart keeps it; a race saved before this is
  English only.
- **Buttons:** Join always reads "Join ・ Unirse ・ Rejoindre". The board's
  buttons show English, then the race's other languages on the same line,
  such as "Forward ・ Avancer"; a word the same in two languages shows once.
- **Races thread:** every line Wisp writes there (the start ping, the
  board's news and turn lines, the snitch deal ping, the tie flips, the
  winner, the song) is English with the other languages as smaller `-#`
  lines under it; the footer legend has a line per language. A board too
  long for Discord's embed limit falls back to English for that redraw.
- **Private answers** to Join and the race buttons, and the private Stay
  quiet and Rat buttons, are in the presser's own language only.
- **Stays English:** the House invite text, the missed-the-Fest post, the
  winner shout-out, FINISH and START, errors.
- **Code:** all race words are in `wisp/race_text.py` (`RaceText` per
  language, like `wisp/duel_text.py`); `wisp.race.describe` takes one.
  Tests in `tests/test_race_text.py`, `tests/test_race.py` and
  `tests/test_race_cog.py`. Spec: the race design's "Languages" section;
  plan: `DOCS/plans/2026-12-03-race-languages.md`.
- **FAQ:** the Rhyme Duel bullet says the pick also sets the race's
  language (HTML only; the pictures are already behind it).
- **To check in Discord:** that `-#` small lines render inside the board
  embed. If they show as plain "-# " text, that is a one-line change.
- **Test fix found on the way:** `tests/test_shop.py`'s bot had no
  `beta` repo, so buying a gift from the Vault failed once gifts began
  counting as beta testing. It has one now. Full suite: 6,139 pass.

## 2026-12-03 (Read a Suno answer that has a note after it)

- **Found:** race 22's winner got "Error in making the race winner's song:
  ProviderError: audio-create: {...status: submitted}This ma...". Suno
  had made the song (two clips) but sent its answer as the JSON and then a
  sentence; Wisp glued the two into one text that is not JSON and called
  the song failed.
- **Fix:** a Suno tool answer is the first text that starts with a JSON
  object, whatever follows it (`ai/suno.py` `_first_object`), for every
  tool: audio-create, audio-wait and account-usage. Tests in
  `tests/test_suno.py`.
- **Race 22:** its song is set back to making once this is live, so the
  winner gets it; the same request key hands back the song Suno already
  made, with no second charge.

## 2026-12-03 (Wisp keeps two gifts a day)

- **Gifts:** he keeps up to two gifts a UTC day instead of one
  (`GIFTS_KEPT_PER_DAY`). After two, the Vault shows "Wisp already picked
  his treasures today..." and any more go back ("Wisp already kept his gifts
  for today"). Only gifts he passed on raise his chance of keeping the next
  (`like_chance`), so a kept one no longer counts as a pass.
- **Lines:** his GIFT_FULL lines say treasures and presents, plural.
- **FAQ:** "He keeps at most two gifts a day"; only `04_lunchbox_3.png` is
  re-rendered. The other pictures are still older than `DOCS/wisp_faq.html`
  (Rhyme Duel languages, Craving and Rooms were never rendered), so they
  were left alone; re-rendering them makes Games 4 pictures, and
  `cogs/faq.py` `FAQ_SECTIONS` would need that.

## 2026-12-03 (A race invite a restart cut off is posted after all)

- **Found:** `!wisp race` at 18:42 UTC answered "The race invite is going
  up in the House" but no invite went up. The deploy of the schedule change
  restarted Wisp just after the race went to joining and before its invite
  was posted; with no invite nobody could join, and it was called off at
  its deadline ("0 joined", race 9).
- **Fix:** a joining race with no saved invite now gets its invite posted
  on the next tick, with the whole RACE_JOIN_TIME again
  (`cogs/race.py` `_post_lost_invite`). With no House it is skipped.

## 2026-12-03 (One race an evening, Europe and America taking turns)

- **Schedule:** the Music Fest race runs once an evening instead of twice a
  UTC day, taking turns: a Europe evening (18:00-21:00 UTC), then an
  America evening the next day (00:00-03:00 UTC, the UTC day after). Every
  other UTC day from 2026-12-03 runs both windows and the days between run
  none, so races are 18 or 30 hours apart instead of 6 or 18
  (`RACE_EVERY_DAYS`, `RACE_FIRST_DAY`, `cogs/race.py` `is_race_day`).
- **`!wisp race`:** a real race staff start is that evening's race. A
  scheduled race due within 12 hours after it is skipped, noted "staff
  started this evening's race already" (`RACE_STAFF_COVERS`,
  `RaceRepo.last_staff_start`). Test races, and staff races skipped or
  called off, don't count. `!wisp racetest` is unchanged.

## 2026-12-03 (Setup names a channel Wisp can't see)

- **Found:** the Poke Wisp button stopped working because the saved House
  was an old channel (1563693152882262026) Wisp can no longer see; the live
  House is 1574350935499604109. Redoing setup with the old channel only
  got the usage line back, which hid why.
- **`!wisp setup` (and any staff command):** a channel argument Wisp can't
  see, or one that was deleted, now gets "Wisp can't see #channel. If it's
  the right channel, give Wisp View Channel there, then try again." instead
  of the usage line. A channel of the wrong kind, or words that name no
  channel, still get the usage line (`cogs/staff.py` `unseen_channel`).
- **`/wispadmin setup`:** the same line, privately, instead of "That didn't
  work" and a public error post.

## 2026-12-02 (Wisp's Music Fest race)

- **The race:** twice a UTC day, in a random moment of 18:00-21:00 and
  00:00-03:00, an invite goes up in the House main channel, pings the
  Caretaker role and counts down 2 minutes with a **Join** button. Each
  joiner gets a color (up to 8). Fewer than 3 calls it off: nobody gave
  Wisp a ride, so he missed the Fest (his stage's cry gif). Otherwise the
  racers are tagged in the **Music Fest Races** thread off the House, made
  once and reused (`race_thread_id`), and race on one board redrawn every
  turn. The design is `DOCS/specs/2026-12-02-music-fest-race-design.md`.
- **When it runs:** Teen through Old Fogey, alive, not frozen, with the
  House and Caretaker role set and at least RACE_SONG_CREDITS Suno credits.
  Asleep at the start, it waits for his nap to end if that is still in the
  window. A race that can't run is skipped, with its reason saved.
- **Turns:** Forward, Gamble or Wait; a Bonus on about 1 turn in 3;
  Sabotage once someone is close to the finish; a hidden landmine and two
  rat tiles with the snitch deal. Turns 1-6 last a minute, then 30 seconds,
  20 at most, and end early once everyone has chosen. A tie is settled by
  Wisp's coin flip (Myra's coin art).
- **The prize:** the winner is posted with Myra's Fest arrival gif, then
  Wisp makes them a song on his own Suno account and posts its link. The
  request carries the race as its key, so a retry after a restart never
  pays twice. A failure is posted as a plain-text error.
- **The one embed:** the race board is the only embed Wisp uses (Myra's OK,
  2026-12-02), with the landmine, rat and sabotage gifs Claude drew.
- **Staff:** `!wisp race` starts a race now with every check but the clock;
  `!wisp racetest` starts a test race with no checks, no ping, one racer
  enough and no song.
- **Built as:** `wisp/race.py` (the rules, tested on their own),
  `db/races.py` and the `races` table (each race's whole state, so a restart
  picks it up mid-turn and every button keeps working), `ai/suno.py`
  (Wisp's Suno client, which `tools/suno_login.py` now shares) and
  `cogs/race.py` (the schedule, invite, thread, turns and prize, on its own
  3-second loop).

## 2026-12-01 (Every stage naps on camera in his lamp)

- **Sleeping gifs for every stage:** Myra's gifs of Wisp asleep in his lamp
  bed (Baby and Child in their lanterns) live in `ASSETS/naps` as
  `<stage>sleep.gif`. The nap post and the "House has gone quiet" post show
  his stage's one, so Teen, Adult, Rockstar and Old Fogey get a picture for
  the first time (`nap_image` in `cogs/assets.py`). NAP_STAGES is gone, and
  the old `moments/nap.gif` is no longer used.
- **Wake-up fallbacks:** a poke that wakes him shows his stage's video,
  else his annoyed gif, else his sleeping gif.

## 2026-12-01 (A wake-up video for every stage, and he knows his lamp bed)

- **Every stage has its video:** Myra's poked-awake videos for Baby,
  Child, Adult, Rockstar and Old Fogey join the Teen's in `ASSETS/wakeups`
  (Baby and Child sleep in little lanterns). Checked: each has its picture
  and its sound.
- **He knows his bed:** every stage's prompt tells him his bed is a little
  kerosene lamp he naps curled up in (`_BED_NOTE` in `wisp/voice.py`). The
  Lights off chore and its lines stay as they are.
- **Spec:** the Naps section says where he sleeps and that a poke that wakes
  him brings his stage's video.

## 2026-12-01 (Poked awake in his lamp, with sound)

- **Wake-up videos:** a poke that wakes Wisp from a nap now posts Myra's
  video of him asleep in his kerosene lamp bed, jolted awake with a boom and
  creepy music (`wake_video` in `cogs/assets.py`). They are mp4s in
  `ASSETS/wakeups`, named like the mood gifs (`teenpoke.mp4`,
  `teen-adultpoke.mp4`, numbered variants), and go out as videos so the
  sound plays. Teen has one so far; a stage without one still shows its
  annoyed gif, then the nap picture.
- **One picker for stage art:** the mood gifs and the wake videos share
  `_stage_file`, which reads Myra's stage-named files.

## 2026-12-01 (He speaks Spanish and French, "huh?" only when he's confused)

- **Spanish and French:** asked in Spanish, Wisp said he didn't speak it,
  then stuck to it when corrected. Every stage is now told he speaks
  English, Spanish and French fluently, like his Rhyme Duel, answers in the
  member's language and never says he can't (`_LANGUAGES_NOTE` in
  `wisp/voice.py`).
- **Skeptical means confused:** his `:wisp_skeptical:` face brings the
  confused "huh?" gif, but his prompt never said what the face meant, so he
  wore it for sass ("switching genres on me?"). A Teen or Adult Wisp is now
  told to use it only when he truly doesn't get what someone means, never for
  teasing, doubt or sass, the same way he saves `:wisp_shocked:` for happy
  surprises (`_GIF_FACE_USES` in `wisp/voice.py`).

## 2026-12-01 (Caretaker goes to feeders, drawings retry a dropped connection)

- **Caretaker is earned by feeding:** the helper role is given the first
  time a member drops a track that actually feeds Wisp (`give_on_feed` in
  `cogs/help_pings.py`, called from `cogs/feeding.py`), not when they open
  `/wisp board`. A track that doesn't feed him gives nothing, and a member
  who opted out of help pings is left alone. A failure to give the role is
  logged and never spoils the feed.
- **The board toggle is for feeders:** `/wisp board` shows the help pings
  button only to members who hold the role or have fed him a track
  (`board_toggle`); opening the board gives no role.
- **The backfill follows the same rule:** `!wisp helperrole` gives the role
  only to members who fed Wisp a track (`give_to_feeders`), skipping anyone
  who opted out. `track_feeder_ids` and `has_fed_a_track` in
  `db/activity.py` answer who has.
- **Drawings try a dropped connection once more:** when the image worker
  can't be reached at all (`ClientConnectorError`, as in Jon's drawing on
  2026-11-30), `ImageMaker.draw` waits IMAGE_RECONNECT_DELAY (5 seconds)
  and asks once more before reporting it. A refusal or a timeout is not
  retried.

## 2026-11-30 (His faces bring Myra's Teen and Adult gifs, GG after games)

- **New mood gifs:** Myra's Teen and Adult gifs, halved, in
  `ASSETS/wispmoods/gifs` as `teen-adult<mood>.gif`: confused, sus, cocky,
  happy, sleepy (two), surprised and gg. A gif named for several stages
  with dashes belongs to each of them (`mood_image`). Her full-size
  originals stay local in `gifs_full_size`.
- **Faces pick the gif:** the face he wears in a reply brings its gif
  (`_FACE_MOODS` in `cogs/pictures.py`): skeptical confused, meh sus, wink
  cocky, happy happy, yawn and sleepy sleepy, shocked surprised. They show
  with MOOD_TALK_PICTURE_CHANCE; a laughing face still always brings the
  lol gif, and angry, annoyed and crying still come first. A stage with no
  gif for that mood shows none.
- **Sus is annoyed too:** the sus gif joins the annoyed gifs for Teen and
  Adult (`_ALSO_SHOWN`).
- **Happy surprises only:** a Teen or Adult Wisp is told to save
  `:wisp_shocked:` for happy surprises, since its gif is a big smiling one.
- **GG after games:** a Teen or Adult Wisp ends every Rhyme Duel summary and
  every Wisp's Craving ending with the GG gif (`gg_art` in `cogs/games.py`).
- **Set aside:** the two looking-around gifs and the happy bounce stay
  unused in `ASSETS/wispmoods/old_sparks`.

## 2026-11-28 (His laughing face brings the lol gif)

- **The lol gif is his to send:** when Wisp puts his `wisp_lol` or
  `wisp_rofl` face in a reply, the answer always carries his stage's lol
  gif, with no MOOD_TALK_PICTURE_CHANCE roll (`_LAUGH_FACE` in
  `cogs/pictures.py`). The prompt is unchanged: he already picks his faces
  sparingly. Angry, annoyed and crying still come first, and being sick
  still shows no mood gif.

## 2026-11-28 (He laughs along, smaller mood gifs)

- **Laughing along:** when a member laughs at Wisp ("lol", "haha",
  "*giggles*"), his answer can carry his stage's lol gif even if his own
  words don't laugh (`talk_mood`/`talk_image` take what the member said as
  `heard`). Angry, annoyed and crying still come first, and the gif still
  shows only with MOOD_TALK_PICTURE_CHANCE.
- **Smaller gifs:** every mood gif in `ASSETS/wispmoods/gifs` is half its
  old width and height (about a third of the file size). Myra's full-size
  originals stay local in `ASSETS/wispmoods/gifs_full_size` (gitignored).

## 2026-11-28 (Beta testing button and 14-day idle check)

- **Join button:** `!wisp beta #waiting-room @role #feedback` saves the
  waiting room, the Beta Testers role and the bug reports and feedback
  channel, and posts (or edits) one plain post in the waiting room with a
  **Join beta testing** button (`cogs/beta.py`, custom id `wisp:betajoin`, so
  it survives restarts). Pressing it gives the role and starts the tester's
  14 days; a member who already holds it is told so. `!wisp beta off` clears
  the role: the check stops and the button says beta testing isn't open.
  @everyone is refused.
- **What counts as testing:** feeding a track, snacks and the free snack,
  medicine, gifts, chores, every Rhyme Duel (counted or not), starting a
  Craving and each guess, each Moody guess, a post in the feedback channel
  (threads and forum posts too) and a vote in any poll. Looking (board,
  leaderboard, Vault, status), chatting and poking don't count. Each is kept
  in the new `tester_activity` table (`db/beta.py`, `bot.beta`). The mark is
  the last write of each action, so a failed mark can never leave a feed,
  snack, gift or Moody guess half done.
- **Daily idle check:** once per UTC day per guild, Wisp takes the role from
  every tester (staff never) whose last testing and last join are both more
  than `BETA_IDLE` (14 days, `wisp/rules.py`) ago, with their first
  `/wisp board` as the fallback. They are back in the waiting room and can
  press the button again. Members are fetched one by one (no members
  intent); one who left is forgotten as a tester; a missing permission stops
  that guild's check and is reported once. No public announcement.
- **Storage:** new tables `beta_testers` and `tester_activity`; new settings
  `beta_role_id`, `waiting_room_channel_id`, `beta_button_message_id` and
  `feedback_channel_id`. A one-time data fix
  (`tester_activity_from_history`) fills `tester_activity` from what was
  already stored, so current testers aren't removed on day one. Data fixes
  can now name any table, not only `{lives}`.
- `help_pings._holds` is now `holds_role`, shared with beta testing.

## 2026-11-27 (/wisp gift, Wisp's TV in order, his favorite shows)

- **/wisp gift:** shows only the Vault's Gifts, privately, with the same two
  menus, so nobody has to scroll past the snacks to find them.
- **TV episodes in order:** each stage had one fixed episode, so a TV first
  kept as a Child played Llama Brain episode 2 and he never saw episode 1.
  `TV_SHOWS` in `wisp/rules.py` now holds Myra's two shows: Llama Brain for
  Baby, Child and Teen, and the Zephyrine Show for Adult, Rockstar and Old
  Fogey. A kept TV plays episode 1 of his stage's show; each time he grows,
  the House gets the next episode with that stage's TV picture, and growing
  into the grown-up show starts it at episode 1. An Adult who grows old
  without being a Rockstar skips no episode (`skipped_stages` in
  `wisp/life.py`). Gift attempts now store the
  stage he was at (`gift_attempts.stage`). The line names the show and
  episode over the link.
- **Live fix:** Myra's TV kept today as a Child played episode 2, so the
  keep was undone by hand: the attempt and its interaction were removed, the
  15 WC refunded and the 5 bond taken back (backup in
  `RECYCLING/tv_gift_undo_2026-11-27.json`). The TV is back in the Vault.
- **Favorite shows:** Wisp knows (from Teen on) that his favorite shows are
  Cat's Llama Brain and Zephyrine Show, by name only (from `TV_SHOWS`), and
  never makes up what happens in them.

## 2026-11-27 (Starter coins)

- **Starter coins:** coins were scarce (the newest players had 0 to 17 WC, and
  a gift costs 15). The first `/wisp board` now gives a member 30 WC
  (`STARTER_COINS` in `wisp/rules.py`), and Wisp says so. They go to the
  balance only, not to lifetime points, so the leaderboard is unchanged.
  `PlayerRepo.activate` adds them in the same update that records the first
  time, so a second board never pays again.
- **Back-pay:** the 11 members who had already opened the board got +30 WC
  by hand in the live database (backup in
  `RECYCLING/players_before_starter_coins_2026-11-27.json`).

## 2026-11-27 (Wisp speaks only for himself)

- **Speaking for members:** on 2026-11-27 Wisp answered Myra with a line
  written as her ("okay calm down wisp... i fed you!"). The rule against it
  sat in the middle of his personality, and the Baby never got it. It moves
  to the end of the reply rules (`_ONLY_WISP` in `wisp/voice.py`), which
  every talking stage and the goodbye get: he writes only what he says and
  does, never what anyone else says, does or thinks, and never answers for
  them. A new test checks each stage has it once.

## 2026-11-25 (Studio post names, the Interaction pin, Wisp's Suno sign-in)

- **Post names:** the seven Studio posts take Myra's names, each with a short
  note in small caps: `🕹️ | INTERACT (ᴘᴏᴋᴇ | ᴘʟᴀʏ | ꜱɴᴀᴄᴋꜱ | ʟᴜɴᴄʜʙᴏx)`,
  `🏆 | LEADERBOARD (ᴡʜᴏ ɪꜱ ᴡɪɴɴɪɴɢ)`, `🧡 | MEALTIME (ᴡʜᴀᴛ ᴡiꜱᴘ ᴀᴛᴇ)`,
  `📙｜WiSP FAQ (ʀᴜʟᴇꜱ | ɪɴꜰᴏ)`,
  `🛍️ | ViiBR VAULT (ꜱʜᴏᴘ ꜰᴏʀ ᴛᴏʏꜱ | ꜱɴᴀᴄᴋꜱ | ᴇɴᴛᴇʀᴛᴀɪɴᴍᴇɴᴛ)`,
  `☀️ | STATUS (ʜᴇᴀʟᴛʜ | ᴡᴇʟʟʙᴇɪɴɢ | ʟɪꜰᴇ ꜱᴛᴀɢᴇ)` and
  `⚡｜JAM SPACE (ᴡiꜱᴘ'ꜱ ᴍᴜꜱɪᴄ)`. Wisp's messages still call them by their
  plain names.
- **Pin:** the Interaction post is now the one pinned to the top of the forum
  in place of Status. Setup unpins any post that should not be pinned, and
  the posts are ensured in order, so Status comes off before Interaction goes
  on (Discord pins one post per forum).
- **Suno sign-in (groundwork):** new table `suno_auth` (one row) and
  `db/suno.py` hold Wisp's own Suno OAuth grant. `tools/suno_login.py`, run
  once on a PC with a browser signed in to suno.com as Wisp, registers Wisp
  as an OAuth client, stores the grant and checks it by listing the Suno MCP
  tools, spending no credits. Nothing in the bot uses it yet.

## 2026-11-25 (Help pings)

- **Helper role:** staff set it with `!wisp helperrole @role` (and clear it
  with `!wisp helperrole off`); @everyone is refused. Setting it gives it at
  once to every member who opened `/wisp board`, is still in the server and
  has not turned help pings off, and the answer says how many got it. A
  failure is posted where the command was used as
  `Error in giving the helper role: <Type>: <message>`; a Forbidden stops the
  rest. `!wisp setup` names the helper role, or says none is set or that it
  was deleted. Discord only notifies a role ping when the role allows anyone
  to mention it or Wisp has Mention Everyone, so both answers warn staff when
  neither is true for the helper role.
- **Pinged posts:** the mess, tantrum and lights off posts in Wisp's House
  start with the helper role and ping it, and only it. Every other House post
  (hungry, lonely, sick, stage, the cold and the rest) still pings nobody,
  and so does a staff test life. With no role set, or a deleted one, the
  posts are unchanged.
- **On the board:** opening `/wisp board` gives the member the helper role
  right away. A role Wisp cannot give is only logged and the board still
  shows. Its buttons end with **Stop help pings** or **Get help pings**, a
  persistent button (`wisp:helppings`) that takes the role off or gives it
  back, answered privately; the button is relabelled on the board to match.
  Members who stopped them are never given the role
  again by the board or the backfill until they press Get help pings.
- **Storage:** new `settings.helper_role_id BIGINT NULL` and
  `players.help_pings_off BOOL NOT NULL DEFAULT 0`, added to the live tables
  at startup.

## 2026-11-25 (Bigger rhyme dictionaries)

- **French** now knows every Lexique 3.83 word form (`wisp/data/lexique_fr.txt`,
  about 120,000 words; 46,076 known before, 129,380 now) and hears each one
  as Lexique's `phon` field says, mapped to the existing phones, so the
  spelling rules' slips are gone for them (`compte` rhymes with `raconte`).
  Words outside Lexique keep the rule reading; the whole-word table still
  adds its readings (`tous` is `tu` and `tus`). Perfect is still rime
  suffisante or better and slant rime pauvre or assonance. `goûtu` is not in
  Lexique, so it is still unknown.
- **English** keeps CMU and adds WikiPron's English (US) list for the
  35,434 words CMU lacks (`wisp/data/wikipron_en.txt`, IPA mapped to ARPAbet;
  stress on the last full vowel, as WikiPron has none). Its British-style
  vowels join the way CMU writes them: GOAT `ə ʊ` is OW (`accoast` rhymes
  with `coast`, `aikido` with `go`), and NEAR, SQUARE and CURE are IH R,
  EH R and UH R (`wayfare`/`chair`, `immure`/`pure`), while a two-syllable
  `-ia`, `-ial` or `-ual` stays two vowels. A CMU word is read exactly as
  before. `curr` is in neither, so it is still unknown.
- **Spanish** knows WikiPron's Latin American Spanish words too
  (`wisp/data/wikipron_es.txt`; 46,279 known before, 146,763 now), still read
  by the spelling rules.
- English loanwords (`love`, `game`) stay unknown in Spanish and French, by
  the same wordfreq test as before. Made-up words are still rejected, Wisp's
  own words are unchanged, and the accent maps reach the new words
  (`abatardi` reads as `abâtardi`) without losing any twin they had: an
  unaccented WikiPron or Lexique word keeps every accented twin (`titulo`
  is still `título` and `tituló`). The known and common word lists are
  byte-identical after the rebuild.
- New offline builder `tools/build_pronunciations.py`; raw downloads go in
  the gitignored `tools/raw/`. Credits and licenses (CC BY-SA 4.0 for the
  Lexique- and Wiktionary-derived files) are in `wisp/data/CREDITS.md`.
- The files load lazily on the first duel in their language: about 0.4 s
  and 35 MB for French (7 MB before), 0.2 to 0.6 s and 18 MB for Spanish
  (6 MB before), and 0.1 s and 5 MB for English, only once a word CMU lacks
  is played.

## 2026-11-25 (Fewer sick pictures, and Wisp knows a bought Craving snack)

- **Sick replies:** while he has Monster Pox or a cold, his answers to
  mentions and pokes (AI or canned) carry a sick picture only with chance
  `SICK_TALK_PICTURE_CHANCE` (0.35, new), not every time: the sneeze gif is
  big and got annoying. Otherwise the answer has no picture; a sick Wisp never
  shows a mood gif instead. The sick post in the House is unchanged.
- **More pox pictures:** Myra's `childpox.png` and `teenpox.png` join the
  pictures a Child's or Teen's Monster Pox replies pick from (new
  `POX_TALK_PICTURES`); his sick post and status card keep `sick_<stage>.png`.
  All five pox pictures were shrunk to sticker size, 320 by 320 (originals in
  RECYCLING).
- **Feeding the craved snack bought after losing:** the first time a member
  feeds Wisp the snack they bought the same UTC day after losing his Craving
  for it, his line says it is the one he was craving and they got it for him
  anyway (new moment `SNACK_CRAVING_BOUGHT`, six lines), even in his sleep. It
  counts once per bought round. A won one of that snack is eaten first and
  keeps the won line.
- **Storage:** new `cravings.fed_at DATETIME NULL`, added to the live table at
  startup.

## 2026-11-25 (Snacks picture back in the ViiBR Vault)

- The Vault post's snack shelf shows Myra's `VV_Snacks.gif` above the snack
  menu again, in place of its text line, so every shelf is a picture with its
  menu. It is its own message under the banner, so the banner stays alone in
  the first post.

## 2026-11-24 (Mood gifs)

- **Myra's mood gifs** (`ASSETS/wispmoods/gifs/<stage><mood>.gif`: angry,
  annoyed, lol and cry for each stage, with numbered variants such as
  `teenlol2.gif` picked at random) are wired in through one helper,
  `mood_image` in `cogs/assets.py`. A missing gif never breaks a post, and a
  new one (`childcry.gif`) is used as soon as it is on disk. `babycry.gif` and
  `teencry.gif` are copies of `moments/cry_baby.gif` and `moments/cry_teen.gif`.
- **Lonely post:** his stage's crying gif. `LONELY_PICTURES` is now only the
  fallback for a stage with none, so it holds just Child's `grumpy.gif`.
- **Tantrum post:** his stage's angry gif. `TANTRUM_PICTURES` is kept, whole,
  as the fallback: with the angry gif missing he shows his old tantrum picture
  for the stage, else the words and Scold button only.
- **Hungry and fading posts** show the annoyed and the angry gif (they posted
  words only before); the events now carry his stage.
- **A poke that wakes him** shows the annoyed gif, else the nap picture.
- **His answers to mentions and pokes** may carry a mood gif
  (`MOOD_TALK_PICTURE_CHANCE`, 0.35, new): angry while starving or in a
  tantrum, annoyed while cranky or with an open mess, crying while lonely, lol
  when the answer laughs (stretched laughs such as "lmaooo" and "hahaaa"
  count; the word "laugh" between two separate `*actions*` does not). A sick
  picture still wins; the egg shows none.
- The source videos (`ASSETS/wispmoods/*.mp4`, `ASSETS/wispmoods/mp4s/`) are
  gitignored.

## 2026-11-24 (Every menu in the Favorites style)

- **House style v4** (`DOCS/specs/2026-11-24-house-style-v4-favorites.md`):
  the status card, the ViiBR Vault (all three messages), the Snack Pack, the
  Leaderboard and the lunchbox now look like WiSP's Favorites. Testers found
  the v3 emoji frame (an edge emoji on every line, bar rows between
  sections) louder than the information.
  - A title line between two of Myra's bars (`# bar **TITLE** bar`), right
    under the header picture, which stays: WiSP STATS, ViiBR VAULT, SNACK
    PACK, LEADERBOARD. Headings keep Myra's spellings WiSP and ViiBR.
  - `## icon **NAME**` section headings, the icons `boing_bass`,
    `wisp_play`, `wisp_pause`, `wisp_stop` in turn.
  - Items are plain ` ・` lines; only the lunchbox keeps its large `### ・`
    lines. No edge emojis, no bar rows, no blank edge lines.
  - Every menu closes with the Favorites footer line and the site.
  - The status card's meters are two lines each (name, bar) between
    `** **` lines, as the Favorites' songs are. The day's facts and the
    buttons' hints sit under their own TODAY heading, before LIFE STAGE.
  - Lines are no longer wrapped by the bot: with no edge emoji on every row,
    Discord's own wrapping reads right. The 4,000-character fitting is kept.
  - With none of the style's emojis uploaded a menu is plain readable text;
    a missing one is simply left out.
- **One shared style helper**, `wisp.text.Frame` from `frame_of(bot.emoji)`,
  used by every menu and the lunchbox (its own title, heading and footer
  helpers are gone). The width estimates and the frame's line wrapping are
  removed with the v3 frame.
- **Short posts** (the rules post, the Rhyme Duel summary): the divider is
  the Favorites footer bar, the plain `SEPARATOR` without the emojis; the
  rules post still falls back to a blank line when the bar would not fit.

## 2026-11-24 (Talk as Wisp)

- **`!wisp say [#channel] <words>`** (staff): Wisp posts the words, and any
  pictures attached to the command, in that channel or thread, or where the
  command was used. Member mentions ping; @everyone, @here and roles never do.
  The command message is deleted afterwards.

## 2026-11-24 (Square Studio banners)

- **Myra's banners are square now** (1400 x 1400), since the forum gallery
  crops to a square. New names: `jamspace.png`, `faq.png` and
  `<stage>-status.png` (`oldfogey-status.png`) all in `wisp-studio-rooms/`;
  the `status/` folder and the plain `status.png` are gone.
- **A banner's upload name carries a fingerprint**, the first 8 hex digits of
  its SHA-256, so setup swaps a redrawn banner in even when its file name
  stays the same (`_upload_name` in `cogs/studio.py`).
- **An ended life keeps the banner of the stage he ended at**, since there is
  no plain Status banner any more.

## 2026-11-24 (Longer naps a poke interrupts)

- **Naps last 4 h 30 min** (`NAP_FOR`, was 1 hour), and the lights can go off
  for 4 hours of that (`LIGHTS_WINDOW`, was 55 minutes). The rules post reads
  `Lights off ... in 4 h`.
- **A poke no longer ends a nap.** It wakes him for 30 minutes (`WOKEN_FOR`,
  new), cranky for `CRANKY_FOR` as before: he answers mentions through the AI
  (not the sleepy lines), chimes in, takes snacks, gifts and medicine awake
  and plays games. Then he dozes off again for what is left of the nap. The
  nap keeps counting down while he is up; if it runs out first he stays up.
  A poke while he is up is an ordinary poke (Wellbeing and points as usual)
  and does not keep him up longer. Stored as `lives.woken_left` (counted
  seconds, an additive column, 0 on existing rows).
- **The lights post keeps its button when he is poked awake**: the lights
  keep their own window, and turning them off while he is up still counts.
  The old `woke Wisp up before the lights went off` edit is gone.
- **Status card:** while he is up the last line is `back to sleep`
  and a timestamp; the lights need reads `it's nap time: turn the lights off
  in his House`.
- **Tantrums with long naps:** with naps at 7am, 1pm and 10pm Pacific only
  about 25 minutes twice a day are outside a nap and the 4 h 5 min before
  one. If a UTC day ever has no such time, the quiet time before a nap
  halves until some appears, down to none (a tantrum may then run into a
  nap, which is skipped); if naps fill whole days, `next_tantrum` waits two
  days instead of crashing.
- **Spec:** the Naps section of `DOCS/wisp_tamagotchi.html` now describes
  the 4 h 30 min naps, the 4-hour lights window and a poke waking him for 30
  minutes. The rest of that page is still older than the code (it says Mood
  and 15-minute windows).

## 2026-11-24 (Moody phrases review fixes)

- **No stuck rounds.** The round now lives in `cogs.moody.moody_round`, a
  block around the whole answer: if the answer never went out for any
  reason (no AI answer, Discord refusing it, a database error while building
  the prompt, a cancellation), the round is deleted on the way out
  (`MoodyRepo.drop_unposted`), so it never blocks the next one for 30
  minutes. `abandon` and `drop_round` are gone.
- **No double phrase.** A long reply that already says the phrase near its
  start is cut without adding the phrase again.
- **Phrases need a word.** `/wispadmin moody add` refuses a phrase made only
  of punctuation or symbols ("♪ The phrase needs at least one word."), which
  would have matched every reply.
- **Tantrums and messes count.** An open tantrum or mess now makes Wisp
  moody too (`wisp.chores.is_open`), as the design asked.

## 2026-11-24 (Moody phrases)

- **Name that song.** Staff add song lines per stage (Child to Old Fogey)
  with `/wispadmin moody add`, `list` and `remove` (private, staff only,
  per server; `cogs/moody_staff.py`, a `moody` group under `wispadmin`). No
  phrases ship in the code: Myra writes them.
- **Wisp grumbles them.** When an AI answer or chime-in comes while he is
  hangry, lonely, sick, spoiled or cranky, and his stage has 3 different
  songs, a 25% roll (`MOODY_PHRASE_CHANCE`, once per `MOODY_PHRASE_GAP` per
  server, never the last phrase again) tells his AI to say one word for word
  (`build_prompt(moody_phrase=...)`). A reply that leaves it out gets it as
  its last line; a long one is cut, never the phrase, with room kept for the
  winner's line (`wisp/moody.py`).
- **The menu.** "♪ Name that song" under the answer offers that song and two
  others, shuffled (`MoodyMenu`, a persistent `DynamicItem`). Members who
  opened /wisp board get one guess per round; the first right one wins
  `MOODY_PHRASE_REWARD` (3) wisp coins, shuts the menu and adds
  "♪ <@winner> named it: Artist, Song (Year)", pinging only them. Rounds end
  after `MOODY_ROUND_FOR` (2 hours). Banned members are turned away too.
- **Storage:** new tables `moody_phrases`, `moody_rounds`, `moody_guesses`
  (`db/moody.py`, `bot.moody`). A round whose answer never went out is
  deleted, so it never blocks the next one.

## 2026-11-24 (Grumpy Wisp and Baby Wisp's swears)

- **He is openly pissed off when a need goes unmet.** The hangry, lonely,
  Monster Pox, cold, spoiled and cranky layers in `wisp/voice.py` lost their
  softeners ("a bit grumpy", "never blame", "never cruel", "you know you'll
  be fine"). He aims it at the neglect and the whole House, and hangry he
  calls out whoever shows up empty-handed. Never anyone's identity, looks or
  music, never slurs, and the persona's safety valve stays: drop it and say
  sorry if someone is really upset.
- **New feelings** (`Feeling`, from `feelings_of`): `STARVING` below
  `FADING_BELOW` Health, his angriest, right after the hangry layer;
  `LONELY` when Wellbeing is low but being hangry hides it from his mood, so
  both reach the prompt; `MESS` while a mess is open; `TANTRUM` while a
  tantrum nobody has scolded is going.
- **Swearing by stage.** The Baby swears only with Myra's baby swears
  (`BABY_SWEARS`, her spelling), furious but weird and wholesome; every Baby
  layer now uses them instead of "never swearing". The Child swears mildly
  (damn, crap, heck and the baby swears). From Teen on the real swearing
  gets more and harder when a need goes unmet. Teen, Adult, Rockstar (zen
  cracking into a diva) and Old Fogey (a cranky old-timer) each got a line
  on how their grumpiness sounds, and the Baby and Child got grumpy examples.
- **Annoyed pokes**: being lonely, cranky or spoiled now makes an annoyed
  poke likelier too, and the reasons add up (`POKE_LONELY_WEIGHT`,
  `POKE_CRANKY_WEIGHT`, `POKE_SPOILED_WEIGHT`; `poke_flavor` takes his
  feelings). An annoyed poke snaps instead of staying playful.
- **Angry canned lines**: the hungry, fading, lonely, Monster Pox, mess,
  mess left, cold, tantrum, tantrum missed and lights missed lines were
  rewritten angry instead of polite. New lonely lines for the quiet House, a
  fed track, a snack and a kept gift, so lonely no longer falls back to the
  happy ones there.
- **Review fixes.** The hangry and starving layers' "only a track calms you
  down" now ends with "unless someone is genuinely upset: then drop it and
  say sorry", so the safety valve still wins. A passed-on gift and a full
  lunchbox got lonely lines too (`_GIFT_PASSED_LONELY`,
  `_GIFT_FULL_LONELY`). The lonely poke and lonely fallback-reply lines were
  rewritten in the same angry-lonely tone (they were still mopey), and no
  lonely line may be polite.

## 2026-11-24 (Tantrums last four hours)

- **A tantrum stays open for 4 hours** (`TANTRUM_WINDOW`, was 1 hour) while
  there are few beta testers. Tantrums still never start during a nap or in
  the 4 hours before one, so the next nap cannot cut one short.
- **The rules post shows whole hours as hours**: `Scold a tantrum in 4 h`,
  `Lights off ... in 55 min` (`_short_span`).

## 2026-11-24 (One banner per post, Status banners by stage)

- **One picture per Studio post.** Discord shows two pictures in a post side
  by side, so each post's first message now carries only Myra's banner
  (`StudioThread.image` again, one banner). Setup replaces anything else
  there (`_set_banner`), including the art the last release put under the
  banners; the art stays in ASSETS for Myra's promos.
- **The Status banner follows Wisp's stage.** The Status post's first message
  shows only `wisp-studio-rooms/status/<stage>.png` (`status_banner` in
  `cogs/pictures.py`; any egg shows the egg's), swapped on each new stage,
  and the plain `wisp-studio-rooms/status.png` once his life is over. It no
  longer shows his stage, sickness, cold or ending art. Myra's
  `oldfogey.png` is renamed `old_fogey.png` to match the stage.
- **Removed:** `ending_image`, only the Status post used it.

## 2026-11-24 (Studio banners)

- **Myra's banners on every Studio post.** Each post's first message now
  carries her banner from `ASSETS/wisp-studio-rooms/` first, so the forum
  gallery shows the banners, then Wisp's art for it under it. The Status
  post's first message belongs to the status card (`cogs/status_card.py`,
  `STATUS_BANNER`): it shows the banner, then Wisp's live picture, so setup
  and the card no longer replace each other's pictures; setup gives Status
  none.
- **Fix:** `test_staff`'s setup answer now includes the storage lockers line
  added in the last release (the lockers work is stubbed there). `StudioThread.image` became `images`, a tuple in order.
  Files are uploaded as their ASSETS path with `_` for `/`, since
  `mealtime.png` and `interaction.png` exist in both folders.
- **Setup puts the pictures right.** A first post whose attachments are not
  those pictures in that order (none, only the old picture, another order)
  has them replaced (`_set_pictures`, was `_add_thumbnail`, which only filled
  a post with none). A picture file that is missing is left out. A failure is
  posted as `Error in adding the pictures to <post>`.

## 2026-11-23 (Lockers for everyone, the Interaction picture)

- **A storage locker for everyone who joined.** `/wispadmin setup` now makes a
  storage locker for every member who has run `/wisp board` and has none (or
  whose locker was deleted), skipping members who left the server
  (`ensure_rooms` in `cogs/rooms.py`, `PlayerRepo.activated`). It runs only
  when Wisp has every House permission lockers need; a failure for one member
  is posted and the rest carry on. Setup's answer adds
  `・New storage lockers: <n>`.
- **The Interaction post has a picture**, `ASSETS/thumbs/interaction.png`
  (Wisp with a game controller). Setup adds it to the existing post.

## 2026-11-23 (WiSP's Favorites)

- **The lunchbox is WiSP'S FAVORITES**, Myra's new layout
  (`DOCS/specs/2026-11-23-wisps-favorites-layout.md`), for `/wisp lunchbox`
  and the Lunchbox button: one Components V2 text message with no header
  picture, pinging nobody. `TOP {n} SONGS` (`FAVORITE_SONGS_SHOWN`, fewer
  when he has fewer), each `01 · NOV 13 — @member` over the song's name and
  `♫ listen here`; `FAVORITE SNACKS` (his favorite this life, then the one he
  ate most this life if different); `FAVORITE EMOJI`; `FAVORITE GIFTS` (this
  life's kept gifts as emojis on one line, trimmed to fit); her footer line.
  Missing app emojis are left out. The old gift collection lines are gone.
- **WiSP in headings.** Every frame heading spells him `WiSP` in capitals
  (`heading_case` in `wisp/text.py`), so the title is `WiSP'S FAVORITES`.
- **Song titles.** When he keeps a favorite, Wisp reads the song's name from
  the JSON-LD MusicRecording of its viibrmusic.com page (a share link at the
  song it redirects to; `WispBot/1.0`, within `VIIBR_RESOLVE_TIMEOUT`) and
  stores it (cut to `SONG_TITLE_LIMIT`). The Mealtime post names it. A
  favorite kept earlier is read the first time the lunchbox shows it. A page
  with no name leaves the song unnamed; one that cannot be read is tried
  again next time. Neither is an error post.
- **Snacks eaten are counted by snack** for the favorite snacks; snacks eaten
  before this release are not counted.
- **Storage (all additive):** `favorites.title VARCHAR(200) NULL`,
  `interactions.snack VARCHAR(20) NULL`.

## 2026-11-23 (The Interaction post and storage lockers)

- **The Interaction post.** A new Studio post, `🕹️ | Interaction`, holds the
  members' buttons: one Components V2 message of Myra's lines, each with its
  button on the row under it (Feed WiSP, Poke, ViiBR Vault, Snack Pack,
  Games, Lunchbox). The buttons keep their persistent custom ids, so presses
  work after restarts and on old status cards. ViiBR Vault jumps to the ViiBR
  Vault post, or opens the Vault privately before there is one. The card is
  drawn each time the Studio is ensured (setup included, through the
  `studio_ensured` event), edited in place, and posted again when it is
  gone. The post stays unlocked (a locked post's buttons don't work for
  members); member chat in it is deleted like on Status ("This post is just
  for buttons").
- **Status is only status.** The live status card's six buttons are replaced
  by one link button, **Interaction**, that jumps to the Interaction post; no
  button until that post exists. The card's line now reads "feed Wisp, shop
  the Vault and play: tap Interaction below!", and chat deleted from Status
  gets "This post is just for Wisp's status."
- Pointers that sent members to the Status post's buttons now name the
  Interaction post: the Leaderboard intro, the Wellbeing drop post and the
  "menu closed when Wisp restarted" answer.
- **Storage lockers.** Members' rooms are named `<name>'s Storage Locker`;
  an existing room is renamed the next time Wisp opens it (a failed rename is
  reported and the game goes on). Member-facing text says "storage locker":
  the welcome post, "Open /wisp board first so Wisp can give you a storage
  locker.", the busy and no-House refusals. Code names stay `room`.
- **Existing servers:** run `/wispadmin setup` once after deploy to make the
  Interaction post. Until then the status card shows no button.
- **Storage (additive):** `settings.interaction_thread_id` and
  `settings.interaction_message_id`.
- `shop_url` became `cogs.studio.post_url`, shared by both links.

## 2026-11-23 (Rhyme Duel in three languages)

- **The Rhyme Duel in English, Español or Français.** The first time a member
  starts a duel, Wisp posts a language picker in their room with three
  buttons, English, Español and Français, and frees the room at once. A press
  runs the same start as the command, so every refusal still applies; only
  once the checks pass is the language saved and the picker closed to a
  one-line note, before the duel starts. Only the member can press their
  buttons.
- **`/wisp play rhyme language:`** saves a new language and starts a duel in
  it. With no option, the saved language is used.
- **Spanish rhymes** are rule-based from spelling (`wisp/rhymes_es.py`):
  perfect is rima consonante, slant is rima asonante.
- **French rhymes** are rule-based from spelling (`wisp/rhymes_fr.py`):
  perfect is rime suffisante or better, slant is rime pauvre or assonance.
  Silent `-ent` verb endings come from the committed `silent_ent_fr.txt`.
- **Known words and accent maps.** Spanish and French accept only words in
  `known_words_<es|fr>.txt`, so nonsense is rejected, and
  `accents_<es|fr>.txt` lets members type without accents (`cancion`,
  `garcon`). An unaccented repeat of a used word counts as already used.
  Wisp's openers and answers come from `common_words_<es|fr>.txt`. All are
  built offline with `python -m tools.build_common_words <en|es|fr>`;
  `wordfreq` stays dev-only.
- **In the chosen language:** the opener and word line, Wisp's turns, his
  start and stuck lines, the verdicts and the score line.
- **The receipt and private replies stay English**, since their reasons are
  shared with feeding and the Craving.
- **One best score** per member across all three languages; scoring is the
  same in each.
- **English** plays as before. Input cleaning is a little wider in every
  language (NFC, curly quotes, edge punctuation such as `«hat»`).
- **Storage (additive):** `players.rhyme_language` (`VARCHAR(2) NULL`); NULL
  means the member has not picked yet.

## 2026-11-23 (Drawings in rooms)

- **Drawings in rooms.** A drawing Wisp makes for a member is posted in his
  House, as before, and in the member's room, pinging them. A room post that
  fails is reported in the House; the drawing still counts.

## 2026-11-23 (Rooms and Wisp's Craving)

- **Rooms.** Each member gets one private thread off Wisp's House, made the
  first time they run `/wisp board` (or on next use for earlier members),
  named `♪ <name>'s room` and renamed when Wisp learns their name. A deleted
  room, or one under an old House, is made again; an archived one is
  reopened. Nobody who has not run `/wisp board` gets a room: games refuse
  with "Open /wisp board first so Wisp can give you a room." and opening the
  Snack Pack posts nothing in a room. One game at a time per room.
- **The Rhyme Duel** runs in the member's room instead of a new public thread.
- **The Snack Pack in the room.** Opening it anywhere also posts it in the
  room and pins it, deleting the last one; it is posted again after a
  Craving win.
- **Wisp's Craving** (`/wisp play craving`, or Play then Wisp's Craving): a
  once-a-day snack guess in the room, 3 guesses (`CRAVING_GUESSES`), 5
  minutes without a guess loses (`CRAVING_TIMEOUT`). A win puts the snack in
  the Snack Pack free, marked as won, and feeding it gets his "you won this
  for me" line. Win or lose, a round raises Wellbeing and bond like a counted
  duel (`InteractionKind.CRAVING`). Wisp notes what he craved and whether
  they guessed it, and a loss followed by buying that snack the same UTC day.
  Idle rounds are ended by the life loop and announced in the room.
- **Storage (all additive):** `players.room_thread_id`,
  `players.room_pack_message_id`, `inventory.won`, and a new `cravings` table
  keyed `(guild_id, user_id, day)`.
- Setup's permission check gains Create Private Threads and Pin Messages.
- `cogs.craving` loads before `cogs.rhyme_duel`, which imports it, so its
  command is registered once; a test loads every extension in order the way
  discord.py does.
- **`/wisp feed`** opens the snack menu, as the Feed Wisp button on the
  status card does, wherever the other `/wisp` commands work.
- **New stage posts ping @everyone.** The hatching and new-stage posts in the
  general chat (the bot news channel) now start with @everyone and ping it.
  Wisp needs Mention @everyone in that channel. Test lives still post nothing
  there.

## 2026-11-23 (A track feeds each Wisp once)

- A track used to feed the server once, ever, so tracks fed to test lives
  could never feed a real Wisp. Now it feeds each Wisp once: reposting it
  to the same Wisp still does nothing, but a new Wisp can eat it again. The
  feeds table's unique key is now `uq_life_track (guild_id, life_id,
  track_key)`; startup adds it to the live table, then drops the old
  `uq_guild_track`. The refusal reads "that track already fed this Wisp."

## 2026-11-21 (The ViiBR Vault post, beta audit fixes, new FAQ pictures)

- **The ViiBR Vault post.** Wisp's Studio has a sixth post, `🛍️ | ViiBR
  Vault` (`cogs/shop.py`), built on Myra's shelf pictures in
  `ASSETS/gifts/VV_Store/`. Its first post is the Snacks shelf; the life loop
  posts the rest under it: the snack menu, the Tamagotchis and Tech shelf
  with its gift menu, the Alien Dolls and Books shelf with its gift menu, the
  Vanity Roles shelf with the badge menu, then the medicine and magazine menus
  and the Open my Snack Pack button. A pick makes the same purchase as the
  private Vault but answers only the member, with the result and their wisp
  coins; the post never changes. The menus keep working after a restart, and
  member chat in the post is deleted like on Status and the Leaderboard.
- The Status card's Vault button jumps to the ViiBR Vault post (before it
  exists it still opens the Vault privately). `/wisp vault` still works.
- New settings columns `shop_thread_id` and `shop_message_ids`.
- **Status card:** every bar line (Warmth, Hatching, Emerging, Health,
  Wellbeing) starts with the frame's edge, as in Myra's card of 2026-11-21.
  Bars are never wrapped, so a full bar stays one line.
- **Leaderboard versions** say `peak: Adult` (was `peak Adult`).
- **Wisp's lunchbox** shows his newest 3 favorite songs (was 10,
  `FAVORITE_SONGS_SHOWN`).
- **`!wisp roles add` and `remove`** take several roles at once, such as
  `!wisp roles add @Level 5 @Level 10 @Level 20`, since the server's Mee6
  level roles don't stack. A role typed twice counts once; a word that isn't
  a role is refused with the usage instead of being skipped.
- **Drawings:** the bond-tier, top-feeder and daily "I like you" drawings
  could never fire, because Wisp looked members up in a cache that is empty
  without the members intent. He now fetches the member from Discord.
- **Setup** says when no feeding role is set yet ("No feeding roles yet, so
  nobody can feed Wisp. Add one with !wisp roles add @role.").
- **`!wisp resetname`** posts a new Tell Wisp your name button for the member
  in his House, pinging only them, and says if it couldn't.
- **Rhyme Duels** are refused up front while Wisp is frozen; a freeze that
  starts mid-duel still keeps it from counting.
- **The leaderboard's Versions** leave out staff test lives.
- **FAQ pictures** are re-rendered from the current FAQ page by the new
  `tools/render_faq.py`: 43 pictures (was 35), with a new Chores, Colds and
  Medicine section and all six Talking questions. The old pictures are in
  `RECYCLING/2026-11-21-old-faq-pictures`. Wisp rebuilds the FAQ post by
  himself, since the count changed.
- **FAQ page fixes:** the egg needs 20 meal points (was 30), he answers each
  person at most once every 4 seconds (was 15), badges are live, and the
  status card sample shows a time instead of "Pacific".
- **README:** Manage Channels is in the permission list, `/wisp status` is
  gone, `events/farewell.gif`, and the unused `viibr_logo` emoji is dropped.

## 2026-11-21 (First-offense picture)

- A member's first offense now comes with Myra's picture of a let-down
  Wisp (`ASSETS/moments/banned.gif`, `FIRST_OFFENSE_PICTURE`), made from
  her video at 320x320 and 10 frames a second like his other moments.
  Later offenses stay text only. The FAQ already promised "a shaming
  picture" for a first offense; now it's true.

## 2026-11-21 (Burrito leaves the Studio)

- Wisp's Studio has five posts: setup no longer makes or updates
  "Burrito, Fairy God-bot". An existing Burrito post in Discord is left
  alone; staff can delete it by hand. Its pictures are in
  `RECYCLING/2026-11-21-burrito`.
- When Wisp isn't sure how the game works, or someone asks about his
  sickness, he points them to the Wisp FAQ in Wisp's Studio instead of
  Burrito.
- `Settings.burrito_thread_id` and the first-post updating it needed
  (`current_content`, `_update_starter`) are gone. The
  `settings.burrito_thread_id` column stays in the database, unread, since
  live columns are never dropped.
- The FAQ page, README and spec say so. The FAQ pictures still mention
  Burrito until they are re-rendered.

## 2026-11-21 (Fake links wording)

- The rules post says `・No fake links; staff strip points` (was "Fake
  links don't count"), and the FAQ, spec and design doc no longer promise
  that a made-up song link is refused. Wisp only checks that a link is
  shaped like a track page (share links are checked with viibrmusic.com),
  so a made-up song link still feeds him and staff strip the points.

## 2026-11-19 (Track Health follows the group, snacks get their own limit)

- A track's Health now follows how many members fed Wisp a track in the
  last 7 days (`track_health`, `ACTIVE_FEEDER_WINDOW`). He holds steady
  when half of them (`TRACK_SHARE`) each feed one viibrmusic.com track a
  day, so that track gives his day's Health loss (32) shared among half of
  them, kept between 2 and 20 (`TRACK_HEALTH_MIN`, `TRACK_HEALTH_MAX`).
  With 1 to 3 feeders it gives 20, with 5 about 13, with 8 it gives 8,
  with 13 about 5 (the old value), and from 32 on it gives 2. A Suno track
  gives a fifth of that. A small server can keep him alive with the same
  effort as a big one.
- Meal points, leaderboard points and wisp coins never shift: a
  viibrmusic.com track is still 5 of each, so a quiet server can't farm
  coins. Only his Health from a track moves. The egg and Monster Pox still
  count meal points.
- Snacks have their own daily limit (`DAILY_SNACK_CAP`, 15 of their meal
  sizes) apart from tracks (`DAILY_MEAL_CAP`, 15). Snacks never filled his
  Health, but they used to share the tracks' limit, so one ViiBR Wave
  stopped a member's tracks from feeding him for the day. Now they never
  do. The extra 15 while he has Monster Pox is for tracks only.
- At the snack limit he says `♪ Wisp is full of snacks from you today.
  Your tracks still feed him. Snacks reset at <time>.` At the track limit
  the reason now says "daily track limit".
- The rules post, the FAQ page, the spec and the README say so. The FAQ
  pictures still show the old limit until they are re-rendered.
- `meal_points_today` is split into `track_points_today` and
  `snack_points_today`; `track_feeders_since` counts the week's feeders.

## 2026-11-19 (Longer chore windows for beta)

- Members get an hour to scold a tantrum (was 15 minutes) and 55 minutes
  to turn the lights off at a nap (was 15). The lights window has to end
  before the hour-long nap does. Tantrums now keep an hour and five
  minutes clear before each nap, so one always closes before he dozes.

## 2026-11-18 (Team ViiBR price, new book covers, four gift collections)

- Snack prices match Myra's Snacks header: Cloud, Jelly and Juice Wave
  cost 6 WC (were 3) and Glitter Wave 6 WC (was 8). Glitter Wave is now
  under `FANCY_SNACK_COST` (8), so it gets the everyday snack lines; only
  the ViiBR Wave gets the fancy ones.
- The Team ViiBR badge costs 175 wisp coins, down from 250. Bandmate stays
  at 250.
- The Blue and Red Books' House pictures are Myra's new covers, so all four
  books now show a surprise cover when Wisp keeps one. Their Vault emojis
  stay the same.
- The Affirmation Cards, Jewels and Lunchbox Liners are gone from the
  Vault, leaving four gift collections: Alien Dolls, Books, Tamagotchis and
  Tech, 15 gifts in all. Their art is in `RECYCLING/2026-11-18-retired-gifts`.
  Gifts from them already kept this life stay in the database but no longer
  show or count.
- The Game Controller is gone from Tech, which is now the Tetris Handheld,
  the Arcade and the TV. A Tech set is complete at 3 of 3. Its art is in
  `RECYCLING/2026-11-18-retired-gifts` too; a controller already kept
  this life no longer shows or counts.
- The TV gift is now called **TV Shows**, to match Myra's Vault art. Its
  messages read "gave Wisp TV Shows", with no "a" (a gift's new `plural`
  flag in `wisp/rules.py`).
- The Welcotchi's House picture was a copy of the Hawaikotchi. It is now
  the pink Welcotchi from its Vault emoji; the old copy is in
  `RECYCLING/2026-11-18-welcotchi-copy`.

## 2026-11-16 (Tech collection and the Vault's gift lines)

- The Tetris collection is now **Tech**: the Tetris Handheld, an Arcade, a
  Game Controller and a TV. The I, L, T, S and Z Blocks are gone; their art
  is in `RECYCLING/2026-11-16-tetris-pieces`. Blocks already kept this life
  stay in the database but no longer show or count.
- The TV changes as Wisp grows: the Vault, the gift menu and the lunchbox
  show the TV of his current stage (`gift_tech_tv_<stage>`). When he keeps
  one, his House post attaches that stage's TV and links that stage's
  episode (`TV_EPISODES` in `wisp/rules.py`): Llamabrain for baby, child and
  teen, Zephyrine T. Weirdo for adult, rockstar and old fogey. A TV he passes
  on posts like any other passed gift, with no picture and no link.
- The Green and Orange Books' House pictures are Myra's new covers; their
  Vault emojis stay the same.
- In the Vault, each collection's name has its own line and its gifts go on
  the line under it, split by ・, as `Lunchbox Liners:` then
  `bird ・ butterfly ・ kitties ・ poppies`. A collection that is shut still
  says it on one line.
- The Vault is now three messages: snacks and medicine, then badges and
  magazines, then Gifts alone, which closes the box. With real emojis only
  five of the seven collections had room for their emojis in the second
  message; on their own all seven fit, about 800 characters under the
  limit, even under a note. Picking a collection or giving a gift redraws
  only the Gifts message, with the member's wisp coins at its top.
- Wisp's chat knows the TV emojis as his TV, at any stage.

## 2026-11-11 (Times in each member's own time zone)

- Every time Wisp tells members is a Discord timestamp, which each reader
  sees in their own time zone: the status card's `next nap` and `napping
  until`, the Rhyme Duel's nap refusal, the rules post's nap times, and when
  the daily meal and Rhyme Duel limits reset (was `00:00 UTC`; now the next
  UTC midnight as a time). Nothing says "Pacific" or "UTC" any more. The naps
  still follow the Pacific clock and every day is still a UTC day.
- The rules post is refreshed on the first tick of each UTC day as well as
  after a deploy, so its nap times follow daylight saving.
- Line wrapping counts a timestamp as one piece about as wide as "10:00 PM"
  and never breaks inside it.
- Fix: the emoji divider made the rules post about 2,180 characters, over
  Discord's 2,000, so the deploy's refresh failed with a 400 (posted in the
  Wisp FAQ) and the old post stayed. The rules post now uses the frame's
  divider only when the post fits, and a blank line otherwise, which is what
  it gets with the emoji frame. A few lines are shorter so the post still
  fits with every number at four digits and the longer nap timestamps:
  `Links in the track drop:`, `Tracks, games, snacks, gifts build it`,
  `After 3 different days, he learns your name`, `+25 for a full set`,
  `Old Fogey at day 24, passes on at day 30`, `unless he was neglected`.

## 2026-11-11 (Every menu in Myra's emoji frame)

- The frame's bottom line is shorter: the `clef`, 8 `header2` and the
  `header` (11 emojis with the edge, was 19), so it stays on one line on a
  phone, which fits about 12 inline emojis. Lines inside the frame wrap
  sooner to match.
- The Snack Pack, the Vault, the Leaderboard (posted card and `/wisp board`)
  and the status card are in the emoji frame, each one Components V2 message:
  Myra's header picture, the menu, the `clef` line, then its buttons. The
  footer picture is gone from all of them. With any frame emoji missing they
  fall back to the Unicode frame, as the lunchbox does.
- The Vault is two messages, one right under the other: in the emoji frame
  every line carries about 64 characters of emoji text, and with every emoji
  uploaded the whole Vault measured 5,074 characters, over Discord's 4,000.
  Part one has the coins, Snacks and Medicine; part two has Badges,
  Magazines, Gifts and the bottom line, with room for every gift's emoji. A
  menu redraws only its own part, and after a badge, magazine or gift, part
  two shows your new coin count under its note.
- The plain divider in the rules post and the Rhyme Duel summary is the
  emoji divider (the `clef` line without its edge) once the frame emojis are
  up. (The rules post had no room for it; see the fix above.)
- Items lead with their emoji, as in the lunchbox, and use the display
  names: `Cloud Wave ・ 3 WC`, `Team ViiBR ・ 250 WC`. The `│` and its padding
  in the Vault are gone.
- The status card keeps Myra's lines with the frame's marks. Her bold
  letters (`𝐃𝐀𝐘`, `𝐁𝐀𝐁𝐘`) are plain capitals, since some phones cannot show
  them, and the flourishes that would wrap onto their own row are gone (the
  day keeps its own). The meter bars sit on their own line with no edge, so
  a full bar never breaks, and the `│` before the percent is a space.
- The pinned cards used to be two messages, a header picture and the card.
  The first time each is shown now, the new one-message card is posted and
  both old messages are deleted; after that the status card is edited in
  place and the Leaderboard reposted only when its text changes.
- The menus have 4,000 characters now, so the Snack Pack lists far more
  keepsakes and badges before "and N more".

## 2026-11-11 (The lunchbox in Myra's emoji frame)

- The lunchbox uses Myra's emoji frame instead of the Unicode one, since
  some phones and PCs do not show those characters: `header_edge`,
  `header2`/`header`/`header3` for headings, sub-lines and items,
  `rest_bar` breaks, and a `clef` line at the bottom. Headings are in
  capitals. The rules are in
  `DOCS/specs/2026-11-11-house-style-v3-emoji-frame.md`.
- It is one Components V2 message (4,000 characters of text): Myra's header
  picture, then the text. The footer picture is gone; the `clef` line closes
  it.
- Each favorite song's link reads `#1 LISTEN HERE`, `#2 LISTEN HERE` and so
  on, since the sharer is already tagged. The artist lookup on
  viibrmusic.com is gone with it (the database column stays, unused).
- His favorite emoji shows its name in code after it, as `:wisp_happy:`.
- Collections are in capitals (`BOOKS 1/4`), with one `rest_bar` line
  between collections.
- If any of the six frame emojis is not uploaded, the lunchbox falls back
  to the whole Unicode frame rather than a half-emoji box.
- The other menus (Snack Pack, Vault, status card, Leaderboard) and the
  plain divider move to the emoji frame next.

## 2026-11-10 (Wisp draws himself from his own picture)

- Drawings now come from FLUX.2 klein 4B. Wisp sends his picture for his
  current stage (`ASSETS/stages`) with every drawing, and the model draws him
  from it, so the choker, the heartbeat shades and the beard all show up. The
  written description of his look is gone.
- He is the only character in his drawings: his AI is told no people and no
  other characters. With people in the scene, the old model gave a person his
  flame hair and headphones.
- The style is a polished 2D illustration with bold outlines and cel shading,
  and the prompt asks for no signature, since a fake artist's signature showed
  up in tests.
- A missing stage picture is posted as
  `Error in making a drawing for <name>: ProviderError: no picture of Wisp as a
  <Stage> in ASSETS/stages`, before his AI is asked anything.
- The image worker (`tools/cloudflare_wispimages_worker.js`) takes a multipart
  form with `prompt` and `reference` for FLUX.2 klein 4B. Plain words (GET or
  JSON) still go to FLUX.1 schnell. Myra pasted it into Cloudflare on
  2026-11-10. About 90 drawings a day fit in Cloudflare's free 10,000 neurons.

## 2026-11-09 (Wisp draws himself right, and a staff test for drawings)

- His drawings know what he looks like at each stage, from his stage art: a
  shadowy dark purple fire sprite with glowing orange oval eyes and no mouth,
  orange-to-magenta flame hair and big black headphones, plus each stage's
  body (the Baby's blob, the Teen's choker, the Rockstar's heartbeat shades,
  the Old Fogey's beard). His AI just says "Wisp"; the look is added for it and
  his name never reaches the image model.
- The crayon style is gone: drawings are a polished hand-drawn illustration
  with neon orange, magenta and purple light. His drawing lines no longer
  mention crayons.
- The image prompt may be 1,000 characters (was 500); his AI's scene stays
  under 400 so his look and the style always fit.
- New staff command `!wisp testdrawing [@member] [stage]`: one drawing right
  away, with the prompt it used, outside the daily limits and not counted.
- Rhyme Duel: his opening line shows the word in bold, with
  "The word to rhyme is: **word**" under it, so it is clear which word to
  rhyme with.
- Rhyme Duel: Wisp no longer posts "started a Rhyme Duel" in his House;
  Discord's own "started a thread" line already shows it.

## 2026-11-09 (ElectronHub is his last backup AI)

- ElectronHub joins the AI chain last, after OpenRouter, so a whole company
  having a bad moment can't leave him with nothing. It needs
  `ELECTRONHUB_API_KEY` and `ELECTRONHUB_MODEL` in `.env`; without them it is
  skipped.

## 2026-11-09 (A failed AI provider sits out for 1 minute)

- An AI provider that fails or times out now sits out for 1 minute instead of 5,
  so one slow answer from Groq can't leave him with nothing to answer through.

## 2026-11-09 (Wisp's long memory)

- Wisp now remembers what people say to him in his House and what he said
  back, in a ChromaDB folder on his server, searched by meaning with Gemini
  embeddings. From Baby on, each answer pulls up the few closest moments.
- Memories are tagged by Discord ID. He looks through what that member told
  him first, then the rest of the House.
- Memories fade unless they come up, and coming up makes them last longer.
  Nothing is deleted, and memories from every life stay.
- Staff test lives are not remembered: they are not saved to his memory and
  are left out of the past lives he knows about, along with a Wisp ended to
  start a test.
- If his memory cannot open or a search fails, the error is posted once and
  he keeps talking without it.

## 2026-11-08 (Wisp remembers his life, and the game plays out in public)

- Wisp now gets his life story every time he talks: when he hatched and who
  hatched him, each stage, catching and getting over Monster Pox and how it
  ended, colds, and who gave him medicine. He is told plainly when he is not
  sick, so "are you better?" has a true answer, and told not to make up
  anything else about his past.
- Fire sprites remember past lives, so he also knows how the last few Wisps
  before him ended.
- A Wisp alive before today knows his stages and whether he had Monster Pox,
  but not when; everything from now on is saved with its date.
- Game results now show for everyone, on posts that were already public:
  chores (with the Health change for a mess), counted pokes, snacks and
  gifts. A Rhyme Duel's result posts in its thread and his House is told who
  started one. Refusals, errors, menus, Vault purchases and name changes stay
  private.

## 2026-11-07 (Feeding cures Monster Pox faster)

- Every meal point fed while he has Monster Pox takes 15 minutes off it, so a
  ViiBR track takes off 75 minutes. The more people feed him, the sooner he is
  better; a meal that ends it posts his "all better" moment straight away.
- While he has Monster Pox, the status card's right now block says how to help:
  feed him tracks in the track drop, every meal gets him better faster.
- The FAQ rules post, the FAQ page, the README and his own sick talk say the
  same.

### For Myra

- `06_growing_4.png` (already on the list) also needs the new rule: feeding
  him gets him better faster.

## 2026-11-06 (Control panel and clarity)

- The Status post is now the control panel: six private buttons (Feed Wisp,
  Poke Wisp, Vault, Snack Pack, Play, Lunchbox) and a "right now" block that
  says what he needs.
- Every press and every command says what it did, or exactly why it could not.
  A track that did not feed him gets a note in his House with the reason, and
  a track that did gets his happy face.
- Wisp tells the House when a meter drops and what would help, and he sounds
  and looks sick when he is sick, with a picture and a pointer to Burrito.
- He sees the pictures and GIFs people send him, and he draws members pictures
  as presents.
- Two meters, not three: Mood folded into Wellbeing, and Health is the sick
  meter. Monster Pox only comes to a Baby or Child, between day 1 and day 5.
- Naps are 7am, 1pm and 10pm Pacific, and freezing him pauses his age too.
- Menus stay open until the bot restarts (and then say so), the Leaderboard
  post is reposted when it changes, and no AI provider is asked to think or
  allowed to send a cut-off reply.
- Staff get `!wisp testlife`, which plays one whole life on the real Wisp.

### For Myra

- FAQ pictures that show old rules. The words in `DOCS/wisp_faq.html` are
  fixed; these pictures in `ASSETS/faq/` need re-rendering from it:
  - `01_basics_1.png`: names The ViiBR Vault as the shop and leaderboard post.
  - `01_basics_2.png`: `/wisp status` and a card with Care, Happy and Hunger
    bars and the old snackpack and Vault hints; the card now has two bars, a
    right now block and six buttons.
  - `01_basics_3.png`: explains Hunger, Happy and Care, with snacks filling
    Hunger; now it is Health and Wellbeing, and snacks fill Wellbeing.
  - `02_feeding_1.png`: says Wisp never posts or reacts in the track drop.
  - `02_feeding_4.png`: says he stays quiet when a post does not feed him; he
    now posts the reason in his House.
  - `03_vault_1.png`: the Vault and the leaderboard as one thing, `/wisp vault`,
    `/wisp snackpack` and the "Shop the Vault" button.
  - `03_vault_2.png`: the snack table has a Hunger column; snacks now give
    Wellbeing and never fill Health.
  - `04_lunchbox_2.png`: gifts fill his Care and he keeps about one in three;
    now it is Wellbeing and a different keep rule.
  - `06_growing_2.png`: the old stage table (Child day 3, Teen day 7, Adult
    day 14, Rockstar Happy 80 for 7 days, Old Fogey day 45).
  - `06_growing_3.png`: hangry below 30 Hunger and lonely below 30 Care; now
    Health and Wellbeing.
  - `06_growing_4.png`: Monster Pox for a "Baby, Child or Teen" and Hunger
    draining faster; a Teen never gets it, and Health drops faster instead.
  - `07_talking_1.png` (tone only): a Rockstar talks with maximum energy; he
    now tries very hard to be zen.
  - `07_talking_3.png`: a poke counts toward Happy; now chats and pokes fill
    Wellbeing.
  - `08_games_2.png`: a duel gives Care; now it is Wellbeing.
  - `09_ending_1.png`: he dies if Hunger hits zero; now it is Health.
  - `09_ending_2.png`: Old Fogey at day 45 and goodbye at day 60; now day 24
    and day 30.
  - The Chores section has no pictures, so nothing shows the new nap times. The
    two new questions (he sees pictures, he draws) and the staff commands have
    no pictures either.
- A new Leaderboard thumbnail: the Leaderboard thread still uses `vault.png`.
- Draft wording for you to redesign: the Status card hint "feed Wisp, shop the
  Vault and play with the buttons below!", the Leaderboard subtitle "The
  leaderboard.", the line "Shop the Vault with the button on the Status post."
  and the right now lines.
- The `adult_spark` picture (`ASSETS/keepsakes/adult_spark.gif`) is in the old
  style.
- The picture worker that draws for Wisp has no sign-in. Its address lives only
  in `.env`, so keep it there and out of anything public.
- The rules post at the end of the Wisp FAQ lost four lines of wording so the
  role names fit under 2,000 characters:
  - "Suno and viibrmusic.com links in the track drop" is now "Links posted in the
    track drop:".
  - "Each link feeds him once and earns leaderboard points" is now "Each link
    feeds him once, for leaderboard points".
  - "Old Fogey around day 24; around day 30 he passes on and the coal becomes
    an egg, 5 of 20 fed" is now "Old Fogey at day 24. At day 30 he passes on;
    his coal is a new egg, 5 of 20 fed".
  - The intro lost "Neglected, he fades."
- Naps at 7am, 1pm and 10pm Pacific are my pick when you were unsure. It is
  one line in the rules to change.
- Behaviour changes to know:
  - Cleaning up a mess now gives Health, not Wellbeing.
  - Giving him a gift now ends the Wellbeing stretch, like a chat or a snack.
  - The bigger sick meal limit (30 instead of 15) is for Monster Pox only, not
    a cold.
  - Badge and magazine buys still work while he is frozen.
- `!wisp testlife` is real: it ends the current Wisp quietly (no farewell),
  gives the runner real points, keepsakes and a drawing, and adds a life to the
  history and leaderboard. The runner needs a feeding role and an opened
  `/wisp board`; the drawing step needs that day's drawing caps free.
- Menus sent before this update fail once ("This interaction failed") on their
  first press after the deploy.
- Right after the update goes live, run `!wisp setup`, so the old Vault thread
  gets its new Leaderboard name and first post. Then run `!wisp faq`, so the FAQ
  text matches. The rules post refreshes itself.
- The picture worker address must be in the server's own environment on fps.ms
  (`CF_IMAGE_WORKER_URL`). Without it he quietly makes no drawings.
- A test life's feed uses up the runner's daily meal limit that day. It can make
  the runner tomorrow's top feeder and can trigger a bond drawing.
- A Wisp ended by a test life shows on the Leaderboard like any Wisp that went
  out.
- The host must install `requirements.txt` on start (new: `tzdata`, `aiohttp`,
  `yarl`).

## 2026-11-06 (`!wisp testlife` plays a whole life)

- Staff get `!wisp testlife`. It plays one whole life on the server's real
  Wisp, one step after another, through the same code the real game uses, so
  every post, picture, button and meter change is the real one. Before each
  step Wisp posts `♪ Test life, step N of 17: <what happens>` in his House.
- A step with a button waits, with no time limit, for the staff member who
  started the run. Anyone else who presses it is told privately it is for the
  runner. Every other step holds 8 seconds (`TEST_STEP_PAUSE`) so its posts can
  be read.
- It is real: it ends the current Wisp quietly (no farewell, no Last Ember),
  the runner earns real points, keepsakes and a drawing, and the life joins the
  history and the leaderboard. The feed is lifted past the daily meal limit and
  the medicine is free, for the test only. Wisp's own five-minute tick leaves
  the server alone while it runs.
- General chat is never told about a test life's hatching or new stages; they
  are announced in the House only.
- `!wisp testlife starve` plays the egg and the hatching, then lets his Health
  run out. `!wisp testlife confirm` goes on when the server has a living Wisp
  past the egg (it first asks, and does nothing else). `!wisp testlife stop`
  ends a run after its current step.
- A step that fails posts `Error in test life step N: <Type>: <message>` and
  the run goes on; it ends with `♪ Test life done: 17 steps passed, 0 failed.`
  One run per server at a time. It is refused up front if the runner cannot
  feed Wisp, if Wisp is frozen, or if the House or Status post is not set.
- `!wisp test_lifestage` and `!wisp test_chore` are gone; this replaces both.

## 2026-11-06 (Naps follow the Pacific clock)

- His three naps are now 7am, 1pm and 10pm Pacific, an hour each (they were
  02:00, 10:00 and 18:00 UTC). They follow daylight saving, so in UTC they
  move by an hour twice a year. The rules post, the status card's "next nap"
  and the Rhyme Duel refusal all say the time the same way, such as
  `next nap 7am Pacific` or `Wisp is napping until 2pm Pacific.`
- Everything else, and everything stored, stays on UTC. A UTC day holds every
  nap that starts in it, so 10pm Pacific falls in the next UTC day. A nap that
  was already running at the deploy finishes, then the naps go Pacific, with no
  second nap on the changeover.
- `tzdata` is pinned in `requirements.txt` so the Pacific clock works on
  Windows.

## 2026-11-06 (Audit fixes)

- Private menus never go quiet. From this deploy on, the Vault and the snack
  menu never time out (a menu sent before the deploy fails once, on its first
  press): their `timeout` is pinned to None (`Lasting` in `cogs/menus.py`), since
  discord.py otherwise gives a private follow-up's view 15 minutes. The
  Snack Pack's one button is persistent, so it works whatever its view's
  timeout. Every menu select carries this run's token in its
  custom id (`wisp:menu:<run>:<slot>`). A press on a menu sent before a
  restart gets `♪ This menu closed when Wisp restarted. Open it again from
  the Status post.` from the new `ClosedMenu` dynamic item, which leaves this
  run's menus to the menus themselves, so no press is answered twice.
- Every private menu is a follow-up sent with `wait=True` (Vault, Shop the
  Vault, Snack Pack, Feed Wisp, `/wisp board`), so discord.py files its view
  under its own message, never under the key shared with the persistent
  buttons, whose removal could unregister `wisp:vault` for everyone.
- `/wisp lunchbox` used in a Studio thread answers privately instead of
  posting between the cards.
- Monster Pox is only ever caught as a Baby or Child: a due time found at a
  later stage is cleared. A staff stage jump to Baby or Child rolls a Pox not
  had yet afresh from now (one to five days on his own clock), so a staff jump
  never starts it at once; any other stage clears it. (The staff jump command,
  `!wisp test_lifestage`, was later replaced by `!wisp testlife`.)
- Chores: the first press on a chore whose post id is not stored yet does
  the chore (and stores the id) instead of hearing "already taken"; a chore
  whose post failed is dropped at no cost, and a dropped mess does not hold
  the next one back.
- The people he saw (which sets how many caretakers growing up takes) no
  longer count chats and pokes, like the caretakers themselves.
- The quiet line follows real talk in the House (`bot.talk.quiet_for`), not
  credited interactions. After a restart the quiet is counted from the first
  tick, so a redeploy never makes him say it at once.
- While he naps, `/wisp play rhyme` and the Status post's Play, Rhyme Duel
  button are refused with `♪ Wisp is napping until 2pm Pacific. Poke him awake
  first.` (naps moved to the Pacific clock later the same day). The time comes
  from `nap_time_text`, the one place nap times are worded (the card's next
  nap uses it too), and is when his nap time left runs out, rounded up to the
  minute.
- Snacks, gifts and medicine still work while he naps, but his House line
  comes from new sleepy sets: eating, getting a gift and taking medicine in
  his sleep, five lines each. A gift he passes on keeps its usual line,
  which says it went back.
- Freezing pauses his age. A frozen living Wisp adds the frozen time to the
  new `frozen_seconds` column (additive, default 0), and `age_days` and the
  Monster Pox due time leave it out (`own_time`), so stage days, Old Fogey,
  farewell and Pox all wait out a freeze. A staff stage jump forgets it.
- A refusal for a missing feeding role names the server's feeding roles as
  role mentions (pinging nobody): `you don't have a role that can feed Wisp:
  <@&1> or <@&2>.`, at most `FEEDING_ROLES_SHOWN` (2) then "or N more", and
  the old sentence when none is set. The rules post does the same in "Who
  can feed him" and says Pox comes "Once, as a Baby or Child". `!wisp roles
  add|remove|list` moved to `cogs/feeding.py` next to `!wisp food`, so adding
  or removing a role brings the rules post up to date. Worst case measured:
  1,907 UTF-16 units with the real numbers, both foods at 50 and ten 20-digit
  role ids (1,988 with every number at four digits); a few lines were
  shortened to make room ("Links posted in the track drop:", "Each link
  feeds him once, for leaderboard points", "Old Fogey at day 24. At day 30
  he passes on; his coal is a new egg, 5 of 20 fed", and the intro without
  "Neglected, he fades.").
- The rules post at the end of the Wisp FAQ is brought up to date on each
  server's first tick after a restart, so new rules show without a command.
- Lonely lines and the lonely AI layer ask for what fills Wellbeing: chat,
  play (duels), pokes, snacks and gifts, never cleanups.
- `!wisp freeze` and `!wisp unfreeze` say his age pauses too.
- Error reports are cut to 2,000 UTF-16 units with `clip` (a report full of
  characters outside the BMP no longer fails to post).
- `!wisp song` whose words and link come to more than 2,000 units is refused
  with the usage line and the limit, and the command message is kept.
- `STUDIO_THREAD_ARCHIVE_MINUTES`, `PUNISH_REASON_MAX` and `VAULT_WIDTH` live
  in `wisp/rules.py`.
- `requirements.txt` pins `aiohttp==3.14.5` and `yarl==1.25.1`, the versions
  installed (both are imported directly).
- Every picture file the bot opens is closed once its send or edit is done
  or has failed: header pictures (`send_headed`, which drops `art_file`), the
  Vault's gallery files (`gallery_files` is now a context manager), the
  magazine cover, every FAQ picture, and the Studio thumbnails on creating a
  thread, adding a thumbnail and updating a first post.

## 2026-11-06 (The Status post is the control panel)

- The live status card has six buttons, three to a row: Feed Wisp, Poke Wisp,
  Vault, then Snack Pack, Play, Lunchbox. Every answer is private. Vault and
  Snack Pack open exactly what `/wisp vault` and `/wisp snackpack` open (they
  are the Shop the Vault and Open my Snack Pack buttons with shorter labels).
  Play opens a private games menu with one button for now, Rhyme Duel, which
  starts a duel exactly as `/wisp play rhyme` does, refusals and the
  one-duel-at-a-time rule included. Lunchbox shows the lunchbox privately;
  `/wisp lunchbox` still posts it in the channel. The waiting card keeps only
  Begin again.
- The new buttons (`wisp:play`, `wisp:play:rhyme`, `wisp:lunchbox`) are
  persistent, registered at startup by their cogs, so old cards and old games
  menus keep working after a restart. A failure is posted where the button
  was pressed; a duel with no House to open its thread in is reported too.
- The card shows a Right now block under the day (and any sickness): what he
  needs, worst first (hungry with the track drop channel, lonely, a mess, a
  tantrum, the lights left on while he naps), or `happy`, then `next nap
  7am Pacific`. One line pointing at the buttons replaces the two hints about
  `/wisp snackpack` and the ViiBR Vault.
- While he naps, the Right now block's last line says when he wakes, such as
  `napping until 2pm Pacific`, in place of the next nap.
- `status_view` moved from `cogs/snacks.py` to `cogs/status_card.py` (snacks
  importing the duel cog would be an import cycle), and the shared button
  error wrapper is `press` in `cogs/players.py`.

## 2026-11-06 (Every action says what it did, or exactly why not)

- Receipts, private to the member: a snack (`Wellbeing +8 (now 66)`), a gift
  (the same line, then what Wisp did with it), a counted poke (with how many
  pokes are left today that raise it), a counted Rhyme Duel (Wellbeing, Vault
  point, counted games left today) and a chore (its points, and Health for a
  cleanup). The "now" number is what is on the life after the change; the
  change is the difference of the shown whole numbers.
- Reasons: a duel that did not count says why (no rhyme, daily limit, no
  feeding role, board not opened, banned, Wisp not alive); a poke that raised
  nothing says why (daily limit, napping, no role, board not opened, still an
  egg); a refusal to feed or give names the missing role or the unopened board
  instead of one combined sentence; "not enough points" lines add what the
  thing costs and the member's balance; a dead or missing Wisp is "isn't alive
  right now", not "isn't hatched yet"; a chore press names why it failed
  (banned, no role, older post, Wisp gone, already done); the poke cooldown
  message says how long it is.
- Feeding reasons live in one place (`BLOCKER_REASONS`), shared by the track
  drop, snacks, gifts, chores, duels and pokes.
- A member banned during a duel no longer gets that duel counted.

## 2026-11-06 (Mood folds into Wellbeing; sickness moves to Health)

- Two meters remain: Health (his body, the only one that can kill him) and
  Wellbeing (his heart, never kills him). The status card shows Health then
  Wellbeing; the egg's Hatching and Emerging bars keep their look (`EGG_BAR`).
- Everything that moved Mood moves Wellbeing by the same amounts and limits: a
  counted Rhyme Duel +10 (`WELLBEING_PER_PLAY`), a credited poke +5
  (`WELLBEING_PER_POKE`), an unscolded tantrum -15
  (`TANTRUM_WELLBEING_PENALTY`), lights left on -10
  (`LIGHTS_WELLBEING_PENALTY`).
- One Wellbeing stretch: any credited chat, poke, duel, snack, gift or cleanup
  ends it; a full one costs 10. The Mood stretch and penalty are gone.
- Rockstar: an Adult whose Wellbeing stays at 80 or more for 4 days
  (`ROCKSTAR_WELLBEING`, `ROCKSTAR_WELLBEING_FOR`), in the same
  `high_happiness_since` column. A living Wisp's streak, begun on Mood, starts
  over once at the first startup after this upgrade: the data fix
  `rockstar_streak_on_wellbeing`, recorded in the new `data_fixes` table so it
  never runs twice.
- A cleanup adds 5 Health (`HEALTH_PER_CLEANUP`) instead of Wellbeing. A cold,
  like Monster Pox, makes the Health penalty 1.5 times as big and cannot take
  Health below 1; it no longer doubles the Wellbeing penalty
  (`SNIFFLES_PENALTY_MULTIPLIER` is gone).
- Storage is unchanged: `mood_meter` and `mood_stretch` stay in `lives`,
  unread; a new life gets their defaults. The live Wisp keeps his Wellbeing.
- The rules post and README say two meters.

## 2026-11-06 (Wisp makes pictures for people)

- Wisp draws members pictures as presents. Nobody asks for one and there is no
  command. He makes one when a member gives him a gift he loves, when a
  member's bond reaches a new tier, for the member who fed the most tracks the
  day before (at the first tick of the UTC day), and, once a UTC day at a
  random time, for a member who fed him, chatted with him or played with him in
  the last 24 hours ("I like you").
- At most 1 per member and 6 per server each UTC day
  (`DRAWINGS_PER_MEMBER_PER_DAY`, `DRAWINGS_PER_DAY`). Only while he is alive
  and not frozen, for members who can feed him and are not banned.
- His AI writes the picture prompt from why he is making it, the member's name,
  what he remembers about them, his stage and his mood. The prompt always ends
  with a fixed style: a hand-drawn crayon doodle with no words or letters.
  `CF_IMAGE_WORKER_URL` is the Cloudflare worker that draws it
  (`tools/cloudflare_wispimages_worker.js`, now tracked).
- He posts it in the House with a line to the member (pinging them) and the
  picture as `wisp_drawing.jpg`. A failed try is posted as
  `Error in making a drawing for <name>: ...` and not recorded, so the next
  trigger can try again.
- With no `CF_IMAGE_WORKER_URL` he makes no drawings, quietly: nothing is asked
  of his AI and nothing is posted. The test life's drawing step says the address
  is not set.
- New `drawings` table (additive). The caps read it, so a restart keeps them.
  The Snack Pack gets a "Drawings from Wisp" line with the member's count.
- The AI chain, the vision model and the picture client now share one session
  helper (`ai/session.py`).

## 2026-11-06 (He sees pictures and GIFs)

- When a message that mentions or replies to Wisp in his House has a picture or
  a GIF (an attachment, a sticker, or a picture link whose preview shows), he
  looks at it and answers what he sees. A picture with no words works too.
- A preview that Discord adds a moment late is waited for, 2 seconds
  (`VISION_EMBED_WAIT`), and fetched once more. Only real picture previews
  count, not links to videos or articles.
- If he cannot see it (too big, wrong kind, the AI is down) he says so instead
  of guessing, and nothing is posted about the failure; it is only logged.
- He does not look at pictures in chat he was not spoken to in, in pokes, or
  while he is an egg. Only png, jpeg, webp and gif, up to 8 MB
  (`VISION_MAX_BYTES`).
- The sight comes from a Gemini vision model, `GOOGLE_VISION_MODEL` (default
  `gemini-3.6-flash`), in the new `ai/vision.py`.

## 2026-11-06 (Sick replies with pictures)

- While he has Monster Pox or a cold, anyone who talks to him or pokes him gets
  a reply that says plainly what he has and how many hours are left, and tells
  people to ask Burrito, his fairy god-bot, about it. Babies say it in baby
  words. If his AI is down there are pre-written sick lines (eight for each of
  Monster Pox and a cold, for babies and for the rest).
- The reply comes with a picture: his sick picture or `sneeze.gif` for Monster
  Pox, `wispsick.gif` or `sneeze.gif` for a cold. Monster Pox wins when he has
  both. A poke that wakes him from a nap still shows the nap picture.
- If Discord refuses the picture, the words are sent without it and the failure
  is reported in the House once per run of failures.
- `ASSETS/moments/sneeze.gif` is new.

## 2026-11-06 (A track says whether it fed him)

- A track that feeds Wisp gets his `wisp_happy` reaction on the member's post
  (`FED_REACTION`). With no such emoji uploaded there is no reaction, and a
  failed reaction is reported in the House and never undoes the feed. The bot
  now needs Add Reactions in the track drop.
- A post with a track link that did not feed him gets one note in his House,
  naming the member without a ping, with the exact reason: no feeding role
  (naming the roles), the board not opened, banned, no living Wisp, the daily
  limit (how much they have eaten), the link already fed, a share link for no
  song, or the kind of track set to 0 meal points. A post with no track link
  gets nothing. Wisp still never posts in the track drop.
- Banned is told first, then the missing role, then the unopened board, from
  one place (`feeder_blocker`) shared by everything that checks who may feed.
- Chat and `!wisp` commands typed in the track drop are ignored by the feeding
  code.

## 2026-11-06 (Wisp posts when a meter drops)

- When a stretch with nothing done runs out and a meter loses points, Wisp
  posts once in his House per tick: `♪ Wisp's meters dropped`, then one line per
  meter, such as `・Health -8 (now 42): nobody fed him a track for 6 hours.
  Drop a track in <the track drop>.` Wellbeing's line names what fills it (chat,
  play, poke, snack or gift) and links the Status post. Nobody is pinged.
- The numbers are what was really lost, after the sick multiplier and floor,
  and the stretch is worded as it is ("6 hours", "1 hour", "45 minutes"). A
  drop that kills him posts only the death.

## 2026-11-06 (Monster Pox comes earlier, and only to the young)

- Monster Pox is due between day 1 and day 5 (it was day 1 to 7), which always
  falls while he is a Baby or Child. A Teen never catches it. The rules,
  README and FAQ say so.

## 2026-11-06 (No thinking models, no cut-off replies)

- Every AI provider is asked not to think first (Groq `reasoning_effort:
  none`, Gemini `thinkingBudget: 0`, OpenRouter `reasoning.enabled: false`).
  Thinking spent the same budget as the reply, so a long prompt could stop Wisp
  in the middle of a word.
- An answer that stopped at the token limit is refused, so the next provider
  answers instead and a half sentence is never posted.
- The live Groq model is now `qwen/qwen3.8-27b`. The Cloudflare picture worker
  was fixed and its source saved in `tools/cloudflare_wispimages_worker.js`.

## 2026-11-06 (The Vault post becomes the Leaderboard)

- The Studio thread kept in `vault_thread_id` is now `🏆 | Leaderboard`.
  Setup renames the old `🔒| The ViiBR Vault` thread in place.
- The leaderboard card has no buttons. Its intro says to shop the Vault with
  the button on the Status post, linking the Status thread when it is set.
  `/wisp board` still answers privately, with its buttons.
- The card is reposted instead of edited. Each tick the new text is compared
  with the text of the card now in the thread (read from Discord, so a restart
  or a deleted card is handled and no new storage is needed). Unchanged text
  posts nothing; changed text posts a fresh header and card at the bottom,
  stores their ids in the same settings columns, then deletes the old pair. A
  missing old message is fine; any other failed delete is reported in the
  thread.
- The Leaderboard post's notice says it is just for the leaderboard; the Status
  post keeps "just for buttons".
- `!wisp setup` no longer pins the Leaderboard card, so the card stays the
  thread's last post.

### For Myra

- The Leaderboard thread still uses `vault.png` as its thumbnail until you make
  a new one.

## 2026-11-04 (Meters and chores)

Built from `DOCS/specs/2026-11-02-meters-and-chores-design.md` and
`DOCS/plans/2026-11-02-meters-and-chores.md`. Every number below lives in
`wisp/rules.py`.

### His three meters

- **Health** (was Hunger/Full, still the `care` column): filled by tracks. Each
  6 counted hours without a fed track costs 8 (Old Fogey 6, Monster Pox 1.5
  times as much and never below 1). He dies at 0.
- **Wellbeing** (was Care, still the `fondness` column): snacks +8 each (no
  longer Health), gifts +8, cleanups +5, and the first 3 chats a day per
  member +5 each. Each 6 counted hours without a chat or snack costs 10, 20
  while he has a cold.
- **Mood** (new, `mood_meter`, starts at 50): counted rhyme duels +10, the
  first 3 pokes a day per member +5 each. Each 6 counted hours without a game
  or poke costs 10. Missed tantrums and missed lights cost Mood too.
- The meters no longer drain a little every tick; they only drop in those
  6-hour steps (`*_stretch` columns count the counted seconds). Frozen and
  offline time never count.
- Rockstar now needs Mood 80 or more for 4 days (it used to read happiness from
  the people around him).
- The first chat or poke each day still earns 1 point, as before.

### Chores (first press wins 2 WC)

- **A mess:** 30 to 90 minutes after a fed track, at most one at a time and 6
  hours apart. It grows up with him: poop for Baby and Child ("Clean up"), a
  zit breakout for Teen ("Hand him face wash"), takeout and dirty dishes for
  Adult ("Take out the trash"), the green room he trashed after a show for
  Rockstar ("Clean the green room"), dentures that need a soak for Old Fogey
  ("Soak his teeth"). Pictures: `poop.gif`, `pimple.gif`, `trash_adult.gif`,
  `trash_rockstar.gif`, `dentures.gif`. A cleanup also adds 5 Wellbeing.
  Left 6 hours, the post says so and he catches a cold.
- **A tantrum:** once a day at a random awake time (never in the 20 minutes
  before a nap or during one). Scold him within 15 minutes, or he loses 15
  Mood and is spoiled (bratty in his AI voice) until UTC midnight.
- **Naps:** 02:00, 10:00 and 18:00 UTC for an hour. Turn off the lights within
  15 minutes, or he loses 10 Mood and wakes up cranky. While he naps he only
  snores at mentions, never chimes in, and a poke wakes him early and cranky
  (no Mood plus).
- Buttons are persistent: they keep working after a redeploy, only for the
  current life and the post that is still open, and a dead or departed Wisp's
  old buttons pay nothing. Chore posts never ping.

### The cold and medicine

- A mess left too long gives him a cold for 48 counted hours (never while he
  has Monster Pox or a cold already). It doubles the Wellbeing penalty and
  never touches Health. His card shows `he has a cold・N h left` and his
  picture becomes `wispsick.gif`. His AI voice gets stuffy and sneezy.
- While he has a cold the Vault shows **Medicine** (10 WC, cures it at once,
  buyer gets 3 WC back) with the new `medicine` app emoji. The thank-you post
  shows `medicine.png`.

### Staff

- New `!wisp test_chore <mess|tantrum|nap|cold|late>` changes the real Wisp:
  `mess`, `tantrum` and `nap` start that chore now, `cold` gives him a cold,
  `late` fast-forwards chore time so every waiting chore runs out the way it
  does for real. Refused while frozen or with no living Wisp. Tip: run
  `!wisp test_lifestage baby`, then `!wisp test_chore mess`, to see the poop.
- `!wisp freeze` / `unfreeze` now say the meters and chores pause and run.

### Other

- The status card's bars are Health, Wellbeing and Mood.
- `/wispadmin` rules post, `DOCS/wisp_tamagotchi.html`, `DOCS/wisp_faq.html`,
  README and `DOCS/BuildRulings.md` explain all of the above. To fit the rules
  post in 2,000 characters a few old lines were cut ("Adults chime in and
  remember you", "Be there as he grows to win a keepsake", the pinned-post hint,
  "Staff can lift bans"); the FAQ still covers them.
- `ASSETS/events/died.gif` (Myra's stitched death animation) now shows when he
  dies of neglect; `died.png` stays as the fallback.
- Storage: 18 columns added to `lives`, nothing renamed or dropped.
- Key decisions (full list in `DOCS/BuildRulings.md`): chore presses don't
  count as caretaking for growth; a chore whose post failed costs nothing;
  tantrums never open into a nap.

### For Myra

- FAQ pictures to re-render (they still show Hunger/Happy/Care or drains):
  `01_basics_2`, `01_basics_3`, `03_vault_2`, `04_lunchbox_2`, `06_growing_2`,
  `06_growing_3`, `06_growing_4`, `07_talking_3`, `08_games_2`, `09_ending_1`,
  `09_ending_2`. Maybe also `01_basics_1`, `03_vault_1`, `03_vault_3`
  (their text gained chores, medicine or Wellbeing), and check `02_feeding_3`
  and `04_lunchbox_3` by eye. The new "Chores, colds and medicine" FAQ section
  has no pictures yet.
- Nap pictures exist only for Baby and Child; Teen, Adult, Rockstar and Old
  Fogey nap posts are text only until they get art (`NAP_STAGES`).
- The new dance GIFs are in `ASSETS/dances/` but not live yet; posting them
  instead of the dance emotes is the next feature.

## 2026-11-04 (The Rockstar tries very hard to be zen)

- Myra, after his new Rockstar dance: he is "chillaxed like he is a rockstar
  trying to be zen". His Rockstar voice in `wisp/voice.py` is now a big deal
  who knows it, laid-back and a little too mellow, still buzzing from the show
  underneath, instead of "everything at maximum energy". The Rockstar rows in
  `DOCS/wisp_tamagotchi.html` and `DOCS/wisp_faq.html` say the same. The
  snapshot `DOCS/wisp_prompts.md` (generated 2026-10-31) is left as it was.

## 2026-11-03 (Wisp grows up or dies within 30 days; staff can test a stage)

- Myra: "he has to advance or die", "30 days tops", and the caretakers he
  needs should depend on the people he actually sees. Growing up
  (`STAGE_RULES`, now a `StageRule` of growth, share and deadline day) takes:
  at least 3 days in the stage before (`STAGE_MIN_TIME`), the growth points
  as before (20, 60, 150), and caretakers this stage numbering a share of the
  people he saw in the last 7 days (`PEOPLE_WINDOW`), rounded up and at least
  one: a quarter for Child, half for Teen, three quarters for Adult. The old
  minimum ages (5, 11, 16 days) and fixed caretaker counts (3, 5, 8) are gone.
- On day 7, 13 and 20 he grows into Child, Teen and Adult no matter what, so
  every Wisp is an Adult before Old Fogey (day 24) and says his farewell by
  day 30, unless he starves first. Before, a Wisp who never got 8 caretakers
  stayed a Child or Teen forever.
- Monster Pox now comes 1 to 7 days after hatching (`COLD_LATEST` was 12), so
  it still comes and goes before the earliest Adult (day 9).
- New staff command `!wisp test_lifestage <baby|child|teen|adult|rockstar|
  oldfogey|farewell|starve>`. It changes the real Wisp: a stage sets his age
  to match (so he stays in it until he grows on his own), is announced like
  a real one, and his card, House panel and Vault catch up at once. Farewell
  and starve end his life through his own tick, so they need him unfrozen.
- Backup taken first: `ARCHIVE/WISP_BACKUP_2026-11-03_before_lifestage` (code
  at 8c772d3 and every live `wisp_` table as JSON).

## 2026-11-02 (Wisp dances a lot, and the Child dances too)

- Myra wants Wisp to dance a lot. The reaction rules in `wisp/voice.py` now
  limit only faces to one per message; a separate line tells him he loves
  to dance and to add a dance whenever music, a beat, a track, food, good
  news or anything fun comes up, alongside a face if he likes.
- New app emoji `wisp_child_dance`, made from Myra's `dancingchild.gif`
  (128 px, 12 fps, 225 KB). The Child now has it in `STAGE_DANCES`; the Baby
  still has no dance until there is art for one.

## 2026-11-02 (Wisp gets more personality)

- Myra wanted Wisp less bland for the song contest. `_WHO_YOU_ARE` in
  `wisp/voice.py` now adds: curious, jumps in
  before he thinks and talks his way back out, sweet under the sass, would
  drop everything for a friend, hears a beat in everything, secretly worries
  about his rhyming, and big fast feelings (joy, jealousy, stubbornness) that
  never keep him down for long. Every stage gets it, the Baby too.

## 2026-11-02 (Status and Vault posts unlocked; chat there is deleted)

- Myra found on her alt that the locked Status post's buttons don't work for
  members: Discord blocks interactions in a locked post. Status and the
  ViiBR Vault are no longer locked (`STUDIO_THREADS`), and setup now sets
  each post's lock to match its spec, so a rerun unlocks posts locked
  before. Only the Wisp FAQ, which has no buttons, stays locked.
- New `cogs/boards.py`: Wisp deletes what a member types in either post and
  says "This post is just for buttons. Come chat in #house", deleted after
  `BOARD_NOTICE_LIFETIME` (8 s). A burst gets one notice per post at a time.
  Staff, bots and Discord's own notices are left alone. Wisp needs Manage
  Messages; a failed delete is posted in the post.

## 2026-11-02 (Pokes and gifts tag the member)

- Myra: a poke or gift post that only names the member is easy to miss. The
  House post now opens with a tag and pings that one member:
  `♪ @member poked Wisp` and `♪ @member gave Wisp a ...`. Wisp's own reply
  under it still calls them by name.

## 2026-11-01 (Wisp follows the track drop talk)

- Myra told Wisp "sure i just did" and "i gotchu", and he kept sending her
  to the track drop. Two causes:
  - His memory of the House chat dropped channel links, so he read his own
    "put it in #track-drop" as "put it in so i can munch!" and asked again.
    `_clean` now reads the track drop as `#track-drop` and any other channel
    he can see as `#name`, without the emoji and divider its name opens
    with. Role mentions and channels he can't see are still dropped.
  - He had no idea who had fed him. The member he answers or who pokes him
    now comes with how many tracks they fed him today
    (`ActivityRepo.tracks_fed_today`, `Speaker.tracks_today`): with none he
    knows a track they mention hasn't reached him yet; with some he thanks
    them and doesn't ask for another.

## 2026-11-01 (Myra's prompt edits: faces, dances, things he knows)

- From Myra's edits in `DOCS/wisp_prompts/`. Every stage now uses only her
  face list (`STAGE_FACES`); from Teen on he used to get every uploaded
  `wisp_` emoji. The Child gains `wisp_dead`; Teen and up have
  `GROWN_FACES`: the little faces plus dead, sleepy, skeptical and rofl.
- New dance emojis with what each one shows (`DANCES`, `STAGE_DANCES`,
  listed under "Your dances" in his prompt): crazy dance, conductor dance,
  happy dance, head bang and slow dance from Teen on; the Rockstar adds the
  drummer, and the Rockstar and Old Fogey the guitar shred and rocks. The
  drummer is the Rockstar's alone (Myra). `cogs.speech.dances` picks the
  uploaded ones.
- From Teen on his prompt has Myra's "Things you know": the admins, the
  ViiBR site, his ViiBR and Suno profiles and his discography. Which stage of
  life he is on is filled in for each stage (her draft said "third" in all
  four). Typo fixes: `:wisp_happy dance:` is `wisp_happy_dance`, the missing
  colon on `wisp_skeptical`, "a song funk song" and "hip hop song song".

## 2026-11-01 (New stages are shared in general chat)

- Myra missed Wisp becoming a Teen. When he hatches, reaches a new stage or
  becomes an Old Fogey, he now also posts his stage picture in the server's
  general chat with Myra's line, "# Wisp just became a teen today! Go give
  him a birthday poke!" ("just hatched" for hatching, "an" before adult and
  old fogey). It pings nobody, and the House post is unchanged.
- General chat is set with his other channels: `!wisp setup #house #studio
  #tracks [#general]` and the new optional `general` box on `/wispadmin
  setup`. Leaving it out turns the posts off; setup refuses the track drop
  as general chat, and its answer lists "General chat". New column
  `settings.general_channel_id`. A general chat that cannot be seen, or a
  failed post, is reported in the House.

## 2026-11-01 (Wisp warms up to gifts)

- Myra's last four gifts were all passed on (a flat 1 in 3 each). He now
  keeps the first gift of a UTC day half the time (`GIFT_LIKE_CHANCE` 1/2,
  was 1/3), and each gift he passes on that day makes him `GIFT_LIKE_RISE`
  (1/4) more open: 3 in 4 for the second, and the third is always kept.
  Once he keeps one he is still full for the day. `wisp.gifts.like_chance`
  works it out from the collections given from today. The FAQ draft says so.

## 2026-11-01 (Myra's header pictures; Burrito's post is her picture)

- The music-symbol title bars (𝄃𝄞𝄚𝄆 Title 𝄇𝄡𝄚𝄂) did not show on some
  phones and older Macs, so Myra made them as pictures in Canva. The
  Leaderboard, Wisp's Lunchbox, the Snack Pack and the ViiBR Vault now open
  with her header picture (`ASSETS/leaderboard_title.png`,
  `lunchbox_title.png`, `snack_pack_title.png`, `vault_title.png`) and close
  with her footer (`ASSETS/box_footer.png`) instead of the text bars. The box
  lines (`╔═╗`) stay.
- A plain message shows pictures only under its text, so the header goes on
  its own just before the text, which carries the footer (Myra's way, the
  same as the Wisp Stats card). The Vault is a Components V2 message, so its
  header and footer are media galleries inside it.
- The pinned Vault card used to be the Vault post's first message. On the
  first refresh it is brought over like the Status post was: the first
  message keeps only the vault picture (the gallery thumbnail), and the
  Leaderboard header and the card go under it. The header's message id is
  the new `settings.vault_title_message_id` column.
- New `cogs/headers.py` holds the header pieces: `send_headed`, the media
  galleries, and `show_headed_card`, which the Status card now shares.
  `box_open`, `box_close`, `bars` and `title_bar` are gone from
  `wisp/text.py`, along with the Vault's logo emoji in its title.
- Burrito's post is now Myra's picture alone (`ASSETS/burrito_post.png`) with
  no text. An old Burrito post is edited to it on the next Studio setup.

## 2026-11-01 (/wisp only works in Wisp's House and Studio)

- A tester ran `/wisp lunchbox` in the waiting room and Wisp posted it there.
  `WispTree.interaction_check` now lets members' `/wisp` commands (and
  `/wisp play ...`) run only in the House, the Studio, or a thread or post
  inside either. Anywhere else the member gets a private line, "♪ Wisp's
  commands only work in #House and #Studio.", and the command does not run.
  Before staff set Wisp up, his commands work anywhere. `/wispadmin` is not
  held to his channels. A settings read that fails is reported like any
  other command failure.

## 2026-10-31 (Rhyme duels last longer; 4 second talk cooldown)

- Wisp kept giving up after one rhyme: every turn was a flat skill roll (a
  Child failed 35% of the time). Now his first turns always find a rhyme when
  one is left (`RHYME_SURE_TURNS`: Baby 1, Child 3, Teen 4, Adult 5,
  Rockstar 6, Old Fogey 4). After those, his `RHYME_SKILL` chance drops by
  `RHYME_TIRING` (10%) per turn, so he tires out instead of quitting at
  random. `wisp_reply` and `rhyme_chance` take the turn number.
- `TALK_COOLDOWN` is 4 seconds (was 15): the 15 second wait swallowed real
  replies. His House has a 5 second slow mode, set in Discord, so members
  can't outpace him.

## 2026-10-31 (No more /wisp status)

- `/wisp status` is gone (Myra: "it's pointless"). The pinned card in the
  Status post already shows everything, and a tester ran the command in the
  waiting room. `send_status_privately` went with it; the card tests now call
  `players.status_text` directly. README and the FAQ draft point to the
  Status post instead. The command leaves Discord on the next start, when
  the tree syncs.

## 2026-10-31 (Pickles: ask first, then the other side)

- When Wisp doesn't know someone's side on pickles yet, his prompt now says
  (Myra's approved wording): "You don't know where {name} stands on pickles
  yet. If pickles come up, don't pick a side: ask them if they like pickles.
  Once they answer, take the opposite side." Before, he picked a side himself
  and only argued against theirs from his next message on.
- Caught flip-flopping (his side depends on who he talks to), he plays
  innocent, in Myra's words: "If someone calls you out on it, act innocent:
  use :wisp_angel: and say something like "i dont know what you mean!""
  `wisp_angel` was copied from the ViiBR Assets server into Wisp's app emojis.

## 2026-10-31 (The status card as a quote under Myra's title picture)

- Text frames look different on every device, so Myra made the frames into
  pictures. The Status post is now three messages:
  - its first message shows only Wisp's picture, so the Studio's gallery
    shows him (it changes as he grows, gets sick or ends);
  - Myra's Wisp Stats title picture (`ASSETS/stats_title.png`) on its own;
  - the card, with the title picture attached under it, the Feed and Poke
    buttons, pinned and edited in place (`cogs/status_card.py`).
- The card text (`wisp/card.py`) is Myra's draft byte for byte: one Discord
  quote (`> ` lines, `wisp.text.quoted`), same live numbers and emoji meters,
  her blank lines and line breaks. The egg, hatching and waiting cards follow
  the same layout. `/wisp status` answers the same way, title picture first.
- A Status post from before is brought over on the next tick: the card text
  comes off its first message and the title and card are posted under it.
  The title post is remembered in the new `settings.status_title_message_id`
  column, so a deleted card is reposted together with its title.
- Setup pins the Status post to the top of the Studio forum
  (`StudioThread.pinned_post`); a failure is posted in the thread.
- Myra's Burrito card picture is saved as `ASSETS/burrito_post.png`, not used
  yet.

## 2026-10-31 (No shame pictures, one branch)

- `!wisp punish` no longer attaches a picture: Myra's shame GIFs belong to
  the counting game, so the ban line in Wisp's House is text only. The GIFs
  moved out of `ASSETS/shame` to the untracked `RECYCLING/shame`.
- The repo has one branch, `main`; `wisp-core` was deleted (fully merged).
- `CLAUDE.md` is no longer in the repo (it is in `.gitignore`).

## 2026-10-31 (The Studio as a gallery, and Burrito's picture)

- Setup now makes gallery view the Studio forum's default layout
  (`_show_as_gallery` in `cogs/studio.py`), once; a failure, such as a missing
  Manage Channels permission, is posted in Wisp's House.
- Burrito's post gets his picture (`ASSETS/thumbs/burrito.png`, a 600 px copy
  of his pfp), which the forum shows as its thumbnail. Setup adds it to the
  existing post like the other thumbnails.
- Myra will replace the text frames with images, since every device draws
  the frame symbols in a different font, so the frames are left as they are.

## 2026-10-31 (A real kid voice, and the track drop)

- The Child talked like an adult ("hey hey! got any fresh beats for me?"). His
  voice in `wisp/voice.py` is now about five years old, with example lines in
  the same style as Myra's Baby voice (excited, grumpy, sad, sleepy, silly,
  asking for food). Myra approved the draft.
- From Child on, Wisp knows members feed him in the track drop: when he asks
  for a track he sends people there, and a link posted in his House gets
  pointed there too (`_TRACK_DROP_NOTE`). He writes `#track-drop`, and
  `link_track_drop` turns it into a clickable link to the real channel
  (answers, pokes and chime-ins). The Baby still only babbles.
- `DOCS/wisp_prompts.md` regenerated.
- Fixed a stale test: Myra's rewrite says "Right now you're talking to …",
  which `test_named_member_is_called_by_their_wisp_name` still expected with a
  capital Y.

## 2026-10-30 (A 30-day life)

- Myra halved Wisp's life to keep the cute stages coming round more often. In
  `wisp/rules.py`:
  - The egg hatches at 20 meal points (was 30); coal eggs start with 10.
  - Child from day 5 (was 3), Teen from day 11 (was 7), Adult from day 16
    (was 14). Points and caretakers needed are unchanged.
  - Old Fogey at day 24 (was 45), farewell at day 30 (was 60).
  - Rockstar needs 4 days of high happiness (was 7), so it still fits in the
    shorter Adult stretch.
- Monster Pox (day 1 to 12) still comes before Adult. The FAQ's quick rules
  read these numbers, so they update when the FAQ is rebuilt.
- Tests that hard-coded the old days now read them from the rules
  (`tests/test_life.py`, `tests/test_voice.py`). `test_happy_counts_only_chatters`
  now expects the Happy bar on its own line, as house style v2.1 lays it out.

## 2026-10-29 (Myra's rewritten prompts: opening, Baby and Child)

- Myra rewrote Wisp's prompts to give him more personality. In `wisp/voice.py`:
  - One opening for every stage (`_WHO_YOU_ARE`): the AI mascot, a dark
    purple fire sprite with flaming orange hair, sick beats, suno tracks.
  - "How you talk": if asked whether he heard a song, he says he ate it
    before he listened; game questions go to Burrito, his fairy god-bot.
  - He no longer pretends not to be an AI: asked, he says yes, he's ViiBR's
    AI mascot, then carries on being Wisp (Myra's call).
  - Reactions: faces one per line, a firmer both-colons rule, and the "no u"
    GIF as a hyperlink, `NO_U_LINK` (`[no u!](url)`). `_cap` keeps the
    hyperlink or bare link whole when it cuts a long reply.
  - The Baby's voice: calls himself "wips", with Myra's example noises.
  - The bond ladder as a numbered list, then "Right now you're talking to
    {name}." with the bond and its number; the Baby is a little shy with
    overwhelming new faces.
- Faces per stage: the Baby and Child use only Myra's list of faces
  (`STAGE_FACES`, in her order, plus the nap face, and the dead face the
  Baby's examples use). Teen and older still get every uploaded face.
- `DOCS/wisp_prompts.md` regenerated.
- Tests: `tests/test_voice.py`, `tests/test_conversation.py`.

## 2026-10-29 (Wisp gets mad at the same member poking again and again)

- Myra wants Wisp to get mad when someone pokes him more than twice. Pokes
  are now counted per member as a streak (`HouseTalk.poke(guild, user, now)`):
  each poke within `POKE_STREAK_GAP` (10 minutes) of that member's last adds
  one; other members' pokes never count toward it.
- `poke_flavor` takes the streak: from `POKE_MAD_AT` (3) he is always
  `PokeFlavor.MAD`, from `POKE_FED_UP_AT` (5) always `FED_UP`. Below that it
  rolls as before; `ANNOYED` now only comes from being hangry.
- Mad and fed-up prompts let him be mean like a kid in a huff ("big meanie
  head") but never cruel. A Baby or Child gets a full tantrum. The egg
  rattles away, or turns its back.
- `POKE_SPAM_WINDOW` and `POKE_SPAM_POKES` are gone.
- Tests: `tests/test_voice.py`, `tests/test_conversation.py` (poke streaks).

## 2026-10-29 (Status and Vault posts locked; prompt reference)

- Myra asked for the Status and ViiBR Vault Studio posts to be locked like the
  FAQ: they are boards Wisp keeps updated, not places to chat. Their
  `StudioThread` specs now have `locked=True`; `!wisp setup` locks existing
  ones. Wisp still edits and posts in them (he does the same in the FAQ).
  Jam Space, Mealtime and Burrito stay open.
- `DOCS/wisp_prompts.md`: every prompt Wisp uses (egg, each stage, poke,
  chiming in, mood and Monster Pox layers, goodbye), generated from the code.

## 2026-10-28 (Wisp's emoji tags with a missing colon)

- Myra saw tags come through broken when the AI dropped a colon. `parse_reply`
  now converts `:name` and `name:` (one colon missing) when the name is a known
  expression and the match is a whole token: not inside a word, a URL, a time
  such as `3:00`, a ratio or a tag. Unknown names in those forms stay plain
  text (`Note: hi`), except names starting `wisp_`, `snack_`, `gift_`,
  `keepsake_` or `badge_`, which are removed like the full form.
- Half-formed Discord codes the AI writes itself (`<:name:>`, `<a:name:>`,
  `<:name:123` with no `>`) are converted when known and removed when not. A
  complete `<:name:id>` / `<a:name:id>` is never touched.
- Converted names still land in `Reply.expressions` (his favorite-emoji count).
- Tests: `tests/test_voice.py` (every form, edges, plain colons, unknown names).

## 2026-10-27 (FAQ banner pictures: one message per question)

- Myra found the page-shaped FAQ pictures shrank in Discord until the text was
  tiny, so the FAQ now uses 35 banner pictures, one per question, in
  `ASSETS/faq/` named `{NN}_{section}_{k}.png`. The 11 one-per-section
  pictures are removed.
- `cogs.faq.FaqSection.pictures` is a tuple of file names (was one `picture`).
  The 11 sections and titles are unchanged. `FAQ_PICTURE_COUNT` is the total.
- `fill_faq` posts every picture as its own message (one file each, so Discord
  shows each large, not as a grid), in order, with no pings. The first post's
  table of contents links each section title to that section's first picture;
  `table_of_contents` takes every picture's message id and raises `ValueError`
  unless there is one per picture. The 11 links come to about 1,200 characters,
  well under the 2,000 limit (tested at the largest possible ids).
- All posted ids are still stored in `settings.faq_message_ids`, even when
  posting stops part way, and the old stored ids, including the earlier
  one-per-section posts, are deleted first. Missing pictures still raise
  `FileNotFoundError` before anything changes.
- `ensure_studio` rebuilds the FAQ when the stored id count is not 35, so a
  restart replaces the earlier 11-picture FAQ by itself.
- No schema change: `faq_message_ids` is `TEXT` (up to 65,535 bytes); 35 ids
  are about 750 bytes as JSON. A repo test round-trips 500 ids on the real
  database.
- Tests: `tests/test_studio.py` (one file per message in order, links to each
  section's first picture, one-per-section posts deleted on rebuild, partial
  failure after 19 pictures stored, missing picture, contents length, code and
  repo pictures agree) and `tests/test_repos.py`. README updated.

## 2026-10-27 (lunchbox artist lookup: review fixes)

- Only a 404 or 410 song page now means "no artist" (kept as ""). Any other
  answer than the page (5xx, 429, 403, a redirect) raises
  `aiohttp.ClientResponseError` from `ShareLinkResolver.artist`, so the
  lunchbox shows `listen ♪`, logs a warning and asks again next time instead
  of keeping "" for good. Share-link resolving (`resolve`) is unchanged; the
  lunchbox is the only caller of `artist`.
- An artist name is put on one line (`cogs.share_links.one_line`: every run
  of whitespace, line breaks included, becomes one space) before it is kept
  and again when the link is drawn, so it can never break a box line.
- Tests: `tests/test_share_links.py` (404/410 name none; 500/503/429/403/301
  raise; names with line breaks) and `tests/test_wisp_lunchbox.py` (a busy
  site leaves the artist unknown and the next view stores it, on the real
  database; a stored name with line breaks is drawn on one line).

## 2026-10-27 (house style v2.1: spacing, matching bars, wrapping)

- Myra's spacing pass (`DOCS/specs/2026-10-27-house-style.md` is updated to
  v2.1). Presentation only; every behaviour stays.
- Burrito's post is her text byte for byte (blank lines, 6 `𝄚` each side, a
  22-`═` box, two wrapped lines), and `!wisp setup` now edits an existing
  Burrito starter whose text differs (`StudioThread.current_content`). A
  starter that is gone is left alone; a failed edit is posted in the thread
  as `Error in updating the first post of Burrito, Fairy God-bot: ...`.
- `wisp.text.visual_width` estimates how wide a line looks in Discord from
  one table (`WIDTHS`), calibrated on her Burrito post (a 22-`═` box holds
  every line and breaks where she broke them; 6 `𝄚` around its title match a
  20-`𝄚` bottom bar) and on her Vault padding (a space is about 0.22 em). A
  custom emoji counts 1.375 em and a mention 6 em.
- `wisp.text.bars(title)` gives the title bar and a bottom bar sized to look
  as wide; every layout's box top and bottom have the same number of `═`.
  Widths: status card (and waiting card) 25 (a full bar line: 10 meter
  emojis and `│100%`), Vault 24 (the widest badge row), Snack Pack,
  lunchbox, leaderboard and Burrito 22.
- `wisp.text.wrap` breaks every line wider than its box at word boundaries
  into `║ ` continuation rows: at single spaces, between emoji (a line of only
  emoji wraps between them) and before a `・`, which then leads the next row
  (never ends one). A full row breaks before its last `・` part so each part
  keeps together (`║ ・ peak Teen` / `║ ・ hatched by @someone`), and a
  badge's reason moves down whole (`║ ・Bandmates only`); never inside Myra's
  padding, bold text or a masked link.
- Blank `║` lines are back exactly where her drafts have them: the status
  card (after the box top, after the DAY section, after the meters, after the
  fed and the tracks lines, after the hints, before the box close; the
  waiting card the same), the Vault (after the box top and after the snack
  rows) and the leaderboard (after the intro sentence and its wrapped lines,
  after each list). The Snack Pack and lunchbox drafts have none.
- Status card meters: each bar moves down onto its own line under its label
  (`║𝄡 Care`, then `║{bar}│65%`), nothing else in the block changes, and the
  three meters follow each other with no blank line. The label padding is
  gone with the bar (`wisp.card.LABEL_PADDING` removed).
- Lunchbox song links are masked links named for the song's artist
  (`║𝄡 [Foggy X Music](url)`), or `[listen ♪](url)` when unknown (Myra: "just
  do the artist"). Never broken across lines; a long artist is shortened with
  `…` to fit the box; markdown in the name is escaped.
- The artist comes from the song page's schema.org `byArtist`
  (`ShareLinkResolver.artist`, `cogs.share_links.artist_on_page`). Small
  calls, made here: it is looked up lazily, the first time the lunchbox shows
  a song (all shown songs at once), not when the favorite is picked, so the
  daily tick never waits on viibrmusic.com and each song is asked about once.
  The result is kept in the new column `favorites.artist` (added on startup;
  NULL = not looked up yet, "" = the page names none). When the site cannot
  be reached, the link reads `listen ♪`, a warning is logged (no channel
  post: the lunchbox itself worked) and the lookup is tried again next time.
- Tests: `tests/test_text.py` (widths, calibration, bars for every layout
  title, wrapping rules), `tests/test_card.py`, `tests/test_studio.py`
  (Burrito's exact text, setup updating the old starter, a missing starter,
  a failed edit), `tests/test_vault.py`, `tests/test_snacks.py`,
  `tests/test_badges.py`, `tests/test_gifts.py`, `tests/test_magazines.py`,
  `tests/test_wisp_lunchbox.py` (artist links against a local song-page
  server) and `tests/test_share_links.py`; `tests/layout.py` gains
  `assert_fits_its_box` for the fullest layouts.

## 2026-10-27 (Rockstar magazines)

- While the living Wisp is a **Rockstar**, the Vault shows a `# **Magazines**`
  section between Badges and Gifts: `VIIBRATIONS cover・{mini} 100 WC` and
  `Music & Science cover・{mini} 100 WC`, `・owned` once bought this life, and a
  "Get a magazine" menu under it with the covers the member can still buy. At
  every other stage (and between Wisps) the section and menu are absent.
- Buying spends 100 WC (`MAGAZINE_COST`), with the usual refusals: banned,
  can't feed, short of WC (Wisp's not-enough-points line), or already owned
  this life (`♪ You already have the VIIBRATIONS cover for Wisp v1.`). A menu
  left open after he stops being a Rockstar answers
  `♪ The magazines are gone from the shelf.` and nothing is spent. A purchase
  refreshes the Vault under `♪ You got the {name}.` and sends the cover's
  picture to the buyer only (ephemeral). A picture that cannot be sent is
  reported as `Error in sending the {name} picture (the purchase went
  through): ...`; the purchase stands.
- Purchases are stored in the new `magazines` table (member, magazine, life,
  version, time; one per member per magazine per life), created by
  `create_tables` beside the live tables.
- The Snack Pack has a `# **Magazines**` section after Badges, only when the
  member owns a cover: `Wisp v3's VIIBRATIONS cover`, every life, newest
  first, cut to fit like keepsakes (at most a quarter of the room).
- Art: posting copies `ASSETS/mags/viibrations_cover.jpg` and
  `ASSETS/mags/musicnscience_cover.jpg` (927x1200, JPEG q88, about 230-250 KB)
  made from the 3477x4500 originals, which are committed alongside.
- FAQ: a "What are the magazines?" Q&A in the Vault and Snack Pack section
  (the section picture needs re-rendering).
- Tests: `tests/test_magazines.py` (section only for a living Rockstar, the
  purchase, the private picture, the refusals, the next life, the Snack Pack
  across lives, the fullest Vault and Snack Pack) and a schema test for the
  new table on a live database.

## 2026-10-27 (`!wisp song`)

- New staff command `!wisp song <link> <words...>`: Wisp posts the words, then
  the link on the line underneath, in the Jam Space thread, exactly as typed
  (no prefix, flair or AI line, no pings, link previews left on so the player
  shows). The staff member's command message is deleted afterwards; a failed
  delete, such as a missing Manage Messages permission, is only logged.
- The link must be an http(s) URL. A missing or bad link, or no words, gets
  the usual one-line usage. A Jam Space that is not set up or cannot be
  reached is reported as `Error in !wisp song: ...` where the command was
  used, nothing is posted and the command message stays.
- Tests: the post, the exact text, the deleted command, bad and missing
  arguments, an unreachable Jam Space, a Discord refusal, a failed delete and
  a non-staff author.

## 2026-10-27 (Monster Pox, Hunger and Burrito's post)

- His once-per-life childhood cold is now **Monster Pox** everywhere members
  read it. His SICK and RECOVERED lines and his AI voice while sick are
  spotty, itchy and feverish with a thermometer instead of sniffly and sneezy,
  and the spots are back. The rules post, FAQ, spec page, README and build
  rulings say Monster Pox. Code names (`is_sick`, `cold_*`, `SICK_*`,
  `Moment.SICK`/`RECOVERED`) are unchanged, and a "cold egg" is still a cold
  egg.
- The food meter's member-facing name is **Hunger** (a full bar means well
  fed): `♪ Wisp ate your Cheese ・ hunger +8`, the Vault and feed menu
  descriptions (`3 WC ・ hunger +5`), the rules post (`・Hunger: tracks and
  snacks...`), two hangry lines that named the meter, the FAQ, the spec page
  and the README. `Life.full` and `FULL_*` keep their names.
- The rules post's sickness line reads `・Once before Adult: Monster Pox for
  {h} h. Faster drain, he can't die, meals count up to {n} a day`, and the
  Last Ember line drops "each". At four-digit numbers it is 1,994 of 2,000.
  (Run `!wisp faq` to refresh the live post.)
- Setup keeps a sixth Studio post, `🧚│Burrito, Fairy God-bot`, created when
  missing and renamed back like the others, its id in the new additive
  `settings.burrito_thread_id` column. Its first post is the house-style frame
  titled `𝔹𝓊𝓇𝓇𝒾𝓉𝑜`, saying Burrito is Wisp's fairy god-bot, to ask him
  anything about how Wisp works right there, and that he points people to
  Wisp's live stats. Wisp never answers or chimes in there (Burrito, a separate
  bot, does). Run `!wisp setup` (or `/wispadmin setup`) once to create it.
- The House notice for recreated Studio posts and setup's "Created threads"
  line quote each name (`recreated "Mealtime", "Burrito, Fairy God-bot".`),
  so a name with a comma reads as one post.
- Tests: the feeding tests for endings now check the Begin again flow (the
  ending is announced, staff are asked, no egg is laid), setup expects six
  Studio posts, and the schema adds `burrito_thread_id` to a live table.
- The FAQ page and the spec page show the v2 status card.
- `/wisp lunchbox`: once the lunchbox is posted, a failure to remove the
  private "thinking" reply is ignored, so the member is no longer told it did
  not work.

## 2026-10-27 (house style v2)

- Myra's house style (`DOCS/specs/2026-10-27-house-style.md`) for the status
  card, the Vault, the Snack Pack, the lunchbox and the leaderboard: a title
  bar (`𝄃𝄞𝄚𝄚𝄚𝄚𝄆 {Title} 𝄇𝄡𝄚𝄚𝄚𝄚𝄂`), the box (`╔`/`╚` with 20 `═`), `#`
  headings `║𝄡𝄚𝄂𝄆 **Name**`, `##` lines `║𝄡𝄚𝄂 text`, `###` items `║𝄡 text`,
  `╠═══⇕` between sections and the bottom bar. Every frame piece lives in
  `wisp/text.py` (`title_bar`, `BOX_TOP`, `BOX_CLOSE`, `heading`, `sub`,
  `item`, `note`, `sections`, `framed`); the old `VAULT_RAIL`/`PACK_RAIL` and
  per-module frame strings are gone.
- Status card: `𝕎𝒾𝓈𝓅 𝕊𝓉𝒶𝓉𝓈`, bars Care, Happy, Hunger (Hunger is the Full
  meter) with the meter app emojis: one `_full` per whole 10% of the shown
  percent and one `_left` when its last digit is 5 to 9, else a space before
  `│` (65% is six full and a left; 90% nine full and a space; 0-4% nothing).
  The egg cards use the same frame (Warmth with the `full_` meter, Hatching and
  Emerging with the `happiness_` meter). The sick line reads
  `he has Monster Pox・{n} h left`. The waiting (Begin again) card is the frame
  with one line, `No Wisp right now. Waiting for staff to begin again.`, on the
  status card and in `/wisp status`. `render_status` takes the emoji lookup.
- The Vault is now one Components V2 message (`VaultLayout`, a `LayoutView`
  with no container): text displays with the snack select under the snacks,
  the badge select under the badges and the collection and gift selects under
  the gifts, up to 4,000 characters of text. Myra's snack and badge names and
  padding, prices in WC with the `wisp_coin_mini` emoji, the balance as
  `wisp coins: {coin} {n}`, the gamble line under Gifts. Purchase notes say WC
  (`♪ Bought Cheese for 6 WC.`, `Your WC are back.`) and the select
  descriptions too. Everything else (private, refusals, the two-step gift
  select, errors) works as before.
- Snack Pack, lunchbox and leaderboard in the frame. Empty sections read
  `none yet` (`nothing saved yet` for snacks). Each lunchbox song is a day and
  sharer line, then its link; each collection a progress line, then its gifts
  and givers while there is room.
- `/wisp lunchbox` is public: it posts in the channel where it was used,
  pinging nobody and with link previews suppressed. Used where Wisp never
  posts (the track drop, or a channel that cannot be placed) it posts in Wisp's
  House and tells the member privately; with no House it is shown only to
  them.
- `wisp.text.SEPARATOR` is Myra's plain divider
  `𝄡𝄚𝄚𝄚𝄚𝄚𝄚𝄚𝄚𝄚𝄚𝄚𝄚𝄚𝄚𝄚𝄚𝄚𝄚𝄚𝄚𝄚𝄚𝄂`. `fit()` and `richest()` measure with
  `text_length` (UTF-16), as the frames' music symbols count twice.
- `wisp_coin_mini` is a coin, not one of Wisp's faces: it is left out of his
  expressions and described as the Vault's coin in the AI prompt.
- CLAUDE.md and README describe the house style, the new divider and the
  public lunchbox.
- The new divider costs 18 more UTF-16 units than the old one, so the FAQ's
  quick rules are tightened to fit: the intro reads "One Wisp for the server:
  share music and he grows from egg to Rockstar.", and the Vault lines say WC
  for spending (`/wisp vault spends WC on snacks and gifts`, `Gifts cost 15
  WC`). 1,946 of 2,000 at today's numbers; the all-9999 guard fits again.
  (Run `!wisp faq` to refresh the live post.)
- Rhyme Duel summaries are measured by `text_length`, and the last-resort cut
  uses the new `wisp.text.clip`, which never splits a character.
- `/wisp lunchbox` acknowledges privately and posts the lunchbox as a message
  of its own in the channel (the private acknowledgement is then removed), so
  a failure is told only to the member and still reported in the channel.

## 2026-10-27 (begin again)

- No egg is laid on its own after an ending any more. A death, a cold egg and
  an old-age farewell are each announced as before (the ending post and
  picture, the Last Embers and goodbyes, the badge sweep, the Vault card), then
  Wisp's House asks `♪ Do you want to begin again?` with a persistent **Begin
  again** button (`wisp:begin`), pinging nobody.
- Only staff (`is_staff`: the app owner, Manage Server or a staff role) can
  press it; anyone else hears `♪ Only staff can start a new Wisp.` privately.
  A press lays the next egg under the guild lock exactly as the automatic path
  did (next version, coal egg halfway hatched after a full life, the new-egg
  post with its picture and Poke Wisp button), updates the status card and the
  House panel at once, disables the question's button and answers
  `♪ A new egg is on its way.` A press that finds a life that is not over (a
  second press, two staff at once, an old question) lays nothing and answers
  `♪ Wisp is already here.`, disabling that stale button too. A press also
  gives any Last Embers an unannounced farewell never gave. Failures are
  reported where it was pressed.
- While waiting, the status card says `♪ No Wisp right now. Waiting for staff
  to begin again.` with the picture of how he ended (no picture when that art
  is missing) and only the Begin again button, so a question that was never
  posted or was deleted can never strand the server; `/wisp status` says the
  same line. The life loop lays nothing for an ended life, also after a
  restart.
- `!wisp begin`, a staff command doing the same as the button: lays the next
  egg after an ending, or answers `♪ Wisp is already here.`
- While waiting, the life loop picks no favorite song and `!wisp punish` posts
  nothing in Wisp's voice (the staff answer notes it, as with no life).
- The quick rules now say "Neglected, he fades; staff start the next egg."
  (Run `!wisp faq` to refresh the live post.) `show_in_thread` gains
  `clear_image` to take a card's picture off.
- A server that has never had a Wisp still gets its first egg from the life
  loop, with no button.
- `!wisp eggs on|off` is gone, with its docs and its place in the staff command
  list. The `settings.lay_eggs` column stays in the live database but is no
  longer read, and the `Settings.lay_eggs` field is removed.

## 2026-10-26 (name ask tags the member)

- When Wisp asks a member what to call him, the post starts with their @tag
  and pings only them, so it isn't lost in a busy chat.

## 2026-10-26 (Myra's status menu, three meters and the childhood cold)

One feature, built in seven steps. Wisp's old single meter is now three, each
with its own job, and Myra's status menu shows them.

### The three meters

- **Full** is the food meter, renamed from "Care" because Care did not read as
  food. Same behaviour: tracks and snacks fill it, it drains daily, he is hangry
  when it is low and dies at 0. The snack confirmation, the Vault and Snack Pack
  dropdowns and the status card say "full +n" and "full" instead of "care". The
  database column keeps the name `care` and still holds Full, so nothing is
  renamed or migrated for it.
- **Happy** is how many different members chatted with him in the last 24 hours
  (full at 5). A member's first poke or mention of the UTC day records a new
  `chat` interaction and gives 1 Vault point (`CHAT_POINTS`); later pokes and
  mentions that day give nothing. Only members who can feed Wisp and are not
  banned earn it; everyone else can still talk to him. If the credit fails (a
  database error) it is reported in the channel and Wisp still replies. A chat
  counts toward Wisp learning a member's name, but not toward bond, growth,
  caretakers, the "fed by" line or the stage-up keepsake. Feeding and playing no
  longer raise Happy. It still drives Rockstar.
- **Care** is a new meter for rhyme duels and gifts, 0 to 100. It starts at 50
  when he hatches and drains 10 a day while he is alive (`CARE_*` in
  `wisp/rules.py`). Each Rhyme Duel that counts as play adds 10, and every gift
  bought adds 8, whether he keeps it, passes on it or already kept one today,
  since the points are spent either way. A refused gift adds nothing.
- Each Rhyme Duel that counts as play (the daily limit of 5, a scored rhyme and
  the right to feed) also pays 1 Vault point (`PLAY_POINTS`).
- Below 30 Care he is lonely. Hangry still wins when Full is low too. Lonely only
  changes how he talks: his AI voice is told he is lonely and grumpy (never
  blaming anyone), and pokes, chat fallbacks and Baby talk have lonely lines.
  Every other moment uses its happy lines when he is lonely. It never hurts him:
  no death, no growth penalty.
- The first time Care drops below 30 he posts once in the House (again after it
  climbs back to 30 and drops again), with a picture for his stage picked at
  random from `LONELY_PICTURES`: Baby `cry_baby.gif` or `grumpy_baby.png`,
  Child `grumpy.gif`, Teen and older `cry_teen.gif`. A missing picture means a
  text-only post. A lonely Wisp's track reaction in Mealtime shows `wisp_sad`.
- New repo counts for the card: `chatters_since`, `feeders_since`,
  `chatted_today` and `tracks_today`.

### The childhood cold

- Once per life Wisp catches a cold, like the chicken pox. When he is a living
  Baby, Child or Teen the life loop rolls when it is due: a random time 1 to 12
  days after he hatched (`COLD_EARLIEST`, `COLD_LATEST`). Adult needs 14 days, so
  every Wisp who grows up has had it. A due cold starts before the growth check
  on the same tick, so even after days offline he catches it before he can grow
  to Adult. Adults and older never catch one, and a living young Wisp from before
  this change gets his cold rolled on his next tick.
- The cold lasts 48 hours of credited time (`SICK_FOR`); frozen and offline time
  beyond the usual 15 minutes do not count, and a frozen Wisp never starts one.
  If he grows a stage while sick, the cold carries on.
- While sick his Full drains 1.5 times as fast (`SICK_DRAIN_MULTIPLIER`), but the
  drain never takes it below 1 (`SICK_FULL_FLOOR`), so he cannot die while sick.
  He can still be hangry and fading, and those posts still come. Normal rules
  come back when he is better.
- While sick each member's daily meal cap is 30 instead of 15
  (`SICK_EXTRA_MEAL_CAP`), room for about one extra song and one extra snack.
  `meal_grant` takes the cap and `daily_meal_cap(life)` gives it.
- He posts once in the House when he catches it (with `sick_baby.png`,
  `sick_child.png` or `sick_teen.png` from `ASSETS/moments/` for the stage he is
  in; text only if the file is missing) and once when he is better (with his
  stage picture). Both have their own canned lines. While sick the status card
  and the Poke Wisp panel show his sick picture, and his AI voice is sniffly and
  sneezy.

### The status card

- The card follows Myra's template (`DOCS/specs/status_menu_template.txt`) in her
  frame, kept exactly as she wrote it. It is still posted in the Status thread
  and by `/wisp status`, with the same picture and buttons.
- Living Wisp: `𝐃𝐀𝐘 **{day}**`, then the bars Full 🟦, Happy 🟪 and Care 🟥. A bar
  is one square per 10% (rounded half up, filled squares only, so 0% shows none)
  and then `│{percent}%`; the squares follow the shown percent. While he has his
  cold a line under the DAY line says `・he has a cold・{hours} h left` (hours
  rounded up).
- "Fed by {nn} people today" counts only members who fed him or gave a snack
  (FEED, SNACK, FREE_SNACK) since UTC midnight, "person" for one. Chats and games
  no longer count. A new line shows today's ViiBR and Suno tracks.
- The hints mention Wisp and the House channel (or say "in his House" when none
  is set) and point to `/wisp snackpack`. The life stage is in bold capitals,
  such as 𝐎𝐋𝐃 𝐅𝐎𝐆𝐄𝐘.
- Egg and hatching cards use the same frame without the DAY line: Warmth 🟧 and
  Hatching 🟨 for an egg, Emerging 🟨 while hatching, stage 𝐄𝐆𝐆 or 𝐇𝐀𝐓𝐂𝐇𝐈𝐍𝐆, and
  "Poke the egg".
- The card no longer shows the life's version number (her template has none).
- Bar label padding is one table, `LABEL_PADDING` in `wisp/card.py`, to tune from
  Myra's screenshot: Full 8, Happy 3, Care 6, Warmth 3, Hatching 1, Emerging 1
  spaces.

### The divider

- Myra's divider `❱❱━━━━━━━━━━━━━━━━━━━━━━━━━━❰❰` replaces the old
  `・♪ ────────・──────── ♪・` line in every Wisp post that uses it. The project
  rules now allow Unicode emoji in designed text (the status card and the
  divider); AI replies and canned lines stay emoji free.

### Words members read

- The quick rules post in the Wisp FAQ explains the three meters, the points for
  first pokes, chats and duels, and the cold with its bigger meal limit. It was
  already near Discord's 2,000 limit, so some wording is shorter: "takes his
  place" became "takes over", the Snack Pack and lunchbox pointers share a line
  under the Vault, the Old Fogey and farewell lines are one line, the talking
  section keeps what talking earns and who chimes in, and the bond tiers read
  "Familiar 50". It is counted with `text_length` and still fits at four-digit
  numbers.
- The README has a section on the three meters and the cold, the spec page
  `DOCS/wisp_tamagotchi.html` describes them (Full, Happy, Care, the cold, duel
  points and the new card), and `DOCS/BuildRulings.md` has the rulings.
- The FAQ pictures in `ASSETS/faq/` still show the old wording and need
  re-rendering; the sentences are listed in the task 7 report.

### Database

- Five new `lives` columns, all added to the live table at startup, nothing
  renamed or dropped: `fondness DOUBLE NOT NULL DEFAULT 50` (the Care meter),
  `lonely_warned BOOL NOT NULL DEFAULT 0`, `cold_due_at DATETIME NULL`,
  `cold_left DOUBLE NOT NULL DEFAULT 0` and `had_cold BOOL NOT NULL DEFAULT 0`.
  The old `care` column still holds Full. The `chat` interaction fits the
  existing `kind` column.

## 2026-10-25 (farewell art)

- When Wisp dies of old age, the farewell post shows his flame burning down
  until only a coal and his headphones are left. It plays once. The Last
  Ember posts after it keep the coal picture.

## 2026-10-25 (Old Fogey sigh)

- Removed again the same day: Myra is making a better one. The grew-old post
  uses the still Old Fogey picture until then.

## 2026-10-25 (Vault and Snack Pack frames)

- The Vault shop follows Myra's template: the balance above a ViiBR Vault
  frame with the `viibr_logo` emoji, and inside it each snack and badge as its
  emoji and price, then the gift collections. Names, care and bond stay in the
  dropdowns.
- The Snack Pack follows her template: a box with the member's mention and
  balance, then Snacks ("cheese :snack_cheese: x2"), Keepsakes and Badges
  ("Wisp v1's" and the item's emoji). An item whose emoji is missing shows
  its name.
- Message length is counted in UTF-16 units, so the frame's music symbols can
  never push a message past Discord's limit.

## 2026-10-25 (egg art)

- New egg picture for the status card, the Poke Wisp panel and new-egg posts.
- An egg born from the Last Ember's coal has its own glowing coal egg picture.
- An egg that goes cold is posted with a cold blue egg picture.

## 2026-10-24 (faster answers, the free snack in the Vault)

- The AI chain asks Groq first, then the Gemini fallback model, the Gemini
  chat model and OpenRouter. Each provider gets 8 seconds (was 12).
- The AI chain and the share-link resolver open no new HTTP session once
  closed, so a request still running at shutdown no longer leaves an
  unclosed session behind.
- The log has one line per AI answer (provider and time) and one per poke or
  mention (time from receiving it to posting). Keys and prompts are never
  logged.
- The Vault's Snack Box starts with the free Sine Wave and how to feed it;
  the buy select still lists only paid snacks.

## 2026-10-24 (staff review fixes)

- `!wisp staff add` refuses @everyone, and a stored @everyone row never makes
  anyone staff.
- Retired badges keep their real names in the Snack Pack ("ViiBR Roadie").
- Setup refuses a House that is also the track drop.
- When staff cannot be told apart because the database or Discord failed,
  nobody counts as staff and nothing is posted; the failure is logged.
- `!wisp eggs` takes on or off in any case.
- Bare `!wisp` is not talk to Wisp either.
- The Snack Box is ordered by price: Sine Wave, Cloud, Jelly and Juice Wave,
  Spicy Wave, Cheese, Pickles, Glitter Wave, ViiBR Wave.

## 2026-10-24 (panel picture)

- The Poke Wisp panel in Wisp's House shows his current picture, the same one
  as the status card. Setup attaches it to a new panel, or to an existing one
  without a picture. The life loop changes only the attachment, only when the
  picture changes (once more after a restart), and leaves a missing panel,
  missing art or an ended life alone. A refused picture uses the status
  card's fallback.

## 2026-10-24 (four badges)

- The Vault sells four badges: Pickle Diplomat (25 points, bond +5), Flame
  Keeper (100, +15), Team ViiBR (250, +25, replacing Team Wisp) and Bandmate
  (250, +25, Bandmate tier only). Egg Warmer and ViiBR Roadie are no longer
  sold.
- Startup moves stored `team_wisp` badge roles and purchases to
  `team_viibr`; repeating it changes nothing.
- Setup renames a badge role whose name is not its badge's ("Team Wisp"
  becomes "Team ViiBR"), and deletes the roles Wisp stored for badges no
  longer sold, then forgets them. A failure is posted where setup ran and
  the role stays stored for the next setup.
- A badge bought before it was retired stays in the Snack Pack under a name
  made from its key ("Egg Warmer"), and the sweep still takes its role back.
- Badge icons for the four badges are in `ASSETS/badges`.

## 2026-10-24 (staff command follow-ups)

- `/wispadmin setup` and `/wispadmin faq` are back as slash commands beside
  `!wisp setup` and `!wisp faq`, sharing their logic. The group needs Manage
  Server by default, answers privately, and turns away anyone who is not
  staff with "That command is for staff."
- Setup pins a Poke Wisp panel in Wisp's House ("♪ Poke Wisp", with the Poke
  Wisp button). Its id is kept in the new settings column
  `house_panel_message_id`, added to a live table at startup. A rerun leaves
  it alone, re-pins it or gives back its button, and posts a new one when it
  was deleted. A failure, such as a missing Pin Messages permission, is
  posted where setup ran.
- Wisp's House conversation ignores `!wisp` commands: they are not answered,
  not chimed in on and not kept as chat context.

## 2026-10-24 (staff commands move to !wisp)

- Staff commands are typed text commands now: `!wisp setup`, `roles`,
  `food`, `freeze`, `unfreeze`, `eggs`, `faq`, `punish`, `unban`, `strip`
  and `resetname`, with the same behaviour as before. The `/wispadmin` slash
  group is gone; members' `/wisp` commands are unchanged.
- Staff are the app owner, Manage Server holders and members with a staff
  role. `!wisp staff add|remove|list` manages the staff roles, kept in the new
  `staff_roles` table (created at startup when missing). Anyone else is
  ignored without a reply.
- Answers are public, in the channel the command was used in, or in Wisp's
  House from the track drop. Wrong arguments get a usage line, an unknown
  command gets the list of commands, and a failure is posted where the
  command was used. `!wisp punish` now posts one public answer, the log line
  with the reason, instead of a log line plus a private reply.
- Bare `!wisp` gets no reply; it is kept for the help menu. Mentioning Wisp
  never runs a command.
- Bot messages that named `/wispadmin` now name the `!wisp` command.

## 2026-10-24 (eggs switch)

- `/wispadmin eggs on|off`. Off: when a life ends no egg is laid, by the
  ending or by the life loop's self-heal, and the House says once "No new egg
  for now". The ending is still announced, the Last Embers still given and
  the badge roles still taken back. On: the next tick lays the egg, a coal egg
  after a full life. A living Wisp is unaffected.
- New settings column `lay_eggs` (default on), added to a live table at
  startup.

## 2026-10-24 (poke and badge review fixes)

- A badge bought again in a new life keeps its role: the purchase marks the
  member's older purchases of it as done, and a sweep that takes a role off
  while the same badge is bought for the current life gives it straight back.
- A purchase found already recorded is refunded and refused, and a role that
  fails to be given for a network reason (not only a Discord error) is
  refunded too.
- Setup stops at the first missing permission and reports it once; a new
  badge role that cannot be stored is deleted again and reported.
- The badge sweep stops for the tick at a missing permission.
- Wisp's own emojis: only names Discord allows (2 to 32 ASCII letters,
  digits and underscores) are read, a server emote's name is never read out
  as words ("a ViiBR emote of Wisp"), and `badge_<key>` emojis read as "your
  <Badge> badge".

## 2026-10-24 (badges, take two)

- Badge roles come off through a sweep on every life loop tick: each
  purchase of an ended life whose role is still on is taken back and marked
  (new `badges.removed_at` column and an index on it, added to a live table
  at startup). A restart between the new egg and the removal heals on the
  next tick, a marked purchase is never handled again, and a failure is
  retried each tick and reported once per streak.
- Each badge has its own House phrase: "joined Team Wisp", "is now an Egg
  Warmer", "is now one of Wisp's Bandmates" and so on. The member's note
  reads "You got the Team Wisp badge".

## 2026-10-24 (badges)

- The ViiBR Vault sells six badges, vanity roles worn for the current Wisp:
  Egg Warmer and Pickle Diplomat (25 points, bond +5), Flame Keeper and ViiBR
  Roadie (100, +15), Team Wisp and Bandmate (250, +25; Bandmate only at the
  Bandmate bond tier). Badge bond is outside the daily casual cap. The Vault
  lists them with "owned" or "Bandmates only", and a "Get a badge" select
  offers the ones the member can get now.
- A purchase is made under the guild lock; the role is given after it. If
  Discord will not give the role, the points, the purchase and the bond are
  all undone, the failure is posted where it happened and the member is told.
- The House announces "{name} is now a {badge}" with a new Badge Bought line.
- When a life ends, its buyers lose those roles (members are fetched by id; a
  member who left is skipped). The next Wisp sells every badge again.
- The Snack Pack has a Badges section: every badge ever bought, as "Wisp vN's
  {badge}", with its `badge_<key>` emoji when uploaded.
- `/wispadmin setup` creates the missing badge roles (by stored id, so a
  deleted one is recreated), with `ASSETS/badges/<key>.png` as the icon when
  it exists and the server has role icons, and adds icons later. Wisp needs
  Manage Roles.
- New tables: `badge_roles` and `badges`, created at startup.

## 2026-10-24 (Poke Wisp)

- A Poke Wisp button on the status card (next to Feed Wisp) and on the
  House's new-egg and coal-egg posts. A poke posts "{name} poked Wisp" (or
  "poked the egg") and his AI reaction in the House, in his stage's voice,
  and answers the member privately. Each poke rolls a flavor: tickled most
  often, sometimes startled or curious, woken up after 2 quiet hours or
  between 3 and 7 AM UTC, annoyed by 3 pokes in 2 minutes or when hangry.
  The egg has its own sleepy, grumpy and ticklish versions. A failed AI
  falls back to an egg poke line or a new Poked line. Banned members, no
  life and the cooldown are refused privately. A poke earns nothing.
- Mentions and pokes share one talk cooldown per member, kept on the bot
  with the House's recent chat.
- The status card says "poke him, or mention @Wisp in his House" ("poke the
  egg" for the egg).
- Wisp recognises his own emojis: a message to him that uses one of his app
  emojis or an emote with "wisp" in its name tells the AI what it shows (his
  happy face, a gift, a keepsake, a snack).
- The Baby is no longer offered the "no u" GIF.

## 2026-10-24 (the egg and baby talk, and dropped connections)

- The egg and the baby answer through the AI, so pokes stop repeating. The
  egg (hatching too) replies with one short line of wordless third-person
  action, reacting to how fed and warm it is, whether it is a coal egg, how
  far its hatching is, and whether the poker fed it or fed it most. Now and
  then it posts its own `wisp_egg` emoji, which no hatched stage is offered.
  The baby answers with baby noises and single words, fussy when hangry,
  never swearing; he keeps the pickle tag and may use one expression. When
  the AI fails, the old egg and baby lines are the fallback. The egg's
  replies save nothing; the baby's save a pickle stance.
- Database reads retry once on another connection when the connection was
  lost (MySQL errors 2006 and 2013); the lost connection is closed so the pool
  never hands it out again. Writes are never retried, since a lost write may
  already have been applied. Pooled connections are recycled after 4 idle
  minutes instead of an hour, since the network drops idle ones.

## 2026-10-24 (new toys)

- Three new gift collections in the ViiBR Vault: Tamagotchis (Hawaikotchi,
  Mimitchi, Tamagotchi Nano, Welcotchi), Tetris (Tetris Handheld and the I,
  L, T, S and Z Blocks; six gifts) and Jewels (Amethyst, Crystal, Rainbow
  Jewel, Ruby). Their gifts are named as they are, without a collection
  noun, and "an L Block" and "an S Block" read right.
- Giving a gift is two steps: pick a collection (its first gift's emoji and
  how many are left), then one of its gifts. Neither select can pass
  Discord's 25 options. A collection someone gave from a moment ago is
  refused with the reason.
- Gift and keepsake art is looked up as an animated GIF first, then a PNG.
- The Old Fogey keepsake is the Time Piece (it was the Reading Glasses,
  which nobody had earned yet).
- The Vault's Gifts and the lunchbox's Collections fit one message in the
  worst case: a collection shows each gift while there is room, else only
  how many are left or its progress.

## 2026-10-24 (milestone keepsakes)

- Wisp's big moments give a keepsake to the member who was there: the
  Eggshell when the egg starts hatching (to the member whose feed filled it),
  the First Spark, Teen Spark, Adult Spark and Guitar Pick when he grows into
  a Child, Teen, Adult and Rockstar, and the Reading Glasses when he grows
  old (to the member of the latest interaction with that life). Nobody gets
  one when nobody was there or the member is banned; each is given once.
- Wisp's House announces it with a new line, and attaches
  `ASSETS/keepsakes/<kind>.png` when it exists. The Last Ember post attaches
  `ASSETS/keepsakes/last_ember.png` the same way.
- The Snack Pack shows each keepsake's app emoji `keepsake_<kind>` when it is
  uploaded.
- The rules post says "Be there as he grows to win a keepsake".
- Share links: a redirect with an unparseable address names no song instead
  of raising, and link patterns match ASCII only, so Unicode case folding
  cannot pass a non-ASCII URL for a link.
- New keepsake kinds; no new columns.

## 2026-10-24 (viibrmusic.com share links)

- Fix: viibrmusic.com share links (`https://viibrmusic.com/s/<code>`, the
  links members actually post) feed Wisp. Before, only
  `viibrmusic.com/songs/<id>` links counted, so ViiBR tracks were ignored.
- `wisp/links.py` recognises a share link as a `ShareLink`; the feeding cog
  asks viibrmusic.com which song it names (one request, redirects read, not
  followed, one www hop allowed, `User-Agent: WispBot/1.0`), outside the
  guild lock. The song's key is `viibr:<id>`, so a share link and the song's
  own link feed him only once. Mealtime shows the link as posted.
- A share link for no song (404, or a redirect that is not a song page) is
  ignored. A timeout or network error skips the feed and is posted in Wisp's
  House.
- New rule `VIIBR_RESOLVE_TIMEOUT` (5 seconds).

## 2026-10-23 (the Studio's look)

- The Studio threads have Myra's names: `☀️ | Status`, `🧡 | Mealtime`,
  `⚡｜Jam Space`, `🔒| The ViiBR Vault` and `📙｜Wisp FAQ` (was How Wisp
  Works). Setup renames a thread whose name differs. Wisp's messages use the
  plain titles, without emoji.
- Each Studio thread's first post carries its thumbnail picture
  (`ASSETS/thumbs/`, `ASSETS/vault.png`); setup adds one to a first post that
  has no attachment.
- The status card shows Wisp's current picture: the egg (or the coal egg),
  then his stage. It is uploaded only when it changes, once more after a
  restart, and missing art leaves the picture as it is. The House's new egg
  post carries the egg picture too.
- The Wisp FAQ thread is built from pictures: a table of contents with jump
  links, one picture per section (`ASSETS/faq/`), then the quick rules post
  with the current numbers, which `/wispadmin food` keeps editing. An existing
  How Wisp Works thread is renamed and filled.
- `/wispadmin faq` ("Rebuild the Wisp FAQ thread.") deletes Wisp's own FAQ
  posts and posts them fresh.
- The rules post is headed "Quick rules (current numbers)".
- New column `settings.faq_message_ids` (TEXT, a JSON list of message ids).

## 2026-10-23 (gifts)

- Gifts: the ViiBR Vault sells four collections of four gifts (Lunchbox
  Liners, Alien Dolls, Books, Affirmation Cards) for 15 points each. Buying a
  gift is giving it to Wisp, from a second select under the snack select.
- It is a gamble: he keeps a gift one time in three. A kept gift leaves the
  Vault for this life and gives its giver 5 bond (outside the daily cap) and
  him a bond moment's growth; finishing a collection gives 25 bond more. A
  passed gift goes back to the Vault. Points are spent either way.
- Each collection can be given from once a UTC day, server-wide, and he keeps
  at most one gift a day: later gifts that day go back to the Vault.
- Collections are per life: every new Wisp starts empty and the Vault is
  fully restocked.
- Wisp's House hears every gift, with its picture when he keeps it, and
  `/wisp lunchbox` shows this life's collections.
- The How Wisp Works post explains gifts. To stay under 2,000 characters a
  few of its lines are shorter, and the three ban lines are now one.
- New table `gift_attempts`; interactions gain the kind `gift`.

## 2026-10-23 (Wisp's lunchbox)

- `/wisp lunchbox` ("See the things Wisp keeps in his lunchbox.") shows, only to
  the member who asks, what Wisp keeps: his favorite songs, his favorite snack
  and his favorite emoji. Anyone may look; it is read-only.
- Favorite songs: the first life-loop tick after UTC midnight picks one of the
  previous day's viibrmusic.com feeds at random and posts it in Mealtime with a
  new line from Wisp. A day without viibrmusic.com tracks has no pick, and a
  day is never picked twice. Picks belong to the guild and carry across lives.
  The lunchbox shows the newest ten.
- Favorite snack: every Wisp picks a random favorite snack when he hatches.
  Feeding it to him gets its own delighted line instead of the usual one.
- Favorite emoji: the expression he has used most in his AI replies and
  chime-ins in the guild, skipping any that is no longer uploaded.
- The How Wisp Works post and the README list Wisp's lunchbox.
- New tables `favorites` and `expression_uses`; new column
  `lives.favorite_snack`.

## 2026-10-23 (Snack Packs)

- Members' own box is now the Snack Pack. `/wisp lunchbox` is renamed
  `/wisp snackpack` ("See your snacks and keepsakes."), and the Vault card's
  button is "Open my Snack Pack" (custom id `wisp:snackpack`). It still holds
  saved snacks and keepsakes such as a Last Ember.
- The Vault intro, the How Wisp Works post and this README say Snack Pack; a
  Last Ember goes in its sharer's Snack Pack.
- The cog is `cogs/snacks.py` (the Snack Box shop, the Snack Pack and the Feed
  button). The lunchbox name now belongs to Wisp's own lunchbox.

## 2026-10-23 (errors in place)

- There is no errors channel any more. Every error is posted as plain text in
  the channel or thread where it happened: a command, button or form failure
  in the channel it was used in (the Status thread for the Feed button), a
  Mealtime forward in Mealtime, a Studio card or pin in its thread, a Rhyme
  Duel in its thread, a conversation reply in Wisp's House.
- Wisp never posts in the track drop. Errors there, and errors with no channel
  (the life loop, startup, the next egg, recreated Studio threads, the AI
  voice), go to Wisp's House, the life loop and startup ones to every guild's
  House. If the post fails where it happened, the House is tried once; then
  the error is only logged.
- The member is told "That didn't work. The error is posted in this channel."
- `/wispadmin setup` no longer takes an `errors` channel, and the
  `error_channel_id` setting is gone. A live table that still has the column
  only logs a schema warning.
- `/wispadmin punish` posts its log line, reason included, publicly in the
  channel the command was run in. If that post fails, the reply says so.

## 2026-10-23 (plan 2 final fixes)

- Staff see every error: a life loop failure is posted to every guild's errors
  channel, and a cog that fails to load at startup is posted once the bot is
  ready.
- Startup refuses a stale database: a table missing a column stops the bot
  with a SchemaError naming it. Extra columns are only logged.
- Guild settings and qualifying roles are cached in the bot, so most messages
  no longer wait on the database, and the errors channel still works during a
  database outage. The track drop only reads settings for messages with a
  track link.
- Only qualifying members (Active Lounger or higher who have opened
  `/wisp board`) can use the Feed Wisp button or eat snacks with him. Rhyme
  Duels stay open to everyone, but only qualifying members get play credit.
- `/wispadmin food viibr suno` sets each track's meal points per guild and
  updates the How Wisp Works post. Until set, the values in `wisp/rules.py`
  apply.
- At the daily meal limit a snack, the free Sine Wave included, is refused and
  kept for tomorrow.
- Wisp only meets members once he has hatched.
- Mentioning Wisp's role counts as talking to him.
- When every AI provider is cooling down, Wisp falls back to his canned lines
  at once instead of waiting on each provider.
- No send can ping anyone, and more emoji are filtered from AI replies.
- Database connections are recycled every hour.
- The README permission list now matches what Wisp uses, and the Vault intro no
  longer mentions song listens, which are not built yet.

## 2026-10-22 (plan 2)

- The ViiBR Vault: the Studio's Lunchbox and Billboard threads are replaced by
  one thread, The ViiBR Vault. Its pinned first post is the leaderboard with
  the Shop the Vault and Open my lunchbox buttons, and carries
  `ASSETS/vault.png` when it exists. Version lines now show the stage, "from
  coal" eggs and full lives.
- Old age and the farewell: Wisp's House hears him grow into an Old Fogey and,
  after a full life, a celebrated farewell as he shrivels into coal. The top
  three sharers of that life who are not banned each get its Last Ember with a
  goodbye from him, then the coal cracks into the next egg, already halfway
  hatched. A neglect death still leaves no gifts and a fresh egg.
- Vault and lunchbox: `/wisp vault` is the shop where points buy snacks.
  `/wisp lunchbox` is the member's own box of saved snacks and keepsakes such as
  Last Embers, with a Shop the Vault button. Pickles now get a reaction that
  depends on the member's pickle stance.
- Talking: members mention or reply to Wisp in Wisp's House. The egg wobbles,
  the baby babbles and from Child on he talks with AI. From Adult on he
  sometimes chimes in on his own and remembers what people tell him. Talking
  earns no bond and no points.
- The How Wisp Works post now explains the Vault, lunchboxes, his whole life
  (Old Fogey, the farewell, the coal egg and Last Embers) and talking to him.
- Wisp's "not enough points" lines point at the Vault instead of the lunchbox.
- Art: `stages/old_fogey.png`, `stages/coal_egg.png`, `events/farewell.png`,
  `eating/eat_pickles_love.gif`, `eating/eat_pickles_hate.gif` and `vault.png`
  are read by the bot when they exist. `DOCS/ArtToMake.md` lists what is left.

## 2026-10-22

Wisp v1 core.

- Feeding: a Suno or ViiBR link posted in the track channel feeds Wisp. One feed
  per message, each link counts once ever, and edits are ignored. Tracks from a
  forum or its threads count.
- Life cycle: care drains over time and is capped per tick so downtime never
  punishes him. He hatches from an egg, grows through baby, child, teen, adult
  and rockstar, and can die of neglect, after which a new egg is laid. Past
  versions are kept.
- Status card: a pinned card in Wisp's Studio that is reposted if staff delete it,
  plus announcements in Wisp's House for hatching, growth and death.
- Billboard: `/wisp board` shows the leaderboard and Wisp's past versions.
- Meeting and names: Wisp meets members as they take part and learns their
  names. Bond grows with daily activity, and happiness reflects recent care.
- Lunchbox: members earn coins, buy snacks and feed them to Wisp with a button,
  with one free snack a day. Most snacks have an eating GIF; the rest post text
  until their art lands.
- Rhyme Duel: `/wisp play rhyme` trades perfect and slant rhymes with Wisp.
- Staff tools: `/wispadmin setup`, role management, freeze and unfreeze, punish,
  unban, strip points and reset name. Errors are reported to staff as plain text.

Not yet: AI voice, compliments and "no u", more games, badges.
