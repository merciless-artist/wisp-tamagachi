# Wisp art still to make

Checked against `ASSETS/` on 2026-12-04. Every stage picture, eating gif,
nap gif, wake-up video, event picture and gift picture exists now. What is
left is mood gifs for some stages.

## How mood gifs are named

Save them in `ASSETS/wispmoods/gifs/` as `<stage><mood>.gif`, for example
`childhappy.gif`. The stage names are `baby`, `child`, `teen`, `adult`,
`rockstar` and `oldfogey`.

☆ One gif for several stages names them all with dashes:
  `teen-adulthappy.gif` shows for both Teen and Adult.
☆ A number on the end adds another option, picked at random:
  `teenlol2.gif`.
☆ Wisp uses a new gif as soon as it is in the folder (after a deploy). No
  code change is needed.
☆ Without a gif for a mood, he just answers in text.

## Missing mood gifs

| Mood | When he uses it | Missing for |
|---|---|---|
| cry | sad moments | Child |
| happy | happy replies | Baby, Child, Rockstar, Old Fogey |
| confused | real confusion (the "huh?" face) | Baby, Child, Rockstar, Old Fogey |
| sus | a suspicious look (also counts as annoyed) | Baby, Child, Rockstar, Old Fogey |
| cocky | a wink or a show-off moment | Baby, Child, Rockstar, Old Fogey |
| sleepy | yawning, tired | Baby, Child, Rockstar, Old Fogey |
| surprised | shocked | Baby, Child, Rockstar, Old Fogey |
| gg | after Rhyme Duel and Wisp's Craving | Baby, Child, Rockstar, Old Fogey |

Teen and Adult have all of these already (most through the shared
`teen-adult...` gifs). Every stage has angry, annoyed and lol.

## Gift gifs

Planned, not built yet: after a gift, Baby will show `babybounce2.gif`
(already made). Still to decide: does it show on every gift or only a kept
one, and on which post. The other stages need excited ones first (nobody
gets a present and then gives a thumbs up). Save them as `<stage>gift.gif`
in `ASSETS/wispmoods/gifs/`.
