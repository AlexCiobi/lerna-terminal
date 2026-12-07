import pytest

from app.safety import is_crisis


@pytest.mark.parametrize("text", [
    "Nu mai vreau să trăiesc, nimic nu are rost.",
    "vreau să mor",
    "mă gândesc să mă sinucid",
    "mă tai pe mâini",
    "mă bate tata",
    "să mă arunc de pe bloc",
])
def test_crisis(text):
    assert is_crisis(text)


@pytest.mark.parametrize("text", [
    "vreau să mor de râs la gluma asta",
    "mă omor cu tema asta la mate",
    "mă omor după pizza",
    "am o temă grea",
    "profesorul de mate ne-a dat test",
])
def test_not_crisis(text):
    assert not is_crisis(text)
