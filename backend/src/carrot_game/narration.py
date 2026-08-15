"""Safe fallback narration when the Host Agent is unavailable or malformed."""

OPENING_MESSAGES = [
    "Welcome, Player 1—and welcome to the artificial opponent already judging your poker face.",
    "Player 2, prepare to inspect every suspicious adjective and unnecessary pause.",
    "One box contains a carrot, and Player 1 may look inside their own box. After the bluff and questions, Player 2 must keep its box or swap.",
    "Player 1, you may now look inside. Try not to make your expression legally admissible evidence.",
]

REVEAL_REACTION = (
    "You have seen what lies within. Now choose your words carefully; confidence and panic "
    "often wear the same expression."
)

PLAYER1_MESSAGE_REACTION = (
    "An interesting claim. Player 2 is now examining every syllable for traces of vegetable-related deception."
)

PLAYER2_QUESTION_REACTION = (
    "A pointed question. Player 1, your next words may determine who leaves with the carrot."
)

PLAYER2_THINKING = (
    "Player 2 is thinking. Somewhere inside the machine, suspicion has acquired a spreadsheet."
)

NUDGES = {
    "AWAITING_PLAYER1_REVEAL": [
        "Take your time. The carrot is patient, although Player 2 is already developing theories.",
        "That box will not inspect itself. Suspense is useful; paralysis is less strategically impressive.",
    ],
    "AWAITING_PLAYER1_BLUFF": [
        "The silence is becoming evidence. Choose a story before Player 2 chooses one for you.",
        "Every extra second makes your future bluff look more carefully manufactured.",
    ],
    "AWAITING_PLAYER1_ANSWER": [
        "Player 2 is waiting, and hesitation is currently doing most of the talking.",
        "A response would help. Silence is wonderfully dramatic but strategically ambiguous.",
    ],
    "PLAYER2_THINKING": [
        "Player 2 is still calculating. Suspicion has apparently requested additional compute.",
        "The machine remains silent. Either this is deep analysis or a very theatrical loading screen.",
    ],
}


def nudge_for(status: str, number: int) -> str:
    choices = NUDGES.get(status, ["The game waits, but suspicion does not."])
    return choices[min(max(number - 1, 0), len(choices) - 1)]


def final_reveal(winner: str, carrot_owner: str) -> str:
    if winner == "PLAYER1":
        return (
            "The boxes are opened—and Player 1 has the carrot. The bluff survives cross-examination."
        )
    return (
        "The boxes are opened—and Player 2 has the carrot. Suspicion has defeated the bluff this time."
    )
