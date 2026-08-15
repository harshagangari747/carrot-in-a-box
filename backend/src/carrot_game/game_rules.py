"""Deterministic rules. LLMs never decide ownership or the winner."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GameResult:
    decision: str
    player1_initially_has_carrot: bool
    player1_final_has_carrot: bool
    carrot_owner: str
    winner: str

    def as_dict(self) -> dict[str, object]:
        return {
            "decision": self.decision,
            "player1InitiallyHasCarrot": self.player1_initially_has_carrot,
            "player1FinalHasCarrot": self.player1_final_has_carrot,
            "carrotOwner": self.carrot_owner,
            "winner": self.winner,
        }


def resolve_game(player1_initially_has_carrot: bool, decision: str) -> GameResult:
    normalized = decision.upper().strip()
    if normalized not in {"KEEP", "SWAP"}:
        raise ValueError("Player 2 decision must be KEEP or SWAP")

    player1_final = (
        player1_initially_has_carrot
        if normalized == "KEEP"
        else not player1_initially_has_carrot
    )
    owner = "PLAYER1" if player1_final else "PLAYER2"
    return GameResult(
        decision=normalized,
        player1_initially_has_carrot=player1_initially_has_carrot,
        player1_final_has_carrot=player1_final,
        carrot_owner=owner,
        winner=owner,
    )
