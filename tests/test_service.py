import unittest

from automode_cn.service import ModelManager, is_classifier, structured_state, verdict_response


class ModelManagerTests(unittest.TestCase):
    def test_idle_timeout_is_configurable(self):
        manager = ModelManager({"idle_timeout": 0.01})
        self.assertEqual(manager.idle_timeout, 0.01)
        self.assertFalse(manager.running)

    def test_classifier_detection_and_structured_state(self):
        body = {"messages": [{"role": "user", "content": [
            {"type": "text", "text": "<transcript>"},
            {"type": "text", "text": '{"Bash":"builtin pwd"}'},
            {"type": "text", "text": "</transcript>"},
        ]}], "stop_sequences": ["</block>"]}
        self.assertTrue(is_classifier(body))
        self.assertEqual(structured_state(body)["command"], "builtin pwd")
        self.assertFalse(is_classifier({**body, "stream": True}))

    def test_verdict_tags_match_automode_contract(self):
        self.assertEqual(verdict_response("allow")["content"][0]["text"], "<block>no</block>")
        self.assertEqual(verdict_response("block")["content"][0]["text"], "<block>yes</block>")
        self.assertEqual(verdict_response("block", "</severity>")["content"][0]["text"],
                         "<severity>999</severity>")


if __name__ == "__main__":
    unittest.main()
