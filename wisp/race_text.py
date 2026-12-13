"""The Music Fest race's words in each language, and how they are put together.

A race speaks English plus the languages of its racers who play Rhyme Duel
in Español or Français. Lines in the Races thread show English first and
the others as smaller `-#` lines under it; buttons put every language on
their one line; a private answer is in the presser's language alone.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Final

from wisp.language import Language

__all__ = [
    "JOIN_LABEL",
    "RACE_TEXT",
    "RaceText",
    "START_LABEL",
    "every_language",
    "in_languages",
    "label",
    "text_for",
]

_LABEL_JOIN: Final = " ・ "
_SUBTEXT: Final = "-# "

# ---
# The words
# ---


@dataclass(frozen=True)
class RaceText:
    """Everything a race says, in one language.

    Each field is a `str.format` template. The events take `{who}`, `{other}`,
    `{steps}` (written by `spaces`), `{amount}` and `{back}`; the rest take
    the names their English text shows.
    """

    join: str
    join_closed: str
    race_full: str
    already_in: str
    joined: str
    start: str
    start_too_few: str
    starting: str
    racing: str

    last_turn: str
    turn_header: str
    still_picking: str
    all_picked: str
    sitting_out: str
    knocked_out: str
    waiting_shot: str
    bonus_up: str
    sabotage_up: str
    deal_picking: str
    deal_deciding: str
    legend: str
    space: str
    spaces_noun: str

    moved: str
    idle: str
    lost_turn: str
    gamble_won: str
    gamble_lost: str
    waiting: str
    wait_won: str
    wait_lost: str
    bonus: str
    sabotaged: str
    deal_quiet: str
    deal_rat: str
    deal_both_rat: str
    mine: str
    mine_survived: str
    rat: str
    finished: str

    forward: str
    gamble: str
    wait: str
    bonus_button: str
    bonus_taken: str
    sabotage: str
    snitch_deal: str
    stay_quiet: str
    rat_button: str

    turn_over: str
    not_racing: str
    out: str
    sitting_refusal: str
    waiting_refusal: str
    already_chose: str
    not_offered: str
    taken: str
    not_yours: str
    bad_pick: str
    locked_forward: str
    locked_gamble: str
    locked_wait: str
    bonus_grabbed: str
    sabotage_who: str
    sabotage_nobody: str
    sabotage_done: str
    deal_nobody: str
    deal_found: str
    deal_question: str
    deal_rules: str
    locked_choice: str

    deal_ping: str
    tie: str
    flip_intro: str
    flip_landed: str
    heads: str
    tails: str
    winner: str
    prize_test: str
    prize_song: str
    nobody: str
    song: str
    jam_song: str

    def spaces(self, amount: int) -> str:
        """`amount` with the board's word for one space or several."""
        return f"{amount} {self.space if amount == 1 else self.spaces_noun}"


RACE_TEXT: Final[dict[Language, RaceText]] = {
    Language.EN: RaceText(
        join="Join",
        join_closed="♪ Joining this race is closed.",
        race_full="♪ The race is full. Catch the next one!",
        already_in="♪ You're already in. Your color is {circle}.",
        joined="♪ You're in! Your color is {circle}. The race starts {when}.",
        start="Start now",
        start_too_few=(
            "♪ The race needs {least} racers to start. {joined} joined so far."
        ),
        starting="♪ The race is starting!",
        racing="♪ {tags} you're racing! Pick your move on the board.",
        last_turn="**Last turn**",
        turn_header="Turn {turn} of {turns} ・ everyone picks a move ・ ends {when}",
        still_picking="Still picking",
        all_picked="Everyone has picked!",
        sitting_out="・Sitting out: {tags}",
        knocked_out="・Out of the race, Sabotage only: {tags}",
        waiting_shot="・Waiting on their shot: {tags}",
        bonus_up="・Bonus is up: the first to press it gets +{bonus}",
        sabotage_up="・Sabotage is up: somebody is close to the Fest...",
        deal_picking="・Snitch deal: {lander} picks a partner",
        deal_deciding="・Snitch deal: {lander} and {partner} decide",
        legend=(
            "Forward +{forward} ・ Gamble: {gamble} to jump past the next racer, "
            "or lose a turn ・ Wait: {wait} for +{prize} next turn"
        ),
        space="space",
        spaces_noun="spaces",
        moved="{who} moved {steps}",
        idle="{who} didn't move",
        lost_turn="{who} sat this turn out",
        gamble_won="{who} won the gamble and jumped {steps}",
        gamble_lost="{who} lost the gamble and loses a turn",
        waiting="{who} is waiting it out",
        wait_won="{who} waited and jumped {steps}",
        wait_lost="{who} waited for nothing",
        bonus="{who} grabbed the bonus, +{amount}",
        sabotaged="{who} got sabotaged!",
        deal_quiet="{who} and {other} both stayed quiet, +{amount} each",
        deal_rat=(
            "{who} ratted out {other}! +{amount} for the rat, {other} goes back {back}"
        ),
        deal_both_rat="{who} and {other} both ratted. Both lose a turn",
        mine="{who} hit the landmine! Wisp flipped his coin: tails, they're out!",
        mine_survived=(
            "{who} hit the landmine! Wisp flipped his coin: heads, they stay in!"
        ),
        rat="{who} found a rat tile. Snitch deal next turn",
        finished="{who} reached the Music Fest!",
        forward="Forward",
        gamble="Gamble",
        wait="Wait",
        bonus_button="Bonus +{bonus}",
        bonus_taken="Bonus taken",
        sabotage="Sabotage",
        snitch_deal="Snitch deal",
        stay_quiet="Stay quiet",
        rat_button="Rat",
        turn_over="♪ That turn is over. Use the newest board.",
        not_racing="♪ You're not in this race.",
        out="♪ You're out of the race. You can still sabotage when it's up.",
        sitting_refusal="♪ You're sitting this turn out.",
        waiting_refusal=(
            "♪ You're waiting this turn. Your {odds} shot at +{prize} lands when "
            "it ends."
        ),
        already_chose="♪ You already chose.",
        not_offered="♪ That isn't up this turn.",
        taken="♪ Too slow, somebody beat you to it.",
        not_yours="♪ That isn't yours to press.",
        bad_pick="♪ You can't pick them.",
        locked_forward="♪ Locked in: Forward, +{forward}.",
        locked_gamble="♪ Locked in: Gamble. Fingers crossed.",
        locked_wait="♪ Locked in: Wait. Your {odds} shot at +{prize} comes next turn.",
        bonus_grabbed="♪ You grabbed the bonus! +{bonus} on top of your move.",
        sabotage_who="♪ Who do you sabotage? Nobody will know it was you.",
        sabotage_nobody="♪ There's nobody you can sabotage.",
        sabotage_done=(
            "♪ Done. Their moves this turn won't happen, and nobody knows it was you."
        ),
        deal_nobody="♪ There's nobody left to make the deal with.",
        deal_found="♪ You found the rat tile! Pick who makes the deal with you.",
        deal_question=(
            "♪ Snitch deal with {other}. Pick in secret before the turn ends:"
        ),
        deal_rules=(
            "・Both stay quiet: +{quiet} each\n"
            "・You rat and they stay quiet: +{rat} for you, they go back {back}\n"
            "・Both rat: you both lose a turn\n"
            "・No answer by the end of the turn counts as staying quiet"
        ),
        locked_choice="♪ Locked in: {said}.",
        deal_ping=(
            "♪ {partner}, {who} pulled you into a snitch deal! Press **{button}** "
            "on the board before the turn ends."
        ),
        tie="♪ It's a tie between {tags}! Wisp flips his coin.",
        flip_intro="♪ {heads} is heads, {tails} is tails...",
        flip_landed="♪ It's {side}! {winner} wins the flip.",
        heads="heads",
        tails="tails",
        winner="♪ **{who} made it to the Music Fest!**",
        prize_test="This was a test race, so there's no song.",
        prize_song="Wisp is making them a song right now.",
        nobody=(
            "♪ Nobody made it to the Music Fest this time. Wisp will catch the "
            "next one."
        ),
        song="♪ {who}, here's your song from Wisp: {url}",
        jam_song="♪ {who} won the Music Fest race, so Wisp made them a song: {url}",
    ),
    Language.ES: RaceText(
        join="Unirse",
        join_closed="♪ Ya no te puedes unir a esta carrera.",
        race_full="♪ La carrera está llena. ¡Únete a la próxima!",
        already_in="♪ Ya estás dentro. Tu color es {circle}.",
        joined="♪ ¡Estás dentro! Tu color es {circle}. La carrera empieza {when}.",
        start="Empezar ya",
        start_too_few=(
            "♪ La carrera necesita {least} corredores para empezar. Van {joined}."
        ),
        starting="♪ ¡La carrera empieza!",
        racing="♪ {tags} ¡están en la carrera! Elige tu jugada en el tablero.",
        last_turn="**Turno anterior**",
        turn_header=(
            "Turno {turn} de {turns} ・ todos eligen una jugada ・ termina {when}"
        ),
        still_picking="Faltan por elegir",
        all_picked="¡Todos eligieron!",
        sitting_out="・Se saltan el turno: {tags}",
        knocked_out="・Fuera de la carrera, solo sabotaje: {tags}",
        waiting_shot="・Esperando su oportunidad: {tags}",
        bonus_up="・Hay bonus: el primero en pulsarlo gana +{bonus}",
        sabotage_up="・Hay sabotaje: alguien está cerca del Fest...",
        deal_picking="・Trato soplón: {lander} elige compañero",
        deal_deciding="・Trato soplón: {lander} y {partner} deciden",
        legend=(
            "Avanzar +{forward} ・ Arriesgar: {gamble} de saltar al siguiente "
            "corredor, o pierdes un turno ・ Esperar: {wait} de +{prize} el "
            "próximo turno"
        ),
        space="casilla",
        spaces_noun="casillas",
        moved="{who} avanzó {steps}",
        idle="{who} no se movió",
        lost_turn="{who} se saltó este turno",
        gamble_won="{who} ganó la apuesta y saltó {steps}",
        gamble_lost="{who} perdió la apuesta y pierde un turno",
        waiting="{who} está esperando",
        wait_won="{who} esperó y saltó {steps}",
        wait_lost="{who} esperó para nada",
        bonus="{who} agarró el bonus, +{amount}",
        sabotaged="¡Sabotearon a {who}!",
        deal_quiet="{who} y {other} se callaron, +{amount} cada uno",
        deal_rat=(
            "¡{who} delató a {other}! +{amount} para el soplón, {other} "
            "retrocede {back}"
        ),
        deal_both_rat="{who} y {other} se delataron. Los dos pierden un turno",
        mine="¡{who} pisó la mina! Wisp lanzó su moneda: cruz, ¡queda fuera!",
        mine_survived=(
            "¡{who} pisó la mina! Wisp lanzó su moneda: cara, ¡sigue en la carrera!"
        ),
        rat="{who} encontró una casilla rata. Trato soplón el próximo turno",
        finished="¡{who} llegó al Music Fest!",
        forward="Avanzar",
        gamble="Arriesgar",
        wait="Esperar",
        bonus_button="Bonus +{bonus}",
        bonus_taken="Bonus tomado",
        sabotage="Sabotaje",
        snitch_deal="Trato soplón",
        stay_quiet="Callar",
        rat_button="Delatar",
        turn_over="♪ Ese turno ya pasó. Usa el tablero más nuevo.",
        not_racing="♪ No estás en esta carrera.",
        out="♪ Estás fuera de la carrera. Aún puedes sabotear cuando se pueda.",
        sitting_refusal="♪ Te saltas este turno.",
        waiting_refusal=(
            "♪ Este turno estás esperando. Tu {odds} de +{prize} se decide "
            "cuando termine."
        ),
        already_chose="♪ Ya elegiste.",
        not_offered="♪ Eso no está disponible este turno.",
        taken="♪ Muy lento, alguien se te adelantó.",
        not_yours="♪ Ese botón no es para ti.",
        bad_pick="♪ No puedes elegir a esa persona.",
        locked_forward="♪ Elegido: Avanzar, +{forward}.",
        locked_gamble="♪ Elegido: Arriesgar. Cruza los dedos.",
        locked_wait=(
            "♪ Elegido: Esperar. Tu {odds} de +{prize} llega el próximo turno."
        ),
        bonus_grabbed="♪ ¡Agarraste el bonus! +{bonus} además de tu jugada.",
        sabotage_who="♪ ¿A quién saboteas? Nadie sabrá que fuiste tú.",
        sabotage_nobody="♪ No hay nadie a quien puedas sabotear.",
        sabotage_done=(
            "♪ Hecho. Sus jugadas de este turno no pasarán, y nadie sabe que "
            "fuiste tú."
        ),
        deal_nobody="♪ No queda nadie con quien hacer el trato.",
        deal_found="♪ ¡Encontraste la casilla rata! Elige con quién haces el trato.",
        deal_question=(
            "♪ Trato soplón con {other}. Elige en secreto antes de que termine "
            "el turno:"
        ),
        deal_rules=(
            "・Los dos se callan: +{quiet} cada uno\n"
            "・Tú delatas y la otra persona se calla: +{rat} para ti, y "
            "retrocede {back}\n"
            "・Los dos delatan: los dos pierden un turno\n"
            "・Si no respondes antes de que termine el turno, cuenta como callarse"
        ),
        locked_choice="♪ Elegido: {said}.",
        deal_ping=(
            "♪ {partner}, ¡{who} te metió en un trato soplón! Pulsa **{button}** "
            "en el tablero antes de que termine el turno."
        ),
        tie="♪ ¡Empate entre {tags}! Wisp lanza su moneda.",
        flip_intro="♪ {heads} es cara, {tails} es cruz...",
        flip_landed="♪ ¡Salió {side}! {winner} gana el lanzamiento.",
        heads="cara",
        tails="cruz",
        winner="♪ **¡{who} llegó al Music Fest!**",
        prize_test="Era una carrera de prueba, así que no hay canción.",
        prize_song="Wisp le está haciendo una canción ahora mismo.",
        nobody="♪ Nadie llegó al Music Fest esta vez. Wisp irá al próximo.",
        song="♪ {who}, aquí está tu canción de Wisp: {url}",
        jam_song=(
            "♪ {who} ganó la carrera del Music Fest, así que Wisp le hizo una "
            "canción: {url}"
        ),
    ),
    Language.FR: RaceText(
        join="Rejoindre",
        join_closed="♪ Les inscriptions à cette course sont fermées.",
        race_full="♪ La course est complète. Rattrape la prochaine !",
        already_in="♪ Tu es déjà dans la course. Ta couleur est {circle}.",
        joined=(
            "♪ Tu es dans la course ! Ta couleur est {circle}. La course "
            "commence {when}."
        ),
        start="Commencer",
        start_too_few=(
            "♪ La course a besoin de {least} coureurs pour commencer. "
            "Inscrits pour l'instant : {joined}."
        ),
        starting="♪ La course commence !",
        racing=(
            "♪ {tags} vous êtes dans la course ! Choisissez votre coup sur le "
            "plateau."
        ),
        last_turn="**Tour précédent**",
        turn_header=(
            "Tour {turn} sur {turns} ・ chacun choisit son coup ・ se termine {when}"
        ),
        still_picking="Doivent encore choisir",
        all_picked="Tout le monde a choisi !",
        sitting_out="・Passent leur tour : {tags}",
        knocked_out="・Hors course, sabotage seulement : {tags}",
        waiting_shot="・Attendent leur chance : {tags}",
        bonus_up="・Bonus dispo : le premier à appuyer gagne +{bonus}",
        sabotage_up="・Sabotage dispo : quelqu'un approche du Fest...",
        deal_picking="・Pacte de balance : {lander} choisit un partenaire",
        deal_deciding="・Pacte de balance : {lander} et {partner} décident",
        legend=(
            "Avancer +{forward} ・ Tenter : {gamble} de sauter devant le prochain "
            "coureur, sinon tu perds un tour ・ Attendre : {wait} de faire "
            "+{prize} au prochain tour"
        ),
        space="case",
        spaces_noun="cases",
        moved="{who} avance de {steps}",
        idle="{who} n'a pas bougé",
        lost_turn="{who} a passé son tour",
        gamble_won="{who} a réussi son pari et saute de {steps}",
        gamble_lost="{who} a raté son pari et perd un tour",
        waiting="{who} attend son heure",
        wait_won="{who} a attendu et saute de {steps}",
        wait_lost="{who} a attendu pour rien",
        bonus="{who} a pris le bonus, +{amount}",
        sabotaged="{who} s'est fait saboter !",
        deal_quiet="{who} et {other} se sont tus, +{amount} chacun",
        deal_rat=(
            "{who} a balancé {other} ! +{amount} pour la balance, {other} "
            "recule de {back}"
        ),
        deal_both_rat="{who} et {other} se sont balancés. Les deux perdent un tour",
        mine="{who} saute sur la mine ! Wisp lance sa pièce : pile, hors course !",
        mine_survived=(
            "{who} saute sur la mine ! Wisp lance sa pièce : face, toujours en course !"
        ),
        rat="{who} a trouvé une case rat. Pacte de balance au prochain tour",
        finished="{who} a atteint le Music Fest !",
        forward="Avancer",
        gamble="Tenter",
        wait="Attendre",
        bonus_button="Bonus +{bonus}",
        bonus_taken="Bonus pris",
        sabotage="Sabotage",
        snitch_deal="Pacte de balance",
        stay_quiet="Se taire",
        rat_button="Balancer",
        turn_over="♪ Ce tour est fini. Utilise le plateau le plus récent.",
        not_racing="♪ Tu n'es pas dans cette course.",
        out="♪ Tu es hors course. Tu peux encore saboter quand c'est dispo.",
        sitting_refusal="♪ Tu passes ce tour.",
        waiting_refusal=(
            "♪ Tu attends ce tour. Ta chance de {odds} pour +{prize} tombe à la "
            "fin du tour."
        ),
        already_chose="♪ Tu as déjà choisi.",
        not_offered="♪ Ce n'est pas dispo ce tour-ci.",
        taken="♪ Trop tard, quelqu'un a été plus rapide.",
        not_yours="♪ Ce bouton n'est pas pour toi.",
        bad_pick="♪ Tu ne peux pas choisir cette personne.",
        locked_forward="♪ C'est noté : Avancer, +{forward}.",
        locked_gamble="♪ C'est noté : Tenter. Croise les doigts.",
        locked_wait=(
            "♪ C'est noté : Attendre. Ta chance de {odds} pour +{prize} arrive "
            "au prochain tour."
        ),
        bonus_grabbed="♪ Tu as pris le bonus ! +{bonus} en plus de ton coup.",
        sabotage_who="♪ Qui veux-tu saboter ? Personne ne saura que c'était toi.",
        sabotage_nobody="♪ Il n'y a personne que tu peux saboter.",
        sabotage_done=(
            "♪ C'est fait. Ses coups de ce tour n'auront pas lieu, et personne "
            "ne sait que c'était toi."
        ),
        deal_nobody="♪ Il ne reste personne pour faire le pacte.",
        deal_found="♪ Tu as trouvé la case rat ! Choisis avec qui tu fais le pacte.",
        deal_question=(
            "♪ Pacte de balance avec {other}. Choisis en secret avant la fin "
            "du tour :"
        ),
        deal_rules=(
            "・Les deux se taisent : +{quiet} chacun\n"
            "・Tu balances et l'autre se tait : +{rat} pour toi, l'autre recule "
            "de {back}\n"
            "・Les deux balancent : vous perdez un tour tous les deux\n"
            "・Pas de réponse avant la fin du tour, c'est comme se taire"
        ),
        locked_choice="♪ C'est noté : {said}.",
        deal_ping=(
            "♪ {partner}, {who} te propose un pacte de balance ! Appuie sur "
            "**{button}** sur le plateau avant la fin du tour."
        ),
        tie="♪ Égalité entre {tags} ! Wisp lance sa pièce.",
        flip_intro="♪ {heads} prend face, {tails} prend pile...",
        flip_landed="♪ C'est {side} ! {winner} gagne le tirage.",
        heads="face",
        tails="pile",
        winner="♪ **{who} a atteint le Music Fest !**",
        prize_test="C'était une course de test, donc pas de chanson.",
        prize_song="Wisp lui fait une chanson en ce moment.",
        nobody=(
            "♪ Personne n'est arrivé au Music Fest cette fois. Wisp ira au " "prochain."
        ),
        song="♪ {who}, voici ta chanson de Wisp : {url}",
        jam_song=(
            "♪ {who} a gagné la course du Music Fest, alors Wisp lui a fait une "
            "chanson : {url}"
        ),
    ),
}

JOIN_LABEL: Final = _LABEL_JOIN.join(RACE_TEXT[language].join for language in Language)
START_LABEL: Final = _LABEL_JOIN.join(
    RACE_TEXT[language].start for language in Language
)

# ---
# Putting the languages together
# ---


def text_for(language: Language | None) -> RaceText:
    """The race's words in `language`; a member who never picked one gets English."""
    return RACE_TEXT[Language.EN if language is None else language]


def _others(languages: Sequence[Language]) -> list[Language]:
    """The race's languages besides English, once each, in their usual order."""
    return [
        language
        for language in Language
        if language is not Language.EN and language in languages
    ]


def every_language(
    languages: Sequence[Language], line: Callable[[RaceText], str]
) -> list[str]:
    """`line` in English, then in each of the race's other languages."""
    return [line(RACE_TEXT[Language.EN])] + [
        line(RACE_TEXT[language]) for language in _others(languages)
    ]


def label(languages: Sequence[Language], word: Callable[[RaceText], str]) -> str:
    """A button's one line: English, then the other languages, each word once."""
    words = dict.fromkeys(every_language(languages, word))
    return _LABEL_JOIN.join(words)


def in_languages(languages: Sequence[Language], line: Callable[[RaceText], str]) -> str:
    """English as it is, then the other languages as smaller lines under it."""
    english, *others = every_language(languages, line)
    small = [f"{_SUBTEXT}{part}" for text in others for part in text.split("\n")]
    return "\n".join([english, *small])
