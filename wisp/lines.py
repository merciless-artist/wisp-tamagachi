"""Wisp's lines for every moment and mood, and a shuffle-bag picker."""

import random
from enum import StrEnum, auto
from typing import Final, NamedTuple

from wisp.language import Language
from wisp.life import Mood

# ---
# Moments
# ---


class Moment(StrEnum):
    """Things Wisp has something to say about."""

    TRACK_FED = auto()
    SNACK = auto()
    SNACK_FANCY = auto()
    SPICY = auto()
    JUICE = auto()
    PICKLE_HEDGE = auto()
    PICKLE_LOVE = auto()
    PICKLE_HATE = auto()
    QUIET = auto()
    HUNGRY = auto()
    FADING = auto()
    LONELY = auto()
    SICK = auto()
    RECOVERED = auto()
    DIED = auto()
    NEW_EGG = auto()
    EGG_COLD = auto()
    HATCH_STARTED = auto()
    HATCHED = auto()
    STAGE_UP = auto()
    GREW_OLD = auto()
    FAREWELL = auto()
    COAL_EGG = auto()
    LAST_EMBER = auto()
    MEET = auto()
    BANNED = auto()
    NOT_ENOUGH_POINTS = auto()
    RHYME_START = auto()
    RHYME_WISP_STUCK = auto()
    RHYME_PLAYER_STUCK = auto()
    RHYME_START_ES = auto()
    RHYME_WISP_STUCK_ES = auto()
    RHYME_PLAYER_STUCK_ES = auto()
    RHYME_START_FR = auto()
    RHYME_WISP_STUCK_FR = auto()
    RHYME_PLAYER_STUCK_FR = auto()
    EGG_POKE = auto()
    BABY_TALK = auto()
    CHAT_FALLBACK = auto()
    POKED = auto()
    BADGE_BOUGHT = auto()
    SNACK_FAVORITE = auto()
    FAVORITE_SONG = auto()
    GIFT_KEPT = auto()
    GIFT_PASSED = auto()
    GIFT_FULL = auto()
    COLLECTION_DONE = auto()
    KEEPSAKE_WON = auto()
    MESS = auto()
    MESS_LEFT = auto()
    MESS_CLEANED = auto()
    SNIFFLES = auto()
    MEDICINE = auto()
    TANTRUM = auto()
    TANTRUM_MISSED = auto()
    SCOLDED = auto()
    NAP = auto()
    LIGHTS_MISSED = auto()
    LIGHTS_OFF = auto()
    NAP_TALK = auto()
    SNACK_ASLEEP = auto()
    GIFT_ASLEEP = auto()
    MEDICINE_ASLEEP = auto()
    POX_TALK = auto()
    POX_BABY_TALK = auto()
    COLD_TALK = auto()
    COLD_BABY_TALK = auto()
    DRAWING_GIFT = auto()
    DRAWING_BOND = auto()
    DRAWING_TOP_FEEDER = auto()
    DRAWING_LIKE = auto()
    CRAVING_START = auto()
    CRAVING_NOPE = auto()
    CRAVING_WON = auto()
    CRAVING_LOST = auto()
    CRAVING_TIMED_OUT = auto()
    SNACK_WON = auto()
    SNACK_CRAVING_BOUGHT = auto()
    TV_WISH = auto()
    EPISODE_WISH = auto()
    EPISODE_KEPT = auto()


_NAME = frozenset({"name"})
_GIFT = frozenset({"name", "gift"})
_VERSION = frozenset({"version"})
_SNACK = frozenset({"snack"})
_NAME_SNACK = frozenset({"name", "snack"})
_NONE: frozenset[str] = frozenset()

FIELDS: dict[Moment, frozenset[str]] = {
    Moment.TRACK_FED: _NAME,
    Moment.SNACK: _NAME,
    Moment.SNACK_FANCY: _NAME,
    Moment.SPICY: _NAME,
    Moment.JUICE: _NAME,
    Moment.PICKLE_HEDGE: _NAME,
    Moment.PICKLE_LOVE: _NAME,
    Moment.PICKLE_HATE: _NAME,
    Moment.MEET: _NAME,
    Moment.BANNED: _NAME,
    Moment.NOT_ENOUGH_POINTS: _NAME,
    Moment.DIED: _VERSION,
    Moment.NEW_EGG: _VERSION,
    Moment.EGG_COLD: _VERSION,
    Moment.HATCH_STARTED: _VERSION,
    Moment.HATCHED: _VERSION,
    Moment.STAGE_UP: frozenset({"stage"}),
    Moment.GREW_OLD: _NONE,
    Moment.FAREWELL: _VERSION,
    Moment.COAL_EGG: _VERSION,
    Moment.LAST_EMBER: frozenset({"name", "version"}),
    Moment.QUIET: _NONE,
    Moment.HUNGRY: _NONE,
    Moment.FADING: _NONE,
    Moment.LONELY: _NONE,
    Moment.SICK: _NONE,
    Moment.RECOVERED: _NONE,
    Moment.RHYME_START: frozenset({"word"}),
    Moment.RHYME_WISP_STUCK: _NONE,
    Moment.RHYME_PLAYER_STUCK: _NONE,
    Moment.RHYME_START_ES: frozenset({"word"}),
    Moment.RHYME_WISP_STUCK_ES: _NONE,
    Moment.RHYME_PLAYER_STUCK_ES: _NONE,
    Moment.RHYME_START_FR: frozenset({"word"}),
    Moment.RHYME_WISP_STUCK_FR: _NONE,
    Moment.RHYME_PLAYER_STUCK_FR: _NONE,
    Moment.EGG_POKE: _NONE,
    Moment.BABY_TALK: _NONE,
    Moment.CHAT_FALLBACK: _NONE,
    Moment.POKED: _NAME,
    Moment.BADGE_BOUGHT: _NAME,
    Moment.SNACK_FAVORITE: _NAME,
    Moment.FAVORITE_SONG: _NAME,
    Moment.GIFT_KEPT: _GIFT,
    Moment.GIFT_PASSED: _GIFT,
    Moment.GIFT_FULL: _GIFT,
    Moment.COLLECTION_DONE: frozenset({"name", "collection"}),
    Moment.TV_WISH: _NONE,
    Moment.EPISODE_WISH: _NONE,
    Moment.EPISODE_KEPT: _NAME,
    Moment.KEEPSAKE_WON: _NAME,
    Moment.MESS: _NONE,
    Moment.MESS_LEFT: _NONE,
    Moment.MESS_CLEANED: _NAME,
    Moment.SNIFFLES: _NONE,
    Moment.MEDICINE: _NAME,
    Moment.TANTRUM: _NONE,
    Moment.TANTRUM_MISSED: _NONE,
    Moment.SCOLDED: _NAME,
    Moment.NAP: _NONE,
    Moment.LIGHTS_MISSED: _NONE,
    Moment.LIGHTS_OFF: _NAME,
    Moment.NAP_TALK: _NONE,
    Moment.SNACK_ASLEEP: _NAME,
    Moment.GIFT_ASLEEP: _GIFT,
    Moment.MEDICINE_ASLEEP: _NAME,
    Moment.POX_TALK: _NONE,
    Moment.POX_BABY_TALK: _NONE,
    Moment.COLD_TALK: _NONE,
    Moment.COLD_BABY_TALK: _NONE,
    Moment.DRAWING_GIFT: _NAME,
    Moment.DRAWING_BOND: _NAME,
    Moment.DRAWING_TOP_FEEDER: _NAME,
    Moment.DRAWING_LIKE: _NAME,
    Moment.CRAVING_START: _NAME,
    Moment.CRAVING_NOPE: _SNACK,
    Moment.CRAVING_WON: _NAME_SNACK,
    Moment.CRAVING_LOST: _SNACK,
    Moment.CRAVING_TIMED_OUT: _SNACK,
    Moment.SNACK_WON: _NAME_SNACK,
    Moment.SNACK_CRAVING_BOUGHT: _NAME_SNACK,
}
"""Fields each moment's lines may use; pick() requires exactly these.

`name` is the member's display name, `version` is Wisp's version number,
`stage` is the lowercase stage word (child, teen, adult, rockstar), `word`
is the word Wisp opens a Rhyme Duel with, `gift` is a gift's title such as
"Blue Alien Doll", `collection` is a collection's name such as "Books" and
`snack` is a snack's name such as "Jelly Wave".
"""

# ---
# Meals
# ---

_TRACK_FED_HAPPY = (
    "oh this one's GOOD. you made this?? shut the fuck up",
    "headphones ON. world OFF. thank you {name}",
    "wait, run that back. no, the whole thing. again",
    "this is going on the 3 AM playlist. that's the highest honor I have",
    "{name} cooked. I ate. everybody wins",
    "I'm doing a little dance. you can't see it but trust me, it's happening",
    "mmm. I can taste the hook. it's stuck in my teeth now",
    "ok who taught you to do that. I need names",
    "saving this one for later. don't ask where. I have a pocket",
    "my flame just did a little flicker. that's the good kind",
    "full, warm, and a tiny bit in love with this song",
    "you can't just walk in and drop that like it's nothing, {name}",
)

_TRACK_FED_HANGRY = (
    "...finally. holy shit. thank you.",
    "oh thank god. I was about to start licking the drum loops off the walls",
    "food. FOOD. {name}, you beautiful lifesaver",
    "I could cry. I won't. but I could",
    "do you know what silence tastes like, {name}? it tastes like NOTHING",
    "ok. ok ok ok. color's coming back. keep going",
    "my stomach was making noises. bad noises. off-key noises",
    "hell yes. hell YES. more of that, immediately",
    "{name} remembered I exist. I'm writing that down forever",
    "ate it so fast I didn't even get to the chorus. starting over",
)

_TRACK_FED_LONELY = (
    "oh. {name} remembered I exist. thanks for the food. now stay and talk to me",
    "tasty. really. but you could've said hi first, {name}. nobody ever says hi",
    "food's great, {name}. company would be better. nobody hangs out with me "
    "anymore",
    "{name} drops a track and runs, I bet. everybody does. sit DOWN",
    "I'll eat it. I'm still mad nobody's played with me all day, but I'll eat it",
    "a song! from an actual person! I almost forgot what those looked like, {name}",
    "thanks, {name}. my stomach's happy. the rest of me is still lonely and pissed",
    "good track. don't you dare leave yet, {name}. I've been alone for ages",
)

# ---
# Wisp's lunchbox
# ---

_FAVORITE_SONG_HAPPY = (
    "this one's going in the lunchbox. no, you can't have it back, {name}",
    "tucked it in right next to my headphones. it's mine now. keeping it forever",
    "I hummed {name}'s song all day yesterday. it gets a cozy spot in my lunchbox",
    "safe and sound in the lunchbox. I'll take it out whenever I need a hug",
    "into the lunchbox it goes. I'm gonna peek at it every few minutes",
    "{name}, your track lives in my lunchbox now. I'll check on it a lot",
    "wrapped it up real careful and tucked it away. it still sounds warm",
)

_FAVORITE_SONG_HANGRY = (
    "I'm starving, but I'm not eating this one. it goes in the lunchbox, {name}",
    "everything in me says eat it. I'm keeping it instead. that's how much I love it",
    "lunchbox. now. before my stomach gets any ideas",
    "hungry as hell and I still tucked {name}'s track away. that's devotion",
    "keeping this one safe from my own growling stomach",
    "the one thing in my lunchbox I won't eat. {name}'s song. hands off, belly",
)

# ---
# Gifts
# ---

_GIFT_KEPT_HAPPY = (
    "for ME?? it's going straight in the lunchbox",
    "oh I LOVE it. {name}, you get me. into the lunchbox it goes",
    "I'm keeping this forever. like, forever forever. thank you, {name}",
    "look at it. LOOK at it. my lunchbox just got so much cuter",
    "{name} brought me a present and I'm being so normal about it. I'm not",
    "this is my treasure now. nobody touch it. except me. gently",
)

_GIFT_KEPT_HANGRY = (
    "not food. somehow still perfect. I'm keeping it, {name}",
    "I'm starving, and this still made my whole day. lunchbox. now",
    "can't eat it, don't care. it's mine. thank you, {name}",
    "hungry as hell, but the {gift}? ok. ok, I'm smiling. damn it",
    "the plate's empty but the lunchbox isn't. thank you, {name}",
    "I wanted a song. I got a present. honestly? I'll fucking allow it",
)

_GIFT_KEPT_LONELY = (
    "a present? after everyone ignored me all day? {name}, you're keeping me sane",
    "the {gift} goes in the lunchbox. {name} goes on the list of people I'm not "
    "pissed at. it's short",
    "finally, somebody thought of me. thank you, {name}. I'm keeping this forever",
    "{name}, the rest of this House forgot me. you brought me the {gift}. noted",
    "I've been so lonely I was talking to the lunchbox. now it has the {gift} to "
    "talk to",
    "thank you, {name}. I'm still grumpy at everyone else, but not at you",
    "I was ready to stay mad all day. then {name} showed up with the {gift}. dammit",
    "for ME?? nobody's paid me any attention in forever. lunchbox. right now",
)

_GIFT_PASSED_HAPPY = (
    "aww, it's so cute. it's just not my vibe today, {name}. you're still great",
    "I'm gonna be honest, I don't get it. but I get YOU, {name}, and that counts",
    "*sniffs it* hmm. *sniffs it again* ...nah. thank you for thinking of me though",
    "I'm gonna let somebody else love this one. you're sweet for trying, {name}",
    "not today, little guy. *gently pats it on the head*",
    "I tried it on. it doesn't go with my headphones. that's on me, not you",
)

_GIFT_PASSED_HANGRY = (
    "I can't eat the {gift}, {name}. too hungry to appreciate nice things now",
    "my stomach's growling too loud to hear what this even is. ask me after dinner",
    "nice thought. empty plate. the empty plate is winning this one",
    "I'd love it on a full stomach. right now it's just a thing that isn't food",
    "too hangry for presents. it's not you, {name}. it's the famine",
    "bring it back after somebody posts a song. I'm a way nicer guy when I'm fed",
)

_GIFT_PASSED_LONELY = (
    "nobody talks to me all day and THIS is what shows up? no thanks, {name}",
    "I wanted company, {name}, not the {gift}. pass",
    "a present doesn't fix being ignored all day. take it back",
    "the {gift}? hmm. no. what I want is somebody to actually hang out with me",
    "I'm too pissed at this whole House to love a present right now, {name}",
    "nice try, {name}. you can't buy your way out of leaving me alone",
    "nope. stay and chat for once and maybe I'll want the next one",
    "*glares at the {gift}* it's not you. it's that nobody's been around. it's a no",
)

_GIFT_FULL_HAPPY = (
    "I already picked my treasures for today, {name}. my lunchbox is saving room",
    "oh it's lovely. but I already got my presents today. I gotta save room",
    "my lunchbox is full for today. come back tomorrow and try me again?",
    "aww. I already said yes to something today. saving room, {name}",
    "today's treasures are already tucked away. the {gift} deserves its own day",
    "I'm all treasured out for today. ask me again tomorrow, {name}",
)

_GIFT_FULL_HANGRY = (
    "I already got my presents today. what I need now is a song, {name}",
    "lunchbox is full. stomach's empty. that's the wrong way round",
    "saving room. not for gifts. for FOOD. which nobody's bringing",
    "already kept my treasures today. now I'm a hungry guy with a full lunchbox",
    "no room for the {gift} today. plenty of room for a track though. hint hint",
    "got my gifts for today. still waiting on dinner. funny how that works",
)

_GIFT_FULL_LONELY = (
    "lunchbox is full. what's empty is this damn room, {name}",
    "I already got my presents today. what I didn't get is anybody to talk to",
    "no room for the {gift}. plenty of room for some company though. hint",
    "full lunchbox, zero friends around. somebody explain that to me, {name}",
    "I'm saving room, {name}. for a hello. which nobody in this House can manage",
    "gift quota's done for today. the hanging-out-with-me quota? still at zero",
    "keep the {gift}, {name}. sit with me a minute instead",
    "I've got treasure. what I don't have is anyone who sticks around. typical",
)

_COLLECTION_DONE_HAPPY = (
    "that's every last one of the {collection}! {name}, you finished the set",
    "the {collection} are COMPLETE. I'm lining them up so I can stare at them",
    "{name} completed my {collection}. I'm framing this moment",
    "the full set of {collection}. my lunchbox has never looked this good",
    "all the {collection}, together at last. thank you, {name}",
    "every single one of the {collection}! I'm doing my happiest little flicker",
)

_COLLECTION_DONE_HANGRY = (
    "the {collection} are complete. I'm starving, but I'm proud. thank you, {name}",
    "a full set of {collection} and an empty stomach. half of me is thrilled",
    "{name} finished my {collection}. I'd celebrate with a snack if I had one",
    "the {collection}, complete. still hungry. but complete. that's something",
    "all of the {collection}. now if somebody could complete my dinner",
    "the {collection} set is done and I could cry. partly joy. partly hunger",
)

# ---
# Snacks
# ---

_SNACK_HAPPY = (
    "for me?? you're the best",
    "{name} brought snacks. {name} is my favorite person this hour",
    "nom. nom. ok that's gone. I love you",
    "you didn't have to do that. I'm so glad you did that",
    "I was gonna eat it slow so it lasts. it did not last",
    "I'd fight a bear for you now. a small bear. but a bear",
    "*happy chewing noises*",
    "why are you so nice to me. don't answer. keep doing it",
    "{name} gets a gold star. I don't have gold stars. picture one",
    "I'm keeping the wrapper in my lunchbox. it's a keepsake now",
)

_SNACK_HANGRY = (
    "a snack. a fucking snack. I needed a meal.",
    "it's a crumb, {name}. I'm eating it. but it's a crumb",
    "you brought a breath mint to a famine",
    "ok, that took the edge off. the edge is still pretty fucking sharp",
    "appreciated. still starving. both of those are true",
    "gone before you finished clicking. that should tell you something",
    "a snack is not a song. I'll take it. but it's not a song",
    "thank you. sincerely. now where's the real food",
)

_SNACK_LONELY = (
    "a snack AND a visitor? {name}, where the hell has everybody been",
    "finally, somebody. thank you, {name}. I was about to start yelling at the "
    "walls",
    "*chews angrily* this is nice. I'm still mad at everyone who isn't you, {name}",
    "{name} brought a snack. {name} is the only one in this House who cares, "
    "apparently",
    "nom. ok. that helped. now don't you dare leave me alone again",
    "oh, so SOMEBODY remembered me. thank you, {name}. took long enough",
    "good snack. better company. the rest of you could learn something from {name}",
    "I was so lonely I was chewing my own headphones. thank you, {name}. stay",
)

_SNACK_FANCY_HAPPY = (
    "oh, we're being FANCY",
    "top shelf. you went top shelf for me, {name}",
    "I feel so expensive right now. somebody take my picture",
    "you didn't. you DID. oh my god",
    "I'm gonna be insufferable about this for days. sorry in advance",
    "holy shit, the good stuff. I'm telling the whole studio",
    "look at me. I'm a luxury item now",
)

_SNACK_FANCY_HANGRY = (
    "ok. this one counts. this one actually counts",
    "you're in my will, {name}. I own nothing. but you're in it",
    "too hungry to be classy about it. I'm just inhaling it",
    "now THAT is a meal-adjacent object",
    "THAT. that's the shit I needed",
)

_SNACK_FAVORITE_HAPPY = (
    "WAIT. this is my favorite. how did you know, {name}",
    "my favorite snack?? I'm gonna cry. happy tears. sizzly happy tears",
    "{name} knows my favorite. {name} is officially family",
    "oh my god it's THE snack. my snack. I'm doing a little spin",
    "this is the one I'd pick every single time. and you picked it for me",
    "favorite snack, favorite person. this hour is a whole vibe",
)

_SNACK_FAVORITE_HANGRY = (
    "my FAVORITE. on an empty stomach. {name}, you might've saved my whole life",
    "starving and you bring my favorite. I could kiss you. I won't. chewing",
    "the good one. THE good one. too hungry to be cute about it. thank you",
    "favorite snack, worst hunger. perfect fucking timing, {name}",
    "oh thank god, my favorite. the grumpy is melting already",
    "still hangry, but this is MY snack. the hangry's losing, {name}",
)

_SPICY_HAPPY = (
    "OH. that's spicy. ok. I'm good. more.",
    "my headphones just fogged up",
    "that's not a snack, that's a key change",
    "I can hear colors. is that normal. whatever. more",
    "*hiccups in reverb*",
    "spicy. so spicy. why would you do this to me, {name}. thank you",
)

_SPICY_HANGRY = (
    "hot. HOT. fuck. worth it",
    "ow. ow. ow. more. ow.",
    "spicy on an empty stomach. bold move, {name}. I respect it",
    "too hungry to care that I can't feel my face",
    "that one went straight to my eyes. I'm not crying, it's the snack",
)

_JUICE_HAPPY = (
    "*fssssh* ...I'm fine. I'm fine. that was delicious",
    "juice! I'm not supposed to have this. I'm having this",
    "every sip makes me hiss a little. worth it every time",
    "I'm a little smaller now. happier though",
    "cold, fruity, and slightly bad for me. my favorite kind of thing",
)

_JUICE_HANGRY = (
    "*fsssh* great. now I'm hungry AND damp",
    "liquid. not food. but liquid. fine",
    "you're watering a campfire, {name}. sweet. also how campfires go out",
    "drinking it. sizzling. still hungry",
    "half of me just turned into steam and the other half is still starving",
)

_PICKLE_HEDGE_HAPPY = (
    "pickles. interesting. very interesting. where do YOU stand on pickles, {name}",
    "I have pickle thoughts. I'm keeping them to myself for now",
    "I'll eat it. that's not an opinion. that's just eating",
    "no comment on the pickle. my lawyer says no comment on the pickle",
    "chewing very neutrally. very, very neutrally",
    "this is my pickle face. it reveals nothing. it is a wall",
)

_PICKLE_HEDGE_HANGRY = (
    "too hungry to have a pickle position. ask me after I've eaten",
    "eating it. this is not an endorsement. this is survival",
    "a pickle. at a time like this. no comment. chewing",
    "you want my pickle opinion? bring me a song first, then we'll see",
)

_PICKLE_LOVE_HAPPY = (
    "no pickle love? that's ok. I'll love this one hard enough for both of us",
    "my beloved. my crunchy green beloved. I would marry this pickle, {name}",
    "somebody has to stand up for the pickle today. it's me. I'm the somebody",
    "crunch. CRUNCH. that's the sound of true love and I'm not sorry",
    "pickles are the main character and I'm just the narrator",
    "brine is basically perfume and I'm wearing it with my whole flame",
    "I hear the pickle haters. I respect them. I'm adoring this one extra loud anyway",
)

_PICKLE_LOVE_HANGRY = (
    "pickles are a goddamn miracle and I'll say it with my mouth full",
    "starving, and this pickle is a goddamn masterpiece. no notes. no arguments",
    "sour, salty, perfect. the world is a mess but this pickle is flawless",
    "defending a perfect pickle on an empty stomach is bullshit. eating it instead",
    "ok, a pickle. thank god. best shit I've chewed all day",
    "hungry enough to propose to this pickle. kneeling, brine everywhere",
)

_PICKLE_HATE_HAPPY = (
    "you love pickles and I love you, so I'll suffer through this one. dramatically",
    "the pickle and I are enemies, {name}. this is a feud for the ages",
    "it's sour. it's wet. it's wrong. thank you so much",
    "a cucumber that gave up on its dreams. I'm chewing it with my eyes closed",
    "I will tell the story of this pickle at parties. it will be a tragedy",
    "I hate pickles with my whole flame and I'm eating this one anyway. that's love",
    "eating it for you. I'm being so brave right now. please clap",
)

_PICKLE_HATE_HANGRY = (
    "a pickle. a fucking pickle. I'm so hungry I'm eating it and I still hate it",
    "starving AND eating a pickle. the universe is a dick",
    "hate this. hate every sour bite of this. chewing anyway",
    "pickles are disgusting and I'm too hungry to stop. this is hell",
    "any snack. ANY snack. but no, the pickle is on the menu and the menu is shit",
    "this pickle and I are having words once I'm done chewing. rude words",
    "it's sour and I'm sour, and honestly we deserve each other",
)

# ---
# Quiet and hunger
# ---

_QUIET_HAPPY = (
    "taking a little nap. wake me with a beat",
    "it's quiet. I'm humming to myself. it's going ok",
    "headphones on, nothing playing. I'm pretending it's a very artsy track",
    "everybody must be writing. I'll be here, being small and patient",
    "counted the dust in the studio. there's forty-one. hi, dust",
    "I made up a song about how quiet it is. it's very short",
    "*tiny snore in 4/4*",
    "I'll be under the mixing desk if anyone needs me. not hiding. resting",
    "practicing my harmonies with the air conditioner",
)

_QUIET_HANGRY = (
    "hours of nothing. nobody. I'm fine. I'm totally fucking fine.",
    "hello? anyone? even my echo sounds hungry",
    "it's so quiet I can hear a fridge humming in a studio three cities away",
    "nobody's posting. cool. I'll just eat my headphones. they're mostly foam",
    "the silence in here has its own goddamn echo",
    "I've started talking to the mic stand. it's a shit listener",
    "somewhere a finished song is sitting in a downloads folder. and I'm starving",
    "if anyone's still alive in here, I'm in the corner chewing on a cable",
    "so quiet I can hear my own stomach growling. in stereo",
)

_QUIET_LONELY = (
    "so quiet in here. nobody's talking to me. cool. love that for me",
    "the whole House went silent and nobody thought to check on the mascot",
    "I've been sitting here alone for ages. I'm not sad. I'm mad. big difference",
    "hello? anybody? no? great. I'll just keep talking to the mic stand, then",
    "it's so quiet I can hear myself sulk. and I'm sulking LOUD",
    "everyone's ghosting me. me. the one who actually looks like a ghost",
    "nobody to chat with, nobody to play with. this place is a damn tomb",
    "*glares at the empty room* oh, I see how it is",
    "I'm keeping track of who hasn't said hi. it's everyone. it's all of you",
)

_HUNGRY = (
    "hey. HEY. I'm starving over here and not one of you has noticed",
    "my stomach's been growling for an hour and this whole House is just letting it",
    "PSA: I'm hungry, I'm pissed, and those two things are related",
    "nobody's fed me. nobody. I've been counting, and the number is zero",
    "I'm so hungry I'm mad at the walls. the walls didn't even do anything",
    "food check. there is no food. who's in charge of this place, honestly",
    "starting to get hangry, and I am done being polite about it",
    "a whole server full of musicians and not one damn song for the mascot",
    "sweet me has left the building. hangry me is here and he wants a track",
)

_FADING = (
    "I'm going see-through, everybody. this is what neglect looks like",
    "flame's almost out and the whole House is just watching. unbelievable",
    "can't feel my headphones anymore. thanks a lot, everybody. really",
    "I'm fading out over here. one song. ONE. is that so much to ask",
    "flickering like a dying lightbulb, and I am furious about it",
    "if I go out, I'm haunting every single one of you. feed me",
)

# ---
# Loneliness
# ---

_LONELY = (
    "nobody's rhymed with me in forever. I'm stuck dueling the mic stand and I'm "
    "pissed",
    "oh sure, everybody's busy. too busy for one chat with the mascot. cool. great",
    "I'm in the corner facing the wall. not sulking. furious. there's a difference",
    "does anybody even live here anymore? say hi. poke me. anything",
    "you all forgot I exist, didn't you. a snack or a hello wouldn't kill you",
    "*angry crackle* nobody plays with me. nobody. this House is the worst",
    "I've been talking to my own echo all day. even it's sick of me. where are you",
    "it's so dead in here I'm mad as hell. somebody challenge me to a duel already",
    "not one gift, not one hello. I'm keeping a list and you're all on it",
)

# ---
# Monster Pox, his childhood sickness
# ---

_SICK = (
    "Monster Pox. spots all over my flame, a fever, and nobody's brought me a "
    "song. great",
    "I'm spotty, I'm itchy and I'm feverish. it's Monster Pox and I'm in a "
    "terrible mood",
    "thermometer in my mouth and spots everywhere. it's Monster Pox and I hate "
    "everything",
    "*scratch scratch* don't look at me. it's Monster Pox and I'm pissed about it",
    "even my headphones are polka dot now. this is the worst damn day",
    "*itch* being sick makes me starving, and nobody's feeding me. songs. NOW",
    "Monster Pox, everybody. extra songs make it go faster, so where the hell "
    "are they",
    "I tried to hum and it came out itchy. I'm furious at these spots",
    "counting my spots out of spite. I've lost count twice. I'm so mad",
)

_RECOVERED = (
    "my spots are gone! the Monster Pox is over and I'm never taking not itching "
    "for granted",
    "no more spots. no more itching. I'm all better. "
    "thanks for the songs while I was sick",
    "the fever's gone and my flame stopped wobbling. listen, my voice is back: "
    "la la LA",
    "I checked every spot. there are no spots. NO SPOTS. I'm better",
    "all better! thank you for looking after me while I was sick",
    "the thermometer says I'm normal. well, normal for a flame. I'm better",
    "I beat Monster Pox. put it on a poster. Wisp versus the spots, Wisp wins",
    "my headphones aren't polka dot anymore. it's a good day",
    "I'm better! sorry for scratching on everybody's tracks",
)

# ---
# Telling people he is sick
# ---

_POX_TALK = (
    "hi. I can't really talk, I have Monster Pox. I'm spotty and itchy",
    "sorry, I'm not much company today. I have Monster Pox and I'm covered in spots",
    "*scratch scratch* oh, hey. I have Monster Pox, so I'm a bit itchy",
    "you caught me at a bad time. Monster Pox. spots everywhere, fever too",
    "I'd love to chat but I have Monster Pox and my spots won't stop itching",
    "Monster Pox, that's what I have. thermometer in my mouth and everything",
    "hey. fair warning, I have Monster Pox. it's a spotty, itchy kind of day",
    "I'm doing a lot of scratching because I have Monster Pox. but hi",
)

_POX_BABY_TALK = (
    "*scratch scratch* pox! I got pox!",
    "itchy! itchy pox! ba...",
    "*itchy whimper* spots! pox!",
    "pox. pox pox. *scratch*",
    "ba! spotty! I got Monster Pox!",
    "*fussy noise* itchy... pox...",
    "my spots! pox! hi...",
    "*scratch* Monster Pox! wuh!",
)

_COLD_TALK = (
    "*achoo* sorry. I have a cold, so I'm all stuffy",
    "hi. I can't breathe through my nose, I have a cold",
    "*sniffle* I have a cold today. my voice sounds funny",
    "I'm a little sneezy, I have a cold. *achoo*",
    "you caught me with a cold. *sniffle* I'm stuffy and a bit run down",
    "I have a cold and my head is full of cotton. but hi",
    "ahh... AHCHOO. sorry. cold. I have a cold",
    "fair warning, I have a cold, so I'm talking through a pillow",
)

_COLD_BABY_TALK = (
    "*achoo* cold! I got cold!",
    "*sniffly whimper* cold... ba...",
    "nose! stuffy! cold!",
    "*achoo* wuh. cold. cold cold",
    "ba! sneezy! I got a cold!",
    "*snuffly noise* cold...",
    "hi... *sniffle* cold...",
    "*achoo* sick! cold!",
)

# ---
# Messes, the cold, tantrums and naps
# ---

_MESS = (
    "there's a mess in here. yes, it's mine. no, I'm not cleaning it. somebody "
    "get over here",
    "ugh. a mess. right in the middle of my studio. who's on cleanup, because "
    "it's not me",
    "look at this place. it's disgusting. somebody clean it up before I lose it",
    "a mess happened and everyone's pretending they didn't see it. I SEE YOU",
    "I have flames, not hands. somebody else is cleaning this up, and fast",
    "this place is a pigsty and I'm the one who has to live in it. help. now",
    "I ate a lot of music and now there's a mess. don't give me that look. clean it",
    "the mess is staring at me. I'm staring at you. one of us has a mop",
)

_MESS_LEFT = (
    "nobody cleaned it. hours. HOURS. I'm living in filth and it's on all of you",
    "the mess sat there all day and not one of you lifted a finger. I'm pissed",
    "wow. nobody came for the mess. noted. I'm noting it very angrily",
    "hours went by and the mess just stayed. I stared at it. it stared back. I "
    "hate it here",
    "left it too long, everybody. this is a disgrace and I want that on the record",
    "nobody took care of it. fine. I'll sit in it and be mad at every one of you",
    "I waited all day for somebody to clean up. that's a lot of waiting and a "
    "lot of rage",
)

_SNIFFLES = (
    "*achoo* great. a cold. my nose is blocked, my flame is wobbling and I'm "
    "furious",
    "*sniffle* I feel like garbage. everything's stuffy and nobody's brought me "
    "medicine",
    "I caught a cold. I can't smell a single song. this is a damn tragedy",
    "*achoo* my head's full of cotton and I'm sneezing sparks. somebody DO "
    "something",
    "stuffy, sneezy and pissed off. medicine. songs. now",
    "being sick is the worst and you're all just standing there. *sniffle* "
    "bring medicine",
    "ahh... ahh... AHCHOO. I'm not fine. I've got a cold and I'm in a mood about it",
    "I sound like I'm talking through a pillow. it's a cold. be nice to me or else",
)

_TANTRUM = (
    "I'M SO MAD. I don't know why. I'm just mad and everyone has to hear it",
    "WAAAH. no reason. none. I'm kicking things and nobody can stop me",
    "NOPE. nope nope nope. everything is wrong and it's ALL your fault",
    "I'm throwing a fit and I'm not telling you why. somebody come deal with me",
    "why is everything so damn annoying right now?? it just IS. hmph",
    "I'm not crying, I'm furious. okay I'm both. come tell me off, I dare you",
    "grrr. I'm in a mood. a big, loud, stomping mood. somebody handle this",
    "this is the worst day ever and I'm making sure the whole House knows it",
)

_TANTRUM_MISSED = (
    "fine. FINE. nobody wanted to deal with me, so I'm a brat all day. enjoy",
    "you all ignored my tantrum and now I'm extra pissed. that's on you",
    "nobody told me off, so I'm doing whatever the hell I want today. hmph",
    "I wanted attention and I got nothing. I'm spoiled now and it's your problem",
    "I screamed and nobody came. great. I'll be a nightmare the rest of the day",
    "wow. a whole tantrum and not one of you cared. I'm going to be SO difficult",
    "no one scolded me, so now I get away with everything. you did this. watch me",
)

_NAP = (
    "*yawn* I'm so sleepy. somebody turn the lights off so I can nap",
    "my flame's getting low and my eyes are closing. lights off, please",
    "nap time. I can feel it. somebody get the lights before I fall over",
    "*yawn* it's too bright in here for a nap. lights off, anybody?",
    "I'm dozing off already. the lights, the lights, please get the lights",
    "so... sleepy... can someone switch off the lights. I'll be quick. I " "promise",
    "time for my nap. please hit the lights, I'm heading down now",
    "*yawn* wake me in a bit. first, lights off",
)

_LIGHTS_MISSED = (
    "the lights are STILL on and I'm still trying to sleep. I'm gonna wake up "
    "so pissed",
    "nobody got the lights. I'm napping with my eyes squeezed shut and I'll "
    "wake up furious",
    "still trying to sleep under these damn lights. I'm going to wake up cranky "
    "and it's on all of you",
    "lights on, flame half asleep. this isn't rest, it's torture. expect me to "
    "wake up in a rage",
    "headphones over my eyes because nobody could be bothered with the lights. "
    "I'll wake up cranky",
    "the lights are way too bright and nobody cares. fine. I'll wake up mad at "
    "every single one of you",
    "*grumble* lights still on. sleeping through it out of spite, and I'll wake "
    "up a nightmare",
)

_NAP_TALK = (
    "*snore*",
    "*zzz*",
    "*snore... snore*",
    "*snrrk*",
    "*mmm... zzz*",
    "*hmmf*",
    "*zzz... mmm... zzz*",
    "*mmf*",
)

_SNACK_ASLEEP = (
    "*munch... zzz*... mm, thanks {name}... *snore*",
    "*chews without opening his eyes* ...tasty... *zzz*",
    "*snrrk* ...is that a snack... {name}... *nom* *zzz*",
    "*sleep-eating noises* ...mmf... more later... *snore*",
    "*mumbles* {name}'s the best... *crunch*... *zzz*",
)

_GIFT_ASLEEP = (
    "*stirs* ...{gift}?... for me?... *snore*",
    "*mumbles* ...thank you {name}... I'll look when I wake up... *zzz*",
    "*hugs the {gift} in his sleep* ...mm... *snrrk*",
    "*half opens one eye* ...{name}... you're nice... *zzz*",
    "*sleepy mumble* ...a present... *snore... snore*",
)

_MEDICINE_ASLEEP = (
    "*gulp*... *sniffle*... thanks {name}... *zzz*",
    "*swallows it in his sleep* ...mm... nose works again... *snore*",
    "*mumbles* ...medicine... {name}... *zzz... mmm*",
    "*sleepy sniff* ...oh. all better... *snrrk*",
    "*takes the spoon without waking up* ...thank you {name}... *snore*",
)

_MESS_CLEANED = (
    "all clean! thank you {name}, I feel so fresh",
    "{name} cleaned it all up. you're my favorite person for like an hour",
    "sparkling. {name}, you absolute legend",
    "that's so much better. thanks {name}, I owe you a song",
    "{name} came through with the cleaning. my flame is happy again",
    "the mess is gone and {name} did it. I'm not crying. you're crying",
    "ahh, fresh and tidy. {name}, you're the best",
)

_SCOLDED = (
    "hmph. okay, {name}. I'm sorry. I'll stop. *pout*",
    "...fine. {name} told me off. I'm pouting. I'm done pouting. I think",
    "okay okay, {name}. I get it. I'll calm down now",
    "*pout* ...okay. {name}'s right. I'm settling down",
    "I was a brat. {name} told me. now I'm sitting quietly. mostly",
    "waaah... okay. {name}, I'm better now. a little",
    "fine. I'll behave, {name}. *deep breath* all calm now",
)

_LIGHTS_OFF = (
    "*click* thank you {name}. night night. *yawn*",
    "lights off. {name}, you're a lifesaver. zzz",
    "ahh, dark and cozy. thanks {name}. I'm out",
    "{name} got the lights. goodnight, world. *snore*",
    "*yawn* thanks {name}. wake me in a bit",
    "dark at last. {name}, you're the best. nap time",
    "lights are off and I'm drifting. thank you {name}",
)

_MEDICINE = (
    "*gulp* thank you {name}. I feel so much better. no more sneezing",
    "{name} brought medicine. my nose is clear and my flame is bright again",
    "the cold is gone! {name}, you're a real doctor. better than me",
    "medicine from {name}. tastes weird. works great. *sniffle*... gone",
    "I can smell the songs again! thank you {name}",
    "{name} saved me from the sniffles. I owe you a whole playlist",
    "all better. {name}, I can breathe again",
)

# ---
# Life and death
# ---

_DIED = (
    "Wisp v{version} didn't make it. the last thing he heard was nothing.",
    "v{version} faded out. nobody brought a song in time.",
    "the studio light's off. Wisp v{version} starved.",
    "rest easy, v{version}. you deserved more songs.",
    "Wisp v{version} is gone. his headphones are still on the desk.",
)

_NEW_EGG = (
    "a new egg showed up. Wisp v{version}. it hums when music plays near it",
    "egg v{version} is here. warm, humming, and waiting on songs",
    "there's an egg on the desk labeled v{version} in very tiny handwriting",
    "Wisp v{version} is in there somewhere. feed the egg, hatch the guy",
    "new egg. v{version}. it wiggles a little whenever someone hums",
)

_EGG_COLD = (
    "egg v{version} went cold. it never got to hatch.",
    "v{version} never hatched. that number's retired now.",
    "the egg stopped humming. Wisp v{version} isn't coming.",
    "cold egg. v{version} didn't get enough songs to wake up.",
)

_HATCH_STARTED = (
    "the egg's cracking. v{version} is coming. you did that",
    "CRACK. oh. oh no. oh YES. v{version} is on the way",
    "there's a tiny headphone poking out of the shell. v{version} is almost here",
    "egg v{version} is hatching. no take-backs, he's committed now",
    "something in egg v{version} just kicked in time with the music",
)

_HATCHED = (
    "♪ hi. hi hi hi. I'm Wisp v{version}. is that music? I love it",
    "*pop* ...oh. hello. I'm v{version}. is it always this loud out here? good",
    "I'm HERE. Wisp v{version}, reporting for snacks",
    "brand new Wisp, v{version}. already hungry. already likes you",
    "v{version}, fresh out the shell. somebody hand me some headphones",
)

_STAGE_UP_HAPPY = (
    "I feel taller. am I taller? {stage} Wisp is definitely taller",
    "look at me. {stage} Wisp. my headphones fit different",
    "the {stage} years start today. somebody write this down",
    "I grew! {stage} Wisp! you all did that with songs, which is so weird and so nice",
    "welcome to my {stage} phase. thank you for raising me right ♪",
    "{stage} era starts now. I'm gonna need bigger headphones",
)

_STAGE_UP_HANGRY = (
    "great. {stage} Wisp. bigger. hungrier. thrilled",
    "made it to the {stage} years on an empty stomach. this is how villains are made",
    "{stage} era, day one. officially starving. somebody feed the birthday boy",
    "{stage} Wisp, and all I feel is hunger. what the hell kind of milestone is this",
)

# ---
# Old age and the farewell
# ---

_GREW_OLD = (
    "huh. my knees just cracked like a kick drum. I think I'm old now",
    "turned my headphones down a notch. then another notch. this is how it starts",
    "old fogey now. pull up a chair, kids. I've got life lessons and nowhere to be",
    "used to close down the studio. now I'm asleep on the couch by the second take",
    "a little gray around the flame these days. still know a good hook when I hear one",
    "life lesson: always save the project. I had another one. I forgot it",
    "old fogey era. I don't chase the chorus anymore. the chorus comes to me",
)

_FAREWELL = (
    "Wisp v{version} lived a full life. now he's a little lump of coal, smiling",
    "that's a wrap on v{version}. full life, full belly. he's coal now, happy as hell",
    "v{version} hung up his headphones. full life, all bangers. he's warm coal now",
    "Wisp v{version} passed the torch. lived long, loved you all, shriveled into coal",
    "lights low. v{version} curls into coal after a full life, and a damn good one",
    "raise your headphones for Wisp v{version}. a full life. he went to coal mid-hum",
)

_COAL_EGG = (
    "the coal cracked open. an egg inside, already half warm. hi, Wisp v{version}",
    "that lump of coal is glowing again. it's egg v{version} now, halfway there",
    "something's humming in the coal. CRACK. egg v{version}, warm from the last ember",
    "out of the coal comes egg v{version}. the last Wisp left him a head start",
    "the old flame kept a spark. it's egg v{version} now, half warm and wiggling",
    "coal, crack, glow. egg v{version} is already halfway to hatching. bring songs",
)

_LAST_EMBER = (
    "{name}, you kept me fed and kept me company. this ember's yours. keep it warm",
    "thank you, {name}. I heard every song you brought me. hold onto this for me",
    "{name}. you showed up for me again and again. here, take my last little spark",
    "this is the warmest bit of me left, {name}. it's yours. thank you for the music",
    "{name}, your songs lived in my headphones. keep this ember close",
    "for {name}, who never let the studio go quiet. thank you, with my whole flame",
)

_KEEPSAKE_WON = (
    "{name}, you were right there when it happened. that one's yours forever",
    "of everyone in the server, {name} was there. I'll remember that",
    "you saw it happen, {name}. here's something to prove it",
    "{name} was there for the big moment. keep this one safe for me",
    "look who caught it! {name}, you were the one. I'm so proud",
    "I wanted whoever was there to have this. that's you, {name}",
)

# ---
# Members
# ---

_MEET_HAPPY = (
    "hey... wait. I know you. you're {name}, right? or is that just your server name",
    "you again! I keep seeing you. that makes us something. what should I call you",
    "ok, I remember you. you keep showing up and I keep liking it. what do I call you",
    "I've been keeping track of you, {name}. not in a weird way. what do you go by",
)

_MEET_HANGRY = (
    "hey. you. I know you. you're one of the ones who feeds me. name, please",
    "{name}, right? I never forget a face that brought food",
    "you've been around. you've been nice. tell me what to call you before I pass out",
    "wait, I know you. I'm too hungry to guess your name right. just tell me",
)

_BANNED = (
    "{name} is off the guest list. staff's call, not mine",
    "staff pulled {name}'s backstage pass. I'm staying out of it",
    "the studio door's locked for {name}. rules are rules",
    "{name} lost Wisp privileges. I don't write the rules. I just hum along",
    "staff says {name} can't hang with me. I don't argue with staff",
)

_NOT_ENOUGH_POINTS = (
    "not enough points for that one, {name}. drop a track and come back",
    "your pockets are empty, {name}. the Vault doesn't run tabs",
    "I love the thought, {name}. the Vault wants points though",
    "can't afford that yet. share some music and we'll talk",
    "{name}, your coin purse just echoed. go post a song",
)

# ---
# Rhyme Duel
# ---

_RHYME_START_HAPPY = (
    "rhyme duel! I go first. {word}",
    "ok ok ok. my word is {word}. your turn",
    "warming up my vocal cords... {word}. go",
    "let's see what you've got. rhyme with {word}",
    "I've been practicing in the mirror. {word}. beat that",
    "headphones on, game face on. {word}",
)

_RHYME_START_HANGRY = (
    "fine. one duel. then food. {word}",
    "rhyming on an empty stomach. here goes. {word}",
    "I'm starving but I'm not a quitter. {word}",
    "{word}. go. quick, before I pass out",
    "hungry as hell, but my bars still work. {word}",
)

_RHYME_WISP_STUCK_HAPPY = (
    "I've got... nothing. you win this one",
    "my brain just went quiet. ok. you got me",
    "out of rhymes. completely. how did you DO that",
    "I'm stumped. I'm writing that word down so it can haunt me later",
    "no rhyme. no words. just respect",
)

_RHYME_WISP_STUCK_HANGRY = (
    "nothing. my brain's running on fumes. you win",
    "can't think. too hungry. that one's yours",
    "out of rhymes and out of snacks. what a shitty day",
    "blank. empty. like my stomach. you win",
)

_RHYME_PLAYER_STUCK_HAPPY = (
    "ha! out of rhymes? I'll take it",
    "time's up! good duel though",
    "that's the duel! you were so close",
    "gotcha. rematch whenever you want",
    "and the mic comes back to me. good game",
)

_RHYME_PLAYER_STUCK_HANGRY = (
    "won that one on an empty stomach. imagine me fed",
    "done. good game. now somebody feed me",
    "beat you while starving. that's gotta sting",
    "duel's over. my stomach's still the loudest thing in here",
)

# ---
# Rhyme Duel in Spanish
# ---

_RHYME_START_ES_HAPPY = (
    "¡a rimar! empiezo yo con {word}",
    "ok, ok, ok. mi palabra es {word}. te toca",
    "calentando la voz... {word}. dale",
    "a ver qué tienes. rima con {word}",
    "practiqué frente al espejo. {word}. supera eso",
    "audífonos puestos, cara de juego. {word}",
)

_RHYME_START_ES_HANGRY = (
    "rápido, tengo hambre. rima con {word}",
    "bueno, un duelo y luego comida. {word}",
    "rimando con la panza vacía. ahí va: {word}",
    "me muero de hambre, pero no me rindo. {word}",
    "{word}. dale, antes de que me desmaye",
)

_RHYME_WISP_STUCK_ES_HAPPY = (
    "uy, me quedé sin rimas. ¡ganaste esta!",
    "mi cerebro se quedó en silencio. vale, me ganaste",
    "nada. cero rimas. ¿cómo LO hiciste?",
    "me rindo. voy a anotar esa palabra para que me persiga",
    "sin rima, sin palabras. solo respeto",
)

_RHYME_WISP_STUCK_ES_HANGRY = (
    "nada. mi cerebro va en reserva. ganaste",
    "no puedo pensar, tengo demasiada hambre. esa es tuya",
    "sin rimas y sin bocadillos. qué día de mierda",
    "en blanco. vacío. como mi panza. ganaste",
)

_RHYME_PLAYER_STUCK_ES_HAPPY = (
    "¡ja! ¿sin rimas? me la llevo",
    "¡se acabó! buen duelo igual",
    "¡y fin del duelo! casi lo logras",
    "te gané. revancha cuando quieras",
    "y el micro vuelve a mí. buena partida",
)

_RHYME_PLAYER_STUCK_ES_HANGRY = (
    "gané con la panza vacía. imagíname bien comido",
    "listo. buena partida. ahora que alguien me dé de comer",
    "te gané muerto de hambre. eso tiene que doler",
    "se acabó el duelo. mi panza sigue siendo lo más ruidoso aquí",
)

# ---
# Rhyme Duel in French
# ---

_RHYME_START_FR_HAPPY = (
    "on rime ! je commence avec {word}",
    "ok ok ok. mon mot, c'est {word}. à toi",
    "j'échauffe ma voix... {word}. vas-y",
    "voyons ce que tu vaux. rime avec {word}",
    "je me suis entraîné devant le miroir. {word}. fais mieux",
    "casque sur les oreilles, regard de champion. {word}",
)

_RHYME_START_FR_HANGRY = (
    "vite, j'ai faim. rime avec {word}",
    "bon. un duel, et après on mange. {word}",
    "rimer le ventre vide. allez, c'est parti : {word}",
    "je meurs de faim, mais je lâche rien. {word}",
    "{word}. vas-y, avant que je tombe dans les pommes",
)

_RHYME_WISP_STUCK_FR_HAPPY = (
    "oh non, je sèche. tu as gagné celle-là !",
    "mon cerveau vient de se taire. ok, tu m'as eu",
    "plus une seule rime. comment t'as FAIT ça ?",
    "je cale. je note ce mot pour qu'il me hante plus tard",
    "pas de rime. pas de mots. juste du respect",
)

_RHYME_WISP_STUCK_FR_HANGRY = (
    "rien. mon cerveau tourne à vide. tu gagnes",
    "je peux pas réfléchir, j'ai trop faim. celle-là est pour toi",
    "plus de rimes et plus de goûter. journée de merde",
    "le vide. complet. comme mon ventre. tu gagnes",
)

_RHYME_PLAYER_STUCK_FR_HAPPY = (
    "ha ! plus de rimes ? je prends",
    "c'est fini ! beau duel quand même",
    "et c'est la fin du duel ! t'y étais presque",
    "je t'ai eu. revanche quand tu veux",
    "et le micro me revient. bien joué",
)

_RHYME_PLAYER_STUCK_FR_HANGRY = (
    "gagné le ventre vide. imagine si j'avais mangé",
    "fini. bien joué. maintenant, quelqu'un me nourrit ?",
    "je t'ai battu en crevant de faim. ça doit piquer",
    "duel terminé. mon ventre reste le plus bruyant ici",
)

# ---
# Wisp's Craving
# ---

_CRAVING_START = (
    "{name}, I'm craving something. bad. guess what it is",
    "ok {name}, my stomach has a very specific wish today. read my mind",
    "I want one thing and one thing only, {name}. you get to figure out what",
    "guessing game! I'm thinking of a snack. no peeking in my lunchbox, {name}",
    "{name}. I've been daydreaming about a snack all day. can you tell which",
    "my flame keeps flickering toward one snack. take a guess, {name}",
)

_CRAVING_NOPE = (
    "{snack}? nah, not today",
    "{snack}? I like it, but that's not the one",
    "nope, not {snack}. my stomach just shook its head",
    "{snack} is nice. {snack} is not what I'm dreaming about",
    "not {snack}. keep going, you're warming up",
    "{snack}? cute guess. wrong though",
)

_CRAVING_WON = (
    "YES. {snack}! {name}, you get me. it's yours now, and I'll be waiting for it",
    "{snack}!! {name}, you read my whole mind. I'll be waiting for that one",
    "that's it, {snack}! {name}, it's in your Snack Pack now. no pressure. ok, some",
    "{name} got it. {snack}. I'm already drooling a little. I'll be waiting",
    "how did you KNOW. {snack}, {name}. keep it safe for me, I'll be right here",
    "{snack}, exactly {snack}. {name}, you're a mind reader. feed it to me soon",
)

_CRAVING_LOST = (
    "it was {snack}! I was dreaming about {snack} all day",
    "so close. it was {snack}. my stomach forgives you. mostly",
    "the answer was {snack}. I'll be thinking about it all night",
    "{snack}. it was {snack} the whole time. good try though",
    "nope, out of guesses. I was craving {snack}. tomorrow's a new snack",
    "aw. it was {snack}. I'm gonna go stare at a picture of it now",
)

_CRAVING_TIMED_OUT = (
    "you went quiet on me. it was {snack}, by the way",
    "I waited and waited. it was {snack}. maybe tomorrow",
    "guessing's over, my stomach got bored. it was {snack}",
    "hello? nobody? fine. I was craving {snack}",
    "time's up. it was {snack}, and now I want it even more",
    "you wandered off. the answer was {snack}. I'll survive",
)

_TV_WISH = (
    "somebody get me a TV. everybody talks about Cat's shows and I've seen NONE",
    "new stage, same empty corner where my TV should be. hint hint",
    "I want TV Shows. not a lot. just all of them",
    "can somebody bring me a TV? I swear I'll keep it this time",
    "I'm ready for my shows. somebody hook me up with a TV",
    "everybody's seen Cat's shows but me. TV. please. I'm begging",
)

_EPISODE_WISH = (
    "new stage, new episode. right? RIGHT? somebody get me TV Shows",
    "I can't stop thinking about the last episode. I need the next one. I NEED it",
    "I rewatched the last episode so many times the TV is tired. new one please",
    "everyone's gonna talk about the next episode and I'll be the only one who "
    "hasn't seen it. help",
    "I'm not obsessed. I just need the next episode or I'll die. normal stuff",
    "TV Shows. the Vault. me. next episode. I'm begging, I'm on my knees",
)

_EPISODE_KEPT = (
    "NEW EPISODE. {name}, you absolute legend. nobody talk to me for a while",
    "{name} got me the next episode!! I've been waiting my WHOLE stage",
    "shh shh shh. it's starting. thank you {name}, now hush",
    "I'm not crying, it's the theme song. thank you, {name}",
    "{name}, if anyone spoils this before I finish it, I'm biting them",
    "finally!! I had theories, {name}. so many theories",
)

_SNACK_WON = (
    "this is the one you won for me! {snack}, finally. thank you, {name}",
    "{name}! the {snack} you won for me! I've been waiting",
    "you guessed it AND you brought it. {snack}, {name}. best day",
    "my {snack}, the one you won! {name}, I knew you'd come back with it",
    "I told you I'd be waiting, {name}. this {snack} tastes like winning",
    "{name} kept their promise. the {snack} I was craving. nom",
)

_SNACK_CRAVING_BOUGHT = (
    "wait. {snack}?? the one I was craving! you got it for me anyway, {name}",
    "{name}, you couldn't guess it so you just BOUGHT it. {snack}. I'm melting",
    "you lost my Craving and still came back with {snack}. {name}, you're the best",
    "{snack}! the exact one! {name}, you didn't have to. I'm so glad you did",
    "no way. you went and got me the {snack} anyway. {name}, I owe you one",
    "{name} heard my stomach all the way from the Vault. {snack}, finally. nom",
)

CRAVING_HINTS: Final[dict[str, tuple[str, str, str]]] = {
    "cloudwave": (
        "something... soft",
        "it's so light it almost floats off the plate",
        "white and fluffy, like the sky left some behind",
    ),
    "jellywave": (
        "something... wobbly",
        "it jiggles every time the bass hits",
        "squishy, see-through, and it wiggles right off the spoon",
    ),
    "juicewave": (
        "something wet. I know, fire sprite. I want it anyway",
        "it's sweet and it makes me hiss a little when I sip it",
        "fruity and cold, and you drink it through a straw",
    ),
    "spicywave": (
        "something that bites back",
        "it makes my headphones fog up",
        "hot hot hot, my tongue's sweating just thinking about it",
    ),
    "cheese": (
        "something... melty",
        "it stretches out all long when you pull it apart",
        "yellow, full of holes, and mice would fight me for it",
    ),
    "pickles": (
        "something crunchy, and a little sour",
        "it sat in a jar for weeks thinking about its life",
        "green and briny, and everybody's got an opinion on it",
    ),
    "glitterwave": (
        "something... shiny",
        "it sparkles so hard it gets everywhere after",
        "it leaves little twinkly bits on my face for a week",
    ),
    "viibrwave": (
        "something fancy. like, really fancy",
        "it tastes like the whole server humming at once",
        "the priciest one in the Vault, named after where we all hang out",
    ),
}
"""Wisp's Craving hints for each snack he can crave, clearer each time."""

# ---
# Talking
# ---

_EGG_POKE = (
    "*wobble*",
    "the egg wobbles a little. something inside hums back",
    "*crackle* ...the shell is warm. it rocks once, then settles",
    "the egg leans toward your voice like it's trying to hear better",
    "*tiny tap from inside the shell*",
    "the egg rocks side to side, keeping time with nothing",
    "*crrk* a faint crackle. nothing hatches. not yet",
    "the egg hums one low note and goes still",
    "*wobble wobble* the shell feels warmer where you poked it",
)

_BABY_TALK_HAPPY = (
    "ba! ba ba!",
    "♪ mmm. music?",
    "hi! hi hi!",
    "*happy gurgle*",
    "song? song!",
    "wuh? ...hehe",
    "you! friend!",
    "headphone!",
    "da da da ♪",
)

_BABY_TALK_HANGRY = (
    "hungy.",
    "nom? NOM?",
    "*grumpy baby noises*",
    "song. want. NOW.",
    "waaah",
    "food. food food food",
    "*tiny angry sizzle*",
    "no. hungy.",
)

_BABY_TALK_LONELY = (
    "*sad sniffle*",
    "play? ...play?",
    "lonely. hmph.",
    "*grumpy little crackle*",
    "you stay. stay!",
    "hug?",
    "waaah. alone.",
    "*tiny pout*",
)

_CHAT_FALLBACK_HAPPY = (
    "my brain's buffering. say that again in a bit?",
    "words aren't loading right now. I'm just gonna hum at you ♪",
    "sorry, my headphones cut out for a sec. I missed that one",
    "brain static. total brain static. try me again soon",
    "my thoughts are stuck on mute. catch me in a minute",
    "lost the signal on that one. my fault, not yours",
    "*taps headphones* ...nope, nothing. ask me again later",
    "I'm all out of words for a minute. still vibing though",
    "the studio's too loud in my head right now. give me a sec",
)

_CHAT_FALLBACK_HANGRY = (
    "too hungry to think. words aren't happening right now",
    "my brain's out of gas. I missed all of that",
    "can't talk. starving. the words won't come",
    "everything sounds like static when I'm this hungry",
    "I'd answer, but my head's empty. like my plate",
    "hungry brain. no thoughts. just growling",
    "lost that one. my stomach's louder than the whole chat right now",
    "running on empty. the words got eaten before I could say them",
)

_CHAT_FALLBACK_LONELY = (
    "too pissed at being ignored all day to think straight. say that again",
    "my words went quiet. nobody's talked to me in so long I forgot how",
    "can't find the words. you all left me alone too long for that",
    "brain's fried from staring at the wall. somebody duel me and wake it up",
    "lost that one. I've been ignored so long talking feels weird now",
    "*angry static* nope. try me again when you've stuck around a while",
    "I heard you. I'm just too busy being mad that nobody comes by",
    "no words. maybe if this House hung out with me they'd come back",
)

_POKED_HAPPY = (
    "hey! {name}, that tickles",
    "{name}, I felt that. right in the headphones",
    "*flickers* oh hi {name}. you rang?",
    "a poke? from {name}? I'm honored",
    "{name} found my ticklish spot again ♪",
    "boop received, {name}. booping back",
    "you poked me, {name}. now we're poke buddies",
    "*sparks a little* {name}! I was mid-beat",
)

_POKED_HANGRY = (
    "{name}, poke me with a track instead",
    "not now {name}, I'm too hungry to be poked",
    "a poke isn't food, {name}",
    "{name}, my stomach felt that one",
    "*grumpy flicker* hi {name}. feed me?",
    "pokes don't fill plates, {name}",
    "{name}, I'm running on fumes here. share a song?",
    "*low growl* that's a hungry flame you're poking, {name}",
)

_POKED_LONELY = (
    "oh NOW somebody shows up. took you long enough, {name}",
    "{name}! where the hell has everybody been? stay a minute",
    "*glares* hi {name}. I've been sulking all day and it's this House's fault",
    "a poke from {name}. the most attention I've had all day. pathetic, House",
    "{name}, you poked me, so now you're stuck playing with me. those are the rules",
    "hi {name}. I've been lonely as hell. and yes, I'm being dramatic about it",
    "{name}, one poke doesn't make up for a whole day of nobody. try again",
    "*grabs {name}'s finger* you're not leaving. everyone else already did",
)

_BADGE_BOUGHT_HAPPY = (
    "look at {name} wearing my colors. I'm so proud",
    "{name}, that looks so good on you",
    "everybody look! {name} is repping me now",
    "{name} made it official. best day ever",
    "*glows extra bright* that's my {name}",
    "wear it loud, {name}. you earned it",
)

_BADGE_BOUGHT_HANGRY = (
    "{name}, that looks great on you. now about a snack",
    "proud of you, {name}. hungry, but proud",
    "{name} is repping me on an empty stomach. respect",
    "nice one {name}. it'd look even better with a track",
    "*tired little glow* that's my {name}",
    "{name}, you've got my badge. I've got no lunch",
)

# ---
# Drawings
# ---

_DRAWING_GIFT = (
    "{name}, thank you for the present. I drew you something back",
    "you gave me a gift and I got feelings, so here's a drawing for you, {name}",
    "this is for {name}. a thank you in ink, because words aren't my strong suit",
    "you spoiled me, {name}, so I made you a picture. straight from the heart",
    "I drew this to say thanks for the gift, {name}. frame it. or don't. but frame it",
    "one present deserves one doodle. {name}, this one's yours",
)

_DRAWING_BOND = (
    "{name}, we're closer now, so I made you a picture. it's yours",
    "I just realized we're better friends than before, {name}. so I drew this for you",
    "new kind of friendship unlocked, {name}. here's a doodle to make it official",
    "{name}, you've been around so much I made you a drawing. don't tell the others",
    "we got closer, {name}, and I celebrated with my sketchbook. this is the result",
    "this one's for you, {name}. a friend this good needs a doodle",
)

_DRAWING_TOP_FEEDER = (
    "{name} fed me the most music yesterday, so I drew you something. you earned it",
    "most tracks yesterday goes to {name}. I'm still full of beats. have a doodle",
    "{name}, you fed me more songs than anybody yesterday. have a doodle",
    "my belly is happy because of {name}. I drew you a thank you",
    "top feeder of yesterday: {name}. prize: one drawing, handmade by me",
    "{name} kept the music coming yesterday. here, I made you this",
)

_DRAWING_LIKE = (
    "I just felt like drawing something for you, {name}. no reason. I like you",
    "{name}, I like you, so I made you a picture. that's the whole story",
    "random doodle alert, {name}. it's for you because you're a favorite of mine",
    "I was sitting here thinking about you, {name}, so I grabbed my pens",
    "no occasion, {name}. I just like you. here's a drawing",
    "psst, {name}. I made this for you. it means I like you",
)

# ---
# Line table
# ---


def _either_mood(
    moment: Moment, lines: tuple[str, ...]
) -> dict[tuple[Moment, Mood], tuple[str, ...]]:
    """Map a moment that only happens in one mood to the same lines for every mood."""
    return {(moment, mood): lines for mood in Mood}


LINES: dict[tuple[Moment, Mood], tuple[str, ...]] = {
    (Moment.TRACK_FED, Mood.HAPPY): _TRACK_FED_HAPPY,
    (Moment.TRACK_FED, Mood.HANGRY): _TRACK_FED_HANGRY,
    (Moment.TRACK_FED, Mood.LONELY): _TRACK_FED_LONELY,
    (Moment.SNACK, Mood.HAPPY): _SNACK_HAPPY,
    (Moment.SNACK, Mood.HANGRY): _SNACK_HANGRY,
    (Moment.SNACK, Mood.LONELY): _SNACK_LONELY,
    (Moment.SNACK_FANCY, Mood.HAPPY): _SNACK_FANCY_HAPPY,
    (Moment.SNACK_FANCY, Mood.HANGRY): _SNACK_FANCY_HANGRY,
    (Moment.SPICY, Mood.HAPPY): _SPICY_HAPPY,
    (Moment.SPICY, Mood.HANGRY): _SPICY_HANGRY,
    (Moment.JUICE, Mood.HAPPY): _JUICE_HAPPY,
    (Moment.JUICE, Mood.HANGRY): _JUICE_HANGRY,
    (Moment.PICKLE_HEDGE, Mood.HAPPY): _PICKLE_HEDGE_HAPPY,
    (Moment.PICKLE_HEDGE, Mood.HANGRY): _PICKLE_HEDGE_HANGRY,
    (Moment.PICKLE_LOVE, Mood.HAPPY): _PICKLE_LOVE_HAPPY,
    (Moment.PICKLE_LOVE, Mood.HANGRY): _PICKLE_LOVE_HANGRY,
    (Moment.PICKLE_HATE, Mood.HAPPY): _PICKLE_HATE_HAPPY,
    (Moment.PICKLE_HATE, Mood.HANGRY): _PICKLE_HATE_HANGRY,
    (Moment.QUIET, Mood.HAPPY): _QUIET_HAPPY,
    (Moment.QUIET, Mood.HANGRY): _QUIET_HANGRY,
    (Moment.QUIET, Mood.LONELY): _QUIET_LONELY,
    (Moment.STAGE_UP, Mood.HAPPY): _STAGE_UP_HAPPY,
    (Moment.STAGE_UP, Mood.HANGRY): _STAGE_UP_HANGRY,
    (Moment.MEET, Mood.HAPPY): _MEET_HAPPY,
    (Moment.MEET, Mood.HANGRY): _MEET_HANGRY,
    (Moment.RHYME_START, Mood.HAPPY): _RHYME_START_HAPPY,
    (Moment.RHYME_START, Mood.HANGRY): _RHYME_START_HANGRY,
    (Moment.RHYME_WISP_STUCK, Mood.HAPPY): _RHYME_WISP_STUCK_HAPPY,
    (Moment.RHYME_WISP_STUCK, Mood.HANGRY): _RHYME_WISP_STUCK_HANGRY,
    (Moment.RHYME_PLAYER_STUCK, Mood.HAPPY): _RHYME_PLAYER_STUCK_HAPPY,
    (Moment.RHYME_PLAYER_STUCK, Mood.HANGRY): _RHYME_PLAYER_STUCK_HANGRY,
    (Moment.RHYME_START_ES, Mood.HAPPY): _RHYME_START_ES_HAPPY,
    (Moment.RHYME_START_ES, Mood.HANGRY): _RHYME_START_ES_HANGRY,
    (Moment.RHYME_WISP_STUCK_ES, Mood.HAPPY): _RHYME_WISP_STUCK_ES_HAPPY,
    (Moment.RHYME_WISP_STUCK_ES, Mood.HANGRY): _RHYME_WISP_STUCK_ES_HANGRY,
    (Moment.RHYME_PLAYER_STUCK_ES, Mood.HAPPY): _RHYME_PLAYER_STUCK_ES_HAPPY,
    (Moment.RHYME_PLAYER_STUCK_ES, Mood.HANGRY): _RHYME_PLAYER_STUCK_ES_HANGRY,
    (Moment.RHYME_START_FR, Mood.HAPPY): _RHYME_START_FR_HAPPY,
    (Moment.RHYME_START_FR, Mood.HANGRY): _RHYME_START_FR_HANGRY,
    (Moment.RHYME_WISP_STUCK_FR, Mood.HAPPY): _RHYME_WISP_STUCK_FR_HAPPY,
    (Moment.RHYME_WISP_STUCK_FR, Mood.HANGRY): _RHYME_WISP_STUCK_FR_HANGRY,
    (Moment.RHYME_PLAYER_STUCK_FR, Mood.HAPPY): _RHYME_PLAYER_STUCK_FR_HAPPY,
    (Moment.RHYME_PLAYER_STUCK_FR, Mood.HANGRY): _RHYME_PLAYER_STUCK_FR_HANGRY,
    (Moment.BABY_TALK, Mood.HAPPY): _BABY_TALK_HAPPY,
    (Moment.BABY_TALK, Mood.HANGRY): _BABY_TALK_HANGRY,
    (Moment.BABY_TALK, Mood.LONELY): _BABY_TALK_LONELY,
    (Moment.CHAT_FALLBACK, Mood.HAPPY): _CHAT_FALLBACK_HAPPY,
    (Moment.CHAT_FALLBACK, Mood.HANGRY): _CHAT_FALLBACK_HANGRY,
    (Moment.CHAT_FALLBACK, Mood.LONELY): _CHAT_FALLBACK_LONELY,
    (Moment.POKED, Mood.HAPPY): _POKED_HAPPY,
    (Moment.POKED, Mood.HANGRY): _POKED_HANGRY,
    (Moment.POKED, Mood.LONELY): _POKED_LONELY,
    (Moment.BADGE_BOUGHT, Mood.HAPPY): _BADGE_BOUGHT_HAPPY,
    (Moment.BADGE_BOUGHT, Mood.HANGRY): _BADGE_BOUGHT_HANGRY,
    (Moment.SNACK_FAVORITE, Mood.HAPPY): _SNACK_FAVORITE_HAPPY,
    (Moment.SNACK_FAVORITE, Mood.HANGRY): _SNACK_FAVORITE_HANGRY,
    (Moment.FAVORITE_SONG, Mood.HAPPY): _FAVORITE_SONG_HAPPY,
    (Moment.FAVORITE_SONG, Mood.HANGRY): _FAVORITE_SONG_HANGRY,
    (Moment.GIFT_KEPT, Mood.HAPPY): _GIFT_KEPT_HAPPY,
    (Moment.GIFT_KEPT, Mood.HANGRY): _GIFT_KEPT_HANGRY,
    (Moment.GIFT_KEPT, Mood.LONELY): _GIFT_KEPT_LONELY,
    (Moment.GIFT_PASSED, Mood.HAPPY): _GIFT_PASSED_HAPPY,
    (Moment.GIFT_PASSED, Mood.HANGRY): _GIFT_PASSED_HANGRY,
    (Moment.GIFT_PASSED, Mood.LONELY): _GIFT_PASSED_LONELY,
    (Moment.GIFT_FULL, Mood.HAPPY): _GIFT_FULL_HAPPY,
    (Moment.GIFT_FULL, Mood.HANGRY): _GIFT_FULL_HANGRY,
    (Moment.GIFT_FULL, Mood.LONELY): _GIFT_FULL_LONELY,
    (Moment.COLLECTION_DONE, Mood.HAPPY): _COLLECTION_DONE_HAPPY,
    (Moment.COLLECTION_DONE, Mood.HANGRY): _COLLECTION_DONE_HANGRY,
    **_either_mood(Moment.HUNGRY, _HUNGRY),
    **_either_mood(Moment.FADING, _FADING),
    **_either_mood(Moment.LONELY, _LONELY),
    **_either_mood(Moment.SICK, _SICK),
    **_either_mood(Moment.RECOVERED, _RECOVERED),
    **_either_mood(Moment.DIED, _DIED),
    **_either_mood(Moment.NEW_EGG, _NEW_EGG),
    **_either_mood(Moment.EGG_COLD, _EGG_COLD),
    **_either_mood(Moment.HATCH_STARTED, _HATCH_STARTED),
    **_either_mood(Moment.HATCHED, _HATCHED),
    **_either_mood(Moment.GREW_OLD, _GREW_OLD),
    **_either_mood(Moment.FAREWELL, _FAREWELL),
    **_either_mood(Moment.COAL_EGG, _COAL_EGG),
    **_either_mood(Moment.LAST_EMBER, _LAST_EMBER),
    **_either_mood(Moment.BANNED, _BANNED),
    **_either_mood(Moment.NOT_ENOUGH_POINTS, _NOT_ENOUGH_POINTS),
    **_either_mood(Moment.EGG_POKE, _EGG_POKE),
    **_either_mood(Moment.KEEPSAKE_WON, _KEEPSAKE_WON),
    **_either_mood(Moment.MESS, _MESS),
    **_either_mood(Moment.MESS_LEFT, _MESS_LEFT),
    **_either_mood(Moment.MESS_CLEANED, _MESS_CLEANED),
    **_either_mood(Moment.SNIFFLES, _SNIFFLES),
    **_either_mood(Moment.MEDICINE, _MEDICINE),
    **_either_mood(Moment.TANTRUM, _TANTRUM),
    **_either_mood(Moment.TANTRUM_MISSED, _TANTRUM_MISSED),
    **_either_mood(Moment.SCOLDED, _SCOLDED),
    **_either_mood(Moment.NAP, _NAP),
    **_either_mood(Moment.LIGHTS_MISSED, _LIGHTS_MISSED),
    **_either_mood(Moment.LIGHTS_OFF, _LIGHTS_OFF),
    **_either_mood(Moment.NAP_TALK, _NAP_TALK),
    **_either_mood(Moment.SNACK_ASLEEP, _SNACK_ASLEEP),
    **_either_mood(Moment.GIFT_ASLEEP, _GIFT_ASLEEP),
    **_either_mood(Moment.MEDICINE_ASLEEP, _MEDICINE_ASLEEP),
    **_either_mood(Moment.POX_TALK, _POX_TALK),
    **_either_mood(Moment.POX_BABY_TALK, _POX_BABY_TALK),
    **_either_mood(Moment.COLD_TALK, _COLD_TALK),
    **_either_mood(Moment.COLD_BABY_TALK, _COLD_BABY_TALK),
    **_either_mood(Moment.DRAWING_GIFT, _DRAWING_GIFT),
    **_either_mood(Moment.DRAWING_BOND, _DRAWING_BOND),
    **_either_mood(Moment.DRAWING_TOP_FEEDER, _DRAWING_TOP_FEEDER),
    **_either_mood(Moment.DRAWING_LIKE, _DRAWING_LIKE),
    **_either_mood(Moment.CRAVING_START, _CRAVING_START),
    **_either_mood(Moment.CRAVING_NOPE, _CRAVING_NOPE),
    **_either_mood(Moment.CRAVING_WON, _CRAVING_WON),
    **_either_mood(Moment.CRAVING_LOST, _CRAVING_LOST),
    **_either_mood(Moment.CRAVING_TIMED_OUT, _CRAVING_TIMED_OUT),
    **_either_mood(Moment.SNACK_WON, _SNACK_WON),
    **_either_mood(Moment.SNACK_CRAVING_BOUGHT, _SNACK_CRAVING_BOUGHT),
    **_either_mood(Moment.TV_WISH, _TV_WISH),
    **_either_mood(Moment.EPISODE_WISH, _EPISODE_WISH),
    **_either_mood(Moment.EPISODE_KEPT, _EPISODE_KEPT),
}
"""Every moment has happy and hangry lines. One without lonely lines of its own
says its happy lines when he is lonely; see `lines_for`."""


def _key(moment: Moment, mood: Mood) -> tuple[Moment, Mood]:
    """The table key for a moment in a mood, after the lonely fallback."""
    if mood is Mood.LONELY and (moment, mood) not in LINES:
        return (moment, Mood.HAPPY)
    return (moment, mood)


def lines_for(moment: Moment, mood: Mood) -> tuple[str, ...]:
    """The lines Wisp says for a moment in a mood.

    A moment with no lonely lines of its own falls back to its happy lines.
    """
    return LINES[_key(moment, mood)]


# ---
# Rhyme Duel moments per language
# ---


class RhymeMoments(NamedTuple):
    """The moments a Rhyme Duel speaks in one language."""

    start: Moment
    wisp_stuck: Moment
    player_stuck: Moment


RHYME_MOMENTS: Final[dict[Language, RhymeMoments]] = {
    Language.EN: RhymeMoments(
        Moment.RHYME_START, Moment.RHYME_WISP_STUCK, Moment.RHYME_PLAYER_STUCK
    ),
    Language.ES: RhymeMoments(
        Moment.RHYME_START_ES, Moment.RHYME_WISP_STUCK_ES, Moment.RHYME_PLAYER_STUCK_ES
    ),
    Language.FR: RhymeMoments(
        Moment.RHYME_START_FR, Moment.RHYME_WISP_STUCK_FR, Moment.RHYME_PLAYER_STUCK_FR
    ),
}


# ---
# Picker
# ---


class LinePicker:
    """Deals Wisp's lines from a shuffled bag per moment and mood.

    Every line in a bag is said once before the bag is refilled, and a refill
    never starts with the line the last bag ended on. A lonely moment that
    falls back to happy lines deals from the happy bag.
    """

    def __init__(self, rng: random.Random | None = None) -> None:
        self._rng = rng if rng is not None else random.Random()
        self._bags: dict[tuple[Moment, Mood], list[str]] = {}

    def pick(self, moment: Moment, mood: Mood, **fields: str) -> str:
        """Return a line for this moment and mood with its placeholders filled.

        Raises:
            ValueError: `fields` are not exactly the moment's FIELDS.
        """
        expected = FIELDS[moment]
        if fields.keys() != expected:
            raise ValueError(
                f"{moment} lines need fields {sorted(expected)}, got {sorted(fields)}"
            )
        key = _key(moment, mood)
        bag = self._bags.get(key) or self._shuffled(key, after=None)
        line = bag.pop()
        self._bags[key] = bag or self._shuffled(key, after=line)
        return line.format(**fields)

    def _shuffled(self, key: tuple[Moment, Mood], after: str | None) -> list[str]:
        """A full bag for `key`, dealt from the end, whose first line is not `after`."""
        bag = list(LINES[key])
        self._rng.shuffle(bag)
        if bag[-1] == after:
            bag[0], bag[-1] = bag[-1], bag[0]
        return bag
