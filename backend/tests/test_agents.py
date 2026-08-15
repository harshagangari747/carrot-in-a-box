import unittest

from carrot_game.agents import (
    AgentResponseError,
    extract_json_object,
    host_messages,
    parse_player2_response,
    response_text,
    tool_uses,
)


class AgentParsingTests(unittest.TestCase):
    def test_extracts_json_from_code_fence(self):
        value = extract_json_object(
            '```json\n{"type":"DECISION","decision":"KEEP","message":"No."}\n```'
        )
        self.assertEqual("KEEP", value["decision"])

    def test_player_question(self):
        result = parse_player2_response(
            '{"type":"QUESTION","message":"Why should I believe that?"}'
        )
        self.assertEqual("QUESTION", result.response_type)

    def test_player_decision(self):
        result = parse_player2_response(
            '{"type":"DECISION","decision":"swap","message":"I choose to swap."}'
        )
        self.assertEqual("SWAP", result.decision)

    def test_invalid_player_output(self):
        with self.assertRaises(AgentResponseError):
            parse_player2_response('{"type":"MAYBE"}')

    def test_host_fallback(self):
        self.assertEqual(["fallback"], host_messages("not-json", fallback=["fallback"]))

    def test_converse_response_text(self):
        response = {"output": {"message": {"role": "assistant", "content": [{"text": "hello"}]}}}
        self.assertEqual("hello", response_text(response))

    def test_converse_tool_use(self):
        response = {
            "output": {
                "message": {
                    "role": "assistant",
                    "content": [
                        {
                            "toolUse": {
                                "toolUseId": "tool-1",
                                "name": "createGame",
                                "input": {"sessionId": "session-1"},
                            }
                        }
                    ],
                }
            }
        }
        self.assertEqual("createGame", tool_uses(response)[0]["name"])


if __name__ == "__main__":
    unittest.main()
