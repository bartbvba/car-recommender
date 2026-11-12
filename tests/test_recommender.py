import pytest


def ids(df):
    return df["vehicle_id"].tolist()


def test_popular_sorted_and_excludes_sold(recommender):
    result = recommender.popular(limit=10)
    assert "V7" not in ids(result)  # verkocht
    scores = result["popularity_score"].tolist()
    assert scores == sorted(scores, reverse=True)


def test_popular_diverse_one_per_model(recommender):
    assert ids(recommender.popular(limit=10)).count("V2") == 0
    assert "V2" in ids(recommender.popular(limit=10, diverse=False))


def test_popular_filters(recommender):
    result = recommender.popular(body_type="suv", max_price=24000)
    assert set(result["body_type"]) == {"SUV"}
    assert (result["listing_price"] <= 24000).all()


def test_similar_same_category_same_fuel_first(recommender):
    result = recommender.similar("V1")
    assert "V1" not in ids(result)
    assert set(result["body_type"]) == {"SUV"}
    assert set(result["price_segment"]) == {"Mid Range"}
    assert result.iloc[0]["fuel_type"] == "Hybrid"


def test_similar_unknown_id(recommender):
    with pytest.raises(KeyError):
        recommender.similar("BESTAAT_NIET")
