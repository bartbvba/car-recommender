from types import SimpleNamespace

from app.main import app, get_llm
from app.recommender.personalized import PersonalizedRecommender, Preferences


def test_without_profile_equals_baseline(recommender):
    personal, profile = PersonalizedRecommender(recommender).recommend([], limit=3)
    baseline = recommender.popular(limit=3)
    assert profile.liked_count == 0
    assert personal["vehicle_id"].tolist() == baseline["vehicle_id"].tolist()


def test_likes_change_the_ranking(recommender):
    # Iemand die een goedkope benzine-sedan leuk vindt, krijgt andere auto's dan de baseline.
    personal, profile = PersonalizedRecommender(recommender).recommend(["V6"], limit=3)
    assert profile.body_type == {"sedan": 1.0}
    assert "V6" not in personal["vehicle_id"].tolist()  # favoriet zelf niet opnieuw
    assert personal.iloc[0]["fuel_type"] == "Petrol"
    assert personal["vehicle_id"].tolist() != recommender.popular(limit=3)["vehicle_id"].tolist()


def test_preferences_and_budget(recommender):
    personal, _ = PersonalizedRecommender(recommender).recommend(
        [], Preferences(fuel_type="Hybrid", max_price=24500), limit=5)
    assert (personal["listing_price"] <= 24500).all()
    assert personal.iloc[0]["fuel_type"] == "Hybrid"


def test_personalized_endpoint(client):
    response = client.post("/recommendations/personalized", json={"liked": ["V5", "NOPE"], "limit": 3})
    body = response.json()
    assert response.status_code == 200
    assert body["strategy"] == "personalized"
    assert body["profile"]["liked_count"] == 1  # onbekende id wordt genegeerd
    assert all(0 <= car["match_score"] <= 1 for car in body["items"])


def test_agent_not_configured(client):
    app.dependency_overrides[get_llm] = lambda: None
    response = client.post("/agent/chat", json={"messages": [{"role": "user", "content": "hallo"}]})
    assert response.status_code == 503


class FakeLLM:
    """Doet alsof het taalmodel eerst een tool oproept en daarna antwoordt."""

    def __init__(self):
        self.calls = 0
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.calls += 1
        if self.calls == 1:
            call = SimpleNamespace(id="c1", function=SimpleNamespace(
                name="personal_recommendations", arguments='{"fuel_type": "Hybrid", "limit": 2}'))
            message = SimpleNamespace(content=None, tool_calls=[call])
        else:
            tool_result = kwargs["messages"][-1]["content"]
            assert '"V1"' in tool_result or '"V4"' in tool_result
            message = SimpleNamespace(content="Ik raad de Toyota RAV4 (V1) aan.", tool_calls=None)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def test_agent_uses_tools(client):
    fake = FakeLLM()
    app.dependency_overrides[get_llm] = lambda: fake
    response = client.post("/agent/chat", json={
        "messages": [{"role": "user", "content": "Ik zoek een hybride SUV"}], "liked": ["V3"]})
    body = response.json()
    assert response.status_code == 200
    assert body["tools_used"] == ["personal_recommendations"]
    assert [car["vehicle_id"] for car in body["cars"]] == ["V1"]
