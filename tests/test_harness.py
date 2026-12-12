from pairbench.harness import validate_questions, judgment_state, PARSE_SYSTEM


def q(t, **kw):
    return {"type": t, "instructions": "Is it ok?", **kw}


def test_score_levels_match_api_limits():
    assert validate_questions({"a": q("score", criteria=["low"])})                 # 1 level: API 422
    assert validate_questions({"a": q("score", criteria=[str(i) for i in range(12)])})  # 12 levels: API 422
    assert validate_questions({"a": q("score", criteria=["low", "high"])}) is None
    assert validate_questions({"a": q("score", criteria=[str(i) for i in range(10)])}) is None


def test_choice_and_instructions():
    assert validate_questions({"a": q("choice", criteria={"x": "only one"})})
    assert validate_questions({"a": q("choice", criteria={"x": "1", "y": "2"})}) is None
    assert validate_questions({"a": {"type": "noul", "instructions": ""}})
    assert validate_questions({"a": {"type": "noul", "instructions": ["not", "a string"]}})


def test_state_is_supplied_by_harness_without_answer_options():
    pub = {"user_message": "m", "records": {"event": "e"}, "answer_options": [1], "answer_instructions": "i"}
    assert judgment_state(pub) == {"user_message": "m", "records": {"event": "e"}}
    assert '"state"' not in PARSE_SYSTEM
