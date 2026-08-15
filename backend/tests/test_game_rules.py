import unittest

from carrot_game.game_rules import resolve_game


class GameRulesTests(unittest.TestCase):
    def test_truth_table(self):
        cases = [
            (True, "KEEP", True, "PLAYER1"),
            (True, "SWAP", False, "PLAYER2"),
            (False, "KEEP", False, "PLAYER2"),
            (False, "SWAP", True, "PLAYER1"),
        ]
        for initial, decision, final_player1, winner in cases:
            with self.subTest(initial=initial, decision=decision):
                result = resolve_game(initial, decision)
                self.assertEqual(final_player1, result.player1_final_has_carrot)
                self.assertEqual(winner, result.winner)
                self.assertEqual(winner, result.carrot_owner)

    def test_invalid_decision(self):
        with self.assertRaises(ValueError):
            resolve_game(True, "STEAL")


if __name__ == "__main__":
    unittest.main()
