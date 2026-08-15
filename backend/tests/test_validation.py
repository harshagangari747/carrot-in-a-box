import unittest

from carrot_game.validation import MessageValidationError, count_words, validate_human_message


class ValidationTests(unittest.TestCase):
    def test_three_words_is_rejected(self):
        with self.assertRaises(MessageValidationError) as raised:
            validate_human_message("Keep your box")
        self.assertEqual("WORD_COUNT_OUT_OF_RANGE", raised.exception.code)
        self.assertEqual(3, raised.exception.word_count)

    def test_four_words_is_allowed(self):
        text, count = validate_human_message("Please keep your box")
        self.assertEqual("Please keep your box", text)
        self.assertEqual(4, count)

    def test_thirty_words_is_allowed(self):
        text = " ".join(f"word{i}" for i in range(30))
        self.assertEqual(30, validate_human_message(text)[1])

    def test_thirty_one_words_is_rejected(self):
        text = " ".join(f"word{i}" for i in range(31))
        with self.assertRaises(MessageValidationError):
            validate_human_message(text)

    def test_contractions_and_hyphens_count_as_one(self):
        self.assertEqual(5, count_words("Don't trust that empty-looking box"))
        self.assertEqual(4, count_words("Don't trust empty-looking boxes"))

    def test_whitespace_is_normalized(self):
        text, count = validate_human_message("  Please   keep\n your\tbox  ")
        self.assertEqual("Please keep your box", text)
        self.assertEqual(4, count)


if __name__ == "__main__":
    unittest.main()
